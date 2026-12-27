"""Reproducible constrained-random payload and ordering coverage."""
import os

import random

import pytest

from suites.backend.int_region.testbenches.iq_alu_bku_vset.checker import (
    check_deq_payload,
    check_identity_sequence,
    check_no_activity,
    check_og1_payload,
)
from suites.backend.int_region.testbenches.iq_alu_bku_vset.coverage import sample_issue_complete, sample_payload
from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import (
    FU_ALU,
    FU_BKU,
    FU_VSET,
    VSET_OPTYPE_ORDINARY,
    VSET_OPTYPE_X0X2_KEEP,
    IssueUop,
)


@pytest.mark.random
@pytest.mark.scenario("S-ISSUE", "S-PAYLOAD", "S-BUSY")
async def test_random_issue_payload(iq_alu_bku_vset_env, iq_alu_bku_vset_check, request):
    env = iq_alu_bku_vset_env
    ut_check = iq_alu_bku_vset_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)

    fu_types = (FU_ALU, FU_VSET, FU_BKU)
    uops = []
    for index in range(20):
        fu_type = fu_types[index % len(fu_types)]
        if fu_type == FU_VSET:
            fu_op_type = (
                VSET_OPTYPE_ORDINARY
                if index % 2 == 0
                else VSET_OPTYPE_X0X2_KEEP
            )
        else:
            fu_op_type = rng.randrange(0, 1 << 12)
        rob_idx = 0x40 + index
        uops.append(
            IssueUop(
                fu_type=fu_type,
                rob_idx=rob_idx,
                pdest=rng.randrange(0, 256),
                fu_op_type=fu_op_type,
                rf_wen=0,
                vl_wen=rng.randrange(0, 2),
                sel_imm=rng.randrange(0, 16),
                imm=rng.randrange(0, 1 << 32),
                vtype_illegal=rng.randrange(0, 2),
                vtype_vma=rng.randrange(0, 2),
                vtype_vta=rng.randrange(0, 2),
                vtype_vsew=rng.randrange(0, 8),
                vtype_vlmul=rng.randrange(0, 8),
                src_type_0=1,
                src_type_1=index % 2,
                psrc_0=rng.randrange(0, 256),
                psrc_1=rng.randrange(0, 256),
                psrc_vl=rng.randrange(0, 32),
                pdest_vl=rng.randrange(0, 32),
                src_state_0=1,
                src_state_1=1,
                src_state_vl=1,
                dep0_0=rng.randrange(0, 4),
                dep0_1=rng.randrange(0, 4),
                dep0_2=rng.randrange(0, 4),
                dep1_0=rng.randrange(0, 4),
                dep1_1=rng.randrange(0, 4),
                dep1_2=rng.randrange(0, 4),
                rob_idx_flag=rng.randrange(0, 2),
                rob_idx_is_former=rng.randrange(0, 2),
                channel=rng.randrange(0, 8),
                use_reg_cache_0=rng.randrange(0, 2),
                use_reg_cache_1=rng.randrange(0, 2),
                reg_cache_idx_0=rng.randrange(0, 64),
                reg_cache_idx_1=rng.randrange(0, 64),
            )
        )

    await env.reset()
    start = len(env.history)
    fill_observations = []
    for index in range(0, len(uops), 2):
        fill_observations.append(
            await env.offer_pair(
                uops[index],
                uops[index + 1],
                busy_table=0b111,
                timeout_cycles=8,
            )
        )
    check_no_activity(ut_check, "M-BUSY-BLOCK", fill_observations)

    await env.cycle(busy_table=0)
    responses = await env.wait_for_total_dequeues(
        start=start,
        total=len(uops),
        timeout_cycles=60,
    )
    # Chisel arbitrates oldest within each class and prioritizes comp/simp/enq
    # across classes, so mixed-depth stress checks exactly-once identity and payload.
    expected_ids = [
        (uop.rob_idx_flag, uop.rob_idx, uop.rob_idx_is_former, uop.pdest)
        for uop in sorted(uops, key=lambda uop: uop.rob_idx)
    ]
    responses_by_rob = sorted(responses, key=lambda obs: obs.deq_rob_idx_value)
    sample_issue_complete("multiple")
    check_identity_sequence(
        ut_check,
        "M-ISSUE-COMPLETE",
        expected_ids,
        responses_by_rob,
    )

    by_rob = {obs.deq_rob_idx_value: obs for obs in responses}
    for uop in uops:
        response = by_rob[uop.rob_idx]
        sample_payload("deq_fields")
        check_deq_payload(ut_check, uop, response)
        sample_payload("og1_fields")
        check_og1_payload(ut_check, uop, response)

    await env.finish(observe_cycles=2)
