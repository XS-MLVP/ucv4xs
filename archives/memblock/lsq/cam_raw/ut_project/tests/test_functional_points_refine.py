"""Refined real-DUT functional-point cases with formal coverage sampling.

This module closes behavior and coverage gaps found by auditing the existing
scenario cases against the design checkpoints and verification scenarios:

- S-TIMING-PHASE: full 56-slot pool comparison at all three stable windows
  (before accepting edge N, after N / before N+1, after N+1) for single-port
  and multi-port legal writes on both query ports.
- S-HOLD-DISABLED: full-pool comparison for idle windows, disabled-port poison
  classes (in-range, bank boundary, out-of-range) both alone and mixed with a
  legal write, and bounded drain after legal writes.
- S-PORTS-INDEPENDENT: complete same-phase hit/miss x checkLine mode x key
  relation matrix on both query ports, including identical, disjoint and
  overlapping hit sets.
- S-SCOPE-LINE: both checkLine modes x three key relations x four stored low-2
  bit values on both query ports.
- S-REUSE-ORDER: adjacent and delayed rewrites across same/cross write ports,
  with and without cross-bank interleave, old-key revocation and new-key
  activation during the sequence and after drain.

Every formal CoverageModel sample is made only after the complete 2 x 56-bit
mask snapshot from the real query ports matched the independent storage model
through MaskChecker.  No DUT internals are read and no expected value is
derived from observed outputs.
"""

from __future__ import annotations

import pytest

from coverage import CoverageModel, PortWrite
from transactions import QueryRequest, WriteBatch, WritePortCommand

ALL_SLOTS_MASK = (1 << 56) - 1
DISABLED_POISON_ADDR = 0x3F
DISABLED_POISON_DATA = 0xFFFFFF


def pool_key(slot: int) -> int:
    """Distinct legal 24-bit baseline key for one slot."""
    assert 0 <= slot < 56
    return 0x100000 + slot * 0x0303


class TimelineCamModel:
    """Independent 56 x 24-bit CAM model keyed by accepted edge history.

    A write accepted at rising edge N becomes visible only after edge N+1,
    matching the candidate numWDelay=2 contract.  Consecutive accepted writes
    are queued by their own visibility edge so adjacent-cycle rewrites are
    modeled deterministically from the actual acceptance snapshots.
    """

    def __init__(self) -> None:
        self._visible: dict[int, int] = {}
        self._pending: dict[int, list[tuple[int, int]]] = {}

    @property
    def initialized_mask(self) -> int:
        mask = 0
        for slot in self._visible:
            mask |= 1 << slot
        return mask

    def key_of(self, slot: int) -> int:
        return self._visible[slot]

    def accept(self, acceptance, batch: WriteBatch) -> None:
        visible_edge = acceptance.edge.tick // 2 + 1
        for _port, slot, key in batch.enabled_writes:
            self._pending.setdefault(visible_edge, []).append((slot, key))

    def advance_to(self, edge: int) -> None:
        for pending_edge in sorted(e for e in self._pending if e <= edge):
            for slot, key in self._pending.pop(pending_edge):
                self._visible[slot] = key

    def expected_mask(self, query_key: int, check_line: int) -> int:
        if check_line == 0:
            hit = lambda stored: stored == query_key
        elif check_line == 1:
            hit = lambda stored: (stored >> 2) == (query_key >> 2)
        else:
            raise ValueError("check_line must be 0 or 1")
        mask = 0
        for slot, stored in self._visible.items():
            if hit(stored):
                mask |= 1 << slot
        return mask


def _port_writes(batch: WriteBatch) -> list[PortWrite]:
    return [PortWrite(port, slot, key) for port, slot, key in batch.enabled_writes]


def _batch(
    enabled_by_port: dict[int, tuple[int, int]],
    *,
    poison_addr: int = DISABLED_POISON_ADDR,
    poison_data: int = DISABLED_POISON_DATA,
) -> WriteBatch:
    ports = []
    for port in range(3):
        if port in enabled_by_port:
            slot, key = enabled_by_port[port]
            ports.append(WritePortCommand(True, slot, key))
        else:
            ports.append(WritePortCommand(False, poison_addr, poison_data))
    return WriteBatch.from_ports(ports)


async def _commit_normal(env, model: TimelineCamModel, batch: WriteBatch):
    acceptance = await env.write(batch)
    assert acceptance.accepted is True
    assert acceptance.edge.write == batch
    model.accept(acceptance, batch)
    snapshot = await env.wait_edges(1)
    model.advance_to(snapshot.tick // 2)
    assert env.outstanding_writes == 0
    return acceptance


async def _init_pool(env, model: TimelineCamModel) -> None:
    for base in range(0, 56, 3):
        enabled = {}
        for offset in range(3):
            slot = base + offset
            if slot < 56:
                enabled[offset] = (slot, pool_key(slot))
        await _commit_normal(env, model, _batch(enabled))
    assert model.initialized_mask == ALL_SLOTS_MASK


async def _query_check(
    env,
    model: TimelineCamModel,
    key0: int,
    line0: int,
    key1: int,
    line1: int,
    context: str,
):
    request = QueryRequest((key0, key1), (line0, line1))
    response = await env.query(request)
    assert response.request == request
    expected = (
        model.expected_mask(key0, line0),
        model.expected_mask(key1, line1),
    )
    env.checker.check(expected, response.masks, context=context)
    assert response.port_masks == expected
    return response, expected


@pytest.mark.api
@pytest.mark.scenario("S-TIMING-PHASE")
async def test_refine_timing_phases_full_pool_masks(env):
    """All timing phases x query ports x single/multi-port writes, full pool."""
    model = TimelineCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    await env.reset()
    await _init_pool(env, model)

    width_cases = [
        ("single_port", {0: (20, 0x410020)}),
        ("single_port", {1: (21, 0x410021)}),
        ("single_port", {2: (22, 0x410022)}),
        ("multi_port", {0: (23, 0x410023), 1: (24, 0x410024), 2: (25, 0x410025)}),
    ]
    edge_seq = 0
    for case_index, (write_width, enabled) in enumerate(width_cases):
        batch = _batch(enabled)
        first_port = sorted(enabled)[0]
        first_slot, first_new_key = enabled[first_port]
        old_query_key = model.key_of(first_slot)
        new_query_key = first_new_key

        # Window before accepting edge N: old key visible, new key absent.
        response, _ = await _query_check(
            env, model, old_query_key, 0, old_query_key, 0,
            f"timing_{case_index}_{write_width}_before_n_old",
        )
        assert ((response.port_masks[0] >> first_slot) & 1) == 1
        assert ((response.port_masks[1] >> first_slot) & 1) == 1
        for query_port in (0, 1):
            cov.sample_timing(
                phase="before_accept_n",
                query_port=query_port,
                write_width=write_width,
                visible_key="old_key",
            )
        not_early, _ = await _query_check(
            env, model, new_query_key, 0, new_query_key, 0,
            f"timing_{case_index}_{write_width}_before_n_new_absent",
        )
        assert not_early.port_masks == (0, 0)

        acceptance = await env.write(batch)
        assert acceptance.accepted is True
        assert acceptance.edge.write == batch
        model.accept(acceptance, batch)

        # Window after N and before N+1: old key still visible, new absent.
        response, _ = await _query_check(
            env, model, old_query_key, 0, old_query_key, 0,
            f"timing_{case_index}_{write_width}_after_n_old",
        )
        assert ((response.port_masks[0] >> first_slot) & 1) == 1
        assert ((response.port_masks[1] >> first_slot) & 1) == 1
        for query_port in (0, 1):
            cov.sample_timing(
                phase="after_accept_n_before_n1",
                query_port=query_port,
                write_width=write_width,
                visible_key="old_key",
            )
        not_early, _ = await _query_check(
            env, model, new_query_key, 0, new_query_key, 0,
            f"timing_{case_index}_{write_width}_after_n_new_absent",
        )
        assert not_early.port_masks == (0, 0)

        # N+1 edge: new key becomes visible and old key is revoked.
        snapshot = await env.wait_edges(1)
        model.advance_to(snapshot.tick // 2)
        assert env.outstanding_writes == 0
        response, expected = await _query_check(
            env, model, new_query_key, 0, new_query_key, 0,
            f"timing_{case_index}_{write_width}_after_n1_new",
        )
        assert expected == (1 << first_slot, 1 << first_slot)
        assert response.port_masks == (1 << first_slot, 1 << first_slot)
        for query_port in (0, 1):
            cov.sample_timing(
                phase="after_n1",
                query_port=query_port,
                write_width=write_width,
                visible_key="new_key",
            )
        old_gone, expected_old = await _query_check(
            env, model, old_query_key, 0, old_query_key, 0,
            f"timing_{case_index}_{write_width}_after_n1_old_gone",
        )
        assert expected_old == (0, 0)
        assert old_gone.port_masks == (0, 0)

        edge_seq += 1
        cov.sample_write(_port_writes(batch), edge=edge_seq)


@pytest.mark.api
@pytest.mark.scenario("S-HOLD-DISABLED")
async def test_refine_hold_poison_and_drain_full_pool(env):
    """Disabled-port poison classes and bounded drain against the full pool."""
    model = TimelineCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    await env.reset()
    await _init_pool(env, model)

    key0 = pool_key(0)
    key55 = pool_key(55)
    idle_response, _ = await _query_check(
        env, model, key0, 0, key55, 0, "hold_idle_no_writes"
    )
    assert idle_response.port_masks == (1 << 0, 1 << 55)
    cov.sample_hold(window="idle_no_writes")

    # Disabled-only poison cycles: no enabled write, all slots must hold.
    for poison_addr in (10, 6, 63):
        poison_batch = _batch({}, poison_addr=poison_addr, poison_data=0xFFFFFF)
        acceptance = await env.write(poison_batch)
        assert acceptance.accepted is True
        snapshot = await env.wait_edges(1)
        model.advance_to(snapshot.tick // 2)
        assert env.outstanding_writes == 0
        response, _ = await _query_check(
            env, model, key0, 0, key55, 0,
            f"hold_disabled_only_poison_{poison_addr}",
        )
        assert response.port_masks == (1 << 0, 1 << 55)
        cov.sample_hold(
            window="poisoned_disabled_port",
            poison_active=True,
            poison_addr=poison_addr,
            mixed_with_legal_write=False,
        )

    # Mixed cycles: one legal enabled write plus poisoned disabled ports.
    mixed_cases = [
        (0, 30, 0x610030, 10),
        (1, 31, 0x610031, 7),
        (2, 32, 0x610032, 56),
    ]
    for port, slot, new_key, poison_addr in mixed_cases:
        batch = _batch({port: (slot, new_key)}, poison_addr=poison_addr)
        await _commit_normal(env, model, batch)
        response, _ = await _query_check(
            env, model, new_key, 0, key0, 0,
            f"hold_mixed_port{port}_slot{slot}_poison{poison_addr}",
        )
        assert ((response.port_masks[0] >> slot) & 1) == 1
        assert ((response.port_masks[1] >> slot) & 1) == 0
        cov.sample_hold(
            window="poisoned_disabled_port",
            poison_active=True,
            poison_addr=poison_addr,
            mixed_with_legal_write=True,
        )

    # Accept a legal write and drain with bounded finish; no late change.
    final_slot = 40
    final_key = 0x620040
    final_batch = _batch({2: (final_slot, final_key)})
    final_acceptance = await env.write(final_batch)
    assert final_acceptance.accepted is True
    model.accept(final_acceptance, final_batch)
    finish = await env.finish(drain_cycles=2)
    assert finish.complete is True
    assert finish.drained is True
    assert finish.outstanding_writes == 0
    assert finish.idle_inputs_confirmed is True
    assert env.outstanding_writes == 0
    model.advance_to(finish.edge.tick // 2)

    response, expected = await _query_check(
        env, model, final_key, 0, key0, 0, "hold_drained_after_writes"
    )
    assert expected[0] == (1 << final_slot)
    assert ((response.port_masks[0] >> final_slot) & 1) == 1
    cov.sample_hold(window="drained_after_writes")

    snapshot = await env.wait_edges(1)
    model.advance_to(snapshot.tick // 2)
    stable, expected = await _query_check(
        env, model, final_key, 0, key55, 0, "hold_stable_after_drain"
    )
    assert expected == stable.port_masks
    assert ((stable.port_masks[0] >> final_slot) & 1) == 1
    assert ((stable.port_masks[1] >> final_slot) & 1) == 0


@pytest.mark.api
@pytest.mark.scenario("S-PORTS-INDEPENDENT")
async def test_refine_query_ports_independent_matrix_full_pool(env):
    """Complete same-phase hit/miss x mode x key-relation matrix, both ports."""
    model = TimelineCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    await env.reset()
    await _init_pool(env, model)

    key_a = 0x210000
    key_a_alt = 0x210001
    key_b = 0x220000
    line_only = 0x210002
    miss_a = 0x230003
    miss_b = 0x240003
    await _commit_normal(
        env,
        model,
        _batch({0: (10, key_a), 1: (11, key_a_alt), 2: (20, key_b)}),
    )
    assert model.expected_mask(key_a, 0) == (1 << 10)
    assert model.expected_mask(key_a, 1) == ((1 << 10) | (1 << 11))
    assert model.expected_mask(key_b, 0) == (1 << 20)
    assert model.expected_mask(key_b, 1) == (1 << 20)
    assert model.expected_mask(line_only, 0) == 0
    assert model.expected_mask(line_only, 1) == ((1 << 10) | (1 << 11))
    for miss_key in (miss_a, miss_b):
        assert model.expected_mask(miss_key, 0) == 0
        assert model.expected_mask(miss_key, 1) == 0

    mode_patterns = [(0, 0), (1, 0), (0, 1), (1, 1)]
    hit_patterns = [(False, False), (True, False), (False, True), (True, True)]
    for mode_index, (mode0, mode1) in enumerate(mode_patterns):
        for hit0, hit1 in hit_patterns:
            key0 = key_a if hit0 else miss_a
            key1 = key_b if hit1 else miss_b
            response, expected = await _query_check(
                env, model, key0, mode0, key1, mode1,
                f"ports_mode{mode0}{mode1}_hit{int(hit0)}{int(hit1)}",
            )
            assert (expected[0] != 0) == hit0
            assert (expected[1] != 0) == hit1
            cov.sample_ports(
                observed_mask_0=response.port_masks[0],
                observed_mask_1=response.port_masks[1],
                query_key_0=key0,
                query_key_1=key1,
                check_line_0=mode0,
                check_line_1=mode1,
            )
        if mode_index == 0:
            snapshot = await env.wait_edges(1)
            model.advance_to(snapshot.tick // 2)

    # Same query key across both ports for every hit pattern.
    same_key_cases = [
        ("both_miss_same", miss_a, miss_a, 0, 0),
        ("query0_hit_same", line_only, line_only, 1, 0),
        ("query1_hit_same", line_only, line_only, 0, 1),
        ("both_hit_same", key_a, key_a, 0, 0),
    ]
    for label, key0, key1, mode0, mode1 in same_key_cases:
        response, expected = await _query_check(
            env, model, key0, mode0, key1, mode1, f"ports_{label}"
        )
        cov.sample_ports(
            observed_mask_0=response.port_masks[0],
            observed_mask_1=response.port_masks[1],
            query_key_0=key0,
            query_key_1=key1,
            check_line_0=mode0,
            check_line_1=mode1,
        )

    # Both-hit set relations: identical and overlapping non-identical.
    response, expected = await _query_check(
        env, model, line_only, 1, key_a, 0, "ports_overlapping_hit_sets"
    )
    assert expected == (((1 << 10) | (1 << 11)), (1 << 10))
    cov.sample_ports(
        observed_mask_0=response.port_masks[0],
        observed_mask_1=response.port_masks[1],
        query_key_0=line_only,
        query_key_1=key_a,
        check_line_0=1,
        check_line_1=0,
    )
    response, expected = await _query_check(
        env, model, key_a, 1, key_a, 1, "ports_identical_line_hit_sets"
    )
    assert expected == (((1 << 10) | (1 << 11)), ((1 << 10) | (1 << 11)))
    cov.sample_ports(
        observed_mask_0=response.port_masks[0],
        observed_mask_1=response.port_masks[1],
        query_key_0=key_a,
        query_key_1=key_a,
        check_line_0=1,
        check_line_1=1,
    )


@pytest.mark.api
@pytest.mark.scenario("S-SCOPE-LINE")
async def test_refine_scope_line_matrix_full_pool(env):
    """Both checkLine modes x key relations x low-2-bit stored keys."""
    model = TimelineCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    await env.reset()
    await _init_pool(env, model)

    targets = [
        (5, 0x2A0000),
        (12, 0x2B0001),
        (23, 0x2C0002),
        (34, 0x2D0003),
    ]
    await _commit_normal(
        env,
        model,
        _batch({0: targets[0], 1: targets[1], 2: targets[2]}),
    )
    await _commit_normal(env, model, _batch({0: targets[3]}))
    for slot, stored_key in targets:
        assert model.key_of(slot) == stored_key

    for slot, stored_key in targets:
        relations = [
            ("same_key", stored_key),
            ("same_line_diff_word", stored_key ^ 0x1),
            ("different_line", stored_key ^ 0x4),
        ]
        for relation, query_key in relations:
            for check_line in (0, 1):
                response, _ = await _query_check(
                    env, model, query_key, check_line, query_key, check_line,
                    f"scope_slot{slot}_{relation}_line{check_line}",
                )
                expected_hit = (relation == "same_key") or (
                    check_line == 1 and relation == "same_line_diff_word"
                )
                for query_port in (0, 1):
                    assert (
                        ((response.port_masks[query_port] >> slot) & 1)
                        == int(expected_hit)
                    )
                    cov.sample_scope(
                        check_line=check_line,
                        query_port=query_port,
                        query_key=query_key,
                        stored_key=stored_key,
                        target_slot=slot,
                        observed_mask=response.port_masks[query_port],
                    )


@pytest.mark.api
@pytest.mark.scenario("S-REUSE-ORDER")
async def test_refine_reuse_order_all_relations_and_drain(env):
    """Adjacent/delayed, same/cross-port, interleaved and drained rewrites."""
    model = TimelineCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    await env.reset()
    await _init_pool(env, model)

    def key_for(case_index: int, tag: int) -> int:
        value = 0x300000 + case_index * 0x050000 + tag
        assert value <= 0xFFFFFF
        return value

    def flush_records(records):
        returns = []
        for batch, edge in records:
            classified = cov.sample_write(_port_writes(batch), edge=edge)
            returns.append(classified)
            for _slot, relation, interleave in classified:
                cov.sample_reuse_rewrite(relation=relation, interleave=interleave)
        return returns

    cases = [
        # name, target, prev_port, new_port, adjacent, interleave, extra_slot
        ("adjacent_same_port_no_interleave", 1, 0, 0, True, False, None),
        ("adjacent_cross_port_no_interleave", 2, 0, 1, True, False, None),
        ("delayed_same_port_no_interleave", 3, 0, 0, False, False, None),
        ("delayed_cross_port_no_interleave", 4, 0, 1, False, False, None),
        ("adjacent_same_port_cross_bank_interleave", 5, 0, 0, True, True, 20),
        ("delayed_same_port_cross_bank_interleave", 6, 0, 0, False, True, 21),
    ]

    for case_index, (
        name, target, prev_port, new_port, adjacent, interleave, extra_slot
    ) in enumerate(cases):
        old_key = key_for(case_index, 0x11)
        new_key = key_for(case_index, 0x22)
        other_key = key_for(case_index, 0x33)
        pre_batch = _batch({prev_port: (target, old_key)})
        records: list[tuple[WriteBatch, int]] = []

        if adjacent:
            if interleave:
                other_port = (new_port + 1) % 3
                rewrite_batch = _batch(
                    {
                        new_port: (target, new_key),
                        other_port: (extra_slot, other_key),
                    }
                )
            else:
                rewrite_batch = _batch({new_port: (target, new_key)})
            acceptances = await env.write_consecutive((pre_batch, rewrite_batch))
            assert len(acceptances) == 2
            assert acceptances[0].accepted is True
            assert acceptances[1].accepted is True
            assert acceptances[1].tick - acceptances[0].tick == 2
            for acceptance, batch in zip(acceptances, (pre_batch, rewrite_batch)):
                records.append((batch, acceptance.edge.tick // 2))
                model.accept(acceptance, batch)
            last_edge = acceptances[-1].edge.tick // 2
            model.advance_to(last_edge)
            snapshot = await env.wait_edges(1)
            model.advance_to(snapshot.tick // 2)
        else:
            acceptance = await env.write(pre_batch)
            assert acceptance.accepted is True
            records.append((pre_batch, acceptance.edge.tick // 2))
            model.accept(acceptance, pre_batch)
            snapshot = await env.wait_edges(1)
            model.advance_to(snapshot.tick // 2)

            if interleave:
                other_batch = _batch({1: (extra_slot, other_key)})
                acceptance = await env.write(other_batch)
                assert acceptance.accepted is True
                records.append((other_batch, acceptance.edge.tick // 2))
                model.accept(acceptance, other_batch)
                snapshot = await env.wait_edges(1)
                model.advance_to(snapshot.tick // 2)

            rewrite_batch = _batch({new_port: (target, new_key)})
            acceptance = await env.write(rewrite_batch)
            assert acceptance.accepted is True
            records.append((rewrite_batch, acceptance.edge.tick // 2))
            model.accept(acceptance, rewrite_batch)
            snapshot = await env.wait_edges(1)
            model.advance_to(snapshot.tick // 2)

        response, _ = await _query_check(
            env, model, old_key, 0, new_key, 0,
            f"reuse_{name}_old_new_visible",
        )
        assert ((response.port_masks[0] >> target) & 1) == 0
        assert ((response.port_masks[1] >> target) & 1) == 1
        reverse, _ = await _query_check(
            env, model, new_key, 0, old_key, 0,
            f"reuse_{name}_new_old_visible",
        )
        assert ((reverse.port_masks[0] >> target) & 1) == 1
        assert ((reverse.port_masks[1] >> target) & 1) == 0
        cov.sample_reuse_query(
            checked_key="old_key_after_rewrite",
            phase="during_sequence_visible",
            observed_hit=bool((response.port_masks[0] >> target) & 1),
        )
        cov.sample_reuse_query(
            checked_key="new_key_after_rewrite",
            phase="during_sequence_visible",
            observed_hit=bool((response.port_masks[1] >> target) & 1),
        )

        returns = flush_records(records)
        rewrite_classifications = [
            row for row in returns[-1] if row[0] == target
        ]
        assert rewrite_classifications, (
            f"{name}: expected a rewrite classification for slot {target}, "
            f"got {returns[-1]}"
        )
        _, relation, interleave_kind = rewrite_classifications[0]
        expected_relation = (
            "adjacent" if adjacent else "delayed"
        ) + ("_same_port" if prev_port == new_port else "_cross_port")
        expected_interleave = (
            "cross_bank_interleave" if interleave else "no_interleave"
        )
        assert relation == expected_relation, (
            f"{name}: relation {relation!r} != {expected_relation!r}"
        )
        assert interleave_kind == expected_interleave, (
            f"{name}: interleave {interleave_kind!r} != {expected_interleave!r}"
        )

    finish = await env.finish(drain_cycles=2)
    assert finish.complete is True
    assert finish.drained is True
    assert finish.outstanding_writes == 0
    assert finish.idle_inputs_confirmed is True
    assert env.outstanding_writes == 0
    model.advance_to(finish.edge.tick // 2)
    snapshot = await env.wait_edges(1)
    model.advance_to(snapshot.tick // 2)

    for case_index, (
        name, target, _prev_port, _new_port, _adjacent, _interleave, _extra
    ) in enumerate(cases):
        old_key = key_for(case_index, 0x11)
        new_key = key_for(case_index, 0x22)
        response, _ = await _query_check(
            env, model, new_key, 0, old_key, 0,
            f"reuse_{name}_after_drain",
        )
        assert ((response.port_masks[0] >> target) & 1) == 1
        assert ((response.port_masks[1] >> target) & 1) == 0
        if case_index == 0:
            cov.sample_reuse_query(
                checked_key="old_key_after_rewrite",
                phase="after_drain",
                observed_hit=bool((response.port_masks[1] >> target) & 1),
            )
            cov.sample_reuse_query(
                checked_key="new_key_after_rewrite",
                phase="after_drain",
                observed_hit=bool((response.port_masks[0] >> target) & 1),
            )


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-SLOTS")
@pytest.mark.scenario("S-HOLD-DISABLED")
async def test_refine_native_toggle_all_data_bits_and_write_decode(env):
    """Toggle every 24-bit key bit in all 56 slots plus write decode 56..63.

    Legal stimulus: legally write all-zero, all-one and alternating 24-bit
    keys to every slot through all three write ports, with N+1 visibility and
    full 2 x 56-bit mask comparison after each pattern.  Then drive disabled
    write ports with every out-of-range poison address 56..63 while checking
    that the full pool is untouched.

    Independent expected: the TimelineCamModel derives every mask from the
    accepted write history only; every pattern must hit all 56 slots for its
    own key and miss for the complemented key, and disabled-port poison cycles
    must leave every slot at its last legally written key.

    Completion: all 56 slots x 24 data bits toggle in both directions through
    legal writes; write decode bits 56..63 toggle through legal disabled-port
    poison; bounded finish and post-finish stability are checked.
    """
    model = TimelineCamModel()
    await env.reset()

    patterns = (0x000000, 0xFFFFFF, 0xAAAAAA, 0x555555)
    for pattern_index, key in enumerate(patterns):
        for base in range(0, 56, 3):
            enabled = {}
            for offset in range(3):
                slot = base + offset
                if slot < 56:
                    enabled[offset] = (slot, key)
            await _commit_normal(env, model, _batch(enabled))
        assert model.initialized_mask == ALL_SLOTS_MASK
        complement = key ^ 0x800000
        response, expected = await _query_check(
            env,
            model,
            key,
            0,
            complement,
            0,
            f"toggle_all_slots_pattern_{pattern_index}",
        )
        assert expected == (ALL_SLOTS_MASK, 0)
        assert response.port_masks == expected

    for poison_addr in range(56, 64):
        poison_batch = _batch({}, poison_addr=poison_addr, poison_data=0xFFFFFF)
        acceptance = await env.write(poison_batch)
        assert acceptance.accepted is True
        snapshot = await env.wait_edges(1)
        model.advance_to(snapshot.tick // 2)
        assert env.outstanding_writes == 0
        response, expected = await _query_check(
            env,
            model,
            0x555555,
            0,
            0xFFFFFF,
            0,
            f"toggle_disabled_poison_addr_{poison_addr}",
        )
        assert expected == (ALL_SLOTS_MASK, 0)
        assert response.port_masks == expected

    finish = await env.finish(drain_cycles=2)
    assert finish.complete is True
    assert finish.drained is True
    assert finish.outstanding_writes == 0
    assert finish.idle_inputs_confirmed is True
    assert env.outstanding_writes == 0
    model.advance_to(finish.edge.tick // 2)
    response, expected = await _query_check(
        env,
        model,
        0x555555,
        0,
        0x000000,
        0,
        "toggle_after_finish",
    )
    assert expected == (ALL_SLOTS_MASK, 0)
    assert response.port_masks == expected
