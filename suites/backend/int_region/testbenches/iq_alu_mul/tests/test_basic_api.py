"""Basic API functional test on the real IssueQueueAluMul DUT."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_mul.checker import check_response_fields
from suites.backend.int_region.testbenches.iq_alu_mul.model import IssueQueueModel
from suites.backend.int_region.testbenches.iq_alu_mul.transactions import IssueRequest


@pytest.mark.api
@pytest.mark.scenario("S-DEQ-PAYLOAD")
async def test_single_mul_issue_payload_and_latency(iq_alu_mul_env, iq_alu_mul_check):
    env = iq_alu_mul_env
    ut_check = iq_alu_mul_check
    async with env:
        for index, (kind, route) in enumerate(
            (kind, route) for kind in (0, 1) for route in (0, 1, 2)
        ):
            await env.reset()
            if route == 0:
                src_type_0, psrc_0 = 1, 0
            elif route == 1:
                src_type_0, psrc_0 = 0, 0
            else:
                src_type_0, psrc_0 = 1, 1

            request = IssueRequest(
                uid=7 + index,
                kind=kind,
                fu_op_type=(0x123 + index) & 0xFFF,
                rf_wen=1,
                sel_imm=(0x5 + index) & 0xF,
                imm=(0xA5A55A5A + index * 0x101) & 0xFFFFFFFF,
                rob_value=(0x37 + index) & 0xFF,
                rob_is_former=0,
                chanel_idx=index & 0x7,
                psrc_0=psrc_0,
                psrc_1=2,
                pdest=(0x42 + index) & 0xFF,
                src_type_0=src_type_0,
                src_type_1=0,
                src_state_0=1,
                src_state_1=1,
            )

            accepted, response = await env.submit_and_receive(0, request)
            expected = IssueQueueModel.expected_issue_fields(request)
            check_response_fields(ut_check, "M-DEQ-PAYLOAD", expected, response)

            metadata = {
                "uid": request.uid,
                "kind": kind,
                "route": route,
                "accepted_cycle": accepted.cycle,
            }
            env.sample_coverage(
                "deq_payload",
                {"kind": kind, "source_route": route},
                metadata=metadata,
            )
            await env.response(final_success=1)
            await env.finish(observe_cycles=1)
