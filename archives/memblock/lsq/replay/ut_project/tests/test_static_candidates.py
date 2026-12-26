"""Targeted dynamic experiments for static review candidates.

Each node drives legal transactions on the real LoadQueueReplay DUT and checks
against the independent requirement/ledger.  These are not general feature
scenarios; they distinguish specific static-review hypotheses with paired
controls where needed.
"""

from __future__ import annotations

import pytest

from env.transactions import (
    CAUSE_DR,
    CAUSE_TM,
    CAUSE_WF,
    REPLAY_PAYLOAD_FIELDS,
)
from _lqr_support import (
    assert_slots_never_selected,
    build_enq,
    complete_all,
    expect_slot_fire,
    fill_slots,
    owner_alloc_seq,
    pulse,
    pulse_redirect,
    reset_env,
)


@pytest.mark.scenario("SC-HOLD-BACKPRESSURE-STABLE")
async def test_static_s1_same_slot_refeed_payload_stable(env):
    """S-S1-PAYLOAD-HOLD-6: same-slot need_rep=1 feedback while s1 is held.

    Legal precondition per verification spec: the slot has been scheduled (its
    replay line has already appeared) and feedback targets the owned slot.  When
    s1 is valid and ready=0, LRQ-HOLD requires the valid UID and every exported
    payload field to stay bit-stable across the backpressure hold.
    """
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=1, ready=(0, 0, 0)))[0]
    lane = slot % 3
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DR,
        vaddr=0x40,
        uop_overrides={"pdest": 0x21},
    )
    out = await env.offer(req)
    assert out.accepted(0)
    assert out.event(0).kind == "first_enqueue"

    held = None
    for _ in range(8):
        held_out = await env.drive_cycle(ready=(0, 0, 0))
        if held_out.sample.output(f"io_replay_{lane}_valid") == 1:
            held = held_out.sample
            break
    assert held is not None, "slot was never presented on s1"
    assert held.output(f"io_replay_{lane}_bits_replayQueueIdx") == slot
    recorded = {
        name: held.output(f"io_replay_{lane}_bits_{name}")
        for name in REPLAY_PAYLOAD_FIELDS
    }

    # Same-slot refeed while s1 is held: updates cause/vaddr/pdest for the
    # still-owned scheduled slot.  ready stays 0 throughout.
    refeed = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_WF,
        lane=0,
        is_load_replay=1,
        need_rep=1,
        vaddr=0x88,
        uop_overrides={"pdest": 0x77},
    )
    refeed_out = await env.drive_cycle(enqs=[refeed], ready=(0, 0, 0))
    assert refeed_out.enq_events[0].accepted
    assert refeed_out.enq_events[0].kind == "refeed"

    # Next rising edge after the accepted feedback: still held under ready=0.
    after = await env.drive_cycle(ready=(0, 0, 0))
    sample = after.sample
    assert sample.output(f"io_replay_{lane}_valid") == 1
    assert sample.output(f"io_replay_{lane}_bits_replayQueueIdx") == slot
    for name in REPLAY_PAYLOAD_FIELDS:
        assert sample.output(f"io_replay_{lane}_bits_{name}") == recorded[name], (
            f"payload {name} changed while held after same-slot refeed"
        )
    summary = await env.finish(observe_cycles=1, require_settled=False)
    assert summary["ledger"]["outstanding"] >= 1


@pytest.mark.scenario("SC-OWNER-LIFECYCLE")
async def test_static_alloc_stale_blocking_not_observable(env):
    """S-ALLOC-BLOCKING-7: release -> retained old cause -> reallocate.

    Precondition creates an old C_TM cause with blocking already cleared by a
    legal slow TLB hint.  After completion feedback releases the slot (old cause
    is retained in the slot registers), a fresh UID reuses that slot and its
    first enqueue is again a blocked C_TM without any TLB hint.  If the stale
    old cause overwrote the allocation blocking value to 0 and leaked through
    pending/first-enqueue, the slot would schedule prematurely; it must remain
    blocked until a matching slow hint, then fire with the new UID payload.
    """
    await reset_env(env)
    items = await fill_slots(env, 36, uid_start=10, ready=(0, 0, 0))
    slot, alloc = items[0]
    lane = slot % 3

    first = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=3)
    out = await env.offer(first)
    assert out.accepted(0)

    # No hint yet -> blocked and never selected.
    await assert_slots_never_selected(env, [slot], 3, ready=(1, 1, 1))

    # Legal slow hint id=3 unblocks; complete the normal replay handshake.
    await pulse(
        env,
        ready=(1, 1, 1),
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=3,
    )
    fired = await expect_slot_fire(env, slot, timeout_cycles=10)
    assert fired.replay_queue_idx == slot
    assert fired.lane == lane

    # Completion feedback releases the slot; old cause stays in the slot regs.
    done = await env.complete(slot)
    assert done.accepted(0)
    assert done.event(0).kind == "completion"
    assert slot not in env.ledger.outstanding_slots()

    # Wait for the real FreeList refill to return the released slot.
    for _ in range(4):
        await env.drive_cycle(ready=(0, 0, 0))
    req2 = owner_alloc_seq(0, 500)
    alloc_out = await env.alloc(req2)
    new_slot = alloc_out.slot(0)
    assert new_slot == slot, f"expected released slot {slot} to be reused, got {new_slot}"

    # First enqueue on the recycled slot is a blocked C_TM with no hint.
    second = build_enq(new_slot, req2.rob_idx, req2.lq_idx, CAUSE_TM, tlb_id=7)
    enq2 = await env.offer(second)
    assert enq2.accepted(0) and enq2.event(0).kind == "first_enqueue"
    await assert_slots_never_selected(env, [new_slot], 4, ready=(1, 1, 1))

    # Legal slow hint id=7 unblocks the new UID and it fires once.
    await pulse(
        env,
        ready=(1, 1, 1),
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=7,
    )
    response = await expect_slot_fire(env, new_slot, timeout_cycles=10)
    assert response.replay_queue_idx == new_slot
    await complete_all(env, [new_slot])

    # Cancel the remaining allocated pending slots and settle the ledger.
    for other_slot, other_alloc in items:
        if other_slot in env.ledger.outstanding_slots():
            await pulse_redirect(env, other_alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
