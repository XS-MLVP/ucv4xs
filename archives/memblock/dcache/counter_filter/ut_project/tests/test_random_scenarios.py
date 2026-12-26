"""Constrained-random real native DUT cases for CounterFilter.

Each case uses the requested run seed, passed both to the native DUT fixture
(`--toffee-ut-seed` -> `+verilator+seed+...`) and to the local stimulus
generator, so targeted and full runs can be reconciled.  Stimulus is generated
only inside the candidate legal domain, and expected query responses are
computed from a local independent input-history oracle (active identities and
their 4-cycle lifetime) rather than from RTL state.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

import pytest

from transactions import (
    EnqBatch,
    EnqPortOffer,
    QueryBatch,
    QueryPortRequest,
)

IDX_MAX = 0xFF
WAY_MAX = 0x3
LIFETIME_CYCLES = 4
MAX_LEGAL_OCCUPANCY = 12
PHYSICAL_SLOTS = 15
BOUNDARY_IDX = (0x00, 0x01, 0x7F, 0x80, 0xFF)


@dataclass
class _LocalEntry:
    line: tuple[int, int]
    birth_edge: int


class _LocalLifecycleOracle:
    """Independent reference built only from the legal input history."""

    def __init__(self) -> None:
        self.entries: list[_LocalEntry] = []
        self.edge_index = 0
        self.enq_ptr = 0
        self.deq_ptr = 0
        self.enq_wraps = 0
        self.deq_wraps = 0
        self.total_enqueued = 0
        self.max_occupancy = 0
        self.duplicate_enqueues = 0
        self.seen_lines: set[tuple[int, int]] = set()

    @property
    def occupancy(self) -> int:
        return len(self.entries)

    @property
    def active_lines(self) -> set[tuple[int, int]]:
        return {entry.line for entry in self.entries}

    def due_count(self, edge: int) -> int:
        return sum(
            1 for entry in self.entries if entry.birth_edge == edge - LIFETIME_CYCLES
        )

    def query_expected(self, query: QueryBatch) -> tuple[int, int, int]:
        active = self.active_lines
        return tuple(
            1 if request.valid == 1 and (request.idx, request.way) in active else 0
            for request in query.ports
        )

    def advance(self, edge: int, enq: EnqBatch) -> int:
        due = [
            entry
            for entry in self.entries
            if entry.birth_edge == edge - LIFETIME_CYCLES
        ]
        self.entries = [
            entry
            for entry in self.entries
            if entry.birth_edge != edge - LIFETIME_CYCLES
        ]
        if due:
            next_deq = self.deq_ptr + len(due)
            if next_deq >= PHYSICAL_SLOTS:
                self.deq_wraps += 1
            self.deq_ptr = next_deq % PHYSICAL_SLOTS

        accepted = enq.identities
        if accepted:
            next_enq = self.enq_ptr + len(accepted)
            if next_enq >= PHYSICAL_SLOTS:
                self.enq_wraps += 1
            self.enq_ptr = next_enq % PHYSICAL_SLOTS

        for line in accepted:
            if line in self.seen_lines:
                self.duplicate_enqueues += 1
            self.seen_lines.add(line)
            self.entries.append(_LocalEntry(line=line, birth_edge=edge))
        self.total_enqueued += len(accepted)
        self.max_occupancy = max(self.max_occupancy, len(self.entries))
        return len(self.entries)


def _neighbor(rng: random.Random, line: tuple[int, int]) -> tuple[int, int]:
    idx, way = line
    if rng.random() < 0.6:
        return (idx ^ (1 << rng.randrange(8)), way)
    return (idx, way ^ (1 << rng.randrange(2)))


def _random_line_for_enq(
    rng: random.Random,
    active: list[tuple[int, int]],
    recent: list[tuple[int, int]],
) -> tuple[int, int]:
    roll = rng.random()
    if roll < 0.25 and active:
        return rng.choice(active)
    if roll < 0.40 and recent:
        return rng.choice(recent)
    if roll < 0.60:
        return (rng.choice(BOUNDARY_IDX), rng.randrange(WAY_MAX + 1))
    return (rng.randrange(IDX_MAX + 1), rng.randrange(WAY_MAX + 1))


def _random_enq(
    rng: random.Random,
    oracle: _LocalLifecycleOracle,
    recent: list[tuple[int, int]],
) -> EnqBatch:
    edge = oracle.edge_index
    free_after_due = MAX_LEGAL_OCCUPANCY - (
        oracle.occupancy - oracle.due_count(edge)
    )
    max_k = min(3, max(0, free_after_due))
    weights = [1, 1, 2, 4][: max_k + 1]
    count = rng.choices(range(max_k + 1), weights=weights)[0]
    chosen_ports = set(rng.sample(range(3), count))
    active = sorted(oracle.active_lines)
    offers: dict[int, object] = {}
    for port in range(3):
        if port in chosen_ports:
            offers[port] = _random_line_for_enq(rng, active, recent)
        elif rng.random() < 0.4:
            offers[port] = EnqPortOffer(
                0, rng.randrange(IDX_MAX + 1), rng.randrange(WAY_MAX + 1)
            )
    return EnqBatch.from_ports(offers)


def _random_query(
    rng: random.Random,
    active: set[tuple[int, int]],
    recent: list[tuple[int, int]],
) -> QueryBatch:
    active_list = sorted(active)
    ports: dict[int, object] = {}
    for port in range(3):
        if rng.random() < 0.72:
            roll = rng.random()
            if roll < 0.45 and active_list:
                line = rng.choice(active_list)
            elif roll < 0.65 and active_list:
                line = _neighbor(rng, rng.choice(active_list))
            elif roll < 0.80 and recent:
                line = rng.choice(recent)
            elif roll < 0.90:
                line = (rng.choice(BOUNDARY_IDX), rng.randrange(WAY_MAX + 1))
            else:
                line = (rng.randrange(IDX_MAX + 1), rng.randrange(WAY_MAX + 1))
            ports[port] = line
        else:
            if active_list and rng.random() < 0.5:
                line = rng.choice(active_list)
            else:
                line = (rng.randrange(IDX_MAX + 1), rng.randrange(WAY_MAX + 1))
            ports[port] = QueryPortRequest(0, line[0], line[1])
    return QueryBatch.from_ports(ports)


@pytest.mark.random
@pytest.mark.scenario("SC-ENQ-MULTI-PORT")
@pytest.mark.scenario("SC-ENQ-PAYLOAD-BOUNDARY")
@pytest.mark.scenario("SC-ENQ-INVALID-PORT")
@pytest.mark.scenario("SC-QUERY-HIT-MISS")
@pytest.mark.scenario("SC-QUERY-PARALLEL-IND")
@pytest.mark.scenario("SC-LIFETIME-BATCH")
@pytest.mark.scenario("SC-CAPACITY-WRAP")
@pytest.mark.scenario("SC-CAPACITY-DUP")
@pytest.mark.scenario("SC-SAME-CYCLE-ENQ-QUERY")
@pytest.mark.scenario("SC-LEGAL-DOMAIN-MAX")
async def test_random_legal_domain_traffic(env, requested_seed):
    """Constrained-random legal bandwidth, duplicate and query combinations."""
    assert env.seed == requested_seed
    rng = random.Random(requested_seed)
    oracle = _LocalLifecycleOracle()
    recent: list[tuple[int, int]] = []
    stats = {
        "hits": 0,
        "misses": 0,
        "invalid_queries": 0,
        "multi_port_cycles": 0,
        "single_port_cycles": 0,
        "same_cycle_pairs": 0,
    }

    await env.reset()
    for _ in range(96):
        edge = oracle.edge_index
        enq = _random_enq(rng, oracle, recent)
        query = _random_query(rng, oracle.active_lines, recent)
        active_before = oracle.active_lines
        expected = oracle.query_expected(query)
        result = await env.cycle_result(enq, query)
        assert result.observation.edge_index == edge
        assert result.observation.responses == expected, (
            edge,
            enq.identities,
            [(r.valid, r.idx, r.way) for r in query.ports],
            result.observation.responses,
            expected,
        )
        assert result.accepted.accepted_lines == enq.identities
        assert result.accepted.occupancy_before == oracle.occupancy
        occupancy_after = oracle.advance(edge, enq)
        assert result.accepted.occupancy_after == occupancy_after
        assert occupancy_after <= MAX_LEGAL_OCCUPANCY
        oracle.edge_index += 1

        if enq.count == 3:
            stats["multi_port_cycles"] += 1
        elif enq.count == 1:
            stats["single_port_cycles"] += 1
        for request, resp in zip(query.ports, result.observation.responses):
            if request.valid == 0:
                stats["invalid_queries"] += 1
                assert resp == 0
            elif resp == 1:
                stats["hits"] += 1
            else:
                stats["misses"] += 1
            if (
                request.valid == 1
                and (request.idx, request.way) in enq.identities
                and (request.idx, request.way) not in active_before
            ):
                stats["same_cycle_pairs"] += 1
        for line in enq.identities:
            recent.append(line)
        if len(recent) > 16:
            recent = recent[-16:]

    assert stats["hits"] > 0 and stats["misses"] > 0
    assert stats["invalid_queries"] > 0
    assert stats["multi_port_cycles"] > 0 and stats["single_port_cycles"] > 0
    assert stats["same_cycle_pairs"] > 0
    assert oracle.duplicate_enqueues > 0
    assert oracle.total_enqueued >= 20
    assert oracle.enq_wraps >= 1 and oracle.deq_wraps >= 1
    assert oracle.max_occupancy >= 10

    tail = sorted(oracle.seen_lines)[:3]
    while len(tail) < 3:
        tail.append((rng.randrange(IDX_MAX + 1), rng.randrange(WAY_MAX + 1)))
    tail_query = QueryBatch.from_ports({port: line for port, line in enumerate(tail)})
    advanced = await env.drain(timeout_cycles=8, query=tail_query)
    assert advanced > 0
    assert await env.query(tail_query) == (0, 0, 0)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.random
@pytest.mark.scenario("SC-QUERY-COMBINATIONAL")
@pytest.mark.scenario("SC-QUERY-HIT-MISS")
@pytest.mark.scenario("SC-QUERY-PARALLEL-IND")
async def test_random_comb_query_switching(env, requested_seed):
    """Random same-cycle query switching without clock edges or side effects."""
    assert env.seed == requested_seed
    rng = random.Random(requested_seed ^ 0x5A5A)
    await env.reset()
    lines = [(0x2A, 1), (0x2A, 2), (0x7F, 0), (0x80, 3), (0x00, 0)]
    for batch_lines in (lines[:3], lines[3:]):
        enq = EnqBatch.from_ports(
            {port: line for port, line in enumerate(batch_lines)}
        )
        result = await env.cycle_result(enq, QueryBatch.idle())
        assert result.accepted.accepted_lines == enq.identities
    active = set(lines)
    edge_before = env.model.edge_index

    hits = misses = invalid = 0
    for _ in range(40):
        query = _random_query(rng, active, lines)
        expected = tuple(
            1 if request.valid == 1 and (request.idx, request.way) in active else 0
            for request in query.ports
        )
        observation = await env.evaluate(query)
        assert observation.edge_index == edge_before
        assert observation.responses == expected, (
            [(r.valid, r.idx, r.way) for r in query.ports],
            observation.responses,
            expected,
        )
        for request, resp in zip(query.ports, observation.responses):
            if request.valid == 0:
                invalid += 1
            elif resp == 1:
                hits += 1
            else:
                misses += 1
    assert hits > 0 and misses > 0 and invalid > 0

    # Queries must not have side effects: active set is unchanged.
    assert await env.query(
        QueryBatch.from_ports(
            {0: lines[0], 1: QueryPortRequest(0, *lines[0]), 2: (0x2A, 3)}
        )
    ) == (1, 0, 0)
    assert await env.query(
        QueryBatch.from_ports({0: (0x2A, 3), 1: lines[1], 2: QueryPortRequest(0, *lines[4])})
    ) == (0, 1, 0)

    query = _random_query(rng, active, lines)
    expected = tuple(
        1 if request.valid == 1 and (request.idx, request.way) in active else 0
        for request in query.ports
    )
    obs = await env.cycle(query=query)
    assert obs.responses == expected

    await env.drain(timeout_cycles=8)
    assert await env.query(QueryBatch.from_ports({0: lines[0], 1: lines[3], 2: lines[4]})) == (0, 0, 0)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()
