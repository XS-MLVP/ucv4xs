"""Self-checks for the LoadUnitS1 basic transaction API.

Every test is marked selftest + envcheck: these checks exercise transaction
validation, the legal-domain boundary, the independent minimal oracle and the
offer/accept/cancel/response/finish lifecycle itself.  They never grant DUT
functional scenario credit; real basic API scenario tests belong to the later
basic_api_functional_test stage.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from transactions import (
    CsrTriggerSlot,
    CycleRequest,
    ExpectationRequiredError,
    FieldRangeError,
    FieldTypeError,
    IllegalInputError,
    MissingFieldError,
    PipeInRequest,
    TlbResponse,
    TransactionError,
    UnknownFieldError,
)


def _tlb_fields(**overrides):
    fields = TlbResponse.idle().as_dict()
    fields.update(overrides)
    return fields


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_transaction_field_validation():
    """Unknown, missing, wrong-type and out-of-range fields are rejected."""

    idle_fields = PipeInRequest.idle().as_dict()

    missing = dict(idle_fields)
    missing.pop("valid")
    with pytest.raises(MissingFieldError, match="missing fields"):
        PipeInRequest(missing)

    unknown = dict(idle_fields)
    unknown["bogus_field"] = 0
    with pytest.raises(UnknownFieldError, match="unknown fields"):
        PipeInRequest(unknown)

    wrong_type = dict(idle_fields)
    wrong_type["valid"] = "1"
    with pytest.raises(FieldTypeError, match="must be an integer"):
        PipeInRequest(wrong_type)

    wide = dict(idle_fields)
    wide["vaddr"] = 1 << 50
    with pytest.raises(FieldRangeError, match="does not fit"):
        PipeInRequest(wide)

    slot = CsrTriggerSlot.idle().as_dict()
    slot.pop("matchType")
    with pytest.raises(MissingFieldError, match="missing fields"):
        CsrTriggerSlot(slot)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_rejects_illegal_domain_and_conflicting_requests(env):
    """Legal-domain assertions and conflicting requests fail before driving."""

    await env.reset()
    tick_before = env.backend.tick
    base = CycleRequest.idle()

    # Source assertion (inferred): valid=1 & noQuery=0 requires tlbResp.valid=1.
    bad_tlb = dict(PipeInRequest.idle().as_dict())
    bad_tlb.update({"valid": 1, "noQuery": 0})
    with pytest.raises(IllegalInputError, match="tlbResp.valid"):
        await env.offer(replace(base, pipe_in=PipeInRequest(bad_tlb)))

    # Source assertion (inferred): valid=1 & uncacheReplay=1 & ~kill requires
    # uncacheBypassResp.valid=1.
    bad_bypass = dict(PipeInRequest.idle().as_dict())
    bad_bypass.update({"valid": 1, "noQuery": 1, "uncacheReplay": 1})
    with pytest.raises(IllegalInputError, match="uncacheBypassResp.valid"):
        await env.offer(replace(base, pipe_in=PipeInRequest(bad_bypass)))

    # A valid=0 cycle is not an offer; callers must use cycle()/drain().
    with pytest.raises(TransactionError, match="requires pipeIn.valid=1"):
        await env.offer(base)

    # Outside the minimal oracle scope and no explicit expected supplied.
    non_minimal = replace(
        base,
        pipe_in=PipeInRequest(
            {**PipeInRequest.idle().as_dict(), "valid": 1, "noQuery": 1,
             "unalignHead": 1}
        ),
    )
    with pytest.raises(ExpectationRequiredError, match="outside the minimal"):
        await env.offer(non_minimal)

    # Conflicting expectation: accepted request cannot declare pipeOutValid=0.
    minimal = CycleRequest.minimal_legal(vaddr=0x1000, paddr=0xAB000)
    with pytest.raises(TransactionError, match="conflicting expectation"):
        await env.offer(minimal, expected={"io_pipeOut_valid": 0})

    assert env.backend.tick == tick_before


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_minimal_offer_lifecycle_and_finish(env):
    """Minimal legal noQuery transaction: offer, accept, response, finish."""

    await env.reset()
    tlb = TlbResponse(
        _tlb_fields(
            valid=0,
            miss=0,
            fullva=0x1234_5678_9ABC_DEF0,
            gpaddr_0=0x0FED_CBA9_8765_4321,
            isForVSnonLeafPTE=1,
            excp_0_vaNeedExt=1,
            excp_0_isHyper=0,
            excp_0_gpf_ld=1,
            excp_0_pf_ld=1,
            excp_0_af_ld=1,
        )
    )
    request = CycleRequest.minimal_legal(
        vaddr=0x1000, paddr=0xAB000, mask=0x3, fullva=0x55, tlb_resp=tlb
    )
    # Transaction layer covers the complete non-clock input surface.
    assert set(request.to_port_map()) | {"reset"} == set(env.idle_inputs())

    tick_before = env.backend.tick
    outcome = await env.offer(request)
    assert env.backend.tick > tick_before
    assert outcome.uid == 0
    assert outcome.offered is True
    assert outcome.accepted is True
    assert outcome.cancelled is False
    assert outcome.completed is True
    response = outcome.response
    assert response.valid == 1
    assert response.paddr == 0xAB000
    assert response.vaddr == 0x1000
    assert response.uop_trigger == 0xF
    assert response.tlbAccessResult == 1
    assert response.pbmt == 0
    assert response.fullva == 0x1234_5678_9ABC_DEF0
    assert response.gpaddr == 0x0FED_CBA9_8765_4321
    assert response.isForVSnonLeafPTE == 1
    assert response.tlbException_vaNeedExt == 1
    assert response.tlbException_isHyper == 0
    # tlbHit=0 because noQuery=1: generated exception bits stay clear even
    # though excp_0_*_ld bits are set.
    assert response.uop_exceptionVec_13 == 0
    assert response.uop_exceptionVec_5 == 0
    assert response.uop_exceptionVec_21 == 0
    assert response.uop_exceptionVec_3 == 0
    assert outcome.snapshot["io_dataPathMeta_valid"] == 1
    assert outcome.snapshot["io_dataPathMeta_bits_bankOffset"] == 0
    assert outcome.snapshot["io_dcacheKill"] == 0
    assert outcome.snapshot["io_uncacheForwardKill"] == 0
    assert outcome.snapshot["io_tlbPAddr"] == 0xAB000
    assert outcome.snapshot["io_dcachePAddr"] == 0xAB000

    status = await env.finish()
    assert status.cycles_checked == 1
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.cancelled == 0
    assert status.outstanding == ()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_idle_drain_and_payload_hold(env):
    """Drain emits an empty cycle: control outputs checked, payload holds."""

    await env.reset()
    offer = await env.offer(
        CycleRequest.minimal_legal(vaddr=0x1000, paddr=0xAB000)
    )
    assert offer.completed is True

    drain = await env.drain()
    assert drain.offered is False
    assert drain.accepted is False
    assert drain.cancelled is False
    assert drain.completed is False
    assert drain.response.valid == 0
    assert drain.snapshot["io_dataPathMeta_valid"] == 0
    assert drain.snapshot["io_tlbReqKill"] == 1
    assert drain.snapshot["io_dcacheKill"] == 1
    assert drain.snapshot["io_sqForwardKill"] == 1
    assert drain.snapshot["io_sbufferForwardKill"] == 1
    assert drain.snapshot["io_uncacheForwardKill"] == 1
    # S1-REG: empty cycle holds previous payload.
    assert drain.snapshot["io_pipeOut_bits_paddr"] == 0xAB000
    assert drain.snapshot["io_pipeOut_bits_vaddr"] == 0x1000

    status = await env.finish()
    assert status.cycles_checked == 2
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.cancelled == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_cancelled_lifecycle_and_payload_write(env):
    """A redirect-killed offer is cancelled (not accepted/completed) yet writes payload."""

    await env.reset()
    redirect_fields = {
        "valid": 1,
        "level": 1,
        "robIdx_flag": 0,
        "robIdx_value": 0,
        "robIdx_isFormer": 0,
    }
    from transactions import RedirectRequest

    request = replace(
        CycleRequest.minimal_legal(vaddr=0x2000, paddr=0xCD000),
        redirect=RedirectRequest(redirect_fields),
    )
    expected = {
        "io_pipeOut_valid": 0,
        "io_tlbReqKill": 1,
        "io_dcacheKill": 1,
        "io_sqForwardKill": 1,
        "io_sbufferForwardKill": 1,
        "io_uncacheForwardKill": 1,
        "io_dataPathMeta_valid": 0,
        "io_pipeOut_bits_paddr": 0xCD000,
        "io_pipeOut_bits_vaddr": 0x2000,
    }
    outcome = await env.offer(request, expected=expected)
    assert outcome.offered is True
    assert outcome.accepted is False
    assert outcome.cancelled is True
    assert outcome.completed is False
    assert outcome.response.valid == 0
    assert outcome.response.paddr == 0xCD000
    assert outcome.response.vaddr == 0x2000

    status = await env.finish()
    assert status.offered == 1
    assert status.cancelled == 1
    assert status.accepted == 0
    assert status.completed == 0
    assert status.outstanding == ()
