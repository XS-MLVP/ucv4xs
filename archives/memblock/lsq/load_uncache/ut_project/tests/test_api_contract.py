"""Transaction API and independent minimal-oracle self-checks (stage 9).

These tests validate the transaction API boundary and its independent
minimal expected values.  The env wiring cases are @pytest.mark.selftest
facility self-checks (not DUT functional pass credit); real basic API DUT
scenarios are added in the following stage.
"""

from dataclasses import replace

import pytest

from checker import (
    AgentLedger,
    AgentLedgerError,
    classify_request,
    expected_bypass_fields,
    expected_exception_fields,
    expected_mmio_busy,
    expected_uncache_req_fields,
    redirect_covers_request,
)
from env import (
    AcceptanceTimeout,
    AgentLedgerError as EnvAgentLedgerError,
    ObligationError,
    TransactionValidationError,
)
from transactions import (
    REQ_EXCEPTION_FIELDS,
    ReqLanePayload,
    make_minimal_redirect,
    make_minimal_request,
    parse_req_lane,
    parse_redirect,
    parse_uncache_id_resp,
    validate_legal_request,
)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_payload_parsing_rejects_missing_extra_and_width():
    with pytest.raises(TransactionValidationError, match="shape mismatch"):
        parse_req_lane({"valid": 1})
    with pytest.raises(TransactionValidationError, match="extra"):
        parse_redirect(
            {
                "valid": 1,
                "bits_level": 0,
                "bits_robIdx_flag": 0,
                "bits_robIdx_value": 0,
                "bits_robIdx_isFormer": 0,
                "bogus": 1,
            }
        )
    with pytest.raises(TransactionValidationError, match="does not fit width"):
        parse_uncache_id_resp({"valid": 1, "bits_mid": 128, "bits_sid": 0})
    with pytest.raises(TransactionValidationError, match="does not fit width"):
        parse_req_lane(
            replace(
                make_minimal_request(
                    rob_idx_value=1, lq_idx_value=2, paddr=0x1000, nc=True
                ),
                bits_paddr=1 << 48,
            )
        )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_minimal_request_domain_and_filter_predicate():
    req = make_minimal_request(
        rob_idx_value=3,
        lq_idx_value=5,
        paddr=0x1234,
        nc=True,
        fullva=0x0000_0001_0000_1234,
        gpaddr=0x0000_0002_0000_0040,
        is_hyper=1,
        is_for_vsnonleaf_pte=1,
    )
    assert validate_legal_request(req) == req
    assert classify_request(req).admitted

    with pytest.raises(TransactionValidationError, match="exactly one"):
        make_minimal_request(
            rob_idx_value=1, lq_idx_value=2, paddr=0x1000, nc=True, mmio=True
        )
    both = replace(req, bits_mmio=1)
    with pytest.raises(TransactionValidationError, match="unconfirmed"):
        validate_legal_request(both)
    assert classify_request(both).reason == "deferred_nc_mmio_both"
    neither = replace(req, bits_nc=0, bits_mmio=0)
    with pytest.raises(TransactionValidationError, match="filtered"):
        validate_legal_request(neither)
    assert classify_request(neither).reason == "filter_no_nc_mmio"

    for field_name in REQ_EXCEPTION_FIELDS:
        filtered = replace(req, **{field_name: 1})
        decision = classify_request(filtered)
        assert not decision.admitted
        assert decision.reason == "filter_exception"
        with pytest.raises(TransactionValidationError, match="exception"):
            validate_legal_request(filtered)

    need_rep = replace(req, bits_rep_info_need_rep=1, bits_rep_info_cause_0=0)
    assert classify_request(need_rep).reason == "filter_need_rep"
    with pytest.raises(TransactionValidationError, match="need_rep"):
        validate_legal_request(need_rep)
    assert classify_request(
        replace(req, bits_rep_info_need_rep=1, bits_rep_info_cause_0=1)
    ).admitted

    redirect = make_minimal_redirect(
        rob_idx_value=req.bits_uop_robIdx_value,
        rob_idx_flag=req.bits_uop_robIdx_flag,
        rob_idx_is_former=req.bits_uop_robIdx_isFormer,
    )
    assert redirect_covers_request(redirect, req)
    assert classify_request(req, redirect=redirect).reason == "filter_redirect"
    unrelated = make_minimal_redirect(rob_idx_value=99)
    assert not redirect_covers_request(unrelated, req)
    assert classify_request(req, redirect=unrelated).admitted


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_independent_minimal_expected_fields():
    req = make_minimal_request(
        rob_idx_value=7,
        lq_idx_value=9,
        paddr=0x0000_0000_0000_1234,
        vaddr=0x3_FFFF_FFFF_FFFF,
        fullva=0x0000_0001_0000_1234,
        gpaddr=0x0000_0002_0000_0040,
        nc=True,
        is_hyper=1,
        is_for_vsnonleaf_pte=1,
    )
    request_fields = expected_uncache_req_fields(req)
    assert request_fields["bits_robIdx_value"] == 7
    assert request_fields["bits_addr"] == 0x1234
    assert request_fields["bits_vaddr"] == 0x3_FFFF_FFFF_FFFF
    assert request_fields["bits_cmd"] == 0
    assert request_fields["bits_nc"] == 1
    assert request_fields["bits_memBackTypeMM"] == 0
    assert "bits_mask" not in request_fields
    assert "bits_data" not in request_fields
    assert "bits_id" not in request_fields

    data = 0x0123_4567_89AB_CDEF
    bypass = expected_bypass_fields(req, data=data, error=1, nderr=0)
    assert bypass["s1_paddr"] == 0x1234
    assert bypass["s2_data"] == data | (data << 64)
    assert bypass["s2_derr"] == 1 and bypass["s2_nderr"] == 0

    exc = expected_exception_fields(req)
    assert exc["bits_vaddr"] == 0x0000_0001_0000_1234
    assert exc["bits_gpaddr"] == 0x0000_0002_0000_0040
    assert exc["bits_robIdx_value"] == 7
    assert exc["bits_isHyper"] == 1
    assert exc["bits_isForVSnonLeafPTE"] == 1
    assert all(exc[f"bits_exceptionVec_{bit}"] == 0 for bit in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23))
    assert expected_mmio_busy(0) == 0 and expected_mmio_busy(1) == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_agent_ledger_merge_overlap_and_out_of_range():
    ledger = AgentLedger()
    first = ledger.bind(1, 3, tick=10)
    second = ledger.bind(2, 3, tick=12)
    assert first is not None and second is not None
    assert len(ledger.bindings_for_sid(3)) == 2
    bindings = ledger.respond(3, 0xAA, error=1, nderr=0, tick=14)
    assert {binding.mid for binding in bindings} == {1, 2}
    assert all(binding.data == 0xAA for binding in bindings)
    with pytest.raises(AgentLedgerError, match="duplicate response"):
        ledger.respond(3, 0xBB, error=0, nderr=0, tick=16)
    with pytest.raises(AgentLedgerError, match="overlaps responded"):
        ledger.bind(3, 3, tick=18)
    ledger.release_mid(1, tick=20)
    ledger.release_mid(2, tick=20)
    assert ledger.bind(3, 3, tick=22) is not None
    assert ledger.bind(16, 1, tick=24) is None
    assert ledger.ignored_out_of_range == [(16, 1, 24)]
    assert ledger.respond(9, 0, 0, 0, tick=26) == ()
    assert ledger.unmatched_responses == [(9, 26)]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_minimal_nc_roundtrip_wiring(env):
    await env.reset()
    req = env.minimal_request(
        rob_idx_value=3,
        lq_idx_value=5,
        paddr=0x1234,
        fullva=0x0000_0001_0000_1234,
        gpaddr=0x0000_0002_0000_0040,
        nc=True,
        is_hyper=1,
        is_for_vsnonleaf_pte=1,
    )
    ticket = await env.offer_request(req)
    assert ticket.uid == 1 and ticket.lane == 0
    accepted = await env.accept_request(ticket.uid, timeout_cycles=30)
    assert accepted.uid == ticket.uid
    assert 0 <= accepted.mid <= 15
    assert accepted.payload["bits_nc"] == 1
    assert accepted.payload["bits_memBackTypeMM"] == 0
    binding = await env.bind_sid(accepted.mid, sid=4)
    assert binding.mid == accepted.mid and binding.sid == 4
    await env.return_response(4, data=0x0123_4567_89AB_CDEF, error=0, nderr=0)
    wakeup = await env.await_wakeup(ticket.uid, timeout_cycles=30)
    assert (wakeup.flag, wakeup.value) == (0, 5)
    outcome = await env.consume(ticket.uid, lane=0, timeout_cycles=30)
    data = 0x0123_4567_89AB_CDEF
    assert outcome.paddr == 0x1234
    assert outcome.data == data | (data << 64)
    assert outcome.nderr == 0 and outcome.derr == 0
    completion = await env.complete(ticket.uid, timeout_cycles=30)
    assert completion.mid == accepted.mid
    status = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert status["ledger"]["completed"] == 1
    assert status["ledger"]["outstanding"] == 0
    assert status["unexpected_events"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_minimal_mmio_roundtrip_wiring(env):
    await env.reset()
    env.set_rob_pending(flag=0, value=20, is_former=0)
    req = env.minimal_request(
        rob_idx_value=4, lq_idx_value=6, paddr=0x2000, mmio=True
    )
    ticket = await env.offer_request(req)
    accepted = await env.accept_request(ticket.uid, timeout_cycles=30)
    assert accepted.payload["bits_nc"] == 0
    assert accepted.payload["bits_memBackTypeMM"] == 1
    await env.bind_sid(accepted.mid, sid=5)
    await env.return_response(5, data=0xDEAD_BEEF, error=0, nderr=1)
    wakeup = await env.await_wakeup(ticket.uid, timeout_cycles=30)
    assert (wakeup.flag, wakeup.value) == (0, 6)
    outcome = await env.consume(ticket.uid, lane=1, timeout_cycles=30)
    assert outcome.paddr == 0x2000
    assert outcome.data == 0xDEAD_BEEF | (0xDEAD_BEEF << 64)
    assert outcome.nderr == 1 and outcome.derr == 0
    await env.complete(ticket.uid, timeout_cycles=30)
    status = await env.finish(timeout_cycles=30, observe_cycles=2)
    assert status["ledger"]["completed"] == 1
    assert status["unexpected_events"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_rejects_illegal_requests_without_driving(env):
    await env.reset()
    baseline_cycles = env.checker.observed_cycles
    with pytest.raises(TransactionValidationError, match="filter_no_nc_mmio"):
        await env.offer_request(
            ReqLanePayload(valid=1, bits_nc=0, bits_mmio=0)
        )
    with pytest.raises(TransactionValidationError, match="unconfirmed"):
        await env.offer_request(
            ReqLanePayload(valid=1, bits_nc=1, bits_mmio=1)
        )
    with pytest.raises(TransactionValidationError, match="exception"):
        await env.offer_request(
            replace(
                env.minimal_request(
                    rob_idx_value=1, lq_idx_value=2, paddr=0x1000, nc=True
                ),
                bits_uop_exceptionVec_3=1,
            )
        )
    assert baseline_cycles > 0  # reset advanced the clock through Execution
    assert env.checker.observed_cycles == baseline_cycles
    assert env.checker.ledger.counts().outstanding == 0
    with pytest.raises(ObligationError):
        await env.bind_sid(0, 0)
    with pytest.raises(ObligationError):
        await env.return_response(0, 0)
    with pytest.raises(EnvAgentLedgerError):
        await env.bind_sid(16, 0)
    await env.finish(timeout_cycles=5)
