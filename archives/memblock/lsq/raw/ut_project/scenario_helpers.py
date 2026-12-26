"""Shared driving and checking helpers for implemented scenario tests.

The helpers only call the public transaction API on the real LoadQueueRAW env,
derive expected values from the input transactions via expectations.py, and
settle every observed valid output through the checker.  They do not read DUT
internals or construct expected values from actual outputs.
"""

from __future__ import annotations

import asyncio

from expectations import (
    expected_mdp_train_for_valid_ports,
    expected_mdp_train_from_inputs,
    expected_mdp_train_none,
    expected_rollback_from_inputs,
    expected_rollback_none,
)
from transactions import (
    QueryRequest,
    SqPtr,
    StoreRequest,
    minimal_query,
    minimal_sq_ptr,
)

WRITE_SETTLE_CYCLES = 3
PROBE_WINDOW_CYCLES = 8
# Measured pre-edge snapshot latency from a sampled store edge to the first
# valid rollback snapshot tick (see S-PIPE-PHASE measurement and verification
# spec RAW-PIPELINE).
ROLLBACK_RESPONSE_TICKS = 8
# Two-level register delay of io_perf_0/1_value relative to the event snapshot.
PERF_DELAY_TICKS = 4


def check_quiet_snapshots(env, snapshots) -> None:
    """Require every snapshot in a bounded window to carry no valid output."""

    for snapshot in snapshots:
        env.checker.check_rollback(0, expected_rollback_none(), snapshot.rollback[0])
        env.checker.check_rollback(1, expected_rollback_none(), snapshot.rollback[1])
        env.checker.check_mdp_train(expected_mdp_train_none(), snapshot.mdp_train)


async def reset_env(env, sq_ptr: SqPtr | None = None) -> None:
    """Reset the DUT, set the SQ pointer and check the reset/idle window quiet."""

    start = len(env.history)
    result = await env.reset()
    assert result.reset_cycles == 6
    assert result.warmup_cycles == 4
    pointer = minimal_sq_ptr() if sq_ptr is None else sq_ptr
    update = await env.set_st_addr_ready_sq_ptr(pointer)
    assert update.value == pointer
    await env.wait_cycles(2)
    check_quiet_snapshots(env, env.history[start:])


async def quiet_cycles(env, cycles: int):
    """Advance and require a quiet bounded window with no valid output."""

    start = len(env.history)
    await env.wait_cycles(cycles)
    observed = env.history[start:]
    check_quiet_snapshots(env, observed)
    return observed


async def offer_query_settled(
    env,
    lane: int,
    query: QueryRequest,
    *,
    settle_cycles: int = WRITE_SETTLE_CYCLES,
):
    """Offer one query, require the handshake snapshot, then settle writes."""

    start = len(env.history)
    offer = await env.offer_query(lane, query)
    assert offer.accepted is True
    snapshot = next(s for s in env.history if s.tick == offer.accepted_tick)
    assert snapshot.query[lane].req_valid == 1
    assert snapshot.query[lane].req_ready == 1
    await env.wait_cycles(settle_cycles)
    check_quiet_snapshots(env, env.history[start:])
    return offer, snapshot


async def offer_queries_same_cycle(
    env,
    lane_queries: list[tuple[int, QueryRequest]],
    *,
    settle_cycles: int = WRITE_SETTLE_CYCLES,
):
    """Offer queries on several lanes on the same rising edge and verify ready.

    All supplied lanes must handshake on one common rising edge; this is used
    for multi-lane packing/acceptance scenarios and asserts the observed ready
    values on that shared snapshot.
    """

    start = len(env.history)
    offers = await asyncio.gather(
        *(env.offer_query(lane, query) for lane, query in lane_queries)
    )
    for offer in offers:
        assert offer.accepted is True
    ticks = {offer.accepted_tick for offer in offers}
    assert len(ticks) == 1, f"lanes did not handshake on one edge: {sorted(ticks)}"
    accepted_tick = ticks.pop()
    snapshot = next(s for s in env.history if s.tick == accepted_tick)
    for lane, _query in lane_queries:
        assert snapshot.query[lane].req_valid == 1
        assert snapshot.query[lane].req_ready == 1
    await env.wait_cycles(settle_cycles)
    check_quiet_snapshots(env, env.history[start:])
    return offers, snapshot


async def probe_store(
    env,
    port: int,
    store: StoreRequest,
    *,
    expected_query: QueryRequest | None = None,
    window: int = PROBE_WINDOW_CYCLES,
):
    """Drive one Valid-only store and reconcile its bounded response window.

    With `expected_query` None the whole window must stay quiet.  Otherwise
    exactly one valid rollback on `port` is required with fields derived from
    the input query/store pair; every other snapshot in the window must stay
    quiet, and mdpTrain is checked on every snapshot.
    """

    start = len(env.history)
    emission = await env.send_store(port, store)
    await env.wait_cycles(window)
    observed = env.history[start:]
    assert any(
        s.tick == emission.emitted_tick and s.store_in[port].valid == 1
        for s in observed
    )
    if expected_query is None:
        check_quiet_snapshots(env, observed)
        return None

    events = [
        (snapshot, event_port)
        for snapshot in observed
        for event_port in (0, 1)
        if snapshot.rollback[event_port].valid
    ]
    assert len(events) == 1, (
        f"expected exactly one rollback in window, got "
        f"{[(s.tick, p) for s, p in events]}"
    )
    event_snapshot, event_port = events[0]
    assert event_port == port, (
        f"expected rollback on port {port}, observed port {event_port} at tick "
        f"{event_snapshot.tick}"
    )
    expected = expected_rollback_from_inputs(expected_query, store)
    expected_mdp = expected_mdp_train_from_inputs(expected_query, store)
    for snapshot in observed:
        if snapshot.tick == event_snapshot.tick:
            exp0 = expected if port == 0 else expected_rollback_none()
            exp1 = expected if port == 1 else expected_rollback_none()
            env.checker.check_rollback(0, exp0, snapshot.rollback[0])
            env.checker.check_rollback(1, exp1, snapshot.rollback[1])
            env.checker.check_mdp_train(expected_mdp, snapshot.mdp_train)
        else:
            check_quiet_snapshots(env, (snapshot,))
    return event_snapshot


async def probe_store_quiet(env, port: int, store: StoreRequest, *, window: int = PROBE_WINDOW_CYCLES):
    """Convenience wrapper for a negative store probe."""

    return await probe_store(env, port, store, expected_query=None, window=window)


def make_load_query(
    index: int,
    *,
    sq_idx: SqPtr | None = None,
    rob_idx: RobIdx | None = None,
    paddr: int | None = None,
    data_valid: int = 1,
    mask: int = 0x000F,
) -> QueryRequest:
    """Build a distinguishable legal query for pool filling and probing."""

    from transactions import FtqPtr, RobIdx

    resolved_rob = RobIdx(0, index + 1, 0) if rob_idx is None else rob_idx
    return minimal_query(
        rob_idx=resolved_rob,
        paddr=0x1000 + index * 0x10 if paddr is None else paddr,
        sq_idx=SqPtr(0, 0, index + 1) if sq_idx is None else sq_idx,
        data_valid=data_valid,
        mask=mask,
        is_rvc=index & 1,
        ftq_ptr=FtqPtr(0, index % 64),
        ftq_offset=index % 32,
    )


async def fill_slots_sequential(env, count: int, make_query, *, lane: int = 0, settle_cycles: int = 1):
    """Accept `count` queries on one lane in successive cycles.

    Each offer is required to handshake on a captured rising edge and the
    per-offer window must stay quiet.  Returns the accepted query list.
    """

    queries = []
    for index in range(count):
        query = make_query(index)
        await offer_query_settled(
            env, lane, query, settle_cycles=settle_cycles
        )
        queries.append(query)
    await quiet_cycles(env, WRITE_SETTLE_CYCLES)
    return queries


def rollback_response_tick(emitted_tick: int) -> int:
    """Expected snapshot tick of the rollback response for a store edge."""

    return emitted_tick + ROLLBACK_RESPONSE_TICKS


async def offer_query_bounded(env, lane: int, query: QueryRequest, *, timeout: float = 2.0):
    """Offer a query with a wall-clock bound so a blocked DUT fails fast."""

    try:
        return await asyncio.wait_for(env.offer_query(lane, query), timeout=timeout)
    except asyncio.TimeoutError as exc:
        raise AssertionError(
            f"query lane {lane} was not accepted within {timeout}s: {query}"
        ) from exc


async def allocate_queries_sequential(
    env, queries, *, lane: int = 0, settle_cycles: int = 1
):
    """Accept each query in order on one lane and return the offers."""

    offers = []
    for query in queries:
        offer, _snapshot = await offer_query_settled(
            env, lane, query, settle_cycles=settle_cycles
        )
        offers.append(offer)
    await quiet_cycles(env, WRITE_SETTLE_CYCLES)
    return offers


def check_planned_rollbacks(env, snapshots, plan) -> None:
    """Compare every snapshot's rollback/mdpTrain against a tick-keyed plan.

    `plan` maps response snapshot tick -> {port: (query, store) or None}.  Any
    tick/port absent from the plan expects valid=0.  Every non-None plan entry
    must be observed at its exact tick; mdpTrain is reconciled per tick from the
    expected valid ports (oldest load, port 0 on equal age).
    """

    covered = set()
    for snapshot in snapshots:
        tick_plan = plan.get(snapshot.tick, {})
        valid_ports = {}
        for port in (0, 1):
            pair = tick_plan.get(port)
            if pair is None:
                env.checker.check_rollback(
                    port, expected_rollback_none(), snapshot.rollback[port]
                )
            else:
                query, store = pair
                env.checker.check_rollback(
                    port,
                    expected_rollback_from_inputs(query, store),
                    snapshot.rollback[port],
                )
                valid_ports[port] = (query, store)
                covered.add((snapshot.tick, port))
        env.checker.check_mdp_train(
            expected_mdp_train_for_valid_ports(valid_ports), snapshot.mdp_train
        )
    expected = {
        (tick, port)
        for tick, ports in plan.items()
        for port, pair in ports.items()
        if pair is not None
    }
    assert covered == expected, (
        f"planned rollback responses mismatch: missing={sorted(expected - covered)}, "
        f"covered_unplanned={sorted(covered - expected)}"
    )


def check_perf_window(env, snapshots, history, *, start_tick: int) -> None:
    """Compare every perf_0/perf_1 value per tick against delayed event history.

    perf_0 at snapshot tick S must equal the number (0..3) of query fires
    (req_valid && req_ready) at tick S - PERF_DELAY_TICKS; perf_1 must equal the
    OR (0..1) of any rollback valid at tick S - PERF_DELAY_TICKS.  Upper bits
    must stay zero in both values.  Comparison and formal coverage sampling go
    through the single checker path.
    """

    by_tick = {snapshot.tick: snapshot for snapshot in history}
    checked = 0
    for snapshot in snapshots:
        if snapshot.tick < start_tick:
            continue
        source = by_tick.get(snapshot.tick - PERF_DELAY_TICKS)
        if source is None:
            expected_0 = 0
            expected_1 = 0
        else:
            expected_0 = sum(
                1
                for lane in source.query
                if lane.req_valid == 1 and lane.req_ready == 1
            )
            expected_1 = 1 if any(rollback.valid for rollback in source.rollback) else 0
        env.checker.check_perf_snapshot(snapshot, expected_0, expected_1)
        assert 0 <= snapshot.perf.perf_0 <= 3
        assert 0 <= snapshot.perf.perf_1 <= 1
        checked += 1
    assert checked > 0, "perf window did not cover any snapshot"
