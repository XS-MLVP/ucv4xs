import os
"""Replayable single-slot histories with opaque transport data."""
from random import Random

import pytest

from suites.backend.int_region.testbenches.connect_variant_4.transactions import Beat
from suites.backend.int_region.testbenches.connect_variant_4.tests.test_pipe import BITS


@pytest.mark.random
@pytest.mark.scenario("S-LOAD")
@pytest.mark.scenario("S-HOLD")
@pytest.mark.scenario("S-RESET")
@pytest.mark.scenario("S-POP")
@pytest.mark.scenario("S-FLUSH")
async def test_stream(connect_variant_4_env, request):
    """Check each edge against accepted packets, then cancel or consume and check tail."""
    env = connect_variant_4_env
    rng = Random(int(os.environ.get("UCV_SEED", "1")))

    def packet():
        return tuple(rng.getrandbits(width) for width in BITS)

    beats = []
    for epoch in range(48):
        beats.append(Beat(packet()))
        beats.extend(Beat(noise=packet()) for _ in range(rng.randrange(1, 7)))
        beats.extend(Beat(packet(), pop=True) for _ in range(rng.randrange(1, 5)))
        if epoch % 3 == 0:
            beats.append(Beat(reset=True))
        elif epoch % 3 == 1:
            beats.append(Beat(pop=True))
        else:
            beats.append(Beat(packet() if rng.randrange(2) else (),
                              flush=True, pop=bool(rng.randrange(2))))
        beats.append(Beat())
    await env.run(beats)
