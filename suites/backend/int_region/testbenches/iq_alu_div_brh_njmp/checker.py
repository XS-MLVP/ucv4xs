"""Comparison helpers using the real sampled DUT payload."""

from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.model import expected_payload, expected_port
from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.transactions import FU_ALU, FU_BRH, FU_DIV, FU_NJMP

ROUTING_MATRIX = {
    FU_ALU: "M-FU-ALU",
    FU_DIV: "M-FU-DIV",
    FU_BRH: "M-FU-BRH",
    FU_NJMP: "M-FU-NJMP",
}


def observed_issue_payload(observation, port):
    """Decode public deqDelay/deqOg1 fields without consulting DUT internals."""
    sample = observation.sample
    deq = sample.deq_0 if port == 0 else sample.deq_1
    og1 = sample.og1_0 if port == 0 else sample.og1_1
    observed = {
        "rob": deq["robIdx_value"].as_int(),
        "fu_type": deq["fuType"].as_int(),
        "chanelIdx": deq["chanelIdx"].as_int(),
        "fuOpType": og1["fuOpType"].as_int(),
        "selImm": og1["selImm"].as_int(),
        "psrc_0": og1["psrc_0"].as_int(),
        "psrc_1": og1["psrc_1"].as_int(),
    }
    if port == 0:
        observed.update(
            {
                "imm": og1["imm"].as_int(),
                "rfWen": deq["rfWen"].as_int(),
                "pdest": deq["pdest"].as_int(),
            }
        )
    else:
        observed.update(
            {
                "imm": og1["imm"].as_int(),
                "isRVC": og1["isRVC"].as_int(),
                "predTaken": og1["predTaken"].as_int(),
                "rasAction": og1["rasAction"].as_int(),
                "ftqIdx_flag": deq["ftqIdx_flag"].as_int(),
                "ftqIdx_value": deq["ftqIdx_value"].as_int(),
                "ftqOffset": deq["ftqOffset"].as_int(),
            }
        )
    return observed


def check_issue_routing(ut_check, uop, observation):
    """Check port routing and the complete observable payload for this issue."""
    expected_port_value = expected_port(uop.fu_type)
    actual_port_value = observation.port
    ut_check(
        ROUTING_MATRIX[uop.fu_type],
        expected={"port": expected_port_value},
        actual={"port": actual_port_value},
    )


def check_issue_payload(ut_check, uop, observation):
    """Compare the exported issue payload field by field against input history."""
    port = observation.port
    expected = expected_payload(uop, port)
    actual = observed_issue_payload(observation, port)
    matrix_id = "M-PAYLOAD-PORT0" if port == 0 else "M-PAYLOAD-PORT1-OG1"
    ut_check(matrix_id, expected=expected, actual=actual)
