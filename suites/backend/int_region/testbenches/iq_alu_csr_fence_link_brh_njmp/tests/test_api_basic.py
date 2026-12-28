"""Basic real-DUT API functional scenario."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.transactions import EnqTransaction


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("Q-DEQ-PAYLOAD")
async def test_basic_alu_enqueue_dequeue_payload(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check):
    """Run one ALU entry through offer, dequeue, payload compare, and response."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    transaction = EnqTransaction(
        uid=1,
        fu_type=1 << 6,
        rob_value=0x12,
        ftq_value=3,
        ftq_offset=5,
        fu_op_type=0x2A,
        imm=0x12345678,
        sel_imm=7,
        pdest=0x11,
        rf_wen=True,
        psrc_0=0x21,
        psrc_1=0x22,
        rob_flag=True,
        channel_idx=2,
        is_rvc=True,
    )
    expected = {
        "fu_type": 1 << 6,
        "rob_flag": 1,
        "rob_value": 0x12,
        "rob_is_former": 0,
        "channel": 2,
        "rf_wen": 1,
        "pdest": 0x11,
        "ftq_flag": 0,
        "ftq_value": 3,
        "ftq_offset": 5,
        "data_source_0": 4,
        "data_source_1": 4,
        "exu_source_0": 0,
        "exu_source_1": 0,
        "load_dependency_0": 0,
        "load_dependency_1": 0,
        "load_dependency_2": 0,
        "is_rvc": 1,
        "fu_op_type": 0x2A,
        "sel_imm": 7,
        "imm": 0x12345678,
        "psrc_0": 0x21,
        "psrc_1": 0x22,
    }

    async with env:
        await env.reset()
        acceptance = await env.offer(transaction, lane=0, timeout_cycles=8)
        assert acceptance.accepted
        assert acceptance.uid == transaction.uid
        env.coverage.sample_enqueue(
            accepted_lane=1,
            flush_blocked=0,
            capacity_ready=int(acceptance.accepted),
        )

        response = await env.receive(port=0, timeout_cycles=20)
        actual = response.payload()
        env.coverage.sample_issue(
            eligible_port=0,
            mutex_ok=1,
            payload_port=0,
        )
        ut_check("M-PAYLOAD-0", expected=expected, actual=actual)

        await env.idle(1)
        await env.drive_response(port=0, final_success=True)
        tail = await env.finish(observe_cycles=2)
        assert all(snap.deq_valid(0) == 0 for snap in tail)
