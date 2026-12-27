import os
from random import Random

import pytest

from suites.soc.mbist.testbenches.mbist_intf_frontend.transactions import Vector, WIDTHS


@pytest.mark.random
@pytest.mark.scenario("S-CMD")
@pytest.mark.scenario("S-DATA")
@pytest.mark.scenario("S-RETURN")
async def test_concurrent(mbist_intf_frontend_env, request):
    """Compare both directions at first settle across dense independent words."""
    env = mbist_intf_frontend_env
    rng = Random(int(os.environ.get("UCV_SEED", "1")))
    frames = [Vector()]
    for _ in range(256):
        frames.append(Vector(**{k: rng.getrandbits(w) for k, w in WIDTHS.items()}))
    await env.exercise(frames)
    assert env.completed == 257
