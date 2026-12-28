import os
import random
import pytest
from suites.backend.ctrl.testbenches.perf_events_module.transactions import Write


@pytest.mark.random
@pytest.mark.scenario("S-DATA", "S-OP", "S-RESET", "S-HOLD", "S-MASK")
async def test_history(perf_events_module_env, request, perf_events_module_check):
    env = perf_events_module_env
    ut_check = perf_events_module_check
    rng = random.Random(int(os.environ.get("UCV_SEED", "1")))
    state = 0
    for _ in range(256):
        data = rng.getrandbits(64)
        reset = int(rng.randrange(16) == 0)
        wen = int(rng.randrange(4) != 0)
        if reset:
            state = 0
        elif wen:
            candidate = data & ~(7 << 55)
            for shift in (40, 45, 50):
                code = (data >> shift) & 31
                if code > 4 or code == 3:
                    mask = 31 << shift
                    candidate = (candidate & ~mask) | (state & mask)
            state = candidate
        actual = await Write(reset, wen, data).send(env, state)
        if reset:
            ut_check("M-RESET-0", expected=0, actual=actual)
            if wen:
                ut_check("M-RESET-1", expected=0, actual=actual)
        elif not wen:
            ut_check("M-HOLD-0", expected=state, actual=actual)
        else:
            ut_check("M-DATA-0", expected=data % 2**40, actual=actual % 2**40)
            ut_check("M-DATA-1", expected=data >> 58, actual=actual >> 58)
            ut_check("M-MASK-0", expected=0, actual=(actual >> 55) & 7)
            ut_check("M-MASK-1", expected=state, actual=actual)
            for shift in (40, 45, 50):
                key = "M-OP-0" if (data >> shift) & 31 in {0, 1, 2, 4} else "M-OP-1"
                ut_check(key, expected=(state >> shift) & 31, actual=(actual >> shift) & 31)
    await Write(0, 0, 0).send(env, state)
    env.finish(257)
