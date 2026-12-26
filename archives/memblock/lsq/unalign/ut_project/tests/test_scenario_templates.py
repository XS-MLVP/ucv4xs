"""Real-DUT scenario tests for the remaining active UnalignQueue scenarios.

Every test drives and observes the real native DUT only through the public
transaction API in `ut_project/env/__init__.py` (no physical pin access, no
extra `Step` inside the Execution) and is associated with an already declared
verification-spec scenario through `@pytest.mark.scenario(...)`.

Independent expected values are derived from the input history and public
contract rules in `docs/spec/verification/UnalignQueue.md` sections 2, 3 and 8:
* accepted requests are consumed in acceptance order;
* head/forward paddr is {input paddr[47:12], 12'b0} with low 12 bits always 0;
* full SqPtr identity is (first_flag, second_flag, value);
* slot = accepted order mod 2 with tail rollback on cancellation;
* reset aborts old UIDs and is never counted as a Deq consume;
* a cancelled UID is settled only after a same-slot new UID is consumed.

The checker inside the env compares every cycle/channel against the same
independent ledger; these tests additionally assert the agent API's observed
acceptance edge, first contracted response fields and bounded finish closure.
"""

from __future__ import annotations

import random

import pytest

from env.transactions import (
    EnvTimeoutError,
    LaneSample,
    PAGE_MASK,
    PAGE_OFFSET_BITS,
    SqPtr,
    output_paddr,
)


def _sq(code: int) -> SqPtr:
    code &= 0xFF
    return SqPtr((code >> 7) & 1, (code >> 6) & 1, code & 0x3F)


def _paddr(page: int, offset: int = 0) -> int:
    return ((page & PAGE_MASK) << PAGE_OFFSET_BITS) | (offset & 0xFFF)


def _assert_consume(
    rec,
    *,
    uid: int,
    sq: SqPtr,
    input_paddr: int,
    slot: int | None = None,
    cycle: int | None = None,
) -> None:
    assert rec.uid == uid
    if slot is not None:
        assert rec.slot == slot
    assert rec.sq == sq
    assert rec.observed_sq == sq
    assert rec.input_paddr == input_paddr
    assert rec.paddr == output_paddr(input_paddr)
    assert rec.observed_paddr == output_paddr(input_paddr)
    assert rec.observed_paddr & 0xFFF == 0
    if cycle is not None:
        assert rec.cycle == cycle


@pytest.mark.scenario("S-ADMIT-SQ-IDENTITY-256")
async def test_scenario_admit_sq_identity_256(env):
    """Directed walk over all 256 full SqPtr codes plus single-field negatives."""
    await env.reset()
    await env.set_deq_ready(False)

    uid = 1000
    for code in range(256):
        sq = _sq(code)
        await env.set_addr_ready_ptr(sq)

        # Single-field perturbed mismatch, rotating which field is perturbed.
        field = code % 3
        if field == 0:
            bad = SqPtr(sq.first_flag ^ 1, sq.second_flag, sq.value)
        elif field == 1:
            bad = SqPtr(sq.first_flag, sq.second_flag ^ 1, sq.value)
        else:
            bad = SqPtr(sq.first_flag, sq.second_flag, sq.value ^ 1)
        bad_lane = code % 2
        bad_uid = uid
        uid += 1
        bad_res = await env.attempt(
            uid=bad_uid, lane=bad_lane, sq=bad,
            paddr=_paddr(0x9000 + code, 0x100 + code), cycles=1,
        )
        assert bad_res.accepted is False
        assert bad_res.accepted_cycle is None

        # Positive control: exact full-SQ match on the other lane.
        lane = 1 - bad_lane
        good_uid = uid
        uid += 1
        paddr = _paddr(0x10000 + code * 7 + 1, (code * 37 + 0x123) & 0xFFF)
        offer = await env.offer(uid=good_uid, lane=lane, sq=sq, paddr=paddr)
        assert offer.accepted is True
        assert env.model.active_uids == (good_uid,)

        await env.set_deq_ready(True)
        rec = await env.wait_consume(timeout_cycles=8)
        await env.set_deq_ready(False)
        _assert_consume(
            rec, uid=good_uid, slot=code % 2, sq=sq, input_paddr=paddr
        )

    assert env.model.accepted_count == 256
    assert env.model.consumed_count == 256
    assert env.model.rejected_attempt_count == 256
    assert env.model.active_uids == ()
    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 256
    assert summary.consumed == 256
    assert summary.cancelled == 0
    assert summary.reset_aborted == 0
    assert summary.pending_cancel_uids == ()
    assert summary.active_uids == ()


@pytest.mark.scenario("S-ORDER-SPARSE")
async def test_scenario_order_sparse(env):
    """Strict SQ order with sparse store gaps, alternating lanes and backpressure."""
    await env.reset()
    await env.set_deq_ready(False)

    codes = [2, 5, 9, 14, 20, 27]
    pages = [0x210, 0x220, 0x230, 0x240, 0x250, 0x260]
    requests = []
    for idx, code in enumerate(codes):
        sq = _sq(code)
        paddr = _paddr(pages[idx], 0x100 + idx * 0x37)
        requests.append((idx, idx % 2, sq, paddr))

    def meta(idx):
        uid, lane, sq, paddr = requests[idx]
        return uid, lane, sq, paddr

    consumed = []
    for base in (0, 2, 4):
        pair = requests[base:base + 2]
        for uid, lane, sq, paddr in pair:
            await env.set_addr_ready_ptr(sq)
            offer = await env.offer(uid=uid, lane=lane, sq=sq, paddr=paddr)
            assert offer.accepted is True
        assert env.model.active_uids == (base, base + 1)
        # Backpressure window before releasing the pair.
        await env.step(2 if base == 0 else 1)
        await env.set_deq_ready(True)
        rec0 = await env.wait_consume(timeout_cycles=8)
        rec1 = await env.wait_consume(timeout_cycles=8)
        await env.set_deq_ready(False)
        for rec, (uid, lane, sq, paddr), slot in (
            (rec0, pair[0], 0),
            (rec1, pair[1], 1),
        ):
            _assert_consume(
                rec, uid=uid, slot=slot, sq=sq, input_paddr=paddr
            )
            consumed.append(rec)
        assert env.model.active_uids == ()
        assert env.obligations()["active_slots"] == ()

    # Verify strict acceptance order across all six sparse requests.
    assert [rec.uid for rec in consumed] == [0, 1, 2, 3, 4, 5]
    cycles = [rec.cycle for rec in consumed]
    assert cycles == sorted(cycles) and len(set(cycles)) == len(cycles)
    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 6
    assert summary.consumed == 6
    assert summary.cancelled == 0
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-ORDER-WRAP")
async def test_scenario_order_wrap(env):
    """Four rounds of two-slot accept/consume keep SQ program order."""
    await env.reset()
    await env.set_deq_ready(False)

    codes = [0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17]
    pages = [0x300 + idx * 0x11 for idx in range(8)]
    for round_idx in range(4):
        base = round_idx * 2
        for j in (0, 1):
            idx = base + j
            sq = _sq(codes[idx])
            paddr = _paddr(pages[idx], 0x200 + idx * 0x29)
            await env.set_addr_ready_ptr(sq)
            offer = await env.offer(
                uid=idx, lane=idx % 2, sq=sq, paddr=paddr
            )
            assert offer.accepted is True
        assert env.model.active_uids == (base, base + 1)
        assert env.obligations()["active_slots"] == (0, 1)
        await env.step(1)
        await env.set_deq_ready(True)
        c0 = await env.wait_consume(timeout_cycles=8)
        c1 = await env.wait_consume(timeout_cycles=8)
        await env.set_deq_ready(False)
        for offset, rec in ((0, c0), (1, c1)):
            idx = base + offset
            sq = _sq(codes[idx])
            paddr = _paddr(pages[idx], 0x200 + idx * 0x29)
            _assert_consume(
                rec, uid=idx, slot=offset, sq=sq, input_paddr=paddr
            )
        assert env.model.active_uids == ()
        assert env.obligations()["active_slots"] == ()

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 8
    assert summary.consumed == 8
    assert summary.cancelled == 0
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-PAGE-WALK")
async def test_scenario_page_walk(env):
    """Walking-1/walking-0 plus boundary pages preserve paddr[47:12], low 12 = 0."""
    await env.reset()
    await env.set_deq_ready(False)

    all_ones = PAGE_MASK
    pages = (
        [1 << bit for bit in range(36)]
        + [all_ones ^ (1 << bit) for bit in range(36)]
        + [0, all_ones]
    )
    assert len(pages) == 74
    assert pages[0] == 1 and pages[35] == (1 << 35)
    assert pages[36] == (all_ones ^ 1) and pages[71] == (all_ones ^ (1 << 35))
    assert pages[72] == 0 and pages[73] == all_ones

    uid = 2000
    for idx, page in enumerate(pages):
        sq = _sq(0x40 + idx)
        offset = (0x111 + idx * 0x59) & 0xFFF
        paddr = _paddr(page, offset)
        lane = idx % 2
        await env.set_addr_ready_ptr(sq)
        if idx % 2 == 0:
            # With backpressure: observe forward/head payload while held.
            await env.set_deq_ready(False)
            offer = await env.offer(uid=uid, lane=lane, sq=sq, paddr=paddr)
            assert offer.accepted is True
            await env.step(1)
            await env.set_deq_ready(True)
            rec = await env.wait_consume(timeout_cycles=8)
            await env.set_deq_ready(False)
        else:
            # No backpressure: accept and consume on the following edge.
            await env.set_deq_ready(True)
            offer = await env.offer(uid=uid, lane=lane, sq=sq, paddr=paddr)
            assert offer.accepted is True
            rec = await env.wait_consume(timeout_cycles=8)
        _assert_consume(
            rec, uid=uid, slot=idx % 2, sq=sq, input_paddr=paddr
        )
        assert rec.observed_paddr == page << PAGE_OFFSET_BITS
        assert rec.observed_paddr & 0xFFF == 0
        uid += 1

    assert env.model.accepted_count == 74
    assert env.model.consumed_count == 74
    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 74
    assert summary.consumed == 74
    assert summary.cancelled == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-PAGE-TWO-SLOT")
async def test_scenario_page_two_slot(env):
    """Two occupied slots expose their own page/sqIdx simultaneously."""
    await env.reset()
    await env.set_deq_ready(False)

    sq1, sq2 = _sq(0x20), _sq(0x21)
    p1 = _paddr(0x12345, 0xABC)
    p2 = _paddr(0xABCDE, 0x123)
    await env.set_addr_ready_ptr(sq1)
    o1 = await env.offer(uid=1, lane=0, sq=sq1, paddr=p1)
    assert o1.accepted is True
    await env.set_addr_ready_ptr(sq2)
    o2 = await env.offer(uid=2, lane=1, sq=sq2, paddr=p2)
    assert o2.accepted is True
    assert env.model.active_uids == (1, 2)
    assert env.obligations()["active_slots"] == (0, 1)

    # Checker compares forwardValid[0..1]=11 and both slot payloads each cycle.
    await env.step(2)

    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    c2 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c1, uid=1, slot=0, sq=sq1, input_paddr=p1)
    _assert_consume(c2, uid=2, slot=1, sq=sq2, input_paddr=p2)
    assert c1.observed_paddr == 0x12345000
    assert c2.observed_paddr == 0xABCDE000
    assert c1.observed_paddr & 0xFFF == 0
    assert c2.observed_paddr & 0xFFF == 0
    assert env.obligations()["active_slots"] == ()
    await env.step(1)

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 2
    assert summary.consumed == 2
    assert summary.cancelled == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-FORWARD-ACTIVE")
async def test_scenario_forward_active(env):
    """One-slot and two-slot forwardValid/payload are observed while active."""
    await env.reset()
    await env.set_deq_ready(False)

    sq1, sq2 = _sq(0x30), _sq(0x31)
    p1 = _paddr(0x11111, 0x234)
    p2 = _paddr(0x22222, 0x345)
    await env.set_addr_ready_ptr(sq1)
    o1 = await env.offer(uid=1, lane=0, sq=sq1, paddr=p1)
    assert o1.accepted is True
    assert env.obligations()["active_slots"] == (0,)
    # Single active slot: checker compares forwardValid[0]=1 payload each cycle.
    await env.step(3)

    await env.set_addr_ready_ptr(sq2)
    o2 = await env.offer(uid=2, lane=1, sq=sq2, paddr=p2)
    assert o2.accepted is True
    assert env.obligations()["active_slots"] == (0, 1)
    # Both slots active: checker compares forwardValid[0..1]=11 payloads.
    await env.step(3)

    # Drain both in acceptance order; both slots must become invalid afterwards.
    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    c2 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c1, uid=1, slot=0, sq=sq1, input_paddr=p1)
    _assert_consume(c2, uid=2, slot=1, sq=sq2, input_paddr=p2)
    assert env.obligations()["active_slots"] == ()
    await env.step(2)  # observe cleared forwardValid=00 and head valid=0

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 2
    assert summary.consumed == 2
    assert summary.cancelled == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-FORWARD-CLEAR")
async def test_scenario_forward_clear(env):
    """Consume, redirect-cancel and reset each clear forwardValid after the edge."""
    await env.reset()
    await env.set_deq_ready(False)

    # Consume path: accept two slots, consume both, observe cleared slots.
    sq1, sq2 = _sq(0x10), _sq(0x11)
    p1, p2 = _paddr(0x100, 0x111), _paddr(0x110, 0x222)
    await env.set_addr_ready_ptr(sq1)
    assert (await env.offer(uid=1, lane=0, sq=sq1, paddr=p1)).accepted
    await env.set_addr_ready_ptr(sq2)
    assert (await env.offer(uid=2, lane=1, sq=sq2, paddr=p2)).accepted
    assert env.obligations()["active_slots"] == (0, 1)
    await env.step(1)

    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    c2 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c1, uid=1, slot=0, sq=sq1, input_paddr=p1)
    _assert_consume(c2, uid=2, slot=1, sq=sq2, input_paddr=p2)
    assert env.obligations()["active_slots"] == ()
    await env.step(1)  # observe cleared forwardValid=00 after consume edges

    # Reuse consumed slots 0 and 1 with new identities.
    sq3, sq4 = _sq(0x12), _sq(0x13)
    p3, p4 = _paddr(0x120, 0x333), _paddr(0x130, 0x444)
    await env.set_addr_ready_ptr(sq3)
    assert (await env.offer(uid=3, lane=0, sq=sq3, paddr=p3)).accepted
    await env.set_addr_ready_ptr(sq4)
    assert (await env.offer(uid=4, lane=1, sq=sq4, paddr=p4)).accepted
    assert env.obligations()["active_slots"] == (0, 1)
    await env.step(1)

    # Cancel path: redirect equal cutoff cancels the younger slot 1 only.
    outcome = await env.redirect(sq4)
    assert outcome.cancel_uids == (4,)
    assert outcome.cancel_count == 1
    assert outcome.consumed_uids == ()
    assert env.model.active_uids == (3,)
    assert env.model.pending_witness_uids() == (4,)
    await env.step(1)  # observe slot 1 cleared, slot 0 still valid

    # Reuse the cancelled slot 1 with a new UID, then drain survivors.
    sq5 = _sq(0x14)
    p5 = _paddr(0x140, 0x555)
    await env.set_addr_ready_ptr(sq5)
    assert (await env.offer(uid=5, lane=1, sq=sq5, paddr=p5)).accepted
    assert env.obligations()["active_slots"] == (0, 1)
    await env.step(1)
    await env.set_deq_ready(True)
    c3 = await env.wait_consume(timeout_cycles=8)
    c5 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c3, uid=3, slot=0, sq=sq3, input_paddr=p3)
    _assert_consume(c5, uid=5, slot=1, sq=sq5, input_paddr=p5)
    assert env.model.pending_witness_uids() == ()
    rec4 = next(item for item in env.offer_records() if item.uid == 4)
    assert rec4.status == "cancelled"
    assert rec4.cancel_witnessed is True

    # Reset path: two in-flight entries, then reset aborts both.
    sq6, sq7 = _sq(0x15), _sq(0x16)
    p6, p7 = _paddr(0x150, 0x666), _paddr(0x160, 0x777)
    await env.set_addr_ready_ptr(sq6)
    assert (await env.offer(uid=6, lane=0, sq=sq6, paddr=p6)).accepted
    await env.set_addr_ready_ptr(sq7)
    assert (await env.offer(uid=7, lane=1, sq=sq7, paddr=p7)).accepted
    assert env.obligations()["active_slots"] == (0, 1)
    await env.step(1)
    reset_outcome = await env.reset()
    assert reset_outcome.aborted_uids == (6, 7)
    assert reset_outcome.occupancy_before == 2
    assert env.model.active_uids == ()
    assert env.model.consumed_count == 4
    assert env.model.reset_aborted_count == 2
    await env.step(1)  # observe cleared forwardValid=00 after reset edge

    # Reuse slot 0 after reset with a new UID and consume it.
    sq8 = _sq(0x17)
    p8 = _paddr(0x170, 0x888)
    await env.set_addr_ready_ptr(sq8)
    assert (await env.offer(uid=8, lane=0, sq=sq8, paddr=p8)).accepted
    assert env.obligations()["active_slots"] == (0,)
    await env.set_deq_ready(True)
    c8 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c8, uid=8, slot=0, sq=sq8, input_paddr=p8)

    rec6 = next(item for item in env.offer_records() if item.uid == 6)
    rec7 = next(item for item in env.offer_records() if item.uid == 7)
    assert rec6.status == "reset_aborted"
    assert rec7.status == "reset_aborted"

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 8
    assert summary.consumed == 5
    assert summary.cancelled == 1
    assert summary.reset_aborted == 2
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-IDLE-DISABLED-PAYLOAD")
async def test_scenario_idle_disabled_payload(env):
    """Disabled lane payload changes do not affect old entries or ready formula."""
    await env.reset()
    await env.set_deq_ready(False)

    sq1 = _sq(0x50)
    p1 = _paddr(0x55555, 0xABC)
    await env.set_addr_ready_ptr(sq1)
    assert (await env.offer(uid=1, lane=0, sq=sq1, paddr=p1)).accepted
    assert env.model.active_uids == (1,)

    # One entry present (not full): disabled lane payload/pointer changes each cycle.
    ptr_cycle = [_sq(0x51), sq1, _sq(0x52), sq1]
    for i, ptr in enumerate(ptr_cycle):
        sq_d0 = ptr if i % 2 == 0 else _sq(0x60 + i)
        sq_d1 = _sq(0x70 + i)
        await env.set_disabled_lane(
            0, sq=sq_d0, paddr=_paddr(0x700 + i, 0x100 + i)
        )
        await env.set_disabled_lane(
            1, sq=sq_d1, paddr=_paddr(0x800 + i, 0x200 + i)
        )
        await env.set_addr_ready_ptr(ptr)
        await env.step(1)
        assert env.model.accepted_count == 1
        assert env.model.active_uids == (1,)

    # Second entry makes the pool full; disabled payload keeps changing.
    sq2 = _sq(0x52)
    p2 = _paddr(0x66666, 0xDEF)
    await env.set_addr_ready_ptr(sq2)
    assert (await env.offer(uid=2, lane=1, sq=sq2, paddr=p2)).accepted
    assert env.model.active_uids == (1, 2)
    for i in range(4):
        ptr = sq2 if i % 2 == 0 else _sq(0x80 + i)
        await env.set_disabled_lane(
            0, sq=ptr, paddr=_paddr(0x900 + i, 0x300 + i)
        )
        await env.set_disabled_lane(
            1, sq=ptr, paddr=_paddr(0xA00 + i, 0x400 + i)
        )
        await env.set_addr_ready_ptr(ptr)
        await env.step(1)
        assert env.model.accepted_count == 2
        assert env.model.active_uids == (1, 2)

    # Release ready and consume old entries while disabled payload changes.
    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c1, uid=1, slot=0, sq=sq1, input_paddr=p1)
    await env.set_disabled_lane(0, sq=_sq(0x90), paddr=_paddr(0xB00, 0x555))
    await env.set_disabled_lane(1, sq=_sq(0x91), paddr=_paddr(0xC00, 0x666))
    await env.set_addr_ready_ptr(_sq(0x90))
    c2 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c2, uid=2, slot=1, sq=sq2, input_paddr=p2)
    await env.step(1)

    assert env.model.rejected_attempt_count == 0
    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 2
    assert summary.consumed == 2
    assert summary.cancelled == 0
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-REDIRECT-ZERO-AND-BLOCK")
async def test_scenario_redirect_zero_and_block(env):
    """Redirect blocks matching ready on an empty queue with zero cancellation."""
    await env.reset()
    await env.set_deq_ready(False)

    sq_a, sq_b = _sq(0x18), _sq(0x19)
    cutoff = _sq(0x1A)
    await env.set_addr_ready_ptr(sq_a)
    # Both lanes carry valid requests during the redirect cycle; lane 0 matches
    # addrReadyPtr and is blocked only by redirect.
    blocked0 = LaneSample(1, sq_a, _paddr(0x11111, 0x000), 150)
    blocked1 = LaneSample(1, sq_b, _paddr(0x22222, 0x000), 151)

    outcome = await env.redirect(cutoff, lane0=blocked0, lane1=blocked1)
    assert outcome.cancel_uids == ()
    assert outcome.cancel_count == 0
    assert outcome.consumed_uids == ()
    assert env.model.accepted_count == 0
    assert env.model.rejected_attempt_count == 2
    assert env.model.active_uids == ()
    assert env.model.cancelled_count == 0
    assert env.model.consumed_count == 0
    # During the redirect cycle the checker compares ready[0..1]=0 even though
    # lane 0 sqIdx equals addrReadyPtr; after release ready formula is normal.
    await env.step(1)
    assert env.model.accepted_count == 0

    # Resend the matching request after releasing redirect.
    p1 = _paddr(0x33333, 0x111)
    offer = await env.offer(uid=1, lane=0, sq=sq_a, paddr=p1)
    assert offer.accepted is True
    assert env.model.active_uids == (1,)
    await env.set_deq_ready(True)
    rec = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(rec, uid=1, slot=0, sq=sq_a, input_paddr=p1)
    await env.step(1)

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 1
    assert summary.consumed == 1
    assert summary.cancelled == 0
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-REDIRECT-SQ-FLAGS-WRAP")
async def test_scenario_redirect_sq_flags_wrap(env):
    """Equal/older/younger cancel classification across the four-ring SQ codes."""
    # (prefix_code, suffix_code, cutoff_code); cutoff cancels equal/younger suffix
    # and never the older prefix head.  Codes cover value 0/63, second_flag and
    # first_flag flips, and the 0xFF->0x00 ring wrap.
    samples = [
        (0x00, 0x01, 0x01),
        (0x02, 0x04, 0x03),
        (0x3F, 0x40, 0x40),
        (0x40, 0x41, 0x41),
        (0x7E, 0x7F, 0x7F),
        (0x7F, 0x80, 0x80),
        (0x80, 0x81, 0x81),
        (0xBE, 0xBF, 0xBF),
        (0xBF, 0xC0, 0xC0),
        (0xC0, 0xC1, 0xC1),
        (0xFE, 0xFF, 0xFF),
        (0xFF, 0x00, 0x00),
    ]
    uid_base = 3000
    expected_accepted = 0
    expected_consumed = 0
    expected_cancelled = 0

    for idx, (pre_code, suf_code, cut_code) in enumerate(samples):
        pre_sq, suf_sq, cut_sq = _sq(pre_code), _sq(suf_code), _sq(cut_code)
        wit_code = (suf_code + 1) & 0xFF
        wit_sq = _sq(wit_code)
        p_pre = _paddr(0x1000 + idx * 3, 0x100 + idx)
        p_suf = _paddr(0x2000 + idx * 3, 0x200 + idx)
        p_wit = _paddr(0x3000 + idx * 3, 0x300 + idx)
        uid_pre, uid_suf, uid_wit = uid_base, uid_base + 1, uid_base + 2
        uid_base += 10

        reset_outcome = await env.reset()
        assert reset_outcome.occupancy_before == 0
        assert reset_outcome.aborted_uids == ()
        await env.set_deq_ready(False)

        await env.set_addr_ready_ptr(pre_sq)
        assert (await env.offer(uid=uid_pre, lane=0, sq=pre_sq, paddr=p_pre)).accepted
        await env.set_addr_ready_ptr(suf_sq)
        assert (await env.offer(uid=uid_suf, lane=1, sq=suf_sq, paddr=p_suf)).accepted
        assert env.model.active_uids == (uid_pre, uid_suf)

        # Independent classification check: prefix survives, suffix cancels.
        assert not pre_sq.is_not_before(cut_sq)
        assert suf_sq.is_not_before(cut_sq)
        outcome = await env.redirect(cut_sq)
        assert outcome.cancel_uids == (uid_suf,)
        assert outcome.cancel_count == 1
        assert outcome.consumed_uids == ()
        assert env.model.active_uids == (uid_pre,)
        assert env.model.pending_witness_uids() == (uid_suf,)
        await env.step(1)

        await env.set_deq_ready(True)
        rec_pre = await env.wait_consume(timeout_cycles=8)
        await env.set_deq_ready(False)
        _assert_consume(
            rec_pre, uid=uid_pre, slot=0, sq=pre_sq, input_paddr=p_pre
        )
        assert env.model.pending_witness_uids() == (uid_suf,)

        await env.set_addr_ready_ptr(wit_sq)
        assert (await env.offer(uid=uid_wit, lane=1, sq=wit_sq, paddr=p_wit)).accepted
        assert env.obligations()["active_slots"] == (1,)
        await env.step(1)
        await env.set_deq_ready(True)
        rec_wit = await env.wait_consume(timeout_cycles=8)
        await env.set_deq_ready(False)
        _assert_consume(
            rec_wit, uid=uid_wit, slot=1, sq=wit_sq, input_paddr=p_wit
        )
        assert env.model.pending_witness_uids() == ()
        rec_suf = next(item for item in env.offer_records() if item.uid == uid_suf)
        assert rec_suf.status == "cancelled"
        assert rec_suf.cancel_witnessed is True
        expected_accepted += 3
        expected_consumed += 2
        expected_cancelled += 1

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == expected_accepted == 36
    assert summary.consumed == expected_consumed == 24
    assert summary.cancelled == expected_cancelled == 12
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-REDIRECT-CONSECUTIVE")
async def test_scenario_redirect_consecutive(env):
    """Consecutive/adjacent redirects cancel suffixes and accumulate cancel counts."""
    await env.reset()
    await env.set_deq_ready(False)

    codes = [0x10, 0x11, 0x13, 0x14, 0x15, 0x16]
    uids = [11, 12, 13, 14, 15, 16]
    pages = [0x400 + idx * 0x11 for idx in range(6)]

    def paddr_for(idx):
        return _paddr(pages[idx], 0x100 + idx * 0x2B)

    # Accept first pair: u1 (head) and u2 (younger suffix).
    await env.set_addr_ready_ptr(_sq(codes[0]))
    assert (await env.offer(uid=uids[0], lane=0, sq=_sq(codes[0]), paddr=paddr_for(0))).accepted
    await env.set_addr_ready_ptr(_sq(codes[1]))
    assert (await env.offer(uid=uids[1], lane=1, sq=_sq(codes[1]), paddr=paddr_for(1))).accepted

    # Redirect 1 cancels 1 suffix; redirect 2 is consecutive and cancels 0.
    r1 = await env.redirect(_sq(codes[1]))
    assert r1.cancel_uids == (uids[1],)
    assert r1.cancel_count == 1
    assert r1.consumed_uids == ()
    assert env.model.active_uids == (uids[0],)
    r2 = await env.redirect(_sq(codes[1] + 1))
    assert r2.cancel_uids == ()
    assert r2.cancel_count == 0
    assert r2.consumed_uids == ()
    assert r2.cycle == r1.cycle + 1
    assert env.model.active_uids == (uids[0],)

    # Consume surviving head u1.
    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c1, uid=uids[0], slot=0, sq=_sq(codes[0]), input_paddr=paddr_for(0))

    # Accept u3 (head) and u4 (younger suffix), then redirect cancels u4.
    await env.set_addr_ready_ptr(_sq(codes[2]))
    assert (await env.offer(uid=uids[2], lane=0, sq=_sq(codes[2]), paddr=paddr_for(2))).accepted
    await env.set_addr_ready_ptr(_sq(codes[3]))
    assert (await env.offer(uid=uids[3], lane=1, sq=_sq(codes[3]), paddr=paddr_for(3))).accepted
    r3 = await env.redirect(_sq(codes[3]))
    assert r3.cancel_uids == (uids[3],)
    assert r3.cancel_count == 1
    assert env.model.active_uids == (uids[2],)

    # Gap accept: new UID u5 on rolled-back tail; adjacent redirect cancels it too
    # (cumulative 2 cancelled entries across consecutive recovery steps).
    await env.set_addr_ready_ptr(_sq(codes[4]))
    assert (await env.offer(uid=uids[4], lane=1, sq=_sq(codes[4]), paddr=paddr_for(4))).accepted
    assert env.model.active_uids == (uids[2], uids[4])
    r4 = await env.redirect(_sq(codes[4]))
    assert r4.cancel_uids == (uids[4],)
    assert r4.cancel_count == 1
    r5 = await env.redirect(_sq(codes[4] + 1))
    assert r5.cancel_uids == ()
    assert r5.cancel_count == 0
    assert r5.cycle == r4.cycle + 1
    assert env.model.active_uids == (uids[2],)

    # Consume surviving head u3 (slot 1); this witnesses cancelled u2 on slot 1.
    await env.set_deq_ready(True)
    c2 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c2, uid=uids[2], slot=1, sq=_sq(codes[2]), input_paddr=paddr_for(2))
    assert env.model.pending_witness_uids() == (uids[3], uids[4])

    # Reuse slot 0 with u6; consuming it witnesses cancelled u4 and u5 on slot 0.
    await env.set_addr_ready_ptr(_sq(codes[5]))
    assert (await env.offer(uid=uids[5], lane=0, sq=_sq(codes[5]), paddr=paddr_for(5))).accepted
    assert env.obligations()["active_slots"] == (0,)
    await env.set_deq_ready(True)
    c3 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c3, uid=uids[5], slot=0, sq=_sq(codes[5]), input_paddr=paddr_for(5))
    assert env.model.pending_witness_uids() == ()
    await env.step(1)

    for uid in uids[1:2] + uids[3:5]:
        rec = next(item for item in env.offer_records() if item.uid == uid)
        assert rec.status == "cancelled"
        assert rec.cancel_witnessed is True

    # Cancel-two recovery: both active entries are uncommitted speculative
    # suffix (empty committed prefix), so a cutoff equal to the oldest entry
    # cancels both entries and rolls the tail back by two.
    sq_c0, sq_c1 = _sq(0x20), _sq(0x21)
    p_c0, p_c1 = _paddr(0x500, 0x111), _paddr(0x600, 0x222)
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(sq_c0)
    assert (await env.offer(uid=21, lane=0, sq=sq_c0, paddr=p_c0)).accepted
    await env.set_addr_ready_ptr(sq_c1)
    assert (await env.offer(uid=22, lane=1, sq=sq_c1, paddr=p_c1)).accepted
    assert env.model.active_uids == (21, 22)
    assert env.obligations()["active_slots"] == (1, 0)

    r6 = await env.redirect(sq_c0, head_committed=False)
    assert r6.cancel_uids == (21, 22)
    assert r6.cancel_count == 2
    assert r6.consumed_uids == ()
    assert env.model.active_uids == ()
    assert env.model.consumed_count == 3
    assert env.model.cancelled_count == 5
    assert env.model.pending_witness_uids() == (22, 21)
    await env.step(1)

    # Reuse both rolled-back slots with new UIDs; consuming them witnesses the
    # two cancelled entries (slot 1 first, then slot 0).
    sq_c2, sq_c3 = _sq(0x22), _sq(0x23)
    p_c2, p_c3 = _paddr(0x700, 0x333), _paddr(0x800, 0x444)
    await env.set_addr_ready_ptr(sq_c2)
    assert (await env.offer(uid=23, lane=0, sq=sq_c2, paddr=p_c2)).accepted
    await env.set_addr_ready_ptr(sq_c3)
    assert (await env.offer(uid=24, lane=1, sq=sq_c3, paddr=p_c3)).accepted
    assert env.obligations()["active_slots"] == (1, 0)
    await env.set_deq_ready(True)
    c4 = await env.wait_consume(timeout_cycles=8)
    c5 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c4, uid=23, slot=1, sq=sq_c2, input_paddr=p_c2)
    _assert_consume(c5, uid=24, slot=0, sq=sq_c3, input_paddr=p_c3)
    assert env.model.pending_witness_uids() == ()
    for uid in (21, 22):
        rec = next(item for item in env.offer_records() if item.uid == uid)
        assert rec.status == "cancelled"
        assert rec.cancel_witnessed is True
    await env.step(1)

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 10
    assert summary.consumed == 5
    assert summary.cancelled == 5
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-REUSE-AFTER-CANCEL")
async def test_scenario_reuse_after_cancel(env):
    """Cancelled suffix slot is reused by a new UID whose consume witnesses it."""
    await env.reset()
    await env.set_deq_ready(False)

    sq1, sq2, sq3, sq4 = _sq(0x20), _sq(0x21), _sq(0x22), _sq(0x23)
    p1 = _paddr(0x500, 0x111)
    p2 = _paddr(0x600, 0x222)
    p3 = _paddr(0x600, 0x333)  # same page as cancelled u2, different offset
    p4 = _paddr(0x700, 0x444)  # different page
    await env.set_addr_ready_ptr(sq1)
    assert (await env.offer(uid=1, lane=0, sq=sq1, paddr=p1)).accepted
    await env.set_addr_ready_ptr(sq2)
    assert (await env.offer(uid=2, lane=1, sq=sq2, paddr=p2)).accepted
    assert env.model.active_uids == (1, 2)

    outcome = await env.redirect(sq2)
    assert outcome.cancel_uids == (2,)
    assert outcome.cancel_count == 1
    assert outcome.consumed_uids == ()
    assert env.model.active_uids == (1,)
    assert env.model.pending_witness_uids() == (2,)
    assert env.model.consumed_count == 0
    assert env.model.cancelled_count == 1
    await env.step(1)

    # New UID on the rolled-back slot 1 with a new sqIdx (same page as u2).
    await env.set_addr_ready_ptr(sq3)
    assert (await env.offer(uid=3, lane=1, sq=sq3, paddr=p3)).accepted
    assert env.model.active_uids == (1, 3)
    assert env.obligations()["active_slots"] == (0, 1)
    await env.step(2)

    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c1, uid=1, slot=0, sq=sq1, input_paddr=p1)
    c2 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c2, uid=3, slot=1, sq=sq3, input_paddr=p3)
    assert env.model.pending_witness_uids() == ()
    rec2 = next(item for item in env.offer_records() if item.uid == 2)
    assert rec2.status == "cancelled"
    assert rec2.cancel_witnessed is True

    # Different-page new UID on slot 0 after u1's consume.
    await env.set_addr_ready_ptr(sq4)
    assert (await env.offer(uid=4, lane=0, sq=sq4, paddr=p4)).accepted
    assert env.obligations()["active_slots"] == (0,)
    await env.set_deq_ready(True)
    c3 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    _assert_consume(c3, uid=4, slot=0, sq=sq4, input_paddr=p4)
    await env.step(1)

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 4
    assert summary.consumed == 3
    assert summary.cancelled == 1
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.scenario("S-REUSE-SAME-PAGE")
async def test_scenario_reuse_same_page(env):
    """Same-page reuse still distinguishes full sqIdx; different pages also settle."""
    await env.reset()
    await env.set_deq_ready(False)

    page_p, page_q = 0x800, 0x900
    page_r, page_s = 0xA00, 0xB00
    page_t, page_u = 0xC00, 0xD00
    codes = [0x01, 0x02, 0x41, 0x82, 0x83, 0x84, 0x85, 0x86, 0xC7]
    sqs = [_sq(code) for code in codes]
    paddrs = [
        _paddr(page_p, 0x011),
        _paddr(page_q, 0x022),
        _paddr(page_p, 0x033),  # same page as u1, different flags/value
        _paddr(page_q, 0x044),  # same page as u2, different flags/value
        _paddr(page_r, 0x055),
        _paddr(page_s, 0x066),
        _paddr(page_t, 0x077),
        _paddr(page_u, 0x088),
        _paddr(page_u, 0x099),  # same page as cancelled u8, new sqIdx
    ]
    expected_slots = [0, 1, 0, 1, 0, 1, 0, 1, 1]

    def assert_record(rec, idx):
        _assert_consume(
            rec,
            uid=idx + 1,
            slot=expected_slots[idx],
            sq=sqs[idx],
            input_paddr=paddrs[idx],
        )

    # Initial pair establishes consumed slots 0 and 1.
    for idx in (0, 1):
        await env.set_addr_ready_ptr(sqs[idx])
        assert (await env.offer(uid=idx + 1, lane=idx % 2, sq=sqs[idx], paddr=paddrs[idx])).accepted
    await env.set_deq_ready(True)
    c0 = await env.wait_consume(timeout_cycles=8)
    c1 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    assert_record(c0, 0)
    assert_record(c1, 1)
    # Same page, different full SqPtr identity in slot 0.
    await env.set_addr_ready_ptr(sqs[2])
    assert (await env.offer(uid=3, lane=0, sq=sqs[2], paddr=paddrs[2])).accepted
    assert env.obligations()["active_slots"] == (0,)
    await env.step(1)
    await env.set_deq_ready(True)
    c2 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    assert_record(c2, 2)
    # Same page, different full SqPtr identity in slot 1.
    await env.set_addr_ready_ptr(sqs[3])
    assert (await env.offer(uid=4, lane=1, sq=sqs[3], paddr=paddrs[3])).accepted
    assert env.obligations()["active_slots"] == (1,)
    await env.step(1)
    await env.set_deq_ready(True)
    c3 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    assert_record(c3, 3)

    # Paired different-page samples.
    for idx in (4, 5):
        await env.set_addr_ready_ptr(sqs[idx])
        assert (await env.offer(uid=idx + 1, lane=idx % 2, sq=sqs[idx], paddr=paddrs[idx])).accepted
    await env.set_deq_ready(True)
    c4 = await env.wait_consume(timeout_cycles=8)
    c5 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    assert_record(c4, 4)
    assert_record(c5, 5)

    # Cancel path: cancel u8 (slot 1), reuse slot 1 with same page and new sqIdx.
    for idx in (6, 7):
        await env.set_addr_ready_ptr(sqs[idx])
        assert (await env.offer(uid=idx + 1, lane=idx % 2, sq=sqs[idx], paddr=paddrs[idx])).accepted
    outcome = await env.redirect(sqs[7])
    assert outcome.cancel_uids == (8,)
    assert outcome.cancel_count == 1
    assert env.model.active_uids == (7,)
    assert env.model.pending_witness_uids() == (8,)
    await env.step(1)
    await env.set_addr_ready_ptr(sqs[8])
    assert (await env.offer(uid=9, lane=1, sq=sqs[8], paddr=paddrs[8])).accepted
    assert env.obligations()["active_slots"] == (0, 1)
    await env.step(1)
    await env.set_deq_ready(True)
    c6 = await env.wait_consume(timeout_cycles=8)
    c8 = await env.wait_consume(timeout_cycles=8)
    await env.set_deq_ready(False)
    assert_record(c6, 6)
    assert_record(c8, 8)
    assert env.model.pending_witness_uids() == ()
    rec8 = next(item for item in env.offer_records() if item.uid == 8)
    assert rec8.status == "cancelled"
    assert rec8.cancel_witnessed is True

    summary = await env.finish(timeout_cycles=16, observe_cycles=2)
    assert summary.accepted == 9
    assert summary.consumed == 8
    assert summary.cancelled == 1
    assert summary.reset_aborted == 0
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.random
@pytest.mark.scenario("S-CONCURRENT-RANDOM")
async def test_scenario_concurrent_random(env):
    """Requested-seed legal traffic with random backpressure and legal redirects."""
    # The fixture already reset the DUT once; no reset is applied during traffic.
    await env.set_deq_ready(False)

    # Derive reproducible sub-seeds from the requested seed wired through the
    # native fixture (received via env.seed) so targeted and full runs replay the
    # same legal traffic.
    seeds = (int(env.seed) ^ 0x5EED1, int(env.seed) ^ 0x5EED2)
    target_per_seed = 24
    uid = 5000
    total_issued = 0
    accepted_meta: dict[int, dict] = {}
    redirect_count = 0
    total_cancelled = 0
    hold_cycles = 0

    for seed in seeds:
        rng = random.Random(seed)
        next_code = 0x08
        seed_issued = 0
        redirect_due = False
        consumed_before = env.model.consumed_count

        for _ in range(1000):
            if seed_issued >= target_per_seed and env.model.all_settled():
                break
            occupancy = env.model.occupancy
            queue = tuple(env.model.queue)
            ready = rng.random() < 0.55
            await env.set_deq_ready(ready)

            pending = bool(env.model.pending_witness_uids())
            want_offer = (
                (seed_issued < target_per_seed or pending) and occupancy < 2
            )
            if want_offer and (
                seed_issued >= target_per_seed
                or pending
                or rng.random() < 0.65
            ):
                gap = rng.choice((1, 1, 2, 3, 5))
                code = next_code & 0xFF
                next_code += gap
                sq = _sq(code)
                page = rng.getrandbits(36)
                offset = rng.getrandbits(12)
                paddr = _paddr(page, offset)
                lane = rng.randrange(2)
                await env.set_addr_ready_ptr(sq)
                offer = await env.offer(
                    uid=uid, lane=lane, sq=sq, paddr=paddr, timeout_cycles=16
                )
                assert offer.accepted is True
                accepted_meta[uid] = {"sq": sq, "input_paddr": paddr}
                uid += 1
                seed_issued += 1
                total_issued += 1
                if seed_issued % 4 == 0:
                    redirect_due = True
            elif occupancy == 2 and (
                redirect_due or rng.random() < 0.2
            ):
                redirect_due = False
                head_uid = queue[0].uid
                younger = queue[1]
                outcome = await env.redirect(younger.sq)
                assert outcome.cancel_uids == (younger.uid,)
                assert outcome.consumed_uids in ((), (head_uid,))
                redirect_count += 1
                total_cancelled += outcome.cancel_count
            else:
                if not ready and occupancy > 0:
                    hold_cycles += 1
                await env.step(1)
        else:
            raise AssertionError(
                f"seed {seed:#x} did not settle in bounded steps; "
                f"obligations={env.obligations()}"
            )

        assert env.model.all_settled()
        assert env.model.active_uids == ()
        seed_consumed = env.model.consumed_count - consumed_before
        for _ in range(seed_consumed):
            rec = await env.wait_consume(timeout_cycles=8)
            meta = accepted_meta[rec.uid]
            _assert_consume(
                rec,
                uid=rec.uid,
                sq=meta["sq"],
                input_paddr=meta["input_paddr"],
            )

    assert total_issued >= target_per_seed * len(seeds)
    assert redirect_count > 0
    assert total_cancelled > 0
    assert hold_cycles > 0

    summary = await env.finish(timeout_cycles=64, observe_cycles=2)
    assert summary.accepted == total_issued
    assert summary.reset_aborted == 0
    assert summary.consumed + summary.cancelled == summary.accepted
    assert summary.cancelled == total_cancelled
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()
