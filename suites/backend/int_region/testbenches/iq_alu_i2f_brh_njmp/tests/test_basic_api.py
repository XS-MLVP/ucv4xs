"""Basic real-DUT transaction API test for IssueQueueAluI2fBrhNjmp."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.checker import expected_deq_fields, expected_og1_fields
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import FU_ALU, IssueRequest


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE-PORTS")
@pytest.mark.asyncio
async def test_basic_api_single_alu_transaction(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Accept one ALU request, check the first deq beat, complete it and settle."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    request = IssueRequest(
        rob_idx=0x41,
        rob_flag=0,
        rob_is_former=0,
        channel_idx=6,
        fu_type=FU_ALU,
        fu_op_type=0x0A5,
        rf_wen=1,
        fp_wen=0,
        pdest=0x5A,
        sel_imm=0x1,
        imm=0x1234_5678,
        ftq_ptr_flag=0,
        ftq_ptr_value=0x21,
        ftq_offset=0x09,
        reg_cache_idx_0=0x07,
        reg_cache_idx_1=0x08,
    )

    accepted, response = await env.offer_and_receive(
        request, enq_port=0, timeout_cycles=20
    )
    ut_check("M-ENQ-PORT0", expected=True, actual=accepted.accepted(0))

    expected_deq = expected_deq_fields(0, request)
    expected_og1 = expected_og1_fields(0, request)
    actual = {
        "deq": {
            key: int(response["fields"].get(key, -1)) for key in expected_deq
        },
        "og1": {
            key: int(response["og1"].get(key, -1)) for key in expected_og1
        },
    }
    ut_check(
        "M-ENQ-PAYLOAD-KEEP",
        expected={"deq": expected_deq, "og1": expected_og1},
        actual=actual,
    )

    # Complete the issued entry after the legal issueTimer window, then check
    # no duplicate dequeue beat appears and no obligation remains.
    await env.idle(2)
    await env.pulse_og1_final_success(0)
    await env.idle(2)
    env.finish(expected_outstanding=0)
    ut_check("M-ENQ-PORT0", expected=1, actual=len(env.deq_log[0]))


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE-PORTS")
@pytest.mark.asyncio
async def test_basic_api_enq1_brh_transaction(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """Accept one BRH request on enq1 and observe it on deq1."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    request = IssueRequest(
        rob_idx=0x4B,
        rob_flag=0,
        rob_is_former=1,
        channel_idx=3,
        fu_type=1 << 2,
        fu_op_type=0x06A,
        is_rvc=1,
        pred_taken=1,
        ras_action=1,
        sel_imm=2,
        imm=0x000A_BCDE,
        ftq_ptr_flag=1,
        ftq_ptr_value=0x12,
        ftq_offset=0x0A,
        reg_cache_idx_0=0x03,
        reg_cache_idx_1=0x04,
    )

    accepted, response = await env.offer_and_receive(
        request, enq_port=1, timeout_cycles=20
    )
    ut_check("M-ENQ-PORT1", expected=True, actual=accepted.accepted(1))

    expected_deq = expected_deq_fields(1, request)
    expected_og1 = expected_og1_fields(1, request)
    actual = {
        "deq": {
            key: int(response["fields"].get(key, -1)) for key in expected_deq
        },
        "og1": {
            key: int(response["og1"].get(key, -1)) for key in expected_og1
        },
    }
    ut_check(
        "M-ENQ-PAYLOAD-KEEP",
        expected={"deq": expected_deq, "og1": expected_og1},
        actual=actual,
    )

    await env.idle(2)
    await env.pulse_og1_final_success(1)
    await env.idle(2)
    env.finish(expected_outstanding=0)
    ut_check("M-ENQ-PORT1", expected=1, actual=len(env.deq_log[1]))
