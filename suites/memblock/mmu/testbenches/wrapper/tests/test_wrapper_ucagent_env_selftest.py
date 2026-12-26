"""Environment self-checks with independent known answers.

These nodes verify the environment sampling and comparison chain only; they
do not count as DUT functional scenario credit. Positive samples come from
the specification, and each negative sample changes exactly one observed
field while sharing the same input, expectation and comparison path.
"""

import copy

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.wrapper.env.ucagent import make_write


KNOWN_RESPONSE = {
    "multiHit": 0,
    "hit": 1,
    "ppn": 0x2A0000000,
    "pbmt": 1,
    "g_pbmt": 2,
    "perm_pf": 0,
    "perm_af": 1,
    "perm_v": 1,
    "perm_d": 1,
    "perm_a": 1,
    "perm_u": 0,
    "perm_x": 1,
    "perm_w": 1,
    "perm_r": 1,
    "g_perm_pf": 0,
    "g_perm_af": 1,
    "g_perm_d": 1,
    "g_perm_a": 0,
    "g_perm_x": 1,
    "g_perm_w": 1,
    "g_perm_r": 1,
    "s2xlate": 0,
}


def decode_response(outputs, fields):
    """Project an observed response snapshot onto the compared fields."""
    return {name: outputs[name] for name in fields}


def compare_response(env, expected, actual):
    """Shared comparison path used by the positive and negative controls."""
    env.check_response("M-READ-PPN", expected=expected, actual=actual)


PAGE_VPN = (0x2AB << 27) | 0x01234567
PAGE_PPN = (0x5 << 27) | (PAGE_VPN & ((1 << 27) - 1))
PAGE_WRITE = make_write(
    valid=1,
    s2xlate=0,
    s1_entry_tag=PAGE_VPN >> 3,
    s1_entry_asid=0,
    s1_entry_vmid=0,
    s1_entry_n=0,
    s1_entry_pbmt=1,
    s1_entry_level=3,
    s1_entry_v=1,
    s1_entry_ppn=0x5 << 24,
    s1_valididx_0=1,
    s1_valididx_1=1,
    s1_valididx_2=1,
    s1_valididx_3=1,
    s1_valididx_4=1,
    s1_valididx_5=1,
    s1_valididx_6=1,
    s1_valididx_7=1,
)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_known_answer_comparison(uca_wrapper_env):
    """Known correct sample passes; one changed field fails at M-READ-PPN."""
    env = uca_wrapper_env
    compare_response(env, KNOWN_RESPONSE, copy.deepcopy(KNOWN_RESPONSE))

    wrong_ppn = copy.deepcopy(KNOWN_RESPONSE)
    wrong_ppn["ppn"] ^= 1 << 27
    with pytest.raises(ScoreboardMismatch, match="M-READ-PPN"):
        compare_response(env, KNOWN_RESPONSE, wrong_ppn)

    wrong_hit = copy.deepcopy(KNOWN_RESPONSE)
    wrong_hit["hit"] = 0
    with pytest.raises(ScoreboardMismatch, match="M-READ-PPN"):
        compare_response(env, KNOWN_RESPONSE, wrong_hit)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_real_dut_sampling_and_negative_control(uca_wrapper_env):
    """Real DUT drives and samples a legal page, then a one-bit control fails."""
    env = uca_wrapper_env
    env.check_widths()

    await env.reset(cycles=2)
    assert len(env.history) == 1
    assert env.history[0].reset == 0

    empty = await env.read_cycle(vpn=PAGE_VPN, s2xlate=0)
    assert empty.read.valid == 1
    expected_empty = {"hit": 0, "multiHit": 0}
    env.check_response(
        "M-READ-EMPTY",
        expected=expected_empty,
        actual=decode_response(empty.outputs, expected_empty),
    )

    idle = await env.cycle()
    assert idle.read.valid == 0

    await env.write_cycle(PAGE_WRITE)
    record = await env.read_cycle(vpn=PAGE_VPN, s2xlate=0)
    assert record.read.valid == 1
    assert record.write == {name: 0 for name in record.write}
    assert record.outputs["hit"] is not None

    fields = ("hit", "multiHit", "ppn", "s2xlate")
    expected = {"hit": 1, "multiHit": 0, "ppn": PAGE_PPN, "s2xlate": 0}
    actual = decode_response(record.outputs, fields)
    compare_response(env, expected, actual)

    wrong = copy.deepcopy(actual)
    wrong["ppn"] ^= 1 << 27
    with pytest.raises(ScoreboardMismatch, match="M-READ-PPN"):
        compare_response(env, expected, wrong)

    wrong_idle = copy.deepcopy(actual)
    wrong_idle["hit"] = 0
    with pytest.raises(ScoreboardMismatch, match="M-READ-PPN"):
        compare_response(env, expected, wrong_idle)
