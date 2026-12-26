from itertools import product

from suites.backend.ctrl.testbenches.top_down_gen.transactions import Cycle, Memory


async def test_smoke(top_down_gen):
    cycle = top_down_gen.cycle
    await cycle(Cycle())
    await cycle(Cycle())
    await cycle(Cycle(2, 2, memory=Memory(replay=True, l1_miss=True, l2_miss=True, l3_miss=True)))
    assert await cycle(Cycle()) == (0, 1, 0, 1, 1, 1)
    assert await cycle(Cycle()) == (1, 0, 0, 0, 0, 0)


async def test_issue_class_cross_memory(top_down_gen):
    for bits in product((False, True), repeat=6):
        for issued, store in ((Cycle(), False), (Cycle(1), True), (Cycle(0, 1), False),
                              (Cycle(2, 1), False), (Cycle(2, 2), False)):
            await top_down_gen.cycle(Cycle(store_now=store))
            await top_down_gen.cycle(issued)
            await top_down_gen.cycle(Cycle(memory=Memory(*bits)))
            await top_down_gen.cycle(Cycle())
    top_down_gen.require_matrix()


async def test_store_alignment(top_down_gen):
    cycle = top_down_gen.cycle
    await cycle(Cycle(store_now=True))
    await cycle(Cycle(1))
    await cycle(Cycle(1, store_now=True, memory=Memory(sq_full=True)))
    assert await cycle(Cycle(1, memory=Memory(sb_full=True))) == (1, 0, 0, 0, 0, 0)
    assert await cycle(Cycle(memory=Memory(sq_full=True))) == (1, 0, 1, 0, 0, 0)
    assert await cycle(Cycle()) == (1, 0, 0, 0, 0, 0)


async def test_count_port_sweep(top_down_gen):
    for _ in range(3):
        await top_down_gen.cycle(Cycle())
    for integer, floating in product(range(32), repeat=2):
        await top_down_gen.cycle(Cycle(integer, floating, memory=Memory(replay=True, sq_full=True)))
    for _ in range(3):
        await top_down_gen.cycle(Cycle())
