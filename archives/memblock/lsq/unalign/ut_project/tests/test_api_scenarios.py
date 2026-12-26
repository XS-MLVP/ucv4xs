"""Real-DUT basic API functional scenario tests for UnalignQueue.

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
* reset aborts old UIDs and is never counted as a Deq consume.

The checker inside the env compares every cycle/channel against the same
independent ledger; these tests additionally assert the agent API's observed
acceptance edge, first contracted response fields and bounded finish closure.
"""

from __future__ import annotations

import pytest

from env.transactions import SqPtr, output_paddr


def _sq(code: int) -> SqPtr:
    code &= 0xFF
    return SqPtr((code >> 7) & 1, (code >> 6) & 1, code & 0x3F)


def _assert_consume(
    rec,
    *,
    uid: int,
    slot: int,
    sq: SqPtr,
    input_paddr: int,
    cycle: int | None = None,
) -> None:
    assert rec.uid == uid
    assert rec.slot == slot
    assert rec.observed_sq == sq
    assert rec.observed_paddr == output_paddr(input_paddr)
    assert rec.observed_paddr & 0xFFF == 0
    assert rec.input_paddr == input_paddr
    if cycle is not None:
        assert rec.cycle == cycle


@pytest.mark.api
@pytest.mark.scenario("S-RESET-EMPTY")
async def test_api_scenario_reset_empty_then_new_uid_consumed(env):
    """Empty reset leaves no old UID; new UID is accepted and consumed once."""
    outcome = await env.reset()
    assert outcome.aborted_uids == ()
    assert outcome.occupancy_before == 0

    sq1 = _sq(1)
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(sq1)
    await env.step(1)
    assert env.model.accepted_count == 0
    assert env.model.active_uids == ()

    paddr = 0x12345ABC
    offer = await env.offer(uid=1, lane=0, sq=sq1, paddr=paddr)
    assert offer.accepted is True
    assert offer.accepted_cycle is not None
    assert env.model.active_uids == (1,)

    await env.set_deq_ready(True)
    rec = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec,
        uid=1,
        slot=0,
        sq=sq1,
        input_paddr=paddr,
        cycle=offer.accepted_cycle + 1,
    )

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 1
    assert summary.consumed == 1
    assert summary.cancelled == 0
    assert summary.reset_aborted == 0
    assert summary.pending_cancel_uids == ()
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_api_scenario_reset_inflight_aborts_without_consuming(env):
    """Reset with two in-flight entries aborts both and never counts consume."""
    await env.reset()
    await env.set_deq_ready(False)
    sq1, sq2 = _sq(20), _sq(21)
    await env.set_addr_ready_ptr(sq1)
    await env.offer(uid=20, lane=0, sq=sq1, paddr=0x11111000)
    await env.set_addr_ready_ptr(sq2)
    await env.offer(uid=21, lane=1, sq=sq2, paddr=0x22222000)
    assert env.model.active_uids == (20, 21)
    await env.step(2)  # in-flight under backpressure

    outcome = await env.reset()
    assert outcome.occupancy_before == 2
    assert outcome.aborted_uids == (20, 21)
    assert env.model.active_uids == ()
    assert env.model.consumed_count == 0
    assert env.model.reset_aborted_count == 2

    # With ready high and no new request, old UIDs must not reappear as head.
    await env.set_deq_ready(True)
    await env.step(2)
    assert env.model.consumed_count == 0
    assert env.model.active_uids == ()

    sq3 = _sq(22)
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(sq3)
    offer = await env.offer(uid=22, lane=1, sq=sq3, paddr=0x33333FFF)
    assert offer.accepted is True
    await env.set_deq_ready(True)
    rec = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec,
        uid=22,
        slot=0,
        sq=sq3,
        input_paddr=0x33333FFF,
        cycle=offer.accepted_cycle + 1,
    )

    # Single in-flight entry reset (aborts one old UID without consuming).
    sq4 = _sq(23)
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(sq4)
    offer1 = await env.offer(uid=23, lane=0, sq=sq4, paddr=0x44444000)
    assert offer1.accepted is True
    assert env.model.active_uids == (23,)
    out_one = await env.reset()
    assert out_one.occupancy_before == 1
    assert out_one.aborted_uids == (23,)
    assert env.model.consumed_count == 1
    assert env.model.active_uids == ()
    await env.set_deq_ready(True)
    await env.step(1)
    assert env.model.consumed_count == 1

    # Two in-flight entries after slot wrap with ready high at reset: reset is
    # not a same-cycle consume and still aborts both old UIDs.
    sq5, sq6 = _sq(24), _sq(25)
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(sq5)
    assert (await env.offer(uid=24, lane=0, sq=sq5, paddr=0x55555000)).accepted
    await env.set_addr_ready_ptr(sq6)
    assert (await env.offer(uid=25, lane=1, sq=sq6, paddr=0x66666000)).accepted
    assert env.model.active_uids == (24, 25)
    await env.set_deq_ready(True)
    out_two = await env.reset()
    assert out_two.occupancy_before == 2
    assert out_two.aborted_uids == (24, 25)
    assert env.model.consumed_count == 1
    assert env.model.active_uids == ()
    await env.step(1)

    # New UID after the wrap reset is accepted and consumed once.
    sq7 = _sq(26)
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(sq7)
    offer7 = await env.offer(uid=26, lane=0, sq=sq7, paddr=0x777770FF)
    assert offer7.accepted is True
    await env.set_deq_ready(True)
    rec7 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec7,
        uid=26,
        slot=0,
        sq=sq7,
        input_paddr=0x777770FF,
        cycle=offer7.accepted_cycle + 1,
    )

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 7
    assert summary.consumed == 2
    assert summary.cancelled == 0
    assert summary.reset_aborted == 5
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-ADMIT-MATCH")
async def test_api_scenario_admit_match_both_lanes(env):
    """Matching full-SQ requests on lane 0 and lane 1 each accept and consume."""
    await env.reset()
    await env.set_deq_ready(False)

    sq0 = _sq(5)
    await env.set_addr_ready_ptr(sq0)
    offer0 = await env.offer(uid=50, lane=0, sq=sq0, paddr=0x1000AB)
    assert offer0.accepted is True
    await env.set_deq_ready(True)
    rec0 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec0,
        uid=50,
        slot=0,
        sq=sq0,
        input_paddr=0x1000AB,
        cycle=offer0.accepted_cycle + 1,
    )

    await env.set_deq_ready(False)
    sq1 = _sq(6)
    await env.set_addr_ready_ptr(sq1)
    # Disabled lane may also match the pointer; only the enabled lane accepts.
    await env.set_disabled_lane(0, sq=sq1, paddr=0xDEAD)
    offer1 = await env.offer(uid=51, lane=1, sq=sq1, paddr=0x2000CD)
    assert offer1.accepted is True
    await env.set_deq_ready(True)
    rec1 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec1,
        uid=51,
        slot=1,
        sq=sq1,
        input_paddr=0x2000CD,
        cycle=offer1.accepted_cycle + 1,
    )

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 2
    assert summary.consumed == 2
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-ADMIT-MISMATCH")
async def test_api_scenario_admit_mismatch_each_field_rejected(env):
    """Any differing SqPtr field blocks ready; exact match is positive control."""
    await env.reset()
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(SqPtr(0, 0, 0))

    bad_cases = [
        (100, 0, SqPtr(1, 0, 0)),   # first_flag differs
        (101, 1, SqPtr(0, 1, 0)),   # second_flag differs
        (102, 0, SqPtr(0, 0, 1)),   # only value LSB differs
        (103, 1, SqPtr(0, 0, 63)),  # value 63 boundary differs
    ]
    for uid, lane, sq_bad in bad_cases:
        result = await env.attempt(
            uid=uid, lane=lane, sq=sq_bad, paddr=0x1000, cycles=2
        )
        assert result.accepted is False
        assert result.accepted_cycle is None
    assert env.model.accepted_count == 0
    assert env.model.active_uids == ()

    # Positive control at the value=63 boundary.
    sq_match = SqPtr(0, 0, 63)
    await env.set_addr_ready_ptr(sq_match)
    offer = await env.offer(uid=110, lane=0, sq=sq_match, paddr=0x3000EF)
    assert offer.accepted is True
    await env.set_deq_ready(True)
    rec = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec,
        uid=110,
        slot=0,
        sq=sq_match,
        input_paddr=0x3000EF,
        cycle=offer.accepted_cycle + 1,
    )

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 1
    assert summary.consumed == 1
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-ADMIT-DUAL-DIFF-SQ")
async def test_api_scenario_admit_dual_different_sq_single_hot(env):
    """Dual valid lanes with different SQs accept only the matching lane."""
    await env.reset()
    await env.set_deq_ready(False)
    sq_match = _sq(10)
    sq_other = _sq(11)
    await env.set_addr_ready_ptr(sq_match)

    dual = await env.dual_attempt(
        uid0=200, sq0=sq_other, paddr0=0x4000,
        uid1=201, sq1=sq_match, paddr1=0x5000AB,
        cycles=1,
    )
    assert dual.lane0.accepted is False
    assert dual.lane0.accepted_cycle is None
    assert dual.lane1.accepted is True
    assert dual.lane1.accepted_cycle is not None
    assert env.model.active_uids == (201,)
    assert env.model.accepted_count == 1

    await env.set_deq_ready(True)
    rec = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec,
        uid=201,
        slot=0,
        sq=sq_match,
        input_paddr=0x5000AB,
        cycle=dual.lane1.accepted_cycle + 1,
    )

    # Mirror control: lane 0 matches and lane 1 is the non-matching lane.
    await env.set_deq_ready(False)
    sq_match_l0 = _sq(12)
    sq_other_l1 = _sq(13)
    await env.set_addr_ready_ptr(sq_match_l0)
    dual_l0 = await env.dual_attempt(
        uid0=202, sq0=sq_match_l0, paddr0=0x6000EF,
        uid1=203, sq1=sq_other_l1, paddr1=0x7000,
        cycles=1,
    )
    assert dual_l0.lane0.accepted is True
    assert dual_l0.lane0.accepted_cycle is not None
    assert dual_l0.lane1.accepted is False
    assert dual_l0.lane1.accepted_cycle is None
    assert env.model.active_uids == (202,)
    assert env.model.accepted_count == 2

    await env.set_deq_ready(True)
    rec_l0 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec_l0,
        uid=202,
        slot=1,
        sq=sq_match_l0,
        input_paddr=0x6000EF,
        cycle=dual_l0.lane0.accepted_cycle + 1,
    )

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 2
    assert summary.consumed == 2
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-CAP-FILL-FULL")
async def test_api_scenario_capacity_fill_full_block_then_drain(env):
    """Two entries fill the pool; a third is blocked until after a consume."""
    await env.reset()
    await env.set_deq_ready(False)
    sq1, sq2, sq3 = _sq(30), _sq(31), _sq(32)
    await env.set_addr_ready_ptr(sq1)
    await env.offer(uid=300, lane=0, sq=sq1, paddr=0x10000)
    await env.set_addr_ready_ptr(sq2)
    await env.offer(uid=301, lane=1, sq=sq2, paddr=0x20000)
    assert env.model.active_uids == (300, 301)

    await env.set_addr_ready_ptr(sq3)
    blocked = await env.attempt(
        uid=302, lane=0, sq=sq3, paddr=0x3000, cycles=2
    )
    assert blocked.accepted is False
    assert blocked.accepted_cycle is None
    assert env.model.accepted_count == 2
    assert env.model.active_uids == (300, 301)

    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c1, uid=300, slot=0, sq=sq1, input_paddr=0x10000)

    await env.set_deq_ready(False)
    offer3 = await env.offer(uid=302, lane=0, sq=sq3, paddr=0x3000CD)
    assert offer3.accepted is True
    await env.set_deq_ready(True)
    c2 = await env.wait_consume(timeout_cycles=8)
    c3 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c2, uid=301, slot=1, sq=sq2, input_paddr=0x20000)
    _assert_consume(c3, uid=302, slot=0, sq=sq3, input_paddr=0x3000CD)

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 3
    assert summary.consumed == 3
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-CAP-FULL-CONSUME-SAME-CYCLE")
async def test_api_scenario_capacity_full_same_cycle_consume_no_accept(env):
    """Full pool does not accept on the same cycle its head is consumed."""
    await env.reset()
    await env.set_deq_ready(False)
    sq1, sq2, sq3 = _sq(40), _sq(41), _sq(42)
    await env.set_addr_ready_ptr(sq1)
    await env.offer(uid=400, lane=0, sq=sq1, paddr=0x11000)
    await env.set_addr_ready_ptr(sq2)
    await env.offer(uid=401, lane=1, sq=sq2, paddr=0x22000)
    assert env.model.active_uids == (400, 401)

    await env.set_addr_ready_ptr(sq3)
    await env.set_deq_ready(True)
    same_cycle = await env.attempt(
        uid=402, lane=0, sq=sq3, paddr=0x3300EF, cycles=1
    )
    assert same_cycle.accepted is False
    assert same_cycle.accepted_cycle is None
    assert env.model.accepted_count == 2

    await env.set_deq_ready(False)
    c1 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c1, uid=400, slot=0, sq=sq1, input_paddr=0x11000)

    # Next cycle (pool not full) the same request is accepted and drained.
    offer3 = await env.offer(uid=402, lane=0, sq=sq3, paddr=0x3300EF)
    assert offer3.accepted is True
    await env.set_deq_ready(True)
    c2 = await env.wait_consume(timeout_cycles=8)
    c3 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c2, uid=401, slot=1, sq=sq2, input_paddr=0x22000)
    _assert_consume(c3, uid=402, slot=0, sq=sq3, input_paddr=0x3300EF)

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 3
    assert summary.consumed == 3
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-CAP-EMPTY-NO-BYPASS")
async def test_api_scenario_capacity_empty_no_combinational_bypass(env):
    """An empty pool never exposes the request as head on the accept edge."""
    await env.reset()
    await env.set_deq_ready(True)
    sq1 = _sq(50)
    await env.set_addr_ready_ptr(sq1)
    offer = await env.offer(uid=500, lane=0, sq=sq1, paddr=0x44000AB)
    assert offer.accepted is True
    assert env.model.consumed_count == 0
    assert env.model.active_uids == (500,)

    rec = await env.wait_consume(timeout_cycles=8)
    _assert_consume(
        rec,
        uid=500,
        slot=0,
        sq=sq1,
        input_paddr=0x44000AB,
        cycle=offer.accepted_cycle + 1,
    )

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 1
    assert summary.consumed == 1
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-HOLD-BACKPRESSURE")
async def test_api_scenario_hold_backpressure_stable_then_consume(env):
    """Backpressure holds head/forward stable; disabled changes do not affect it."""
    await env.reset()
    await env.set_deq_ready(False)
    sq1, sq2 = _sq(60), _sq(61)
    await env.set_addr_ready_ptr(sq1)
    await env.offer(uid=600, lane=0, sq=sq1, paddr=0x55000AB)
    await env.set_addr_ready_ptr(sq2)
    await env.offer(uid=601, lane=1, sq=sq2, paddr=0x66000CD)
    await env.step(2)

    await env.set_disabled_lane(0, sq=_sq(62), paddr=0x77000)
    await env.set_disabled_lane(1, sq=_sq(63), paddr=0x88000)
    await env.set_addr_ready_ptr(_sq(62))
    await env.step(3)
    assert env.model.consumed_count == 0
    assert env.model.active_uids == (600, 601)

    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    c2 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c1, uid=600, slot=0, sq=sq1, input_paddr=0x55000AB)
    _assert_consume(c2, uid=601, slot=1, sq=sq2, input_paddr=0x66000CD)

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 2
    assert summary.consumed == 2
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-EMPTY")
async def test_api_scenario_idle_empty_ready_formula_no_outputs(env):
    """Idle empty pool computes ready from current pointer with no outputs."""
    await env.reset()
    await env.set_deq_ready(True)
    sq0, sq1, sq2 = _sq(70), _sq(71), _sq(72)
    await env.set_addr_ready_ptr(sq0)
    await env.set_disabled_lane(0, sq=sq0, paddr=0x123456)
    await env.set_disabled_lane(1, sq=sq1, paddr=0x654321)
    await env.step(2)
    assert env.model.accepted_count == 0
    assert env.model.active_uids == ()

    await env.set_addr_ready_ptr(sq1)
    await env.set_disabled_lane(0, sq=sq2, paddr=0x111000)
    await env.step(2)
    assert env.model.accepted_count == 0

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 0
    assert summary.consumed == 0
    assert summary.active_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-REDIRECT-EQUAL-CUTOFF")
async def test_api_scenario_redirect_equal_cutoff_cancels_and_rolls_back(env):
    """Equal cutoff cancels the suffix; older prefix survives and slot is reused."""
    await env.reset()
    await env.set_deq_ready(False)
    sq_old, sq_cut, sq_new = _sq(63), _sq(64), _sq(65)
    await env.set_addr_ready_ptr(sq_old)
    await env.offer(uid=700, lane=0, sq=sq_old, paddr=0xA1000)
    await env.set_addr_ready_ptr(sq_cut)
    await env.offer(uid=701, lane=1, sq=sq_cut, paddr=0xB2000)
    assert env.model.active_uids == (700, 701)

    outcome = await env.redirect(sq_cut)
    assert outcome.cancel_uids == (701,)
    assert outcome.cancel_count == 1
    assert outcome.consumed_uids == ()
    assert env.model.active_uids == (700,)
    assert env.model.cancelled_count == 1
    assert env.model.consumed_count == 0
    assert env.model.pending_witness_uids() == (701,)

    # New UID accepted in the rolled-back slot while the surviving head is held.
    await env.set_addr_ready_ptr(sq_new)
    offer = await env.offer(uid=702, lane=1, sq=sq_new, paddr=0xC3000EF)
    assert offer.accepted is True
    assert env.model.active_uids == (700, 702)
    assert env.obligations()["active_slots"] == (0, 1)

    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    c2 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c1, uid=700, slot=0, sq=sq_old, input_paddr=0xA1000)
    _assert_consume(c2, uid=702, slot=1, sq=sq_new, input_paddr=0xC3000EF)

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 3
    assert summary.consumed == 2
    assert summary.cancelled == 1
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()
    record = next(item for item in env.offer_records() if item.uid == 701)
    assert record.status == "cancelled"
    assert record.cancel_witnessed is True


@pytest.mark.api
@pytest.mark.scenario("S-REDIRECT-PREFIX-SUFFIX")
async def test_api_scenario_redirect_prefix_suffix_survival(env):
    """Strictly younger suffix is cancelled; older prefix survives in order."""
    await env.reset()
    await env.set_deq_ready(False)
    sq_prefix, sq_cut, sq_young = _sq(80), _sq(81), _sq(82)
    await env.set_addr_ready_ptr(sq_prefix)
    await env.offer(uid=800, lane=0, sq=sq_prefix, paddr=0xD1000)
    await env.set_addr_ready_ptr(sq_young)
    await env.offer(uid=801, lane=1, sq=sq_young, paddr=0xE2000)
    assert env.model.active_uids == (800, 801)

    outcome = await env.redirect(sq_cut)
    assert outcome.cancel_uids == (801,)
    assert outcome.cancel_count == 1
    assert outcome.consumed_uids == ()
    assert env.model.active_uids == (800,)
    assert env.model.pending_witness_uids() == (801,)

    sq_new = _sq(83)
    await env.set_addr_ready_ptr(sq_new)
    offer = await env.offer(uid=802, lane=1, sq=sq_new, paddr=0xF3000AB)
    assert offer.accepted is True
    assert env.model.active_uids == (800, 802)
    assert env.obligations()["active_slots"] == (0, 1)

    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    c2 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c1, uid=800, slot=0, sq=sq_prefix, input_paddr=0xD1000)
    _assert_consume(c2, uid=802, slot=1, sq=sq_new, input_paddr=0xF3000AB)

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 3
    assert summary.consumed == 2
    assert summary.cancelled == 1
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-REDIRECT-CONSUME-WITH-CANCEL")
async def test_api_scenario_redirect_consume_head_with_younger_cancel(env):
    """Same cycle consumes surviving head and cancels younger suffix."""
    await env.reset()
    await env.set_deq_ready(False)
    sq_head, sq_young = _sq(90), _sq(91)
    await env.set_addr_ready_ptr(sq_head)
    await env.offer(uid=900, lane=0, sq=sq_head, paddr=0x12000)
    await env.set_addr_ready_ptr(sq_young)
    await env.offer(uid=901, lane=1, sq=sq_young, paddr=0x23000)
    assert env.model.active_uids == (900, 901)

    await env.set_deq_ready(True)
    outcome = await env.redirect(sq_young)
    assert outcome.cancel_uids == (901,)
    assert outcome.consumed_uids == (900,)
    assert outcome.cancel_count == 1
    assert env.model.active_uids == ()
    assert env.model.consumed_count == 1
    assert env.model.cancelled_count == 1
    assert env.model.pending_witness_uids() == (901,)

    await env.set_deq_ready(False)
    consumed = await env.wait_consume(timeout_cycles=8)
    _assert_consume(consumed, uid=900, slot=0, sq=sq_head, input_paddr=0x12000)

    sq_new = _sq(92)
    await env.set_addr_ready_ptr(sq_new)
    offer = await env.offer(uid=902, lane=1, sq=sq_new, paddr=0x34000CD)
    assert offer.accepted is True
    await env.set_deq_ready(True)
    rec = await env.wait_consume(timeout_cycles=8)
    _assert_consume(rec, uid=902, slot=1, sq=sq_new, input_paddr=0x34000CD)

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 3
    assert summary.consumed == 2
    assert summary.cancelled == 1
    assert summary.active_uids == ()
    assert summary.pending_cancel_uids == ()


@pytest.mark.api
@pytest.mark.scenario("S-REUSE-AFTER-CONSUME")
async def test_api_scenario_reuse_after_consume_new_identity(env):
    """Consumed slots accept new UIDs with new page/SQ identity, no stale data."""
    await env.reset()
    await env.set_deq_ready(False)
    sq_a, sq_b, sq_c, sq_d = _sq(100), _sq(101), _sq(102), _sq(103)
    await env.set_addr_ready_ptr(sq_a)
    await env.offer(uid=1000, lane=0, sq=sq_a, paddr=0x11111ABC)
    await env.set_addr_ready_ptr(sq_b)
    await env.offer(uid=1001, lane=1, sq=sq_b, paddr=0x22222DEF)
    await env.set_deq_ready(True)
    c1 = await env.wait_consume(timeout_cycles=8)
    c2 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c1, uid=1000, slot=0, sq=sq_a, input_paddr=0x11111ABC)
    _assert_consume(c2, uid=1001, slot=1, sq=sq_b, input_paddr=0x22222DEF)

    # Reuse slot 0 with the same page but a new SQ/offset: identity must be new.
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(sq_c)
    await env.offer(uid=1002, lane=0, sq=sq_c, paddr=0x11111999)
    await env.set_deq_ready(True)
    c3 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c3, uid=1002, slot=0, sq=sq_c, input_paddr=0x11111999)

    # Reuse slot 1 with a different page.
    await env.set_deq_ready(False)
    await env.set_addr_ready_ptr(sq_d)
    await env.offer(uid=1003, lane=1, sq=sq_d, paddr=0x33333FFF)
    await env.set_deq_ready(True)
    c4 = await env.wait_consume(timeout_cycles=8)
    _assert_consume(c4, uid=1003, slot=1, sq=sq_d, input_paddr=0x33333FFF)

    summary = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert summary.accepted == 4
    assert summary.consumed == 4
    assert summary.cancelled == 0
    assert summary.active_uids == ()
