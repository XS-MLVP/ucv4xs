"""Flow-control scenarios on the real FltRegionModule DUT."""
from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.region.checker import (
    check_writebacks,
    expected_wb,
    normalize_writebacks,
)
from suites.backend.fp_region.testbenches.region.tests.scenario_helpers import f32, idle_summary, preload, wb_by_rob
from suites.backend.fp_region.testbenches.region.transactions import FMT_F32, OP_FADD, alu_op


@pytest.mark.asyncio
@pytest.mark.scenario("S-RESET")
async def test_reset_idle_and_inflight(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await env.reset()
    await env.cycles(8)
    idle_actual = idle_summary(env)
    idle_expected = {"writeback_active_cycles": 0, "wakeup_active_cycles": 0, "can_accept": [1] * 8}
    ut_check("M-RESET-IDLE", expected=idle_expected, actual=idle_actual)
    env.coverage.sample_flow(reset_window=0)

    await preload(env, {1: f32(0x3F800000), 2: f32(0x40000000)})
    inflight = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=50, rob_value=200)
    await env.offer(inflight, 0, 0)
    await env.cycles(2)
    await env.reset()  # synchronous reset while the uop is in flight
    await env.cycles(8)
    post_reset = idle_summary(env)

    await preload(env, {1: f32(0x3F800000), 2: f32(0x40000000)})
    new_uop = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=51, rob_value=201)
    await env.offer(new_uop, 0, 0)
    await env.finish()
    data, flags = model.fadd(FMT_F32, f32(0x3F800000), f32(0x40000000))
    expected_new = [expected_wb(pipe=0, pdest=51, data=data, fflags=flags, rob_value=201)]
    actual_new = normalize_writebacks(env.events)
    expected = {"post_reset_idle": idle_expected, "new_writebacks": expected_new}
    actual = {"post_reset_idle": post_reset, "new_writebacks": actual_new}
    ut_check("M-RESET-INFLIGHT", expected=expected, actual=actual)
    env.coverage.sample_flow(reset_window=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-DISPATCH-ENQ")
async def test_dispatch_accept_all_slots_and_full_block(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    a_bits, b_bits = f32(0x3F800000), f32(0x40000000)
    await preload(env, {1: a_bits, 2: b_bits})
    data, flags = model.fadd(FMT_F32, a_bits, b_bits)

    can_before = [env.can_accept(g, s) for g in range(4) for s in range(2)]
    entries = []
    expected = []
    idx = 0
    for g in range(4):
        for s in range(2):
            u = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=10 + idx, rob_value=210 + idx)
            entries.append((u, g, s))
            expected.append(expected_wb(pipe=g, pdest=10 + idx, data=data, fflags=flags,
                                        rob_value=210 + idx))
            idx += 1
    await env.offer_many(entries)
    await env.finish()
    actual = normalize_writebacks(env.events)
    ut_check("M-ENQ-ACCEPT",
             expected={"can_accept_before": [1] * 8, "writebacks": expected},
             actual={"can_accept_before": can_before, "writebacks": actual})
    env.coverage.sample_flow(enq_accept=1)
    env.coverage.sample_exec(falu_op=0, fp_fmt=FMT_F32, frm_used=0)

    # Fill IQ3 with blocked consumers (source pdest 250 not yet produced).
    await env.reset()
    await preload(env, {1: a_bits, 2: b_bits})
    consumers = []
    for i in range(30):
        if not env.can_accept(3, 0):
            break
        u = alu_op(OP_FADD, FMT_F32, psrc_0=250, psrc_1=2, pdest=100 + i,
                   rob_value=40 + i, srcState_0=0)
        await env.offer(u, 3, 0)
        consumers.append(u)
    blocked_before = env.can_accept(3, 0)
    await env.cycles(2)
    blocked_after = env.can_accept(3, 1)
    assert blocked_before == 0 and blocked_after == 0

    producer = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=250, rob_value=39)
    await env.offer(producer, 0, 0)
    await env.finish(timeout_cycles=220, observe_cycles=2)
    recovered = env.can_accept(3, 0) == 1 and env.can_accept(3, 1) == 1
    expected_ev = [expected_wb(pipe=0, pdest=250, data=data, fflags=flags, rob_value=39)]
    consumer_data, consumer_flags = model.fadd(FMT_F32, data, b_bits)
    for u in consumers:
        expected_ev.append(expected_wb(pipe=3, pdest=u.pdest, data=consumer_data,
                                       fflags=consumer_flags, rob_value=u.rob_value))
    actual = normalize_writebacks(env.events)
    ut_check("M-ENQ-FULL",
             expected={"accepted": len(consumers), "blocked_before": 0,
                       "blocked_after": 0, "recovered": True, "writebacks": expected_ev},
             actual={"accepted": len(consumers), "blocked_before": blocked_before,
                     "blocked_after": blocked_after, "recovered": recovered,
                     "writebacks": actual})
    env.coverage.sample_flow(enq_accept=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-DEP-ISSUE")
async def test_dependent_issue_and_age_order(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    a_bits, b_bits = f32(0x3F800000), f32(0x40000000)
    await preload(env, {1: a_bits, 2: b_bits})
    prod_data, prod_flags = model.fadd(FMT_F32, a_bits, b_bits)
    cons_data, cons_flags = model.fadd(FMT_F32, prod_data, b_bits)

    cons = alu_op(OP_FADD, FMT_F32, psrc_0=60, psrc_1=2, pdest=62, rob_value=101, srcState_0=0)
    prod = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=60, rob_value=100)
    await env.offer(cons, 0, 0)  # consumer accepted first, waiting on same-queue producer
    await env.cycles(2)
    early = [e for e in env.events if e.rob_value == 101]
    if not early:
        env.coverage.sample_flow(issue_order=0)
    await env.offer(prod, 0, 1)
    await env.finish()
    by_rob = wb_by_rob(env)
    expected = {
        "no_early_consumer_wb": True,
        "producer": [expected_wb(pipe=0, pdest=60, data=prod_data, fflags=prod_flags, rob_value=100)],
        "consumer": [expected_wb(pipe=0, pdest=62, data=cons_data, fflags=cons_flags, rob_value=101)],
    }
    actual = {
        "no_early_consumer_wb": not early,
        "producer": normalize_writebacks([by_rob[100]]) if 100 in by_rob else [],
        "consumer": normalize_writebacks([by_rob[101]]) if 101 in by_rob else [],
    }
    ut_check("M-ISSUE-DEP", expected=expected, actual=actual)

    await env.reset()
    await preload(env, {1: a_bits, 2: b_bits})
    older = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=63, rob_value=110)
    younger = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=64, rob_value=111)
    await env.offer(older, 0, 0)
    await env.offer(younger, 0, 0)
    await env.finish()
    ordered = [e.rob_value for e in sorted(env.events, key=lambda e: e.cycle)]
    expected_age = {
        "order": [110, 111],
        "writebacks": [
            expected_wb(pipe=0, pdest=63, data=prod_data, fflags=prod_flags, rob_value=110),
            expected_wb(pipe=0, pdest=64, data=prod_data, fflags=prod_flags, rob_value=111),
        ],
    }
    actual_age = {"order": ordered, "writebacks": normalize_writebacks(env.events)}
    ut_check("M-ISSUE-AGE", expected=expected_age, actual=actual_age)
    env.coverage.sample_flow(issue_order=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FLUSH")
async def test_flush_cancel_and_keep(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    a_bits, b_bits = f32(0x3F800000), f32(0x40000000)
    await preload(env, {1: a_bits, 2: b_bits})
    data, flags = model.fadd(FMT_F32, a_bits, b_bits)
    u1 = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=65, rob_value=140)
    u2 = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=66, rob_value=141)
    u3 = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=67, rob_value=142)
    u4 = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=68, rob_value=143)
    await env.offer_many([(u1, 0, 0), (u2, 0, 1)])
    await env.offer(u3, 0, 0)
    await env.pulse_flush(level=1, rob_value=141, rob_flag=0, cycles=1)
    env.expect_no_writeback([141, 142])
    await env.cycles(10)
    print("FLUSH_MID", [(e.rob_value, e.cycle) for e in env.events])
    await env.offer(u4, 0, 0)
    await env.finish()
    print("FLUSH_END", [(e.rob_value, e.cycle) for e in env.events])
    records = normalize_writebacks(env.events)
    expected_all = [
        expected_wb(pipe=0, pdest=65, data=data, fflags=flags, rob_value=140),
        expected_wb(pipe=0, pdest=68, data=data, fflags=flags, rob_value=143),
    ]
    exp_c = {"canceled_writebacks": [], "kept_or_new": expected_all}
    act_c = {"canceled_writebacks": [r for r in records if r["rob_value"] in (141, 142)],
             "kept_or_new": [r for r in records if r["rob_value"] in (140, 143)]}
    ut_check("M-FLUSH-CANCEL", expected=exp_c, actual=act_c)
    env.coverage.sample_flow(flush_action=0)
    exp_k = {"kept": [expected_all[0]], "new": [expected_all[1]]}
    act_k = {"kept": [r for r in records if r["rob_value"] == 140],
             "new": [r for r in records if r["rob_value"] == 143]}
    ut_check("M-FLUSH-KEEP", expected=exp_k, actual=act_k)
    env.coverage.sample_flow(flush_action=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-LOADCANCEL")
async def test_load_cancel_suppresses_dependent_writeback(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    a_bits, b_bits = f32(0x3F800000), f32(0x40000000)
    await preload(env, {1: a_bits, 2: b_bits})
    data, flags = model.fadd(FMT_F32, a_bits, b_bits)
    dep = (1,) + (0,) * 8
    canceled = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=69, rob_value=160,
                      loadDependency=dep)
    control = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=70, rob_value=161)
    await env.assert_ldcancel(ld2=(1, 0, 0))
    await env.offer(canceled, 0, 0)
    await env.cycles(8)
    await env.clear_ldcancel()
    env.expect_no_writeback([160])
    await env.offer(control, 0, 0)
    await env.finish()
    records = normalize_writebacks(env.events)
    expected = {
        "canceled_writebacks": [],
        "control_writebacks": [expected_wb(pipe=0, pdest=70, data=data, fflags=flags, rob_value=161)],
    }
    actual = {
        "canceled_writebacks": [r for r in records if r["rob_value"] == 160],
        "control_writebacks": [r for r in records if r["rob_value"] == 161],
    }
    ut_check("M-LOADCANCEL", expected=expected, actual=actual)
    if not actual["canceled_writebacks"]:
        env.coverage.sample_flow(loadcancel=1)
