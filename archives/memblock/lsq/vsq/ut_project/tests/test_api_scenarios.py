"""Basic transaction-API functional scenarios for VirtualStoreQueue.

Every test here drives the real native DUT only through the public transaction
environment API (reset/dispatch_with_outcome/idle/finish). Expected values come
from the independent input-history ledger and fixed input-derived pointers; no
DUT internal register is read and no expected value is rewritten from actual
outputs. All judgments remain inferred candidates under derive mode because no
confirmed independent input document exists.

Scope note for S-EMPTY-LIFECYCLE: this stage asserts the observable reset ->
non-empty -> held-non-empty portion supported by the inferred minimum contract.
The return-to-empty retire/release path stays open (R-RETIRE-ADVANCE and
R-RELEASE contracts are not confirmed) and is intentionally not fabricated here.
"""

import pytest

from transactions import (
    DispatchLane,
    DispatchRequest,
    PhysicalPtr,
    RobIdx,
)


def _lane(
    *,
    valid: int = 1,
    need_alloc: int = 1,
    rob_value: int = 0,
    rob_flag: int = 0,
    rob_is_former: int = 0,
    num_ls_elem: int = 1,
    end: int = 0,
) -> DispatchLane:
    """Build one explicitly specified dispatch lane from legal field values."""

    return DispatchLane(
        valid=valid,
        need_alloc=need_alloc,
        rob_idx=RobIdx(rob_flag, rob_value, rob_is_former),
        num_ls_elem=num_ls_elem,
        req_end_ptr=PhysicalPtr.from_int(end),
    )


def _request(active_lanes: dict[int, DispatchLane]) -> DispatchRequest:
    """Build an eight-lane request with explicit idle lanes for unused slots."""

    lanes = [DispatchLane.idle() for _ in range(8)]
    for lane_index, lane in active_lanes.items():
        if not 0 <= lane_index <= 7:
            raise ValueError(f"lane index out of range: {lane_index}")
        lanes[lane_index] = lane
    return DispatchRequest.from_lanes(lanes)


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ASYNC-IDLE")
async def test_reset_async_idle_clears_public_outputs_and_holds(env):
    """Idle-state async reset clears the inferred public outputs and holds."""

    snapshot = await env.reset()
    assert snapshot.empty == 1
    assert snapshot.sq_recover_stall == 0
    assert snapshot.redirect_ptr_valid == 0
    assert snapshot.enq_ptr.as_int() == 0

    held = await env.idle(2)
    assert held.empty == 1
    assert held.sq_recover_stall == 0
    assert held.redirect_ptr_valid == 0
    assert held.enq_ptr.as_int() == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == 0
    assert summary["model"]["outstanding_entries"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ASYNC-ACTIVE")
async def test_reset_async_active_clears_and_accepts_new_dispatch(env):
    """Async reset while active clears occupancy and a fresh dispatch works."""

    await env.reset()
    active = _request(
        {
            0: _lane(rob_value=0x60, num_ls_elem=2, end=0x12),
            1: _lane(rob_value=0x61, num_ls_elem=1, end=0x13),
        }
    )
    active_outcome = await env.dispatch_with_outcome(active)
    assert [index for index, _ in active_outcome.accepted_lanes] == [0, 1]
    assert active_outcome.response.empty == 0
    assert active_outcome.response.enq_ptr.as_int() == 0x13

    cleared = await env.reset()
    assert cleared.empty == 1
    assert cleared.sq_recover_stall == 0
    assert cleared.redirect_ptr_valid == 0
    assert cleared.enq_ptr.as_int() == 0

    fresh = _request({7: _lane(rob_value=0x62, num_ls_elem=1, end=0x2A)})
    fresh_outcome = await env.dispatch_with_outcome(fresh)
    assert [index for index, _ in fresh_outcome.accepted_lanes] == [7]
    assert fresh_outcome.response.empty == 0
    assert fresh_outcome.response.enq_ptr.as_int() == 0x2A
    assert fresh_outcome.response.sq_recover_stall == 0
    assert fresh_outcome.response.redirect_ptr_valid == 0

    held = await env.idle(1)
    assert held.empty == 0
    assert held.enq_ptr.as_int() == 0x2A

    summary = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == 1
    assert summary["model"]["outstanding_entries"] == 1


@pytest.mark.api
@pytest.mark.scenario("S-ADMIT-ORDER-DENSE")
async def test_dispatch_dense_lanes_compact_and_hold(env):
    """Dense lanes are accepted in ascending order and advance the tail."""

    reset_snapshot = await env.reset()
    assert reset_snapshot.empty == 1

    dense4 = _request(
        {
            0: _lane(rob_value=0x10, num_ls_elem=1, end=0x11),
            1: _lane(rob_value=0x11, num_ls_elem=2, end=0x12),
            2: _lane(rob_value=0x12, num_ls_elem=1, end=0x13),
            3: _lane(rob_value=0x13, num_ls_elem=2, end=0x14),
        }
    )
    outcome4 = await env.dispatch_with_outcome(dense4)
    assert [index for index, _ in outcome4.accepted_lanes] == [0, 1, 2, 3]
    snapshot4 = outcome4.response
    assert snapshot4.empty == 0
    assert snapshot4.enq_ptr.as_int() == 0x14
    assert snapshot4.sq_recover_stall == 0
    assert snapshot4.redirect_ptr_valid == 0

    dense8 = _request(
        {
            lane_index: _lane(
                rob_value=0x20 + lane_index,
                num_ls_elem=1,
                end=0x21 + lane_index,
            )
            for lane_index in range(8)
        }
    )
    outcome8 = await env.dispatch_with_outcome(dense8)
    assert [index for index, _ in outcome8.accepted_lanes] == list(range(8))
    assert outcome8.response.empty == 0
    assert outcome8.response.enq_ptr.as_int() == 0x28
    assert outcome8.response.sq_recover_stall == 0
    assert outcome8.response.redirect_ptr_valid == 0

    held = await env.idle(2)
    assert held.empty == 0
    assert held.enq_ptr.as_int() == 0x28

    summary = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == 12
    assert summary["model"]["outstanding_entries"] == 12


@pytest.mark.api
@pytest.mark.scenario("S-ADMIT-ORDER-SPARSE")
async def test_dispatch_sparse_and_gated_lanes_only_accept_valid_needalloc(env):
    """Only valid&&needAlloc lanes occupy slots; gated/silent/idle beats hold."""

    reset_snapshot = await env.reset()
    assert reset_snapshot.empty == 1

    gated_only = _request(
        {
            1: _lane(valid=1, need_alloc=0, rob_value=0x30, end=0x31),
            2: _lane(valid=0, need_alloc=1, rob_value=0x31, num_ls_elem=2, end=0x32),
            4: _lane(valid=0, need_alloc=0, rob_value=0x32, end=0x33),
            5: _lane(
                valid=1,
                need_alloc=0,
                rob_value=0x33,
                rob_flag=1,
                rob_is_former=1,
                end=0x34,
            ),
        }
    )
    outcome_a = await env.dispatch_with_outcome(gated_only)
    assert outcome_a.accepted_lanes == ()
    snapshot_a = outcome_a.response
    assert snapshot_a.empty == 1
    assert snapshot_a.enq_ptr.as_int() == 0
    assert snapshot_a.sq_recover_stall == 0
    assert snapshot_a.redirect_ptr_valid == 0

    sparse = _request(
        {
            0: _lane(rob_value=0x40, num_ls_elem=1, end=0x41),
            1: _lane(valid=1, need_alloc=0, rob_value=0x41, end=0x42),
            2: _lane(valid=0, need_alloc=1, rob_value=0x42, num_ls_elem=2, end=0x43),
            3: _lane(rob_value=0x43, num_ls_elem=2, end=0x44),
            7: _lane(rob_value=0x44, num_ls_elem=1, end=0x45),
        }
    )
    outcome_b = await env.dispatch_with_outcome(sparse)
    assert [index for index, _ in outcome_b.accepted_lanes] == [0, 3, 7]
    snapshot_b = outcome_b.response
    assert snapshot_b.empty == 0
    assert snapshot_b.enq_ptr.as_int() == 0x45
    assert snapshot_b.sq_recover_stall == 0
    assert snapshot_b.redirect_ptr_valid == 0

    outcome_c = await env.dispatch_with_outcome(DispatchRequest.idle())
    assert outcome_c.accepted_lanes == ()
    assert outcome_c.response.empty == 0
    assert outcome_c.response.enq_ptr.as_int() == 0x45

    held = await env.idle(2)
    assert held.empty == 0
    assert held.enq_ptr.as_int() == 0x45
    assert held.sq_recover_stall == 0
    assert held.redirect_ptr_valid == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == 3
    assert summary["model"]["outstanding_entries"] == 3


@pytest.mark.api
@pytest.mark.scenario("S-ENDPTR-TAIL-UPDATE")
async def test_endptr_tail_update_last_accepted_lane_and_hold(env):
    """Tail updates to the last accepted lane and holds on empty/gated beats."""

    await env.reset()

    beat1 = _request(
        {
            0: _lane(rob_value=0x50, end=0x20),
            4: _lane(rob_value=0x51, end=0x22),
            7: _lane(valid=1, need_alloc=0, rob_value=0x52, end=0x7F),
        }
    )
    outcome1 = await env.dispatch_with_outcome(beat1)
    assert [index for index, _ in outcome1.accepted_lanes] == [0, 4]
    assert outcome1.response.enq_ptr.as_int() == 0x22
    assert outcome1.response.empty == 0

    beat2 = _request({2: _lane(rob_value=0x53, end=0x3F)})
    outcome2 = await env.dispatch_with_outcome(beat2)
    assert [index for index, _ in outcome2.accepted_lanes] == [2]
    assert outcome2.response.enq_ptr.as_int() == 0x3F
    assert outcome2.response.empty == 0

    beat3 = _request({6: _lane(valid=1, need_alloc=0, rob_value=0x54, end=0x12)})
    outcome3 = await env.dispatch_with_outcome(beat3)
    assert outcome3.accepted_lanes == ()
    assert outcome3.response.enq_ptr.as_int() == 0x3F
    assert outcome3.response.empty == 0

    beat4 = _request({5: _lane(rob_value=0x55, end=0x40)})
    outcome4 = await env.dispatch_with_outcome(beat4)
    assert [index for index, _ in outcome4.accepted_lanes] == [5]
    assert outcome4.response.enq_ptr == PhysicalPtr(0, 1, 0)
    assert outcome4.response.enq_ptr.as_int() == 0x40
    assert outcome4.response.empty == 0

    held = await env.idle(2)
    assert held.enq_ptr.as_int() == 0x40
    assert held.empty == 0

    summary = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == 4
    assert summary["model"]["outstanding_entries"] == 4


@pytest.mark.api
@pytest.mark.scenario("S-CAPACITY-BOUNDS-PHYSICAL")
async def test_physical_enq_ptr_wrap_boundaries(env):
    """The public physical tail preserves all 8 bits across carry/flag wrap."""

    await env.reset()
    steps = (
        (0x3F, PhysicalPtr(0, 0, 63)),
        (0x40, PhysicalPtr(0, 1, 0)),
        (0x7F, PhysicalPtr(0, 1, 63)),
        (0x80, PhysicalPtr(1, 0, 0)),
        (0xFF, PhysicalPtr(1, 1, 63)),
        (0x00, PhysicalPtr(0, 0, 0)),
    )
    for step_index, (raw_ptr, expected_ptr) in enumerate(steps):
        lane_index = step_index % 8
        request = _request(
            {
                lane_index: _lane(
                    rob_value=0x70 + step_index,
                    num_ls_elem=1,
                    end=raw_ptr,
                )
            }
        )
        outcome = await env.dispatch_with_outcome(request)
        assert [index for index, _ in outcome.accepted_lanes] == [lane_index]
        assert outcome.response.enq_ptr == expected_ptr
        assert outcome.response.enq_ptr.as_int() == raw_ptr
        assert outcome.response.empty == 0
        assert outcome.response.sq_recover_stall == 0
        assert outcome.response.redirect_ptr_valid == 0

    held = await env.idle(2)
    assert held.enq_ptr.as_int() == 0x00
    assert held.empty == 0
    assert held.sq_recover_stall == 0
    assert held.redirect_ptr_valid == 0
    # Full 8-bit physical tail wrap across 64-flow flag boundaries was
    # observed and compared against fixed input-derived expected pointers.
    env.sample_coverage({"G-CAPACITY": {"capacity_kind": 1}})

    summary = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == len(steps)
    assert summary["model"]["outstanding_entries"] == len(steps)


@pytest.mark.api
@pytest.mark.scenario("S-EMPTY-LIFECYCLE")
async def test_empty_lifecycle_after_reset_accept_and_hold(env):
    """Empty starts at 1, clears on accepted dispatch, and stays 0 while held."""

    first = await env.reset()
    assert first.empty == 1
    assert first.enq_ptr.as_int() == 0

    outcome1 = await env.dispatch_with_outcome(
        _request({0: _lane(rob_value=0x80, end=0x05)})
    )
    assert [index for index, _ in outcome1.accepted_lanes] == [0]
    assert outcome1.response.empty == 0
    assert outcome1.response.enq_ptr.as_int() == 0x05

    outcome2 = await env.dispatch_with_outcome(
        _request({1: _lane(rob_value=0x81, end=0x06)})
    )
    assert [index for index, _ in outcome2.accepted_lanes] == [1]
    assert outcome2.response.empty == 0
    assert outcome2.response.enq_ptr.as_int() == 0x06

    held = await env.idle(2)
    assert held.empty == 0
    assert held.enq_ptr.as_int() == 0x06

    summary = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == 2
    assert summary["model"]["outstanding_entries"] == 2
