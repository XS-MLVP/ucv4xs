"""Native coverage sweep for DCacheWrapper (stage 18).

The sweep uses legal prefetch requests to install four distinct lines into every
cache set (all four ways), then issues load hits on all three LSU lanes across
the ways.  Every refill and hit is compared against an independent deterministic
line-data model; all handles are settled before finish().

Addresses vary all 48 physical bits and both vaddr high bits while preserving
the documented set-index XOR pairing, so boundary address/alias paths and cache
array index/data paths are exercised across the full width.
"""

from __future__ import annotations

import asyncio

import pytest

from transactions import (
    L2DRequest,
    minimal_load_request,
    minimal_prefetch_request,
)


def _sample_group(env, name: str):
    value = env.bundles.sample(name)
    return value.as_dict() if hasattr(value, "as_dict") else value


async def _wait_event(env, monitor_names, max_cycles=128):
    names = tuple(monitor_names)
    tasks = {name: asyncio.create_task(env.monitors[name].recv()) for name in names}
    try:
        for _ in range(max_cycles):
            for name in names:
                if tasks[name].done():
                    return name, tasks[name].result()
            await env.wait_cycles(1)
        raise AssertionError(f"no event on {names} within {max_cycles} cycles")
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


async def _reset_to_idle(env):
    await env.reset(assert_cycles=2, release_cycles=1)
    await env.wait_cycles(300)


def _set_line_addresses(set_idx: int, tag: int) -> tuple[int, int]:
    """Return (paddr48, vaddr50) mapping to set_idx with a distinct tag.

    The cache set index is {xor(vaddr[13:12], vaddr[15:14], ..., vaddr[47:46]),
    vaddr[11:6]}.  Pairs are chosen so their XOR equals set_idx >> 6; pair 1 and
    pair 2 both equal tag so the tag variation cancels in the XOR.
    """
    assert 0 <= set_idx < 256
    assert 0 <= tag < 4
    pairs = [0] * 18
    pairs[0] = (set_idx >> 6) & 3
    pairs[1] = tag & 3
    pairs[2] = tag & 3
    for k in range(3, 17):
        value = (
            (set_idx * 0x5B + tag * 0x37 + k * 0x2D) * 0x9E3779B1
        )
        pairs[k] = (value >> 11) & 3
    acc = 0
    for k in range(1, 17):
        acc ^= pairs[k]
    pairs[17] = acc
    paddr = (set_idx & 0x3F) << 6
    for k, pair in enumerate(pairs):
        paddr |= (pair & 3) << (12 + 2 * k)
    vaddr = paddr | (((tag + set_idx) & 3) << 48)
    return paddr, vaddr


def _line_data(set_idx: int, tag: int) -> int:
    """Deterministic 256-bit line data with all-bit polarity diversity."""
    sample = (set_idx << 2) | tag
    value = 0
    for word in range(4):
        mixed = (
            (sample + 1) * 0x9E3779B97F4A7C15
            + (word + 1) * 0xD1B54A32D192ED03
        )
        value |= (mixed & ((1 << 64) - 1)) << (64 * word)
    if sample & 1:
        value ^= (1 << 256) - 1
    return value


async def _refill_from_acquire(env, channel, acquire, low_data):
    grant = L2DRequest(
        opcode=5,
        param=0,
        size=5,
        source=acquire.value["source"],
        sink=0,
        denied=0,
        echo_isKeyword=0,
        data=low_data,
        corrupt=0,
    )
    grant_handle = await env.send_l2_d(channel, grant)
    assert grant_handle.accepted
    grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
    env.check(expected=grant.to_bits(), actual=grant_observed.value)
    _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 128)
    env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
    env.complete(grant_handle)


async def _prefetch_fill(env, paddr, vaddr, line_data, *, pf_source=4):
    channel = (paddr >> 6) & 1
    prefetch = minimal_prefetch_request(
        paddr=paddr, vaddr=vaddr, pf_source_value=pf_source
    )
    handle = await env.send_prefetch(prefetch)
    assert handle.offered and handle.accepted
    observed = await env.recv("prefetch_req_monitor")
    env.check(expected=prefetch.to_bits(), actual=observed.value)
    env.complete(handle)
    _, acquire = await _wait_event(env, (f"l2_ch{channel}_a_monitor",), 128)
    env.check(
        expected={
            "address": paddr & ~0x3F,
            "user_vaddr": (vaddr >> 6) & ((1 << 44) - 1),
        },
        actual={
            "address": acquire.value["address"],
            "user_vaddr": acquire.value["user_vaddr"],
        },
    )
    low_data = line_data & ((1 << 128) - 1)
    await _refill_from_acquire(env, channel, acquire, low_data)


async def _load_hit(env, lane, vaddr, paddr, expected_low):
    request = minimal_load_request(
        lane=lane,
        vaddr=vaddr,
        vaddr_dup=vaddr,
        mask=0xFFFF,
        lqIdx_flag=1,
        lqIdx_value=2,
        s1_paddr_dup_lsu=paddr,
        s1_paddr_dup_dcache=paddr,
    )
    handle = await env.send_load(lane, request)
    assert handle.offered and handle.accepted
    observed = await env.recv(f"load_{lane}_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)
    bits = None
    for _ in range(64):
        bits = _sample_group(env, f"load_{lane}_monitor")["resp"]["bits"]
        if bits["miss"] == 0 and bits["data"] == expected_low:
            break
        await env.wait_cycles(1)
    env.check(
        expected={"data": expected_low, "miss": 0},
        actual={"data": bits["data"], "miss": bits["miss"]},
    )
    env.complete(handle, response_required=False)


@pytest.mark.scenario("S-LOAD-HIT-SINGLE")
@pytest.mark.parametrize(
    "set_start,set_end",
    [(start, start + 32) for start in range(0, 256, 32)],
)
async def test_coverage_set_sweep(env, set_start, set_end):
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    for set_idx in range(set_start, set_end):
        entries = [
            (*_set_line_addresses(set_idx, tag), _line_data(set_idx, tag))
            for tag in range(4)
        ]
        for paddr, vaddr, line_data in entries:
            await _prefetch_fill(env, paddr, vaddr, line_data, pf_source=4)
            await env.wait_cycles(2)
        await env.wait_cycles(8)
        lanes = (0, 1, 2, 0)
        for tag, (paddr, vaddr, line_data) in enumerate(entries):
            await _load_hit(
                env, lanes[tag], vaddr, paddr, line_data & ((1 << 128) - 1)
            )
            await env.wait_cycles(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
