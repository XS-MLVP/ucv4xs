"""Transaction API self-checks (facility boundary only, not DUT credit).

These checks verify the stable request/issue/accept/response/complete/finish API,
unknown/missing field and identity validation, inferred legal-domain rejection,
and hand-derived minimal criteria.  They are marked selftest+envcheck: passing
them does not count as DUT functional scenario coverage or hardware acceptance.
"""

from __future__ import annotations

import pytest

from env import (
    ClockOwnershipError,
    IllegalDriveError,
    IllegalInputDomainError,
    LoadUnitS3Request,
    MissingTransactionFieldError,
    TransactionIdentity,
    TransactionProtocolError,
    UnknownTransactionFieldError,
    ValueRangeError,
    minimal_legal_expectation,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _without(mapping, *keys):
    result = dict(mapping)
    for key in keys:
        result.pop(key)
    return result


async def test_api_request_validation_unknown_missing_domain_and_identity(env):
    req = env.minimal_legal_request("writeback")
    assert isinstance(req, LoadUnitS3Request)
    assert len(req.inputs) == 146
    assert req.pipe_in_valid == 1
    assert req.source == "minimal_legal:writeback"
    assert req.identity() == TransactionIdentity(
        rob_idx_flag=1,
        rob_idx_value=0x34,
        rob_idx_is_former=0,
        entrance=0x05,
        vaddr=0x1234,
    )

    # unknown channel / unknown field / missing identity fields
    with pytest.raises(UnknownTransactionFieldError, match="bogus_channel"):
        env.request(bogus_channel={"x": 1})
    with pytest.raises(UnknownTransactionFieldError, match="bogus_field"):
        env.request(
            pipe_in={
                "valid": 1,
                "entrance": 0x05,
                "uop_robIdx_flag": 0,
                "uop_robIdx_value": 0,
                "uop_robIdx_isFormer": 0,
                "vaddr": 0,
                "bogus_field": 1,
            }
        )
    with pytest.raises(MissingTransactionFieldError, match="entrance"):
        env.request(pipe_in={"valid": 1})

    # complete flat request requires every drivable port and rejects unknown/output/clock
    missing_valid = _without(req.inputs, "io_pipeIn_valid")
    with pytest.raises(MissingTransactionFieldError, match="io_pipeIn_valid"):
        env.request(inputs=missing_valid)
    unknown = dict(req.inputs)
    unknown["io_unknown_extra"] = 1
    with pytest.raises(UnknownTransactionFieldError, match="io_unknown_extra"):
        env.request(inputs=unknown)
    with pytest.raises(IllegalDriveError, match="io_pipeOut_valid"):
        env.request(inputs={**req.inputs, "io_pipeOut_valid": 1})
    with pytest.raises(ClockOwnershipError, match="clock"):
        env.request(inputs={**req.inputs, "clock": 1})

    # width/range validation and explicit identity binding
    with pytest.raises(ValueRangeError, match="io_pipeIn_bits_entrance"):
        env.request(base=req, pipe_in={"entrance": 0x100})
    identity_req = env.request(base=req, identity=req.identity())
    assert identity_req.identity() == req.identity()
    with pytest.raises(IllegalInputDomainError, match="identity"):
        env.request(
            base=req,
            identity={
                "rob_idx_flag": 1,
                "rob_idx_value": 0x35,
                "rob_idx_is_former": 0,
                "entrance": 0x05,
                "vaddr": 0x1234,
            },
        )

    # inferred producer domain: grant without marker is rejected; explicit
    # check_domain=False remains available only for explicit domain-gap probes.
    with pytest.raises(IllegalInputDomainError, match="rrBankConflictFastReplayGrant"):
        env.request(base=req, pipe_in={"rrBankConflictFastReplayGrant": 1})
    allowed_probe = env.request(
        base=req,
        pipe_in={"rrBankConflictFastReplayGrant": 1},
        check_domain=False,
    )
    assert allowed_probe.inputs["io_pipeIn_bits_rrBankConflictFastReplayGrant"] == 1
    marker_and_grant = env.request(
        base=req,
        pipe_in={
            "rrBankConflictFastReplay": 1,
            "rrBankConflictFastReplayGrant": 1,
        },
    )
    assert marker_and_grant.inputs["io_pipeIn_bits_rrBankConflictFastReplay"] == 1
    assert marker_and_grant.inputs["io_pipeIn_bits_rrBankConflictFastReplayGrant"] == 1

    # unconfirmed residuals must stay visible (derive mode, inferred/open basis).
    residuals = env.legal_domain_residuals()
    assert residuals and any("OBS-15" in item for item in residuals)
    assert any("OBS-13" in item for item in residuals)
    await env.finish()


async def test_api_minimal_expectations_are_fixed_independent_and_documented(env):
    writeback = env.minimal_legal_expectation("writeback")
    pipe_out = env.minimal_legal_expectation("pipe_out")
    assert writeback.name == "minimal_legal_writeback"
    assert writeback.pipe_out_valid == 0 and not writeback.pipe_out
    assert writeback.comb["io_ldout_toRob_valid"] == 1
    assert writeback.comb["io_lqWrite_valid"] == 1
    assert writeback.comb["io_exceptionInfo_valid"] == 1
    assert writeback.comb["io_ldout_toIntRf_bits_pdest"] == 0xA5
    assert writeback.comb["io_vldS3WakeUp_pdest"] == 0x25
    assert "inferred/open" in writeback.basis
    assert writeback.open_residuals

    assert pipe_out.name == "minimal_legal_pipe_out"
    assert pipe_out.pipe_out_valid == 1
    assert pipe_out.comb["io_ldout_toRob_valid"] == 0
    assert pipe_out.comb["io_lqWrite_valid"] == 0
    assert pipe_out.comb["io_cancel"] == 1
    assert pipe_out.pipe_out["io_pipeOut_bits_entrance"] == 0x05
    assert pipe_out.pipe_out["io_pipeOut_bits_vaddr"] == 0x1234
    assert pipe_out.pipe_out["io_pipeOut_bits_shouldWakeup"] == 1
    assert pipe_out.pipe_out["io_pipeOut_bits_writebackDependOnTail"] == 1
    assert "inferred/open" in pipe_out.basis
    assert pipe_out.open_residuals

    # The module-level criteria factory does not depend on a DUT instance.
    assert minimal_legal_expectation("writeback") == writeback
    assert minimal_legal_expectation("pipe_out") == pipe_out
    with pytest.raises(UnknownTransactionFieldError):
        minimal_legal_expectation("not-a-kind")
    await env.finish()


async def test_api_issue_accept_complete_and_submit_semantics(env):
    await env.reset()
    request = env.minimal_legal_request("writeback")

    issued = await env.issue(request)
    assert issued.state == "issued"
    assert issued.pipe_in_offered is True
    assert issued.identity == request.identity()
    assert issued.fast_replay_offered is False
    assert issued.fast_replay_accepted is False
    with pytest.raises(TransactionProtocolError, match="before accept"):
        env.response(issued)

    accepted = await env.accept(issued)
    assert accepted.accepted is True
    assert accepted.pipe_in_offered is True
    assert accepted.cancelled is True  # pipeIn offered, cancel_T=0 => no pipeOut response
    assert accepted.completed is False
    assert accepted.idle_cycle is False
    assert accepted.pipe_out_valid == 0
    assert accepted.edge_outputs["io_pipeOut_valid"] == 0
    env.check_expectation(accepted, env.minimal_legal_expectation("writeback"))

    response = env.complete(accepted)
    assert response.state == "cancelled"
    assert response.completed is False and response.cancelled is True
    assert response.pipe_out_valid == 0 and not response.pipe_out
    assert response.comb_output("io_ldout_toRob_valid") == 1
    assert response.identity == request.identity()
    assert env.response(response) is response
    assert env.response(accepted) is response
    counters = env.api_ledger.counters()
    assert counters == {
        "offered": 1,
        "accepted": 1,
        "completed": 0,
        "cancelled": 1,
        "idle": 0,
        "outstanding": 0,
    }

    # submit() = issue + accept + complete for the minimal pipeOut completion.
    pipe_request = env.minimal_legal_request("pipe_out")
    result = await env.submit(pipe_request)
    assert result.state == "completed"
    assert result.accepted is True and result.completed is True
    assert result.cancelled is False and result.idle_cycle is False
    assert result.pipe_out_valid == 1
    assert result.pipe_out_field("io_pipeOut_bits_entrance") == 0x05
    assert result.pipe_out_field("io_pipeOut_bits_vaddr") == 0x1234
    assert result.pipe_out_field("io_pipeOut_bits_shouldWakeup") == 1
    assert result.identity == pipe_request.identity()
    env.check_expectation(result, env.minimal_legal_expectation("pipe_out"))
    counters = env.api_ledger.counters()
    assert counters["offered"] == 2
    assert counters["accepted"] == 2
    assert counters["completed"] == 1
    assert counters["cancelled"] == 1
    assert counters["outstanding"] == 0

    # Explicit zero template is a complete legal idle request (idle_cycle).
    idle_request = env.request()
    idle_response = await env.submit(idle_request)
    assert idle_response.state == "idle"
    assert idle_response.idle_cycle is True
    assert idle_response.pipe_out_valid == 0
    status = await env.finish()
    assert status["api"]["offered"] == 3
    assert status["api"]["idle"] == 1
    assert status["api"]["outstanding"] == 0
    assert status["pipeout"]["outstanding"] == 0


async def test_api_protocol_rejections_and_unresolved_finish(env):
    await env.reset()
    request = env.minimal_legal_request("writeback")

    # issue requires a typed request, not a raw mapping
    with pytest.raises(TransactionProtocolError, match="LoadUnitS3Request"):
        await env.issue(env.idle())

    issued = await env.issue(request)
    with pytest.raises(TransactionProtocolError, match="accept"):
        await env.accept(env.idle())
    accepted = await env.accept(issued)
    with pytest.raises(TransactionProtocolError, match="already accepted"):
        await env.accept(issued)

    # accepted but unread response blocks finish (no auto-response/no auto-clear)
    with pytest.raises(TransactionProtocolError, match="unresolved API transactions"):
        await env.finish()

    response = env.complete(accepted)
    assert response.state == "cancelled"
    status = await env.finish()
    assert status["api"]["outstanding"] == 0

    # issued-but-not-accepted blocks finish through pending driver ownership
    issued_unaccepted = await env.issue(env.minimal_legal_request("pipe_out"))
    assert issued_unaccepted.pipe_in_offered is True
    with pytest.raises(RuntimeError, match="not consumed before finish"):
        await env.finish()
    accepted_unaccepted = await env.accept(issued_unaccepted)
    env.complete(accepted_unaccepted)
    status = await env.finish()
    assert status["api"]["completed"] == 1
    assert status["pipeout"]["outstanding"] == 0
