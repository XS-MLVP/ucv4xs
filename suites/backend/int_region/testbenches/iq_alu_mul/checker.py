"""Independent comparisons for IssueQueueAluMul."""

from suites.backend.int_region.testbenches.iq_alu_mul.transactions import IssueResponse


def observed_response_fields(response: IssueResponse) -> dict:
    """Project the compared issue response fields without dropping identity."""
    return {
        "rob_flag": response.rob_flag,
        "rob_value": response.rob_value,
        "rob_is_former": response.rob_is_former,
        "chanel_idx": response.chanel_idx,
        "fu_type": response.fu_type,
        "pdest": response.pdest,
        "rf_wen": response.rf_wen,
        "data_source_0": response.data_source_0,
        "data_source_1": response.data_source_1,
        "fu_op_type": response.fu_op_type,
        "sel_imm": response.sel_imm,
        "imm": response.imm,
        "psrc_0": response.psrc_0,
        "psrc_1": response.psrc_1,
    }


def check_response_fields(ut_check, matrix_id: str, expected: dict, response: IssueResponse):
    """Compare one observed issue response against the independent model."""
    ut_check(matrix_id, expected=expected, actual=observed_response_fields(response))


def check_sequence(ut_check, matrix_id: str, expected: list, actual: list):
    """Compare an identity or event sequence with one stable matrix id."""
    ut_check(matrix_id, expected=expected, actual=actual)
