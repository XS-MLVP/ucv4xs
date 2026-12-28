import os
import random

import pytest

from suites.backend.int_region.testbenches.connect_variant.transactions import Cycle, WIDTHS


def stream(seed, kind):
    rng = random.Random(seed)
    for _ in range(24):
        word = tuple(rng.getrandbits(width) for width in WIDTHS)
        yield Cycle(word)
        if kind == "LOAD":
            yield Cycle(tuple(rng.getrandbits(w) for w in WIDTHS), pop=True)
        if kind in ("HOLD", "POP", "KILL"):
            for _ in range(rng.randint(1, 6)):
                yield Cycle(noise=rng.getrandbits(64))
        if kind == "KILL":
            reset = bool(rng.getrandbits(1))
            yield Cycle(reset=reset, flush=not reset)
        else:
            yield Cycle(pop=True)
        yield Cycle()


@pytest.mark.random
@pytest.mark.scenario("S-LOAD")
async def test_load(connect_variant_env, connect_variant_check, request):
    env = connect_variant_env
    ut_check = connect_variant_check
    trace = await env.run(stream(int(os.environ.get("UCV_SEED", "1")), "LOAD"))
    expected, actual = zip(*trace)
    ut_check("M-LOAD-VALID", expected=tuple(int(x is not None) for x in expected),
             actual=tuple(int(x is not None) for x in actual))
    ut_check("M-LOAD-DATA", expected=expected, actual=actual)


@pytest.mark.random
@pytest.mark.scenario("S-HOLD")
async def test_hold(connect_variant_env, connect_variant_check, request):
    env = connect_variant_env
    ut_check = connect_variant_check
    trace = await env.run(stream(int(os.environ.get("UCV_SEED", "1")), "HOLD"))
    expected, actual = zip(*trace)
    ut_check("M-HOLD-VALID", expected=tuple(int(x is not None) for x in expected),
             actual=tuple(int(x is not None) for x in actual))
    ut_check("M-HOLD-DATA", expected=expected, actual=actual)


@pytest.mark.random
@pytest.mark.scenario("S-POP")
async def test_pop(connect_variant_env, connect_variant_check, request):
    env = connect_variant_env
    ut_check = connect_variant_check
    trace = await env.run(stream(int(os.environ.get("UCV_SEED", "1")), "POP"))
    expected, actual = zip(*trace)
    ut_check("M-POP-VALID", expected=tuple(int(x is not None) for x in expected),
             actual=tuple(int(x is not None) for x in actual))
    ut_check("M-POP-DATA", expected=expected, actual=actual)


@pytest.mark.random
@pytest.mark.scenario("S-KILL")
async def test_kill(connect_variant_env, connect_variant_check, request):
    env = connect_variant_env
    ut_check = connect_variant_check
    trace = await env.run(stream(int(os.environ.get("UCV_SEED", "1")), "KILL"))
    expected, actual = zip(*trace)
    ut_check("M-KILL-VALID", expected=tuple(int(x is not None) for x in expected),
             actual=tuple(int(x is not None) for x in actual))
    ut_check("M-KILL-DATA", expected=expected, actual=actual)
