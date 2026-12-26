from itertools import product

import pytest

from suites.soc.clock_reset.testbenches.reset_gen.transactions import ResetLevels, ResetObservation


ASSERT = ResetLevels(system=True)
RELEASE = ResetLevels()


async def test_smoke(reset_gen):
    assert await reset_gen.cycle(ASSERT) == ResetObservation(1, 1)
    trace = [await reset_gen.cycle(RELEASE) for _ in range(4)]
    assert trace == [ResetObservation(1, 1), ResetObservation(1, 1),
                     ResetObservation(1, 0), ResetObservation(0, 0)]


async def test_release_phase_cross_controls(reset_gen):
    for elapsed, controls in product(range(4), product((False, True), repeat=4)):
        await reset_gen.cycle(ASSERT)
        for _ in range(elapsed):
            await reset_gen.cycle(RELEASE)
        await reset_gen.cycle(ResetLevels(*controls))
        for _ in range(4):
            await reset_gen.cycle(RELEASE)
    reset_gen.require_all_transitions()


@pytest.mark.parametrize("source", [ASSERT, ResetLevels(use_logic=True, logic=True)])
@pytest.mark.parametrize("elapsed", [1, 2, 3, 5])
async def test_pulse_between_edges_restarts_release(reset_gen, source, elapsed):
    await reset_gen.cycle(ASSERT)
    for _ in range(elapsed):
        await reset_gen.cycle(RELEASE)
    await reset_gen.pulse(source)
    trace = [await reset_gen.cycle(RELEASE) for _ in range(3)]
    assert [sample.after_edge for sample in trace] == [1, 1, 0]


async def test_scan_does_not_freeze_timer(reset_gen):
    await reset_gen.cycle(ASSERT)
    for _ in range(3):
        assert await reset_gen.cycle(ResetLevels(scan=True, logic=True)) == ResetObservation(1, 1)
    assert await reset_gen.cycle(RELEASE) == ResetObservation(0, 0)
    assert await reset_gen.cycle(ResetLevels(scan=True, system=True)) == ResetObservation(0, 0)
    assert await reset_gen.cycle(RELEASE) == ResetObservation(1, 1)
