"""Legal and negative self-checks for the LoadUnitS0 basic transaction API.

These checks validate the environment/transaction API layer itself:
validation rejects unknown/missing/out-of-range fields before driving, the
minimal legal transactions are accepted and compared against independent fixed
answers, and emission, acceptance, response consumption and finish are
distinct.  They are selftests and do not count as DUT functional coverage.
"""

from __future__ import annotations

import pytest

from env.monitor import snapshot_value
from minimal_oracle import MINIMAL_LEGAL_CASES
from transactions import (
    LANE_FIELD_WIDTHS,
    PIPE_OUT_FIELD_WIDTHS,
    LaneRequest,
    PayloadRangeError,
    PayloadShapeError,
    PayloadTypeError,
    ResponseError,
    UnknownLaneError,
    minimal_payload,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_validation_rejects_missing_unknown_and_out_of_range():
    for case in MINIMAL_LEGAL_CASES:
        request = case.request
        assert request.lane in LANE_FIELD_WIDTHS
        assert set(request.payload) == set(LANE_FIELD_WIDTHS[request.lane])
        assert request.as_dict() == request.as_dict()
        with pytest.raises(TypeError):
            request.payload["vaddr" if "vaddr" in request.payload else "src_0"] = 1
        for field, expected in case.expected.items():
            assert field in PIPE_OUT_FIELD_WIDTHS, (case.name, field)
            width = PIPE_OUT_FIELD_WIDTHS[field]
            assert 0 <= expected < (1 << width), (case.name, field, expected)
        assert case.scenario in {"S-LANE-ENTR", "S-HANDSHAKE", "S-REG-PIPEOUT"}

    hi = next(c for c in MINIMAL_LEGAL_CASES if c.name == "replay_hi_min")
    lo = next(c for c in MINIMAL_LEGAL_CASES if c.name == "replay_lo_min")
    assert hi.request.source == "replay_hi"
    assert lo.request.source == "replay_lo"

    complete = minimal_payload("unalign_tail")
    assert set(complete) == set(LANE_FIELD_WIDTHS["unalign_tail"])

    missing = dict(complete)
    missing.pop("vaddr")
    with pytest.raises(PayloadShapeError, match="payload shape mismatch"):
        LaneRequest.from_mapping("unalign_tail", missing)

    extra = dict(complete)
    extra["unknown_field"] = 1
    with pytest.raises(PayloadShapeError, match="payload shape mismatch"):
        LaneRequest.from_mapping("unalign_tail", extra)

    wrong_type = dict(complete)
    wrong_type["vaddr"] = "not-an-int"
    with pytest.raises(PayloadTypeError, match="must be an integer"):
        LaneRequest.from_mapping("unalign_tail", wrong_type)

    out_of_range = dict(complete)
    out_of_range["vaddr"] = 1 << 50
    with pytest.raises(PayloadRangeError, match="does not fit"):
        LaneRequest.from_mapping("unalign_tail", out_of_range)

    with pytest.raises(UnknownLaneError, match="unknown lane"):
        LaneRequest.from_mapping("does_not_exist", complete)

    with pytest.raises(PayloadShapeError, match="unknown override fields"):
        minimal_payload("unalign_tail", not_a_field=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_minimal_legal_transactions_accept_response_and_finish(env):
    await env.reset()
    first_tick = env.processed_tick
    for index, case in enumerate(MINIMAL_LEGAL_CASES):
        handle = await env.offer(case.request.lane, case.request.as_dict(), uid=index)
        assert handle.accepted is True
        assert handle.lane == case.request.lane
        assert handle.source == case.request.source
        assert handle.uid == index
        assert handle.tick > first_tick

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
                f"expected {expected}, actual {actual}"
            )
        with pytest.raises(ResponseError, match="already received"):
            await env.receive(handle)

    summary = await env.finish(timeout_cycles=4, observe_cycles=1)
    assert summary["outstanding"] == 0
    assert summary["accepted"] == summary["completed"]
    assert summary["accepted"] == {
        "unalign_tail": 1,
        "replay_hi": 1,
        "replay_lo": 1,
        "fast_replay": 1,
        "ldin": 1,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_emission_acceptance_response_and_finish_are_distinct(env):
    await env.reset()
    with pytest.raises(ResponseError, match="no accepted transaction"):
        await env.receive()
    with pytest.raises(ValueError, match="timeout_cycles"):
        await env.receive(timeout_cycles=-1)

    case = next(c for c in MINIMAL_LEGAL_CASES if c.name == "ldin_min")
    await env.set_dcache_req_ready(0)
    task = env.submit(case.request)
    await env.advance_cycles(2)
    assert not task.done(), "request must not be accepted while dcacheReq_ready=0"
    blocked_summary = env.checker.summary()
    assert blocked_summary["accepted"]["ldin"] == 0
    assert blocked_summary["offered"]["ldin"] >= 1
    blocked_snapshot = env.last_snapshot
    assert blocked_snapshot is not None
    assert snapshot_value(blocked_snapshot, "outputs.ready.ldin") == 0
    assert snapshot_value(blocked_snapshot, "outputs.pipe_out.valid") == 0

    await env.set_dcache_req_ready(1)
    handle = await task
    assert handle.accepted is True
    assert handle.source == "ldin"
    accepted_summary = env.checker.summary()
    assert accepted_summary["accepted"]["ldin"] == 1
    assert accepted_summary["completed"]["ldin"] == 1

    response = await env.receive(handle)
    assert response.valid == 1
    for field, expected in case.expected.items():
        actual = response.value(field)
        assert actual == expected, (
            f"ldin_min tick {response.tick}: field {field} "
            f"expected {expected}, actual {actual}"
        )
    summary = await env.finish(timeout_cycles=2)
    assert summary["outstanding"] == 0
    assert summary["accepted"] == summary["completed"]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_invalid_request_does_not_drive_or_advance_clock(env):
    await env.reset()
    snapshots_before = env.snapshot_count
    tick_before = env.processed_tick

    with pytest.raises(PayloadShapeError, match="payload shape mismatch"):
        await env.offer("unalign_tail", {"vaddr": 0x10})

    with pytest.raises(UnknownLaneError, match="unknown lane"):
        await env.offer("does_not_exist", minimal_payload("unalign_tail"))

    bad_range = minimal_payload("unalign_tail")
    bad_range["vaddr"] = 1 << 50
    with pytest.raises(PayloadRangeError, match="does not fit"):
        await env.offer("unalign_tail", bad_range)

    bad_extra = minimal_payload("unalign_tail")
    bad_extra["not_a_field"] = 1
    with pytest.raises(PayloadShapeError, match="payload shape mismatch"):
        await env.offer("unalign_tail", bad_extra)

    with pytest.raises(TypeError, match="cannot pass payload or uid"):
        await env.offer(MINIMAL_LEGAL_CASES[0].request, uid=3)

    assert env.snapshot_count == snapshots_before
    assert env.processed_tick == tick_before
    summary = await env.finish(timeout_cycles=2)
    assert summary["outstanding"] == 0
    assert all(value == 0 for value in summary["accepted"].values())
