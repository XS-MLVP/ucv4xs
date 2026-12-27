import pytest

from suites.backend.int_region.testbenches.connect_variant.transactions import Cycle, pattern

A = pattern(0)
B = pattern(-1)
C = (0x81828284, 0xabc, 1, 0, 43, 23, 11, 22, 33, 44, 55, 1, 91, 0, 127)


@pytest.mark.api
@pytest.mark.scenario("S-LOAD")
async def test_load(connect_variant_env, connect_variant_check):
    env = connect_variant_env
    ut_check = connect_variant_check
    trace = await env.run([Cycle(A), Cycle(B, pop=True), Cycle(C, pop=True), Cycle(pop=True), Cycle()])
    expected, actual = zip(*trace)
    ut_check("M-LOAD-VALID", expected=tuple(int(x is not None) for x in expected),
             actual=tuple(int(x is not None) for x in actual))
    ut_check("M-LOAD-DATA", expected=expected, actual=actual)

@pytest.mark.scenario("S-HOLD")
async def test_hold(connect_variant_env, connect_variant_check):
    env = connect_variant_env
    ut_check = connect_variant_check
    trace = await env.run([Cycle(), Cycle(C), Cycle(noise=-1), Cycle(), Cycle(pop=True), Cycle()])
    expected, actual = zip(*trace)
    ut_check("M-HOLD-VALID", expected=tuple(int(x is not None) for x in expected),
             actual=tuple(int(x is not None) for x in actual))
    ut_check("M-HOLD-DATA", expected=expected, actual=actual)


@pytest.mark.scenario("S-POP")
async def test_pop(connect_variant_env, connect_variant_check):
    env = connect_variant_env
    ut_check = connect_variant_check
    trace = await env.run([Cycle(B), Cycle(pop=True), Cycle(), Cycle()])
    expected, actual = zip(*trace)
    ut_check("M-POP-VALID", expected=tuple(int(x is not None) for x in expected),
             actual=tuple(int(x is not None) for x in actual))
    ut_check("M-POP-DATA", expected=expected, actual=actual)


@pytest.mark.scenario("S-KILL")
async def test_kill(connect_variant_env, connect_variant_check):
    env = connect_variant_env
    ut_check = connect_variant_check
    trace = await env.run([Cycle(C), Cycle(reset=True), Cycle(), Cycle(A), Cycle(flush=True), Cycle(), Cycle(C), Cycle(B, pop=True, flush=True), Cycle(), Cycle(B), Cycle(A, pop=True, reset=True), Cycle(), Cycle(C), Cycle(pop=True), Cycle()])
    expected, actual = zip(*trace)
    ut_check("M-KILL-VALID", expected=tuple(int(x is not None) for x in expected),
             actual=tuple(int(x is not None) for x in actual))
    ut_check("M-KILL-DATA", expected=expected, actual=actual)
