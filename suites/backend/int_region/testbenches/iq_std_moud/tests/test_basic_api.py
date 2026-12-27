"""Basic transaction API tests against the real IssueQueueStdMoud DUT."""

import pytest

from suites.backend.int_region.testbenches.iq_std_moud.coverage import sample_cancel_control
from suites.backend.int_region.testbenches.iq_std_moud.env import record_issue_coverage
from suites.backend.int_region.testbenches.iq_std_moud.transactions import IssueRequest, FU_STU, SRC_TYPE_XP


def _request():
    return IssueRequest(
        uid=0x101,
        port=0,
        fu_type=FU_STU,
        fu_op_type=0x2A5,
        rob_value=0x34,
        rob_flag=1,
        rob_former=0,
        channel=5,
        psrc=0x11,
        src_type=SRC_TYPE_XP,
        src_state=1,
        is_rvc=1,
        reg_cache_idx=0x15,
        sq_first=1,
        sq_second=0,
        sq_value=0x2B,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ENQ0-ACCEPT")
async def test_basic_enq0_to_deq_transaction(iq_std_moud_env, iq_std_moud_check):
    """Send one legal enqueue transaction and compare the first real deq."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    await env.reset()
    request = _request()

    accepted = await env.offer(request)
    assert accepted.accepted_mask == 0b01

    snapshots = await env.collect_deq(expected=1, timeout_cycles=20)
    assert len(snapshots) == 1
    actual = env.deq_fields(snapshots[0])
    expected = {
        "rob_flag": request.rob_flag,
        "rob_value": request.rob_value,
        "rob_former": request.rob_former,
        "channel": request.channel,
        "fu_type": request.fu_type,
        "rc_idx": request.reg_cache_idx,
        "fu_op_type": request.fu_op_type,
        "is_rvc": request.is_rvc,
        "psrc": request.psrc,
        "sq_first": request.sq_first,
        "sq_second": request.sq_second,
        "sq_value": request.sq_value,
        "data_source": 8,
        "rf_bank_0": 0,
        "rf_bank_1": 1,
        "rf_bank_2": 0,
        "rf_bank_3": 0,
        "fp_read": 0,
        "load_dep": (0, 0, 0),
        "lrq_valid": 1,
        "lrq_sq_first": request.sq_first,
        "lrq_sq_second": request.sq_second,
        "lrq_sq_value": request.sq_value,
    }
    actual_view = {key: actual[key] for key in expected}
    ut_check("M-ENQ0", expected=expected, actual=actual_view)
    record_issue_coverage(actual, source_origin=0, order_decision=0)
    sample_cancel_control(False)

    quiet = await env.idle_cycles(3)
    ut_check("M-ENQ0", expected=[], actual=env.depth(quiet))
