"""Comprehensive per-scenario cases, batch 2: cancel, capacity, enqueue, flush."""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.scenarios import (_dual_accept, accept_one, collect_valid, make_request,
                           not_ready_request, rob_values, wake_m2)


async def _fill_unready(env, count: int, *, first_rob: int = 0x10):
    requests = []
    for i in range(count):
        request = not_ready_request(f"u{i}", first_rob + i, pdest=0x40 + (i % 16))
        await accept_one(env, request, slot=i % 2)
        requests.append(request)
    return requests


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-02")
async def test_scenario_enq_02_dual_slot_same_edge(iq_falu_fmul_fdiv__env):
    """S-ENQ-02 (R-ENQ-ACCEPT): two distinct entries accepted on one edge.

    Legal stimulus: after reset with ``out_canAccept=1`` and ``in_flush_valid=0``
    two identity-distinct ready requests are presented on both channels on the
    same rising edge.  Independent expected: both are accepted (occupancy +2) and
    each identity egresses exactly once with its own payload, with no overwrite
    or cross-talk.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        a = make_request("d0", robIdx_value=0x11, pdest=0x41)
        b = make_request("d1", robIdx_value=0x12, pdest=0x42)
        env.issue_monitor.clear()
        out_a, out_b = await _dual_accept(env, a, b)
        assert out_a.accepted is True and out_b.accepted is True
        assert env.current_occupancy() == 2
        await env.wait(4)
        fired = collect_valid(env)
        assert sorted(rob_values(fired)) == [0x11, 0x12]
        assert len(fired) == 2


@pytest.mark.api
@pytest.mark.scenario("S-CANCEL-02")
async def test_scenario_cancel_02_load_cancel_bypass_source(iq_falu_fmul_fdiv__env):
    """S-CANCEL-02 (R-SRC-CANCEL): load cancel clears a load-bypass source.

    Legal stimulus: a source carries a load dependency so its initial
    ``bypassSource_idx`` is 4 and ``bypassDelay`` is 2; the matching
    ``in_ldCancel_0_ld2Cancel`` is asserted in that window.  Independent
    expected: the source is cleared so the entry does not issue in the window;
    it stays live, and a later matching wake restores it so it issues once.  A
    control run without the cancel issues directly.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        target = make_request("lc", robIdx_value=0x21, pdest=0x51,
                              psrc_0=0x60, srcLoadDependency_0_0=2)
        env.issue_monitor.clear()
        env.pin_bank.set_names({"in_ldCancel_0_ld2Cancel": 1})
        try:
            await accept_one(env, target)
        finally:
            env.pin_bank.clear_names(("in_ldCancel_0_ld2Cancel",))
        await env.wait(3)
        assert env.current_occupancy() == 1
        assert collect_valid(env) == [], "cancelled source must block the issue"

        env.issue_monitor.clear()
        await wake_m2(env, index=0, pdest=0x60, edges=1)
        await env.wait(3)
        assert rob_values(collect_valid(env)) == [0x21]

        await env.reset()
        control = make_request("lc-ok", robIdx_value=0x22, pdest=0x52,
                               psrc_0=0x60, srcLoadDependency_0_0=2)
        env.issue_monitor.clear()
        await accept_one(env, control)
        await env.wait(3)
        assert rob_values(collect_valid(env)) == [0x22]


@pytest.mark.api
@pytest.mark.scenario("S-CANCEL-03")
async def test_scenario_cancel_03_ex0_fail_lat1_source_cancel(iq_falu_fmul_fdiv__env):
    """S-CANCEL-03 (R-SRC-CANCEL): ex0FailLat1 cancels one un-issued source.

    Legal stimulus: a not-ready float source is woken (``bypassDelay`` becomes 0,
    ``bypassSource_idx`` is the port index 0..3) and then the matching
    ``in_resps_ex0RespFailLat1_<idx>`` is asserted while the entry is still
    un-issued.  Independent expected: only that source is cleared; the entry stays
    valid, so when the remaining sources are readied the entry does not issue.  A
    control run without the ex0FailLat1 issues once.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        target = make_request("ef", robIdx_value=0x31, pdest=0x61,
                              psrc_0=0x60, psrc_1=0x61, psrc_2=0x62,
                              srcState_0=0, srcState_1=0, srcState_2=0)
        await accept_one(env, target)
        # wake source 0 through M2 port 1
        env.pin_bank.set_wakeup("fpWbM2Vec", 1, wen=1, pdest=0x60)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 1)
        # cancel that just-woken source (bypassDelay now 0, index 1)
        env.pin_bank.set_names({"in_resps_ex0RespFailLat1_1": 1})
        await env.wait(1)
        env.pin_bank.clear_names(("in_resps_ex0RespFailLat1_1",))
        # ready the remaining sources; the cancelled source stays cleared
        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x61)
        env.pin_bank.set_wakeup("fpWbM2Vec", 3, wen=1, pdest=0x62)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 2)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 3)
        env.issue_monitor.clear()
        await env.wait(4)
        assert env.current_occupancy() == 1
        assert collect_valid(env) == [], "source cancel must not be undone"

        await env.reset()
        control = make_request("ef-ok", robIdx_value=0x32, pdest=0x62,
                               psrc_0=0x60, psrc_1=0x61, psrc_2=0x62,
                               srcState_0=0, srcState_1=0, srcState_2=0)
        await accept_one(env, control)
        env.issue_monitor.clear()
        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x60)
        env.pin_bank.set_wakeup("fpWbM2Vec", 3, wen=1, pdest=0x61)
        env.pin_bank.set_wakeup("fpWbM2Vec", 4, wen=1, pdest=0x62)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 2)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 3)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 4)
        await env.wait(3)
        assert rob_values(collect_valid(env)) == [0x32]


@pytest.mark.api
@pytest.mark.scenario("S-CANCEL-04")
async def test_scenario_cancel_04_cancel_precedes_same_edge_wakeup(iq_falu_fmul_fdiv__env):
    """S-CANCEL-04 (R-SRC-CANCEL): a source cancel dominates retained readiness.

    Legal stimulus: an entry source is woken through an M2 hit (``bypassDelay``
    becomes 0, ``bypassSource_idx`` records the port).  The matching source
    cancel (``in_resps_ex0RespFailLat1_<idx>``) is then applied on the immediately
    following edge while the entry is still un-issued, i.e. after the wakeup.
    Independent expected: the cancelled source does not remain ready, so once the
    other sources are readied the entry does not issue; the entry stays live and
    a later legal wake restores it.  A control without the cancel issues once.

    Residual (OPEN): the frozen RTL lets a *strictly same-edge* M2 wake and load
    cancel co-exist with the wake winning the combinational canIssue term; the
    exact same-edge arbitration is therefore not asserted here and remains a
    recorded gap, not a PASS claim.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        target = make_request("cw", robIdx_value=0x41, pdest=0x71,
                              psrc_0=0x60, psrc_1=0x61, psrc_2=0x62,
                              srcState_0=0, srcState_1=0, srcState_2=0)
        await accept_one(env, target)
        env.pin_bank.set_wakeup("fpWbM2Vec", 1, wen=1, pdest=0x60)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 1)
        # cancel the woken source, then readied siblings must not revive it
        env.pin_bank.set_names({"in_resps_ex0RespFailLat1_1": 1})
        await env.wait(1)
        env.pin_bank.clear_names(("in_resps_ex0RespFailLat1_1",))
        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x61)
        env.pin_bank.set_wakeup("fpWbM2Vec", 3, wen=1, pdest=0x62)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 2)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 3)
        env.issue_monitor.clear()
        await env.wait(4)
        assert collect_valid(env) == []

        # a later legal wake restores the cancelled source
        env.issue_monitor.clear()
        await wake_m2(env, index=4, pdest=0x60, edges=1)
        await env.wait(3)
        assert rob_values(collect_valid(env)) == [0x41]

        await env.reset()
        control = make_request("cw-ok", robIdx_value=0x42, pdest=0x72,
                               psrc_0=0x60, psrc_1=0x61, psrc_2=0x62,
                               srcState_0=0, srcState_1=0, srcState_2=0)
        await accept_one(env, control)
        env.issue_monitor.clear()
        env.pin_bank.set_wakeup("fpWbM2Vec", 1, wen=1, pdest=0x60)
        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x61)
        env.pin_bank.set_wakeup("fpWbM2Vec", 3, wen=1, pdest=0x62)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 2)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 3)
        await env.wait(3)
        assert rob_values(collect_valid(env)) == [0x42]


@pytest.mark.api
@pytest.mark.scenario("S-CAP-01")
async def test_scenario_cap_01_can_accept_free_hole_boundary(iq_falu_fmul_fdiv__env):
    """S-CAP-01 (R-CAPACITY): out_canAccept is (fast free holes >= 2).

    Legal stimulus: reach the legal stable states with two, one and zero free fast
    entries (16 / 17 / 18 occupied fast entries).  Independent expected:
    ``out_canAccept`` is 1 only at two holes and 0 at one or zero holes.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        await _fill_unready(env, 16)
        assert env.current_occupancy() == 16
        assert env.can_accept() is True, "two holes -> canAccept"

        await env.reset()
        await _fill_unready(env, 16)
        await accept_one(env, not_ready_request("h1", 0x30, pdest=0x40))
        await env.wait(1)
        assert env.current_occupancy() == 17
        assert env.can_accept() is False, "one hole -> !canAccept"

        await env.reset()
        await _fill_unready(env, 16)
        await _dual_accept(env, not_ready_request("h0a", 0x30, pdest=0x40),
                           not_ready_request("h0b", 0x31, pdest=0x41))
        await env.wait(1)
        assert env.current_occupancy() == 18
        assert env.can_accept() is False, "zero holes -> !canAccept"


@pytest.mark.api
@pytest.mark.scenario("S-CAP-02")
async def test_scenario_cap_02_valid_num_equals_occupancy_model(iq_falu_fmul_fdiv__env):
    """S-CAP-02 (R-CAPACITY): out_validNum equals the test-side occupancy model.

    Legal stimulus: from empty, accept entries up to the legally reachable upper
    bound; sample ``out_validNum`` at every stable point.  Independent expected:
    ``out_validNum`` equals the accepted-live count at each sample.

    Reachability residual: structural 20 (18 fast + 2 slots) is not legally
    reachable because a compliant producer may not offer a slot-needing request
    while ``out_canAccept=0``; the reachable maximum is 18.  The 20 case is
    therefore recorded as a gap rather than driven with illegal pressure.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        assert env.current_occupancy() == 0
        assert env.model.occupancy() == 0
        for i in range(16):
            request = not_ready_request(f"c{i}", 0x10 + i, pdest=0x40 + (i % 16))
            outcome = await accept_one(env, request, slot=i % 2)
            assert outcome.occupancy == i + 1
            assert env.current_occupancy() == i + 1
            assert env.current_occupancy() == env.model.occupancy()

        a = not_ready_request("c16", 0x30, pdest=0x40)
        b = not_ready_request("c17", 0x31, pdest=0x41)
        out_a, out_b = await _dual_accept(env, a, b)
        assert out_a.accepted is True and out_b.accepted is True
        assert env.current_occupancy() == env.model.occupancy() == 18
        await env.wait(1)
        assert env.current_occupancy() == env.model.occupancy() == 18


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-01")
async def test_scenario_flush_01_matching_tag_invalidates(iq_falu_fmul_fdiv__env):
    """S-FLUSH-01 (R-FLUSH-OP): a flush tag invalidates the newer matching entry.

    Legal stimulus: two legal live entries hold ROB values 0x11 and 0x12 (same
    flag/former); ``in_flush_valid=1`` carries tag 0x11 at ``level=0``.  Per
    P-FLUSH the newer entry is invalidated while the equal/older entry survives.
    Independent expected: occupancy drops by exactly one (0x12 gone), and after a
    wake only 0x11 issues while 0x12 never does.  The level/isFormer containment
    semantics stay ``OPEN-FLUSH-01`` and are not used beyond this confirmed
    older/newer relation.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        await accept_one(env, not_ready_request("fl0", 0x11, pdest=0x40), slot=0)
        await accept_one(env, not_ready_request("fl1", 0x12, pdest=0x41), slot=1)
        assert env.current_occupancy() == 2
        await env.flush(level=0, rob_flag=0, rob_value=0x11, rob_is_former=0,
                        cycles=1)
        await env.wait(1)
        assert env.current_occupancy() == 1

        env.issue_monitor.clear()
        await wake_m2(env, index=0, pdest=0x60, edges=1)
        await env.wait(4)
        assert rob_values(collect_valid(env)) == [0x11]


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-02")
async def test_scenario_flush_02_same_edge_enqueue_masked(iq_falu_fmul_fdiv__env):
    """S-FLUSH-02 (R-FLUSH-OP): flush masks a same-edge enqueue.

    Legal stimulus: live entries 0x11 and 0x12; on one edge a legal enqueue whose
    ROB tag is 0x11 is offered while ``in_flush_valid=1`` (the same tag at
    ``level=0``).  Independent expected: the enqueue is masked and never appears,
    the newer resident 0x12 is invalidated, and the equal resident 0x11 stays live
    and issues once after a wake.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        await accept_one(env, not_ready_request("r0", 0x11, pdest=0x40), slot=0)
        await accept_one(env, not_ready_request("r1", 0x12, pdest=0x41), slot=1)
        assert env.current_occupancy() == 2

        incoming = make_request("masked", robIdx_value=0x11, pdest=0x66)
        env.issue_monitor.clear()
        outcome = await env.request(incoming, slot=0, flush=True)
        assert outcome.masked is True
        assert outcome.accepted is False
        assert outcome.entry is None
        assert env.current_occupancy() == 1

        await wake_m2(env, index=0, pdest=0x60, edges=1)
        await env.wait(4)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x11]
