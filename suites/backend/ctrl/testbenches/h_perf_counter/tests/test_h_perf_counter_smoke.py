from itertools import product

from suites.backend.ctrl.testbenches.h_perf_counter.transactions import Events


async def test_smoke(h_perf_counter):
    for index in (0, 26, 1):
        await h_perf_counter.cycle(Events(tuple(range(1, 27)), (index, 0, 0, 0)))
    assert await h_perf_counter.drain() == [0, 26, 1]


async def test_selector_and_operator_matrix(h_perf_counter):
    for slot, source in product(range(4), range(27)):
        selectors = [0] * 4
        selectors[slot] = source
        await h_perf_counter.cycle(Events(tuple(range(1, 27)), tuple(selectors)))
    for codes in product((0, 1, 2, 4), repeat=3):
        for operands in ((15, 19, 43, 53), (63, 1, 31, 33), (24, 7, 42, 12)):
            await h_perf_counter.cycle(Events(operands + (0,) * 22, (1, 2, 3, 4), codes))
    await h_perf_counter.drain()
    h_perf_counter.require_matrix()


async def test_operand_boundaries_and_duplicate_sources(h_perf_counter):
    for first, second, code in product((0, 1, 31, 32, 62, 63), (0, 1, 31, 32, 62, 63), (0, 1, 2, 4)):
        values = (first, second) * 13
        for flags in (0, 63):
            await h_perf_counter.cycle(Events(values, (1, 26, 1, 1), (4, 2, code), flags))
            await h_perf_counter.cycle(Events(values, (0, 1, 0, 26), (0, 0, code), flags))
    await h_perf_counter.drain()


async def test_back_to_back_changes(h_perf_counter):
    for phase in range(64):
        values = tuple((source * 17 + phase) % 64 for source in range(26))
        selectors = tuple((phase + 7 * slot) % 27 for slot in range(4))
        operators = tuple((0, 1, 2, 4)[(phase >> shift) & 3] for shift in (0, 2, 4))
        await h_perf_counter.cycle(Events(values, selectors, operators, phase))
    await h_perf_counter.drain()
