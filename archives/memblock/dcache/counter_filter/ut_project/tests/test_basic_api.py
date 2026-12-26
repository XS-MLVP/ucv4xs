"""Real native DUT basic transaction API functional cases for CounterFilter.

Every case is marked `api` (real DUT basic API functional test) and tagged with
the verification-spec scenario id(s) it exercises.  Expected responses are
computed from the independent input history / fixed contract answers in the
test itself; the environment's independent model and scoreboard compare all
three query ports on every combinational snapshot and every rising edge.
Each case ends with bounded drain/finish conservation checks.
"""

from __future__ import annotations

import pytest

from transactions import (
    EnqBatch,
    EnqPortOffer,
    QueryBatch,
    QueryPortRequest,
)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-EMPTY-CLEAN")
async def test_reset_empty_clean(env):
    """Clean reset leaves the committed set empty on all query ports."""
    await env.reset()
    responses = await env.query(
        QueryBatch.from_ports(
            {
                0: (0x00, 0),
                1: (0xFF, 3),
                2: QueryPortRequest(0, 0xFF, 3),
            }
        )
    )
    assert responses == (0, 0, 0)

    responses = await env.query(
        QueryBatch.from_ports(
            {
                0: QueryPortRequest(0, 0x00, 0),
                1: (0x01, 1),
                2: (0x80, 2),
            }
        )
    )
    assert responses == (0, 0, 0)

    await env.reset()
    responses = await env.query(
        QueryBatch.from_ports(
            {0: (0xFF, 3), 1: (0x00, 0), 2: QueryPortRequest(0, 0x12, 1)}
        )
    )
    assert responses == (0, 0, 0)

    summary = await env.finish(
        timeout_cycles=20, observe_cycles=1, require_drained=True
    )
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()
    assert summary.cycles_checked == env.cycle_index


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-ASYNC-CLEAR")
async def test_reset_async_clear(env):
    """Asynchronous reset clears an active hit without waiting for a clock edge."""
    await env.reset()
    line = (0x44, 2)
    accepted = await env.enqueue(EnqBatch.single(*line, port=1))
    assert accepted.accepted_lines == (line,)
    assert accepted.occupancy_before == 0
    assert accepted.occupancy_after == 1
    assert await env.query(QueryBatch.single(*line, port=1)) == (0, 1, 0)

    record = await env.assert_reset()
    assert record.cleared_entries == 1
    assert record.cleared_lines == ((line, 1),)
    assert await env.query(QueryBatch.single(*line, port=1)) == (0, 0, 0)

    await env.hold_reset(5)
    await env.release_reset(advance=True)
    assert await env.query(
        QueryBatch.from_ports(
            {0: line, 1: QueryPortRequest(0, line[0], line[1]), 2: (0x01, 1)}
        )
    ) == (0, 0, 0)

    accepted = await env.enqueue(EnqBatch.single(0x55, 3, port=2))
    assert accepted.accepted_lines == ((0x55, 3),)
    assert await env.query(QueryBatch.single(0x55, 3, port=2)) == (0, 0, 1)
    assert await env.query(QueryBatch.single(*line, port=1)) == (0, 0, 0)

    await env.drain(timeout_cycles=8)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-LONG-CONTROL")
async def test_reset_long_control(env):
    """Clean long reset clears in-flight age3 entries and new traffic behaves normally."""
    await env.reset()
    old = [(0x10, 0), (0x11, 1), (0x12, 2)]
    obs = await env.cycle(
        EnqBatch.from_ports({i: old[i] for i in range(3)}), QueryBatch.idle()
    )
    assert obs.responses == (0, 0, 0)
    for _ in range(3):
        obs = await env.cycle(
            query=QueryBatch.from_ports({i: old[i] for i in range(3)})
        )
        assert obs.responses == (1, 1, 1)

    record = await env.reset()
    assert record.cleared_entries == 3
    assert await env.query(
        QueryBatch.from_ports({i: old[i] for i in range(3)})
    ) == (0, 0, 0)

    new = [(0x20, 0), (0x21, 1), (0x22, 2)]
    result = await env.cycle_result(
        EnqBatch.from_ports({i: new[i] for i in range(3)}),
        QueryBatch.from_ports({i: new[i] for i in range(3)}),
    )
    assert result.observation.responses == (0, 0, 0)
    assert result.accepted.accepted_lines == tuple(new)
    assert result.accepted.occupancy_after == 3
    for _ in range(4):
        obs = await env.cycle(
            query=QueryBatch.from_ports({i: new[i] for i in range(3)})
        )
        assert obs.responses == (1, 1, 1)
    assert await env.query(
        QueryBatch.from_ports({i: new[i] for i in range(3)})
    ) == (0, 0, 0)

    accepted = await env.enqueue(EnqBatch.single(0x30, 3, port=0))
    assert accepted.accepted_lines == ((0x30, 3),)
    assert await env.query(QueryBatch.single(0x30, 3, port=0)) == (1, 0, 0)
    await env.drain(timeout_cycles=8)
    assert await env.query(QueryBatch.single(0x30, 3, port=0)) == (0, 0, 0)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-SINGLE-PORT")
async def test_enq_single_port(env):
    """Each ld_in port accepts a single legal line that is visible and then expires."""
    cases = [(0, (0x00, 0)), (1, (0xFF, 3)), (2, (0x12, 1))]
    for port, (idx, way) in cases:
        await env.reset()
        accepted = await env.enqueue(EnqBatch.single(idx, way, port=port))
        assert accepted.accepted_lines == ((idx, way),)
        assert accepted.occupancy_before == 0
        assert accepted.occupancy_after == 1

        assert await env.query(
            QueryBatch.from_ports(
                {
                    0: (idx, way),
                    1: QueryPortRequest(0, idx, way),
                    2: (idx ^ 0x01, way),
                }
            )
        ) == (1, 0, 0)

        for query_port in (0, 1, 2):
            responses = await env.query(QueryBatch.single(idx, way, port=query_port))
            assert responses[query_port] == 1
            assert sum(responses) == 1

        for _ in range(4):
            obs = await env.cycle(query=QueryBatch.single(idx, way, port=port))
            assert obs.responses[port] == 1
        miss = await env.query(QueryBatch.single(idx, way, port=port))
        assert miss[port] == 0
        assert env.outstanding == 0

    await env.drain(timeout_cycles=8)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-MULTI-PORT")
async def test_enq_multi_port(env):
    """Two- and three-port batches become visible together and expire as a batch."""
    cases = [
        {0: (0x40, 0), 1: (0x41, 1)},
        {0: (0x42, 2), 2: (0x43, 3)},
        {1: (0x44, 0), 2: (0x45, 1)},
        {0: (0x46, 2), 1: (0x47, 3), 2: (0x48, 0)},
    ]
    for ports in cases:
        await env.reset()
        expected_lines = tuple(ports[p] for p in sorted(ports))
        assert expected_lines == EnqBatch.from_ports(ports).identities
        accepted = await env.enqueue(EnqBatch.from_ports(ports))
        assert accepted.accepted_lines == expected_lines
        assert accepted.occupancy_after == len(expected_lines)
        query = QueryBatch.from_ports(
            {
                i: expected_lines[i] if i < len(expected_lines) else None
                for i in range(3)
            }
        )
        expected = tuple(1 if i < len(expected_lines) else 0 for i in range(3))
        for _ in range(4):
            obs = await env.cycle(query=query)
            assert obs.responses == expected
        assert await env.query(query) == (0, 0, 0)
        assert env.outstanding == 0

    await env.drain(timeout_cycles=8)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-MULTI-PORT")
@pytest.mark.scenario("SC-CAPACITY-DUP")
async def test_enq_same_cycle_duplicate_batches(env):
    """Same-cycle duplicate identities occupy distinct slots and expire as one batch."""
    cases = [
        # 2-port duplicate: batch_2 x duplicate_same_line
        ({0: (0xA0, 0), 1: (0xA0, 0)}, ((0xA0, 0), (0xA0, 0)), (0xA1, 0)),
        # 3-port duplicate: batch_3 x duplicate_same_line
        (
            {0: (0xA4, 1), 1: (0xA4, 1), 2: (0xA4, 1)},
            ((0xA4, 1), (0xA4, 1), (0xA4, 1)),
            (0xA4, 2),
        ),
        # 3-port mixed duplicate: batch_3 x mixed_duplicate (two copies + one other line)
        (
            {0: (0xA8, 2), 1: (0xA9, 3), 2: (0xA8, 2)},
            ((0xA8, 2), (0xA9, 3), (0xA8, 2)),
            (0xA8, 1),
        ),
    ]
    for ports, expected_lines, neighbor in cases:
        await env.reset()
        batch = EnqBatch.from_ports(ports)
        assert batch.identities == expected_lines
        accepted = await env.enqueue(batch)
        assert accepted.accepted_lines == expected_lines
        assert accepted.occupancy_before == 0
        assert accepted.occupancy_after == len(expected_lines)

        distinct = tuple(dict.fromkeys(expected_lines))
        query_ports = {}
        for port in range(3):
            query_ports[port] = distinct[port] if port < len(distinct) else neighbor
        query = QueryBatch.from_ports(query_ports)
        expected = tuple(
            1 if query_ports[port] in distinct else 0 for port in range(3)
        )
        # age0..3: every valid port accepted a copy, duplicate identity hits,
        # the non-member neighbor misses on every query port.
        for _ in range(4):
            obs = await env.cycle(query=query)
            assert obs.responses == expected
        # E4 clears the whole batch at once; no duplicate copy survives.
        assert await env.query(query) == (0, 0, 0)
        assert env.outstanding == 0

    await env.drain(timeout_cycles=8)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-PAYLOAD-BOUNDARY")
async def test_enq_payload_boundary(env):
    """Exact 8-bit idx and 2-bit way equality: every single-bit flip must miss."""
    boundary = [(0x00, 0), (0xFF, 3), (0x80, 2), (0x7F, 1)]
    for idx, way in boundary:
        await env.reset()
        accepted = await env.enqueue(EnqBatch.single(idx, way, port=0))
        assert accepted.accepted_lines == ((idx, way),)

        neighbors = [(idx ^ (1 << bit), way) for bit in range(8)]
        neighbors += [(idx, way ^ (1 << bit)) for bit in range(2)]
        assert len(neighbors) == 10
        for batch_index, start in enumerate(range(0, len(neighbors), 2)):
            pair = neighbors[start : start + 2]
            exact_port = batch_index % 3
            other_ports = [p for p in range(3) if p != exact_port]
            query_ports = {exact_port: (idx, way)}
            for p, line in zip(other_ports, pair):
                query_ports[p] = line
            responses = await env.query(QueryBatch.from_ports(query_ports))
            expected = [0, 0, 0]
            expected[exact_port] = 1
            assert responses == tuple(expected), (
                idx,
                way,
                query_ports,
                responses,
            )

        for query_port in (0, 1, 2):
            responses = await env.query(QueryBatch.single(idx, way, port=query_port))
            assert responses[query_port] == 1
            assert sum(responses) == 1

        await env.drain(timeout_cycles=8)
        assert await env.query(QueryBatch.single(idx, way, port=0)) == (0, 0, 0)
        assert env.outstanding == 0

    await env.drain(timeout_cycles=8)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-INVALID-PORT")
async def test_enq_invalid_port(env):
    """Invalid-port payload never enters the set; valid ports expire by count at E4."""
    cases = [
        ({1: (0x20, 0), 2: EnqPortOffer(0, 0xFF, 3)}, ((0x20, 0),), (0xFF, 3)),
        (
            {0: EnqPortOffer(0, 0xAA, 2), 2: (0x22, 1)},
            ((0x22, 1),),
            (0xAA, 2),
        ),
        (
            {0: (0x24, 2), 1: EnqPortOffer(0, 0xFF, 3), 2: (0x26, 3)},
            ((0x24, 2), (0x26, 3)),
            (0xFF, 3),
        ),
    ]
    for ports, expected_lines, forbidden in cases:
        await env.reset()
        accepted = await env.enqueue(EnqBatch.from_ports(ports))
        assert accepted.accepted_lines == expected_lines
        assert accepted.occupancy_after == len(expected_lines)

        query_ports = {0: expected_lines[0], 1: forbidden}
        if len(expected_lines) > 1:
            query_ports[2] = expected_lines[1]
        expected = (1, 0, 1 if len(expected_lines) > 1 else 0)
        assert await env.query(QueryBatch.from_ports(query_ports)) == expected
        for _ in range(4):
            obs = await env.cycle(query=QueryBatch.from_ports(query_ports))
            assert obs.responses == expected
        assert await env.query(QueryBatch.from_ports(query_ports)) == (0, 0, 0)
        assert env.outstanding == 0

    await env.drain(timeout_cycles=8)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-QUERY-HIT-MISS")
async def test_query_hit_miss(env):
    """Hit, miss and req_valid=0 forced-zero results across all query ports."""
    await env.reset()
    lines = [(0x10, 0), (0x11, 1), (0x12, 2)]
    accepted = await env.enqueue(
        EnqBatch.from_ports({i: lines[i] for i in range(3)})
    )
    assert accepted.accepted_lines == tuple(lines)

    q1 = QueryBatch.from_ports({0: lines[0], 1: (0x10, 1), 2: (0x13, 0)})
    assert await env.query(q1) == (1, 0, 0)

    q2 = QueryBatch.from_ports(
        {
            0: QueryPortRequest(0, *lines[0]),
            1: lines[1],
            2: lines[2],
        }
    )
    assert await env.query(q2) == (0, 1, 1)

    q3 = QueryBatch.from_ports(
        {
            0: QueryPortRequest(0, *lines[0]),
            1: QueryPortRequest(0, *lines[1]),
            2: QueryPortRequest(0, *lines[2]),
        }
    )
    assert await env.query(q3) == (0, 0, 0)

    q4 = QueryBatch.from_ports({0: lines[1], 1: lines[2], 2: lines[0]})
    assert await env.query(q4) == (1, 1, 1)

    await env.drain(timeout_cycles=8)
    assert await env.query(q1) == (0, 0, 0)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-QUERY-PARALLEL-IND")
async def test_query_parallel_ind(env):
    """The three query ports are independent and share only the committed set."""
    await env.reset()
    line_a = (0x30, 0)
    line_b = (0x31, 1)
    line_c = (0x32, 2)
    line_d = (0x33, 3)
    accepted = await env.enqueue(EnqBatch.from_ports({0: line_a, 1: line_b}))
    assert accepted.accepted_lines == (line_a, line_b)

    rotation1 = QueryBatch.from_ports(
        {0: line_a, 1: line_c, 2: QueryPortRequest(0, *line_b)}
    )
    assert await env.query(rotation1) == (1, 0, 0)

    rotation2 = QueryBatch.from_ports({0: line_c, 1: line_b, 2: line_a})
    assert await env.query(rotation2) == (0, 1, 1)

    rotation3 = QueryBatch.from_ports(
        {0: QueryPortRequest(0, *line_a), 1: line_c, 2: line_d}
    )
    assert await env.query(rotation3) == (0, 0, 0)

    assert await env.query(rotation1) == (1, 0, 0)
    assert await env.query(rotation2) == (0, 1, 1)

    obs = await env.cycle(query=rotation2)
    assert obs.responses == (0, 1, 1)
    await env.drain(timeout_cycles=8)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-QUERY-COMBINATIONAL")
async def test_query_combinational(env):
    """Query responses change combinationally within one cycle without side effects."""
    await env.reset()
    line = (0x50, 1)
    neighbor = (0x51, 1)
    accepted = await env.enqueue(EnqBatch.single(*line, port=0))
    assert accepted.accepted_lines == (line,)

    for port in (0, 1, 2):
        assert (await env.query(QueryBatch.single(*line, port=port)))[port] == 1
        assert (await env.query(QueryBatch.single(*neighbor, port=port)))[port] == 0
        assert (await env.query(QueryBatch.single(*line, port=port)))[port] == 1
        assert (
            await env.query(QueryBatch.from_ports({port: QueryPortRequest(0, *line)}))
        )[port] == 0

    obs = await env.cycle(query=QueryBatch.single(*line, port=1))
    assert obs.responses == (0, 1, 0)
    assert await env.query(QueryBatch.single(*line, port=2)) == (0, 0, 1)
    await env.drain(timeout_cycles=8)
    assert await env.query(QueryBatch.single(*line, port=0)) == (0, 0, 0)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-LIFETIME-SINGLE")
async def test_lifetime_single(env):
    """One accepted line is visible for age0..3 and misses from age4 onward."""
    await env.reset()
    line = (0x60, 2)
    control = (0x61, 2)
    result = await env.cycle_result(
        EnqBatch.single(*line, port=0),
        QueryBatch.from_ports({0: line, 1: control, 2: line}),
    )
    assert result.observation.responses == (0, 0, 0)
    assert result.accepted.accepted_lines == (line,)
    assert result.accepted.occupancy_after == 1

    for age in range(4):
        query = QueryBatch.from_ports(
            {
                age % 3: line,
                (age + 1) % 3: line,
                (age + 2) % 3: control,
            }
        )
        obs = await env.cycle(query=query)
        expected = [0, 0, 0]
        expected[age % 3] = 1
        expected[(age + 1) % 3] = 1
        assert obs.responses == tuple(expected), (age, obs.responses, expected)

    assert await env.query(
        QueryBatch.from_ports({0: line, 1: line, 2: control})
    ) == (0, 0, 0)
    obs = await env.cycle(query=QueryBatch.from_ports({0: line, 1: line, 2: control}))
    assert obs.responses == (0, 0, 0)
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-LIFETIME-BATCH")
async def test_lifetime_batch(env):
    """Batch sizes 1/3/0/2 expire independently on their E+4 boundary."""
    await env.reset()
    line_a = (0x70, 0)
    batch_b = [(0x71, 1), (0x72, 2), (0x73, 3)]
    batch_c = [(0x74, 0), (0x75, 1)]
    schedule = [
        ({0: line_a}, {0: line_a, 1: batch_b[0], 2: batch_c[0]}, (0, 0, 0), (line_a,)),
        (
            {0: batch_b[0], 1: batch_b[1], 2: batch_b[2]},
            {0: line_a, 1: batch_b[0], 2: batch_c[0]},
            (1, 0, 0),
            tuple(batch_b),
        ),
        ({}, {0: line_a, 1: batch_b[1], 2: batch_c[0]}, (1, 1, 0), ()),
        (
            {1: batch_c[0], 2: batch_c[1]},
            {0: line_a, 1: batch_b[2], 2: batch_c[0]},
            (1, 1, 0),
            tuple(batch_c),
        ),
        ({}, {0: line_a, 1: batch_b[0], 2: batch_c[0]}, (1, 1, 1), ()),
        ({}, {0: line_a, 1: batch_b[0], 2: batch_c[1]}, (0, 1, 1), ()),
        ({}, {0: line_a, 1: batch_b[1], 2: batch_c[0]}, (0, 0, 1), ()),
        ({}, {0: line_a, 1: batch_b[2], 2: batch_c[1]}, (0, 0, 1), ()),
        ({}, {0: line_a, 1: batch_b[0], 2: batch_c[0]}, (0, 0, 0), ()),
    ]
    expected_occupancy = [1, 4, 4, 6, 5, 2, 2, 0, 0]
    for item, expected_occ in zip(schedule, expected_occupancy):
        enq_ports, query_ports, expected, expected_accepted = item
        enq = EnqBatch.from_ports(enq_ports) if enq_ports else EnqBatch.idle()
        query = QueryBatch.from_ports(query_ports)
        result = await env.cycle_result(enq, query)
        assert result.observation.responses == expected, (
            enq_ports,
            query_ports,
            result.observation.responses,
            expected,
        )
        assert result.accepted.accepted_lines == expected_accepted
        assert result.accepted.occupancy_after == expected_occ
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-CAPACITY-WRAP")
async def test_capacity_wrap(env):
    """Full-bandwidth traffic crosses the 15-slot ring wrap with at most 12 in flight."""
    await env.reset()
    lines = [(0x60 + i, i % 4) for i in range(18)]

    def _b(start):
        return tuple(lines[start : start + 3])

    schedule = [
        (_b(0), (lines[0], lines[1], lines[2]), (0, 0, 0), _b(0), 3),
        (_b(3), (lines[0], lines[1], lines[2]), (1, 1, 1), _b(3), 6),
        (_b(6), (lines[0], lines[3], lines[6]), (1, 1, 0), _b(6), 9),
        (_b(9), (lines[0], lines[3], lines[6]), (1, 1, 1), _b(9), 12),
        (_b(12), (lines[0], lines[3], lines[9]), (1, 1, 1), _b(12), 12),
        (_b(15), (lines[0], lines[6], lines[12]), (0, 1, 1), _b(15), 12),
        ((), (lines[6], lines[12], lines[17]), (1, 1, 1), (), 9),
        ((), (lines[6], lines[9], lines[15]), (0, 1, 1), (), 6),
        ((), (lines[9], lines[12], lines[17]), (0, 1, 1), (), 3),
        ((), (lines[12], lines[15], lines[17]), (0, 1, 1), (), 0),
        ((), (lines[0], lines[1], lines[2]), (0, 0, 0), (), 0),
    ]
    max_occ = 0
    for enq_lines, query_lines, expected, expected_accepted, expected_occ in schedule:
        enq = (
            EnqBatch.from_ports({port: line for port, line in enumerate(enq_lines)})
            if enq_lines
            else EnqBatch.idle()
        )
        query = QueryBatch.from_ports(
            {port: line for port, line in enumerate(query_lines)}
        )
        result = await env.cycle_result(enq, query)
        assert result.observation.responses == expected, (
            query_lines,
            result.observation.responses,
            expected,
        )
        assert result.accepted.accepted_lines == expected_accepted
        assert result.accepted.occupancy_after == expected_occ
        max_occ = max(max_occ, result.accepted.occupancy_after)
    assert max_occ == 12
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-CAPACITY-DUP")
async def test_capacity_dup(env):
    """Duplicate lines keep hits across the first expiry and miss after the last."""
    await env.reset()
    line = (0x70, 1)
    control = (0x71, 2)
    neighbor = (0x72, 3)
    schedule = [
        ({0: line}, (line, control, neighbor), (0, 0, 0), (line,), 1),
        ({1: control}, (line, control, neighbor), (1, 0, 0), (control,), 2),
        ({0: line}, (line, control, neighbor), (1, 1, 0), (line,), 3),
        ({}, (line, control, neighbor), (1, 1, 0), (), 3),
        ({}, (line, control, neighbor), (1, 1, 0), (), 2),
        ({}, (line, control, neighbor), (1, 1, 0), (), 1),
        ({}, (line, control, neighbor), (1, 0, 0), (), 0),
        ({}, (line, control, neighbor), (0, 0, 0), (), 0),
    ]
    for enq_ports, query_lines, expected, expected_accepted, expected_occ in schedule:
        enq = EnqBatch.from_ports(enq_ports) if enq_ports else EnqBatch.idle()
        query = QueryBatch.from_ports(
            {port: line for port, line in enumerate(query_lines)}
        )
        result = await env.cycle_result(enq, query)
        assert result.observation.responses == expected, (
            query_lines,
            result.observation.responses,
            expected,
        )
        assert result.accepted.accepted_lines == expected_accepted
        assert result.accepted.occupancy_after == expected_occ
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-SAME-CYCLE-ENQ-QUERY")
async def test_same_cycle_enq_query(env):
    """A same-cycle enqueue is invisible to that cycle query and visible next cycle."""
    await env.reset()
    line_b = (0x80, 0)
    line_a = (0x81, 2)
    other = (0x99, 3)
    schedule = [
        ({0: line_b}, (line_b, line_a, other), (0, 0, 0), (line_b,), 1),
        ({0: line_a}, (line_a, line_b, other), (0, 1, 0), (line_a,), 2),
        ({}, (line_a, line_b, other), (1, 1, 0), (), 2),
        ({}, (line_b, line_a, line_a), (1, 1, 1), (), 2),
        ({}, (line_a, line_b, other), (1, 1, 0), (), 1),
        ({}, (line_a, line_b, other), (1, 0, 0), (), 0),
        ({}, (line_a, line_b, other), (0, 0, 0), (), 0),
    ]
    for enq_ports, query_lines, expected, expected_accepted, expected_occ in schedule:
        enq = EnqBatch.from_ports(enq_ports) if enq_ports else EnqBatch.idle()
        query = QueryBatch.from_ports(
            {port: line for port, line in enumerate(query_lines)}
        )
        result = await env.cycle_result(enq, query)
        assert result.observation.responses == expected, (
            query_lines,
            result.observation.responses,
            expected,
        )
        assert result.accepted.accepted_lines == expected_accepted
        assert result.accepted.occupancy_after == expected_occ
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()


@pytest.mark.api
@pytest.mark.scenario("SC-LEGAL-DOMAIN-MAX")
async def test_legal_domain_max(env):
    """Legal full-bandwidth, sparse and single-port traffic reaches occupancy 12 with no loss."""
    await env.reset()
    lines = [(0x90 + i, i % 4) for i in range(19)]

    def _b(start):
        return tuple(lines[start : start + 3])

    schedule = [
        (_b(0), (lines[0], lines[1], lines[2]), (0, 0, 0), _b(0), 3),
        (_b(3), (lines[0], lines[1], lines[2]), (1, 1, 1), _b(3), 6),
        ((lines[6],), (lines[0], lines[3], lines[5]), (1, 1, 1), (lines[6],), 7),
        (_b(7), (lines[6], lines[1], lines[2]), (1, 1, 1), _b(7), 10),
        (_b(10), (lines[0], lines[6], lines[9]), (1, 1, 1), _b(10), 10),
        (_b(13), (lines[0], lines[6], lines[12]), (0, 1, 1), _b(13), 10),
        (_b(16), (lines[3], lines[10], lines[15]), (0, 1, 1), _b(16), 12),
        ((), (lines[6], lines[16], lines[18]), (0, 1, 1), (), 9),
        ((), (lines[7], lines[13], lines[18]), (0, 1, 1), (), 6),
        ((), (lines[10], lines[14], lines[18]), (0, 1, 1), (), 3),
        ((), (lines[10], lines[14], lines[17]), (0, 0, 1), (), 0),
        ((), (lines[16], lines[17], lines[18]), (0, 0, 0), (), 0),
    ]
    max_occ = 0
    for enq_lines, query_lines, expected, expected_accepted, expected_occ in schedule:
        enq = (
            EnqBatch.from_ports({port: line for port, line in enumerate(enq_lines)})
            if enq_lines
            else EnqBatch.idle()
        )
        query = QueryBatch.from_ports(
            {port: line for port, line in enumerate(query_lines)}
        )
        result = await env.cycle_result(enq, query)
        assert result.observation.responses == expected, (
            enq_lines,
            query_lines,
            result.observation.responses,
            expected,
        )
        assert result.accepted.accepted_lines == expected_accepted
        assert result.accepted.occupancy_after == expected_occ
        assert result.accepted.occupancy_after <= 12
        max_occ = max(max_occ, result.accepted.occupancy_after)
    assert max_occ == 12
    summary = await env.finish(timeout_cycles=20, require_drained=True)
    assert summary.outstanding == 0
    assert summary.accounting_issues == ()
