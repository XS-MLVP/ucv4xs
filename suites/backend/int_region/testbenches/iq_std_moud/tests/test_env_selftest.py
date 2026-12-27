"""Positive and negative controls for the IssueQueueStdMoud environment."""

from types import SimpleNamespace

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_std_moud.transactions import IssueRequest


def _check_identity_pair(ut_check, expected, actual):
    actual_view = [(item.uid, item.rob_value) for item in actual]
    ut_check("M-ENQ0", expected=expected, actual=actual_view)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_compare_rejection_is_a_targeted_mismatch(iq_std_moud_check):
    """A swapped identity with an unchanged count must fail at ut_check."""
    ut_check = iq_std_moud_check
    expected = [(1, 0x11), (2, 0x22)]
    good = [SimpleNamespace(uid=1, rob_value=0x11), SimpleNamespace(uid=2, rob_value=0x22)]
    bad = [SimpleNamespace(uid=2, rob_value=0x22), SimpleNamespace(uid=1, rob_value=0x11)]
    _check_identity_pair(ut_check, expected, good)
    with pytest.raises(ScoreboardMismatch, match="M-ENQ0"):
        _check_identity_pair(ut_check, expected, bad)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_real_dut_reset_enqueue_and_deq_snapshot(iq_std_moud_env, iq_std_moud_check):
    """Drive one legal request, sample its real emission, and reject a wrong identity."""
    env = iq_std_moud_env
    ut_check = iq_std_moud_check
    release = await env.reset()
    assert env.ready == 1
    assert env.outputs is not None
    assert release is not None

    request = IssueRequest(
        uid=7,
        port=0,
        fu_type=1 << 17,
        fu_op_type=0x2A5,
        rob_value=0x34,
        rob_flag=1,
        rob_former=0,
        channel=5,
        psrc=0x11,
        src_type=1,
        src_state=1,
        is_rvc=1,
        reg_cache_idx=0x15,
        sq_first=1,
        sq_second=0,
        sq_value=0x2B,
    )
    accepted = await env.offer(request)
    assert accepted.accepted_mask == 0b01
    snapshots = await env.collect_deq(expected=1, timeout_cycles=16)
    assert len(snapshots) == 1
    fields = env.deq_fields(snapshots[0])

    expected = {
        "rob_flag": request.rob_flag,
        "rob_value": request.rob_value,
        "fu_type": request.fu_type,
        "fu_op_type": request.fu_op_type,
        "channel": request.channel,
        "psrc": request.psrc,
        "sq_value": request.sq_value,
        "lrq_valid": 1,
    }
    actual = {key: fields[key] for key in expected}
    ut_check("M-ENQ0", expected=expected, actual=actual)

    wrong = dict(expected)
    wrong["rob_value"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="M-ENQ0"):
        ut_check("M-ENQ0", expected=wrong, actual=actual)
