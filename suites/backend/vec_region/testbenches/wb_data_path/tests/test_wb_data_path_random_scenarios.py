"""Constrained-random functional verification for the WbDataPath register slice.

A single ``@pytest.mark.random`` node drives a reproducible pseudo-random
sequence over the legal transaction domain (7 lanes x 128-bit ``data`` x 7-bit
``pdest`` and multi-edge history) and checks every rising edge through the
environment's independent, pre-edge reference model and checker.  The sequence
mixes single-lane, subset and all-lane writes with idle/hold windows and with
asynchronous resets asserted at randomized inter-edge phases, so the random
sampling adds data/lane/history combinations that the directed boundary tests
do not enumerate.

The native ``DUTWbDataPath`` constructor has no seed parameter, so the requested
run seed drives the Python stimulus generator instead.  The test asserts the
resolved ``stimulus_seed`` fixture equals the seed carried on the marker and
printed here before generating stimulus, so a seed-wiring mismatch fails loudly
instead of silently changing the traffic.  Legal-domain rules (``wen=0`` while
reset is high, inputs stable into the sampling edge) are always honoured; the
environment audit rejects any violation as a stimulus error, never as DUT FAIL.

Expected values come only from this test's own pre-edge input history, the fixed
lane map and the independent design document; DUT internals and ``out_wb1_*`` are
never read to form an answer.  Every write is compared at ``wb0`` and at the
delayed ``wb1``, and ``finish`` settles every injected obligation.
"""

import random

import pytest

from suites.backend.vec_region.testbenches.wb_data_path.env.bundle import LANES
from suites.backend.vec_region.testbenches.wb_data_path.env.transactions import LaneRequest, idle_requests

RANDOM_SEED = 20261203
MASK128 = (1 << 128) - 1
BOUNDARY_PDESTS = (0x00, 0x7F)
BOUNDARY_DATA = (
    0,
    MASK128,
    int("01" * 64, 2),
    int("10" * 64, 2),
)
LANE_INDEX = tuple(range(len(LANES)))


def _pdest(rng):
    if rng.random() < 0.35:
        return rng.choice(BOUNDARY_PDESTS)
    return rng.randrange(1 << 7)


def _data(rng):
    if rng.random() < 0.45:
        return rng.choice(BOUNDARY_DATA)
    return rng.getrandbits(128)


def _active_requests(rng, min_active=1):
    count = rng.randint(min_active, len(LANES))
    active = tuple(sorted(rng.sample(LANE_INDEX, count)))
    values = [LaneRequest(wen=0, pdest=0, data=0) for _ in LANES]
    for index in active:
        values[index] = LaneRequest(wen=1, pdest=_pdest(rng), data=_data(rng))
    return tuple(values), active


def _all_lane_requests(rng):
    requests = tuple(
        LaneRequest(wen=1, pdest=_pdest(rng), data=_data(rng)) for _ in LANES
    )
    return requests, tuple(LANE_INDEX)


def _hold_requests(rng):
    return tuple(
        LaneRequest(wen=0, pdest=_pdest(rng), data=_data(rng)) for _ in LANES
    )


class _LaneHistory:
    """Pre-edge input-history oracle used for the explicit per-edge checks."""

    def __init__(self):
        self.known = [False] * len(LANES)
        self.pdest = [0] * len(LANES)
        self.data = [0] * len(LANES)
        self.prev_active = ()
        self.prev_data = {}

    def check_write(self, snapshot, requests, active):
        for index in LANE_INDEX:
            if index in active:
                request = requests[index]
                assert snapshot.wb0_wen[index] == 1
                assert snapshot.wb0_pdest[index] == request.pdest
                assert snapshot.wb0_data[index] == request.data
                self.known[index] = True
                self.pdest[index] = request.pdest
                self.data[index] = request.data
            else:
                assert snapshot.wb0_wen[index] == 0
                if self.known[index]:
                    assert snapshot.wb0_pdest[index] == self.pdest[index]
                    assert snapshot.wb0_data[index] == self.data[index]
        self._check_delayed_wb1(snapshot)
        self.prev_active = tuple(active)
        self.prev_data = {index: requests[index].data for index in active}

    def check_hold(self, snapshot):
        assert snapshot.reset == 0
        assert snapshot.wb0_wen == (0,) * len(LANES)
        for index in LANE_INDEX:
            if self.known[index]:
                assert snapshot.wb0_pdest[index] == self.pdest[index]
                assert snapshot.wb0_data[index] == self.data[index]
        self._check_delayed_wb1(snapshot)
        self.prev_active = ()
        self.prev_data = {}

    def _check_delayed_wb1(self, snapshot):
        for index in self.prev_active:
            expected = self.prev_data[index]
            assert snapshot.wb1_data[index] == expected, (
                f"{LANES[index]} wb1 must show the previous edge's data "
                f"{expected:#x} after the documented one-edge delay"
            )

    def forget_delayed_pending(self):
        self.prev_active = ()
        self.prev_data = {}


@pytest.mark.random(seed=RANDOM_SEED)
@pytest.mark.scenario("S-WEN-REG")
@pytest.mark.scenario("S-PAYLOAD-CAPTURE")
@pytest.mark.scenario("S-PAYLOAD-B2B-BOUNDARY")
@pytest.mark.scenario("S-PAYLOAD-HOLD")
@pytest.mark.scenario("S-WB1-UPDATE")
@pytest.mark.scenario("S-WB1-B2B-BOUNDARY")
@pytest.mark.scenario("S-WB1-HOLD")
@pytest.mark.scenario("S-LANE-MAP")
@pytest.mark.scenario("S-LANE-INDEP")
@pytest.mark.scenario("S-RESET-WEN")
@pytest.mark.scenario("S-RESET-RECOVERY")
@pytest.mark.scenario("S-RESET-DATA-WB0")
@pytest.mark.scenario("S-RESET-DATA-WB1")
@pytest.mark.scenario("S-INPUT-CONTRACT")
async def test_constrained_random_legal_traffic(wb_data_path__env, wb_data_path__stimulus_seed):
    """Reproducible legal-domain random traffic, checked edge by edge."""

    env = wb_data_path__env
    stimulus_seed = wb_data_path__stimulus_seed
    print(
        "constrained-random stimulus: resolved_seed={} task_seed={} "
        "marker_seed={} source=--toffee-ut-seed".format(
            stimulus_seed, RANDOM_SEED, RANDOM_SEED
        )
    )
    assert stimulus_seed == RANDOM_SEED, (
        "the resolved run seed must match the requested seed carried on the "
        "random marker; run with the task seed 20261203"
    )
    rng = random.Random(stimulus_seed)
    history = _LaneHistory()

    await env.reset()

    # Phase 1: mixed random writes and idle/hold windows over multi-edge history.
    for _ in range(24):
        if rng.random() < 0.3:
            snapshot = await env.cycle(_hold_requests(rng))
            history.check_hold(snapshot)
        else:
            requests, active = _active_requests(rng)
            snapshot = await env.cycle(requests)
            assert snapshot.reset == 0
            history.check_write(snapshot, requests, active)

    # Phase 2: all-lane acceptance, then an asynchronous reset at a randomized
    # inter-edge phase (post-acceptance or after the request is withdrawn).
    requests, active = _all_lane_requests(rng)
    snapshot = await env.cycle(requests)
    history.check_write(snapshot, requests, active)

    env.emit(idle_requests())
    phase = rng.choice(("after_edge", "before_edge"))
    asserted = await env.assert_reset_immediate(drive_idle=False, phase=phase)
    assert asserted.reset == 1
    assert asserted.wb0_wen == (0,) * len(LANES)
    for index in LANE_INDEX:
        if history.known[index]:
            assert asserted.wb0_pdest[index] == history.pdest[index]
            assert asserted.wb0_data[index] == history.data[index]
    history.forget_delayed_pending()  # reset cancels the in-flight wb1 tail

    held = await env.hold_reset(rng.randint(1, 2))
    assert held.reset == 1
    assert held.wb0_wen == (0,) * len(LANES)
    for index in LANE_INDEX:
        if history.known[index]:
            assert held.wb0_pdest[index] == history.pdest[index]
            assert held.wb0_data[index] == history.data[index]
    env.release_reset()

    # Phase 3: the first post-release edge resumes sampling a random write with
    # the normal one-edge wb0 / two-edge wb1 delay and no extra wait.
    requests, active = _active_requests(rng)
    snapshot = await env.cycle(requests)
    assert snapshot.reset == 0
    history.check_write(snapshot, requests, active)

    # Phase 4: explicit wb1 hold across reset.  A known value is clocked into
    # wb1, then reset is asserted while wb0 is idle; wb1 must not be rewritten.
    drained = await env.idle(1)
    history.check_hold(drained)

    lane = rng.choice(LANE_INDEX)
    pdest = _pdest(rng)
    data = _data(rng)
    write = await env.write(LANES[lane], pdest=pdest, data=data)
    assert write.reset == 0
    assert write.wb0_wen[lane] == 1
    assert write.wb0_pdest[lane] == pdest
    assert write.wb0_data[lane] == data
    history.known[lane] = True
    history.pdest[lane] = pdest
    history.data[lane] = data
    history.prev_active = (lane,)
    history.prev_data = {lane: data}

    second = await env.idle(1)
    assert second.wb1_data[lane] == data, "wb1 takes the write one edge later"
    for index in LANE_INDEX:
        if history.known[index]:
            assert second.wb0_pdest[index] == history.pdest[index]
            assert second.wb0_data[index] == history.data[index]
    history.forget_delayed_pending()

    asserted = await env.assert_reset_immediate(
        phase=rng.choice(("before_edge", "after_edge"))
    )
    assert asserted.reset == 1
    assert asserted.wb0_wen == (0,) * len(LANES)
    assert asserted.wb1_data[lane] == data, "reset must not clear or rewrite wb1 data"

    held = await env.hold_reset(rng.randint(1, 2))
    assert held.reset == 1
    assert held.wb1_data[lane] == data
    env.release_reset()

    post = await env.idle(1)
    assert post.reset == 0
    assert post.wb1_data[lane] == data
    assert post.wb0_wen[lane] == 0, "the held wb1 value is not a new valid write"

    stats = await env.finish()
    assert stats["pending"] == (0,) * len(LANES)
    assert sum(stats["injected"]) > 0
    assert sum(stats["checked_wb0"]) == sum(stats["injected"])
    assert sum(stats["checked_wb1"]) + sum(stats["cancelled"]) == sum(
        stats["injected"]
    )
    assert env.checker.input_contract_violations == 0
