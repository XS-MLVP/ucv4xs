"""Environment self-checks with known-good and single-fault controls.

These tests are marked selftest/envcheck and do not count as DUT functional
coverage credit. They validate that the real env Bundle drives/samples actual
native pins and that the comparison path rejects a single-field difference.
"""

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.env import field_int


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_reset_and_ex0_visibility(pipe_vialu_vimac_vmove_vfcvt_vfmac__env):
    env = pipe_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    idle = await env.step()
    assert field_int(idle, "out_ex0_valid") == 0
    assert field_int(idle, "out_robWbNext_valid") == 0
    assert field_int(idle, "out_is0Resp_success") == 0
    assert field_int(idle, "out_is0Resp_fail") == 0

    # Inject one legal-looking uop with no fuType bit set (no execution result)
    # and unique marker fields to check payload alignment through the pipe.
    await env.offer(
        in_is0Next_valid=1,
        in_is0Next_bits_fuType=0,
        in_is0Next_bits_opcode=0x123,
        in_is0Next_bits_robIdx_value=0x5A,
        in_is0Next_bits_robIdx_flag=0,
        in_is0Next_bits_robIdx_isFormer=1,
        in_is0Next_bits_chanelIdx=3,
        in_is0Next_bits_uopIdx=5,
        in_is0Next_bits_pdest=0x33,
        in_is0Next_bits_latency=0,
    )
    snaps = await env.wait_cycles(4)
    # Locate the expected out_ex0_valid beat inside a bounded window.
    valid_cycles = [i for i, s in enumerate(snaps) if field_int(s, "out_ex0_valid") == 1]
    assert len(valid_cycles) == 1, f"out_ex0_valid cycles={valid_cycles}"
    s = snaps[valid_cycles[0]]
    assert field_int(s, "out_ex0_bits_ctrl_robIdx_value") == 0x5A
    assert field_int(s, "out_ex0_bits_ctrl_robIdx_flag") == 0
    assert field_int(s, "out_ex0_bits_ctrl_robIdx_isFormer") == 1
    assert field_int(s, "out_ex0_bits_ctrl_uopIdx") == 5
    assert field_int(s, "out_ex0_bits_ctrl_opcode") == 0x123
    assert field_int(s, "out_ex0_bits_ctrl_pdest") == 0x33
    assert field_int(s, "out_ex0_bits_ctrl_fuType") == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_compare_positive_and_single_fault_negative():
    """Same expected/actual path: exact sample passes, one-field flip fails."""
    good = {"robIdx": 0x5A, "opcode": 0x123, "pdest": 0x33}
    expected = {"robIdx": 0x5A, "opcode": 0x123, "pdest": 0x33}
    checker = Scoreboard("env_selftest")
    checker.check(expected=expected, actual=good)  # compliant control passes

    # Keep total count equal and change only one field to prove the compare
    # point detects attribution/field errors rather than setup errors.
    bad = dict(good, opcode=0x124)
    with pytest.raises(ScoreboardMismatch):
        Scoreboard("env_selftest_negative").check(expected=expected, actual=bad)
