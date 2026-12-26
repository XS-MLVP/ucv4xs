"""Real-DUT functional cases for the active CAM verification scenarios.

These cases drive the implemented transaction API (env.write/env.wait_edges/
env.query/env.finish) on the registered native LqPAddrModule_1 DUT and compare
the complete 2 x 56-bit mask snapshots on both query ports against an
independent 56 x 24-bit storage model built only from accepted write history.
They are real functional tests (not templates and not selftests).

Active scenarios implemented here:
- S-WRITE-SLOTS: all 56 slots driven through every write port 0/1/2 with
  distinguishable keys; full-pool masks compared on both query ports.
- S-WRITE-MULTIPORT: two- and three-port same-cycle writes covering same-bank
  contiguous/noncontiguous, cross-bank boundary pairs (7/8, 27/28, 54/55),
  first/last slots (0/55), adjacent slots and cross-bank nonadjacent slots.
- S-MATCH-SET: miss, single-slot, multi-slot same-bank and cross-bank shared
  key hit sets compared slot-by-slot across the full 56-bit masks.
- S-MATCH-BITWALK: all 24 bit positions positive/negative plus all-zero and
  all-one key boundaries compared slot-by-slot on both query ports.

Active scenarios S-TIMING-PHASE, S-PORTS-INDEPENDENT, S-SCOPE-LINE,
S-REUSE-ORDER and S-HOLD-DISABLED are already implemented in
test_basic_api_functional.py and are not duplicated here.  Deferred scenarios
S-ILLEGAL-OOB and S-ILLEGAL-MULTIWRITE stay without active entries.
"""

from __future__ import annotations

import pytest

from coverage import CoverageModel, PortWrite
from transactions import (
    QueryRequest,
    WriteBatch,
    WritePortCommand,
)

ALL_SLOTS_MASK = (1 << 56) - 1
DISABLED_POISON_ADDR = 0x3F
DISABLED_POISON_DATA = 0xFFFFFF


def init_key(slot: int) -> int:
    """Unique legal 24-bit baseline key for one slot (independent pattern)."""
    assert 0 <= slot < 56
    return 0x080000 + slot * 0x0101


def sweep_key(slot: int, port: int) -> int:
    """Unique legal 24-bit key for one (slot, write port) sweep pair."""
    assert 0 <= slot < 56 and 0 <= port < 3
    return 0x200000 + slot * 0x0101 + port * 0x10000


def multiport_key(slot: int, tag: int) -> int:
    """Unique legal 24-bit key for one multiport stimulus batch."""
    assert 0 <= slot < 56 and 0 <= tag <= 15
    return 0x300000 + slot * 0x0101 + tag * 0x10000


class IndependentCamModel:
    """Independent 56 x 24-bit CAM model from accepted write history.

    The model never reads DUT internals or observed masks.  A write batch is
    applied only after its N+1 visibility rising edge has been observed by the
    environment helper below, matching the candidate numWDelay=2 contract.
    """

    def __init__(self) -> None:
        self._stored: dict[int, int] = {}

    def apply_batch(self, batch: WriteBatch) -> None:
        for _port, slot, key in batch.enabled_writes:
            self._stored[slot] = key

    def expected_mask(self, query_key: int, check_line: int) -> int:
        if check_line == 0:
            hit_check = lambda stored: stored == query_key
        elif check_line == 1:
            hit_check = lambda stored: (stored >> 2) == (query_key >> 2)
        else:
            raise ValueError("check_line must be 0 or 1")
        mask = 0
        for slot, stored in self._stored.items():
            if hit_check(stored):
                mask |= 1 << slot
        return mask

    @property
    def stored_keys(self) -> tuple[int, ...]:
        return tuple(self._stored.get(slot, 0) for slot in range(56))

    @property
    def initialized_mask(self) -> int:
        mask = 0
        for slot in self._stored:
            mask |= 1 << slot
        return mask

    def key_of(self, slot: int) -> int:
        return self._stored[slot]


def _port_writes(batch: WriteBatch) -> list[PortWrite]:
    """Convert one accepted legal WriteBatch into coverage sampling records."""
    return [PortWrite(port, slot, key) for port, slot, key in batch.enabled_writes]


def _write_batch(enabled_by_port: dict[int, tuple[int, int]]) -> WriteBatch:
    """Build one legal WriteBatch; disabled ports carry explicit poison."""
    ports = []
    for port in range(3):
        if port in enabled_by_port:
            slot, key = enabled_by_port[port]
            ports.append(WritePortCommand(True, slot, key))
        else:
            ports.append(
                WritePortCommand(False, DISABLED_POISON_ADDR, DISABLED_POISON_DATA)
            )
    return WriteBatch.from_ports(ports)


async def _accept_write_and_commit(env, model: IndependentCamModel, batch: WriteBatch):
    """Accept a legal write at edge N, step to N+1, then commit the model."""
    acceptance = await env.write(batch)
    assert acceptance.request == batch
    assert acceptance.accepted is True
    assert acceptance.edge.write == batch
    assert acceptance.edges_until_visible == 1
    assert env.outstanding_writes == 1

    visibility_snapshot = await env.wait_edges(1)
    assert all(not command.enabled for command in visibility_snapshot.write.ports)
    assert env.outstanding_writes == 0

    model.apply_batch(batch)
    return acceptance


async def _query_full(
    env,
    model: IndependentCamModel,
    key0: int,
    line0: int,
    key1: int,
    line1: int,
    context: str,
):
    """Sample both query ports and compare complete 2 x 56-bit masks."""
    request = QueryRequest((key0, key1), (line0, line1))
    response = await env.query(request)
    assert response.request == request
    expected = (
        model.expected_mask(key0, line0),
        model.expected_mask(key1, line1),
    )
    env.checker.check(expected, response.masks, context=context)
    return response, expected


async def _initialize_all_slots(env, model: IndependentCamModel) -> None:
    """Initialize every slot through legal write ports to define the full pool."""
    for base in range(0, 56, 3):
        enabled = {}
        for offset in range(3):
            slot = base + offset
            if slot < 56:
                enabled[offset] = (slot, init_key(slot))
        await _accept_write_and_commit(env, model, _write_batch(enabled))
    assert model.initialized_mask == ALL_SLOTS_MASK


async def _verify_all_slot_keys(env, model: IndependentCamModel, context: str) -> None:
    """Verify every slot's current model key on both query ports full-mask."""
    assert model.initialized_mask == ALL_SLOTS_MASK
    keys = model.stored_keys
    assert len(set(keys)) == 56, "slot keys must stay unique for slot-wise checks"
    for slot, key in enumerate(keys):
        assert model.expected_mask(key, 0) == (1 << slot)
        response, _ = await _query_full(
            env, model, key, 0, key, 0, f"{context}_slot{slot}"
        )
        assert response.port_masks == (1 << slot, 1 << slot)


async def _finish_and_check_stable(
    env,
    model: IndependentCamModel,
    unique_slot_keys: bool,
    stable_requests: list[tuple[int, int, str]],
    context: str,
) -> None:
    """Finish with bounded drain, confirm idle inputs and no late changes."""
    finish = await env.finish(drain_cycles=2)
    assert finish.complete is True
    assert finish.drained is True
    assert finish.drain_cycles == 2
    assert finish.outstanding_writes == 0
    assert finish.idle_inputs_confirmed is True
    assert all(not command.enabled for command in finish.write.ports)
    assert env.outstanding_writes == 0

    await env.wait_edges(1)
    if unique_slot_keys:
        await _verify_all_slot_keys(env, model, f"{context}_post_finish")
    for key0, key1, label in stable_requests:
        await _query_full(
            env, model, key0, 0, key1, 0, f"{context}_post_finish_{label}"
        )


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-SLOTS")
async def test_s_write_slots_all_ports_full_mask(env):
    """S-WRITE-SLOTS: all 56 slots through all 3 write ports, full pool masks.

    Legal stimulus: begin from a legally initialized full 56-slot pool, then
    sweep every slot through write port (slot + sweep) % 3 for sweep 0/1/2 so
    every slot is written by each port exactly once; all enabled addresses in
    one cycle are distinct, all keys are distinguishable 24-bit values and
    disabled ports carry explicit poison.

    Independent expected: after each write's N+1 visibility edge the independent
    56x24 storage model holds the last accepted key for each slot; querying each
    slot's key on both ports yields exactly that slot's bit across the complete
    56-bit mask, including all previously written slots.

    Completion: all 56 slots x 3 write ports are driven and accepted on real
    write pins, both query ports are compared across the full mask for every
    slot after each sweep, no accepted write remains outstanding and no late
    change appears after bounded finish.
    """
    model = IndependentCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    edge_index = 0
    await env.reset()
    await _initialize_all_slots(env, model)

    written_via = {slot: set() for slot in range(56)}

    for sweep in range(3):
        accepted_batches: list[WriteBatch] = []
        for base in range(0, 56, 3):
            enabled = {}
            for offset in range(3):
                slot = base + offset
                if slot >= 56:
                    continue
                port = (slot + sweep) % 3
                enabled[port] = (slot, sweep_key(slot, port))
            batch = _write_batch(enabled)
            await _accept_write_and_commit(env, model, batch)
            accepted_batches.append(batch)
            for port, (slot, _key) in enabled.items():
                written_via[slot].add(port)

        for slot in range(56):
            port = (slot + sweep) % 3
            key = sweep_key(slot, port)
            assert model.expected_mask(key, 0) == (1 << slot)
            response, _ = await _query_full(
                env, model, key, 0, key, 0, f"slots_sweep{sweep}_slot{slot}"
            )
            assert response.port_masks == (1 << slot, 1 << slot)

        # Formal functional coverage is sampled only after every slot mask of
        # this accepted sweep has been compared against the independent model.
        for batch in accepted_batches:
            edge_index += 1
            cov.sample_write(_port_writes(batch), edge=edge_index)

    assert all(written_via[slot] == {0, 1, 2} for slot in range(56))
    await _verify_all_slot_keys(env, model, "slots_final_pool")

    miss_key = 0x6B6B6B
    assert model.expected_mask(miss_key, 0) == 0
    response, _ = await _query_full(
        env, model, miss_key, 0, miss_key, 0, "slots_final_miss"
    )
    assert response.port_masks == (0, 0)

    final_key_55 = sweep_key(55, (55 + 2) % 3)
    final_key_0 = sweep_key(0, (0 + 2) % 3)
    await _finish_and_check_stable(
        env,
        model,
        True,
        [(final_key_55, final_key_0, "hit_pair"), (miss_key, miss_key, "miss")],
        "slots",
    )


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-MULTIPORT")
async def test_s_write_multiport_classes_full_mask(env):
    """S-WRITE-MULTIPORT: 2/3-port same-cycle writes across legal classes.

    Legal stimulus: from a legally initialized full 56-slot pool, assert
    io_wen_i=1 on two or three write ports in the same cycle with distinct legal
    addresses covering same-bank contiguous/noncontiguous slots, cross-bank
    boundary pairs (7/8, 27/28, 54/55), first/last slots (0/55), adjacent slots
    and cross-bank nonadjacent slots; disabled ports carry explicit poison.

    Independent expected: after N+1 visibility, only the enabled port target
    slots hold their new keys and every other slot keeps its prior model value;
    full 56-bit masks on both query ports match the independent storage model
    with no address aliasing or cross-bank corruption.

    Completion: every multi-port combination class is sampled on real write
    ports and followed by full-pool comparisons on both query ports after N+1;
    final writes drain with idle inputs and no extra changes after finish.
    """
    model = IndependentCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    edge_index = 0
    await env.reset()
    await _initialize_all_slots(env, model)

    scenarios = [
        ("three_same_bank_contiguous", [(0, 0), (1, 1), (2, 2)]),
        ("three_same_bank_noncontiguous", [(0, 1), (1, 4), (2, 6)]),
        ("two_same_bank_noncontiguous", [(0, 2), (2, 5)]),
        ("three_boundary_cross_7_8", [(0, 7), (1, 8), (2, 20)]),
        ("two_boundary_cross_27_28", [(0, 27), (1, 28)]),
        ("three_boundary_cross_54_55", [(0, 54), (1, 55), (2, 26)]),
        ("two_first_last_0_55", [(0, 0), (1, 55)]),
        ("three_first_last_0_55", [(0, 0), (1, 55), (2, 27)]),
        ("three_adjacent_9_10_11", [(0, 9), (1, 10), (2, 11)]),
        ("two_adjacent_cross_6_7", [(0, 6), (1, 7)]),
        ("three_cross_bank_nonadjacent", [(0, 5), (1, 22), (2, 47)]),
        ("two_cross_bank_nonadjacent", [(1, 3), (2, 52)]),
    ]

    miss_key = 0x6C6C6C
    for tag, (name, port_slots) in enumerate(scenarios):
        enabled = {
            port: (slot, multiport_key(slot, tag)) for port, slot in port_slots
        }
        batch = _write_batch(enabled)
        assert len(batch.enabled_writes) == len(port_slots)
        await _accept_write_and_commit(env, model, batch)

        items = [enabled[port] for port in sorted(enabled)]
        key_a = items[0][1]
        key_b = items[-1][1]
        response, expected = await _query_full(
            env, model, key_a, 0, key_b, 0, f"multiport_{name}"
        )
        assert expected[0] == (1 << items[0][0])
        assert expected[1] == (1 << items[-1][0])
        assert response.port_masks == expected

        response, _ = await _query_full(
            env, model, miss_key, 0, miss_key, 0, f"multiport_{name}_miss"
        )
        assert response.port_masks == (0, 0)

        await _verify_all_slot_keys(env, model, f"multiport_{name}")
        edge_index += 1
        cov.sample_write(_port_writes(batch), edge=edge_index)

    last_key = model.key_of(55)
    other_key = model.key_of(0)
    await _finish_and_check_stable(
        env,
        model,
        True,
        [(last_key, other_key, "hit_pair"), (miss_key, miss_key, "miss")],
        "multiport",
    )


@pytest.mark.api
@pytest.mark.scenario("S-MATCH-SET")
async def test_s_match_set_hit_classes_full_mask(env):
    """S-MATCH-SET: miss/single/multi-slot/cross-bank shared-key hit sets.

    Legal stimulus: legally initialize the full 56-slot pool, then write a
    unique single-slot key, a same-bank multi-slot shared key, and a cross-bank
    shared key into their target slots; drive io_violationMdata_p with each
    24-bit key at io_violationCheckLine_p=0 and sample the stable masks.

    Independent expected: io_violationMmask_p_0..55 equals slot-wise full
    24-bit equality from the independent 56x24 storage model: all zero on miss,
    exactly the single bit on single hit, and all matching slots on same-bank
    multi-slot or cross-bank shared keys, with no extra or missing hits.

    Completion: all four hit-set classes are compared slot-by-slot across all
    56 bits on both real query ports, with bounded finish and stability check.
    """
    model = IndependentCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    await env.reset()
    await _initialize_all_slots(env, model)

    single_key = 0x5A5A01
    multi_same_bank_key = 0x5A5A02
    cross_bank_shared_key = 0x5A5A04
    miss_key = 0x6B6B6B
    assert len({single_key, multi_same_bank_key, cross_bank_shared_key, miss_key}) == 4
    assert all(
        key not in model.stored_keys
        for key in (single_key, multi_same_bank_key, cross_bank_shared_key, miss_key)
    )

    # Install shared keys: single slot 17, same-bank pair 8/12, cross-bank 10/44.
    await _accept_write_and_commit(
        env,
        model,
        _write_batch(
            {
                0: (17, single_key),
                1: (8, multi_same_bank_key),
                2: (44, cross_bank_shared_key),
            }
        ),
    )
    await _accept_write_and_commit(
        env,
        model,
        _write_batch(
            {
                0: (12, multi_same_bank_key),
                1: (10, cross_bank_shared_key),
            }
        ),
    )

    expected_classes = {
        miss_key: 0,
        single_key: 1 << 17,
        multi_same_bank_key: (1 << 8) | (1 << 12),
        cross_bank_shared_key: (1 << 10) | (1 << 44),
    }
    for key, expected_mask in expected_classes.items():
        assert model.expected_mask(key, 0) == expected_mask

    pairs = [
        (miss_key, single_key, "miss_single"),
        (single_key, miss_key, "single_miss"),
        (multi_same_bank_key, cross_bank_shared_key, "multi_cross"),
        (cross_bank_shared_key, multi_same_bank_key, "cross_multi"),
        (miss_key, miss_key, "miss_both"),
        (single_key, single_key, "single_both"),
        (multi_same_bank_key, multi_same_bank_key, "multi_both"),
        (cross_bank_shared_key, cross_bank_shared_key, "cross_both"),
    ]
    for key0, key1, label in pairs:
        response, expected = await _query_full(
            env, model, key0, 0, key1, 0, f"match_set_{label}"
        )
        assert expected == (expected_classes[key0], expected_classes[key1])
        assert response.port_masks == expected
        cov.sample_match(
            query_port=0,
            observed_mask=response.port_masks[0],
            query_key=key0,
        )
        cov.sample_match(
            query_port=1,
            observed_mask=response.port_masks[1],
            query_key=key1,
        )

    await _finish_and_check_stable(
        env,
        model,
        False,
        [
            (single_key, miss_key, "single_miss"),
            (multi_same_bank_key, cross_bank_shared_key, "multi_cross"),
        ],
        "match_set",
    )


@pytest.mark.api
@pytest.mark.scenario("S-MATCH-BITWALK")
async def test_s_match_bitwalk_24bit_full_mask(env):
    """S-MATCH-BITWALK: all 24 bit positions positive/negative and boundaries.

    Legal stimulus: legally initialize the full 56-slot pool, write slots
    holding all-zero, all-one and a non-boundary base key, then for every bit
    b in 0..23 drive the matching key and a key differing only in bit b at
    io_violationCheckLine_p=0 for each target, covering bit 23, bit 0 and the
    all-zero/all-one boundaries; sample both query ports' full masks.

    Independent expected: each single-bit-flip counterexample clears the hit
    bit of its target slot without affecting other slots, while the matching
    key keeps the target hit bit; the complete 56-bit mask matches the
    independent storage model bit by bit.

    Completion: all 24 bit positions in both positive and negative cases plus
    the all-zero/all-one boundaries are compared slot-by-slot on both real
    query ports with no uncompared bit, bounded finish and stability check.
    """
    model = IndependentCamModel()
    cov = CoverageModel(prefix="lqpaddrmodule_1")
    await env.reset()
    await _initialize_all_slots(env, model)

    bitwalk_targets = [
        (17, 0xA5C3F0),
        (0, 0x000000),
        (55, 0xFFFFFF),
    ]
    await _accept_write_and_commit(
        env,
        model,
        _write_batch(
            {
                port: (slot, key)
                for port, (slot, key) in enumerate(bitwalk_targets)
            }
        ),
    )

    for slot, key in bitwalk_targets:
        assert model.expected_mask(key, 0) == (1 << slot)
        response, expected = await _query_full(
            env, model, key, 0, key, 0, f"bitwalk_slot{slot}_match"
        )
        assert expected == (1 << slot, 1 << slot)
        assert response.port_masks == expected
        for query_port in (0, 1):
            cov.sample_match(
                query_port=query_port,
                observed_mask=response.port_masks[query_port],
                query_key=key,
            )

        for bit in range(24):
            flipped = key ^ (1 << bit)
            assert model.expected_mask(flipped, 0) == 0
            response, expected = await _query_full(
                env, model,
                flipped, 0, flipped, 0,
                f"bitwalk_slot{slot}_bit{bit}_flip",
            )
            assert expected == (0, 0)
            assert response.port_masks == (0, 0)
            for query_port in (0, 1):
                cov.sample_match(
                    query_port=query_port,
                    observed_mask=response.port_masks[query_port],
                    query_key=flipped,
                    bit_walk_active=True,
                    bit_walk_bit=bit,
                    bit_walk_polarity="negative_single_bit_flip",
                )

            response, expected = await _query_full(
                env, model,
                key, 0, key, 0,
                f"bitwalk_slot{slot}_bit{bit}_match",
            )
            assert expected == (1 << slot, 1 << slot)
            assert response.port_masks == expected
            for query_port in (0, 1):
                cov.sample_match(
                    query_port=query_port,
                    observed_mask=response.port_masks[query_port],
                    query_key=key,
                    bit_walk_active=True,
                    bit_walk_bit=bit,
                    bit_walk_polarity="positive_exact_match",
                )

    zero_key = bitwalk_targets[1][1]
    one_key = bitwalk_targets[2][1]
    base_key = bitwalk_targets[0][1]
    miss_key = 0x6D6D6D
    assert model.expected_mask(miss_key, 0) == 0
    await _finish_and_check_stable(
        env,
        model,
        True,
        [(zero_key, one_key, "zero_one"), (base_key, miss_key, "base_miss")],
        "bitwalk",
    )
