"""Environment/checker self-tests; these do not provide DUT functional credit."""

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.transactions import FU_ALU, make_alu


@pytest.mark.selftest
@pytest.mark.envcheck
def test_ut_check_rejects_wrong_identity(iq_alu_div_brh_njmp_check):
    """The same comparison path accepts a match and rejects one-field drift."""
    ut_check = iq_alu_div_brh_njmp_check
    expected = {"rob": 0x21, "fu_type": FU_ALU}
    actual = {"rob": 0x21, "fu_type": FU_ALU}
    ut_check("M-ENQ-ACCEPT", expected=expected, actual=actual)

    wrong = {"rob": 0x22, "fu_type": FU_ALU}
    with pytest.raises(ScoreboardMismatch, match="M-ENQ-ACCEPT"):
        ut_check("M-ENQ-ACCEPT", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_real_bundle_round_trip(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Reset, accept one legal uop, and observe its real dequeue identity."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    uop = make_alu(rob=0x35, imm=0x12345678, fu_op_type=0x2A)
    offered = await env.offer(0, uop, max_cycles=8)
    assert offered.accepted

    issued = await env.wait_for_issue(ports=(0,), timeout_cycles=8)
    assert len(issued) == 1
    obs = issued[0]
    actual = {
        "rob": obs.rob,
        "fu_type": obs.fu_type,
        "imm": obs.og1["imm"].as_int(),
        "fu_op_type": obs.og1["fuOpType"].as_int(),
    }
    expected = {
        "rob": uop.rob,
        "fu_type": uop.fu_type,
        "imm": uop.imm,
        "fu_op_type": uop.fu_op_type,
    }
    ut_check("M-PAYLOAD-PORT0", expected=expected, actual=actual)
