"""Constrained-random real-DUT scenarios for Trace.

The random stimulus is limited to the confirmed producer contract: a
contiguous ROB valid prefix (0..8 blocks) with in-width payload values, and
``encoder.enable=1`` so that ``OPEN-ENV-01`` (enable=0 write legality while the
buffer is non-empty) is never exercised.  ``encoder.stall`` may be 0/1 because
it is a live legal control input in the confirmed backpressure formula.

Every cycle is still driven only through the transaction API; the environment's
independent reference model derives the expected pcMem/encoder/commit snapshot
from the applied block history and the accepted ``Trace_RTL/Trace.md`` rules,
and the scoreboard compares it against the real native DUT.  ``finish`` settles
every accepted group identity, so a random run cannot silently drop work.

The Python stimulus generator is seeded from the same ``--toffee-ut-seed`` that
the root fixture passes to the native constructor.  That makes the stimulus
reproducible; it does not by itself prove the native simulator consumed the
plusarg (the receipt only records the declared seed).
"""

import random

import pytest

from suites.backend.ctrl.testbenches.trace.env.transactions import valid_block

pytestmark = pytest.mark.random


def _requested_seed(request):
    return int(request.config.getoption("--toffee-ut-seed"))


def _assert_seed_wiring(request, seed):
    """Check the root fixture declared and constructed with the requested seed.

    ``conftest.native_dut`` records the requested seed and the exact
    constructor argv it handed to ``DUTTrace``.  This proves the fixture wiring,
    not that the simulator's internal RNG consumed the plusarg.
    """
    declared = [
        value for key, value in request.node.user_properties if key == "toffee_ut_seed"
    ]
    ctor_argv = [
        value
        for key, value in request.node.user_properties
        if key == "toffee_ut_native_ctor_argv"
    ]
    assert declared == [seed]
    assert ctor_argv == [f"+verilator+seed+{seed}"]


def _random_block(rng):
    return valid_block(
        ftqIdx=rng.randrange(64),
        ftqOffset=rng.randrange(32),
        itype=rng.randrange(16),
        iretire=rng.randrange(32),
        ilastsize=rng.randrange(2),
    )


def _random_prefix(rng, low=0, high=8):
    return tuple(_random_block(rng) for _ in range(rng.randrange(low, high + 1)))


@pytest.mark.scenario("S-INGRESS-CAPTURE")
@pytest.mark.scenario("S-GROUP-MULTI")
@pytest.mark.scenario("S-GROUP-MULTI-PER-CYCLE")
@pytest.mark.scenario("S-BUFFER-PARTIAL")
@pytest.mark.scenario("S-OUTPUT-MAPPING")
async def test_random_prefix_payload_per_cycle(trace__env, request):
    """Random legal prefixes and payloads are captured, grouped and mapped.

    Each iteration resets, offers one random contiguous prefix (length 0..8,
    arbitrary in-width payloads and ``itype`` boundaries), then drains.  The
    independent model predicts the group boundary/count, the merged fields, the
    pcMem same-cycle window and the encoder one-cycle-later window; the checker
    compares every slot and ``rob.commit`` on the real DUT.
    """
    env = trace__env
    seed = _requested_seed(request)
    _assert_seed_wiring(request, seed)
    rng = random.Random(seed)

    for _ in range(24):
        await env.reset()
        blocks = _random_prefix(rng)
        await env.offer_blocks(blocks)
        await env.finish()

    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-INGRESS-HOLD")
@pytest.mark.scenario("S-BP-FORMULA")
@pytest.mark.scenario("S-BUFFER-WRAP")
@pytest.mark.scenario("S-DEQUEUE-NO-BYPASS")
@pytest.mark.scenario("S-DEQUEUE-COMPETE")
async def test_random_multicycle_buffer_stream(trace__env, request):
    """Random legal multi-cycle stream exercises hold, capacity and wrap.

    A single reset is followed by 120 cycles of random contiguous prefixes with
    random ``stall`` (enable is fixed at 1).  Because a non-empty buffer asserts
    the registered commit, the stream naturally produces ingress hold windows,
    partial/full occupancy, same-cycle enqueue/dequeue competition, no-bypass
    windows and write-pointer wrap.  The model/scoreboard check every cycle and
    ``finish`` drains all accepted groups.
    """
    env = trace__env
    seed = _requested_seed(request)
    _assert_seed_wiring(request, seed)
    rng = random.Random(seed ^ 0x5A5A)

    await env.reset()
    for _ in range(120):
        blocks = _random_prefix(rng)
        stall = rng.randrange(2)
        await env.offer_blocks(blocks, enable=1, stall=stall)

    await env.finish()
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_random_reset_with_inflight(trace__env, request):
    """Random in-flight work is dropped by reset; only new submissions appear.

    Each iteration builds a random number of random legal cycles (so the buffer
    and ingress hold arbitrary in-flight content), asserts reset across at least
    one rising edge, then submits a fresh random prefix.  The model restarts at
    reset, so any stale old group appearing on pcMem/encoder after recovery is a
    comparison failure; ``finish`` settles only the new groups.
    """
    env = trace__env
    seed = _requested_seed(request)
    _assert_seed_wiring(request, seed)
    rng = random.Random(seed ^ 0x1234)

    for _ in range(8):
        await env.reset()
        for _ in range(rng.randrange(1, 5)):
            blocks = _random_prefix(rng, low=1)
            await env.offer_blocks(blocks, enable=1, stall=rng.randrange(2))

        await env.reset()

        new_blocks = _random_prefix(rng)
        await env.offer_blocks(new_blocks)
        await env.finish()

    assert env.outstanding_ids == set()
