"""Basic transaction API functional tests on the real native DCache DUT.

Each test drives the DUT only through the public `DCacheEnv` transaction API
(`reset`, `send_load`, `wait_for_l2_a_request`, `check_l2_a_request`,
`send_grant_data`, `check_load_response`, `record_response`,
`complete_obligation`, `finish`).  No test drives or polls raw pins and no
test advances the Execution outside the environment.

The response snapshot is taken at the candidate s2 beat
(`accepted_cycle + 2`); OBS-02/OBS-03 (no resp_valid, fixed beat and field
validity) remain open in the verification specification, so this is a
candidate sampling beat recorded as a gap, not a confirmed contract.
"""

from __future__ import annotations

import pytest

from transactions import L2GrantData, LoadRequest

pytestmark = [pytest.mark.api]

# TagSRAMBank performs a 256-cycle post-reset tag sweep (rst_cnt[8]) before
# normal tag read/write requests are serviced.  Waiting this bounded settling
# window is an inferred precondition (the DC-R-001 admission window is open),
# not an assertion on an exact contract cycle.
RESET_SETTLE_CYCLES = 260
# Bounded window allowed for the L2 GrantData refill write to land before the
# replay load; the refill latency contract is not independently confirmed.
REFILL_WINDOW_CYCLES = 20
# Candidate response beat for the load pipeline (s2 data/miss fields).
RESPONSE_OFFSET = 2


def _line_pattern(seed: int) -> int:
    """Return a 64B line with 64 distinct bytes (little-endian 512-bit value)."""

    raw = bytes((seed + index * 37) & 0xFF for index in range(64))
    assert len(set(raw)) == 64
    return int.from_bytes(raw, "little")


def _snapshot_at(env, cycle: int):
    for snapshot in reversed(env.snapshots()):
        if snapshot.cycle == cycle:
            return snapshot
    raise AssertionError(f"no recorded monitor snapshot at cycle {cycle}")


async def _reset_and_settle(env):
    """Reset, check O-NONX idle outputs, then let the tag sweep finish."""

    released = await env.reset(cycles=4, release_cycles=2)
    # O-NONX: all public outputs are known during reset/release and the idle
    # event outputs stay deasserted after reset release.
    for snapshot in env.snapshots():
        env.checker.check_outputs_known(snapshot)
    env.checker.check_reset_idle(released)
    await env.advance(RESET_SETTLE_CYCLES)
    settled = env.last_snapshot
    assert settled is not None
    env.checker.check_reset_idle(settled)
    return settled


async def _fill_line(env, *, address: int, line_data: int, uid: int, lane: int = 0):
    """Issue a cold load miss, observe the A request and supply GrantData."""

    request = LoadRequest.minimal(address=address, lane=lane, uid=uid)
    receipt = await env.send_load(request)
    assert receipt.accepted
    assert receipt.kind == "load" and receipt.uid == uid and receipt.lane == lane
    assert receipt.offered_cycle <= receipt.accepted_cycle
    assert ("load", uid) in env.outstanding_obligations()

    # Observe the real A-channel handshake and compare it to the input request
    # (address/opcode/size/source/channel candidates from O-TL/O-ID).
    observation = await env.wait_for_l2_a_request(timeout_cycles=16)
    env.check_l2_a_request(
        observation,
        request,
        expected_channel=(address >> 6) & 1,
        context=f"l2-a-request uid={uid}",
    )
    # The monitor snapshot that first shows a_valid&&a_ready is the cycle in
    # which the DUT drives the request; the rising edge that accepts Acquire is
    # the next one.  Advance that edge before returning GrantData so the
    # response is legally sent after the A handshake (not concurrent with the
    # miss allocation edge).
    await env.advance(1)

    # First contract response: the cold miss response at the candidate s2 beat.
    miss_snapshot = _snapshot_at(env, receipt.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        miss_snapshot,
        {f"io_lsu_load_{lane}_resp_bits_miss": 1},
        context=f"cold-miss-first-response uid={uid}",
    )
    env.record_response(
        ("load", uid), cycle=miss_snapshot.cycle, detail="cold miss response"
    )

    bit5 = (address >> 5) & 1
    grant = L2GrantData(
        channel=observation.channel,
        source=observation.source,
        data=line_data,
        echo0=bit5,
        echo1=bit5 ^ 1,
    )
    events = await env.send_grant_data(grant)
    assert len(events) == 2, "GrantData must complete two D-channel handshakes"
    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("load", uid))
    return observation


async def _hit_load(env, *, address: int, mask: int, uid: int, lane: int = 0):
    """Issue a load expected to hit and compare the mask-selected bytes."""

    request = LoadRequest.minimal(address=address, lane=lane, mask=mask, uid=uid)
    receipt = await env.send_load(request)
    assert receipt.accepted
    assert receipt.kind == "load" and receipt.uid == uid and receipt.lane == lane
    assert receipt.offered_cycle <= receipt.accepted_cycle
    assert ("load", uid) in env.outstanding_obligations()

    advanced = await env.advance(RESPONSE_OFFSET)
    response = advanced[-1]
    assert response.cycle == receipt.accepted_cycle + RESPONSE_OFFSET
    env.checker.check_fields(
        response,
        {f"io_lsu_load_{lane}_resp_bits_miss": 0},
        context=f"hit-response uid={uid} mask={mask:#06x}",
    )
    compared = env.check_load_response(
        response,
        lane=lane,
        address=address,
        mask=mask,
        context=f"load-response uid={uid} mask={mask:#06x}",
    )
    env.record_response(
        ("load", uid),
        cycle=response.cycle,
        detail=f"mask={mask:#06x} compared={compared:#034x}",
    )
    env.complete_obligation(("load", uid), cycle=response.cycle)
    return compared


@pytest.mark.scenario("S-RST-IDLE")
async def test_reset_idle_and_first_load_after_reset(env):
    """S-RST-IDLE: reset idle O-NONX, first legal load, refill and replay."""

    await _reset_and_settle(env)

    address = 0x1000
    line_data = _line_pattern(0x11)
    await _fill_line(env, address=address, line_data=line_data, uid=11)

    # Replay the load after refill: this is the first data response for the
    # resident line and must match the independent byte oracle for the mask.
    compared = await _hit_load(env, address=address, mask=0x00FF, uid=12)
    expected = env.checker.memory.mask_window(line_data, 0x00FF)
    assert compared == expected
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-LOAD-BASIC")
async def test_load_basic_miss_refill_and_replay(env):
    """S-LOAD-BASIC: accepted load, A request, first miss response, refill, hit data."""

    await _reset_and_settle(env)

    address = 0x2000
    line_data = _line_pattern(0x53)
    await _fill_line(env, address=address, line_data=line_data, uid=21)

    compared = await _hit_load(env, address=address, mask=0x00FF, uid=22)
    expected = env.checker.memory.mask_window(line_data, 0x00FF)
    assert compared == expected
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-LOAD-MASK")
async def test_load_mask_selected_bytes(env):
    """S-LOAD-MASK: mask-selected bytes of the 16B window match O-BYTE."""

    await _reset_and_settle(env)

    address = 0x3000
    line_data = _line_pattern(0xA7)
    await _fill_line(env, address=address, line_data=line_data, uid=31)

    masks = (
        0x0001,  # single byte window offset 0
        0x0080,  # single byte window offset 7
        0x0100,  # single byte window offset 8
        0x8000,  # single byte window offset 15
        0x0003,  # 2-byte low halfword
        0x000F,  # low word
        0x00F0,  # high word in low 8B
        0x0F00,  # word offset 8
        0xF000,  # high word
        0x00FF,  # low 8 bytes
        0xFF00,  # high 8 bytes
        0xFFFF,  # full 16-byte window
    )
    uid = 40
    for mask in masks:
        compared = await _hit_load(env, address=address, mask=mask, uid=uid)
        expected = env.checker.memory.mask_window(line_data, mask)
        assert compared == expected, (
            f"mask {mask:#06x}: compared={compared:#034x} expected={expected:#034x}"
        )
        uid += 1
    await env.finish(timeout_cycles=40, observe_cycles=2)
