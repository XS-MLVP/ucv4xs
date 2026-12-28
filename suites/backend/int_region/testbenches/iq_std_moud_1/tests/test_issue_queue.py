"""Functional scenarios for IssueQueueStdMoud_1 on the real RTL DUT."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.iq_std_moud_1.checker import (
    check_issue_sequence,
    check_lrq_wakeup,
    check_no_issue,
    issue_identities,
)
from suites.backend.int_region.testbenches.iq_std_moud_1.env import IssueObservation
from suites.backend.int_region.testbenches.iq_std_moud_1.transactions import FU_MOU, FU_STU, MicroOp


def _sqidx_code(op: MicroOp) -> int:
    return op.sq_idx_first | (op.sq_idx_second << 1)


def _sample_issue_coverage(
    env,
    op: MicroOp,
    issue: IssueObservation,
    *,
    tier: int,
    wakeup_kind: int = 0,
    cancel_kind: int = 0,
    response_kind: int = 0,
    flush_result: int = 0,
    src_ready: int = 1,
) -> None:
    env.coverage.sample_payload(
        fu_kind=env.observed_fu_kind(issue),
        rob_flag=issue.rob_flag,
        sqidx_flags=_sqidx_code(op),
        lrq_wakeup=issue.lrq_wakeup,
    )
    env.coverage.sample_source(
        src_ready=src_ready,
        wakeup_kind=wakeup_kind,
        cancel_kind=cancel_kind,
    )
    env.coverage.sample_select(
        deq_valid=1,
        selected_tier=tier,
        response_kind=response_kind,
        flush_result=flush_result,
    )


def _wake_batch_updates(env, ops: list[MicroOp]) -> dict[str, int]:
    return env.wakeup_batch_overrides(ops)


async def _fill_busy(env, count: int, *, start_rob: int = 0x40) -> list[MicroOp]:
    ops = [
        MicroOp(
            rob_idx=start_rob + i,
            rob_flag=1,
            rob_is_former=1,
            channel=7,
            fu_type=FU_STU if i % 2 == 0 else FU_MOU,
            fu_op_type=0xFFF,
            psrc=(0x20 + 13 * i) & 0xFF,
            src_type=1,
            src_state=0,
            load_dep_0=3,
            load_dep_1=3,
            load_dep_2=3,
            use_reg_cache=1,
            reg_cache_idx=0x3F,
            is_rvc=1,
            sq_idx_first=1,
            sq_idx_second=1,
            sq_idx=0x3F,
        )
        for i in range(count)
    ]
    for index in range(0, count, 2):
        pair = ops[index : index + 2]
        result = await env.send(pair[0], pair[1] if len(pair) == 2 else None)
        assert result.accepted_0
        if len(pair) == 2:
            assert result.accepted_1
    return ops


@pytest.mark.scenario("S-RESET")
async def test_reset_quiescence_and_recovery(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    events = await env.reset()
    reset_events = [event for event in events if event.inputs.get("reset")]
    stable_reset = reset_events[-1]
    actual_quiescent = {
        "deq_valid": stable_reset.deq_valid,
        "lrq_valid": stable_reset.lrq_valid,
    }
    ut_check(
        "M-RESET-QUIESCE",
        expected={"deq_valid": 0, "lrq_valid": 0},
        actual=actual_quiescent,
    )

    op = MicroOp(rob_idx=0x11, psrc=3, src_state=1, fu_type=FU_STU)
    offered = await env.send(op)
    assert offered.accepted_0
    issue = await env.receive(timeout_cycles=8)
    check_issue_sequence(ut_check, "M-RESET-RECOVER", [op], [issue])
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-ENQ-ACCEPT")
async def test_enqueue_accept_and_reject_controls(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    before_sweep = len(env.issues)
    await env.sweep_enq_payload_inputs()
    await env.collect_issues(2)
    assert len(env.issues) == before_sweep

    single = MicroOp(rob_idx=0x20, psrc=2, src_state=1, fu_type=FU_STU)
    single_result = await env.send(single)
    assert single_result.accepted_0 and not single_result.accepted_1
    single_issue = await env.receive(timeout_cycles=8)
    assert single_issue.op == single

    dual_0 = MicroOp(rob_idx=0x21, psrc=3, src_state=1, fu_type=FU_STU)
    dual_1 = MicroOp(rob_idx=0x22, psrc=4, src_state=1, fu_type=FU_MOU)
    dual_result = await env.send(dual_0, dual_1)
    ut_check(
        "M-ENQ-DUAL",
        expected=[True, True],
        actual=[dual_result.accepted_0, dual_result.accepted_1],
    )
    dual_issues = await env.collect_issues(3)
    assert len(dual_issues) >= 2
    check_issue_sequence(ut_check, "M-ENQ-DUAL", [dual_0, dual_1], dual_issues[:2])

    rejected_flush = MicroOp(rob_idx=0x23, psrc=5, src_state=1)
    flush_result = await env.send(rejected_flush, flush=True)
    assert not flush_result.accepted_0

    await env.reset()
    busy = await _fill_busy(env, 16, start_rob=0x80)
    assert len(busy) == 16
    assert env.last_event.enq_ready == 0
    rejected_not_ready = MicroOp(rob_idx=0x91, psrc=17, src_state=1)
    not_ready_result = await env.send(rejected_not_ready)
    ut_check(
        "M-ENQ-FLUSH-REJECT",
        expected={"flush_accept": 0, "not_ready_accept": 0},
        actual={
            "flush_accept": int(flush_result.accepted_0),
            "not_ready_accept": int(not_ready_result.accepted_0),
        },
    )
    assert not any(obs.op == rejected_flush for obs in env.issues)
    assert not any(obs.op == rejected_not_ready for obs in env.issues)


@pytest.mark.scenario("S-CAPACITY")
async def test_capacity_backpressure_and_recovery(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    ops = await _fill_busy(env, 16, start_rob=0x50)
    ready_after_full = env.last_event.enq_ready
    extra = MicroOp(rob_idx=0x99, psrc=17, src_state=1)
    extra_result = await env.send(extra)
    ut_check(
        "M-CAP-FULL",
        expected={"accepted": 16, "ready_after_full": 0, "extra_accepted": 0},
        actual={
            "accepted": len(env.accepted),
            "ready_after_full": ready_after_full,
            "extra_accepted": int(extra_result.accepted_0),
        },
    )

    await env.flush_entry(ops[-1])
    await env.flush_entry(ops[-2])
    for _ in range(8):
        await env.idle(1)
        if env.last_event.enq_ready:
            break
    ready_recovered = env.last_event.enq_ready
    replacement = MicroOp(rob_idx=0x9A, psrc=18, src_state=1, fu_type=FU_MOU)
    replacement_accepted = 0
    replacement_issued = 0
    if ready_recovered:
        replacement_result = await env.send(replacement)
        replacement_accepted = int(replacement_result.accepted_0)
        if replacement_accepted:
            replacement_issue = await env.receive(timeout_cycles=8)
            replacement_issued = int(replacement_issue.op == replacement)

    remaining = ops[:-2]
    before_wake = len(env.issues)
    await env.step(cycles=1, **_wake_batch_updates(env, remaining[:10]))
    await env.collect_issues(12)
    await env.step(cycles=1, **_wake_batch_updates(env, remaining[10:]))
    await env.collect_issues(7)
    observed = issue_identities(env.issues[before_wake:])
    expected = [op.identity for op in remaining]
    ut_check(
        "M-CAP-RECOVER",
        expected={
            "ready_recovered": 1,
            "replacement_accepted": 1,
            "replacement_issued": 1,
            "remaining_count": 14,
            "unique_remaining": 14,
        },
        actual={
            "ready_recovered": int(ready_recovered),
            "replacement_accepted": replacement_accepted,
            "replacement_issued": replacement_issued,
            "remaining_count": len(observed),
            "unique_remaining": len(set(observed) & set(expected)),
        },
    )


@pytest.mark.scenario("S-SOURCE-GATE")
async def test_source_gate_and_release(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    op = MicroOp(rob_idx=0x31, psrc=7, src_state=0, fu_type=FU_STU)
    offered = await env.send(op)
    assert offered.accepted_0
    quiet = await env.collect_issues(4)
    check_no_issue(ut_check, "M-SOURCE-BLOCK", quiet)
    env.coverage.sample_source(src_ready=0, wakeup_kind=0, cancel_kind=0)

    await env.wakeup_wb(op.psrc)
    issue = await env.receive(timeout_cycles=8)
    check_issue_sequence(ut_check, "M-SOURCE-RELEASE", [op], [issue])
    _sample_issue_coverage(env, op, issue, tier=0, wakeup_kind=1, src_ready=1)
    await env.finish(observe_cycles=2)


@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_negative_and_positive_controls(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    op_wb = MicroOp(rob_idx=0x32, psrc=9, src_state=0, fu_type=FU_STU)
    offered = await env.send(op_wb)
    assert offered.accepted_0

    before_negative = len(env.issues)
    await env.wakeup_wb(op_wb.psrc, rf_wen=0)
    await env.wakeup_wb(op_wb.psrc + 1, rf_wen=1)
    await env.collect_issues(4)
    negative_issues = env.issues[before_negative:]
    check_no_issue(ut_check, "M-WAKEUP-NEG", negative_issues)
    env.coverage.sample_source(src_ready=0, wakeup_kind=0, cancel_kind=0)

    await env.wakeup_wb(op_wb.psrc, rf_wen=1)
    issue_wb = await env.receive(timeout_cycles=8)
    assert issue_wb.op == op_wb
    _sample_issue_coverage(env, op_wb, issue_wb, tier=0, wakeup_kind=1)

    op_iq = MicroOp(rob_idx=0x33, psrc=10, src_state=0, fu_type=FU_MOU)
    offered_iq = await env.send(op_iq)
    assert offered_iq.accepted_0
    before_iq = len(env.issues)
    await env.wakeup_iq(0, op_iq.psrc, rf_wen=1)
    if len(env.issues) > before_iq:
        issue_iq = env.issues[-1]
    else:
        issue_iq = await env.receive(timeout_cycles=8)
    assert issue_iq.op == op_iq
    _sample_issue_coverage(env, op_iq, issue_iq, tier=0, wakeup_kind=2)

    op_delayed = MicroOp(
        rob_idx=0x34,
        psrc=11,
        src_state=0,
        fu_type=FU_STU,
        use_reg_cache=1,
        reg_cache_idx=5,
    )
    offered_delayed = await env.send(op_delayed)
    assert offered_delayed.accepted_0
    before_delayed = len(env.issues)
    await env.wakeup_iq_delayed(
        0,
        op_delayed.psrc,
        rf_wen=1,
        rc_dest=op_delayed.reg_cache_idx,
    )
    if len(env.issues) > before_delayed:
        issue_delayed = env.issues[-1]
    else:
        issue_delayed = await env.receive(timeout_cycles=8)
    assert issue_delayed.op == op_delayed
    _sample_issue_coverage(env, op_delayed, issue_delayed, tier=0, wakeup_kind=2)
    ut_check(
        "M-WAKEUP-POS",
        expected=[op_wb.identity, op_iq.identity, op_delayed.identity],
        actual=issue_identities([issue_wb, issue_iq, issue_delayed]),
    )


@pytest.mark.scenario("S-WAKEUP")
async def test_control_input_toggle_sweep(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    before = len(env.issues)
    await env.sweep_control_inputs()
    await env.collect_issues(2)
    check_no_issue(ut_check, "M-WAKEUP-NEG", env.issues[before:])


@pytest.mark.scenario("S-ORDER")
async def test_tier_and_age_order(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    ops = await _fill_busy(env, 16, start_rob=0x60)
    # First 12 fill comp, next 2 fill simp, final 2 remain in enq.
    selected = [ops[4], ops[5], ops[12], ops[14], ops[15]]
    all_start = len(env.issues)
    await env.step(cycles=1, **_wake_batch_updates(env, selected))
    await env.collect_issues(6)
    ordered_issues = env.issues[all_start:]
    check_issue_sequence(
        ut_check,
        "M-ORDER-PRIORITY",
        selected,
        ordered_issues[:5],
    )
    for issue, tier in zip(ordered_issues[:5], [2, 2, 1, 0, 0]):
        if issue.op is not None:
            _sample_issue_coverage(
                env,
                issue.op,
                issue,
                tier=tier,
                wakeup_kind=2,
            )

    remaining = [op for op in ops if op not in selected]
    await env.step(cycles=1, **_wake_batch_updates(env, remaining[:10]))
    await env.collect_issues(12)
    await env.step(cycles=1, **_wake_batch_updates(env, remaining[10:]))
    await env.collect_issues(3)
    all_observed = issue_identities(env.issues[all_start:])
    expected = [op.identity for op in ops]
    ut_check(
        "M-ORDER-NO-LOSS",
        expected={"count": 16, "unique": 16},
        actual={
            "count": len(all_observed),
            "unique": len(set(all_observed) & set(expected)),
        },
    )


@pytest.mark.scenario("S-ISSUE-ONCE")
async def test_issue_once_and_final_clear(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    op = MicroOp(rob_idx=0x34, psrc=11, src_state=1, fu_type=FU_STU)
    offered = await env.send(op)
    assert offered.accepted_0
    issue = await env.receive(timeout_cycles=8)
    assert issue.op == op

    quiet = await env.collect_issues(4)
    check_no_issue(ut_check, "M-ISSUE-NO-DUP", quiet)
    _sample_issue_coverage(env, op, issue, tier=0, response_kind=0)

    await env.respond(final_success=1)
    tail = await env.collect_issues(2)
    check_no_issue(ut_check, "M-ISSUE-FINAL-CLEAR", tail)


@pytest.mark.scenario("S-RESPONSE-RETRY")
async def test_response_retry_and_final_success(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    op = MicroOp(rob_idx=0x35, psrc=12, src_state=1, fu_type=FU_STU)
    offered = await env.send(op)
    assert offered.accepted_0
    initial = await env.receive(timeout_cycles=8)
    assert initial.op == op

    await env.respond(og0_failed=1)
    env.coverage.sample_select_response(1)
    retry_og0 = await env.receive(timeout_cycles=8)
    assert retry_og0.op == op
    ut_check(
        "M-RESP-OG0",
        expected=[op.identity, op.identity],
        actual=issue_identities([initial, retry_og0]),
    )

    await env.idle(2)
    await env.respond(s0_failed=1)
    env.coverage.sample_select_response(2)
    retry_s0 = await env.receive(timeout_cycles=8)
    assert retry_s0.op == op
    ut_check(
        "M-RESP-S0",
        expected=[op.identity, op.identity],
        actual=issue_identities([retry_og0, retry_s0]),
    )

    await env.idle(3)
    await env.respond(s1_failed=1)
    env.coverage.sample_select_response(3)
    retry_s1 = await env.receive(timeout_cycles=8)
    assert retry_s1.op == op
    ut_check(
        "M-RESP-S1",
        expected=[op.identity, op.identity],
        actual=issue_identities([retry_s0, retry_s1]),
    )

    await env.idle(3)
    await env.respond(final_success=1)
    env.coverage.sample_select_response(4)
    final_tail = await env.collect_issues(2)
    check_no_issue(ut_check, "M-RESP-FINAL", final_tail)
    _sample_issue_coverage(
        env,
        op,
        retry_s1,
        tier=0,
        response_kind=0,
    )


@pytest.mark.scenario("S-FLUSH-MATCH")
async def test_flush_exact_match_and_remove(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    hit = MicroOp(
        rob_idx=0x36,
        rob_flag=1,
        rob_is_former=0,
        psrc=13,
        src_state=0,
        fu_type=FU_STU,
    )
    offered = await env.send(hit)
    assert offered.accepted_0
    await env.flush_entry(hit, level=1)
    env.coverage.sample_select_flush(1)
    before_wake = len(env.issues)
    await env.wakeup_wb(hit.psrc)
    await env.collect_issues(3)
    quiet = env.issues[before_wake:]
    check_no_issue(ut_check, "M-FLUSH-NO-ISSUE", quiet)

    replacement = MicroOp(rob_idx=0x37, psrc=14, src_state=1, fu_type=FU_MOU)
    offered_new = await env.send(replacement)
    assert offered_new.accepted_0
    issue = await env.receive(timeout_cycles=8)
    assert issue.op == replacement
    ut_check(
        "M-FLUSH-REMOVE",
        expected={"hit_issued": 0, "new_issued": 1},
        actual={
            "hit_issued": int(any(obs.op == hit for obs in env.issues)),
            "new_issued": int(issue.op == replacement),
        },
    )
    _sample_issue_coverage(env, replacement, issue, tier=0, flush_result=0)


@pytest.mark.scenario("S-CANCEL-LOAD")
async def test_load_cancel_hold_and_recover(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    op = MicroOp(
        rob_idx=0x38,
        psrc=15,
        src_state=0,
        load_dep_0=1,
        fu_type=FU_STU,
    )
    offered = await env.send(op)
    assert offered.accepted_0
    before_cancel = len(env.issues)
    await env.cancel_load(0)
    await env.collect_issues(3)
    quiet = env.issues[before_cancel:]
    check_no_issue(ut_check, "M-CANCEL-HOLD", quiet)
    env.coverage.sample_source(src_ready=0, wakeup_kind=0, cancel_kind=1)

    await env.wakeup_wb(op.psrc)
    issue = await env.receive(timeout_cycles=8)
    assert issue.op == op
    ut_check(
        "M-CANCEL-RECOVER",
        expected=[op.identity],
        actual=issue_identities([issue]),
    )
    _sample_issue_coverage(
        env,
        op,
        issue,
        tier=0,
        wakeup_kind=1,
        cancel_kind=1,
    )


@pytest.mark.scenario("S-LRQ-WAKEUP")
async def test_lrq_wakeup_alignment(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    idle = await env.idle(1)
    assert idle[0].lrq_valid == 0
    env.coverage.sample_lrq_idle()
    env.coverage.sample_select_idle()

    op = MicroOp(
        rob_idx=0x39,
        psrc=16,
        src_state=1,
        fu_type=FU_STU,
        sq_idx_first=1,
        sq_idx_second=1,
        sq_idx=0x2B,
    )
    offered = await env.send(op)
    assert offered.accepted_0
    issue = await env.receive(timeout_cycles=8)
    assert issue.op == op
    check_lrq_wakeup(ut_check, op, issue)
    _sample_issue_coverage(env, op, issue, tier=0)
    await env.finish(observe_cycles=2)
