import os
"""Seeded legal single-slot histories with unconstrained transport bits."""
import random

import pytest

from suites.backend.int_region.testbenches.connect_variant_1.transactions import Beat, WIDTHS


def history(seed, key):
    rng = random.Random(seed)

    def payload():
        return tuple(rng.getrandbits(w) for w in WIDTHS)

    for _ in range(12):
        yield Beat.offer(payload())
        for _ in range(rng.randrange(1, 6)):
            yield Beat(payload())
        if key == "RESET":
            yield Beat(reset=True)
        elif key == "FLUSH":
            if rng.getrandbits(1):
                yield Beat.offer(payload(), retire=True, cancel=True)
            else:
                yield Beat(flush=True)
        else:
            if key == "SWAP":
                for _ in range(rng.randrange(1, 7)):
                    yield Beat.offer(payload(), retire=True)
            yield Beat(fire=True)
        yield Beat()


@pytest.mark.random
@pytest.mark.scenario("S-RESET")
async def test_random_reset(connect_variant_1_env, request):
    """Check RESET against each input snapshot through cancellation or drain."""
    env = connect_variant_1_env
    await env.run("RESET", history(int(os.environ.get("UCV_SEED", "1")) + 0, "RESET"))


@pytest.mark.random
@pytest.mark.scenario("S-LOAD")
async def test_random_load(connect_variant_1_env, request):
    """Check LOAD against each input snapshot through cancellation or drain."""
    env = connect_variant_1_env
    await env.run("LOAD", history(int(os.environ.get("UCV_SEED", "1")) + 1, "LOAD"))


@pytest.mark.random
@pytest.mark.scenario("S-HOLD")
async def test_random_hold(connect_variant_1_env, request):
    """Check HOLD against each input snapshot through cancellation or drain."""
    env = connect_variant_1_env
    await env.run("HOLD", history(int(os.environ.get("UCV_SEED", "1")) + 2, "HOLD"))


@pytest.mark.random
@pytest.mark.scenario("S-POP")
async def test_random_pop(connect_variant_1_env, request):
    """Check POP against each input snapshot through cancellation or drain."""
    env = connect_variant_1_env
    await env.run("POP", history(int(os.environ.get("UCV_SEED", "1")) + 3, "POP"))


@pytest.mark.random
@pytest.mark.scenario("S-SWAP")
async def test_random_swap(connect_variant_1_env, request):
    """Check SWAP against each input snapshot through cancellation or drain."""
    env = connect_variant_1_env
    await env.run("SWAP", history(int(os.environ.get("UCV_SEED", "1")) + 4, "SWAP"))


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH")
async def test_random_flush(connect_variant_1_env, request):
    """Check FLUSH against each input snapshot through cancellation or drain."""
    env = connect_variant_1_env
    await env.run("FLUSH", history(int(os.environ.get("UCV_SEED", "1")) + 5, "FLUSH"))
