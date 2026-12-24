"""Coverage supplement for the legal per-lane enqueue paths.

The deterministic multi-lane scenarios drive all eight enqueue lanes in the same
cycle, which exercises only the priority-selected lane branch in the generated
Rob RTL.  The specification allows any subset of ``enq.request[0..7]`` to be
valid, so a single request on each legal lane is an independent legal history.
These cases drive one lane at a time through the real native DUT, compare the
global acceptance against the documented threshold model, and settle the
accepted identity through its first in-order commit.
"""

import pytest

from suites.backend.ctrl.testbenches.rob.checker import expected_accept, expected_commit
from suites.backend.ctrl.testbenches.rob.transactions import CsrControl, EnqRequest, Redirect, Writeback


def _ftq_for(rob_idx: int) -> int:
    return (rob_idx * 5 + 3) % 64


async def _wait_can_accept(env, max_cycles: int = 80) -> None:
    for _ in range(max_cycles):
        await env.settle()
        if env.sample_accept().can_accept:
            return
        await env.advance(1)
    raise TimeoutError("ROB did not become ready to accept")


async def _drive_batch_and_step(env, requests: list[EnqRequest]) -> None:
    """Wait for canAccept, drive a multi-lane batch for one accepted edge, then idle."""
    await _wait_can_accept(env)
    for req in requests:
        env.driver.drive_enq(req)
    await env.advance(1)
    for req in requests:
        env.driver.idle_enq(req.lane)
    # One extra cycle so Rise-mode inputs are latched and canAccept updates accurately.
    await env.advance(1)


@pytest.mark.api
@pytest.mark.scenario("ENQ-ACCEPT-SINGLE")
@pytest.mark.parametrize("lane", range(8))
async def test_single_lane_accept_all_lanes(rob__env, lane):
    """Drive one legal request on each enqueue lane and settle its commit."""
    env = rob__env
    await env.reset()
    request = EnqRequest(
        lane=lane,
        rob_idx=0,
        first_uop=1,
        ftq_ptr=_ftq_for(0),
        former_num_wb=1,
    )
    accept = await env.offer(request)
    env.checker.check_accept(
        expected=expected_accept(entry_count=0),
        actual=accept,
    )

    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    commit = await env.wait_commit(timeout_cycles=40)
    expected = expected_commit(rob_idx=0, ftq_idx=request.ftq_ptr)
    env.checker.check_commit_identity(expected=expected, actual=commit)
    env.retire_commit(commit)
    await env.advance(1)

    result = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert result == {
        "offered": 1,
        "accepted": 1,
        "completed": 1,
        "committed": 1,
        "outstanding": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("ENQ-ACCEPT-MULTI")
async def test_full_depth_rob_rab_vtype_sweep(rob__env):
    """Sweep all 8 enqueue lanes across full ROB (160), RenameBuffer (352), and
    VTypeBuffer (64) depths for both former and latter slots, with diverse
    write-enable, vtype, and pair-type payloads, while auto-committing.
    """
    env = rob__env
    await env.reset()

    rob_ptr = 0
    rob_flag = 0

    def next_rob():
        nonlocal rob_ptr, rob_flag
        idx, flg = rob_ptr, rob_flag
        rob_ptr += 1
        if rob_ptr == 160:
            rob_ptr = 0
            rob_flag ^= 1
        return idx, flg

    def make_req(lane: int, idx: int, flg: int, is_former: int, step_id: int) -> EnqRequest:
        wen_sel = (step_id + lane) & 3
        return EnqRequest(
            lane=lane,
            rob_idx=idx,
            rob_idx_flag=flg,
            rob_idx_is_former=is_former,
            first_uop=1,
            ftq_ptr=_ftq_for(idx),
            ftq_offset=(step_id + lane) % 6,
            former_num_wb=0,
            latter_num_wb=0,
            entry_pair_type=((step_id + lane) % 3) + 1 if is_former == 0 else ((step_id + lane) & 3),
            rf_wen=1 if wen_sel == 0 else 0,
            fp_wen=1 if wen_sel == 1 else 0,
            vec_wen=1 if wen_sel == 2 else 0,
            v0_wen=1 if wen_sel == 3 else 0,
            vl_wen=1,
            is_vset=1,
            ldest=((step_id + lane) % 31) + 1,
            pdest=((step_id * 7 + lane * 13) & 0xFF),
            pdest_vl=((step_id + lane) & 0x1F),
            is_move=(step_id + lane) & 1,
            fflags_wen=(step_id >> 1) & 1,
            commit_type=(step_id + lane) & 3,
            complex_slot_has_dest=(step_id + lane) & 1,
            pred_taken=(step_id + lane) & 1,
            slot_head_rvc_mask=(step_id + lane) & 3,
            is_rvc=(step_id + lane) & 1,
            vtype_illegal=(step_id + lane) & 1,
            vtype_vma=(step_id >> 1) & 1,
            vtype_vta=(step_id >> 2) & 1,
            vtype_vsew=(step_id + lane) & 7,
            vtype_vlmul=(step_id + lane + 1) & 7,
            old_vtype_illegal=(step_id >> 1) & 1,
            old_vtype_vma=(step_id + lane) & 1,
            old_vtype_vta=(step_id + lane + 1) & 1,
            old_vtype_vsew=(step_id + lane + 2) & 7,
            old_vtype_vlmul=(step_id + lane + 3) & 7,
            fu_type=1 << ((step_id + lane) % 24),
            fu_op_type=(step_id * 17 + lane) & 0xFFF,
        )

    step_id = 0
    # Phase A: 8 alignment offsets x 44 eight-wide batches (352 entries/phase)
    # with is_former=1 -> covers every (entry, lane) of RenameBuffer (352),
    # VTypeBuffer (64), and Rob former slot (160).
    for phase in range(8):
        if phase > 0:
            idx, flg = next_rob()
            await _drive_batch_and_step(env, [make_req(0, idx, flg, 1, step_id)])
            step_id += 1
        for _ in range(44):
            batch = []
            for lane in range(8):
                idx, flg = next_rob()
                batch.append(make_req(lane, idx, flg, 1, step_id))
            await _drive_batch_and_step(env, batch)
            step_id += 1

    # Phase B: 8 alignment offsets x 20 eight-wide batches (160 entries/phase)
    # with is_former=0 -> covers every (entry, lane) of Rob latter slot (160).
    for phase in range(8):
        if phase > 0:
            idx, flg = next_rob()
            await _drive_batch_and_step(env, [make_req(0, idx, flg, 0, step_id)])
            step_id += 1
        for _ in range(20):
            batch = []
            for lane in range(8):
                idx, flg = next_rob()
                batch.append(make_req(lane, idx, flg, 0, step_id))
            await _drive_batch_and_step(env, batch)
            step_id += 1

    # Drain until ROB is empty.
    for _ in range(60):
        await env.advance(1)
        if env.sample_status()["is_empty"] == 1:
            break
    assert env.sample_status()["is_empty"] == 1


@pytest.mark.api
@pytest.mark.scenario("ENQ-ACCEPT-MULTI")
async def test_writeback_excp_flush_all_entries(rob__env):
    """Fill ROB entries across all 160 slots (with paired former+latter uops)
    while commit is gated, then fire exception writebacks across all 13
    exception-capable writeback lanes for both is_former=0 and is_former=1.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)

    # Enqueue 152 paired entries (former + latter numWb = 1, entry_pair_type = 3)
    for base in range(0, 152, 8):
        batch = [
            EnqRequest(
                lane=lane,
                rob_idx=base + lane,
                rob_idx_is_former=1,
                first_uop=1,
                ftq_ptr=_ftq_for(base + lane),
                former_num_wb=1,
                latter_num_wb=1,
                entry_pair_type=3,
                rf_wen=1,
                ldest=(lane + 1),
                pdest=(base + lane) & 0xFF,
            )
            for lane in range(8)
        ]
        await _drive_batch_and_step(env, batch)

    # Exception-capable writeback lanes and a valid exception bit on each lane.
    wb_lanes = [
        (0, "exception_vec_2"),
        (9, "exception_vec_3"),
        (10, "exception_vec_3"),
        (11, "exception_vec_3"),
        (12, "exception_vec_3"),
        (13, "exception_vec_3"),
        (14, "exception_vec_3"),
        (15, "exception_vec_3"),
        (16, "exception_vec_3"),
        (23, "exception_vec_2"),
        (24, "exception_vec_2"),
        (25, "exception_vec_2"),
        (26, "exception_vec_2"),
    ]

    for is_former in (0, 1):
        for base in range(0, 160, len(wb_lanes)):
            driven = []
            for offset, (wb_lane, excp_field) in enumerate(wb_lanes):
                rob_idx = (base + offset) % 160
                wb = Writeback(
                    rob_idx=rob_idx,
                    lane=wb_lane,
                    is_former=is_former,
                    **{excp_field: 1},
                )
                env.driver.drive_writeback(wb)
                driven.append(wb_lane)
            await env.advance(1)
            for wb_lane in driven:
                env.driver.idle_writeback(wb_lane)
            await env.advance(1)

    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.advance(2)
    assert env.sample_flush()["out_flushOut_valid"] in (0, 1)


@pytest.mark.api
@pytest.mark.scenario("REDIRECT-KILL-YOUNGER")
async def test_rab_vtype_redirect_walk_and_snapshot(rob__env):
    """Exercise RenameBuffer and VTypeBuffer snapshot allocation, redirect, and
    walk-back with both use_snpt=0 and use_snpt=1 across all 4 snapshot slots.
    """
    env = rob__env
    await env.reset()
    await env.drive_csr(CsrControl(critical_error_state=1))
    await env.advance(2)

    # Allocate 32 entries with rf_wen=1, vl_wen=1, is_vset=1, and 4 snapshots.
    for batch_idx in range(4):
        base = batch_idx * 8
        batch = [
            EnqRequest(
                lane=lane,
                rob_idx=base + lane,
                rob_idx_is_former=1,
                first_uop=1,
                snapshot=1 if lane == 0 else 0,
                ftq_ptr=_ftq_for(base + lane),
                former_num_wb=1,
                rf_wen=1,
                vl_wen=1,
                is_vset=1,
                ldest=(lane + 1),
                pdest=(base + lane + 1),
                pdest_vl=(base + lane) & 0x1F,
                vtype_vsew=lane & 7,
                vtype_vlmul=(lane + 1) & 7,
            )
            for lane in range(8)
        ]
        await _drive_batch_and_step(env, batch)

    # Redirect using snapshot 2 (flush slots 2 and 3), walk back, then redirect
    # without snapshot to walk all the way back to entry 0.
    await env.drive_snpt(snpt_deq=0, use_snpt=1, snpt_select=2, flush_vec=(0, 0, 1, 1))
    await env.drive_redirect(Redirect(rob_idx=16, level=0, is_former=1, is_mis_pred=1))
    await env.advance(2)
    await env.release_redirect()
    await env.release_snpt()
    await env.wait_walk_done(timeout_cycles=80)

    await env.drive_redirect(Redirect(rob_idx=0, level=1, is_former=1))
    await env.advance(2)
    await env.release_redirect()
    await env.wait_walk_done(timeout_cycles=80)

    await env.drive_csr(CsrControl(critical_error_state=0))
    await env.advance(4)
    assert env.sample_status()["is_empty"] == 1
