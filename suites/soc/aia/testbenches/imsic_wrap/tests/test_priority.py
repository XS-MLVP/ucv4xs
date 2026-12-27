import pytest
from toffee import ScoreboardMismatch
from suites.soc.aia.testbenches.imsic_wrap.checker import machine_topei


@pytest.mark.selftest
@pytest.mark.envcheck
def test_priority_comparison(imsic_wrap_check):
    ut_check = imsic_wrap_check
    expected = machine_topei(0x84, 0x84)
    assert expected == 0x00020002
    ut_check("M-MTOP-PAIR", expected=expected, actual=0x00020002)
    with pytest.raises(ScoreboardMismatch, match="M-MTOP-PAIR"):
        ut_check("M-MTOP-PAIR", expected=expected, actual=0x00070007)


@pytest.mark.api
@pytest.mark.scenario("S-MTOP")
async def test_machine_priority(imsic_wrap_env, imsic_wrap_check):
    env = imsic_wrap_env
    ut_check = imsic_wrap_check
    await env.configure(0x70, 1)
    await env.configure(0x72, 0)
    await env.configure(0xc0, 0x84)
    for pending in (0, 0x80, 0x84, 0x80):
        await env.configure(0x80, pending)
        expected, actual = await env.observe_priority(0x84, pending)
        if pending == 0:
            ut_check("M-MTOP-EMPTY", expected=expected, actual=actual)
        elif pending == 0x84:
            ut_check("M-MTOP-PAIR", expected=expected, actual=actual)
        else:
            assert actual == expected, (pending, actual, expected)
