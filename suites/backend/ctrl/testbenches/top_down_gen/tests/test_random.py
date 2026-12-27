import os
"""Continuous streams stress event ownership across adjacent windows."""
from random import Random

import pytest

from suites.backend.ctrl.testbenches.top_down_gen.transactions import Cycle, exercise


def stream(request, offset):
    rng = Random(int(os.environ.get("UCV_SEED", "1")) + offset)
    for _ in range(256):
        total = rng.randrange(6)
        integer = rng.randrange(total + 1)
        yield Cycle(integer, total - integer, rng.randrange(2) if integer else 1,
                    rng.randrange(2), rng.randrange(4), rng.choice((0, 1, 3, 7)))


@pytest.mark.scenario("SC-EXEC")
@pytest.mark.random
async def test_mix_exec(top_down_gen_env, request):
    """Check SC-EXEC against accepted history every edge through drain."""
    env = top_down_gen_env
    await exercise(env, stream(request, 0))


@pytest.mark.scenario("SC-LOAD")
@pytest.mark.random
async def test_mix_load(top_down_gen_env, request):
    """Check SC-LOAD against accepted history every edge through drain."""
    env = top_down_gen_env
    await exercise(env, stream(request, 1))


@pytest.mark.scenario("SC-STORE")
@pytest.mark.random
async def test_mix_store(top_down_gen_env, request):
    """Check SC-STORE against accepted history every edge through drain."""
    env = top_down_gen_env
    await exercise(env, stream(request, 2))


@pytest.mark.scenario("SC-L1")
@pytest.mark.random
async def test_mix_l1(top_down_gen_env, request):
    """Check SC-L1 against accepted history every edge through drain."""
    env = top_down_gen_env
    await exercise(env, stream(request, 3))


@pytest.mark.scenario("SC-L2")
@pytest.mark.random
async def test_mix_l2(top_down_gen_env, request):
    """Check SC-L2 against accepted history every edge through drain."""
    env = top_down_gen_env
    await exercise(env, stream(request, 4))


@pytest.mark.scenario("SC-L3")
@pytest.mark.random
async def test_mix_l3(top_down_gen_env, request):
    """Check SC-L3 against accepted history every edge through drain."""
    env = top_down_gen_env
    await exercise(env, stream(request, 5))
