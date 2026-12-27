"""Basic API transaction over the real IssueQueueStaMou DUT."""

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou.transactions import FU_MOU, IssueEntry


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_single_enqueue_dequeue_api(iq_sta_mou_env, iq_sta_mou_check):
    """Send one legal entry, compare its identity, and run a bounded tail."""
    env = iq_sta_mou_env
    ut_check = iq_sta_mou_check
    await env.reset()
    entry = IssueEntry(
        uid=0x21,
        fu_type=FU_MOU,
        src_state=1,
        psrc=0x12,
        pdest=0x22,
        ftq_ptr_value=0x07,
        ftq_offset=0x03,
        fu_op_type=0x123,
        imm=0x12345,
        channel_idx=2,
        sq_idx_value=0x11,
    )

    accepted = await env.offer(entry)
    assert accepted.accepted == (entry.uid,)
    response = accepted if accepted.deq_valid else await env.receive(timeout_cycles=16)
    env.coverage.sample_accept(accepted_count=1, payload_kind=1)
    env.coverage.sample_eligibility(
        source_ready=True,
        fu_supported=True,
        wakeup_match=False,
    )
    actual = {
        "accepted": list(accepted.accepted),
        "dequeued": [response.deq_rob_idx_value],
    }
    expected = {
        "accepted": [entry.uid],
        "dequeued": [entry.uid],
    }
    ut_check("M-ENQ-SINGLE", expected=expected, actual=actual)
    await env.finish(cycles=3)
