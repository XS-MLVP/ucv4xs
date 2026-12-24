"""Basic transaction-API functional tests on the real native DUT.

Each node drives only the documented dispatch-level transaction API
(``Env.request`` / ``Env.respond`` / ``Env.reset``) and checks the accepted
entry history against the DUT's *first* egress issue on the contract rising
edge, with a bounded observation window and an explicit completion event.

Expected values come from the driver's accepted ``EnqRequest`` history and the
independent ``HistoryModel``; the DUT's own outputs are never read to build an
expectation.  Fields whose meaning is still open are deliberately excluded:
the writeback ``issuedTimer``->channel mapping (``OPEN-RESP-01``), the flush
``level``/``isFormer`` containment semantics (``OPEN-FLUSH-01``), the bypass
encodings (``OPEN-BYPASS-01``) and ``lastUop``/``srcType[3]``
(``OPEN-OBS-01``).  A scenario association here means the stated behaviour was
exercised against the frozen RTL, not that the open contracts were closed.
"""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env import EnqRequest, ResponseRequest


def _fields(**overrides) -> dict[str, int]:
    """A full, width-legal, all-sources-ready enqueue payload."""
    data = {
        "fuType": 0x0000_4001,
        "opcode": 0x123,
        "src12Rev": 1,
        "srcType_0": 0b0101,
        "srcType_1": 0b0010,
        "srcType_2": 0b0001,
        "uopIdx": 5,
        "lastUop": 1,
        "fpWen": 1,
        "frm": 5,
        "fflagsWen": 1,
        "latency": 6,
        "robIdx_flag": 1,
        "robIdx_value": 0x5A,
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
    data.update(overrides)
    return data


async def _accept_and_first_issue(env, request: EnqRequest, *, window: int = 6):
    """Offer one request, then return the bounded set of valid issue samples.

    The acceptance/history obligation is checked here; the caller owns the
    independent field comparison so each scenario can assert its own contract.
    """
    env.issue_monitor.clear()
    outcome = await env.request(request)
    assert outcome.accepted is True, f"{request.tag!r} was not accepted"
    assert outcome.masked is False, f"{request.tag!r} was unexpectedly masked"
    assert outcome.event == "accept"
    assert outcome.entry is not None
    assert env.model.occupancy() == env.current_occupancy() == outcome.occupancy
    await env.wait(window)
    fired = [sample for sample in env.take_issues() if sample.valid]
    return outcome, fired


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-01")
async def test_api_single_enqueue_accept_and_first_issue(iq_falu_fmul_fdiv__env):
    """A legal entry is accepted once, issues once, then ends at reset."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        assert env.current_occupancy() == 0
        request = EnqRequest.from_fields(_fields(), tag="api-enq01")
        outcome, fired = await _accept_and_first_issue(env, request)
        assert outcome.occupancy == 1
        assert len(fired) == 1, f"expected exactly one issue, observed {len(fired)}"
        env.checker.check_issue(request, fired[0])

        # The identity must not issue again inside a bounded window; the issued
        # entry stays outstanding until a confirmed end event (reset).
        await env.wait(6)
        assert [sample for sample in env.take_issues() if sample.valid] == []
        assert env.current_occupancy() == 1

        await env.reset()
        assert env.current_occupancy() == 0
        assert env.is_live(outcome.entry) is False


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-01")
async def test_api_issue_payload_fields_match_input(iq_falu_fmul_fdiv__env):
    """Every confirmed direct field egresses unchanged, including wide bits."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        payload = _fields(
            fuType=(1 << 23) | (1 << 14) | 0x5,
            opcode=0xABC,
            src12Rev=1,
            srcType_0=0b1001,
            srcType_1=0b0110,
            srcType_2=0b0011,
            uopIdx=6,
            lastUop=1,
            fpWen=1,
            frm=7,
            fflagsWen=1,
            latency=7,
            robIdx_flag=1,
            robIdx_value=0xE7,
            robIdx_isFormer=1,
            chanelIdx=5,
            psrc_0=0xA1,
            psrc_1=0xB2,
            psrc_2=0xC3,
            pdest=0xD4,
        )
        request = EnqRequest.from_fields(payload, tag="api-payload01")
        _, fired = await _accept_and_first_issue(env, request)
        assert len(fired) == 1, f"expected one issue, observed {len(fired)}"
        assert fired[0].direct_payload() == request.direct_payload()
        env.checker.check_issue(request, fired[0])


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-03")
async def test_api_flush_same_cycle_masks_enqueue(iq_falu_fmul_fdiv__env):
    """A same-cycle flush masks the offer without disturbing a non-matching entry.

    Only the confirmed masking and non-match survival are asserted; the
    ``level``/``isFormer`` containment formula stays ``OPEN-FLUSH-01``.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        resident = EnqRequest.from_fields(
            {**_fields(robIdx_value=0x11, pdest=0x31, psrc_0=0x41),
             "srcState_1": 0, "srcState_2": 0},
            tag="api-flush-resident",
        )
        accepted = await env.request(resident, slot=1)
        assert accepted.accepted is True
        assert env.current_occupancy() == 1

        env.issue_monitor.clear()
        masked = EnqRequest.from_fields(
            _fields(robIdx_value=0x22, pdest=0x32, psrc_0=0x42),
            tag="api-flush-masked",
        )
        outcome = await env.request(masked, slot=0, flush=True)
        assert outcome.masked is True
        assert outcome.accepted is False
        assert outcome.entry is None
        assert env.current_occupancy() == 1

        await env.wait(4)
        assert [sample for sample in env.take_issues() if sample.valid] == []
        assert env.is_live(accepted.entry) is True


@pytest.mark.api
@pytest.mark.scenario("S-RESET-01")
async def test_api_reset_clears_outstanding_entries(iq_falu_fmul_fdiv__env):
    """Asynchronous reset zeroes the issued queue and blocks residual issue."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = EnqRequest.from_fields(_fields(robIdx_value=0x33), tag="api-reset01")
        outcome = await env.request(request)
        assert outcome.accepted is True
        await env.wait(3)
        assert env.current_occupancy() == 1

        await env.reset()
        assert env.current_occupancy() == 0
        assert env.can_accept() is True
        assert int(getattr(env, "dut").out_deq_0_valid.value) == 0
        assert int(
            getattr(env, "dut")
            .out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid
            .value) == 0
        assert env.is_live(outcome.entry) is False

        await env.wait(2)
        assert [sample for sample in env.take_issues() if sample.valid] == []


@pytest.mark.api
@pytest.mark.scenario("S-RESET-02")
async def test_api_reset_release_accepts_and_issues_new_identity(iq_falu_fmul_fdiv__env):
    """After reset the first legal entry is accepted and issues once; old is gone."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        old = EnqRequest.from_fields(
            _fields(robIdx_value=0x44, pdest=0x35, psrc_0=0x45), tag="api-reset-old")
        old_outcome = await env.request(old)
        assert old_outcome.accepted is True
        await env.reset()
        assert env.current_occupancy() == 0

        request = EnqRequest.from_fields(
            _fields(robIdx_value=0x66, pdest=0x36, psrc_0=0x46), tag="api-reset-new")
        outcome, fired = await _accept_and_first_issue(env, request)
        assert len(fired) == 1, f"expected one post-reset issue, observed {len(fired)}"
        env.checker.check_issue(request, fired[0])
        assert env.is_live(old_outcome.entry) is False
        assert env.is_live(outcome.entry) is True


@pytest.mark.api
@pytest.mark.scenario("S-RESP-03")
async def test_api_response_does_not_release_unissued_entry(iq_falu_fmul_fdiv__env):
    """A writeback response never releases a target that was not issued."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        not_ready = EnqRequest.from_fields(
            {**_fields(robIdx_value=0x77, pdest=0x37, psrc_0=0x47),
             "srcState_0": 0, "srcState_1": 0, "srcState_2": 0},
            tag="api-unissued",
        )
        outcome = await env.request(not_ready)
        assert outcome.accepted is True
        env.issue_monitor.clear()
        await env.wait(3)
        assert [sample for sample in env.take_issues() if sample.valid] == []

        result = await env.respond(
            ResponseRequest(channel="is0", success=1, target="api-unissued"))
        assert result.occupancy_before == 1
        assert result.occupancy_after == 1
        assert result.ended is False
        assert env.current_occupancy() == 1
        assert env.is_live(outcome.entry) is True
