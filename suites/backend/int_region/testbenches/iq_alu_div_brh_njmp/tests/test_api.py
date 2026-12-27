"""Basic public transaction-API validation on the real DUT."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.checker import check_issue_payload, check_issue_routing
from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.transactions import FU_ALU, make_alu


@pytest.mark.api
@pytest.mark.asyncio
@pytest.mark.scenario(
    "SC-ENQ-ADMISSION",
    "SC-PAYLOAD",
    "SC-FU-ROUTING",
    "SC-ISSUE-DEDUP-RETRY",
)
async def test_basic_alu_enqueue_issue_retire(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Exercise one legal request through acceptance, issue, retirement, and tail."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    uop = make_alu(
        rob=0x41,
        fu_op_type=0x123,
        chan=5,
        imm=0xCAFEBABE,
        sel_imm=0x9,
        psrc_0=0x12,
        psrc_1=0x34,
        rf_wen=1,
        pdest=0x56,
        ftq_flag=1,
        ftq_value=0x2A,
        ftq_offset=0x13,
    )

    offered = await env.send(uop)
    ut_check(
        "M-ENQ-ACCEPT",
        expected={"accepted": True, "rob": uop.rob},
        actual={"accepted": offered.accepted, "rob": uop.rob},
    )
    env.coverage.sample_admission("accepted_single")

    observation = await env.receive(uop.rob, ports=(0,), timeout_cycles=8)
    check_issue_routing(ut_check, uop, observation)
    check_issue_payload(ut_check, uop, observation)
    env.coverage.sample_fu_port("alu_0")
    env.coverage.sample_source_case("immediate")
    env.coverage.sample_issue_output("payload_port0")

    # The entry now has one registered issue state; return the legal final
    # success response on the next real edge and verify it does not reappear.
    await env.tick()
    await env.pulse_responses(og1_0_finalSuccess=1)
    tail = await env.finish(observe_cycles=2)
    reissued = [
        (sample.deq(0, "robIdx_value"), sample.deq(1, "robIdx_value"))
        for sample in tail
        if sample.deq_valid(0) or sample.deq_valid(1)
    ]
    ut_check(
        "M-ELIG-RETIRE",
        expected=[],
        actual=reissued,
    )
    env.coverage.sample_issue_case("final_retire")
    env.coverage.sample_lifecycle("response_success")
