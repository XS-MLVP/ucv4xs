"""Real-DUT basic transaction API functional tests for LqPAddrModule.

Every test drives the DUT only through the public `LqPAddrEnv` transaction
API (never by writing physical pins directly), is tagged `@pytest.mark.api`,
and links to an existing scenario ID from
`docs/spec/verification/LqPAddrModule.md`.

Expected answers come from two independent sources: the fixed contract answers
recorded in the verification spec and the independent 96-slot software model.
The DUT has no reset port, so unwritten slots stay masked out (CAM-INIT open)
and are never used as positive expected evidence.
"""

from __future__ import annotations

import pytest

from transactions import MaskSnapshot, ProtocolError, QueryKeys, WriteCycle


def _masked(masks: MaskSnapshot, written_mask: int) -> dict[str, int]:
    """Return the four port masks restricted to slots with known written state."""
    return {key: value & written_mask for key, value in masks.as_dict().items()}


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-SINGLE")
async def test_minimal_legal_transaction_phases_and_fixed_expected(env):
    keys = QueryKeys(viol0=0x1357, viol1=0x2468, viol2=0x0000, release2=0x1357)
    cycle = WriteCycle.single(0, 0, 0x1357)

    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }
    assert env.accepted_writes == 0
    assert env.model.written_bitmask() == 0

    # Phase 1: issue query keys only; no acceptance or response obligation.
    env.drive_query_keys(keys)
    assert env.pending_obligations()["pending_comb"] == 0

    # First contract response before any accepted write: written_mask is empty,
    # so only the independent empty expected is compared (unwritten masked).
    pre = await env.sample()
    assert pre.keys == keys
    assert env.model.written_bitmask() == 0
    assert _masked(pre.masks, env.model.written_bitmask()) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }

    # Phase 1/2 separation: staging does not accept or update the model.
    env.stage_write(cycle)
    assert env.pending_obligations()["staged_write"] is True
    assert env.accepted_writes == 0
    assert env.model.slot_value(0) is None

    # Phase 2: the write is accepted at exactly one rising clock edge and the
    # write monitor proves the sampled inputs match the staged cycle.
    accepted = await env.accept_write()
    assert accepted.cycle == cycle
    assert accepted.keys == keys
    assert env.accepted_writes == 1
    assert env.model.slot_value(0) == 0x1357
    assert env.model.written_bitmask() == 1 << 0

    # Phase 3: first response after acceptance sees the new key on the very
    # first sample (no extra wait cycle); fixed independent expected below.
    post = await env.sample()
    assert post.keys == keys
    written = env.model.written_bitmask()
    assert written == 1 << 0
    assert _masked(post.masks, written) == {
        "viol0": 1 << 0,
        "viol1": 0,
        "viol2": 0,
        "release2": 1 << 0,
    }

    # Phase 4: bounded finish settles all obligations without extra traffic.
    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 1
    assert report["mask_checks"] >= 2
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-SINGLE")
@pytest.mark.parametrize(
    "port,slot,neighbor_port,neighbor_slot",
    [
        (0, 0, 1, 1),
        (1, 11, 2, 12),
        (2, 95, 0, 94),
    ],
)
async def test_single_write_routes_target_slot_only(
    env, port, slot, neighbor_port, neighbor_slot
):
    old_key = 0x1A2B
    new_key = 0x3C4D
    neighbor_key = 0x5E6F

    await env.set_query_keys(QueryKeys.uniform(old_key))

    # Establish a deterministic pre-state: old key on the target slot and a
    # distinguishable key on the adjacent slot.
    await env.write_cycle(WriteCycle.single((port + 1) % 3, slot, old_key))
    await env.write_cycle(WriteCycle.single(neighbor_port, neighbor_slot, neighbor_key))

    await env.set_query_keys(
        QueryKeys(viol0=old_key, viol1=new_key, viol2=neighbor_key, release2=old_key)
    )

    # Overwrite the target slot with the new key through the selected port.
    post = await env.write_cycle(WriteCycle.single(port, slot, new_key))
    written = env.model.written_bitmask()
    assert written == (1 << slot) | (1 << neighbor_slot)
    assert env.model.slot_value(slot) == new_key
    assert env.model.slot_value(neighbor_slot) == neighbor_key
    assert _masked(post.masks, written) == {
        "viol0": 0,
        "viol1": 1 << slot,
        "viol2": 1 << neighbor_slot,
        "release2": 0,
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 3
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-TIMING-EDGE")
async def test_write_visible_after_accepting_edge_with_pre_post_snapshots(env):
    slot = 23
    old_key = 0x1111
    new_key = 0x2222

    await env.set_query_keys(QueryKeys.uniform(old_key))
    await env.write_cycle(WriteCycle.single(1, slot, old_key))

    await env.set_query_keys(
        QueryKeys(viol0=old_key, viol1=new_key, viol2=0x3333, release2=old_key)
    )
    pre, post = await env.write_cycle_with_edge_samples(
        WriteCycle.single(0, slot, new_key)
    )
    written = env.model.written_bitmask()
    assert written == 1 << slot

    # W- (before the accepting edge): old key still matches, new key does not.
    assert _masked(pre.masks, written) == {
        "viol0": 1 << slot,
        "viol1": 0,
        "viol2": 0,
        "release2": 1 << slot,
    }
    # W+ (first window after the edge): new key visible immediately, old gone.
    assert _masked(post.masks, written) == {
        "viol0": 0,
        "viol1": 1 << slot,
        "viol2": 0,
        "release2": 0,
    }
    # Next window keeps the new value; no extra-cycle delay or residue.
    hold = await env.idle_cycle()
    assert _masked(hold.masks, written) == {
        "viol0": 0,
        "viol1": 1 << slot,
        "viol2": 0,
        "release2": 0,
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 3
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-HOLD-IDLE")
async def test_idle_cycles_hold_state_and_query_results(env):
    await env.set_query_keys(QueryKeys.uniform(0x4444))
    await env.write_cycle(WriteCycle.single(0, 0, 0x4444))
    await env.set_query_keys(
        QueryKeys(viol0=0x4444, viol1=0x5555, viol2=0x0000, release2=0x4444)
    )

    first = await env.idle_cycle()
    second = await env.idle_cycle()
    written = env.model.written_bitmask()
    assert written == 1 << 0
    for snap in (first, second):
        assert _masked(snap.masks, written) == {
            "viol0": 1 << 0,
            "viol1": 0,
            "viol2": 0,
            "release2": 1 << 0,
        }
    assert _masked(first.masks, written) == _masked(second.masks, written)

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 3
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-HOLD-DISABLED-POISON")
async def test_disabled_write_ports_do_not_modify_storage(env):
    await env.set_query_keys(QueryKeys.uniform(0xAAAA))
    await env.write_cycle(WriteCycle.single(0, 0, 0xAAAA))
    await env.write_cycle(WriteCycle.single(2, 7, 0xCCCC))

    await env.set_query_keys(
        QueryKeys(viol0=0xAAAA, viol1=0xBBBB, viol2=0xCCCC, release2=0xDDDD)
    )
    # Ports 0 and 2 are disabled and poisoned with changing legal addr/data;
    # only port 1's enabled write to slot 12 may take effect.
    first = await env.write_cycle(
        WriteCycle.from_rows([(0, 5, 0xBBBB), (12, 0xDDDD), (0, 14, 0xBBBB)])
    )
    written = env.model.written_bitmask()
    assert written == (1 << 0) | (1 << 7) | (1 << 12)
    assert _masked(first.masks, written) == {
        "viol0": 1 << 0,
        "viol1": 0,
        "viol2": 1 << 7,
        "release2": 1 << 12,
    }

    await env.set_query_keys(
        QueryKeys(viol0=0xDDDD, viol1=0xEEEE, viol2=0xAAAA, release2=0xFFFF)
    )
    # Port 0 is disabled with poison data 0xFFFF aimed at slot 12; port 1 is
    # disabled with another poison; port 2 legitimately overwrites slot 12.
    second = await env.write_cycle(
        WriteCycle.from_rows([(0, 12, 0xFFFF), (0, 0, 0xBBBB), (12, 0xEEEE)])
    )
    assert env.model.slot_value(12) == 0xEEEE
    assert _masked(second.masks, written) == {
        "viol0": 0,
        "viol1": 1 << 12,
        "viol2": 1 << 0,
        "release2": 0,
    }

    # Final query confirms no residue from any poisoned disabled port.
    final = await env.set_query_keys(
        QueryKeys(viol0=0xAAAA, viol1=0xCCCC, viol2=0xEEEE, release2=0xFFFF)
    )
    assert _masked(final.masks, written) == {
        "viol0": 1 << 0,
        "viol1": 1 << 7,
        "viol2": 1 << 12,
        "release2": 0,
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 4
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-HOLD-DISABLED-POISON")
async def test_all_disabled_poison_cycle_with_multi_hit_query_holds_state(env):
    shared_key = 0x55AA
    single_key = 0x1111
    miss_key = 0x9999

    await env.set_query_keys(QueryKeys.uniform(0))
    await env.write_cycle(
        WriteCycle.from_rows([(0, shared_key), (12, shared_key), (1, single_key)])
    )
    written = env.model.written_bitmask()
    assert written == (1 << 0) | (1 << 12) | (1 << 1)

    await env.set_query_keys(
        QueryKeys(viol0=shared_key, viol1=single_key, viol2=miss_key, release2=shared_key)
    )
    expected = {
        "viol0": (1 << 0) | (1 << 12),
        "viol1": 1 << 1,
        "viol2": 0,
        "release2": (1 << 0) | (1 << 12),
    }

    # Idle cycle (all ports disabled, idle payload) with a multi-slot hit key.
    idle = await env.idle_cycle()
    assert _masked(idle.masks, written) == expected

    # All three write ports disabled, each carrying a changing legal poison
    # payload (non-zero addr/data). None of the slots may change.
    poison_cycle = WriteCycle.from_rows(
        [(0, 5, 0xBBBB), (0, 12, 0xCCCC), (0, 20, 0xDDDD)]
    )
    poisoned = await env.write_cycle(poison_cycle)
    assert env.model.written_count() == 3
    assert env.model.slot_value(0) == shared_key
    assert env.model.slot_value(12) == shared_key
    assert env.model.slot_value(1) == single_key
    assert _masked(poisoned.masks, written) == expected

    # Explicitly query every poison payload: none may hit any written slot.
    final = await env.set_query_keys(
        QueryKeys(viol0=0xBBBB, viol1=0xCCCC, viol2=0xDDDD, release2=shared_key)
    )
    assert _masked(final.masks, written) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": (1 << 0) | (1 << 12),
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 3
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]


@pytest.mark.api
@pytest.mark.scenario("S-MATCH-VIOL")
async def test_violation_ports_full_16bit_equality_masks(env):
    await env.set_query_keys(QueryKeys.uniform(0))
    await env.write_cycle(
        WriteCycle.from_rows([(0, 0x1001), (5, 0x1001), (48, 0x2002)])
    )
    await env.write_cycle(WriteCycle.single(1, 95, 0x3003))
    written = env.model.written_bitmask()
    assert written == (1 << 0) | (1 << 5) | (1 << 48) | (1 << 95)

    # Miss, single hit, multi-slot same key and cross-bank key across the
    # three releaseViolationM ports in one stable combinational window.
    await env.set_query_keys(
        QueryKeys(viol0=0x9999, viol1=0x2002, viol2=0x1001, release2=0x3003)
    )
    snap = await env.sample()
    assert _masked(snap.masks, written) == {
        "viol0": 0,
        "viol1": 1 << 48,
        "viol2": (1 << 0) | (1 << 5),
        "release2": 1 << 95,
    }

    await env.set_query_keys(
        QueryKeys(viol0=0x3003, viol1=0x1001, viol2=0x2002, release2=0x9999)
    )
    snap = await env.sample()
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 95,
        "viol1": (1 << 0) | (1 << 5),
        "viol2": 1 << 48,
        "release2": 0,
    }

    # Single-bit differences must not match on any violation port.
    await env.set_query_keys(
        QueryKeys(viol0=0x1000, viol1=0x1003, viol2=0x2003, release2=0x1001)
    )
    snap = await env.sample()
    assert _masked(snap.masks, written) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": (1 << 0) | (1 << 5),
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 2
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-MATCH-RELEASE")
async def test_release_port2_full_equality_and_no_cross_port_mapping(env):
    await env.set_query_keys(QueryKeys.uniform(0))
    await env.write_cycle(
        WriteCycle.from_rows([(0, 0x0F0F), (11, 0x0F0F), (48, 0xF0F0)])
    )
    await env.write_cycle(WriteCycle.single(2, 95, 0xAAAA))
    written = env.model.written_bitmask()
    assert written == (1 << 0) | (1 << 11) | (1 << 48) | (1 << 95)

    # release2 query with a multi-slot key while the other ports use distinct
    # keys, so cross-port key reuse would be visible.
    await env.set_query_keys(
        QueryKeys(viol0=0xF0F0, viol1=0xAAAA, viol2=0x1234, release2=0x0F0F)
    )
    snap = await env.sample()
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 48,
        "viol1": 1 << 95,
        "viol2": 0,
        "release2": (1 << 0) | (1 << 11),
    }

    await env.set_query_keys(
        QueryKeys(viol0=0x0F0F, viol1=0x0F0F, viol2=0x0F0F, release2=0xF0F0)
    )
    snap = await env.sample()
    assert _masked(snap.masks, written) == {
        "viol0": (1 << 0) | (1 << 11),
        "viol1": (1 << 0) | (1 << 11),
        "viol2": (1 << 0) | (1 << 11),
        "release2": 1 << 48,
    }

    # Single-bit difference on release2 must miss.
    await env.set_query_keys(
        QueryKeys(viol0=0x0F0F, viol1=0x0F0F, viol2=0x0F0F, release2=0xF0F1)
    )
    snap = await env.sample()
    assert _masked(snap.masks, written)["release2"] == 0

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 2
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-MATCH-KEY-BOUNDARY")
async def test_key_boundary_requires_full_16bit_equality(env):
    await env.set_query_keys(QueryKeys.uniform(0))
    await env.write_cycle(
        WriteCycle.from_rows([(0, 0x0000), (1, 0xFFFF), (2, 0x00FF)])
    )
    await env.write_cycle(WriteCycle.single(0, 3, 0x8000))
    written = env.model.written_bitmask()
    assert written == (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3)

    await env.set_query_keys(
        QueryKeys(viol0=0x0000, viol1=0xFFFF, viol2=0x00FF, release2=0x8000)
    )
    snap = await env.sample()
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 0,
        "viol1": 1 << 1,
        "viol2": 1 << 2,
        "release2": 1 << 3,
    }

    # Single-bit differences at bit15/bit0 and partial-byte keys must miss.
    await env.set_query_keys(
        QueryKeys(viol0=0x8000, viol1=0xFFFE, viol2=0x0080, release2=0xFF00)
    )
    snap = await env.sample()
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 3,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 2
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-PORTS-INDEP")
async def test_four_query_ports_are_independent_in_same_window(env):
    await env.set_query_keys(QueryKeys.uniform(0))
    await env.write_cycle(
        WriteCycle.from_rows([(0, 0x1111), (1, 0x2222), (2, 0x1111)])
    )
    await env.write_cycle(
        WriteCycle.from_rows([(48, 0x3333), (95, 0x4444), None])
    )
    written = env.model.written_bitmask()
    assert written == (1 << 0) | (1 << 1) | (1 << 2) | (1 << 48) | (1 << 95)

    expected = {
        "viol0": (1 << 0) | (1 << 2),
        "viol1": 1 << 1,
        "viol2": 1 << 48,
        "release2": 1 << 95,
    }
    assert len(set(expected.values())) == 4
    snap = await env.set_query_keys(
        QueryKeys(viol0=0x1111, viol1=0x2222, viol2=0x3333, release2=0x4444)
    )
    assert _masked(snap.masks, written) == expected

    # Rotate the keys across the same four ports: no port may reuse another
    # port's key or output.
    snap2 = await env.set_query_keys(
        QueryKeys(viol0=0x4444, viol1=0x3333, viol2=0x2222, release2=0x1111)
    )
    assert _masked(snap2.masks, written) == {
        "viol0": 1 << 95,
        "viol1": 1 << 48,
        "viol2": 1 << 1,
        "release2": (1 << 0) | (1 << 2),
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 2
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-REUSE-SAME-SLOT")
async def test_adjacent_cycle_same_slot_overwrite_has_no_stale_key(env):
    slot = 12
    old_key = 0x5A5A
    new_key = 0xA5A5

    await env.set_query_keys(QueryKeys.uniform(old_key))
    await env.write_cycle(WriteCycle.single(0, slot, old_key))

    await env.set_query_keys(
        QueryKeys(viol0=old_key, viol1=new_key, viol2=0x0000, release2=old_key)
    )
    first = await env.sample()
    written = env.model.written_bitmask()
    assert written == 1 << slot
    assert _masked(first.masks, written) == {
        "viol0": 1 << slot,
        "viol1": 0,
        "viol2": 0,
        "release2": 1 << slot,
    }

    # Adjacent rising edge rewrites the same slot through a different port.
    second = await env.write_cycle(WriteCycle.single(2, slot, new_key))
    assert env.model.slot_value(slot) == new_key
    assert _masked(second.masks, written) == {
        "viol0": 0,
        "viol1": 1 << slot,
        "viol2": 0,
        "release2": 0,
    }

    hold = await env.idle_cycle()
    assert _masked(hold.masks, written) == {
        "viol0": 0,
        "viol1": 1 << slot,
        "viol2": 0,
        "release2": 0,
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 3
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-INIT-PREAMBLE")
async def test_init_preamble_masks_unwritten_slots_and_establishes_state(env):
    # No reset port: empty idle cycles before any write must not create false
    # comparisons on unwritten slots (written_mask stays 0).
    await env.set_query_keys(QueryKeys.uniform(0x1234))
    idle1 = await env.idle_cycle()
    idle2 = await env.idle_cycle()
    assert env.model.written_bitmask() == 0
    for snap in (idle1, idle2):
        assert _masked(snap.masks, 0) == {
            "viol0": 0,
            "viol1": 0,
            "viol2": 0,
            "release2": 0,
        }

    # Establish a deterministic preamble on the participating slots only.
    await env.write_cycle(
        WriteCycle.from_rows([(0, 0x1234), (95, 0x1234), None])
    )
    written = env.model.written_bitmask()
    assert written == (1 << 0) | (1 << 95)
    snap = await env.sample()
    assert _masked(snap.masks, written) == {
        "viol0": (1 << 0) | (1 << 95),
        "viol1": (1 << 0) | (1 << 95),
        "viol2": (1 << 0) | (1 << 95),
        "release2": (1 << 0) | (1 << 95),
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 3
    assert report["checker_failed"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-SINGLE")
async def test_finish_requires_acceptance_and_quiesce_leaves_no_side_effect(env):
    keys = QueryKeys(viol0=0x7777, viol1=0x8888, viol2=0x9999, release2=0x7777)
    env.drive_query_keys(keys)
    env.stage_write(WriteCycle.single(0, 3, 0x7777))
    assert env.pending_obligations()["staged_write"] is True
    assert env.model.slot_value(3) is None

    # Bounded finish must report the unaccepted request, not inject it.
    with pytest.raises(ProtocolError, match="staged but was never accepted"):
        await env.finish(timeout_cycles=4, observe_cycles=0)
    assert env.accepted_writes == 0
    assert env.model.slot_value(3) is None
    assert env.model.written_bitmask() == 0

    env.quiesce_write()
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }

    # Quiescing dropped the request; a subsequent sample still sees the empty
    # written mask and finish is bounded with zero accepted writes.
    pre = await env.sample()
    assert pre.keys == keys
    assert _masked(pre.masks, env.model.written_bitmask()) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }
    report = await env.finish(timeout_cycles=4, observe_cycles=1)
    assert report["accepted_writes"] == 0
    assert report["checker_failed"] == 0
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }
