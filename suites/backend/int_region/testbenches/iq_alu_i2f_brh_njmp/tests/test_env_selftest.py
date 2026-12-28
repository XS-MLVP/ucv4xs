"""Environment self-checks: real-DUT smoke plus paired comparison controls."""

from copy import deepcopy

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.checker import (
    check_deq_payload,
    check_issue_identity,
    check_valid_counts,
)
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import FU_ALU, IssueRequest


def _controlled_observation(port, request):
    from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.checker import expected_deq_fields, expected_og1_fields

    return {
        "cycle": 1,
        "port": port,
        "rob_idx": request.rob_idx,
        "rob_flag": request.rob_flag,
        "rob_is_former": request.rob_is_former,
        "channel_idx": request.channel_idx,
        "fu_type": request.fu_type,
        "fields": expected_deq_fields(port, request),
        "og1": expected_og1_fields(port, request),
    }


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_real_dut_single_alu_roundtrip(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A real enqueue must be accepted, observed at deq0 and compared field-wise."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    request = IssueRequest(
        rob_idx=0x15,
        rob_flag=1,
        rob_is_former=0,
        channel_idx=5,
        fu_type=FU_ALU,
        fu_op_type=0x123,
        rf_wen=1,
        fp_wen=0,
        pdest=0x21,
        sel_imm=0x3,
        imm=0x0001_2345,
        ftq_ptr_flag=1,
        ftq_ptr_value=0x2A,
        ftq_offset=0x11,
        reg_cache_idx_0=0x12,
        reg_cache_idx_1=0x23,
    )
    accepted = await env.enqueue(0, request, timeout_cycles=20)
    ut_check("M-ENQ-PORT0", expected=True, actual=accepted.accepted(0))
    observations = await env.wait_for_deq(0, count=1, timeout_cycles=20)
    observation = observations[0]
    check_issue_identity(ut_check, "M-ENQ-PAYLOAD-KEEP", request, observation)
    check_deq_payload(
        ut_check,
        "M-OUT-DEQ0",
        "M-OUT-OG1",
        0,
        request,
        observation,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_real_dut_deq1_roundtrip(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check):
    """A real brh transaction must use deq1 and expose the 20-bit OG1 imm."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    request = IssueRequest(
        rob_idx=0x27,
        rob_flag=0,
        rob_is_former=1,
        channel_idx=2,
        fu_type=1 << 2,
        fu_op_type=0x055,
        is_rvc=1,
        pred_taken=1,
        ras_action=0x2,
        sel_imm=0x2,
        imm=0x000F_ABCD,
        ftq_ptr_flag=0,
        ftq_ptr_value=0x31,
        ftq_offset=0x07,
    )
    accepted = await env.enqueue(0, request, timeout_cycles=20)
    ut_check("M-ENQ-SHARED-BOTH", expected=True, actual=accepted.accepted(0))
    observations = await env.wait_for_deq(1, count=1, timeout_cycles=20)
    check_deq_payload(
        ut_check,
        "M-OUT-DEQ1",
        "M-OUT-OG1",
        1,
        request,
        observations[0],
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_checker_positive_and_negative_controls(iq_alu_i2f_brh_njmp_check):
    """Same checker path accepts a compliant observation and rejects one field flip."""
    ut_check = iq_alu_i2f_brh_njmp_check
    request = IssueRequest(
        rob_idx=0x33,
        rob_flag=1,
        channel_idx=4,
        fu_type=FU_ALU,
        fu_op_type=0x111,
        rf_wen=1,
        pdest=0x44,
        imm=0x00AB_CDEF,
        sel_imm=0x5,
        ftq_ptr_flag=1,
        ftq_ptr_value=0x19,
        ftq_offset=0x0D,
        reg_cache_idx_0=0x11,
        reg_cache_idx_1=0x22,
    )
    observation = _controlled_observation(0, request)
    check_deq_payload(
        ut_check,
        "M-OUT-DEQ0",
        "M-OUT-OG1",
        0,
        request,
        observation,
    )

    bad = deepcopy(observation)
    bad["fields"]["robIdx_value"] ^= 0x01
    with pytest.raises(ScoreboardMismatch, match="M-OUT-DEQ0"):
        check_deq_payload(
            ut_check,
            "M-OUT-DEQ0",
            "M-OUT-OG1",
            0,
            request,
            bad,
        )

    bad_og1 = deepcopy(observation)
    bad_og1["og1"]["fuOpType"] ^= 0x001
    with pytest.raises(ScoreboardMismatch, match="M-OUT-OG1"):
        check_deq_payload(
            ut_check,
            "M-OUT-DEQ0",
            "M-OUT-OG1",
            0,
            request,
            bad_og1,
        )

    check_valid_counts(ut_check, "M-VALIDCNT-EMPTY", expected=(0, 0), actual=(0, 0))
    with pytest.raises(ScoreboardMismatch, match="M-VALIDCNT-EMPTY"):
        check_valid_counts(ut_check, "M-VALIDCNT-EMPTY", expected=(0, 0), actual=(1, 0))
