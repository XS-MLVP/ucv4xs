from itertools import product

from suites.backend.ctrl.testbenches.perf_events_module.transactions import Access, Readback


async def test_smoke(perf_events_module):
    cycle = perf_events_module.cycle
    await cycle(Access(reset=True))
    pattern = 0xA410_4123_4567_89AB
    assert await cycle(Access(pattern, write=True)) == Readback(0, pattern)
    assert await cycle(Access(0)) == Readback(pattern, pattern)
    assert await cycle(Access(pattern, write=True, reset=True)) == Readback(0, 0)
    assert await cycle(Access(1, write=True)) == Readback(0, 1)


async def test_field_local_warl(perf_events_module):
    cycle = perf_events_module.cycle
    await cycle(Access(reset=True))
    for slot, previous, proposed in product(range(3), (0, 1, 2, 4), range(32)):
        seed = sum(previous << offset for offset in (40, 45, 50))
        await cycle(Access(seed, write=True))
        operators = [1, 2, 4]
        operators[slot] = proposed
        fields = sum(value << (40 + 5 * index) for index, value in enumerate(operators))
        await cycle(Access(fields | 0xFF80_00FF_FFFF_FFFF, write=True))
    perf_events_module.require_all_transitions()


async def test_walk_and_disabled_write(perf_events_module):
    cycle = perf_events_module.cycle
    await cycle(Access(reset=True))
    for bit in range(64):
        await cycle(Access(1 << bit, write=True))
        await cycle(Access((1 << 64) - 1))
        await cycle(Access(0, write=True))
