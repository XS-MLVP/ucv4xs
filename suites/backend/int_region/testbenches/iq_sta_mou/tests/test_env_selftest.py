"""Environment and comparison controls; these are not DUT functional credit."""

from types import SimpleNamespace

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_sta_mou.transactions import IssueEntry


@pytest.mark.selftest
def test_identity_comparison_rejects_reorder(iq_sta_mou_check):
    """The same identity comparison accepts correct data and rejects a swap."""
    ut_check = iq_sta_mou_check
    expected = {
        "identity": ["uid-1", "uid-2"],
        "payload": [0x11, 0x22],
    }
    actual = {
        "identity": ["uid-1", "uid-2"],
        "payload": [0x11, 0x22],
    }
    ut_check("M-PAYLOAD", expected=expected, actual=actual)

    swapped = {
        "identity": ["uid-2", "uid-1"],
        "payload": [0x22, 0x11],
    }
    with pytest.raises(ScoreboardMismatch, match="M-PAYLOAD"):
        ut_check("M-PAYLOAD", expected=expected, actual=swapped)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_real_dut_env_known_answer(iq_sta_mou_env, iq_sta_mou_check):
    """Exercise reset, one accepted request, real dequeue, and bounded tail."""
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    reset_views = await env.reset()
    reset_high = reset_views[:2]
    assert all(
        view.ready == 0 and view.deq_valid == 0 and view.valid_cnt == 0
        for view in reset_high
    )
    assert reset_views[-1].ready == 1

    entry = IssueEntry(
        uid=0x31,
        fu_type=1 << 18,
        src_state=1,
        psrc=0x12,
        pdest=0x13,
        rf_wen=1,
        ftq_ptr_value=0x15,
        ftq_offset=0x0A,
        fu_op_type=0x2A5,
        imm=0x13579BDF,
        channel_idx=5,
        reg_cache_idx=0x2C,
        sq_idx_value=0x17,
        src_load_dep_0=0,
    )
    accepted = await env.offer(entry)
    assert entry.uid in accepted.accepted

    responses = []
    for _ in range(12):
        view = await env.step()
        if view.deq_valid:
            responses.append(view)
    assert len(responses) == 1

    expected = entry.expected_dequeue()
    actual = {
        key: responses[0].output[key]
        for key in expected
    }
    ut_check("M-PAYLOAD", expected=expected, actual=actual)
    assert responses[0].lrq_valid in (0, 1)
    await env.finish(cycles=2)
