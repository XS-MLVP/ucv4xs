"""Real-DUT functional scenarios for IssueQueueAluBkuVset."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.iq_alu_bku_vset.checker import (
    check_deq_payload,
    check_identity_sequence,
    check_no_activity,
    check_og1_payload,
    check_vset_fields,
)
from suites.backend.int_region.testbenches.iq_alu_bku_vset.coverage import (
    sample_busy_gate,
    sample_busy_response,
    sample_cancel,
    sample_enqueue,
    sample_enqueue_flush,
    sample_flush_block,
    sample_issue_age,
    sample_issue_complete,
    sample_reset_clear,
    sample_reset_recover,
    sample_source_gate,
    sample_vset,
    sample_wakeup_route,
)
from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import (
    FU_ALU,
    FU_BKU,
    FU_VSET,
    VSET_OPTYPE_ORDINARY,
    VSET_OPTYPE_X0X2_KEEP,
    IssueUop,
)


def _identity(uop: IssueUop) -> tuple[int, int, int, int]:
    return (uop.rob_idx_flag, uop.rob_idx, uop.rob_idx_is_former, uop.pdest)


def _uop(
    rob_idx: int,
    *,
    fu_type: int = FU_ALU,
    pdest: int | None = None,
    **kwargs,
) -> IssueUop:
    return IssueUop(
        fu_type=fu_type,
        rob_idx=rob_idx,
        pdest=rob_idx if pdest is None else pdest,
        **kwargs,
    )


async def _run_enqueue_case(env, uops, *, slot: int | None = None, dual: bool = False):
    await env.reset()
    start = len(env.history)
    if dual:
        await env.offer_pair(uops[0], uops[1])
    else:
        await env.offer(uops[0], slot=0 if slot is None else slot)
    responses = await env.wait_for_total_dequeues(
        start=start,
        total=len(uops),
        timeout_cycles=20,
    )
    await env.finish(observe_cycles=2)
    return responses


@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_enqueue_single_and_dual(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    u0 = _uop(0x10, pdest=0x40)
    u1 = _uop(0x11, pdest=0x41)

    response0 = (await _run_enqueue_case(env, [u0], slot=0))[0]
    sample_enqueue("enq0")
    sample_enqueue_flush("accepted")
    check_identity_sequence(ut_check, "M-ENQ-SINGLE", [_identity(u0)], [response0])

    response1 = (await _run_enqueue_case(env, [u1], slot=1))[0]
    sample_enqueue("enq1")
    check_identity_sequence(ut_check, "M-ENQ-SINGLE", [_identity(u1)], [response1])

    dual_responses = await _run_enqueue_case(env, [u0, u1], dual=True)
    sample_enqueue("dual")
    check_identity_sequence(
        ut_check,
        "M-ENQ-SINGLE",
        [_identity(u0), _identity(u1)],
        dual_responses,
    )


@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_enqueue_blocked_by_flush(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = _uop(0x7E, pdest=0x7F)
    await env.reset()
    start = len(env.history)
    await env.cycle(
        enq0=uop,
        flush_valid=1,
        flush_level=1,
        flush_rob_flag=uop.rob_idx_flag,
        flush_rob_value=uop.rob_idx,
        flush_rob_is_former=uop.rob_idx_is_former,
    )
    observed = await env.idle_cycles(3)
    sample_enqueue_flush("blocked")
    check_no_activity(ut_check, "M-ENQ-FLUSH", observed)
    ut_check(
        "M-ENQ-FLUSH",
        expected=[],
        actual=env.previous_dequeues(start),
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-ISSUE")
async def test_issue_single_and_multiple_completion(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uops = [_uop(0x20 + index, pdest=0x60 + index) for index in range(4)]
    response = (await _run_enqueue_case(env, [uops[0]]))[0]
    sample_issue_complete("single")
    check_identity_sequence(
        ut_check, "M-ISSUE-COMPLETE", [_identity(uops[0])], [response]
    )

    await env.reset()
    start = len(env.history)
    await env.offer_pair(uops[0], uops[1])
    await env.offer_pair(uops[2], uops[3])
    responses = await env.wait_for_total_dequeues(
        start=start, total=4, timeout_cycles=25
    )
    sample_issue_complete("multiple")
    check_identity_sequence(
        ut_check,
        "M-ISSUE-COMPLETE",
        [_identity(uop) for uop in uops],
        responses,
    )
    await env.finish(observe_cycles=2)
    sample_issue_complete("settled_empty")


@pytest.mark.scenario("S-ISSUE")
async def test_issue_age_order_and_reverse_source_order(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    u0 = _uop(0x30, pdest=0x70)
    u1 = _uop(0x31, pdest=0x71)

    responses = await _run_enqueue_case(env, [u0, u1], dual=True)
    sample_issue_age("dual_same_cycle")
    sample_issue_age("enq0_older")
    check_identity_sequence(
        ut_check,
        "M-ISSUE-AGE",
        [_identity(u0), _identity(u1)],
        responses,
    )

    await env.reset()
    start = len(env.history)
    await env.offer(u1, slot=1)
    await env.offer(u0, slot=0)
    reverse = await env.wait_for_total_dequeues(start=start, total=2, timeout_cycles=20)
    sample_issue_age("enq1_older")
    check_identity_sequence(
        ut_check,
        "M-ISSUE-AGE",
        [_identity(u1), _identity(u0)],
        reverse,
    )
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-SOURCE")
async def test_source_busy_blocks_until_both_sources_ready(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = _uop(
        0x40,
        pdest=0x80,
        src_type_0=1,
        src_type_1=1,
        psrc_0=0x11,
        psrc_1=0x12,
        src_state_0=0,
        src_state_1=0,
    )
    await env.reset()
    start = len(env.history)
    await env.offer(uop)

    blocked = await env.idle_cycles(3)
    sample_source_gate("busy_blocked")
    check_no_activity(ut_check, "M-SOURCE-BLOCK", blocked)

    await env.cycle(wb_wakeup_valid=1, wb_wakeup_rf_wen=1, wb_wakeup_pdest=0x11)
    one_ready = await env.idle_cycles(2)
    check_no_activity(ut_check, "M-SOURCE-BLOCK", one_ready)

    await env.cycle(wb_wakeup_valid=1, wb_wakeup_rf_wen=1, wb_wakeup_pdest=0x12)
    response = (await env.wait_for_total_dequeues(start=start, total=1, timeout_cycles=20))[0]
    sample_source_gate("wake_completed")
    ut_check("M-SOURCE-WAKE", expected=_identity(uop), actual=response.identity)
    await env.finish(observe_cycles=2)


async def _trace_wakeup(env, uop: IssueUop, *, observe_cycles: int = 5):
    await env.reset()
    start = len(env.history)
    await env.offer(uop)
    response = (await env.wait_for_total_dequeues(start=start, total=1, timeout_cycles=20))[0]
    await env.idle_cycles(observe_cycles)
    wakeups = env.previous_wakeups(start)
    return start, response, wakeups


@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_rf_wen_zero_suppresses_route(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = _uop(0x50, pdest=0x90, rf_wen=0)
    _, deq, wakeups = await _trace_wakeup(env, uop, observe_cycles=3)
    actual = [(obs.wakeup_rf_wen, obs.wakeup_pdest) for obs in wakeups]
    sample_wakeup_route("rfWen0")
    ut_check(
        "M-WAKEUP-RFWEN",
        expected={"deq_valid": 1, "wakeup_routes": []},
        actual={"deq_valid": deq.deq_valid, "wakeup_routes": actual},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.parametrize(
    ("fu_type", "dbg_name", "expected_delta", "expected_is0lat", "coverage_bin"),
    [
        (FU_ALU, "alu", 0, 1, "rfWen1_alu_vset"),
        (FU_VSET, "vset", 0, 1, "rfWen1_alu_vset"),
        (FU_BKU, "bku", 2, 0, "rfWen1_bku"),
    ],
)
@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_route_and_latency(
    iq_alu_bku_vset_env,
    iq_alu_bku_vset_check,
    fu_type,
    dbg_name,
    expected_delta,
    expected_is0lat,
    coverage_bin,
):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = _uop(
        0x51 + (fu_type >> 6 & 0x3),
        fu_type=fu_type,
        pdest=0x91 + (fu_type >> 6 & 0x3),
        rf_wen=1,
        fu_op_type=0x15,
        dep0_0=3,
        dep0_1=3,
        dep0_2=3,
    )
    _, deq, wakeups = await _trace_wakeup(env, uop, observe_cycles=5)
    actual_routes = [
        (obs.wakeup_rf_wen, obs.wakeup_pdest, obs.wakeup_is0lat) for obs in wakeups
    ]
    sample_wakeup_route(coverage_bin)
    ut_check(
        "M-WAKEUP-RFWEN",
        expected={"deq_valid": 1, "wakeup_routes": [(1, uop.pdest, expected_is0lat)]},
        actual={"deq_valid": deq.deq_valid, "wakeup_routes": actual_routes},
    )
    if wakeups:
        latency = wakeups[0].cycle - deq.cycle
        actual_is0lat = wakeups[0].wakeup_is0lat
    else:
        latency = None
        actual_is0lat = None
    ut_check(
        "M-WAKEUP-LAT",
        expected={"fu": dbg_name, "delay_cycles": expected_delta, "is0Lat": expected_is0lat},
        actual={"fu": dbg_name, "delay_cycles": latency, "is0Lat": actual_is0lat},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-VSET")
async def test_vset_fields_and_order(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    ordinary = _uop(
        0x60,
        fu_type=FU_VSET,
        pdest=0xA0,
        pdest_vl=0x11,
        fu_op_type=VSET_OPTYPE_ORDINARY,
        vl_wen=1,
        rf_wen=1,
        vtype_vsew=1,
        vtype_vlmul=0,
        vtype_vma=1,
        vtype_vta=0,
        psrc_0=0x21,
        psrc_1=0x22,
        psrc_vl=0x13,
    )
    keep = _uop(
        0x61,
        fu_type=FU_VSET,
        pdest=0xA1,
        pdest_vl=0x12,
        fu_op_type=VSET_OPTYPE_X0X2_KEEP,
        vl_wen=1,
        rf_wen=1,
        vtype_vsew=2,
        vtype_vlmul=1,
        vtype_vma=0,
        vtype_vta=1,
        psrc_0=0x31,
        psrc_1=0x32,
        psrc_vl=0x13,
    )
    alu_control = _uop(0x62, pdest=0xA2, rf_wen=1)

    await env.reset()
    start = len(env.history)
    await env.offer(ordinary)
    await env.offer(keep)
    await env.offer(alu_control)
    responses = await env.wait_for_total_dequeues(start=start, total=3, timeout_cycles=25)

    by_rob = {obs.deq_rob_idx_value: obs for obs in responses}
    sample_vset("ordinary")
    check_vset_fields(
        ut_check,
        ordinary,
        by_rob[ordinary.rob_idx],
        matrix_id="M-VSET-ORDINARY",
    )
    sample_vset("x0x2_keep")
    check_vset_fields(
        ut_check,
        keep,
        by_rob[keep.rob_idx],
        matrix_id="M-VSET-X0X2",
    )
    check_identity_sequence(
        ut_check,
        "M-VSET-X0X2",
        [_identity(ordinary), _identity(keep), _identity(alu_control)],
        responses,
    )
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-BUSY")
async def test_busy_gate_blocks_then_allows(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = _uop(0x70, pdest=0xB0)
    await env.reset()
    start = len(env.history)
    await env.offer(uop)

    blocked = [await env.cycle(busy_table=1) for _ in range(3)]
    sample_busy_gate("blocked")
    check_no_activity(ut_check, "M-BUSY-BLOCK", blocked)

    await env.cycle(busy_table=0)
    responses = await env.wait_for_total_dequeues(start=start, total=1, timeout_cycles=20)
    sample_busy_gate("allowed")
    check_identity_sequence(ut_check, "M-BUSY-ALLOW", [_identity(uop)], responses)
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-BUSY")
async def test_busy_write_and_failure_response(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    bku = _uop(0x71, fu_type=FU_BKU, pdest=0xB1, rf_wen=1)
    await env.reset()
    start = len(env.history)
    await env.offer(bku)
    deq = (await env.wait_for_total_dequeues(start=start, total=1, timeout_cycles=20))[0]
    next_cycle = await env.cycle()
    tail = await env.cycle()
    actual_after_deq = [deq.busy_write, next_cycle.busy_write, tail.busy_write]
    sample_busy_response("deq_write")
    ut_check(
        "M-BUSY-WRITE",
        expected={"after_deq_bku": [2, 1, 0]},
        actual={"after_deq_bku": actual_after_deq},
    )

    await env.reset()
    start = len(env.history)
    await env.offer(bku)
    deq = (await env.wait_for_total_dequeues(start=start, total=1, timeout_cycles=20))[0]
    failure = await env.cycle(og0_failed=1, og0_fu_type=FU_BKU)
    sample_busy_response("og_response")
    ut_check(
        "M-BUSY-WRITE",
        expected={"after_deq_then_og0_fail": [2, 0]},
        actual={"after_deq_then_og0_fail": [deq.busy_write, failure.busy_write]},
    )
    replay = (await env.wait_for_dequeues(1, timeout_cycles=20))[0]
    ut_check(
        "M-BUSY-WRITE",
        expected={"failed_issue_replay": _identity(bku)},
        actual={"failed_issue_replay": replay.identity},
    )
    await env.idle_cycles(3)
    replay_wakeups = env.previous_wakeups(start)
    ut_check(
        "M-BUSY-WRITE",
        expected={"failed_issue_replay_wakeup": [bku.pdest]},
        actual={"failed_issue_replay_wakeup": [obs.wakeup_pdest for obs in replay_wakeups]},
    )
    await env.finish(observe_cycles=2)


async def _run_flush_case(env):
    a = _uop(
        3,
        pdest=0xC3,
        rob_idx_flag=1,
        src_state_0=1,
        src_state_1=1,
        src_state_vl=1,
    )
    b = _uop(
        1,
        pdest=0xC1,
        rob_idx_flag=1,
        psrc_0=0x41,
        src_state_0=0,
        src_state_1=1,
        src_state_vl=1,
    )
    await env.reset()
    start = len(env.history)
    await env.offer_pair(a, b)
    await env.cycle(
        flush_valid=1,
        flush_level=1,
        flush_rob_flag=a.rob_idx_flag,
        flush_rob_value=a.rob_idx,
        flush_rob_is_former=a.rob_idx_is_former,
    )
    await env.idle_cycles(2)
    await env.cycle(wb_wakeup_valid=1, wb_wakeup_rf_wen=1, wb_wakeup_pdest=0x41)
    await env.idle_cycles(4)
    responses = env.previous_dequeues(start)
    wakeups = env.previous_wakeups(start)
    return a, b, responses, wakeups


@pytest.mark.scenario("S-FLUSH")
async def test_flush_removes_target(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    a, _, responses, wakeups = await _run_flush_case(env)
    a_responses = [obs for obs in responses if obs.identity == _identity(a)]
    a_wakeups = [obs for obs in wakeups if obs.wakeup_pdest == a.pdest]
    sample_flush_block("matched_removed")
    ut_check(
        "M-FLUSH-MATCH",
        expected={"target_dequeues": 0, "target_wakeups": 0},
        actual={"target_dequeues": len(a_responses), "target_wakeups": len(a_wakeups)},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-FLUSH")
async def test_flush_preserves_older_entry(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    _, b, responses, _ = await _run_flush_case(env)
    b_responses = [obs for obs in responses if obs.identity == _identity(b)]
    sample_flush_block("unmatched_preserved")
    check_identity_sequence(ut_check, "M-FLUSH-PRESERVE", [_identity(b)], b_responses)
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-CANCEL")
async def test_og0_cancel_blocks_iq_wakeup(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = _uop(0x80, pdest=0xD0, psrc_0=0x51, src_state_0=0)
    await env.reset()
    start = len(env.history)
    await env.offer(uop)
    await env.cycle(
        iq_wakeup0_rf_wen=1,
        iq_wakeup0_pdest=0x51,
        iq_wakeup0_is0lat=1,
        og0_cancel_mask=1 << 0,
    )
    observed = await env.idle_cycles(3)
    sample_cancel("og0")
    check_no_activity(ut_check, "M-CANCEL-OG", observed)
    ut_check("M-CANCEL-OG", expected=[], actual=env.previous_dequeues(start))
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-CANCEL")
async def test_load_cancel_suppresses_dependent_issue(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = _uop(
        0x81,
        pdest=0xD1,
        src_state_0=0,
        src_state_1=1,
        dep0_0=2,
    )
    await env.reset()
    start = len(env.history)
    await env.offer(uop)
    await env.cycle(ld_cancel_mask=1)
    observed = await env.idle_cycles(3)
    sample_cancel("load")
    check_no_activity(ut_check, "M-CANCEL-LOAD", observed)
    ut_check("M-CANCEL-LOAD", expected=[], actual=env.previous_dequeues(start))
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-CANCEL")
async def test_no_cancel_control_completes(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = _uop(0x82, pdest=0xD2)
    await env.reset()
    start = len(env.history)
    await env.offer(uop)
    responses = await env.wait_for_total_dequeues(start=start, total=1, timeout_cycles=20)
    sample_cancel("control")
    check_identity_sequence(ut_check, "M-CANCEL-CONTROL", [_identity(uop)], responses)
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-RESET")
async def test_reset_clears_and_recovers(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    old = _uop(0x90, pdest=0xE0)
    await env.reset()
    start = len(env.history)
    await env.offer(old)
    old_responses = await env.wait_for_total_dequeues(
        start=start, total=1, timeout_cycles=20
    )
    sample_issue_complete("settled_empty")
    post_reset_start = len(env.history)

    reset_window = [
        await env.cycle(reset=1),
        await env.cycle(reset=1),
        await env.cycle(reset=0),
    ]
    for _ in range(4):
        settle = await env.cycle()
        reset_window.append(settle)
        if settle.enq_ready:
            break
    quiet = await env.idle_cycles(2)
    sample_reset_clear("clear_quiet")
    sample_reset_clear("old_not_revived")
    check_no_activity(ut_check, "M-RESET-CLEAR", reset_window + quiet)

    new = _uop(0x91, pdest=0xE1)
    await env.offer(new)
    new_responses = await env.wait_for_dequeues(1, timeout_cycles=20)
    sample_reset_recover("new_completed")
    check_identity_sequence(
        ut_check, "M-RESET-RECOVER", [_identity(new)], new_responses
    )
    ut_check(
        "M-RESET-CLEAR",
        expected={"old_identity_after_reset": 0},
        actual={
            "old_identity_after_reset": len(
                [
                    obs
                    for obs in env.previous_dequeues(post_reset_start)
                    if obs.identity == _identity(old)
                ]
            )
        },
    )
    await env.finish(observe_cycles=2)
