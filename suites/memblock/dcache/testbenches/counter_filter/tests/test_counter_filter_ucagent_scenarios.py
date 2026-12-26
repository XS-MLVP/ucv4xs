import random

import pytest

from suites.memblock.dcache.testbenches.counter_filter.env.ucagent import LoadRequest, QueryRequest


@pytest.mark.scenario("S-RESET-PIPE")
async def test_reset_pipe(uca_counter_filter_env):
    """Form a non-zero dequeue pipeline, apply a short reset, and compare the released behavior."""
    await uca_counter_filter_env.reset()
    for cycle in range(4):
        await uca_counter_filter_env.enqueue(
            [LoadRequest(0x10 + cycle * 3 + port, port) for port in range(3)]
        )
    await uca_counter_filter_env.reset(cycles=1, settle=False)
    empty = await uca_counter_filter_env.query(
        [QueryRequest(0x77, 1)],
        matrix_id="M-RESET-PIPE-EMPTY",
        reset_mode="short_reset",
    )
    assert empty.hits == (0, 0, 0)
    same_cycle = await uca_counter_filter_env.step(
        loads=[LoadRequest(0x77, 1)],
        queries=[QueryRequest(0x77, 1)],
        matrix_id="M-RESET-PIPE-OFFSET",
        reset_mode="short_reset",
        timing="same_cycle_enq",
        context="short reset release enqueue",
    )
    assert same_cycle.hits == (0, 0, 0)
    for age in range(4):
        observed = await uca_counter_filter_env.step(
            queries=[QueryRequest(0x77, 1)],
            matrix_id="M-RESET-PIPE-OFFSET",
            reset_mode="short_reset",
            timing="next_edge_after_enq" if age == 0 else "steady",
            context=f"short reset lifecycle age {age}",
        )
        assert observed.hits == (1, 0, 0), f"short reset age {age} should remain visible"
    expired = await uca_counter_filter_env.step(
        queries=[QueryRequest(0x77, 1)],
        matrix_id="M-RESET-PIPE-OFFSET",
        reset_mode="short_reset",
        context="short reset expiry",
    )
    assert expired.hits == (0, 0, 0)


@pytest.mark.scenario("S-ENQ-PORTS")
async def test_enq_ports(uca_counter_filter_env):
    """Enqueue with every legal port subset and verify valid identities hit while invalid ports do not."""
    identities = [(0x30, 0), (0x31, 1), (0x32, 2)]
    for subset in ((0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)):
        await uca_counter_filter_env.reset()
        loads = [
            LoadRequest(*identities[port]) if port in subset else None
            for port in range(3)
        ]
        await uca_counter_filter_env.enqueue(loads)
        result = await uca_counter_filter_env.query(
            [QueryRequest(*identities[port]) for port in range(3)],
            matrix_id="M-ENQ-PORT-COMBOS",
        )
        assert all(result.hits[port] == int(port in subset) for port in range(3))
        await uca_counter_filter_env.drain(4)
        expired = await uca_counter_filter_env.query(
            [QueryRequest(*identities[port]) for port in subset],
            matrix_id="M-ENQ-PORT-COMBOS",
        )
        assert expired.hits == (0, 0, 0)


@pytest.mark.scenario("S-ENQ-RANGE")
async def test_enq_range(uca_counter_filter_env):
    """Enqueue idx boundary/middle values and all ways, then verify exact matching and neighbors."""
    await uca_counter_filter_env.reset()
    entries = [(0x00, 0), (0x01, 1), (0x7F, 2), (0x80, 3), (0xFE, 0), (0xFF, 1)]
    await uca_counter_filter_env.enqueue([LoadRequest(*entry) for entry in entries[:3]])
    await uca_counter_filter_env.enqueue([LoadRequest(*entry) for entry in entries[3:]])
    first = await uca_counter_filter_env.query(
        [QueryRequest(*entry) for entry in entries[:3]],
        matrix_id="M-ENQ-IDX-WAY-RANGE",
    )
    assert first.hits == (1, 1, 1)
    second = await uca_counter_filter_env.query(
        [QueryRequest(*entry) for entry in entries[3:]],
        matrix_id="M-ENQ-IDX-WAY-RANGE",
    )
    assert second.hits == (1, 1, 1)
    neighbors = await uca_counter_filter_env.query(
        [QueryRequest(0x00, 1), QueryRequest(0x01, 0), QueryRequest(0x7F, 3)],
        matrix_id="M-ENQ-IDX-WAY-RANGE",
    )
    assert neighbors.hits == (0, 0, 0)
    await uca_counter_filter_env.drain(4)
    expired = await uca_counter_filter_env.query(
        [QueryRequest(*entries[0])],
        matrix_id="M-ENQ-IDX-WAY-RANGE",
    )
    assert expired.hits == (0, 0, 0)


@pytest.mark.scenario("S-QUERY-PORTS")
async def test_query_way_idx(uca_counter_filter_env):
    """Query all ways and idx boundaries, including exact matches and neighbors."""
    await uca_counter_filter_env.reset()
    entries = [(0x00, 0), (0x01, 1), (0x7F, 2), (0x80, 3), (0xFE, 0), (0xFF, 1)]
    await uca_counter_filter_env.enqueue([LoadRequest(*entry) for entry in entries[:3]])
    await uca_counter_filter_env.enqueue([LoadRequest(*entry) for entry in entries[3:]])
    first = await uca_counter_filter_env.query(
        [QueryRequest(*entry) for entry in entries[:3]],
        matrix_id="M-QUERY-WAY-IDX",
    )
    assert first.hits == (1, 1, 1)
    second = await uca_counter_filter_env.query(
        [QueryRequest(*entry) for entry in entries[3:]],
        matrix_id="M-QUERY-WAY-IDX",
    )
    assert second.hits == (1, 1, 1)
    neighbors = await uca_counter_filter_env.query(
        [QueryRequest(0x00, 1), QueryRequest(0x01, 0), QueryRequest(0xFF, 0)],
        matrix_id="M-QUERY-WAY-IDX",
    )
    assert neighbors.hits == (0, 0, 0)
    await uca_counter_filter_env.drain(4)
    expired = await uca_counter_filter_env.query(
        [QueryRequest(*entries[0]), QueryRequest(*entries[3])],
        matrix_id="M-QUERY-WAY-IDX",
    )
    assert expired.hits == (0, 0, 0)


@pytest.mark.scenario("S-LIFETIME")
async def test_lifetime(uca_counter_filter_env):
    """Track entries across age 0..3 hits and the following expired miss cycle by cycle."""
    await uca_counter_filter_env.reset()
    await uca_counter_filter_env.enqueue([LoadRequest(0x10, 1)])
    for _ in range(4):
        result = await uca_counter_filter_env.query(
            [QueryRequest(0x10, 1)],
            matrix_id="M-LIFETIME-AGE03",
        )
        assert result.hits == (1, 0, 0)
        await uca_counter_filter_env.tick()
    expired = await uca_counter_filter_env.query(
        [QueryRequest(0x10, 1)],
        matrix_id="M-LIFETIME-EXPIRE",
    )
    assert expired.hits == (0, 0, 0)
    await uca_counter_filter_env.enqueue([LoadRequest(0x20, 2)])
    for _ in range(4):
        hit_b = await uca_counter_filter_env.query(
            [QueryRequest(0x20, 2)],
            matrix_id="M-LIFETIME-AGE03",
        )
        assert hit_b.hits == (1, 0, 0)
        await uca_counter_filter_env.tick()
    miss_b = await uca_counter_filter_env.query(
        [QueryRequest(0x20, 2)],
        matrix_id="M-LIFETIME-EXPIRE",
    )
    assert miss_b.hits == (0, 0, 0)


@pytest.mark.scenario("S-CAPACITY-DUP")
async def test_capacity_duplicate(uca_counter_filter_env):
    """Create duplicate identities across ports and cycles, then verify hits persist until latest expiry."""
    await uca_counter_filter_env.reset()
    same = LoadRequest(0x07, 0)
    for cycle in range(2):
        during = await uca_counter_filter_env.step(
            loads=[same, same, same],
            queries=[QueryRequest(0x07, 0)],
            matrix_id="M-CAPACITY-DUPLICATE",
            context=f"duplicate enqueue cycle {cycle}",
        )
        assert during.hits == ((0, 0, 0) if cycle == 0 else (1, 0, 0))
    for cycle in range(4):
        draining = await uca_counter_filter_env.step(
            queries=[QueryRequest(0x07, 0)],
            matrix_id="M-CAPACITY-DUPLICATE",
            context=f"duplicate drain cycle {cycle}",
        )
        assert draining.hits == (1, 0, 0)
    miss = await uca_counter_filter_env.query(
        [QueryRequest(0x07, 0)],
        matrix_id="M-CAPACITY-DUPLICATE",
    )
    assert miss.hits == (0, 0, 0)
    other = LoadRequest(0x08, 1)
    await uca_counter_filter_env.enqueue([other, other, other])
    second = await uca_counter_filter_env.query(
        [QueryRequest(0x08, 1)],
        matrix_id="M-CAPACITY-DUPLICATE",
    )
    assert second.hits == (1, 0, 0)
    await uca_counter_filter_env.drain(4)
    second_miss = await uca_counter_filter_env.query(
        [QueryRequest(0x08, 1)],
        matrix_id="M-CAPACITY-DUPLICATE",
    )
    assert second_miss.hits == (0, 0, 0)


@pytest.mark.scenario("S-CAPACITY-FULLWRAP")
async def test_capacity_fullwrap(uca_counter_filter_env):
    """Run full-bandwidth legal traffic past 15-slot wrap and drain all identities without loss."""
    await uca_counter_filter_env.reset()
    batches = []
    for cycle in range(8):
        batch = [(0x40 + cycle * 3 + port, port) for port in range(3)]
        batches.append(batch)
        accepted = await uca_counter_filter_env.enqueue([LoadRequest(*entry) for entry in batch])
        assert accepted.occupancy <= 12
        newest = await uca_counter_filter_env.query(
            [QueryRequest(*entry) for entry in batch],
            matrix_id="M-CAPACITY-FULLBANDWIDTH",
        )
        assert newest.hits == (1, 1, 1)
        if cycle >= 4:
            old = batches[cycle - 4][0]
            middle = batches[cycle - 2][0]
            latest = batches[cycle][0]
            wrap = await uca_counter_filter_env.query(
                [QueryRequest(*old), QueryRequest(*middle), QueryRequest(*latest)],
                matrix_id="M-CAPACITY-WRAP",
            )
            assert wrap.hits == (0, 1, 1)
    await uca_counter_filter_env.drain(4)
    expired = await uca_counter_filter_env.query(
        [QueryRequest(*batches[-1][0])],
        matrix_id="M-CAPACITY-FULLBANDWIDTH",
    )
    assert expired.hits == (0, 0, 0)
    assert await uca_counter_filter_env.finish() == 0


@pytest.mark.scenario("S-CAPACITY-FULLWRAP")
async def test_capacity_full_partial_ports(uca_counter_filter_env):
    """At legal 12-entry occupancy, enqueue one and two ports while older entries expire."""
    await uca_counter_filter_env.reset()
    batches = []
    for cycle in range(4):
        batch = [(0x60 + cycle * 3 + port, port) for port in range(3)]
        batches.append(batch)
        result = await uca_counter_filter_env.enqueue([LoadRequest(*entry) for entry in batch])
        assert result.occupancy == (cycle + 1) * 3
    assert result.occupancy == 12
    one = await uca_counter_filter_env.step(
        loads=[LoadRequest(0x78, 0)],
        queries=[QueryRequest(*batches[0][0])],
        matrix_id="M-CAPACITY-FULLBANDWIDTH",
        context="max inflight one-port enqueue",
    )
    assert one.hits == (1, 0, 0)
    assert one.occupancy == 10
    new_one = await uca_counter_filter_env.query(
        [QueryRequest(0x78, 0)],
        matrix_id="M-CAPACITY-FULLBANDWIDTH",
    )
    assert new_one.hits == (1, 0, 0)
    expired_old = await uca_counter_filter_env.query(
        [QueryRequest(*batches[0][0])],
        matrix_id="M-CAPACITY-FULLBANDWIDTH",
    )
    assert expired_old.hits == (0, 0, 0)
    await uca_counter_filter_env.drain(4)
    assert await uca_counter_filter_env.finish() == 0

    batches = []
    for cycle in range(4):
        batch = [(0x88 + cycle * 3 + port, port) for port in range(3)]
        batches.append(batch)
        result = await uca_counter_filter_env.enqueue([LoadRequest(*entry) for entry in batch])
        assert result.occupancy == (cycle + 1) * 3
    assert result.occupancy == 12
    two = await uca_counter_filter_env.step(
        loads=[LoadRequest(0x9A, 1), LoadRequest(0x9B, 2)],
        queries=[QueryRequest(*batches[0][0])],
        matrix_id="M-CAPACITY-FULLBANDWIDTH",
        context="max inflight two-port enqueue",
    )
    assert two.hits == (1, 0, 0)
    assert two.occupancy == 11
    new_two = await uca_counter_filter_env.query(
        [QueryRequest(0x9A, 1), QueryRequest(0x9B, 2)],
        matrix_id="M-CAPACITY-FULLBANDWIDTH",
    )
    assert new_two.hits == (1, 1, 0)
    await uca_counter_filter_env.drain(4)
    miss = await uca_counter_filter_env.query(
        [QueryRequest(0x9A, 1), QueryRequest(0x9B, 2)],
        matrix_id="M-CAPACITY-FULLBANDWIDTH",
    )
    assert miss.hits == (0, 0, 0)
    assert await uca_counter_filter_env.finish() == 0


@pytest.mark.scenario("S-CAPACITY-FULLWRAP")
async def test_capacity_payload_toggle(uca_counter_filter_env):
    """Exercise full-bandwidth wrap payload bit transitions and port2 slot4 allocation."""
    await uca_counter_filter_env.reset()
    result = await uca_counter_filter_env.enqueue([LoadRequest(0xFF, 3), LoadRequest(0xFF, 3)])
    assert result.occupancy == 2
    for _ in range(5):
        result = await uca_counter_filter_env.step(
            loads=[LoadRequest(0xFF, 3)] * 3,
            queries=[QueryRequest(0xFF, 3), QueryRequest(0x00, 0)],
            matrix_id="M-CAPACITY-FULLBANDWIDTH",
            context="payload one pass",
        )
        assert result.occupancy <= 12
    for _ in range(5):
        result = await uca_counter_filter_env.step(
            loads=[LoadRequest(0x00, 0)] * 3,
            queries=[QueryRequest(0xFF, 3), QueryRequest(0x00, 0)],
            matrix_id="M-CAPACITY-FULLBANDWIDTH",
            context="payload zero pass",
        )
        assert result.occupancy <= 12
    final = await uca_counter_filter_env.query(
        [QueryRequest(0x00, 0), QueryRequest(0xFF, 3)],
        matrix_id="M-CAPACITY-WRAP",
    )
    assert final.hits == (1, 0, 0)
    await uca_counter_filter_env.drain(4)
    miss = await uca_counter_filter_env.query(
        [QueryRequest(0x00, 0), QueryRequest(0xFF, 3)],
        matrix_id="M-CAPACITY-WRAP",
    )
    assert miss.hits == (0, 0, 0)
    assert await uca_counter_filter_env.finish() == 0


@pytest.mark.scenario("S-SAMECYCLE")
async def test_samecycle(uca_counter_filter_env):
    """Check same-cycle enqueue invisibility and next-edge visibility, including an existing identity."""
    await uca_counter_filter_env.reset()
    same_cycle = await uca_counter_filter_env.step(
        loads=[LoadRequest(0x23, 3)],
        queries=[QueryRequest(0x23, 3)],
        matrix_id="M-SAMECYCLE-SAME-CYCLE",
        timing="same_cycle_enq",
        context="same-cycle enqueue query",
    )
    assert same_cycle.hits == (0, 0, 0)
    visible = await uca_counter_filter_env.query(
        [QueryRequest(0x23, 3)],
        matrix_id="M-SAMECYCLE-NEXT-EDGE",
        timing="next_edge_after_enq",
    )
    assert visible.hits == (1, 0, 0)
    second = await uca_counter_filter_env.step(
        loads=[LoadRequest(0x24, 0)],
        queries=[QueryRequest(0x23, 3), QueryRequest(0x24, 0)],
        matrix_id="M-SAMECYCLE-SAME-CYCLE",
        timing="same_cycle_enq",
        context="same-cycle existing and new query",
    )
    assert second.hits == (1, 0, 0)
    visible_new = await uca_counter_filter_env.query(
        [QueryRequest(0x24, 0)],
        matrix_id="M-SAMECYCLE-NEXT-EDGE",
        timing="next_edge_after_enq",
    )
    assert visible_new.hits == (1, 0, 0)
    await uca_counter_filter_env.drain(4)
    expired = await uca_counter_filter_env.query(
        [QueryRequest(0x23, 3), QueryRequest(0x24, 0)],
        matrix_id="M-SAMECYCLE-NEXT-EDGE",
    )
    assert expired.hits == (0, 0, 0)
    assert await uca_counter_filter_env.finish() == 0


@pytest.mark.random
@pytest.mark.scenario("S-MIXED-LEGAL")
async def test_mixed_legal(uca_counter_filter_env, request):
    """Drive a reproducible legal mixed enqueue/query history and compare every query response."""
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    await uca_counter_filter_env.reset()
    for cycle in range(40):
        loads = []
        count = rng.choice((0, 1, 1, 2, 3))
        for _ in range(count):
            if loads and rng.random() < 0.2:
                loads.append(loads[0])
            else:
                loads.append(LoadRequest(rng.randrange(256), rng.randrange(4)))
        queries = []
        for _ in range(3):
            if rng.random() < 0.2:
                queries.append(None)
            elif rng.random() < 0.5 and loads:
                load = loads[rng.randrange(len(loads))]
                queries.append(QueryRequest(load.idx, load.way, True))
            else:
                queries.append(
                    QueryRequest(
                        rng.randrange(256),
                        rng.randrange(4),
                        rng.random() < 0.8,
                    )
                )
        await uca_counter_filter_env.step(
            loads=loads,
            queries=queries,
            matrix_id="M-MIXED-LEGAL",
            context=f"mixed cycle {cycle} seed={seed}",
        )
    await uca_counter_filter_env.drain(4)
    miss = await uca_counter_filter_env.query(
        [QueryRequest(0x00, 0)],
        matrix_id="M-MIXED-LEGAL",
    )
    assert miss.hits == (0, 0, 0)
    assert await uca_counter_filter_env.finish() == 0
