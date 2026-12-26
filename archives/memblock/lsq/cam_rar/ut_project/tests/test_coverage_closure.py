"""Native toggle-coverage closure sweep for LqPAddrModule.

Real-DUT legal transaction test that complements the 96-slot sweep:

* every legal slot 0..95 is written once by each of the three write ports;
* every slot register receives both 0xFFFF and 0x0000 keys, so all 16 data
  bits per slot toggle in both directions under legal writes;
* all four exported query ports are read with all-ones and all-zero masks,
  so every output mask bit toggles in both directions.

Only the public LqPAddrEnv transaction API is used.  Expected masks are
computed from an independent local slot dictionary and also compared against
the environment's own independent 96-slot model; the test ends with the
bounded finish() completion obligation.
"""

from __future__ import annotations

import pytest

from transactions import FULL_MASK, NUM_SLOTS, QueryKeys, WriteCycle

PORTS = ("viol0", "viol1", "viol2", "release2")


def _cycle_addresses(t: int) -> tuple[int, int, int]:
    """Three distinct legal slots for ports 0/1/2; each port visits all 96."""
    return (
        t % NUM_SLOTS,
        (t + 32) % NUM_SLOTS,
        (t + 64) % NUM_SLOTS,
    )


def _local_expected(slots: dict[int, int], key: int) -> int:
    mask = 0
    for slot, value in slots.items():
        if value == key:
            mask |= 1 << slot
    return mask


def _assert_port_masks(snap, expected_mask: int) -> None:
    for port in PORTS:
        actual = getattr(snap.masks, port)
        assert actual == expected_mask, (
            f"{port}: expected=0x{expected_mask:024x} actual=0x{actual:024x}"
        )


@pytest.mark.api
@pytest.mark.scenario("S-WRITE-SLOT-SWEEP")
async def test_all_slots_each_write_port_and_complement_keys_toggle_closure(env):
    await env.set_query_keys(QueryKeys.uniform(0x0000))
    slots: dict[int, int] = {}

    # First pass: write 0xFFFF into every slot from every write port.
    for t in range(NUM_SLOTS):
        addrs = _cycle_addresses(t)
        assert len(set(addrs)) == 3
        snap = await env.write_cycle(
            WriteCycle.from_rows([(addr, 0xFFFF) for addr in addrs])
        )
        for addr in addrs:
            slots[addr] = 0xFFFF
        _assert_port_masks(snap, _local_expected(slots, 0x0000))

    assert env.model.written_count() == NUM_SLOTS
    assert env.model.written_bitmask() == FULL_MASK
    for slot in range(NUM_SLOTS):
        assert env.model.slot_value(slot) == 0xFFFF

    # All-ones and all-zero match/miss windows on every exported query port.
    snap = await env.set_query_keys(QueryKeys.uniform(0xFFFF))
    _assert_port_masks(snap, FULL_MASK)
    snap = await env.set_query_keys(QueryKeys.uniform(0x0000))
    _assert_port_masks(snap, 0)

    # Second pass: write 0x0000 into every slot from every write port so each
    # data bit toggles back in the opposite direction.
    for t in range(NUM_SLOTS):
        addrs = _cycle_addresses(t)
        snap = await env.write_cycle(
            WriteCycle.from_rows([(addr, 0x0000) for addr in addrs])
        )
        for addr in addrs:
            slots[addr] = 0x0000
        _assert_port_masks(snap, _local_expected(slots, 0x0000))

    for slot in range(NUM_SLOTS):
        assert env.model.slot_value(slot) == 0x0000
    snap = await env.set_query_keys(QueryKeys.uniform(0xFFFF))
    _assert_port_masks(snap, 0)
    snap = await env.set_query_keys(QueryKeys.uniform(0x0000))
    _assert_port_masks(snap, FULL_MASK)

    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == 2 * NUM_SLOTS
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }
