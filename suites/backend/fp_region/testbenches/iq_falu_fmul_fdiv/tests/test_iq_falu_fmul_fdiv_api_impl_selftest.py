"""Transaction API implementation self-checks (``@pytest.mark.selftest``).

These validate the *admission and event semantics* of the shared transaction
API: strict construction, unknown/missing field rejection, and the distinct
request / accept / issue-response / end events.  They are infrastructure
credit only and do not claim that the broader functional scenarios have been
verified.  A legal single-entry transaction is checked against the input
history and confirmed direct egress fields; end is exercised with the confirmed
asynchronous reset rather than presupposing an open response-channel or flush
semantic.
"""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env import EnqRequest, ResponseOutcome, ResponseRequest
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.transactions import (IllegalDispatchError, MissingFieldError,
                              TransactionFieldError, UnknownFieldError)

FULL_PAYLOAD = {
    "fuType": 1 << 14,
    "opcode": 0x123,
    "src12Rev": 1,
    "srcType_0": 0b0101,
    "srcType_1": 0b0010,
    "srcType_2": 0b0001,
    "uopIdx": 1,
    "lastUop": 1,
    "fpWen": 1,
    "frm": 3,
    "fflagsWen": 1,
    "latency": 2,
    "robIdx_flag": 1,
    "robIdx_value": 0x42,
    "robIdx_isFormer": 0,
    "chanelIdx": 3,
    "psrc_0": 0x21,
    "psrc_1": 0x22,
    "psrc_2": 0x23,
    "pdest": 0x11,
    "srcState_0": 1,
    "srcState_1": 1,
    "srcState_2": 1,
}


@pytest.mark.selftest
def test_strict_builder_accepts_full_legal_transaction():
    request = EnqRequest.from_fields(FULL_PAYLOAD, tag="strict")
    assert request.tag == "strict"
    assert request.as_bits()["valid"] == 1
    assert request.direct_payload()["pdest"] == 0x11
    assert request.rob_tag() == (1, 0x42, 0)


@pytest.mark.selftest
def test_strict_builder_rejects_unknown_and_missing_fields():
    with pytest.raises(UnknownFieldError):
        EnqRequest.from_fields({**FULL_PAYLOAD, "no_such_port": 1})
    incomplete = dict(FULL_PAYLOAD)
    del incomplete["pdest"]
    with pytest.raises(MissingFieldError):
        EnqRequest.from_fields(incomplete)
    with pytest.raises(TransactionFieldError):
        EnqRequest.from_fields({**FULL_PAYLOAD, "opcode": 1 << 12})
    with pytest.raises(TransactionFieldError):
        EnqRequest.from_fields({**FULL_PAYLOAD, "srcState_0": 2})


@pytest.mark.selftest
def test_response_request_validates_channel_and_conflicts():
    ResponseRequest(channel="is0", success=1, target="t")
    ResponseRequest(channel="ex1", fail=1, src_cancel=(1, 0, 1), target="t")
    with pytest.raises(TransactionFieldError):
        ResponseRequest(channel="bogus", success=1)
    with pytest.raises(TransactionFieldError):
        ResponseRequest(channel="is0", success=1, fail=1)
    with pytest.raises(TransactionFieldError):
        ResponseRequest(channel="is0", success=1, src_cancel=(1, 0))


@pytest.mark.selftest
async def test_request_accept_issue_end_lifecycle(iq_falu_fmul_fdiv__env):
    """request -> accept -> issue response -> end (reset) with independent expected."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest.from_fields(FULL_PAYLOAD, tag="life")
        env.issue_monitor.clear()

        outcome = await env.request(request)
        assert outcome.accepted is True
        assert outcome.masked is False
        assert outcome.event == "accept"
        assert outcome.entry is not None
        assert env.is_live(outcome.entry)
        assert outcome.occupancy == env.current_occupancy() == 1

        # Acceptance is not the issue response: observe the DUT's issue event
        # and compare it against the input history, never the egress itself.
        await env.wait(1)
        fired = [sample for sample in env.take_issues() if sample.valid]
        assert len(fired) == 1, f"expected one issue, observed {len(fired)}"
        env.checker.check_issue(request, fired[0])
        assert env.is_live(outcome.entry) is True
        assert env.current_occupancy() == 1

        # End is a later, confirmed reset effect; no residual issue afterwards.
        await env.reset()
        assert env.current_occupancy() == 0
        assert env.is_live(outcome.entry) is False
        await env.wait(1)
        assert [sample for sample in env.take_issues() if sample.valid] == []


@pytest.mark.selftest
async def test_response_is_distinct_from_accept(iq_falu_fmul_fdiv__env):
    """A writeback response is not acceptance; an un-issued target is untouched."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        not_ready = EnqRequest.from_fields(
            {**FULL_PAYLOAD, "srcState_0": 0, "srcState_1": 0, "srcState_2": 0},
            tag="nr")
        outcome = await env.request(not_ready)
        assert outcome.accepted is True
        assert env.current_occupancy() == 1

        await env.wait(2)
        assert [sample for sample in env.take_issues() if sample.valid] == []

        result = await env.respond(ResponseRequest(channel="is0", success=1,
                                                  target="nr"))
        assert isinstance(result, ResponseOutcome)
        assert result.occupancy_before == 1
        assert result.occupancy_after == 1
        assert result.ended is False
        assert env.current_occupancy() == 1


@pytest.mark.selftest
async def test_request_rejects_bad_slot_and_type(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest.from_fields(FULL_PAYLOAD, tag="bad")
        with pytest.raises(TypeError):
            await env.request(object())
        with pytest.raises(ValueError):
            await env.request(request, slot=2)


@pytest.mark.selftest
async def test_request_rejects_offer_outside_dispatch_capacity(iq_falu_fmul_fdiv__env):
    """The API enforces the producer's out_canAccept admission hypothesis."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest.from_fields(FULL_PAYLOAD, tag="cap")
        original = env.can_accept
        env.can_accept = lambda: False
        try:
            with pytest.raises(IllegalDispatchError):
                await env.request(request, enforce_capacity=True)
            assert env.current_occupancy() == 0
        finally:
            env.can_accept = original
