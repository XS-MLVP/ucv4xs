"""Directed legal-stimulus coverage closure for ProbeQueue probe fields.

This case complements the directed and random scenarios with full-width legal
probe field patterns so every bit of the per-entry address/vaddr/param paths
and the LRSC locked-block input toggles across all eight entries.  Independent
expected request fields are derived from the offered inputs; every accepted
probe is settled through the real response path and a bounded env.finish().
"""

import pytest


def _expected_probe_pipe(*, slot, param, address, data):
    return {
        "local_evict": 0,
        "local_evict_tag": 0,
        "local_evict_clean_only": 0,
        "local_evict_way_en": 0,
        "probe_param": param,
        "probe_need_data": data & 1,
        "cmd": 0,
        "addr": address,
        "vaddr": (((data >> 1) & 0x3) << 12) | (address & 0xFFF),
        "id": slot & 0x7,
    }


def _assert_pipe_fields(snapshot, expected, *, context):
    actual = snapshot.pipe_bits().as_dict()
    assert set(actual) == set(expected), f"{context}: field set mismatch"
    for field, exp in expected.items():
        assert actual[field] == exp, (
            f"{context}: io_pipe_req_bits_{field} expected {exp:#x} "
            f"actual {actual[field]:#x}"
        )


def _is_pipe_handshake(snapshot):
    return bool(
        snapshot is not None
        and not snapshot.reset
        and snapshot.pipe_valid
        and snapshot.pipe_ready
    )


async def _collect_pipe_handshakes(
    env, *, after_tick, count, max_cycles=40, context=""
):
    found = []
    seen_ticks = set()
    snapshot = env.latest_snapshot()
    if (
        snapshot is not None
        and snapshot.tick > after_tick
        and _is_pipe_handshake(snapshot)
    ):
        found.append(snapshot)
        seen_ticks.add(snapshot.tick)
    cycles = 0
    while len(found) < count and cycles < max_cycles:
        await env.wait_cycles(1)
        cycles += 1
        snapshot = env.latest_snapshot()
        if (
            snapshot is not None
            and snapshot.tick > after_tick
            and snapshot.tick not in seen_ticks
            and _is_pipe_handshake(snapshot)
        ):
            found.append(snapshot)
            seen_ticks.add(snapshot.tick)
    assert len(found) == count, (
        f"{context}: expected {count} io_pipe_req handshakes within "
        f"{max_cycles} cycles after tick {after_tick}, observed "
        f"{len(found)} at ticks {[item.tick for item in found]}"
    )
    return found


DATA_A = int("55" * 32, 16)
DATA_B = int("AA" * 32, 16)
ADDR_A = 0x555555555555
ADDR_B = 0xAAAAAAAAAAAA
ROUNDS = (
    # param bits (01 -> 10), complementary 48-bit address bits and
    # complementary 256-bit data[2:1] alias / need_data bits.
    (1, ADDR_A, DATA_A),
    (2, ADDR_B, DATA_B),
)


@pytest.mark.scenario("PQ-SCN-PROBE-FIELDS")
@pytest.mark.scenario("PQ-SCN-PROBE-VADDR")
@pytest.mark.asyncio
async def test_probe_all_slots_full_width_field_toggle(env):
    """Toggle all legal per-entry field bits across the 8 slots."""

    await env.pipe_ready(0)

    # Toggle LRSC locked-block input bits [28], [32], [45] with legal
    # block-aligned values while no probe is in flight; block compare uses
    # io_lrsc_locked_block_bits[47:6].
    lrsc_pattern = (1 << 28) | (1 << 32) | (1 << 45)
    await env.set_lrsc(valid=1, block=0, cycles=2)
    await env.set_lrsc(valid=1, block=lrsc_pattern, cycles=2)
    await env.set_lrsc(valid=1, block=0, cycles=2)
    await env.set_lrsc(valid=0, block=0, cycles=1)

    for round_index, (param, base_address, data) in enumerate(ROUNDS):
        await env.pipe_ready(0)
        handles = []
        expected_by_slot = {}
        for slot in range(8):
            address = base_address ^ (slot << 12)
            assert address < (1 << 48)
            handle = await env.submit_probe(
                param=param,
                address=address,
                data=data,
                uid=f"toggle-r{round_index}-s{slot}",
            )
            record = await handle.wait_accepted()
            assert record.accepted and record.slot == slot
            handles.append(handle)
            expected_by_slot[slot] = _expected_probe_pipe(
                slot=slot, param=param, address=address, data=data
            )
            assert expected_by_slot[slot]["vaddr"] == (
                (((data >> 1) & 0x3) << 12) | (address & 0xFFF)
            )

        before_ready = env.latest_snapshot().tick
        await env.pipe_ready(1)
        handshakes = await _collect_pipe_handshakes(
            env,
            after_tick=before_ready,
            count=8,
            max_cycles=32,
            context=f"toggle round {round_index}",
        )
        seen_slots = set()
        for handshake in handshakes:
            bits = handshake.pipe_bits()
            assert bits.local_evict == 0
            slot = bits.id & 0x7
            assert slot in expected_by_slot, f"unexpected probe slot {slot:#x}"
            assert slot not in seen_slots, f"duplicate handshake for slot {slot}"
            seen_slots.add(slot)
            _assert_pipe_fields(
                handshake,
                expected_by_slot[slot],
                context=f"toggle round {round_index} slot {slot}",
            )
        assert seen_slots == set(range(8))

        for slot in range(8):
            await env.respond(slot, 0)
        for handle in handles:
            status = await handle.wait_completed(timeout_cycles=10)
            assert status.completed and not status.outstanding

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 16 and final.accepted == 16
    assert final.completed == 16 and final.cancelled == 0
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0
