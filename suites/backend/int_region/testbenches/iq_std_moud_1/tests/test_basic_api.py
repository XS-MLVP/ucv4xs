"""Basic public-API transaction against the real IssueQueueStdMoud_1 DUT."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.iq_std_moud_1.checker import check_issue_payload
from suites.backend.int_region.testbenches.iq_std_moud_1.transactions import FU_MOU, FU_STU, MicroOp


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD")
async def test_basic_ready_transaction(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    op = MicroOp(
        rob_idx=0x5A,
        rob_flag=1,
        rob_is_former=0,
        channel=5,
        fu_type=FU_STU,
        fu_op_type=0x081,
        psrc=9,
        src_type=1,
        src_state=1,
        reg_cache_idx=0x27,
        is_rvc=1,
        sq_idx_first=1,
        sq_idx_second=0,
        sq_idx=0x1D,
    )

    offered = await env.send(op)
    assert offered.accepted_0
    issue = await env.receive(timeout_cycles=8)
    assert issue.op == op

    check_issue_payload(ut_check, op, issue)
    env.coverage.sample_payload(
        fu_kind=env.observed_fu_kind(issue),
        rob_flag=issue.rob_flag,
        sqidx_flags=op.sq_idx_first | (op.sq_idx_second << 1),
        lrq_wakeup=issue.lrq_wakeup,
    )
    env.coverage.sample_source(src_ready=1, wakeup_kind=0, cancel_kind=0)
    env.coverage.sample_select(
        deq_valid=1,
        selected_tier=0,
        response_kind=0,
        flush_result=0,
    )

    op_second_flag = MicroOp(
        rob_idx=0x5B,
        rob_flag=0,
        channel=2,
        fu_type=FU_MOU,
        fu_op_type=0x222,
        psrc=10,
        src_type=1,
        src_state=1,
        reg_cache_idx=0x09,
        is_rvc=0,
        sq_idx_first=0,
        sq_idx_second=1,
        sq_idx=0x0E,
    )
    offered_second = await env.send(op_second_flag)
    assert offered_second.accepted_0
    issue_second = await env.receive(timeout_cycles=8)
    assert issue_second.op == op_second_flag
    check_issue_payload(ut_check, op_second_flag, issue_second)
    env.coverage.sample_payload(
        fu_kind=env.observed_fu_kind(issue_second),
        rob_flag=issue_second.rob_flag,
        sqidx_flags=op_second_flag.sq_idx_first | (op_second_flag.sq_idx_second << 1),
        lrq_wakeup=issue_second.lrq_wakeup,
    )

    before = len(env.issues)
    tail = await env.finish(observe_cycles=2)
    assert not any(event.deq_valid for event in tail)
    assert len(env.issues) == before
