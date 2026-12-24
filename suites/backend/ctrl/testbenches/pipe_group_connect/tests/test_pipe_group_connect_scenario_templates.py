"""Real-native scenario cases for the six active PipeGroupConnect scenarios
that had no test entry before stage 13.

Scope discipline
================
* This module is now IMPLEMENTED: every body drives the real Verilator DUT
  through the single-promoter environment API and compares the response with an
  independent expected value.  No 'assert False' placeholder remains.
* The six scenarios are the active IDs of
  docs/spec/verification/PipeGroupConnect.md: SC-LANE-ISO-ALL8,
  SC-PARTIAL-CLEAR, SC-FLUSH-DISCARD, SC-RESET-ASYNC,
  SC-FLUSH-RESET-PRIORITY, SC-RECOVERY-REACCEPT.
* The seven active scenarios that already had a real entry are untouched:
  SC-LATCH-SINGLE, SC-LATCH-MULTI (test_basic_api.py) and
  SC-ACCEPT-EMPTY, SC-ACCEPT-BLOCKED, SC-ACCEPT-FULL-LEGAL,
  SC-BYPASS-REPLACE, SC-DRAIN-HOLD (test_basic_api_functional.py).
* Every transaction goes through the environment API only (env.reset, env.offer,
  env.set_ready, env.set_flush, env.step, env.run_until_idle).  No test writes a
  physical pin and no test calls dut.Step itself; env.step is the single
  promoter.  For SC-RESET-ASYNC the new env.assert_reset_between_edges entry is
  the only added observation path: it asserts reset between two rising edges and
  samples without advancing the clock (O7 asynchronous observation), and it
  never drives a data-path edge.
* Expected values come from the offered input history, the O2-O9 clauses and the
  independent env.model, never from the observed DUT output.
"""

import pytest

from suites.backend.ctrl.testbenches.pipe_group_connect.env.model import expected_can_acc


LANES = 8
ALL_READY = 0xFF


# ---------------------------------------------------------------------------
# Shared, independent comparison helpers
# ---------------------------------------------------------------------------
def _assert_ready_is_can_acc(edge) -> None:
    """O1: every ingress ready equals the same-cycle canAcc formula."""
    expected = expected_can_acc(edge.out_all_fire, edge.out_valid_mask)
    assert edge.in_ready == tuple(expected for _ in range(LANES))


def _lane_view(bits, lane, fields):
    return {name: int(bits[lane][name]) for name in fields[lane]}


def _assert_lane_matches(edge, lane, payload, fields) -> None:
    """Compare one valid lane field by field with its offered ingress snapshot."""
    assert edge.out_valid[lane] == 1, "lane %d must be valid" % lane
    wanted = {name: int(payload[name]) for name in fields[lane]}
    assert _lane_view(edge.out_bits, lane, fields) == wanted, (
        "lane %d payload mismatch" % lane
    )


def _assert_egress_matches(edge, payloads, fields) -> None:
    """Offered lanes carry exactly their offered payload; all others are empty."""
    for lane in range(LANES):
        if lane in payloads:
            _assert_lane_matches(edge, lane, payloads[lane], fields)
        else:
            assert edge.out_valid[lane] == 0, "lane %d must stay empty" % lane


def _model_matches(env, payloads) -> None:
    """The independent model agrees with the same offered history."""
    expected = env.model.snapshot()
    fields = env.egress_fields
    for lane in range(LANES):
        if lane in payloads:
            assert expected.valid[lane] == 1, "model lane %d must be valid" % lane
            assert _lane_view(expected.bits, lane, fields) == {
                name: int(payloads[lane][name]) for name in fields[lane]
            }, "model lane %d payload" % lane
        else:
            assert expected.valid[lane] == 0, "model lane %d must be empty" % lane


def _assert_no_identity(edge, old_payloads) -> None:
    """No valid egress lane may still expose a discarded old identity."""
    for lane in range(LANES):
        if edge.out_valid[lane]:
            for old in old_payloads.values():
                assert edge.out_bits[lane] != old, (
                    "old identity reappeared on lane %d" % lane
                )


def _fill(env, payloads):
    """Offer the payloads and accept them on one edge with egress held."""
    for lane, payload in payloads.items():
        env.offer(lane, payload)
    env.set_ready(0x00)
    return env.step()


def _assert_first_response(env, lane, cycle) -> None:
    response = env.first_response
    assert response is not None
    assert response.lane == lane
    assert response.cycle == cycle


@pytest.mark.api
@pytest.mark.scenario("SC-LANE-ISO-ALL8")
def test_sc_lane_iso_all8_template(pipe_group_connect__env):
    """SC-LANE-ISO-ALL8: eight-lane identity isolation, lane 0 snapshot only.

    Association (关联)
        Requirement RQ-LANE-ISOLATION / behavior group G-ACCEPT / design
        checkpoint C-LANE-ISOLATION / active scenario; oracle O2 (#P-ACCEPT
        latch and one-cycle pass-through) and O3 (#附录 A port identity).

    Legal stimulus (合法刺激)
        Pre-state: env.reset() leaves an empty egress, io_outAllFire=0,
        io_flush=0, reset=0; all eight io_out_g_ready=1.
        Same rising edge: offer all eight lanes with mutually distinct payload
        tags, and drive lane 0's extra io_in_0_bits_snapshot as 0 on the first
        accept and 1 on the second accept.  Lanes 1-7 only have their 93 shared
        fields; no snapshot port exists there and none may be invented.
        Multi-edge: repeat the full-width accept so both snapshot values are
        observed, then release via a legal drain.

    Independent expected (独立预期)
        Every egress lane must equal the payload snapshot captured on its own
        ingress lane at that accept edge; lane 0 additionally carries its own
        snapshot field.  Expected values come from the offered input history
        and the O2/O3 clauses, never from the observed egress value.  A lane 0
        template copied onto lanes 1-7, or a cross-lane copy, must disagree
        with this answer.

    Completion obligation (完成义务)
        At least one full eight-lane same-edge accept completely compared;
        lane 0's 94 fields and each of lanes 1-7's 93 fields reconciled
        separately; snapshot=0 and snapshot=1 both observed; no cross-lane
        duplication; afterwards the ledger settles with no outstanding entry.
    """
    env = pipe_group_connect__env
    env.reset()
    assert env.is_idle

    fields = env.egress_fields
    # O3 port identity: lane 0 has 95 fields including snapshot; 1-7 have 94.
    assert len(fields[0]) == 95
    assert "snapshot" in fields[0]
    for lane in range(1, LANES):
        assert len(fields[lane]) == 94
        assert "snapshot" not in fields[lane]

    for round_index, snapshot_value in enumerate((0, 1)):
        payloads = {
            lane: env.make_payload(lane, 0x1000 + 0x100 * round_index + lane)
            for lane in range(LANES)
        }
        payloads[0]["snapshot"] = snapshot_value
        cycle_before = env.cycle
        edge = _fill(env, payloads)

        assert edge.out_valid_mask == ALL_READY
        assert edge.out_all_fire == 0
        _assert_ready_is_can_acc(edge)
        assert edge.in_ready == (0,) * LANES
        _assert_egress_matches(edge, payloads, fields)
        _model_matches(env, payloads)
        # lane 0 snapshot is exactly the offered value; lanes 1-7 have no such
        # field at all.
        assert edge.out_bits[0]["snapshot"] == snapshot_value
        for lane in range(1, LANES):
            assert "snapshot" not in edge.out_bits[lane]

        # No cross-lane copy: every lane keeps its own distinct identity.
        for lane in range(LANES):
            for other in range(lane + 1, LANES):
                assert edge.out_bits[lane] != edge.out_bits[other]

        if round_index == 0:
            _assert_first_response(env, 0, cycle_before + 1)

        env.set_ready(ALL_READY)
        drained = env.step()
        assert drained.out_valid_mask == 0

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    assert env.outstanding == ()
    ledger = env.ledger()
    assert ledger["offered"] == 2 * LANES
    assert ledger["accepted"] == 2 * LANES
    assert ledger["cancelled"] == 0


@pytest.mark.api
@pytest.mark.scenario("SC-PARTIAL-CLEAR")
def test_sc_partial_clear_template(pipe_group_connect__env):
    """SC-PARTIAL-CLEAR: only ready-high lanes clear, ready-low lanes hold.

    Association (关联)
        Requirement RQ-PARTIAL-CLEAR / behavior group G-DRAIN / design
        checkpoint C-PARTIAL-CLEAR / active scenario; oracle O4 (#P-DRAIN
        per-lane completion clear and group-level backpressure).

    Legal stimulus (合法刺激)
        Pre-state: fill all eight egress lanes with legal accepted payloads;
        io_outAllFire=0, reset=0, io_flush=0.
        Same edge: present a mixed ready mask 0x55, then the dual mask 0xAA on
        a second fill/complete round, each with at least two lanes high and at
        least two low; do not offer new valid on the same lanes, so the stored
        entries are only cleared or held according to ready.
        Multi-edge: observe the next edge for each mask, then release all ready
        and drain.

    Independent expected (独立预期)
        On the sampled edge, a lane that is valid and ready must be cleared on
        the next cycle; a lane that is valid with ready low must keep both its
        valid bit and every payload field.  While any valid lane remains,
        canAcc is 0, so all eight io_in_g_ready must be 0.  The answer is
        derived from the previous input history plus the O4 same-edge
        valid&ready mask, never from the observed next-state valid vector.

    Completion obligation (完成义务)
        Both dual masks observed; cleared and held lanes observed together on
        the same edge; held lanes compared field by field; all eight ready
        values compared against the independent canAcc formula; no ready-low
        entry is cleared; after releasing ready the ledger settles.
    """
    env = pipe_group_connect__env
    env.reset()
    fields = env.egress_fields

    def run_mask(mask, tag_base):
        payloads = {
            lane: env.make_payload(lane, tag_base + lane) for lane in range(LANES)
        }
        filled = _fill(env, payloads)
        assert filled.out_valid_mask == ALL_READY
        assert filled.out_all_fire == 0

        # The same edge only clears/holds; no new valid is offered.
        env.set_ready(mask)
        edge = env.step()
        held_mask = ALL_READY & ~mask
        assert edge.out_valid_mask == held_mask
        # Both domains must be represented by the mask itself.
        assert 0 < (mask & ALL_READY).bit_count() < LANES
        assert 0 < held_mask.bit_count() < LANES

        for lane in range(LANES):
            if (mask >> lane) & 1:
                assert edge.out_valid[lane] == 0, "ready-high lane must clear"
            else:
                _assert_lane_matches(edge, lane, payloads[lane], fields)

        _assert_ready_is_can_acc(edge)
        expected = expected_can_acc(edge.out_all_fire, edge.out_valid_mask)
        assert edge.in_ready == tuple(expected for _ in range(LANES))
        # Any surviving valid lane forces group-level backpressure.
        assert expected == 0
        assert edge.in_ready == (0,) * LANES

        held_payloads = {
            lane: payloads[lane]
            for lane in range(LANES)
            if (held_mask >> lane) & 1
        }
        _model_matches(env, held_payloads)

        env.set_ready(ALL_READY)
        cleared = env.step()
        assert cleared.out_valid_mask == 0
        return payloads

    run_mask(0x55, 0x2000)
    run_mask(0xAA, 0x3000)

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == 2 * LANES
    assert ledger["accepted"] == 2 * LANES
    assert ledger["cancelled"] == 0


@pytest.mark.api
@pytest.mark.scenario("SC-FLUSH-DISCARD")
def test_sc_flush_discard_template(pipe_group_connect__env):
    """SC-FLUSH-DISCARD: a one-edge flush discards entries and never gates ready.

    Association (关联)
        Requirement RQ-FLUSH / behavior group G-RECOVERY / design checkpoint
        C-FLUSH / active scenario; oracle O6 (#P-FLUSH, sampled-edge timing is
        inferred from implementation and must be disclosed with the result).

    Legal stimulus (合法刺激)
        Pre-state: one to eight egress lanes hold legal accepted transactions;
        reset=0, io_outAllFire=0, io_flush starts low.
        Same edge: raise io_flush=1 for exactly one rising edge, optionally
        offering new io_in_g_valid on some lanes in that same cycle; the
        consumer may hold any legal io_out_g_ready pattern.
        Multi-edge: observe the edge after the flush sample, then release
        flush, offer a fresh legal transaction and observe its acceptance.

    Independent expected (独立预期)
        After the flush is sampled, all eight io_out_g_valid must be low and
        the discarded identities must never reappear.  io_flush must not gate
        ingress ready: every io_in_g_ready still equals the same-cycle canAcc
        formula.  A same-cycle dataVec write is unobservable while valid is
        low and does not create a completed transaction.  Expected values come
        from O6 and the offered history; the inferred flush edge is reported,
        not asserted as independently confirmed.

    Completion obligation (完成义务)
        Cover one-lane, partial and all-eight validity; include at least one
        same-cycle ingress valid; compare all eight ready on the flush edge;
        after release show at least one new transaction following the normal
        one-cycle latch rule; prove no old identity and no extra response in a
        bounded window.
    """
    env = pipe_group_connect__env
    env.reset()
    fields = env.egress_fields

    def flush_round(lanes, tag_base, with_same_cycle):
        olds = {
            lane: env.make_payload(lane, tag_base + lane) for lane in lanes
        }
        filled = _fill(env, olds)
        assert filled.out_valid_mask == sum(1 << lane for lane in lanes)

        # One-edge flush, consumer ready high.
        env.set_flush(1)
        env.set_ready(ALL_READY)
        same = None
        if with_same_cycle:
            free = next(lane for lane in range(LANES) if lane not in lanes)
            same_payload = env.make_payload(free, tag_base + 0x40)
            env.offer(free, same_payload)
            same = (free, same_payload)

        flushed = env.step()
        assert flushed.flush == 1
        assert flushed.out_valid_mask == 0, "flush must clear every valid bit"
        _assert_ready_is_can_acc(flushed)
        _assert_no_identity(flushed, olds)

        # Release flush, then one fresh transaction.
        env.set_flush(0)
        if with_same_cycle:
            fresh_lane, fresh_payload = same
        else:
            fresh_lane = 0
            fresh_payload = env.make_payload(fresh_lane, tag_base + 0x60)
            env.offer(fresh_lane, fresh_payload)

        env.set_ready(0x00)
        accepted = env.step()
        assert accepted.out_valid_mask == (1 << fresh_lane)
        _assert_lane_matches(accepted, fresh_lane, fresh_payload, fields)
        _assert_no_identity(accepted, olds)

        env.set_ready(ALL_READY)
        env.run_until_idle()
        assert env.is_idle
        return len(olds) + 1

    total = 0
    total += flush_round([0], 0x4000, True)
    total += flush_round([1, 2, 4, 7], 0x5000, True)
    total += flush_round(list(range(LANES)), 0x6000, False)

    ledger = env.ledger()
    assert ledger["offered"] == total
    assert ledger["accepted"] == total
    assert ledger["cancelled"] == 0


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-ASYNC")
def test_sc_reset_async_template(pipe_group_connect__env):
    """SC-RESET-ASYNC: reset asserted between edges clears valid immediately.

    Association (关联)
        Requirement RQ-RESET / behavior group G-RECOVERY / design checkpoint
        C-RESET / active scenario; oracle O7 (#P-RESET asynchronous valid
        clear; the release timing is inferred and disclosed, not confirmed).

    Legal stimulus (合法刺激)
        Pre-state: one to eight egress lanes hold legal transactions;
        io_flush=0, clock running, reset starts low.
        Between edges: assert reset=1 between two rising edges, hold it for at
        least one complete cycle, optionally offering legal io_in_g_valid while
        reset is active, then release reset.
        Multi-edge: sample the egress immediately after the assertion (before
        the next clock edge) and again on the next edge; after release, offer a
        new transaction and observe its normal pass-through.

    Independent expected (独立预期)
        The design contract says reset is an active-high asynchronous clear:
        immediately after assertion, before waiting for a clock edge, all eight
        io_out_g_valid must be low, and payload bits are not interpreted while
        valid is low.  After release, a fresh transaction must pass through on
        the normal one-cycle rule and no old identity may remain.  During reset
        the actual ingress ready values are recorded only; they are not judged
        until RQ-RESET-READY is confirmed.

    Completion obligation (完成义务)
        Assert between edges and observe valid low before the next rising edge;
        cover one-lane and multi-lane pre-states; record reset-period ready
        without a PASS/FAIL verdict; after release compare at least one new
        transaction field by field; confirm no residual old transaction.

    Implementation note (实现说明)
        The between-edge observation is env.assert_reset_between_edges: it drives
        only the reset level and evaluates the design without advancing the
        clock, then samples through the existing monitor.  It is used only for
        this O7 asynchronous observation; every data-path edge still comes from
        env.step.
    """
    env = pipe_group_connect__env
    env.reset()
    fields = env.egress_fields

    def reset_round(lanes, tag_base):
        olds = {
            lane: env.make_payload(lane, tag_base + lane) for lane in lanes
        }
        filled = _fill(env, olds)
        assert filled.out_valid_mask == sum(1 << lane for lane in lanes)

        # O7: assert between two rising edges, no clock advance.
        between = env.assert_reset_between_edges()
        assert between.reset == 1
        assert between.out_valid_mask == 0, "async reset must clear valid at once"

        # Hold reset across one more edge; ready is recorded, not judged.
        held = env.step(reset=1)
        assert held.reset == 1
        assert held.out_valid_mask == 0

        env.release_reset_between_edges()

        free = next(lane for lane in range(LANES) if lane not in lanes)
        fresh = env.make_payload(free, tag_base + 0x70)
        env.offer(free, fresh)
        env.set_ready(0x00)
        accepted = env.step()
        assert accepted.reset == 0
        assert accepted.out_valid_mask == (1 << free)
        _assert_lane_matches(accepted, free, fresh, fields)
        _assert_no_identity(accepted, olds)

        env.set_ready(ALL_READY)
        env.run_until_idle()
        assert env.is_idle
        return len(lanes) + 1

    total = 0
    total += reset_round([2], 0x7000)
    total += reset_round([0, 3, 6], 0x8000)

    # Reset-period ready was recorded but never scored (RQ-RESET-READY open).
    assert len(env.reset_ready_observed) >= 2
    ledger = env.ledger()
    assert ledger["offered"] == total
    assert ledger["accepted"] == total
    assert ledger["cancelled"] == 0


@pytest.mark.api
@pytest.mark.scenario("SC-FLUSH-RESET-PRIORITY")
def test_sc_flush_reset_priority_template(pipe_group_connect__env):
    """SC-FLUSH-RESET-PRIORITY: reset wins over flush for both release orders.

    Association (关联)
        Requirement RQ-FLUSH-RESET-PRIORITY / behavior group G-RECOVERY /
        design checkpoint C-FLUSH-RESET-PRIORITY / active scenario; oracle O8
        (#P-FLUSH and #P-RESET priority clauses) with O6/O7 edge disclosure.

    Legal stimulus (合法刺激)
        Pre-state: one to eight lanes valid or a same-edge io_in_g_valid
        request; reset=0, io_flush=0, io_outAllFire=0.
        Same edge: assert io_flush=1 and reset=1 together.
        Multi-edge, two paired sub-histories: (a) release reset while flush
        stays high, then release flush; (b) release flush while reset stays
        high, then release reset.  Finally release both and offer a new legal
        transaction.

    Independent expected (独立预期)
        While both controls are active, all eight io_out_g_valid must stay low.
        In sub-history (a), after reset is released but flush remains high, the
        next edge must still show all valid low: flush cannot resurrect bits
        that reset cleared.  In sub-history (b), while reset stays high the
        valid vector must remain low regardless of flush release.  After both
        are released, the recovery rule accepts a new transaction.  Ingress
        ready must still follow the canAcc formula rather than be directly
        gated by flush.  The answer comes from O8 plus the input history.

    Completion obligation (完成义务)
        Both release orders covered as a pair; all eight ready compared on the
        relevant edges; confirm no new valid bit appears while reset is held;
        confirm the post-release transaction follows the normal latch rule and
        settles; disclose that release-edge timing depends on the inferred
        O6/O7 behavior.

    Implementation note (实现说明)
        Reset is driven through env.step(reset=1), the same single promoter, so
        the simultaneous flush/reset edge and each release edge all use one
        controlled clock advance with explicit reset/flush levels.
    """
    env = pipe_group_connect__env
    env.reset()
    fields = env.egress_fields

    # Fill all eight lanes so there is real state to cancel.
    old_first = {
        lane: env.make_payload(lane, 0xD00 + lane) for lane in range(LANES)
    }
    filled = _fill(env, old_first)
    assert filled.out_valid_mask == ALL_READY

    # Both controls high on one edge.
    env.set_flush(1)
    both = env.step(reset=1)
    assert both.flush == 1
    assert both.reset == 1
    assert both.out_valid_mask == 0, "reset+flush must leave valid low"

    # Sub-history (a): release reset while flush stays high.
    env.set_flush(1)
    reset_first = env.step(reset=0)
    assert reset_first.reset == 0
    assert reset_first.flush == 1
    assert reset_first.out_valid_mask == 0, "flush must not resurrect valid"
    _assert_ready_is_can_acc(reset_first)

    # Release flush; egress is empty.
    env.set_flush(0)
    quiet_a = env.step()
    assert quiet_a.out_valid_mask == 0

    # Refill so sub-history (b) also starts from real state.
    old_second = {
        lane: env.make_payload(lane, 0xE00 + lane) for lane in range(LANES)
    }
    refilled = _fill(env, old_second)
    assert refilled.out_valid_mask == ALL_READY

    # Both controls high again.
    env.set_flush(1)
    both_b = env.step(reset=1)
    assert both_b.flush == 1
    assert both_b.reset == 1
    assert both_b.out_valid_mask == 0

    # Sub-history (b): release flush while reset stays high.
    env.set_flush(0)
    flush_first = env.step(reset=1)
    assert flush_first.reset == 1
    assert flush_first.flush == 0
    assert flush_first.out_valid_mask == 0, "reset must keep valid low"

    # Release reset; still empty.
    released = env.step(reset=0)
    assert released.reset == 0
    assert released.out_valid_mask == 0
    _assert_ready_is_can_acc(released)

    # Both released: a new transaction follows the normal one-cycle latch.
    fresh = env.make_payload(2, 0xF02)
    env.offer(2, fresh)
    env.set_ready(0x00)
    accepted = env.step()
    assert accepted.out_valid_mask == 0x04
    _assert_lane_matches(accepted, 2, fresh, fields)

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["cancelled"] == 0
    assert ledger["offered"] == ledger["accepted"]


@pytest.mark.api
@pytest.mark.scenario("SC-RECOVERY-REACCEPT")
def test_sc_recovery_reaccept_template(pipe_group_connect__env):
    """SC-RECOVERY-REACCEPT: a fresh identity is accepted after clear.

    Association (关联)
        Requirement RQ-RECOVERY-REACCEPT / behavior group G-RECOVERY / design
        checkpoint C-RECOVERY-REACCEPT / active scenario; oracle O9
        (#CASE-RECOVERY) combined with O2 (one-cycle latch) and O6/O7 for the
        pre-state clear.

    Legal stimulus (合法刺激)
        Pre-state: the egress was cleared by SC-FLUSH-DISCARD or
        SC-RESET-ASYNC; io_flush=0, reset=0, all eight io_out_g_valid low.
        Same edge: offer one or several legal new transactions whose payload
        tags identify them as different from the discarded ones; keep
        io_out_g_ready=1 so they can complete.
        Multi-edge: sample the accept edge, the next-cycle response, the
        completion handshake and at least one following empty cycle.

    Independent expected (独立预期)
        The new transaction must equal the post-recovery ingress snapshot field
        by field on the next cycle, the old identity must never appear on the
        egress, and the entry must complete normally under ready.  Expected
        values come from O9/O2 and the freshly offered payload, never from the
        DUT output.

    Completion obligation (完成义务)
        One flush-origin recovery and one reset-origin recovery, each recorded
        separately; new transaction compared field by field; ledger settled
        with no outstanding request; no old identity and no extra response in a
        bounded observation window; flush/reset edge timing disclosed as
        inferred where it matters.
    """
    env = pipe_group_connect__env
    env.reset()
    fields = env.egress_fields

    # ---------- Round 1: flush-origin recovery ----------
    olds_flush = {
        0: env.make_payload(0, 0x9000),
        5: env.make_payload(5, 0x9005),
    }
    filled = _fill(env, olds_flush)
    assert filled.out_valid_mask == 0x21

    env.set_flush(1)
    env.set_ready(ALL_READY)
    flushed = env.step()
    assert flushed.out_valid_mask == 0
    _assert_ready_is_can_acc(flushed)
    env.set_flush(0)

    new_flush = {
        0: env.make_payload(0, 0xA000),
        2: env.make_payload(2, 0xA002),
    }
    for payload in new_flush.values():
        for old in olds_flush.values():
            assert payload != old, "new identity must differ from discarded one"
    for lane, payload in new_flush.items():
        env.offer(lane, payload)
    env.set_ready(0x00)
    accepted_flush = env.step()
    assert accepted_flush.out_valid_mask == 0x05
    for lane, payload in new_flush.items():
        _assert_lane_matches(accepted_flush, lane, payload, fields)
    _assert_no_identity(accepted_flush, olds_flush)

    env.set_ready(ALL_READY)
    completed_flush = env.step()
    assert completed_flush.out_valid_mask == 0
    env.run_until_idle()
    assert env.is_idle
    env.set_ready(0x00)
    quiet_flush = env.step()
    assert quiet_flush.out_valid_mask == 0

    # ---------- Round 2: reset-origin recovery ----------
    olds_reset = {3: env.make_payload(3, 0xB003)}
    filled = _fill(env, olds_reset)
    assert filled.out_valid_mask == 0x08

    between = env.assert_reset_between_edges()
    assert between.out_valid_mask == 0
    env.step(reset=1)
    assert env.snapshot.out_valid_mask == 0
    env.release_reset_between_edges()

    new_reset = env.make_payload(3, 0xC003)
    for old in olds_reset.values():
        assert new_reset != old, "new identity must differ from discarded one"
    env.offer(3, new_reset)
    env.set_ready(0x00)
    accepted_reset = env.step()
    assert accepted_reset.out_valid_mask == 0x08
    _assert_lane_matches(accepted_reset, 3, new_reset, fields)
    _assert_no_identity(accepted_reset, olds_reset)

    env.set_ready(ALL_READY)
    completed_reset = env.step()
    assert completed_reset.out_valid_mask == 0
    env.run_until_idle()
    assert env.is_idle
    env.set_ready(0x00)
    quiet_reset = env.step()
    assert quiet_reset.out_valid_mask == 0

    ledger = env.ledger()
    assert ledger["cancelled"] == 0
    assert ledger["offered"] == ledger["accepted"]
    assert ledger["outstanding"] == 0
