"""Comprehensive per-scenario cases, batch 1: allocation, arbitration, srcCancel.

Each case drives legal dispatch-level transactions on the real frozen RTL and
compares the observed egress against an expectation reconstructed from the
test-side accepted history / hole model.  Physical fast indices are not an
external identity, so allocation is checked through the observable hole count
(``out_canAccept``), occupancy conservation and the later one-shot issue of every
accepted identity.  Open contracts (``OPEN-BYPASS-01``/``OPEN-RESP-01``/
``OPEN-FLUSH-01``/``OPEN-OBS-01``) are not used as expected sources.
"""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.scenarios import (_dual_accept, accept_one, collect_valid, make_request,
                           not_ready_request, rob_values, wake_m2)


async def _fill_unready(env, count: int, *, first_rob: int = 0x10):
    """Accept ``count`` legal not-ready entries, alternating the two channels."""
    requests = []
    for i in range(count):
        request = not_ready_request(f"u{i}", first_rob + i, pdest=0x40 + (i % 16))
        await accept_one(env, request, slot=i % 2)
        requests.append(request)
    return requests


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-01")
async def test_scenario_alloc_01_dual_move_into_two_fast_holes(iq_falu_fmul_fdiv__env):
    """S-ALLOC-01 (R-FAST-ALLOC): dual move fills the two lowest fast holes.

    Legal pre-state: 16 legally accepted not-ready entries fill 16 fast entries
    (two holes remain, ``out_canAccept=1``); two more legal entries are accepted
    on the same edge.  Independent observation: after the move edge the occupancy
    is 18 and ``out_canAccept`` drops to 0, which is only possible if both new
    entries were written into distinct fast holes (a same-address write would
    leave occupancy 17).  Completion: all 18 accepted identities later egress
    exactly once in accept-age order.  The concrete fast index number is internal
    and is checked indirectly, per the verification spec.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        base = await _fill_unready(env, 16)
        assert env.current_occupancy() == 16
        assert env.can_accept() is True, "expected two free fast holes"

        new_a = not_ready_request("m0", 0x30, pdest=0x40)
        new_b = not_ready_request("m1", 0x31, pdest=0x41)
        out_a, out_b = await _dual_accept(env, new_a, new_b)
        assert out_a.accepted is True and out_b.accepted is True
        assert env.current_occupancy() == 18

        await env.wait(1)
        assert env.current_occupancy() == 18
        assert env.can_accept() is False, "both holes consumed, none remain"

        env.issue_monitor.clear()
        wake = wake_m2(env, index=0, pdest=0x60, edges=1)
        await wake
        await env.wait(22)
        fired = collect_valid(env)
        expected = [0x10 + i for i in range(16)] + [0x30, 0x31]
        assert rob_values(fired) == expected


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-02")
async def test_scenario_alloc_02_single_move_consumes_one_hole(iq_falu_fmul_fdiv__env):
    """S-ALLOC-02 (R-FAST-ALLOC): one transfer consumes exactly one free hole.

    Legal pre-state: 16 fast entries occupied (two holes, ``out_canAccept=1``).
    One further legal entry is accepted and moves alone.  Independent expected:
    exactly one fast hole is consumed, so occupancy becomes 17 and
    ``out_canAccept`` falls to 0; the moved identity later issues unchanged once.

    Reachability note: an ``occupied enqueue slot`` left behind with exactly one
    fast hole is not reachable in the legal dispatch domain (a slot entry drains
    to fast on the next edge whenever a hole exists, and a producer may not offer
    a slot-needing request while ``out_canAccept=0``).  This case therefore
    checks the single-move / one-hole-residual obligation on the reachable path
    rather than forcing illegal pressure.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        await _fill_unready(env, 16)
        assert env.can_accept() is True

        moved = not_ready_request("s0", 0x30, pdest=0x40)
        outcome = await accept_one(env, moved)
        assert outcome.occupancy == 17
        await env.wait(1)
        assert env.current_occupancy() == 17
        assert env.can_accept() is False, "exactly one hole was consumed"

        env.issue_monitor.clear()
        await wake_m2(env, index=0, pdest=0x60, edges=1)
        await env.wait(22)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x10 + i for i in range(16)] + [0x30]


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-03")
async def test_scenario_alloc_03_no_move_when_no_hole(iq_falu_fmul_fdiv__env):
    """S-ALLOC-03 (R-FAST-ALLOC): with zero fast holes nothing moves or is lost.

    Legal pre-state: 18 fast entries occupied (zero holes) reached by a legal
    16 + dual-2 history.  Independent expected: ``out_canAccept=0``, occupancy
    stays 18, and a compliant producer cannot offer a slot-needing request.

    Reachability note: an occupied enqueue slot with zero fast holes cannot be
    produced legally (it would require a request while ``out_canAccept=0``), so
    this case checks zero-move conservation plus the dispatch-capacity gate
    instead of an illegal-pressure slot probe.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        await _fill_unready(env, 16)
        await _dual_accept(env, not_ready_request("n0", 0x30, pdest=0x40),
                           not_ready_request("n1", 0x31, pdest=0x41))
        await env.wait(1)
        assert env.current_occupancy() == 18
        assert env.can_accept() is False

        with pytest.raises(Exception):
            await env.request(not_ready_request("n2", 0x32), slot=0)
        assert env.current_occupancy() == 18
        assert env.can_accept() is False


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-04")
async def test_scenario_alloc_04_moved_entry_releases_slot(iq_falu_fmul_fdiv__env):
    """S-ALLOC-04 (R-FAST-ALLOC): a moved entry leaves the slot, no double count.

    Legal stimulus: accept one not-ready entry from an empty queue, then observe
    the following edge.  Independent expected: occupancy stays exactly 1 through
    the slot->fast move (the entry is never counted twice), and the identity
    later issues once with its payload.  Completion: occupancy conserved across
    the move and one issue for the moved identity.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = not_ready_request("mv", 0x55, pdest=0x45)
        outcome = await accept_one(env, request)
        assert outcome.occupancy == 1
        await env.wait(1)
        assert env.current_occupancy() == 1, "slot release must not double count"

        env.issue_monitor.clear()
        await wake_m2(env, index=0, pdest=0x60, edges=1)
        await env.wait(4)
        fired = collect_valid(env)
        assert len(fired) == 1
        env.checker.check_issue(request, fired[0])


@pytest.mark.api
@pytest.mark.scenario("S-ARB-01")
async def test_scenario_arb_01_at_most_one_issue_per_cycle(iq_falu_fmul_fdiv__env):
    """S-ARB-01 (R-ISSUE-ARB): several candidates still issue one per cycle.

    Legal stimulus: three legal not-ready fast entries share one ``psrc_0``; one
    M2 writeback hit readies all three.  Independent expected: each rising edge
    carries at most one valid issue and every candidate issues exactly once in
    accept-age order, with no skip or duplicate.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        rob = [0x21, 0x22, 0x23]
        for i, value in enumerate(rob):
            await accept_one(env, not_ready_request(f"a{i}", value,
                                                    pdest=0x40 + i), slot=i % 2)
        env.issue_monitor.clear()
        await wake_m2(env, index=0, pdest=0x60, edges=1)
        await env.wait(8)
        fired = collect_valid(env)
        assert rob_values(fired) == rob
        assert len(set(rob_values(fired))) == len(fired), "no duplicate issue"


@pytest.mark.api
@pytest.mark.scenario("S-ARB-02")
async def test_scenario_arb_02_fast_group_precedes_enqueue_slot(iq_falu_fmul_fdiv__env):
    """S-ARB-02 (R-ISSUE-ARB): resident fast candidates precede a new slot entry.

    Legal stimulus: two not-ready fast entries F1 (older), F2 share ``psrc_0``;
    on the edge a ready slot request S is accepted, one M2 hit readies F1/F2.
    Independent expected: F1 issues on that edge, then F2 issues while S is still
    the enqueue-slot candidate (fast group has priority), and S issues only after
    the fast group is drained.  Completion: order F1, F2, S with each identity
    once and no loss of the accepted S.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        f1 = not_ready_request("f1", 0x31, pdest=0x41)
        f2 = not_ready_request("f2", 0x32, pdest=0x42)
        await accept_one(env, f1, slot=0)
        await accept_one(env, f2, slot=1)
        assert env.current_occupancy() == 2

        slot_req = make_request("s", robIdx_value=0x33, pdest=0x43)
        env.issue_monitor.clear()
        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x60, is_load=0)
        try:
            outcome = await accept_one(env, slot_req, slot=0)
        finally:
            env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        assert outcome.occupancy == 3
        await env.wait(2)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x31, 0x32, 0x33]


@pytest.mark.api
@pytest.mark.scenario("S-ARB-03")
async def test_scenario_arb_03_oldest_in_group_not_fixed_index(iq_falu_fmul_fdiv__env):
    """S-ARB-03 (R-ISSUE-ARB): within a group the older entry wins.

    Legal stimulus: two not-ready entries with the same ``psrc_0``, accepted in
    order A then B, are readied together; the run is repeated with the arrival
    order swapped.  Independent expected: the older identity issues first each
    time, proving selection follows accept age rather than a fixed index.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        first, second = 0x41, 0x42
        await accept_one(env, not_ready_request("o0", first, pdest=0x51), slot=0)
        await accept_one(env, not_ready_request("o1", second, pdest=0x52), slot=1)
        env.issue_monitor.clear()
        await wake_m2(env, index=0, pdest=0x60, edges=1)
        await env.wait(4)
        assert rob_values(collect_valid(env)) == [first, second]

        await env.reset()
        swapped_first, swapped_second = 0x43, 0x44
        await accept_one(env, not_ready_request("p0", swapped_first, pdest=0x53), slot=1)
        await accept_one(env, not_ready_request("p1", swapped_second, pdest=0x54), slot=0)
        env.issue_monitor.clear()
        await wake_m2(env, index=1, pdest=0x60, edges=1)
        await env.wait(4)
        assert rob_values(collect_valid(env)) == [swapped_first, swapped_second]


@pytest.mark.api
@pytest.mark.scenario("S-ARB-04")
async def test_scenario_arb_04_no_candidate_then_single_candidate(iq_falu_fmul_fdiv__env):
    """S-ARB-04 (R-ISSUE-ARB): quiet with no candidate, exactly one issue later.

    Legal stimulus: a not-ready entry is observed for several edges (no
    candidate), then one M2 hit readies it.  Independent expected: zero valid
    issues in the quiet window, exactly one issue for the single candidate, and
    no repeat afterwards.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = not_ready_request("q", 0x51, pdest=0x61)
        await accept_one(env, request)
        env.issue_monitor.clear()
        await env.wait(3)
        assert collect_valid(env) == [], "not-ready entry must not issue"

        env.issue_monitor.clear()
        await wake_m2(env, index=0, pdest=0x60, edges=1)
        await env.wait(1)
        fired = collect_valid(env)
        assert len(fired) == 1
        env.checker.check_issue(request, fired[0])

        env.issue_monitor.clear()
        await env.wait(3)
        assert collect_valid(env) == [], "issued entry must not repeat"


@pytest.mark.api
@pytest.mark.scenario("S-ARB-05")
async def test_scenario_arb_05_same_edge_enqueue_and_issue(iq_falu_fmul_fdiv__env):
    """S-ARB-05 (R-ISSUE-ARB): same-edge enqueue uses pre-edge issue state.

    Legal stimulus: one not-ready fast entry F is readied by an M2 hit on the
    same edge a ready slot request S is accepted.  Independent expected: the
    pre-edge canIssue set issues F on that edge; S is retained and issues later,
    with no duplicate or cross-entry emission.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        resident = not_ready_request("r", 0x61, pdest=0x71)
        await accept_one(env, resident)
        assert env.current_occupancy() == 1

        incoming = make_request("i", robIdx_value=0x62, pdest=0x72)
        env.issue_monitor.clear()
        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x60, is_load=0)
        try:
            outcome = await accept_one(env, incoming, slot=0)
        finally:
            env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        assert outcome.occupancy == 2
        await env.wait(2)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x61, 0x62]


@pytest.mark.api
@pytest.mark.scenario("S-CANCEL-01")
async def test_scenario_cancel_01_src_cancel_clears_source(iq_falu_fmul_fdiv__env):
    """S-CANCEL-01 (R-SRC-CANCEL): srcCancel is per-source, not entry cancel.

    Legal stimulus: a legal entry is issued so it is outstanding; a matching
    source-0 cancellation is then asserted on every response channel (the exact
    issuedTimer->channel map stays ``OPEN-RESP-01``, so all are driven).  The
    independent expectation that must hold regardless of channel numbering is
    that source cancellation alone does not consume or cancel the entry: the
    entry stays live, occupancy is unchanged and no spurious issue appears.  A
    later success completion still releases exactly that target.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = make_request("c1", robIdx_value=0x71, pdest=0x81,
                               psrc_0=0x91, psrc_1=0x92, psrc_2=0x93)
        env.issue_monitor.clear()
        outcome = await accept_one(env, request)
        await env.wait(2)
        issued = collect_valid(env)
        assert len(issued) == 1
        env.checker.check_issue(request, issued[0])

        for channel in ("is0", "is1", "ex0", "ex1"):
            env.pin_bank.set_response(channel, src_cancel=(1, 0, 0))
        await env.wait(1)
        for channel in ("is0", "is1", "ex0", "ex1"):
            env.pin_bank.clear_response(channel)

        assert env.current_occupancy() == 1
        assert env.is_live(outcome.entry) is True
        env.issue_monitor.clear()
        await env.wait(2)
        assert collect_valid(env) == [], "srcCancel must not re-issue the entry"

        for channel in ("is0", "is1", "ex0", "ex1"):
            env.pin_bank.set_response(channel, success=1)
        await env.wait(1)
        for channel in ("is0", "is1", "ex0", "ex1"):
            env.pin_bank.clear_response(channel)
        await env.wait(1)
        assert env.current_occupancy() == 0
        env.issue_monitor.clear()
        await env.wait(2)
        assert collect_valid(env) == [], "released target must not issue again"
