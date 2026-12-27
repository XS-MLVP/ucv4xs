"""Basic real-DUT transaction through the public environment API."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_bku_vset.checker import check_deq_payload, check_og1_payload
from suites.backend.int_region.testbenches.iq_alu_bku_vset.coverage import sample_payload
from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import FU_ALU, IssueUop


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD")
async def test_basic_issue_payload(iq_alu_bku_vset_env, iq_alu_bku_vset_check):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    uop = IssueUop(
        fu_type=FU_ALU,
        rob_idx=0x2A,
        pdest=0x44,
        fu_op_type=0x15,
        sel_imm=0x5,
        imm=0x13579BDF,
        src_type_0=1,
        src_type_1=1,
        rf_wen=1,
        vl_wen=1,
        vtype_vma=1,
        vtype_vta=1,
        vtype_vsew=3,
        vtype_vlmul=2,
        psrc_0=0x51,
        psrc_1=0x52,
        psrc_vl=0x13,
        pdest_vl=0x17,
        rob_idx_flag=1,
        rob_idx_is_former=1,
        channel=6,
        dep0_0=1,
        dep0_1=2,
        dep0_2=3,
        dep1_0=3,
        dep1_1=2,
        dep1_2=1,
        use_reg_cache_0=1,
        use_reg_cache_1=1,
        reg_cache_idx_0=0x25,
        reg_cache_idx_1=0x26,
    )

    await env.reset()
    await env.offer(uop)
    response = (await env.wait_for_dequeues(1, timeout_cycles=12))[0]

    check_deq_payload(ut_check, uop, response)
    check_og1_payload(ut_check, uop, response)
    sample_payload("deq_fields")
    sample_payload("og1_fields")

    await env.finish(observe_cycles=2)
