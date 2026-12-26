"""Real-DUT basic transaction API functional tests.

These cases drive the implemented transaction API (WriteBatch/QueryRequest
through env.write/env.query/env.finish) on the registered native DUT and
compare observed 2 x 56-bit mask snapshots against an independent storage
model built only from accepted write history.  They are API-role functional
tests, not selftests.
"""

from __future__ import annotations

import pytest

from transactions import (
    FinishResult,
    QueryRequest,
    QueryResponse,
    WriteAcceptance,
    WriteBatch,
    WritePortCommand,
)


class IndependentCamModel:
    """Independent 56 x 24-bit CAM model from accepted write history.

    Visibility follows the candidate contract numWDelay=2: a write accepted
    at rising edge N is committed to the model only after the N+1 edge.
    The model never reads DUT internals or observed masks.
    """

    def __init__(self) -> None:
        self._committed: dict[int, int] = {}
        self._pending: list[tuple[int, int, int]] | None = None

    def accept(self, batch: WriteBatch) -> None:
        if self._pending is not None:
            raise AssertionError("previous accepted write has not reached N+1")
        self._pending = list(batch.enabled_writes)

    def advance_edge(self) -> None:
        if self._pending is None:
            return
        for _, slot, key in self._pending:
            self._committed[slot] = key
        self._pending = None

    def expected_mask(self, query_key: int, check_line: int) -> int:
        mask = 0
        for slot, stored in self._committed.items():
            if check_line == 0:
                hit = stored == query_key
            elif check_line == 1:
                hit = (stored >> 2) == (query_key >> 2)
            else:
                raise ValueError("check_line must be 0 or 1")
            if hit:
                mask |= 1 << slot
        return mask

    @property
    def initialized_mask(self) -> int:
        mask = 0
        for slot in self._committed:
            mask |= 1 << slot
        return mask


def slot_key(slot: int) -> int:
    """Distinct legal 24-bit key for one slot (independent fixed pattern)."""
    return 0x100000 + slot * 0x010101


def _check_full_response(
    env,
    model: IndependentCamModel,
    response: QueryResponse,
    key0: int,
    line0: int,
    key1: int,
    line1: int,
    context: str,
) -> None:
    assert isinstance(response, QueryResponse)
    assert response.request == QueryRequest((key0, key1), (line0, line1))
    expected = (
        model.expected_mask(key0, line0),
        model.expected_mask(key1, line1),
    )
    env.checker.check(expected, response.masks, context=context)


def _check_initialized_slots(
    env,
    model: IndependentCamModel,
    response: QueryResponse,
    key0: int,
    line0: int,
    key1: int,
    line1: int,
    context: str,
) -> None:
    assert isinstance(response, QueryResponse)
    assert response.request == QueryRequest((key0, key1), (line0, line1))
    init_mask = model.initialized_mask
    expected = (
        model.expected_mask(key0, line0),
        model.expected_mask(key1, line1),
    )
    for port in (0, 1):
        env.checker.check_slot_mask(
            expected,
            response.masks,
            port=port,
            slot_mask=init_mask,
            context=f"{context}_port{port}",
        )


@pytest.mark.api
@pytest.mark.scenario("S-TIMING-PHASE")
async def test_api_write_acceptance_first_response_and_bounded_finish(env):
    """Acceptance at N, old-key first response before N+1, new key after N+1."""
    model = IndependentCamModel()
    await env.reset()

    slot = 17
    slot_mask = 1 << slot
    old_key = 0x13579B
    new_key = 0x2A5A5C

    # Establish a legal pre-state with a visible old key.
    old_batch = WriteBatch.single(0, slot, old_key)
    old_acceptance = await env.write(old_batch)
    assert isinstance(old_acceptance, WriteAcceptance)
    assert old_acceptance.request == old_batch
    assert old_acceptance.accepted is True
    assert old_acceptance.edge.write == old_batch
    assert old_acceptance.edges_until_visible == 1
    assert env.outstanding_writes == 1
    model.accept(old_batch)
    await env.wait_edges(1)
    model.advance_edge()
    assert env.outstanding_writes == 0

    visible_old = await env.query(QueryRequest.same(old_key, 0))
    _check_initialized_slots(
        env, model, visible_old, old_key, 0, old_key, 0, "old_visible"
    )

    # New accepted write: acceptance is not the first contract response.
    new_batch = WriteBatch.single(2, slot, new_key)
    new_acceptance = await env.write(new_batch)
    assert new_acceptance.request == new_batch
    assert new_acceptance.accepted is True
    assert new_acceptance.edges_until_visible == 1
    assert env.outstanding_writes == 1
    model.accept(new_batch)

    # First contract response after N and before N+1: old remains, new absent.
    first_old = await env.query(QueryRequest.same(old_key, 0))
    _check_initialized_slots(
        env, model, first_old, old_key, 0, old_key, 0, "before_n1_old"
    )
    first_new = await env.query(QueryRequest.same(new_key, 0))
    _check_initialized_slots(
        env, model, first_new, new_key, 0, new_key, 0, "before_n1_new"
    )
    assert model.expected_mask(new_key, 0) == 0

    # N+1 rising edge: new key visible, old key revoked.
    await env.wait_edges(1)
    model.advance_edge()
    assert env.outstanding_writes == 0

    after_new = await env.query(QueryRequest.same(new_key, 0))
    _check_initialized_slots(
        env, model, after_new, new_key, 0, new_key, 0, "after_n1_new"
    )
    after_old = await env.query(QueryRequest.same(old_key, 0))
    _check_initialized_slots(
        env, model, after_old, old_key, 0, old_key, 0, "after_n1_old"
    )
    assert model.expected_mask(new_key, 0) == slot_mask
    assert model.expected_mask(old_key, 0) == 0

    # Bounded finish after another accepted write.
    final_key = 0x3C3C3C
    final_batch = WriteBatch.single(1, slot, final_key)
    final_acceptance = await env.write(final_batch)
    assert final_acceptance.accepted is True
    assert env.outstanding_writes == 1
    model.accept(final_batch)
    finish = await env.finish(drain_cycles=2)
    assert isinstance(finish, FinishResult)
    assert finish.complete is True
    assert finish.drained is True
    assert finish.drain_cycles == 2
    assert finish.outstanding_writes == 0
    assert finish.idle_inputs_confirmed is True
    assert all(not command.enabled for command in finish.write.ports)
    assert env.outstanding_writes == 0
    model.advance_edge()

    final_response = await env.query(QueryRequest.same(final_key, 0))
    _check_initialized_slots(
        env, model, final_response, final_key, 0, final_key, 0,
        "after_finish_final",
    )
    gone_response = await env.query(QueryRequest.same(new_key, 0))
    _check_initialized_slots(
        env, model, gone_response, new_key, 0, new_key, 0,
        "after_finish_previous",
    )
    assert model.expected_mask(final_key, 0) == slot_mask
    assert model.expected_mask(new_key, 0) == 0

    # No late write appears after finish.
    await env.wait_edges(1)
    stable = await env.query(QueryRequest.same(final_key, 0))
    _check_initialized_slots(
        env, model, stable, final_key, 0, final_key, 0,
        "stable_after_finish",
    )


@pytest.mark.api
@pytest.mark.scenario("S-PORTS-INDEPENDENT", "S-SCOPE-LINE")
async def test_api_query_ports_full_pool_independent_and_scope(env):
    """Initialize all 56 slots, then compare both ports against the model."""
    model = IndependentCamModel()
    await env.reset()

    # Initialize all 56 slots through the three legal write ports in
    # same-cycle distinct-address batches; each accepted batch is committed
    # after its N+1 rising edge.
    for base in range(0, 56, 3):
        ports = []
        for offset in range(3):
            slot = base + offset
            if slot < 56:
                ports.append(WritePortCommand(True, slot, slot_key(slot)))
            else:
                ports.append(WritePortCommand(False, 0x3F, 0xFFFFFF))
        batch = WriteBatch.from_ports(ports)
        acceptance = await env.write(batch)
        assert acceptance.accepted is True
        assert acceptance.edge.write == batch
        model.accept(batch)
        await env.wait_edges(1)
        model.advance_edge()
    assert model.initialized_mask == (1 << 56) - 1

    key10 = slot_key(10)
    key42 = slot_key(42)
    same_line_10 = key10 ^ 0x3
    cross_line_10 = key10 ^ 0x4

    response = await env.query(QueryRequest((key10, key42), (0, 0)))
    _check_full_response(
        env, model, response, key10, 0, key42, 0, "ports_distinct_keys"
    )

    response = await env.query(QueryRequest((key42, key10), (0, 0)))
    _check_full_response(
        env, model, response, key42, 0, key10, 0, "ports_reversed_keys"
    )

    response = await env.query(
        QueryRequest((same_line_10, same_line_10), (0, 1))
    )
    _check_full_response(
        env, model, response, same_line_10, 0, same_line_10, 1,
        "scope_cross_ports",
    )
    assert model.expected_mask(same_line_10, 0) == 0
    assert model.expected_mask(same_line_10, 1) == (1 << 10)

    response = await env.query(
        QueryRequest((cross_line_10, cross_line_10), (1, 0))
    )
    _check_full_response(
        env, model, response, cross_line_10, 1, cross_line_10, 0,
        "cross_line_ports",
    )
    assert model.expected_mask(cross_line_10, 1) == 0
    assert model.expected_mask(cross_line_10, 0) == 0

    response = await env.query(QueryRequest((0x000000, 0xFFFFFF), (0, 0)))
    _check_full_response(
        env, model, response, 0x000000, 0, 0xFFFFFF, 0, "boundary_miss"
    )
    assert response.port_masks == (0, 0)

    finish = await env.finish(drain_cycles=2)
    assert finish.complete is True
    assert finish.idle_inputs_confirmed is True
    after = await env.query(QueryRequest((key10, key42), (0, 0)))
    _check_full_response(
        env, model, after, key10, 0, key42, 0, "after_finish_full_pool"
    )


@pytest.mark.api
@pytest.mark.scenario("S-REUSE-ORDER", "S-HOLD-DISABLED")
async def test_api_rewrite_with_disabled_poison_and_bounded_finish(env):
    """Rewrite across ports with disabled poison, then drain and stay stable."""
    model = IndependentCamModel()
    await env.reset()

    slot = 33
    slot_mask = 1 << slot
    first_key = 0x102030
    second_key = 0x304050
    third_key = 0x506070
    neighbour = 40
    neighbour_key = 0x445566

    batch = WriteBatch.from_ports([
        WritePortCommand(True, slot, first_key),
        WritePortCommand(True, neighbour, neighbour_key),
        WritePortCommand(False, 0x3F, 0xFFFFFF),
    ])
    acceptance = await env.write(batch)
    assert acceptance.accepted is True
    model.accept(batch)
    await env.wait_edges(1)
    model.advance_edge()

    initial = await env.query(QueryRequest((first_key, neighbour_key), (0, 0)))
    _check_initialized_slots(
        env, model, initial, first_key, 0, neighbour_key, 0, "initial_slots"
    )
    assert model.expected_mask(first_key, 0) == slot_mask
    assert model.expected_mask(neighbour_key, 0) == (1 << neighbour)

    # Rewrite the same slot through another port; disabled ports carry poison.
    rewrite_batch = WriteBatch.single(
        1, slot, second_key, poison=(neighbour, first_key)
    )
    acceptance = await env.write(rewrite_batch)
    assert acceptance.accepted is True
    assert acceptance.request == rewrite_batch
    assert env.outstanding_writes == 1
    model.accept(rewrite_batch)

    before_n1 = await env.query(QueryRequest((first_key, second_key), (0, 0)))
    _check_initialized_slots(
        env, model, before_n1, first_key, 0, second_key, 0,
        "rewrite_before_n1",
    )
    await env.wait_edges(1)
    model.advance_edge()

    after_rewrite = await env.query(QueryRequest((first_key, second_key), (0, 0)))
    _check_initialized_slots(
        env, model, after_rewrite, first_key, 0, second_key, 0,
        "rewrite_visible",
    )
    assert model.expected_mask(second_key, 0) == slot_mask
    assert model.expected_mask(first_key, 0) == 0
    assert model.expected_mask(neighbour_key, 0) == (1 << neighbour)

    # Final rewrite then immediate bounded finish.
    final_batch = WriteBatch.single(
        2, slot, third_key, poison=(slot, second_key)
    )
    acceptance = await env.write(final_batch)
    assert acceptance.accepted is True
    model.accept(final_batch)
    finish = await env.finish(drain_cycles=2)
    assert finish.complete is True
    assert finish.outstanding_writes == 0
    assert finish.idle_inputs_confirmed is True
    assert all(not command.enabled for command in finish.write.ports)
    model.advance_edge()

    final = await env.query(QueryRequest((third_key, neighbour_key), (0, 0)))
    _check_initialized_slots(
        env, model, final, third_key, 0, neighbour_key, 0,
        "final_after_finish",
    )
    assert model.expected_mask(third_key, 0) == slot_mask
    assert model.expected_mask(second_key, 0) == 0
    assert model.expected_mask(neighbour_key, 0) == (1 << neighbour)

    await env.wait_edges(1)
    stable = await env.query(QueryRequest((third_key, neighbour_key), (0, 0)))
    _check_initialized_slots(
        env, model, stable, third_key, 0, neighbour_key, 0,
        "stable_after_finish",
    )
