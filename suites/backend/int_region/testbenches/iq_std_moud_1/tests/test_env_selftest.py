"""Environment and checker self-checks; these do not count as DUT scenarios."""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_std_moud_1.checker import (
    check_issue_payload,
    check_issue_sequence,
    check_lrq_wakeup,
)
from suites.backend.int_region.testbenches.iq_std_moud_1.env import CycleEvent, IssueObservation
from suites.backend.int_region.testbenches.iq_std_moud_1.transactions import FU_MOU, FU_STU, MicroOp


def _observation(op: MicroOp, *, rob_idx: int | None = None) -> IssueObservation:
    payload = {}
    payload.update(op.expected_deq_payload(rob_idx=rob_idx))
    payload.update(op.expected_og1_payload())
    payload.update(op.expected_lrq_wakeup())
    event = CycleEvent(cycle=0, inputs={}, pre={}, post=payload)
    return IssueObservation(cycle=0, payload=payload, op=op, event=event)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_payload_checker_positive_and_single_field_negative(iq_std_moud_1_check):
    ut_check = iq_std_moud_1_check
    op = MicroOp(
        rob_idx=0x21,
        rob_flag=1,
        channel=3,
        fu_type=FU_STU,
        fu_op_type=0x123,
        psrc=7,
        reg_cache_idx=0x15,
        is_rvc=1,
        sq_idx_first=1,
        sq_idx_second=0,
        sq_idx=0x2A,
    )
    positive = _observation(op)
    check_issue_payload(ut_check, op, positive)
    check_lrq_wakeup(ut_check, op, positive)

    negative = _observation(op, rob_idx=op.rob_idx ^ 1)
    with pytest.raises(ScoreboardMismatch, match="M-PAYLOAD-DEQ"):
        check_issue_payload(ut_check, op, negative)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_sequence_checker_rejects_duplicate_with_same_count(iq_std_moud_1_check):
    ut_check = iq_std_moud_1_check
    first = MicroOp(rob_idx=0x30, fu_type=FU_STU)
    second = MicroOp(rob_idx=0x31, fu_type=FU_MOU)
    obs_first = _observation(first)
    obs_second = _observation(second)

    check_issue_sequence(ut_check, "M-ORDER-NO-LOSS", [first, second], [obs_first, obs_second])
    with pytest.raises(ScoreboardMismatch, match="M-ORDER-NO-LOSS"):
        check_issue_sequence(ut_check, "M-ORDER-NO-LOSS", [first, second], [obs_first, obs_first])


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_real_dut_single_issue_smoke(iq_std_moud_1_env, iq_std_moud_1_check):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    await env.reset()
    op = MicroOp(
        rob_idx=0x41,
        rob_flag=1,
        channel=2,
        fu_type=FU_STU,
        fu_op_type=0x081,
        psrc=5,
        src_state=1,
        reg_cache_idx=0x19,
        is_rvc=1,
        sq_idx_first=1,
        sq_idx_second=1,
        sq_idx=0x13,
    )
    offered = await env.offer(op)
    assert offered.accepted_0
    issue = await env.wait_for_issue(timeout_cycles=6)
    assert issue is not None
    assert issue.op == op
    check_issue_payload(ut_check, op, issue)
    check_lrq_wakeup(ut_check, op, issue)
