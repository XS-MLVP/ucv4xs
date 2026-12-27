"""Environment smoke checks on the real IssueQueueAluMul DUT."""

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_alu_mul.checker import check_response_fields, check_sequence
from suites.backend.int_region.testbenches.iq_alu_mul.model import IssueQueueModel
from suites.backend.int_region.testbenches.iq_alu_mul.transactions import IssueRequest, IssueResponse


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_reset_and_single_offer(iq_alu_mul_env):
    env = iq_alu_mul_env
    async with env:
        snapshot = await env.reset()
        assert snapshot["enqReady"] == 1
        assert snapshot["deq_valid"] == 0

        request = IssueRequest(
            uid=1,
            kind=0,
            fu_op_type=0x2,
            imm=0x12345678,
            psrc_0=1,
            psrc_1=2,
            pdest=0x11,
        )
        accepted, response = await env.submit_and_receive(0, request)
        assert accepted.accepted_on(0)
        assert response.uid == 1
        assert response.rob_value == 1
        assert response.pdest == 0x11
        assert response.fu_type == request.fu_type

        await env.response(final_success=1)
        result = await env.finish(observe_cycles=2)
        assert result["responses_during_tail"] == []


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_validation_rejects_bad_fields():
    with pytest.raises(ValueError, match="kind"):
        IssueRequest(uid=1, kind=2)
    with pytest.raises(ValueError, match="uid"):
        IssueRequest(uid=256)
    with pytest.raises(ValueError, match="src_load_dependency_0"):
        IssueRequest(uid=1, src_load_dependency_0=(0, 0))
    with pytest.raises(TypeError):
        IssueRequest(uid=1, unknown_field=3)


def _response_from_expected(req: IssueRequest) -> IssueResponse:
    fields = IssueQueueModel.expected_issue_fields(req)
    return IssueResponse(
        cycle=7,
        uid=req.uid,
        rob_flag=fields["rob_flag"],
        rob_value=fields["rob_value"],
        rob_is_former=fields["rob_is_former"],
        chanel_idx=fields["chanel_idx"],
        fu_type=fields["fu_type"],
        pdest=fields["pdest"],
        rf_wen=fields["rf_wen"],
        data_source_0=fields["data_source_0"],
        data_source_1=fields["data_source_1"],
        exu_source_0=0,
        exu_source_1=0,
        load_dependency_0=0,
        load_dependency_1=0,
        load_dependency_2=0,
        fu_op_type=fields["fu_op_type"],
        sel_imm=fields["sel_imm"],
        imm=fields["imm"],
        psrc_0=fields["psrc_0"],
        psrc_1=fields["psrc_1"],
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_positive_and_single_field_negative(iq_alu_mul_check):
    ut_check = iq_alu_mul_check
    req = IssueRequest(uid=9, kind=1, imm=0x55AA, pdest=0x23)
    expected = IssueQueueModel.expected_issue_fields(req)
    good = _response_from_expected(req)
    check_response_fields(ut_check, "M-ENQ-PAYLOAD", expected, good)

    bad = IssueResponse(**{**good.__dict__, "pdest": good.pdest ^ 0x1})
    with pytest.raises(ScoreboardMismatch, match="M-ENQ-PAYLOAD"):
        check_response_fields(ut_check, "M-ENQ-PAYLOAD", expected, bad)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_sequence_negative_controls(iq_alu_mul_check):
    ut_check = iq_alu_mul_check
    check_sequence(ut_check, "M-AGE-SELECT", [1, 2], [1, 2])
    for wrong in ([2, 1], [1, 1]):
        with pytest.raises(ScoreboardMismatch, match="M-AGE-SELECT"):
            check_sequence(ut_check, "M-AGE-SELECT", [1, 2], wrong)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_closes_execution_on_exception(iq_alu_mul_env):
    env = iq_alu_mul_env
    with pytest.raises(RuntimeError, match="intentional"):
        async with env:
            await env.reset()
            raise RuntimeError("intentional cleanup control")
    assert env.execution is None
    assert env.backend is None
