"""Bounded, known-value leaf samples. Production command legality remains open."""

import os

from dataclasses import replace
from random import Random

import pytest

from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import Command, Feedback, Inputs, Phase


@pytest.fixture
def rng(pytestconfig, request):
    """Restart the same stimulus stream for a node in either selection."""
    option = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = 1 if option is None else int(option)
    request.node.user_properties.append(("stimulus_seed", seed))
    return Random(seed)


async def _compare(l2_slice1_pipeline_env, model, trace, checks, request):
    """Predict before each emission and account for every planned observation."""
    rises = 0
    for serial, (phase, inputs, word) in enumerate(trace, 1):
        expected = model.predict(phase, inputs, checkpoints=checks)
        assert expected.readback == word, (serial, inputs)
        if phase is Phase.RISING:
            result = await l2_slice1_pipeline_env.offer(inputs, expected)
            rises += 1
        else:
            assert phase is Phase.BETWEEN_EDGES
            result = await l2_slice1_pipeline_env.drive(inputs, expected)
        assert (result.serial, result.phase, result.rises) == (serial, phase, rises)
        assert (result.readback, result.ack) == (word, 0)
    l2_slice1_pipeline_env.finish()
    request.node.user_properties.extend((("windows", len(trace)), ("rises", rises)))


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD-CAPTURE", "S-PAYLOAD-HOLD", "S-IDLE")
async def test_random_payload_capture_and_hold(l2_slice1_pipeline_env, l2_slice1_pipeline_pipeline_model, rng, request):
    """Vary both width projections, then separate control and payload age."""
    trace = []
    for _ in range(16):
        # Separate both address roles even at the narrow output. For a second
        # broadcast only discarded bits change on each narrow field.
        a, b, c, d = rng.sample(range(1, 1024), 4)
        base = Command(
            array=0x30, all=1, writeen=1, be=rng.getrandbits(8),
            addr=a | (rng.getrandbits(3) << 10),
            addr_rd=b | (rng.getrandbits(3) << 10), indata=rng.getrandbits(148),
        )
        high = replace(
            base, addr=base.addr ^ (rng.randrange(1, 8) << 10),
            addr_rd=base.addr_rd ^ (rng.randrange(1, 8) << 10),
            be=base.be ^ (rng.randrange(1, 128) << 1),
            indata=base.indata ^ (rng.randrange(1, 2048) << 137),
        )
        new = Command(
            array=0x30, readen=1, be=high.be ^ ((rng.getrandbits(7) << 1) | 1),
            addr=c | (rng.getrandbits(3) << 10),
            addr_rd=d | (rng.getrandbits(3) << 10),
            indata=high.indata ^ ((rng.getrandbits(147) << 1) | 1),
        )
        # Lane feedback stays at zero. Readback selection is tested separately.
        trace.extend((
            (Phase.RISING, Inputs(base), 0),
            (Phase.RISING, Inputs(high), 0),
            (Phase.BETWEEN_EDGES, Inputs(base), 0),
            (Phase.RISING, Inputs(Command(array=0x23, req=1)), 0),
            (Phase.RISING, Inputs(Command(array=0x30, req=1)), 0),
            (Phase.RISING, Inputs(replace(high, array=0x23, all=0, req=1)), 0),
            (Phase.BETWEEN_EDGES, Inputs(new), 0),
        ))
        # Identical command through the wait and activation except for req.
        for _wait in range(rng.randint(2, 4)):
            trace.append((Phase.RISING, Inputs(new), 0))
        trace.append((Phase.RISING, Inputs(replace(new, req=1)), 0))

    checks = {"CK-PAYLOAD", "CK-WIDTH", "CK-SELECT", "CK-MISS", "CK-REQ", "CK-RETURN"}
    await _compare(l2_slice1_pipeline_env, l2_slice1_pipeline_pipeline_model, trace, checks, request)


def _words(rng, tag):
    # Unique shuffled tags expose stale feedback. Opposite low bits catch OR
    # merging and swaps without fixing a particular bit to either lane.
    low = rng.choice((1, 2))
    tag <<= 2
    wide = (rng.randrange(1, 2048) << 137) | (rng.getrandbits(127) << 10)
    narrow = rng.getrandbits(127) << 10
    return wide | tag | low, narrow | tag | (3 ^ low)


@pytest.mark.random
@pytest.mark.scenario("S-DOMAINS", "S-RETURN-SWITCH", "S-RETURN-GATES")
async def test_random_return_uses_previous_domain(l2_slice1_pipeline_env, l2_slice1_pipeline_pipeline_model, rng, request):
    """Exercise both old lanes with and without a broadcast before switching."""
    trace = []
    old_lane = None
    # Each block visits one shuffled in-domain code between fixed endpoints.
    # Domain identity comes from the schedule, independent of the decoder.
    samples = (rng.sample(range(0x23, 0x2D), 10),
               rng.sample(range(0x2D, 0x35), 8))
    tags = iter(rng.sample(range(256), 20 * 5 * 2))
    # Alternating blocks exercise both directions across the 0x2C/2D cut.
    # End every second pair with low-req broadcasts in both domains.
    for block in range(20):
        lane = block % 2
        codes = samples[lane]
        length = rng.randint(3, 5)
        for offset in range(length):
            broadcast = int(block % 4 >= 2 and offset == length - 1)
            code = codes[(block // 2) % len(codes)] if offset == 1 else (0x2C, 0x2D)[lane]
            command = Command(array=code, req=1 - broadcast,
                              all=broadcast, readen=1 - broadcast)
            words = _words(rng, next(tags))
            word = 0 if old_lane is None else words[old_lane]
            inputs = Inputs(command, Feedback(data=words[0]), Feedback(data=words[1]))
            trace.append((Phase.RISING, inputs, word))
            old_lane = lane
            # A data-only change before the next edge must leave the word intact.
            left, right = _words(rng, next(tags))
            changed = Inputs(command, Feedback(data=left), Feedback(data=right))
            trace.append((Phase.BETWEEN_EDGES, changed, word))

    checks = {"CK-RETURN", "CK-REQ", "CK-SELECT"}
    await _compare(l2_slice1_pipeline_env, l2_slice1_pipeline_pipeline_model, trace, checks, request)
