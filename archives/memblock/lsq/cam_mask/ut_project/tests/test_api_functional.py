"""Real-DUT basic transaction API functional scenarios for LqMaskModule.

These tests exercise the transaction API implemented in ``env``/``transactions``
against the real native ``DUTLqMaskModule`` fixture.  Every expected query
vector is derived from an independent in-test slot model driven only by the
legal input history (no DUT internal registers and no actual-output reuse).
Each test checks request emission versus acceptance, both query ports on the
full 112-bit output, N/N+1 write visibility, and bounded completion.

Scenario traceability (verification-spec scenario ID -> test entry with legal
stimulus, independent expected answer and completion obligation):

- W-SINGLE-ALL -> test_api_offer_accept_response_finish,
  test_api_all_write_ports_all_slots: legal single-port write of a
  distinguishable 16-bit mask to slot 0..55 after pipeline flush; expected
  slot j updates only after N+1 while the other 55 slots hold; completion is
  all 3 ports x 56 slots verified through both query ports and bounded
  finish (outstanding=0).
- W-BANK-MULTI -> test_api_bank_multi_and_boundary_aliases: legal 2-3 enabled
  ports writing distinct slots in the same bank or across banks; expected all
  targets visible together after N+1 with no cross-bank bleed; completion is
  same-bank and cross-bank groups covering all 8 banks on both ports.
- W-BOUNDARY-ALIAS -> test_api_bank_multi_and_boundary_aliases: legal single
  write to each of the 16 bank-boundary slots and neighbours; expected only
  the target slot changes; completion is all 16 boundary slots compared with
  no outstanding writes.
- T-EDGE-PAIR -> test_api_timing_edges_and_query_combination: legal write at
  edge N changing a slot between distinguishable keys; expected old key at
  N-pre/N-post/N+1-pre and new key at N+1-post; completion is both key
  transition directions over all four stable windows on both ports.
- T-QUERY-COMBO -> test_api_timing_edges_and_query_combination: legal
  combinational query-mask changes (zero/single/all-ones) without a clock and
  a fixed mask across a write-visible edge; expected immediate combinational
  response; completion is repeated/stable queries plus write visibility on
  both ports.
- T-PIPE-DRAIN -> test_api_pipeline_drain_no_late_writes: legal consecutive
  writes at N/N+1/N+2 followed by idle cycles; expected each write becomes
  visible once at its own N+1; completion is full-pool model agreement on
  drain cycles with an empty pending queue.
- H-IDLE-POISON -> test_api_hold_idle_and_mixed_poison: legal idle cycles
  with wen=0 and poisoned disabled waddr/wdata; expected hold of all slots;
  completion is all poisoned idle cycles compared on both ports.
- H-MIXED-POISON -> test_api_hold_idle_and_mixed_poison: legal mixed cycles
  with one enabled write and poisoned disabled ports while a prior write is
  in flight; expected only enabled targets update at their own N+1;
  completion is idle/mixed/in-flight poison history compared with bounded
  finish.
- M-EMPTY-SINGLE-MULTI -> test_api_match_sets_full_pool_and_no_filter: legal
  known-pool queries for zero, single, multi, cross-bank and extreme-bit
  hits; expected complete 56-bit OR_b(mask&data) vector per port; completion
  is every slot hit and miss compared on both ports.
- M-FULL-POOL -> test_api_match_sets_full_pool_and_no_filter: legal
  known-pool queries with all-ones, single-bit and byte patterns; expected
  independent bitwise-OR candidate vector; completion is all 56 slots
  compared on both ports after writes settle.
- M-NO-FILTER -> test_api_match_sets_full_pool_and_no_filter: legal
  multi-hit and single-hit control queries; expected full candidate set with
  no valid or age filtering; completion is at least one 3+ slot hit and one
  single hit on both ports.
- P-QUERY-INDEP -> test_api_query_ports_independent_and_cross: legal
  same-cycle distinct masks on both query ports including zero/all-ones
  controls; expected each port independently matches its own mask; completion
  is complete 112-bit comparison with no cross-use.
- P-QUERY-CROSS -> test_api_query_ports_independent_and_cross: legal
  adjacent-cycle mask swap between ports; expected swapped outputs without
  residue; completion is all 56 slots per port across both orders.
- P-WRITE-ALL -> test_api_all_write_ports_all_slots: legal traversal of slots
  0..55 by each write port alone with the other ports disabled/poisoned;
  expected each port writes its target slot only; completion is 3 x 56
  writes verified through both query ports and bounded finish.
- B-ZERO-DISJOINT -> test_api_byte_interaction_classes_and_multi_slot: legal
  known-pool queries over zero, disjoint, partial and containment classes;
  expected bits follow OR_b(mask&data) with zero never hitting; completion is
  all five classes compared on both ports.
- B-SINGLE-BIT-SWEEP -> test_api_byte_bit_sweep_and_value_reconstruction:
  legal single-bit and multi-bit writes/queries across the 16 byte bits;
  expected bit b maps to mask bit b and single-bit queries reconstruct each
  slot; completion is hit and miss for all 16 bits plus one full 16-bit
  reconstruction per port.
- B-MULTI-SLOT -> test_api_byte_interaction_classes_and_multi_slot: legal
  multi-slot byte patterns queried with shared and changing masks; expected
  independent per-slot hit bits with no cross-slot crosstalk; completion is
  8+ distinct patterns and full 56-bit comparison on both ports.
- R-SAME-SLOT-CONSEC -> test_api_reuse_same_slot_and_concurrent_ports: legal
  consecutive overwrites of one slot with distinguishable A/B/C on adjacent
  edges; expected A at N+1, B at N+2, C at N+3 with old keys expired;
  completion is every visibility edge compared and final value matched.
- R-CROSS-BANK -> test_api_reuse_cross_bank_interleaving: legal interleaved
  cross-bank writes and overwrites; expected each slot follows its last
  visible write; completion is all 8 banks' slots compared over the sequence.
- R-CONCURRENT-PORTS -> test_api_reuse_same_slot_and_concurrent_ports: legal
  port-0 write then port-1 overwrite of the same slot with port-2 writing
  another slot; expected B and C become visible at their own N+1 after A;
  completion is the cross-port same-slot history and other-slot value
  compared with bounded finish.
- R-RANDOM -> test_api_constrained_random_history: legal fixed-seed random
  0-3 writes (distinct addresses) with random masks and poisoned disabled
  ports; expected per-cycle agreement with the independent queued SlotModel;
  completion is the fixed-seed run plus 16-bit reconstruction and bounded
  finish.
"""

from __future__ import annotations

import random

import pytest

from checker import ExpectedQuery
from transactions import (
    CycleInput,
    FULL_MASK,
    NUM_SLOTS,
    NUM_WRITE_PORTS,
    PortWrite,
    SLOT_MASK,
)


def _expected_hits(values, mask: int) -> int:
    """Independent OR_b(mask[b] & data[j][b]) over legally known slots."""
    hits = 0
    for slot, value in enumerate(values):
        if value is not None and (value & mask) != 0:
            hits |= 1 << slot
    return hits


class SlotModel:
    """Two-edge visibility slot model driven only by legal request history.

    ``slots`` holds values visible after the most recently accepted edge.
    ``pending`` holds the enabled writes accepted at that edge, which become
    visible only after the next accepted rising edge (N+1).
    """

    def __init__(self) -> None:
        self.slots = [None] * NUM_SLOTS
        self.pending = []

    def known_slots(self) -> int:
        mask = 0
        for slot, value in enumerate(self.slots):
            if value is not None:
                mask |= 1 << slot
        return mask

    def expected_masks(self, query_masks):
        return tuple(_expected_hits(self.slots, mask) for mask in query_masks)

    def expected_query(self, query_masks) -> ExpectedQuery:
        return ExpectedQuery(self.expected_masks(query_masks), self.known_slots())

    def apply_pending(self) -> None:
        for slot, data in self.pending:
            self.slots[slot] = data
        self.pending = []

    def schedule(self, request: CycleInput) -> None:
        self.pending = [(p.slot, p.data) for p in request.writes if p.enabled]

    def consume(self, env, observation) -> None:
        env.check_inputs(observation.request, observation.pre)
        env.check_inputs(observation.request, observation.post)
        env.check_query(
            self.expected_query(observation.request.query_masks), observation.pre
        )
        self.apply_pending()
        env.check_query(
            self.expected_query(observation.request.query_masks), observation.post
        )
        self.schedule(observation.request)


def _enabled_count(request: CycleInput) -> int:
    return sum(1 for port in request.writes if port.enabled)


async def _flush(env, model: SlotModel, cycles: int = 3):
    observations = await env.flush_pipeline(cycles)
    assert len(observations) == cycles
    for observation in observations:
        model.consume(env, observation)
    assert env.obligations()["outstanding_writes"] == 0
    assert env.obligations()["pending_request"] == 0
    return observations


async def _step(env, model: SlotModel, request: CycleInput):
    before = env.obligations()
    observation = await env.step(request)
    after = env.obligations()
    writes = _enabled_count(request)
    assert after["issued_requests"] == before["issued_requests"] + 1
    assert after["issued_writes"] == before["issued_writes"] + writes
    assert after["accepted_cycles"] == before["accepted_cycles"] + 1
    assert after["accepted_writes"] == before["accepted_writes"] + writes
    assert after["visible_writes"] == before["visible_writes"] + before["outstanding_writes"]
    assert after["outstanding_writes"] == writes
    assert after["pending_request"] == 0
    assert observation.pre.phase == "comb_stable"
    assert observation.post.phase == "rising_stable"
    assert observation.pre.cycle == observation.cycle
    assert observation.post.cycle == observation.cycle
    model.consume(env, observation)
    return observation


async def _finish(env, model: SlotModel, observe_cycles: int = 2):
    observations = await env.finish(observe_cycles=observe_cycles)
    assert len(observations) == observe_cycles
    for observation in observations:
        model.consume(env, observation)
    assert model.pending == []
    obligations = env.obligations()
    assert obligations["outstanding_writes"] == 0
    assert obligations["pending_request"] == 0
    return observations


async def _respond(env, model: SlotModel, mask0: int, mask1: int):
    cycle_before = env.cycle
    snapshot = await env.respond(mask0, mask1)
    assert env.cycle == cycle_before
    assert snapshot.cycle == cycle_before
    assert snapshot.query_masks == (mask0, mask1)
    assert snapshot.phase == "comb_stable"
    env.check_query(model.expected_query((mask0, mask1)), snapshot)
    return snapshot


def _default_pool_values():
    values = []
    for slot in range(NUM_SLOTS):
        value = ((slot * 0x0137 + 0x0042) ^ (1 << (slot % 16))) & 0xFFFF
        if value in (0, 0xFFFF):
            value ^= 0x0055
        values.append(value)
    return values


def _match_pool_values():
    """56 known patterns: zero, duplicates, reserved bits, unique bit12."""
    values = [0] * NUM_SLOTS
    values[0] = 0x0002
    values[1] = values[2] = values[3] = 0x0001
    values[4] = values[5] = values[6] = 0x8000
    values[7] = values[8] = 0x0011
    values[9] = values[10] = 0x8800
    values[11] = 0x0041
    values[12] = 0x00A0
    values[13] = 0x0081
    values[14] = 0x8100
    values[20] = 0x0004
    values[21] = 0x0008
    values[22] = 0x000C
    values[55] = 0x1000
    for slot in list(range(15, 20)) + list(range(23, 55)):
        values[slot] = 0x0001 | (((slot * 7) & 0xFF) << 4)
    return values


async def _init_pool(env, model: SlotModel, values):
    assert len(values) == NUM_SLOTS
    query_masks = (FULL_MASK, 0xA5A5)
    for start in range(0, NUM_SLOTS, NUM_WRITE_PORTS):
        writes = []
        for port in range(NUM_WRITE_PORTS):
            slot = start + port
            if slot < NUM_SLOTS:
                writes.append(PortWrite.write(slot, values[slot]))
            else:
                writes.append(PortWrite.disabled(63, 0xFFFF))
        await _step(
            env,
            model,
            CycleInput.parallel_writes(writes, query_masks=query_masks),
        )
    await _step(env, model, CycleInput.idle(query_masks=query_masks))
    assert model.known_slots() == SLOT_MASK
    assert model.slots == list(values)


@pytest.mark.api
@pytest.mark.scenario("W-SINGLE-ALL")
async def test_api_offer_accept_response_finish(env):
    """Emit/accept phases, N/N+1 visibility, combinational query and finish."""
    model = SlotModel()
    await _flush(env, model, 3)

    slot = 33
    await _step(
        env,
        model,
        CycleInput.single_write(
            slot,
            0x0002,
            port=0,
            query_masks=(0x0002, 0x0008),
            disabled_poison=(63, 0xFFFF),
        ),
    )
    await _step(
        env,
        model,
        CycleInput.idle(query_masks=(0x0002, 0x0008)),
    )

    request = CycleInput.single_write(
        slot,
        0x0004,
        port=1,
        query_masks=(0x0002, 0x0004),
        disabled_poison=(63, 0xFFFF),
    )
    cycle_before = env.cycle
    before_offer = env.obligations()
    pre = await env.offer(request)
    after_offer = env.obligations()
    assert after_offer["issued_requests"] == before_offer["issued_requests"] + 1
    assert after_offer["issued_writes"] == before_offer["issued_writes"] + 1
    assert after_offer["accepted_cycles"] == before_offer["accepted_cycles"]
    assert after_offer["pending_request"] == 1
    assert after_offer["outstanding_writes"] == before_offer["outstanding_writes"]
    assert pre.phase == "comb_stable"
    assert pre.cycle == cycle_before
    env.check_inputs(request, pre)
    env.check_query(model.expected_query(request.query_masks), pre)
    assert pre.hit(0, slot) and not pre.hit(1, slot)

    post = await env.accept()
    after_accept = env.obligations()
    assert after_accept["accepted_cycles"] == before_offer["accepted_cycles"] + 1
    assert after_accept["accepted_writes"] == before_offer["accepted_writes"] + 1
    assert after_accept["pending_request"] == 0
    assert after_accept["outstanding_writes"] == 1
    assert post.phase == "rising_stable"
    assert post.cycle == cycle_before
    env.check_inputs(request, post)
    env.check_query(model.expected_query(request.query_masks), post)
    assert post.hit(0, slot) and not post.hit(1, slot)

    # Advance the accepted request through the model exactly like env does.
    model.apply_pending()
    model.schedule(request)

    # N+1: pre still old, post shows the new key on query port 1.
    next_observation = await _step(
        env, model, CycleInput.idle(query_masks=(0x0002, 0x0004))
    )
    assert next_observation.pre.hit(0, slot) and not next_observation.pre.hit(1, slot)
    assert not next_observation.post.hit(0, slot)
    assert next_observation.post.hit(1, slot)

    # Combinational query changes do not advance the cycle.
    snap = await _respond(env, model, 0x0004, 0x0002)
    assert snap.hit(0, slot) and not snap.hit(1, slot)
    snap = await _respond(env, model, 0x0000, 0xFFFF)
    assert snap.result_masks[0] == 0
    assert (snap.result_masks[1] & model.known_slots()) == model.expected_masks(
        (0, 0xFFFF)
    )[1]
    assert not snap.hit(0, slot) and snap.hit(1, slot)

    # Reconstruct the stored 16-bit value using 16 single-bit comb queries.
    reconstructed = 0
    for bit in range(16):
        bit_snapshot = await _respond(env, model, 1 << bit, 0)
        if bit_snapshot.hit(0, slot):
            reconstructed |= 1 << bit
    assert reconstructed == 0x0004

    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("W-SINGLE-ALL", "P-WRITE-ALL")
async def test_api_all_write_ports_all_slots(env):
    """Each write port independently traverses all 56 slots with poison off."""
    model = SlotModel()
    await _flush(env, model, 3)

    values_by_port = []
    for port in range(NUM_WRITE_PORTS):
        base = []
        for slot in range(NUM_SLOTS):
            value = ((slot * 0x0137 + 0x0042) ^ (1 << (slot % 16))) & 0xFFFF
            if value in (0, 0xFFFF):
                value ^= 0x0055
            base.append(value)
        values_by_port.append(base)

    expected_slots = [None] * NUM_SLOTS
    for port in range(NUM_WRITE_PORTS):
        for slot in range(NUM_SLOTS):
            old = expected_slots[slot]
            if old is None:
                new = values_by_port[port][slot]
            else:
                new = (~old) & 0xFFFF
                if new == 0:
                    new = 0x0001
            expected_slots[slot] = new
            poison_slot = (slot + 7) % 64
            poison_data = (~new) & 0xFFFF
            request = CycleInput.single_write(
                slot,
                new,
                port=port,
                query_masks=(new, (~new) & 0xFFFF),
                disabled_poison=(poison_slot, poison_data),
            )
            await _step(env, model, request)
        await _step(
            env,
            model,
            CycleInput.idle(query_masks=(FULL_MASK, FULL_MASK)),
        )
        assert model.slots == expected_slots

    assert model.known_slots() == SLOT_MASK
    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("W-BANK-MULTI", "W-BOUNDARY-ALIAS")
async def test_api_bank_multi_and_boundary_aliases(env):
    """Same-bank/cross-bank parallel writes and all 16 bank boundary slots."""
    model = SlotModel()
    await _init_pool(env, model, _default_pool_values())

    for bank in range(8):
        base = bank * 7
        target_slots = [base, base + 3, base + 6]
        writes = []
        new_values = []
        for slot in target_slots:
            old = model.slots[slot]
            new = (~old) & 0xFFFF
            assert new not in (0, 0xFFFF)
            writes.append(PortWrite.write(slot, new))
            new_values.append(new)
        await _step(
            env,
            model,
            CycleInput.parallel_writes(
                writes, query_masks=(new_values[0], new_values[1])
            ),
        )
        await _step(
            env,
            model,
            CycleInput.idle(query_masks=(new_values[2], FULL_MASK)),
        )
        snap = await _respond(env, model, new_values[0], new_values[1])
        assert snap.hit(0, target_slots[0]) and snap.hit(1, target_slots[1])
        snap = await _respond(env, model, new_values[2], 0)
        assert snap.hit(0, target_slots[2]) and not snap.hit(1, target_slots[2])

    # Cross-bank parallel writes with distinct new values.
    cross_groups = [
        [0, 7, 14],
        [13, 21, 42],
        [6, 34, 55],
        [20, 28, 49],
    ]
    for group in cross_groups:
        writes = []
        masks = []
        for slot in group:
            old = model.slots[slot]
            new = (~old) & 0xFFFF
            writes.append(PortWrite.write(slot, new))
            masks.append(new)
        await _step(
            env,
            model,
            CycleInput.parallel_writes(writes, query_masks=(masks[0], masks[1])),
        )
        await _step(env, model, CycleInput.idle(query_masks=(masks[2], FULL_MASK)))
        snap = await _respond(env, model, masks[0], FULL_MASK)
        assert snap.hit(0, group[0])
        snap = await _respond(env, model, masks[2], masks[1])
        assert snap.hit(0, group[2]) and snap.hit(1, group[1])

    boundary_slots = (0, 6, 7, 13, 14, 20, 21, 27, 28, 34, 35, 41, 42, 48, 49, 55)
    for index, slot in enumerate(boundary_slots):
        old = model.slots[slot]
        new = (~old) & 0xFFFF
        await _step(
            env,
            model,
            CycleInput.single_write(
                slot,
                new,
                port=index % NUM_WRITE_PORTS,
                query_masks=(new, old),
                disabled_poison=(63, 0xFFFF),
            ),
        )
        observation = await _step(
            env, model, CycleInput.idle(query_masks=(new, old))
        )
        assert observation.post.hit(0, slot)
        assert not observation.post.hit(1, slot)

    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("T-EDGE-PAIR", "T-QUERY-COMBO")
async def test_api_timing_edges_and_query_combination(env):
    """N/N+1 edge pairs in both hit directions and combinational query changes."""
    model = SlotModel()
    await _init_pool(env, model, _default_pool_values())

    slot = 12
    await _step(
        env,
        model,
        CycleInput.single_write(slot, 0x0010, query_masks=(0x0010, 0x0001)),
    )
    await _step(env, model, CycleInput.idle(query_masks=(0x0010, 0x0001)))
    assert model.slots[slot] == 0x0010

    # Edge N writes 0x0001: old hits port 0, new hits port 1 (disjoint keys).
    observation_n = await _step(
        env,
        model,
        CycleInput.single_write(slot, 0x0001, query_masks=(0x0010, 0x0001)),
    )
    assert observation_n.pre.hit(0, slot)
    assert not observation_n.pre.hit(1, slot)
    assert observation_n.post.hit(0, slot)
    assert not observation_n.post.hit(1, slot)

    observation_n1 = await _step(
        env, model, CycleInput.idle(query_masks=(0x0010, 0x0001))
    )
    assert observation_n1.pre.hit(0, slot)
    assert not observation_n1.pre.hit(1, slot)
    assert not observation_n1.post.hit(0, slot)
    assert observation_n1.post.hit(1, slot)

    snap = await _respond(env, model, 0x0010, 0x0001)
    assert not snap.hit(0, slot) and snap.hit(1, slot)
    snap_zero = await _respond(env, model, 0x0000, 0x0000)
    assert snap_zero.result_masks == (0, 0)
    snap_both = await _respond(env, model, FULL_MASK, 0x0001)
    assert snap_both.hit(0, slot) and snap_both.hit(1, slot)
    snap_repeat = await _respond(env, model, FULL_MASK, 0x0001)
    assert snap_repeat.result_masks == snap_both.result_masks

    # Keep query masks fixed while another slot's write becomes visible.
    other = 40
    old_other = model.slots[other]
    new_other = (~old_other) & 0xFFFF
    fixed_masks = (new_other, 0x0001)
    await _step(
        env,
        model,
        CycleInput.single_write(other, new_other, query_masks=fixed_masks),
    )
    visibility = await _step(env, model, CycleInput.idle(query_masks=fixed_masks))
    assert not visibility.pre.hit(0, other)
    assert visibility.post.hit(0, other)

    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("T-PIPE-DRAIN")
async def test_api_pipeline_drain_no_late_writes(env):
    """Consecutive writes drain once each with no late or residual changes."""
    model = SlotModel()
    await _init_pool(env, model, _default_pool_values())

    sequence = [5, 22, 49]
    expected = []
    for index, slot in enumerate(sequence):
        old = model.slots[slot]
        new = (~old) & 0xFFFF
        expected.append((slot, new))
        await _step(
            env,
            model,
            CycleInput.single_write(
                slot,
                new,
                port=index % NUM_WRITE_PORTS,
                query_masks=(new, (~new) & 0xFFFF),
                disabled_poison=(63, 0xFFFF),
            ),
        )

    for slot, new in expected:
        drain = await _step(
            env,
            model,
            CycleInput.idle(query_masks=(new, (~new) & 0xFFFF)),
        )
        assert not drain.post.hit(1, slot)
        assert model.slots[slot] == new

    for _ in range(3):
        observation = await _step(
            env, model, CycleInput.idle(query_masks=(FULL_MASK, 0xA5A5))
        )
    assert model.pending == []
    assert all(model.slots[slot] == new for slot, new in expected)
    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("H-IDLE-POISON", "H-MIXED-POISON")
async def test_api_hold_idle_and_mixed_poison(env):
    """Disabled ports with poison keep storage; in-flight writes finish."""
    model = SlotModel()
    await _init_pool(env, model, _default_pool_values())

    for index, target in enumerate((0, 6, 7, 13, 48, 49, 55)):
        current = model.slots[target]
        assert current not in (0, 0xFFFF)
        masks = ((~current) & 0xFFFF, current)
        writes = (
            PortWrite.disabled(target, 0xFFFF),
            PortWrite.disabled((target + 1) % 64, 0x0000),
            PortWrite.disabled(63, (index * 0x1111) & 0xFFFF),
        )
        observation = await _step(
            env, model, CycleInput(writes=writes, query_masks=masks)
        )
        assert not observation.post.hit(0, target)
        assert observation.post.hit(1, target)

    slot_a, slot_b, slot_c = 10, 11, 30
    old_a = model.slots[slot_a]
    old_b = model.slots[slot_b]
    old_c = model.slots[slot_c]
    new_a = (~old_a) & 0xFFFF
    new_c = (~old_c) & 0xFFFF
    assert new_a not in (0, 0xFFFF) and new_c not in (0, 0xFFFF)

    # Edge N: port 0 writes A; ports 1/2 disabled and poisoned to B/A.
    obs_n = await _step(
        env,
        model,
        CycleInput.parallel_writes(
            [
                PortWrite.write(slot_a, new_a),
                PortWrite.disabled(slot_b, 0xFFFF),
                PortWrite.disabled(slot_a, 0xFFFF),
            ],
            query_masks=(new_a, (~old_b) & 0xFFFF),
        ),
    )
    assert not obs_n.post.hit(0, slot_a)
    assert not obs_n.post.hit(1, slot_b)

    # Edge N+1: port 0 disabled/poisoned; port 1 writes C; A still appears.
    obs_n1 = await _step(
        env,
        model,
        CycleInput.parallel_writes(
            [
                PortWrite.disabled(slot_b, 0xFFFF),
                PortWrite.write(slot_c, new_c),
                PortWrite.disabled(slot_c, 0xFFFF),
            ],
            query_masks=(new_a, new_c),
        ),
    )
    assert not obs_n1.pre.hit(0, slot_a)
    assert obs_n1.post.hit(0, slot_a)
    assert not obs_n1.post.hit(1, slot_c)

    # Edge N+2: C becomes visible once; no poison leaked to A/B/C.
    obs_n2 = await _step(
        env, model, CycleInput.idle(query_masks=(new_a, new_c))
    )
    assert obs_n2.pre.hit(0, slot_a)
    assert not obs_n2.pre.hit(1, slot_c)
    assert obs_n2.post.hit(0, slot_a)
    assert obs_n2.post.hit(1, slot_c)

    snap = await _respond(env, model, (~old_b) & 0xFFFF, old_b)
    assert not snap.hit(0, slot_b) and snap.hit(1, slot_b)
    snap = await _respond(env, model, (~new_a) & 0xFFFF, (~new_c) & 0xFFFF)
    assert not snap.hit(0, slot_a)
    assert not snap.hit(1, slot_c)
    assert model.slots[slot_b] == old_b

    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("M-EMPTY-SINGLE-MULTI", "M-FULL-POOL", "M-NO-FILTER")
async def test_api_match_sets_full_pool_and_no_filter(env):
    """Complete 56-bit candidate sets: zero/single/multi/full and no filter."""
    model = SlotModel()
    await _init_pool(env, model, _match_pool_values())

    zero = await _respond(env, model, 0x0000, 0x0000)
    assert zero.result_masks == (0, 0)

    full = await _respond(env, model, FULL_MASK, FULL_MASK)
    assert full.result_masks == (SLOT_MASK, SLOT_MASK)
    for slot in range(NUM_SLOTS):
        assert full.hit(0, slot) and full.hit(1, slot)
        assert not zero.hit(0, slot) and not zero.hit(1, slot)

    # Unique bit 12 only in slot 55 -> single-hit control.
    single_mask = 1 << 55
    single = await _respond(env, model, 0x1000, 0x0000)
    assert single.result_masks == (single_mask, 0)

    # Multi-hit across three banks: bits 15 present in slots 4,5,6,9,10,14.
    multi_mask = sum(1 << slot for slot in (4, 5, 6, 9, 10, 14))
    multi = await _respond(env, model, 0x8000, 0x0001)
    assert multi.result_masks[0] == multi_mask
    assert multi.result_masks[0].bit_count() >= 3
    assert 1 << 4 & multi.result_masks[0]
    assert 1 << 14 & multi.result_masks[0]
    assert multi.result_masks[1] == model.expected_masks((0x0001, 0))[0]

    # Partial overlap of two simultaneously driven masks.
    both = await _respond(env, model, 0x0004, 0x0008)
    assert both.result_masks[0] == ((1 << 20) | (1 << 22))
    assert both.result_masks[1] == ((1 << 21) | (1 << 22))

    # Low/high byte and extreme data bits.
    low_byte = await _respond(env, model, 0x00FF, 0xFF00)
    assert low_byte.hit(0, 7) and low_byte.hit(0, 8)
    assert low_byte.hit(1, 9) and low_byte.hit(1, 10) and low_byte.hit(1, 14)
    assert low_byte.result_masks == model.expected_masks((0x00FF, 0xFF00))

    bit0 = await _respond(env, model, 0x0001, 0x8000)
    assert bit0.result_masks == model.expected_masks((0x0001, 0x8000))
    assert bit0.hit(0, 1) and not bit0.hit(0, 55)
    assert bit0.hit(1, 4) and not bit0.hit(1, 55)

    # Every slot participates in both a hit (full mask) and a miss (zero).
    hit_slots = full.hit_slots(0)
    assert len(hit_slots) == NUM_SLOTS
    assert zero.hit_slots(1) == ()

    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("P-QUERY-INDEP", "P-QUERY-CROSS")
async def test_api_query_ports_independent_and_cross(env):
    """Both query ports stay independent within and across adjacent cycles."""
    model = SlotModel()
    await _init_pool(env, model, _match_pool_values())

    snap = await _respond(env, model, 0x0004, 0x0008)
    assert snap.result_masks == ((1 << 20) | (1 << 22), (1 << 21) | (1 << 22))
    snap = await _respond(env, model, 0x0000, FULL_MASK)
    assert snap.result_masks == (0, SLOT_MASK)
    snap = await _respond(env, model, FULL_MASK, 0x0000)
    assert snap.result_masks == (SLOT_MASK, 0)

    m1, m2 = 0x8000, 0x0001
    expected_forward = model.expected_masks((m1, m2))
    expected_swapped = model.expected_masks((m2, m1))
    assert expected_forward[0] == (sum(1 << s for s in (4, 5, 6, 9, 10, 14)))

    obs1 = await _step(env, model, CycleInput.idle(query_masks=(m1, m2)))
    assert obs1.pre.result_masks == expected_forward
    assert obs1.post.result_masks == expected_forward
    obs2 = await _step(env, model, CycleInput.idle(query_masks=(m2, m1)))
    assert obs2.pre.result_masks == expected_swapped
    assert obs2.post.result_masks == expected_swapped

    snap = await _respond(env, model, m2, m1)
    assert snap.result_masks == expected_swapped
    snap = await _respond(env, model, m1, m2)
    assert snap.result_masks == expected_forward

    for port in (0, 1):
        hits = snap.result_masks[port]
        misses = (~hits) & SLOT_MASK
        assert (hits | misses) == SLOT_MASK

    await _finish(env, model, 2)


def _byte_pool_values():
    values = [0x0000, 0x0001, 0x8000, 0x00FF, 0xFF00, 0xFFFF, 0x00F0, 0x0F00]
    for slot in range(len(values), NUM_SLOTS):
        values.append(0x0001 | (((slot * 5 + 3) & 0xFF) << 4))
    return values


@pytest.mark.api
@pytest.mark.scenario("B-ZERO-DISJOINT", "B-MULTI-SLOT")
async def test_api_byte_interaction_classes_and_multi_slot(env):
    """Zero/disjoint/partial/containment classes and multi-slot byte patterns."""
    values = _byte_pool_values()
    model = SlotModel()
    await _init_pool(env, model, values)

    zero = await _respond(env, model, 0x0000, 0x0000)
    assert zero.result_masks == (0, 0)

    full = await _respond(env, model, FULL_MASK, FULL_MASK)
    assert full.result_masks == (SLOT_MASK & ~1, SLOT_MASK & ~1)
    assert not full.hit(0, 0) and not full.hit(1, 0)
    assert full.hit(0, 1) and full.hit(1, 5)

    # Disjoint: query 0x0100 misses slot 3 (0x00FF) but hits slot 4 (0xFF00).
    disjoint = await _respond(env, model, 0x0100, 0x0080)
    assert not disjoint.hit(0, 3) and disjoint.hit(0, 4)
    assert not disjoint.hit(1, 4)

    # Partial intersection: 0x00F0 against 0x00FF partially intersects.
    partial = await _respond(env, model, 0x00F0, 0x0F00)
    assert partial.hit(0, 3)
    assert partial.hit(0, 6)
    assert not partial.hit(0, 4)
    assert partial.hit(1, 7)

    # Containment in both directions hits; zero storage never hits.
    contained = await _respond(env, model, FULL_MASK, 0x000F)
    assert contained.hit(0, 3) and contained.hit(0, 5)
    assert contained.hit(1, 3) and contained.hit(1, 1)
    assert not contained.hit(1, 0) and not contained.hit(1, 2)

    assert len(set(values)) >= 8
    same_low = await _respond(env, model, 0x00F0, 0x00F0)
    assert same_low.result_masks[0] == same_low.result_masks[1]
    assert same_low.result_masks == model.expected_masks((0x00F0, 0x00F0))
    same_high = await _respond(env, model, 0x0F00, 0x0F00)
    assert same_high.result_masks[0] == same_high.result_masks[1]
    assert same_high.hit(0, 7) and not same_high.hit(0, 6)

    cross = await _respond(env, model, 0x00F0, 0x0F00)
    assert cross.hit(0, 6) and not cross.hit(0, 7)
    assert cross.hit(1, 7) and not cross.hit(1, 6)
    assert cross.result_masks == model.expected_masks((0x00F0, 0x0F00))

    await _finish(env, model, 2)


def _bit_pool_values():
    values = [0] * NUM_SLOTS
    for bit in range(16):
        values[bit] = 1 << bit
        values[16 + bit] = 1 << ((bit + 1) % 16)
    for slot in range(32, NUM_SLOTS):
        value = ((slot * 0x0137 + 0x0042) ^ (1 << (slot % 16))) & 0xFFFF
        if value in (0, 0xFFFF):
            value ^= 0x0055
        values[slot] = value
    return values


@pytest.mark.api
@pytest.mark.scenario("B-SINGLE-BIT-SWEEP")
async def test_api_byte_bit_sweep_and_value_reconstruction(env):
    """All 16 byte bits hit/miss on both ports and full 16-bit reconstruction."""
    model = SlotModel()
    await _init_pool(env, model, _bit_pool_values())
    assert model.slots[40].bit_count() >= 2

    for bit in range(16):
        bit_mask = 1 << bit
        snap = await _respond(env, model, bit_mask, bit_mask)
        assert snap.hit(0, bit) and snap.hit(1, bit)
        assert not snap.hit(0, 16 + bit) and not snap.hit(1, 16 + bit)
        assert snap.result_masks[0] == snap.result_masks[1]
        assert snap.result_masks == model.expected_masks((bit_mask, bit_mask))

    expected_value = model.slots[40]
    reconstructed = 0
    for bit in range(16):
        snap = await _respond(
            env, model, 1 << bit, 1 << ((bit + 5) % 16)
        )
        if snap.hit(0, 40):
            reconstructed |= 1 << bit
    assert reconstructed == expected_value

    multi_bit = await _respond(env, model, 0x00F0, 0x0F00)
    assert multi_bit.result_masks == model.expected_masks((0x00F0, 0x0F00))

    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("R-SAME-SLOT-CONSEC", "R-CONCURRENT-PORTS")
async def test_api_reuse_same_slot_and_concurrent_ports(env):
    """Consecutive same-slot overwrites, old-key expiry and cross-port order."""
    model = SlotModel()
    await _init_pool(env, model, _default_pool_values())

    slot = 18
    await _step(
        env, model, CycleInput.single_write(slot, 0x0000, query_masks=(0x0001, 0x0002))
    )
    await _step(env, model, CycleInput.idle(query_masks=(0x0001, 0x0002)))
    assert model.slots[slot] == 0

    a, b, c = 0x0001, 0x0002, 0x0004
    obs_a = await _step(
        env,
        model,
        CycleInput.single_write(slot, a, port=0, query_masks=(a, b)),
    )
    assert not obs_a.pre.hit(0, slot) and not obs_a.post.hit(0, slot)
    obs_b = await _step(
        env,
        model,
        CycleInput.single_write(slot, b, port=0, query_masks=(a, b)),
    )
    assert not obs_b.pre.hit(0, slot) and not obs_b.pre.hit(1, slot)
    assert obs_b.post.hit(0, slot) and not obs_b.post.hit(1, slot)
    obs_c = await _step(
        env,
        model,
        CycleInput.single_write(slot, c, port=0, query_masks=(b, c)),
    )
    assert not obs_c.pre.hit(0, slot) and not obs_c.pre.hit(1, slot)
    assert obs_c.post.hit(0, slot) and not obs_c.post.hit(1, slot)
    obs_c_visible = await _step(
        env, model, CycleInput.idle(query_masks=(c, a))
    )
    assert obs_c_visible.pre.hit(1, slot) is False
    assert obs_c_visible.post.hit(0, slot)
    assert not obs_c_visible.post.hit(1, slot)
    assert model.slots[slot] == c

    d, e = 0x0008, 0x0010
    other = 37
    old_other = model.slots[other]
    f = (~old_other) & 0xFFFF
    assert f not in (0, 0xFFFF)
    await _step(
        env,
        model,
        CycleInput.parallel_writes(
            [
                PortWrite.write(slot, d),
                PortWrite.disabled(63, 0xFFFF),
                PortWrite.disabled(63, 0xFFFF),
            ],
            query_masks=(d, e),
        ),
    )
    obs_cross = await _step(
        env,
        model,
        CycleInput.parallel_writes(
            [
                PortWrite.disabled(63, 0xFFFF),
                PortWrite.write(slot, e),
                PortWrite.write(other, f),
            ],
            query_masks=(d, e),
        ),
    )
    assert not obs_cross.pre.hit(0, slot) and not obs_cross.pre.hit(1, slot)
    assert obs_cross.post.hit(0, slot) and not obs_cross.post.hit(1, slot)
    obs_cross_visible = await _step(
        env, model, CycleInput.idle(query_masks=(e, d))
    )
    assert obs_cross_visible.pre.hit(1, slot)
    assert not obs_cross_visible.pre.hit(0, slot)
    assert obs_cross_visible.post.hit(0, slot)
    assert not obs_cross_visible.post.hit(1, slot)

    snap = await _respond(env, model, f, (~f) & 0xFFFF)
    assert snap.hit(0, other) and not snap.hit(1, other)
    assert model.slots[slot] == e and model.slots[other] == f

    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.scenario("R-CROSS-BANK")
async def test_api_reuse_cross_bank_interleaving(env):
    """Interleaved cross-bank writes and old-slot overwrites stay ordered."""
    model = SlotModel()
    await _init_pool(env, model, _default_pool_values())

    plan = [
        (0, 49),
        (7, 42),
        (14, 35),
        (21, 28),
        (0, 14),
        (49, 35),
        (7, 21),
        (42, 28),
    ]
    previous = None
    for slot0, slot1 in plan:
        old0 = model.slots[slot0]
        old1 = model.slots[slot1]
        new0 = (~old0) & 0xFFFF
        new1 = (~old1) & 0xFFFF
        assert new0 not in (0, 0xFFFF) and new1 not in (0, 0xFFFF)
        query_masks = (0, 0) if previous is None else (previous[1], previous[3])
        observation = await _step(
            env,
            model,
            CycleInput.parallel_writes(
                [
                    PortWrite.write(slot0, new0),
                    PortWrite.write(slot1, new1),
                    PortWrite.disabled(63, 0xFFFF),
                ],
                query_masks=query_masks,
            ),
        )
        if previous is not None:
            assert observation.post.hit(0, previous[0])
            assert observation.post.hit(1, previous[2])
        previous = (slot0, new0, slot1, new1)

    visible = await _step(
        env,
        model,
        CycleInput.idle(query_masks=(previous[1], previous[3])),
    )
    assert visible.post.hit(0, previous[0])
    assert visible.post.hit(1, previous[2])
    await _step(env, model, CycleInput.idle(query_masks=(FULL_MASK, 0xA5A5)))

    covered_slots = sorted({slot for pair in plan for slot in pair})
    assert covered_slots == [0, 7, 14, 21, 28, 35, 42, 49]
    banks = {slot // 7 for slot in covered_slots}
    assert banks == set(range(8))
    for slot in covered_slots:
        final = model.slots[slot]
        snap = await _respond(env, model, final, (~final) & 0xFFFF)
        assert snap.hit(0, slot)
        assert not snap.hit(1, slot)

    await _finish(env, model, 2)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("R-RANDOM")
async def test_api_constrained_random_history(env, requested_seed):
    """Requested-seed legal write/query history compared against the slot model."""
    model = SlotModel()
    await _init_pool(env, model, _default_pool_values())
    rng = random.Random(requested_seed)

    for _ in range(32):
        write_count = rng.randint(0, 3)
        enabled_slots = rng.sample(range(NUM_SLOTS), write_count)
        writes = []
        for port in range(NUM_WRITE_PORTS):
            if port < write_count:
                data = rng.randrange(0x10000)
                writes.append(PortWrite.write(enabled_slots[port], data))
            else:
                writes.append(
                    PortWrite.disabled(rng.randrange(64), rng.randrange(0x10000))
                )
        selection = rng.randrange(5)
        if selection == 0:
            query_masks = (0, 0)
        elif selection == 1:
            query_masks = (FULL_MASK, FULL_MASK)
        elif selection == 2:
            query_masks = (1 << rng.randrange(16), 1 << rng.randrange(16))
        else:
            query_masks = (rng.randrange(0x10000), rng.randrange(0x10000))
        await _step(
            env,
            model,
            CycleInput(writes=tuple(writes), query_masks=query_masks),
        )

    await _step(env, model, CycleInput.idle(query_masks=(FULL_MASK, 0xA5A5)))
    for slot in (14, 44):
        expected_value = model.slots[slot]
        reconstructed = 0
        for bit in range(16):
            snap = await _respond(env, model, 1 << bit, FULL_MASK)
            if snap.hit(0, slot):
                reconstructed |= 1 << bit
        assert reconstructed == expected_value

    await _finish(env, model, 2)
