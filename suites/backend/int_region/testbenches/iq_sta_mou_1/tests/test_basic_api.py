"""Basic real-DUT transaction API scenario."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou_1.transactions import EnqueueTransaction, ResponseTransaction


@pytest.mark.api
@pytest.mark.scenario("S-ENQ")
async def test_basic_enqueue_deq_retire(iq_sta_mou_1_env, iq_sta_mou_1_check):
    """Accept one Stu request, compare its dequeue, and retire it at s2."""
    env = iq_sta_mou_1_env
    ut_check = iq_sta_mou_1_check
    await env.reset()
    txn = EnqueueTransaction(
        channel=0,
        rob_value=0x21,
        chanel_idx=1,
        ftq_ptr_value=0x0B,
        ftq_offset=0x07,
        fu_op_type=0x2A1,
        sel_imm=0x3,
        imm=0x5C3D,
        psrc_0=0x15,
        psrc_vl=0x0A,
        pdest=0x31,
        ssid=0x19,
        reg_cache_idx=0x05,
        sq_idx_value=0x2B,
    )

    acceptance = await env.enqueue(txn, timeout_cycles=8)
    assert acceptance.transaction == txn

    response = await env.receive_deq(timeout_cycles=8)
    env.check_deq(response.observation, txn)
    actual_identity = (
        response.observation.deq_bits["robIdx_flag"],
        response.observation.deq_bits["robIdx_value"],
        response.observation.deq_bits["robIdx_isFormer"],
        response.observation.deq_bits["chanelIdx"],
        response.observation.deq_bits["ftqIdx_flag"],
        response.observation.deq_bits["ftqIdx_value"],
        response.observation.deq_bits["ftqOffset"],
        response.observation.deq_bits["pdest"],
        response.observation.og1_payload["sqIdx_first_flag"],
        response.observation.og1_payload["sqIdx_second_flag"],
        response.observation.og1_payload["sqIdx_value"],
    )
    ut_check(
        "M-ENQ-ACCEPT-ONE",
        expected={"identity": txn.identity, "payload": txn.expected_og1_payload()},
        actual={"identity": actual_identity, "payload": response.observation.og1_payload},
    )
    env.coverage.sample_checked(
        "enqueue",
        {"accepted_channel": "enq0", "capacity_state": "space"},
    )

    await env.idle(cycles=4)
    await env.send_response(ResponseTransaction(s2_final_success=1))
    await env.idle(cycles=1)
    await env.finish(timeout_cycles=0, observe_cycles=0)
