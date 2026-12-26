"""Real-DUT scenario tests for LqPAddrModule batch scenarios.

This module implements the four active scenarios that were left as failing
placeholders in the stage-13 template registry:

- S-WRITE-PARALLEL       -> test_parallel_writes_same_and_cross_bank_no_crosstalk
- S-WRITE-SLOT-SWEEP     -> test_all_96_slots_unique_key_sweep_port_rotation
- S-REUSE-CROSS-BANK    -> test_cross_bank_interleaved_overwrite_sequence_per_cycle_model
- S-DOMAIN-LEGAL-BOUNDS -> test_legal_boundary_addresses_and_distinct_multiport_writes

Each test drives the DUT only through the public `LqPAddrEnv` transaction API
(never by writing physical pins directly), links to a real scenario ID from
`docs/spec/verification/LqPAddrModule.md` via `@pytest.mark.scenario(...)`,
and checks every observation against the independent 96-slot software model and
explicit contract-derived expected masks.  The DUT has no reset port, so
unwritten slots stay masked out (CAM-INIT open).  The remaining active
scenarios stay implemented in `test_api_functional.py`.
"""

from __future__ import annotations

import pytest

from transactions import FULL_MASK, NUM_SLOTS, MaskSnapshot, QueryKeys, WriteCycle


def _masked(masks: MaskSnapshot, written_mask: int) -> dict[str, int]:
    """Return the four port masks restricted to slots with known written state."""
    return {key: value & written_mask for key, value in masks.as_dict().items()}


@pytest.mark.scenario("S-WRITE-PARALLEL")
async def test_parallel_writes_same_and_cross_bank_no_crosstalk(env):
    """Same-edge 2/3-port writes cover same-bank and cross-bank slots.

    Legal stimulus: establish old keys on slots 0/11/12/23/48/95, then in one
    edge overwrite same-bank slots (0,11), then (12,23), then cross-bank slots
    (0,48,95), always with distinct enabled addresses in 0..95 and a disabled
    port carrying a legal poison payload.  Expected masks come from the
    independent 96-slot model and explicit contract answers; completion checks
    all written keys, expired old keys, disabled-port poison and neighbour
    holds before bounded finish().
    """
    old_keys = {
        0: 0x1000,
        11: 0x1100,
        12: 0x1200,
        23: 0x2300,
        48: 0x4800,
        95: 0x9500,
    }
    await env.set_query_keys(QueryKeys.uniform(0))
    await env.write_cycle(
        WriteCycle.from_rows([(0, 0x1000), (11, 0x1100), (12, 0x1200)])
    )
    await env.write_cycle(
        WriteCycle.from_rows([(23, 0x2300), (48, 0x4800), (95, 0x9500)])
    )
    written = env.model.written_bitmask()
    assert written == sum(1 << slot for slot in old_keys)
    for slot, key in old_keys.items():
        assert env.model.slot_value(slot) == key

    # Same-bank parallel write: slots 0 and 11 (bank 0); port 2 disabled with
    # a poisoned legal payload aimed at slot 12.
    poison1 = 0xBA01
    await env.set_query_keys(
        QueryKeys(viol0=0xA001, viol1=0xA011, viol2=poison1, release2=0x1200)
    )
    snap = await env.write_cycle(
        WriteCycle.from_rows([(0, 0xA001), (11, 0xA011), (0, 12, poison1)])
    )
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 0,
        "viol1": 1 << 11,
        "viol2": 0,
        "release2": 1 << 12,
    }
    assert env.model.slot_value(0) == 0xA001
    assert env.model.slot_value(11) == 0xA011
    assert env.model.slot_value(12) == 0x1200

    # Same-bank parallel write: slots 12 and 23 (bank 1); port 0 disabled.
    poison2 = 0xBA02
    await env.set_query_keys(
        QueryKeys(viol0=0xB012, viol1=0xB023, viol2=poison2, release2=0x4800)
    )
    snap = await env.write_cycle(
        WriteCycle.from_rows([(0, 12, poison2), (12, 0xB012), (23, 0xB023)])
    )
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 12,
        "viol1": 1 << 23,
        "viol2": 0,
        "release2": 1 << 48,
    }
    # Overwritten old keys of slots 12 and 23 are gone; earlier writes hold.
    snap = await env.set_query_keys(
        QueryKeys(viol0=0x1200, viol1=0x2300, viol2=0xA001, release2=0xA011)
    )
    assert _masked(snap.masks, written) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 1 << 0,
        "release2": 1 << 11,
    }

    # Cross-bank 3-port write: slots 0, 48 and 95 (three different banks).
    await env.set_query_keys(
        QueryKeys(viol0=0xC000, viol1=0xC048, viol2=0xC095, release2=0xA011)
    )
    snap = await env.write_cycle(
        WriteCycle.from_rows([(0, 0xC000), (48, 0xC048), (95, 0xC095)])
    )
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 0,
        "viol1": 1 << 48,
        "viol2": 1 << 95,
        "release2": 1 << 11,
    }
    for slot, key in ((0, 0xC000), (48, 0xC048), (95, 0xC095)):
        assert env.model.slot_value(slot) == key

    # Previous keys for slots 0/48/95 expired; untouched slots 12/23 hold.
    snap = await env.set_query_keys(
        QueryKeys(viol0=0xA001, viol1=0x4800, viol2=0x9500, release2=0xB012)
    )
    assert _masked(snap.masks, written) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": 1 << 12,
    }
    snap = await env.set_query_keys(
        QueryKeys(viol0=0xB023, viol1=0xC000, viol2=0xC048, release2=0xC095)
    )
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 23,
        "viol1": 1 << 0,
        "viol2": 1 << 48,
        "release2": 1 << 95,
    }
    final = await env.set_query_keys(
        QueryKeys(viol0=0xC000, viol1=0xA011, viol2=0xB012, release2=0xB023)
    )
    assert _masked(final.masks, written) == {
        "viol0": 1 << 0,
        "viol1": 1 << 11,
        "viol2": 1 << 12,
        "release2": 1 << 23,
    }
    final2 = await env.set_query_keys(
        QueryKeys(viol0=0xC048, viol1=0xC095, viol2=poison1, release2=poison2)
    )
    assert _masked(final2.masks, written) == {
        "viol0": 1 << 48,
        "viol1": 1 << 95,
        "viol2": 0,
        "release2": 0,
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 5
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }


@pytest.mark.scenario("S-WRITE-SLOT-SWEEP")
async def test_all_96_slots_unique_key_sweep_port_rotation(env):
    """Write all 96 slots once with unique keys and port k = s mod 3.

    Starts from the S-INIT-PREAMBLE legal preamble (empty idle cycles because
    there is no reset port), writes one unique distinguishable 16-bit key per
    slot, then verifies every key against the full 96-bit masks in bounded
    four-key windows.  This detects missed writes, address-slice/bank
    misrouting and port-rotation omissions without a 96 x 2^16 exhaustion.
    """
    keys_by_slot = {
        slot: ((slot << 8) | ((slot * 7 + 1) & 0xFF)) & 0xFFFF
        for slot in range(NUM_SLOTS)
    }
    assert len(set(keys_by_slot.values())) == NUM_SLOTS
    assert 0 not in keys_by_slot.values()

    await env.set_query_keys(QueryKeys.uniform(0))
    for _ in range(2):
        snap = await env.idle_cycle()
        assert env.model.written_bitmask() == 0
        assert _masked(snap.masks, 0) == {
            "viol0": 0,
            "viol1": 0,
            "viol2": 0,
            "release2": 0,
        }

    for slot in range(NUM_SLOTS):
        await env.write_cycle(
            WriteCycle.single(slot % 3, slot, keys_by_slot[slot])
        )

    written = env.model.written_bitmask()
    assert written == FULL_MASK
    assert env.model.written_count() == NUM_SLOTS
    for slot, key in keys_by_slot.items():
        assert env.model.slot_value(slot) == key

    # Check every slot-key identity in four-key stable windows (24 windows).
    verified = 0
    for base in range(0, NUM_SLOTS, 4):
        slots = list(range(base, base + 4))
        keys = QueryKeys(
            viol0=keys_by_slot[slots[0]],
            viol1=keys_by_slot[slots[1]],
            viol2=keys_by_slot[slots[2]],
            release2=keys_by_slot[slots[3]],
        )
        snap = await env.set_query_keys(keys)
        assert _masked(snap.masks, written) == {
            "viol0": 1 << slots[0],
            "viol1": 1 << slots[1],
            "viol2": 1 << slots[2],
            "release2": 1 << slots[3],
        }
        verified += len(slots)
    assert verified == NUM_SLOTS

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 2 + NUM_SLOTS
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]


@pytest.mark.scenario("S-REUSE-CROSS-BANK")
async def test_cross_bank_interleaved_overwrite_sequence_per_cycle_model(env):
    """Multi-cycle cross-bank interleaved rewrites with concurrent writes.

    The sequence rewrites slots across banks (0, 12, 24, 36, 48, 60, 72, 95),
    mixes 1/2/3-port cycles with distinct legal addresses, and includes
    adjacent-cycle same-slot overwrites.  Each cycle compares its post-edge
    masks against the independent per-edge model with explicit answers for old
    and new keys; the final windows verify final keys, expiry of stale keys and
    unaffected-slot hold.
    """
    await env.set_query_keys(QueryKeys.uniform(0))
    await env.write_cycle(
        WriteCycle.from_rows([(0, 0x1000), (48, 0x3000), (95, 0x7000)])
    )
    await env.write_cycle(
        WriteCycle.from_rows([(12, 0x2000), (36, 0x4000), (60, 0x5000)])
    )
    await env.write_cycle(
        WriteCycle.from_rows([(24, 0x2400), (72, 0x6000), (0, 0, 0xBAD0)])
    )
    written = env.model.written_bitmask()
    assert written == sum(
        1 << slot for slot in (0, 12, 24, 36, 48, 60, 72, 95)
    )

    async def step(cycle, keys, expected):
        await env.set_query_keys(keys)
        snap = await env.write_cycle(cycle)
        assert _masked(snap.masks, written) == expected
        return snap

    # C1: single-port rewrite of slot 0.
    await step(
        WriteCycle.single(0, 0, 0x1001),
        QueryKeys(viol0=0x1000, viol1=0x1001, viol2=0x3000, release2=0x5000),
        {"viol0": 0, "viol1": 1 << 0, "viol2": 1 << 48, "release2": 1 << 60},
    )
    # C2: two-port cross-bank rewrite (slots 48 and 0); port 1 disabled poison.
    await step(
        WriteCycle.from_rows([(48, 0x3002), (0, 60, 0xBAD1), (0, 0x1002)]),
        QueryKeys(viol0=0x1001, viol1=0x1002, viol2=0x3000, release2=0x3002),
        {"viol0": 0, "viol1": 1 << 0, "viol2": 0, "release2": 1 << 48},
    )
    # C3: three-port cross-bank rewrite (slots 95, 0, 48).
    await step(
        WriteCycle.from_rows([(95, 0x7003), (0, 0x1003), (48, 0x3003)]),
        QueryKeys(viol0=0x1002, viol1=0x1003, viol2=0x3002, release2=0x7003),
        {"viol0": 0, "viol1": 1 << 0, "viol2": 0, "release2": 1 << 95},
    )
    snap = await env.set_query_keys(
        QueryKeys(viol0=0x3003, viol1=0x7000, viol2=0x1000, release2=0xBAD0)
    )
    assert _masked(snap.masks, written) == {
        "viol0": 1 << 48,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }
    # C4: same-bank adjacent rewrite (slots 12 and 36); port 2 disabled poison.
    await step(
        WriteCycle.from_rows([(12, 0x2012), (36, 0x4036), (0, 0, 0xF0F0)]),
        QueryKeys(viol0=0x2000, viol1=0x2012, viol2=0x4000, release2=0x4036),
        {"viol0": 0, "viol1": 1 << 12, "viol2": 0, "release2": 1 << 36},
    )
    # C5: adjacent single-port overwrite of slot 95.
    await step(
        WriteCycle.single(2, 95, 0x7004),
        QueryKeys(viol0=0x7003, viol1=0x7004, viol2=0x5000, release2=0x1003),
        {"viol0": 0, "viol1": 1 << 95, "viol2": 1 << 60, "release2": 1 << 0},
    )
    # C6: three-port rewrite of slots 0, 12 and 95.
    await step(
        WriteCycle.from_rows([(0, 0x1004), (12, 0x2013), (95, 0x7005)]),
        QueryKeys(viol0=0x1003, viol1=0x1004, viol2=0x2012, release2=0x2013),
        {"viol0": 0, "viol1": 1 << 0, "viol2": 0, "release2": 1 << 12},
    )
    snap = await env.set_query_keys(
        QueryKeys(viol0=0x7004, viol1=0x7005, viol2=0x5000, release2=0x6000)
    )
    assert _masked(snap.masks, written) == {
        "viol0": 0,
        "viol1": 1 << 95,
        "viol2": 1 << 60,
        "release2": 1 << 72,
    }
    # C7: two-port rewrite of slots 48 and 36; port 2 disabled poison.
    await step(
        WriteCycle.from_rows([(48, 0x3004), (36, 0x4037), (0, 0, 0xF0F1)]),
        QueryKeys(viol0=0x3003, viol1=0x3004, viol2=0x4036, release2=0x4037),
        {"viol0": 0, "viol1": 1 << 48, "viol2": 0, "release2": 1 << 36},
    )
    # C8: three-port rewrite of slots 0, 24 and 95.
    await step(
        WriteCycle.from_rows([(0, 0x1005), (24, 0x2401), (95, 0x7006)]),
        QueryKeys(viol0=0x1004, viol1=0x1005, viol2=0x2400, release2=0x2401),
        {"viol0": 0, "viol1": 1 << 0, "viol2": 0, "release2": 1 << 24},
    )
    snap = await env.set_query_keys(
        QueryKeys(viol0=0x7005, viol1=0x7006, viol2=0x2401, release2=0x1004)
    )
    assert _masked(snap.masks, written) == {
        "viol0": 0,
        "viol1": 1 << 95,
        "viol2": 1 << 24,
        "release2": 0,
    }
    # C9: adjacent-cycle same-slot overwrite of slot 95.
    await step(
        WriteCycle.single(2, 95, 0x7007),
        QueryKeys(viol0=0x7006, viol1=0x7007, viol2=0x7000, release2=0x3004),
        {"viol0": 0, "viol1": 1 << 95, "viol2": 0, "release2": 1 << 48},
    )

    # Final full-state comparison of all eight slots.
    final1 = await env.set_query_keys(
        QueryKeys(viol0=0x1005, viol1=0x2013, viol2=0x2401, release2=0x4037)
    )
    assert _masked(final1.masks, written) == {
        "viol0": 1 << 0,
        "viol1": 1 << 12,
        "viol2": 1 << 24,
        "release2": 1 << 36,
    }
    final2 = await env.set_query_keys(
        QueryKeys(viol0=0x3004, viol1=0x5000, viol2=0x6000, release2=0x7007)
    )
    assert _masked(final2.masks, written) == {
        "viol0": 1 << 48,
        "viol1": 1 << 60,
        "viol2": 1 << 72,
        "release2": 1 << 95,
    }
    # Stale/immediate-previous/poison keys must all miss.
    stale1 = await env.set_query_keys(
        QueryKeys(viol0=0x1004, viol1=0x2012, viol2=0x2400, release2=0x4036)
    )
    assert _masked(stale1.masks, written) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }
    stale2 = await env.set_query_keys(
        QueryKeys(viol0=0x3003, viol1=0x7006, viol2=0x7000, release2=0xF0F0)
    )
    assert _masked(stale2.masks, written) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }
    stale3 = await env.set_query_keys(
        QueryKeys(viol0=0xBAD0, viol1=0xBAD1, viol2=0x1000, release2=0x2000)
    )
    assert _masked(stale3.masks, written) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 12
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]


@pytest.mark.scenario("S-DOMAIN-LEGAL-BOUNDS")
async def test_legal_boundary_addresses_and_distinct_multiport_writes(env):
    """All legal boundary slots 0/95 and bank edges are accepted and routed.

    Only legal upstream allocation results are driven: addresses in 0..95
    including 0, 95 and all 12-entry bank edges, distinct addresses among
    same-cycle enabled ports (1/2/3-port cycles), and legal poisoned payloads
    on disabled ports.  No out-of-domain address (96..127) and no same-cycle
    duplicate enabled address is injected.  Every boundary write is checked
    against the model and explicit masks, followed by full final windows.
    """
    await env.set_query_keys(QueryKeys.uniform(0))
    # Deterministic neighbour/old keys on interior slots; second cycle carries
    # a disabled-port poison payload.
    await env.write_cycle(
        WriteCycle.from_rows([(1, 0x0A01), (10, 0x0A10), (13, 0x0A13)])
    )
    await env.write_cycle(
        WriteCycle.from_rows([(0, 11, 0xBAD1), (94, 0x0A94), (2, 0x0A02)])
    )

    async def step(cycle, keys, expected):
        await env.set_query_keys(keys)
        snap = await env.write_cycle(cycle)
        written = env.model.written_bitmask()
        assert _masked(snap.masks, written) == expected
        return snap

    # B1-B4: three-port cycles over the 12-entry bank boundary addresses.
    await step(
        WriteCycle.from_rows([(0, 0xD000), (11, 0xD011), (12, 0xD012)]),
        QueryKeys(viol0=0xD000, viol1=0xD011, viol2=0xD012, release2=0x0A01),
        {
            "viol0": 1 << 0,
            "viol1": 1 << 11,
            "viol2": 1 << 12,
            "release2": 1 << 1,
        },
    )
    await step(
        WriteCycle.from_rows([(23, 0xD023), (24, 0xD024), (35, 0xD035)]),
        QueryKeys(viol0=0xD023, viol1=0xD024, viol2=0xD035, release2=0x0A02),
        {
            "viol0": 1 << 23,
            "viol1": 1 << 24,
            "viol2": 1 << 35,
            "release2": 1 << 2,
        },
    )
    await step(
        WriteCycle.from_rows([(36, 0xD036), (47, 0xD047), (48, 0xD048)]),
        QueryKeys(viol0=0xD036, viol1=0xD047, viol2=0xD048, release2=0x0A10),
        {
            "viol0": 1 << 36,
            "viol1": 1 << 47,
            "viol2": 1 << 48,
            "release2": 1 << 10,
        },
    )
    await step(
        WriteCycle.from_rows([(59, 0xD059), (60, 0xD060), (71, 0xD071)]),
        QueryKeys(viol0=0xD059, viol1=0xD060, viol2=0xD071, release2=0x0A13),
        {
            "viol0": 1 << 59,
            "viol1": 1 << 60,
            "viol2": 1 << 71,
            "release2": 1 << 13,
        },
    )
    # B5-B6: two-port cycles plus disabled-port legal poison payloads.
    await step(
        WriteCycle.from_rows([(72, 0xD072), (83, 0xD083), (0, 47, 0xBAD4)]),
        QueryKeys(viol0=0xD072, viol1=0xD083, viol2=0x0A94, release2=0xBAD4),
        {
            "viol0": 1 << 72,
            "viol1": 1 << 83,
            "viol2": 1 << 94,
            "release2": 0,
        },
    )
    await step(
        WriteCycle.from_rows([(0, 95, 0xBAD5), (84, 0xD084), (95, 0xD095)]),
        QueryKeys(viol0=0xD084, viol1=0xD095, viol2=0xD000, release2=0xBAD5),
        {
            "viol0": 1 << 84,
            "viol1": 1 << 95,
            "viol2": 1 << 0,
            "release2": 0,
        },
    )

    boundary_slots = (
        0, 11, 12, 23, 24, 35, 36, 47, 48, 59, 60, 71, 72, 83, 84, 95
    )
    all_written_slots = sorted(set(boundary_slots) | {1, 2, 10, 13, 94})
    written = env.model.written_bitmask()
    assert written == sum(1 << slot for slot in all_written_slots)
    assert env.model.written_count() == 21
    for slot in boundary_slots:
        expected_key = 0xD000 | ((slot // 10) << 4) | (slot % 10)
        assert env.model.slot_value(slot) == expected_key
    for slot, key in ((1, 0x0A01), (2, 0x0A02), (10, 0x0A10),
                      (13, 0x0A13), (94, 0x0A94)):
        assert env.model.slot_value(slot) == key

    # Final full windows over all 16 boundary keys.
    windows = (
        ((0xD000, 0xD011, 0xD012, 0xD023), (0, 11, 12, 23)),
        ((0xD024, 0xD035, 0xD036, 0xD047), (24, 35, 36, 47)),
        ((0xD048, 0xD059, 0xD060, 0xD071), (48, 59, 60, 71)),
        ((0xD072, 0xD083, 0xD084, 0xD095), (72, 83, 84, 95)),
        ((0x0A01, 0x0A02, 0x0A10, 0x0A13), (1, 2, 10, 13)),
    )
    ports = ("viol0", "viol1", "viol2", "release2")
    for keys_tuple, slots_tuple in windows:
        snap = await env.set_query_keys(
            QueryKeys(
                viol0=keys_tuple[0],
                viol1=keys_tuple[1],
                viol2=keys_tuple[2],
                release2=keys_tuple[3],
            )
        )
        assert _masked(snap.masks, written) == {
            ports[i]: 1 << slots_tuple[i] for i in range(4)
        }

    # Poison and near-miss keys must not hit any written slot.
    miss = await env.set_query_keys(
        QueryKeys(viol0=0x0A94, viol1=0xBAD1, viol2=0xBAD4, release2=0xBAD5)
    )
    assert _masked(miss.masks, written) == {
        "viol0": 1 << 94,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }
    near = await env.set_query_keys(
        QueryKeys(viol0=0x0000, viol1=0xFFFF, viol2=0xD001, release2=0x0A03)
    )
    assert _masked(near.masks, written) == {
        "viol0": 0,
        "viol1": 0,
        "viol2": 0,
        "release2": 0,
    }

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 8
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }
