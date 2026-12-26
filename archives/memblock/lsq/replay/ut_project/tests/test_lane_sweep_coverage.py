"""Native coverage lane sweeps for LoadQueueReplay.

These tests drive legal allocations and need_rep=1 enqueue/feedback events so
that every physical replay slot (0..35) is exercised on every allocation lane
and every enqueue lane.  Expected allocation slots, occupancy outputs, replay
payloads and completion obligations are derived from the independent ledger
and the existing transaction API; DUT internals are never read.
"""

from __future__ import annotations

import pytest

from env.transactions import (
    CAUSE_MA,
    CAUSE_TM,
    LOAD_QUEUE_REPLAY_SIZE,
    SqPtr,
)
from _lqr_support import (
    build_enq,
    expect_slot_fire,
    fill_slots,
    owner_alloc_seq,
    reset_env,
)


def _uop_overrides(high: bool) -> dict:
    if high:
        return {
            "exception_vec_23": 1,
            "exception_vec_19": 1,
            "exception_vec_15": 1,
            "exception_vec_7": 1,
            "exception_vec_6": 1,
            "is_rvc": 1,
            "ftq_ptr_flag": 1,
            "ftq_ptr_value": 0x3F,
            "ftq_offset": 0x1F,
            "fu_op_type": 0xF09,
            "rf_wen": 1,
            "fp_wen": 1,
            "vec_wen": 1,
            "v0_wen": 1,
            "pdest": 0xFF,
            "store_set_hit": 1,
            "wait_sq_idx": SqPtr(1, 1, 0x3F),
            "load_wait_bit": 1,
            "load_wait_strict": 1,
            "sq_idx": SqPtr(1, 1, 0x3F),
        }
    return {
        "exception_vec_23": 0,
        "exception_vec_19": 0,
        "exception_vec_15": 0,
        "exception_vec_7": 0,
        "exception_vec_6": 0,
        "is_rvc": 0,
        "ftq_ptr_flag": 0,
        "ftq_ptr_value": 0,
        "ftq_offset": 0,
        "fu_op_type": 0,
        "rf_wen": 0,
        "fp_wen": 0,
        "vec_wen": 0,
        "v0_wen": 0,
        "pdest": 0,
        "store_set_hit": 0,
        "wait_sq_idx": SqPtr(0, 0, 0),
        "load_wait_bit": 0,
        "load_wait_strict": 0,
        "sq_idx": SqPtr(0, 0, 0),
    }


async def _alloc_all_single_lane(env, lane: int, uid_start: int):
    """Allocate all 36 slots one per cycle with only alloc lane `lane` valid.

    The window/refill pacing mirrors the independent FreeList window model
    already used by fill_slots, but with k=1 so the sole valid lane always
    receives the current head slot.
    """
    window = 6
    allocated = 0
    seq = uid_start
    result: list[tuple[int, object]] = []
    while allocated < LOAD_QUEUE_REPLAY_SIZE:
        if window == 0:
            await env.drive_cycle(ready=(0, 0, 0))
            free_pre = LOAD_QUEUE_REPLAY_SIZE - allocated - window
            refill = min(6 - window, 3, max(0, free_pre))
            window += refill
            continue
        req = owner_alloc_seq(lane, seq)
        seq += 1
        pre_count = len(env.ledger.slots)
        out = await env.alloc(req)
        assert out.accepted(lane), f"alloc lane {lane} rejected at count {pre_count}"
        slot = out.slot(lane)
        assert 0 <= slot < LOAD_QUEUE_REPLAY_SIZE, f"illegal alloc slot {slot}"
        assert slot not in {s for s, _ in result}, "duplicate live alloc slot"
        assert out.sample.output("io_lqFull") == (
            1 if pre_count == LOAD_QUEUE_REPLAY_SIZE else 0
        )
        assert out.sample.output("io_replayAllocate") == (1 if pre_count > 0 else 0)
        result.append((slot, req))
        free_pre = LOAD_QUEUE_REPLAY_SIZE - allocated - window
        refill = min(6 - window, 3, max(0, free_pre))
        window = window - 1 + refill
        allocated += 1
    return result


@pytest.mark.scenario("SC-ALLOC-SPARSE")
async def test_sc_alloc_single_lane_sweep_all36(env):
    """Every slot is allocated through each of the three alloc lanes."""
    uid = 5000
    for lane in range(3):
        await reset_env(env)
        items = await _alloc_all_single_lane(env, lane, uid)
        uid += 100
        slots = [slot for slot, _ in items]
        assert len(items) == LOAD_QUEUE_REPLAY_SIZE
        assert sorted(slots) == list(range(LOAD_QUEUE_REPLAY_SIZE))
        assert all(req.lane == lane for _, req in items)
        assert env.ledger.outstanding_slots() == tuple(range(LOAD_QUEUE_REPLAY_SIZE))
        full = await env.drive_cycle(ready=(0, 0, 0))
        assert full.sample.output("io_lqFull") == 1
        assert full.sample.output("io_replayAllocate") == 1
        await reset_env(env)
        assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-BANK-MOD3-ALL36")
async def test_sc_enq_feedback_lane_sweep_all36(env):
    """Every slot is enqueued/refed on every enqueue lane with independent checks."""
    await reset_env(env)
    # sqEmpty=1 legally unblocks C_MA store-address dependencies so the slot
    # can be observed and released without an unrelated store pipeline.
    env.set_inputs(io_sqEmpty=1)
    items = await fill_slots(
        env, LOAD_QUEUE_REPLAY_SIZE, uid_start=6000, ready=(0, 0, 0)
    )
    slots = [slot for slot, _ in items]
    assert sorted(slots) == list(range(LOAD_QUEUE_REPLAY_SIZE))
    env.set_replay_ready((1, 1, 1))

    for slot, alloc in items:
        for event in range(6):
            lane = event // 2
            cause = CAUSE_MA if event % 2 == 0 else CAUSE_TM
            high = (slot + event) % 2 == 0
            is_first = event == 0
            data_inv = SqPtr(
                (slot + event) & 1,
                (slot + event + 1) & 1,
                (slot * 7 + event * 5 + lane * 3) & 0x3F,
            )
            addr_inv = SqPtr(
                (slot + event + 1) & 1,
                (slot + event) & 1,
                (slot * 5 + event * 7 + lane + 1) & 0x3F,
            )
            req = build_enq(
                slot,
                alloc.rob_idx,
                alloc.lq_idx,
                cause,
                lane=lane,
                is_load_replay=0 if is_first else 1,
                need_rep=1,
                handled_by_mshr=1,
                mshr_id=(slot + lane * 3 + event) & 0xF,
                data_inv_sq_idx=data_inv,
                addr_inv_sq_idx=addr_inv,
                last_beat=(slot + event) & 1,
                tlb_id=(slot + lane * 5 + (1 if cause == CAUSE_TM else 0)) & 0xF,
                tlb_full=1 if cause == CAUSE_TM else 0,
                vaddr=((1 << 50) - 1) if high else 0,
                mask=0xFFFF if high else 0,
                nc=1 if high else 0,
                isvec=1 if high else 0,
                aligned_type=5 if high else 0,
                uop_overrides=_uop_overrides(high),
            )
            out = await env.offer(req)
            assert out.accepted(lane), (
                f"slot {slot} lane {lane} event {event} rejected"
            )
            response = await expect_slot_fire(env, slot, timeout_cycles=16)
            assert response.replay_queue_idx == slot
        done = await env.complete(slot, lane=0)
        assert done.accepted(0), f"completion rejected for slot {slot}"
        assert slot not in env.ledger.slots

    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
