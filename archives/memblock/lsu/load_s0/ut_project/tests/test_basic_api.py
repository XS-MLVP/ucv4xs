"""Real DUT basic transaction API functional tests for LoadUnitS0.

These tests use the public transaction API (offer/submit/receive/finish) on the
real native DUT.  Each case is tied to an existing verification scenario and
compares the first contractual pipeOut response against the independent fixed
answers in minimal_oracle.py.  They are DUT functional tests (marker api), not
environment self-checks.
"""

from __future__ import annotations

import pytest

from env.monitor import snapshot_value
from minimal_oracle import MINIMAL_LEGAL_CASES, get_minimal_case
from transactions import ResponseError


@pytest.mark.api
@pytest.mark.scenario("S-LANE-ENTR", "S-HANDSHAKE", "S-REG-PIPEOUT")
async def test_api_minimal_legal_transactions_accept_first_response_and_finish(env):
    """Offer each minimal legal lane request and compare its first pipeOut response."""
    await env.reset()
    reset_tick = env.processed_tick
    reset_snapshot = env.last_snapshot
    assert reset_snapshot is not None
    assert snapshot_value(reset_snapshot, "inputs.reset") == 1
    assert snapshot_value(reset_snapshot, "outputs.pipe_out.valid") == 0

    for index, case in enumerate(MINIMAL_LEGAL_CASES):
        handle = await env.offer(case.request.lane, case.request.as_dict(), uid=index)
        assert handle.accepted is True
        assert handle.lane == case.request.lane
        assert handle.source == case.request.source
        assert handle.uid == index
        assert handle.tick > reset_tick

        # Acceptance is a real valid&&ready event in the same-edge snapshot.
        accepted_snapshot = handle.snapshot
        assert snapshot_value(
            accepted_snapshot, f"inputs.{case.request.lane}.valid"
        ) == 1
        assert snapshot_value(
            accepted_snapshot, f"outputs.ready.{case.request.lane}"
        ) == 1

        # First contractual response: the registered pipeOut at the accepting edge.
        response = await env.receive(handle)
        assert response.valid == 1
        assert response.tick == handle.tick
        assert response.lane == case.request.lane
        assert response.source == case.request.source
        assert response.entrance == case.expected["entrance"]
        for field, expected in case.expected.items():
            actual = response.value(field)
            assert actual == expected, (
                f"{case.name} tick {response.tick}: field {field} "
                f"expected {expected:#x}, actual {actual:#x}"
            )

        # The response record is immutable and consumed exactly once.
        with pytest.raises(ResponseError, match="already received"):
            await env.receive(handle)

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary["outstanding"] == 0
    assert summary["accepted"] == summary["completed"]
    assert summary["accepted"] == {
        "unalign_tail": 1,
        "replay_hi": 1,
        "replay_lo": 1,
        "fast_replay": 1,
        "ldin": 1,
    }
    # finish(observe_cycles=2) advanced two idle edges; the checker verified
    # pipeOut.valid=0 on both, so no extra response follows the accepted set.
    assert env.last_snapshot is not None
    assert snapshot_value(env.last_snapshot, "outputs.pipe_out.valid") == 0


@pytest.mark.api
@pytest.mark.scenario("S-HANDSHAKE", "S-ARB-READY", "S-REG-PIPEOUT")
async def test_api_backpressured_request_is_accepted_only_after_ready(env):
    """Hold dcacheReq_ready=0, verify no acceptance, then release and compare."""
    await env.reset()
    case = get_minimal_case("ldin_min")
    await env.set_dcache_req_ready(0)

    task = env.submit(case.request.lane, case.request.as_dict(), uid=7)
    try:
        await env.advance_cycles(2)
        assert not task.done(), "request must not be accepted while dcacheReq_ready=0"
        blocked_summary = env.checker.summary()
        assert blocked_summary["accepted"][case.request.source] == 0
        assert blocked_summary["offered"][case.request.source] >= 1
        blocked_snapshot = env.last_snapshot
        assert blocked_snapshot is not None
        assert snapshot_value(blocked_snapshot, "inputs.dcache_req_ready") == 0
        assert snapshot_value(
            blocked_snapshot, f"outputs.ready.{case.request.lane}"
        ) == 0
        assert snapshot_value(blocked_snapshot, "outputs.pipe_out.valid") == 0

        await env.set_dcache_req_ready(1)
        handle = await task
        assert handle.accepted is True
        assert handle.source == case.request.source
        assert snapshot_value(
            handle.snapshot, f"outputs.ready.{case.request.lane}"
        ) == 1

        response = await env.receive(handle)
        assert response.valid == 1
        assert response.tick == handle.tick
        for field, expected in case.expected.items():
            actual = response.value(field)
            assert actual == expected, (
                f"{case.name} tick {response.tick}: field {field} "
                f"expected {expected:#x}, actual {actual:#x}"
            )
    finally:
        if not task.done():
            task.cancel()

    summary = await env.finish(timeout_cycles=6, observe_cycles=1)
    assert summary["outstanding"] == 0
    assert summary["accepted"] == summary["completed"]
    assert summary["accepted"]["ldin"] == 1


@pytest.mark.api
@pytest.mark.scenario("S-REG-PIPEOUT", "S-CLK-RESET", "S-LANE-ENTR")
async def test_api_reset_clears_pipeout_valid_and_next_request_is_single_cycle(env):
    """Check reset clears pipeOut.valid and a later accepted request is the only response."""
    await env.reset()
    first = get_minimal_case("replay_hi_min")
    handle = await env.offer(first.request.lane, first.request.as_dict(), uid=11)
    first_response = await env.receive(handle)
    assert first_response.valid == 1
    assert first_response.tick == handle.tick
    assert first_response.entrance == first.expected["entrance"]

    await env.reset()
    reset_snapshot = env.last_snapshot
    assert reset_snapshot is not None
    assert snapshot_value(reset_snapshot, "inputs.reset") == 1
    assert snapshot_value(reset_snapshot, "outputs.pipe_out.valid") == 0
    observation = env.checker.last_observation
    assert observation is not None and observation.reset is True

    second = get_minimal_case("fast_replay_min")
    second_handle = await env.offer(second.request.lane, second.request.as_dict(), uid=12)
    second_response = await env.receive(second_handle)
    assert second_response.valid == 1
    assert second_response.tick == second_handle.tick
    assert second_response.entrance == second.expected["entrance"]
    for field, expected in second.expected.items():
        actual = second_response.value(field)
        assert actual == expected, (
            f"{second.name} tick {second_response.tick}: field {field} "
            f"expected {expected:#x}, actual {actual:#x}"
        )

    summary = await env.finish(timeout_cycles=6, observe_cycles=2)
    assert summary["outstanding"] == 0
    assert summary["accepted"] == summary["completed"]
    assert summary["accepted"]["replay_hi"] == 1
    assert summary["accepted"]["fast_replay"] == 1
    assert snapshot_value(env.last_snapshot, "outputs.pipe_out.valid") == 0
