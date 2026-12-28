import pytest
from suites.backend.ctrl.testbenches.perf_events_module.transactions import Write


@pytest.mark.api
@pytest.mark.scenario("S-HOLD")
async def test_hold(perf_events_module_env, perf_events_module_check):
    env = perf_events_module_env
    ut_check = perf_events_module_check
    value = 0x5555555555
    await Write(0, 1, value).send(env, value)
    actual = await Write(0, 0, value ^ (2**64 - 1)).send(env, value)
    ut_check("M-HOLD-0", expected=value, actual=actual)
    await Write(0, 0, 0).send(env, value)
    env.finish(3)
