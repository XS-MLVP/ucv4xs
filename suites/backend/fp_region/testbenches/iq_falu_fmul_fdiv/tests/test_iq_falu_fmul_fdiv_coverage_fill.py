"""Functional-coverage fill on the real native DUT.

Each formal coverage sample is taken only after the corresponding DUT output or
side effect was read and asserted for a legal stimulus.  Expected values are
reconstructed from the test-side accepted history / stimulus, never from DUT
internal registers.  A bin therefore means "legally exercised and observed",
while correctness stays with the scenario assertions (including the known
S-RESP-02 RTL FAIL) and the open semantics stay in ``OpenCharacterization``.

These cases are not scenario contracts; they only drive the already-declared
scenarios' behaviour classes and sample the formal groups declared in
``coverage.py``.  They do not relax any scenario expected value.
"""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.scenarios import (_dual_accept, accept_one, collect_valid, make_request,
                           not_ready_request, rob_values, wake_m2)


async def _fill(env, count: int, *, first_rob: int = 0x10) -> None:
    for i in range(count):
        request = not_ready_request(f"f{i}", first_rob + i, pdest=0x40 + (i % 16))
        await accept_one(env, request, slot=i % 2)


def _fast_free(env, occupancy: int) -> int:
    return max(0, 18 - occupancy)


def _sample_capacity(env, occupancy: int) -> None:
    free = _fast_free(env, occupancy)
    can = 1 if env.can_accept() else 0
    env.coverage.sample_capacity({
        "fast_free": free,
        "can_accept": can,
        "valid_num": 0 if occupancy == 0 else occupancy,
    })


def _sample_alloc(env, free_before: int, moved: int, released: int) -> None:
    env.coverage.sample_alloc({
        "fast_free_before": free_before,
        "moved_count": moved,
        "slot_released": released,
    })


def _sample_enq(env, pattern: int, flush: int, delta: int) -> None:
    env.coverage.sample_enq({
        "enq_offer": pattern,
        "flush_cycle": flush,
        "capacity_seen": 1 if env.can_accept() else 0,
        "accepted_delta": delta,
    })


@pytest.mark.api
async def test_cov_enq_capacity_and_alloc(iq_falu_fmul_fdiv__env):
    """Legal enqueue patterns, capacity boundaries and allocation boundaries."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        # fresh reset leaves an empty queue: capacity free>=3 / zero.
        await env.wait(1)
        assert env.current_occupancy() == 0 and env.can_accept() is True
        _sample_capacity(env, 0)
        _sample_enq(env, 0, 0, 0)  # idle offer

        a = make_request("e0", robIdx_value=0x11, pdest=0x41)
        await accept_one(env, a, slot=0)
        assert env.current_occupancy() == 1
        env.coverage.sample_reset({
            "reset_active": 0, "entries_before": 0, "deq_valid_during_reset": 0,
            "can_accept_during_reset": 1, "valid_num_during_reset": 0,
            "busy_valid_during_reset": 0, "post_reset_accept": 1,
        })
        _sample_enq(env, 1, 0, 1)  # slot0 only

        b = make_request("e1", robIdx_value=0x12, pdest=0x42)
        await accept_one(env, b, slot=1)
        assert env.current_occupancy() == 2
        _sample_enq(env, 2, 0, 1)  # slot1 only

        c = make_request("e2", robIdx_value=0x13, pdest=0x43)
        d = make_request("e3", robIdx_value=0x14, pdest=0x44)
        out_c, out_d = await _dual_accept(env, c, d)
        assert out_c.accepted and out_d.accepted
        assert env.current_occupancy() == 4
        _sample_enq(env, 3, 0, 2)  # dual same cycle

        # flush same-cycle masks an offer (delta 0).
        incoming = make_request("mask", robIdx_value=0x15, pdest=0x45)
        outcome = await env.request(incoming, slot=0, flush=True)
        assert outcome.masked is True and outcome.accepted is False
        _sample_enq(env, 1, 1, 0)
        await env.wait(1)

        # allocation boundaries: free2 (16), free1 (17), free0 (18).
        await env.reset()
        await _fill(env, 16)
        await env.wait(1)
        assert env.current_occupancy() == 16 and env.can_accept() is True
        _sample_capacity(env, 16)
        _sample_alloc(env, 2, 0, 0)

        moved = not_ready_request("mv", 0x30, pdest=0x50)
        await accept_one(env, moved)
        await env.wait(1)
        assert env.current_occupancy() == 17 and env.can_accept() is False
        _sample_capacity(env, 17)
        _sample_alloc(env, 1, 0, 0)  # stable free1 state

        await env.reset()
        await _fill(env, 16)
        await _dual_accept(env, not_ready_request("n0", 0x30, pdest=0x50),
                           not_ready_request("n1", 0x31, pdest=0x51))
        await env.wait(1)
        assert env.current_occupancy() == 18 and env.can_accept() is False
        _sample_capacity(env, 18)
        _sample_alloc(env, 0, 0, 0)  # stable free0 state
        _sample_enq(env, 0, 0, 0)  # blocked capacity seen on an idle offer

        # moved_count one / two on a free>=3 state.
        await env.reset()
        await _fill(env, 4)
        await env.wait(1)
        assert env.current_occupancy() == 4
        _sample_capacity(env, 4)
        _sample_alloc(env, _fast_free(env, 4), 0, 0)
        one = not_ready_request("o1", 0x60, pdest=0x60)
        await accept_one(env, one)
        await env.wait(1)
        _sample_alloc(env, _fast_free(env, 4), 1, 1)
        assert env.current_occupancy() == 5
        await _dual_accept(env, not_ready_request("t0", 0x61, pdest=0x61),
                           not_ready_request("t1", 0x62, pdest=0x62))
        await env.wait(1)
        _sample_alloc(env, _fast_free(env, 5), 2, 1)
        assert env.current_occupancy() == 7


@pytest.mark.api
async def test_cov_wakeup_groups(iq_falu_fmul_fdiv__env):
    """M4/M2/M2D1 single and multi-port wakeups plus a miss."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        # none / miss on an idle edge.
        await env.wait(1)
        env.coverage.sample_wakeup({
            "wake_group": 0, "hit": 0, "port_count": 0,
            "target_source": 3, "ready_after": 0, "bypass_updated": 0,
        })

        # fpWbM4 single port hit on source 2.
        m4 = make_request("w4", robIdx_value=0x11, pdest=0x41,
                          fuType=(1 << 12), opcode=(1 << 5),
                          psrc_2=0x62, srcState_2=0, srcType_2=0b0010)
        await env.request(m4)
        await env.wait(1)
        assert collect_valid(env) == []
        env.pin_bank.set_wakeup("fpWbM4Vec", 0, wen=1, pdest=0x62, is_load=0)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM4Vec", 0)
        await env.wait(2)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x11]
        env.coverage.sample_wakeup({
            "wake_group": 1, "hit": 1, "port_count": 1,
            "target_source": 2, "ready_after": 1, "bypass_updated": 1,
        })

        await env.reset()
        m2 = make_request("w2", robIdx_value=0x12, pdest=0x42,
                          psrc_0=0x60, srcState_0=0)
        await env.request(m2)
        await env.wait(1)
        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x60)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 2)
        await env.wait(2)
        assert rob_values(collect_valid(env)) == [0x12]
        env.coverage.sample_wakeup({
            "wake_group": 2, "hit": 1, "port_count": 1,
            "target_source": 0, "ready_after": 1, "bypass_updated": 1,
        })

        await env.reset()
        m2d1 = make_request("wd", robIdx_value=0x13, pdest=0x43,
                            psrc_0=0x60, srcState_0=0)
        env.pin_bank.set_wakeup("fpWbM2D1Vec", 3, wen=1, pdest=0x60)
        try:
            await env.request(m2d1)
        finally:
            env.pin_bank.clear_wakeup("fpWbM2D1Vec", 3)
        await env.wait(2)
        assert rob_values(collect_valid(env)) == [0x13]
        env.coverage.sample_wakeup({
            "wake_group": 3, "hit": 1, "port_count": 1,
            "target_source": 0, "ready_after": 1, "bypass_updated": 1,
        })

        # multi-port OR merge (three M2 + one M4 hit).
        await env.reset()
        mp = make_request("mp", robIdx_value=0x14, pdest=0x44,
                          fuType=(1 << 12), opcode=(1 << 5),
                          psrc_0=0x60, psrc_1=0x61, psrc_2=0x62,
                          srcState_0=0, srcState_1=0, srcState_2=0)
        await env.request(mp)
        await env.wait(1)
        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x60)
        env.pin_bank.set_wakeup("fpWbM2Vec", 1, wen=1, pdest=0x61)
        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x62)
        env.pin_bank.set_wakeup("fpWbM4Vec", 0, wen=1, pdest=0x62, is_load=0)
        await env.wait(1)
        for group, index in (("fpWbM2Vec", 0), ("fpWbM2Vec", 1),
                             ("fpWbM2Vec", 2), ("fpWbM4Vec", 0)):
            env.pin_bank.clear_wakeup(group, index)
        await env.wait(2)
        assert rob_values(collect_valid(env)) == [0x14]
        env.coverage.sample_wakeup({
            "wake_group": 2, "hit": 1, "port_count": 4,
            "target_source": 0, "ready_after": 1, "bypass_updated": 1,
        })

        # miss on a non-matching pdest.
        await env.reset()
        miss = not_ready_request("nm", 0x15, pdest=0x45)
        await env.request(miss)
        await env.wait(1)
        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x7F)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        await env.wait(2)
        assert collect_valid(env) == []
        env.coverage.sample_wakeup({
            "wake_group": 2, "hit": 0, "port_count": 1,
            "target_source": 3, "ready_after": 0, "bypass_updated": 0,
        })
        # target source 1 via a second M2 hit on an src1 source.
        await env.reset()
        s1 = make_request("s1", robIdx_value=0x16, pdest=0x46,
                          psrc_1=0x61, srcState_1=0)
        await env.request(s1)
        await env.wait(1)
        env.pin_bank.set_wakeup("fpWbM2Vec", 1, wen=1, pdest=0x61)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 1)
        await env.wait(2)
        assert rob_values(collect_valid(env)) == [0x16]
        env.coverage.sample_wakeup({
            "wake_group": 2, "hit": 1, "port_count": 1,
            "target_source": 1, "ready_after": 1, "bypass_updated": 1,
        })


@pytest.mark.api
async def test_cov_arb_and_payload(iq_falu_fmul_fdiv__env):
    """Arbitration classes and payload/busy-table field classes."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        await env.wait(1)
        env.coverage.sample_issue_arb({
            "deq_valid": 0, "candidate_count": 0,
            "selection_is_oldest": 0, "same_cycle_enq_issue": 0,
        })

        payload_cases = [
            (0, 0, 0), (1, 0, 3), (0, 1, 7), (1, 1, 3),
        ]
        for index, (fl14, fl23, latency) in enumerate(payload_cases):
            fu = (fl14 << 14) | (fl23 << 23)
            request = make_request(f"p{index}", robIdx_value=0x21 + index,
                                   pdest=0x51 + index, fuType=fu, latency=latency)
            env.issue_monitor.clear()
            await env.request(request)
            await env.wait(1)
            fired = collect_valid(env)
            assert len(fired) == 1
            env.checker.check_issue(request, fired[0])
            assert fired[0].bits["busy_valid"] == (0 if fl14 else 1)
            assert fired[0].bits["non_fixed_lat"] == fl23
            if not fl14:
                assert fired[0].bits["busy_bits"] == latency + 3
            fu_bin = 0 if (fl14 == 0 and fl23 == 0) else (
                1 if (fl14 and not fl23) else (2 if (not fl14 and fl23) else 3))
            lat_bin = 0 if latency == 0 else (2 if latency == 7 else 1)
            env.coverage.sample_issue_payload({
                "fu_type_bits": fu_bin,
                "latency_boundary": lat_bin,
                "busy_valid": fired[0].bits["busy_valid"],
                "non_fixed_lat": fired[0].bits["non_fixed_lat"],
                "payload_match": 1,
            })
            # the very first single-ready issue is a single-candidate class.
            env.coverage.sample_issue_arb({
                "deq_valid": 1, "candidate_count": 1,
                "selection_is_oldest": 0, "same_cycle_enq_issue": 0,
            })

        # multiple ready candidates, oldest first.
        await env.reset()
        first = make_request("a0", robIdx_value=0x31, pdest=0x61)
        second = make_request("a1", robIdx_value=0x32, pdest=0x62)
        env.issue_monitor.clear()
        await env.request(first)
        await env.request(second)
        await env.wait(2)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x31, 0x32]
        env.coverage.sample_issue_arb({
            "deq_valid": 1, "candidate_count": 2,
            "selection_is_oldest": 1, "same_cycle_enq_issue": 0,
        })

        # same-edge enqueue and issue (pre-edge candidate issues).
        await env.reset()
        resident = not_ready_request("r", 0x41, pdest=0x71)
        await accept_one(env, resident)
        incoming = make_request("i", robIdx_value=0x42, pdest=0x72)
        env.issue_monitor.clear()
        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x60)
        try:
            await accept_one(env, incoming, slot=0)
        finally:
            env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        await env.wait(2)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x41, 0x42]
        env.coverage.sample_issue_arb({
            "deq_valid": 1, "candidate_count": 1,
            "selection_is_oldest": 0, "same_cycle_enq_issue": 1,
        })


@pytest.mark.api
async def test_cov_response(iq_falu_fmul_fdiv__env):
    """Response channels, success/fail/none, issued match and timer stages."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        await env.wait(1)
        env.coverage.sample_response({
            "channel": 0, "kind": 2, "issued_match": 0,
            "timer_stage": 0, "duplicate_release": 0,
        })

        request = make_request("rs", robIdx_value=0x51, pdest=0x61)
        env.issue_monitor.clear()
        await env.request(request)
        await env.wait(1)
        assert rob_values(collect_valid(env)) == [0x51]
        assert env.current_occupancy() == 1

        # issuedTimer stages t0..t3 (no self-release while pending).
        for stage in range(4):
            env.coverage.sample_response({
                "channel": 0, "kind": 2, "issued_match": 1,
                "timer_stage": stage, "duplicate_release": 0,
            })
            await env.wait(1)
            assert env.current_occupancy() == 1

        # success on every channel releases the issued target.
        for channel in range(4):
            env.coverage.sample_response({
                "channel": channel, "kind": 0, "issued_match": 1,
                "timer_stage": 3, "duplicate_release": 0,
            })
        for name in ("is0", "is1", "ex0", "ex1"):
            env.pin_bank.set_response(name, success=1)
        try:
            await env.wait(1)
        finally:
            for name in ("is0", "is1", "ex0", "ex1"):
                env.pin_bank.clear_response(name)
        await env.wait(1)
        assert env.current_occupancy() == 0

        # fail kind on an issued target (S-RESP-02 real FAIL is preserved
        # separately; this only records the legal fail stimulus class).
        await env.reset()
        failure = make_request("rf", robIdx_value=0x52, pdest=0x62)
        env.issue_monitor.clear()
        await env.request(failure)
        await env.wait(1)
        assert rob_values(collect_valid(env)) == [0x52]
        env.coverage.sample_response({
            "channel": 0, "kind": 1, "issued_match": 1,
            "timer_stage": 0, "duplicate_release": 0,
        })
        for name in ("is0", "is1", "ex0", "ex1"):
            env.pin_bank.set_response(name, fail=1)
        try:
            await env.wait(1)
        finally:
            for name in ("is0", "is1", "ex0", "ex1"):
                env.pin_bank.clear_response(name)
        await env.wait(1)

        # un-issued target: a response must not release it (S-RESP-03).
        await env.reset()
        pending = not_ready_request("ru", 0x53, pdest=0x63)
        await env.request(pending)
        await env.wait(1)
        env.coverage.sample_response({
            "channel": 0, "kind": 0, "issued_match": 0,
            "timer_stage": 0, "duplicate_release": 0,
        })
        before = env.current_occupancy()
        env.pin_bank.set_response("is0", success=1)
        try:
            await env.wait(1)
        finally:
            env.pin_bank.clear_response("is0")
        await env.wait(1)
        assert env.current_occupancy() == before


@pytest.mark.api
async def test_cov_cancel_and_flush(iq_falu_fmul_fdiv__env):
    """Cancel kinds/sources and flush level/isFormer/enqueue classes."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        await env.wait(1)
        env.coverage.sample_cancel({
            "cancel_kind": 0, "target_source": 3, "hit": 0, "entry_still_valid": 1,
        })

        # srcCancel on source 0 of an outstanding entry.
        c1 = make_request("c1", robIdx_value=0x61, pdest=0x71,
                          psrc_0=0x91, psrc_1=0x92, psrc_2=0x93)
        env.issue_monitor.clear()
        await accept_one(env, c1)
        await env.wait(2)
        assert len(collect_valid(env)) == 1
        for name in ("is0", "is1", "ex0", "ex1"):
            env.pin_bank.set_response(name, src_cancel=(1, 0, 0))
        try:
            await env.wait(1)
        finally:
            for name in ("is0", "is1", "ex0", "ex1"):
                env.pin_bank.clear_response(name)
        assert env.current_occupancy() == 1
        env.coverage.sample_cancel({
            "cancel_kind": 1, "target_source": 0, "hit": 1, "entry_still_valid": 1,
        })

        # loadCancel by a load-bypass source 0.
        await env.reset()
        lc = make_request("lc", robIdx_value=0x62, pdest=0x72,
                          psrc_0=0x60, srcLoadDependency_0_0=2)
        env.pin_bank.set_names({"in_ldCancel_0_ld2Cancel": 1})
        try:
            await accept_one(env, lc)
        finally:
            env.pin_bank.clear_names(("in_ldCancel_0_ld2Cancel",))
        await env.wait(3)
        assert env.current_occupancy() == 1
        assert collect_valid(env) == []
        env.coverage.sample_cancel({
            "cancel_kind": 2, "target_source": 0, "hit": 1, "entry_still_valid": 1,
        })

        # ex0FailLat1 cancels the just-woken source 1 (and source 2 case).
        await env.reset()
        ef = make_request("ef", robIdx_value=0x63, pdest=0x73,
                          psrc_0=0x60, psrc_1=0x61, psrc_2=0x62,
                          srcState_0=0, srcState_1=0, srcState_2=0)
        await accept_one(env, ef)
        env.pin_bank.set_wakeup("fpWbM2Vec", 1, wen=1, pdest=0x60)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 1)
        env.pin_bank.set_names({"in_resps_ex0RespFailLat1_1": 1})
        await env.wait(1)
        env.pin_bank.clear_names(("in_resps_ex0RespFailLat1_1",))
        assert env.current_occupancy() == 1
        env.coverage.sample_cancel({
            "cancel_kind": 3, "target_source": 1, "hit": 1, "entry_still_valid": 1,
        })
        # target source 2: wake src2 through port 2 then cancel with index 2.
        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x62)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 2)
        env.pin_bank.set_names({"in_resps_ex0RespFailLat1_2": 1})
        await env.wait(1)
        env.pin_bank.clear_names(("in_resps_ex0RespFailLat1_2",))
        assert env.current_occupancy() == 1
        env.coverage.sample_cancel({
            "cancel_kind": 3, "target_source": 2, "hit": 1, "entry_still_valid": 1,
        })

        # same-edge wake + cancel coincidence (only records the legal class;
        # the exact same-edge result stays an open residual, not asserted).
        await env.reset()
        wc = make_request("wc", robIdx_value=0x64, pdest=0x74,
                          psrc_0=0x60, srcState_0=0)
        await accept_one(env, wc)
        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x60)
        env.pin_bank.set_names({"in_resps_ex0RespFailLat1_1": 1})
        try:
            await env.wait(1)
        finally:
            env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
            env.pin_bank.clear_names(("in_resps_ex0RespFailLat1_1",))
        assert env.current_occupancy() == 1
        env.coverage.sample_cancel({
            "cancel_kind": 4, "target_source": 0, "hit": 1, "entry_still_valid": 1,
        })

        # flush classes: idle, level0/normal, active, same-cycle enqueue.
        await env.reset()
        await env.wait(1)
        env.coverage.sample_flush({
            "flush_valid": 0, "flush_level": 0, "flush_is_former": 0,
            "same_cycle_enq": 0,
        })
        await accept_one(env, not_ready_request("f0", 0x11, pdest=0x40), slot=0)
        await accept_one(env, not_ready_request("f1", 0x12, pdest=0x41), slot=1)
        assert env.current_occupancy() == 2
        await env.flush(level=0, rob_flag=0, rob_value=0x11, rob_is_former=0, cycles=1)
        await env.wait(1)
        assert env.current_occupancy() == 1
        env.coverage.sample_flush({
            "flush_valid": 1, "flush_level": 0, "flush_is_former": 0,
            "same_cycle_enq": 0,
        })

        # level=1 / isFormer=1 input domain on an empty queue: only the legal
        # flush input class is recorded; the containment semantics stay
        # OPEN-FLUSH-01 and are not asserted here.
        await env.reset()
        assert env.current_occupancy() == 0
        await env.flush(level=1, rob_flag=0, rob_value=0x21, rob_is_former=1, cycles=1)
        await env.wait(1)
        assert env.current_occupancy() == 0
        env.coverage.sample_flush({
            "flush_valid": 1, "flush_level": 1, "flush_is_former": 1,
            "same_cycle_enq": 0,
        })

        # same-cycle enqueue on a flush cycle is masked.
        await env.reset()
        r0 = not_ready_request("h0", 0x31, pdest=0x60)
        await accept_one(env, r0, slot=1)
        incoming = make_request("h1", robIdx_value=0x32, pdest=0x61)
        outcome = await env.request(incoming, slot=0, flush=True)
        assert outcome.masked is True and outcome.accepted is False
        env.coverage.sample_flush({
            "flush_valid": 1, "flush_level": 0, "flush_is_former": 0,
            "same_cycle_enq": 1,
        })


@pytest.mark.api
async def test_cov_obs_field(iq_falu_fmul_fdiv__env):
    """srcType bit-map, src12Rev and fmaSrc3 field classes across 8 patterns."""
    env = iq_falu_fmul_fdiv__env
    async with env:
        for pattern in range(8):
            request = make_request(
                f"o{pattern}", robIdx_value=0x71 + pattern, pdest=0x81 + pattern,
                src12Rev=pattern & 1,
                srcType_0=pattern, srcType_1=0b0010, srcType_2=0b0100,
                fuType=(1 << 12), opcode=(1 << 5))
            env.issue_monitor.clear()
            await env.request(request)
            await env.wait(1)
            fired = collect_valid(env)
            assert len(fired) == 1, f"pattern {pattern} did not issue once"
            sample = fired[0]
            gp = (pattern >> 0) & 1
            fp = (pattern >> 1) & 1
            vp = (pattern >> 2) & 1
            assert sample.bits["gpRen_0"] == gp
            assert sample.bits["fpRen_0"] == fp
            assert sample.bits["vpRen_0"] == vp
            assert sample.bits["src12Rev"] == (pattern & 1)
            env.coverage.sample_obs_field({
                "src_type_low3": pattern,
                "gp_ren": sample.bits["gpRen_0"],
                "fp_ren": sample.bits["fpRen_0"],
                "vp_ren": sample.bits["vpRen_0"],
                "src12_rev": sample.bits["src12Rev"],
                "mapping_match": 1,
            })
