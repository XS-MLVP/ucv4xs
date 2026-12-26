"""Native-coverage gap tests on the real DCache DUT.

These tests add legal, independent-oracle coverage for the generated per-set /
per-way RTL structures (replacement state and metadata arrays) that the
functional scenario suite only touches on a small number of sets.

Stimulus:
* fill every one of the 256 sets x 4 ways through the public cold-miss load
  flow (real load handshake, L2 A-channel Acquire, two-beat GrantData refill);
* touch each set through all three load lanes and the main pipe store hit path
  with mask-selected byte comparisons against the independent O-BYTE ledger;
* install a prefetched line in every set/way and follow with a demand load hit
  to exercise the prefetch-flag clear path.

Expected values come only from the existing independent oracles (O-BYTE,
O-TL/O-ID) in checker/env; every request obligation is settled through the
public env API and bounded finish().
"""

from __future__ import annotations

import pytest

from transactions import L2GrantData, LoadRequest, PrefetchRequest, StoreRequest

from test_scenario_templates import (
    REFILL_WINDOW_CYCLES,
    RESPONSE_OFFSET,
    _fill_line,
    _hit_load,
    _line_pattern,
    _reset_and_settle,
    _snapshot_at,
    _store_and_wait_response,
)

pytestmark = [pytest.mark.api]

SET_COUNT = 256
WAY_COUNT = 4


def _address_for_set(set_index: int, tag_slot: int) -> int:
    """Build a 64B-aligned address whose candidate set hash equals set_index."""

    assert 0 <= set_index < 256
    assert 0 <= tag_slot < 4
    low6 = set_index & 0x3F
    upper_target = set_index >> 6
    pairs = [0] * 18
    xor = 0
    for index in range(17):
        pairs[index] = (tag_slot + index) & 0x3
        xor ^= pairs[index]
    pairs[17] = upper_target ^ xor
    upper = 0
    for index, pair in enumerate(pairs):
        upper |= pair << (2 * index)
    address = (upper << 12) | (low6 << 6)
    # Cross-check the candidate hash used by the existing environment tests.
    rebuilt = 0
    for shift in range(12, 48, 2):
        rebuilt ^= (address >> shift) & 0x3
    assert ((rebuilt << 6) | ((address >> 6) & 0x3F)) == set_index
    return address


async def _prefetch_fill_line(env, *, address: int, line_data: int, uid: int):
    """Legal prefetch request + A-channel Acquire + two-beat GrantData refill."""

    request = PrefetchRequest(
        paddr=address,
        vaddr=address,
        pf_source_value=2,
        uid=uid,
    )
    receipt = await env.send_prefetch(request)
    assert receipt.accepted
    assert receipt.kind == "prefetch" and receipt.uid == uid
    observation = await env.wait_for_l2_a_request(timeout_cycles=64)
    env.check_l2_a_request(
        observation,
        request,
        expected_channel=(address >> 6) & 1,
        expected_opcode=6,
        context=f"prefetch-sweep-A uid={uid} addr={address:#x}",
    )
    assert 0 <= observation.source <= 15
    await env.advance(1)
    bit5 = (address >> 5) & 1
    grant = L2GrantData(
        channel=observation.channel,
        source=observation.source,
        data=line_data,
        echo0=bit5,
        echo1=bit5 ^ 1,
    )
    events = await env.send_grant_data(grant)
    assert len(events) == 2
    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("prefetch", uid), cycle=receipt.accepted_cycle)
    return observation


@pytest.mark.scenario("S-LOAD-BASIC")
async def test_all_sets_all_ways_fill_touch_state_and_meta(env):
    """Fill 256 sets x 4 ways and touch each set via lanes and main pipe.

    Covers the generated per-set replacement-state priority arms and the
    per-set/per-way meta array write and read-bypass branches.  Every refill
    and hit load is compared byte-wise against the independent O-BYTE ledger
    and every store hit compares its echo id and subsequent readback.
    """

    await _reset_and_settle(env)
    uid = 20000
    lines = {}

    for set_index in range(SET_COUNT):
        for way_slot in range(WAY_COUNT):
            address = _address_for_set(set_index, way_slot)
            line_data = _line_pattern((set_index * 4 + way_slot) & 0xFF)
            fill_lane = (set_index * 4 + way_slot) % 3
            await _fill_line(
                env, address=address, line_data=line_data, uid=uid, lane=fill_lane
            )
            lines[(set_index, way_slot)] = (address, line_data)
            uid += 1

    for set_index in range(SET_COUNT):
        # Hit each set on all three load lanes using different ways so the
        # per-lane/per-way replacement state arms and meta read bypasses run.
        for lane in (0, 1, 2):
            address, line_data = lines[(set_index, lane)]
            mask = 1 << lane
            compared = await _hit_load(env, address=address, mask=mask, uid=uid, lane=lane)
            expected = env.checker.memory.mask_window(line_data, mask)
            assert compared == expected, (
                f"lane hit set={set_index} lane={lane}: "
                f"compared={compared:#x} expected={expected:#x}"
            )
            uid += 1

        # Store hit through MainPipe updates one byte and exercises its
        # replacement-state priority arm and error/flag meta writes.
        address, line_data = lines[(set_index, 3)]
        new_byte = (set_index * 13 + 7) & 0xFF
        store = StoreRequest.minimal(
            address=address,
            data=new_byte,
            mask=0x01,
            id=set_index & 0x3F,
            uid=uid,
        )
        uid += 1
        snap, kind = await _store_and_wait_response(env, store)
        assert kind == "hit", (
            f"store hit expected for resident line set={set_index} "
            f"but observed {kind} at cycle {snap.cycle}"
        )
        await env.advance(4)
        readback = await _hit_load(env, address=address, mask=0x01, uid=uid, lane=0)
        expected_mem = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), 0x01
        )
        assert readback == expected_mem == new_byte, (
            f"store readback set={set_index}: readback={readback:#x} "
            f"ledger={expected_mem:#x} expected={new_byte:#x}"
        )
        uid += 1

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-PREFETCH")
async def test_prefetch_all_sets_all_ways_install_and_clear_sweep(env):
    """Install a prefetched line in every set/way then demand-hit to clear.

    Covers the per-set/per-way L1PrefetchSourceArray and L1RefillLatencyArray
    write branches for the MainPipe install port and the load-lane clear path,
    with O-BYTE byte comparisons on every demand readback.
    """

    await _reset_and_settle(env)
    uid = 30000

    for set_index in range(SET_COUNT):
        for way_slot in range(WAY_COUNT):
            address = _address_for_set(set_index, way_slot)
            line_data = _line_pattern((set_index * 4 + way_slot + 128) & 0xFF)
            await _prefetch_fill_line(
                env, address=address, line_data=line_data, uid=uid
            )
            uid += 1

            hit_lane = (set_index + way_slot) % 3
            compared = await _hit_load(
                env, address=address, mask=0xFFFF, uid=uid, lane=hit_lane
            )
            expected = env.checker.memory.mask_window(line_data, 0xFFFF)
            assert compared == expected, (
                f"prefetch clear readback set={set_index} slot={way_slot}: "
                f"compared={compared:#034x} expected={expected:#034x}"
            )
            uid += 1

    await env.finish(timeout_cycles=40, observe_cycles=2)
