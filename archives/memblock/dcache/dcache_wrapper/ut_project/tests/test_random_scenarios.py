"""Constrained-random real-DUT scenarios for DCacheWrapper.

Each random case derives its generator from the pytest toffee_ut_seed option,
which conftest.py:native_dut forwards to Verilator as +verilator+seed+<seed>,
so a requested seed reproduces the same legal stimulus.  Every node carries
both @pytest.mark.random and the scenario mark for the verification-spec
scenario it extends, drives transactions through the registered environment
API, compares against an independent byte/address/identity model, and settles
every accepted handle before finish().
"""

from __future__ import annotations

import asyncio
import hashlib
import random
import re
from pathlib import Path

import pytest

from transactions import (
    L2DRequest,
    minimal_cmo_request,
    minimal_l2_b_request,
    minimal_load_request,
    minimal_prefetch_request,
    minimal_store_request,
)


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
DCACHE_WRAPPER_SV = WORKSPACE_ROOT / "DCacheWrapper" / "DCacheWrapper.sv"


def _rng(request, tag: str) -> random.Random:
    seed = int(request.config.getoption("toffee_ut_seed"))
    digest = hashlib.sha256(f"{seed}:{tag}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "little"))


def _rand256(rng: random.Random) -> int:
    """Random 256-bit line data with non-zero low and high 128-bit halves."""
    return rng.getrandbits(256) | (1 << 128) | 1


def _expand_mask16(mask: int) -> int:
    expanded = 0
    for index in range(16):
        if (mask >> index) & 1:
            expanded |= 0xFF << (8 * index)
    return expanded


def _rand_mask16(rng: random.Random, *, partial: bool = False) -> int:
    """Legal 16-bit byte mask selecting at least the low four bytes."""
    while True:
        mask = 0xF | (rng.getrandbits(12) << 4)
        if partial and mask == 0xFFFF:
            continue
        return mask


def _rand_store_mask32(rng: random.Random, *, partial: bool = False) -> int:
    """Legal nonzero 64-bit store mask restricted to the low 32 bytes."""
    while True:
        mask = 0xF | (rng.getrandbits(28) << 4)
        if partial and mask == 0xFFFFFFFF:
            continue
        return mask


def _merge_store_bytes(line_data: int, data: int, mask: int) -> int:
    updated = line_data
    for byte in range(64):
        if (mask >> byte) & 1:
            value = (data >> (8 * byte)) & 0xFF
            updated = (updated & ~(0xFF << (8 * byte))) | (value << (8 * byte))
    return updated


def _line_addr(rng: random.Random, low: int, high: int) -> int:
    return rng.randrange(low // 64, high // 64) * 64


def _line_addr_channel(rng: random.Random, channel: int, low: int, high: int) -> int:
    base = rng.randrange(low // 128, high // 128) * 128
    return base | (channel << 6)


async def _wait_event(env, monitor_names, max_cycles=64):
    names = tuple(monitor_names)
    tasks = {name: asyncio.create_task(env.monitors[name].recv()) for name in names}
    try:
        for _ in range(max_cycles):
            for name in names:
                if tasks[name].done():
                    return name, tasks[name].result()
            await env.wait_cycles(1)
        for name in names:
            if tasks[name].done():
                return name, tasks[name].result()
        raise AssertionError(f"no event on {names} within {max_cycles} cycles")
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


async def _assert_no_event(env, monitor_names, cycles):
    names = tuple(monitor_names)
    tasks = {name: asyncio.create_task(env.monitors[name].recv()) for name in names}
    try:
        for _ in range(cycles):
            for name in names:
                if tasks[name].done():
                    raise AssertionError(
                        f"unexpected extra event on {name}: {tasks[name].result()}"
                    )
            await env.wait_cycles(1)
        for name in names:
            if tasks[name].done():
                raise AssertionError(
                    f"unexpected extra event on {name}: {tasks[name].result()}"
                )
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


async def _reset_to_idle(env):
    await env.reset(assert_cycles=2, release_cycles=1)
    await env.wait_cycles(300)


def _sample_group(env, name: str):
    value = env.bundles.sample(name)
    return value.as_dict() if hasattr(value, "as_dict") else value


def _a_tasks(env):
    return {
        "l2_ch0_a_monitor": asyncio.create_task(
            env.monitors["l2_ch0_a_monitor"].recv()
        ),
        "l2_ch1_a_monitor": asyncio.create_task(
            env.monitors["l2_ch1_a_monitor"].recv()
        ),
    }


async def _cancel_tasks(tasks):
    for task in tasks.values():
        if not task.done():
            task.cancel()
    await asyncio.gather(*tasks.values(), return_exceptions=True)


def _assert_no_a(a_tasks, label: str):
    for name, task in a_tasks.items():
        if task.done():
            raise AssertionError(
                f"{label}: unexpected A acquire on {name}: {task.result()}"
            )


async def _fill_line(env, paddr, low_data, *, lane=0, high_data=0, full_line=False):
    channel = (paddr >> 6) & 1
    request = minimal_load_request(
        lane=lane,
        vaddr=paddr,
        vaddr_dup=paddr,
        mask=0xFF,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=paddr,
        s1_paddr_dup_dcache=paddr,
    )
    handle = await env.send_load(lane, request)
    assert handle.offered and handle.accepted
    observed = await env.recv(f"load_{lane}_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)
    _, acquire = await _wait_event(env, (f"l2_ch{channel}_a_monitor",), 128)
    env.check(
        expected={"address": paddr & ~0x3F},
        actual={"address": acquire.value["address"]},
    )
    beats = ((6, low_data), (6, high_data)) if full_line else ((5, low_data),)
    grant_handles = []
    grant = None
    for size, beat_data in beats:
        grant = L2DRequest(
            opcode=5,
            param=0,
            size=size,
            source=acquire.value["source"],
            sink=0,
            denied=0,
            echo_isKeyword=0,
            data=beat_data,
            corrupt=0,
        )
        grant_handle = await env.send_l2_d(channel, grant)
        assert grant_handle.accepted
        grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
        env.check(expected=grant.to_bits(), actual=grant_observed.value)
        grant_handles.append(grant_handle)
    _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 128)
    env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
    for grant_handle in grant_handles:
        env.complete(grant_handle)
    env.complete(handle, response_required=False)


async def _store_hit(env, paddr: int, data: int, mask: int, store_id: int):
    request = minimal_store_request(
        vaddr=paddr, addr=paddr, data=data, mask=mask, id=store_id
    )
    handle = await env.send_store(request)
    assert handle.offered and handle.accepted
    observed = await env.recv("store_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)
    monitor_name, event = await _wait_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 128
    )
    assert monitor_name == "store_hit_resp_monitor", (
        f"expected store hit response, got {monitor_name}"
    )
    env.check(
        expected={"id": store_id}, actual={"id": event.value["bits"]["id"]}
    )
    env.record_response(handle, event, monitor_name=monitor_name)
    env.complete(handle)


async def _poll_hit(env, lane, expanded, expected, a_tasks, *, label, max_cycles=64):
    last = None
    for _ in range(max_cycles):
        bits = _sample_group(env, f"load_{lane}_monitor")["resp"]["bits"]
        last = bits
        if bits["miss"] == 0 and (bits["data"] & expanded) == expected:
            return bits
        _assert_no_a(a_tasks, label)
        await env.wait_cycles(1)
    raise AssertionError(
        f"{label}: hit response did not match model; expected=0x{expected:x}, last={last}"
    )


async def _read_chunks(env, paddr, chunks, a_tasks, *, label: str):
    for index, (offset, expected_chunk) in enumerate(chunks):
        vaddr = paddr + offset
        request = minimal_load_request(
            lane=0,
            vaddr=vaddr,
            vaddr_dup=vaddr,
            mask=0xFFFF,
            lqIdx_flag=1,
            lqIdx_value=index + 2,
            s1_paddr_dup_lsu=vaddr,
            s1_paddr_dup_dcache=vaddr,
        )
        handle = await env.send_load(0, request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)
        bits = await _poll_hit(
            env,
            0,
            (1 << 128) - 1,
            expected_chunk,
            a_tasks,
            label=f"{label} chunk 0x{offset:02x}",
        )
        env.check(
            expected={"data": expected_chunk, "miss": 0},
            actual={"data": bits["data"], "miss": bits["miss"]},
        )
        env.complete(handle, response_required=False)
        await env.wait_cycles(4)


@pytest.mark.random
@pytest.mark.scenario("S-ADDR-DOMAIN")
async def test_random_s_addr_domain(env, request):
    rng = _rng(request, "S-ADDR-DOMAIN")
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
    vaddr = (1 << 49) | rng.getrandbits(49)
    if (vaddr & 0x3F) == 0:
        vaddr |= rng.randrange(1, 0x3F)
    paddr = vaddr & ((1 << 48) - 1)
    load = minimal_load_request(
        lane=0,
        vaddr=vaddr,
        vaddr_dup=vaddr,
        mask=0xFF,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=paddr,
        s1_paddr_dup_dcache=paddr,
    )
    handle = await env.send_load(0, load)
    assert handle.offered and handle.accepted
    observed = await env.recv("load_0_req_monitor")
    env.check(expected=load.to_bits(), actual=observed.value)
    _, acquire = await _wait_event(
        env, ("l2_ch0_a_monitor", "l2_ch1_a_monitor"), 128
    )
    expected_user_vaddr = (vaddr >> 6) & ((1 << 44) - 1)
    env.check(
        expected={"address": paddr & ~0x3F, "user_vaddr": expected_user_vaddr},
        actual={
            "address": acquire.value["address"],
            "user_vaddr": acquire.value["user_vaddr"],
        },
    )
    assert 0 <= acquire.value["user_alias"] < 4
    env.complete(handle, response_required=False)

    prefetch = minimal_prefetch_request(
        paddr=paddr, vaddr=vaddr, pf_source_value=rng.randrange(0, 8)
    )
    prefetch_handle = await env.send_prefetch(prefetch)
    assert prefetch_handle.offered and prefetch_handle.accepted
    prefetch_observed = await env.recv("prefetch_req_monitor")
    env.check(expected=prefetch.to_bits(), actual=prefetch_observed.value)
    env.complete(prefetch_handle)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-LOAD-HIT-SINGLE")
async def test_random_s_load_hit_single(env, request):
    rng = _rng(request, "S-LOAD-HIT-SINGLE")
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)
    line_addr = _line_addr(rng, 0x4000, 0x8000)
    line_data = _rand256(rng)
    offset = rng.choice((0x00, 0x10))
    expected = (line_data >> (8 * offset)) & ((1 << 128) - 1)
    await _fill_line(env, line_addr, line_data, lane=1)
    await env.wait_cycles(16)

    vaddr = line_addr + offset
    load = minimal_load_request(
        lane=0,
        vaddr=vaddr,
        vaddr_dup=vaddr,
        mask=0xFFFF,
        lqIdx_flag=1,
        lqIdx_value=2,
        s1_paddr_dup_lsu=vaddr,
        s1_paddr_dup_dcache=vaddr,
    )
    a_tasks = _a_tasks(env)
    handle = None
    try:
        await env.wait_cycles(4)
        handle = await env.send_load(0, load)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=load.to_bits(), actual=observed.value)
        bits = await _poll_hit(
            env,
            0,
            (1 << 128) - 1,
            expected,
            a_tasks,
            label="S-LOAD-HIT-SINGLE random",
        )
    finally:
        await _cancel_tasks(a_tasks)
    if handle is not None:
        env.complete(handle, response_required=False)
    env.check(
        expected={
            "miss": 0,
            "mshr_id": 0,
            "meta_prefetch": 0,
            "handled": 0,
            "error_delayed": 0,
            "tl_error_delayed": {"tl_denied": 0, "tl_corrupt": 0},
        },
        actual={
            "miss": bits["miss"],
            "mshr_id": bits["mshr_id"],
            "meta_prefetch": bits["meta_prefetch"],
            "handled": bits["handled"],
            "error_delayed": bits["error_delayed"],
            "tl_error_delayed": bits["tl_error_delayed"],
        },
    )
    await _assert_no_event(
        env,
        (
            "l2_ch0_a_monitor",
            "l2_ch1_a_monitor",
            "load_0_req_monitor",
            "load_1_req_monitor",
        ),
        8,
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-LOAD-HIT-PARALLEL")
async def test_random_s_load_hit_parallel(env, request):
    rng = _rng(request, "S-LOAD-HIT-PARALLEL")
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)

    line_addrs = []
    while len(line_addrs) < 3:
        addr = _line_addr(rng, 0x5000, 0x9000)
        if addr not in line_addrs:
            line_addrs.append(addr)
    line_data = [_rand256(rng) for _ in range(3)]
    offsets = [rng.choice((0x00, 0x10)) for _ in range(3)]
    masks = [rng.getrandbits(16) | 0xF for _ in range(3)]
    for addr, data in zip(line_addrs, line_data):
        await _fill_line(env, addr, data)
    await env.wait_cycles(8)

    requests = []
    expanded = []
    expected_masked = []
    for lane in range(3):
        vaddr = line_addrs[lane] + offsets[lane]
        requests.append(
            minimal_load_request(
                lane=lane,
                vaddr=vaddr,
                vaddr_dup=vaddr,
                mask=masks[lane],
                lqIdx_flag=1,
                lqIdx_value=lane + 1,
                s1_paddr_dup_lsu=vaddr,
                s1_paddr_dup_dcache=vaddr,
            )
        )
        expanded.append(_expand_mask16(masks[lane]))
        chunk = (line_data[lane] >> (8 * offsets[lane])) & ((1 << 128) - 1)
        expected_masked.append(chunk & expanded[lane])

    seen = [False, False, False]
    matched = {}
    stop = False

    async def _snapshot_watch():
        while not stop:
            snap = (await env.snapshot()).value
            for lane in range(3):
                bits = snap[f"load_{lane}_monitor"]["resp"]["bits"]
                if (
                    bits["miss"] == 0
                    and (bits["data"] & expanded[lane]) == expected_masked[lane]
                ):
                    seen[lane] = True
                    matched[lane] = bits

    watcher = asyncio.create_task(_snapshot_watch())
    a_tasks = _a_tasks(env)
    handles = []
    try:
        await env.wait_cycles(4)
        for lane in range(3):
            handle = await env.send_load(lane, requests[lane])
            assert handle.offered and handle.accepted
            handles.append(handle)
            observed = await env.recv(f"load_{lane}_req_monitor")
            env.check(expected=requests[lane].to_bits(), actual=observed.value)
        for _ in range(32):
            if all(seen):
                break
            _assert_no_a(a_tasks, "S-LOAD-HIT-PARALLEL random")
            await env.wait_cycles(1)
        _assert_no_a(a_tasks, "S-LOAD-HIT-PARALLEL random")
    finally:
        stop = True
        if not watcher.done():
            watcher.cancel()
        await asyncio.gather(watcher, return_exceptions=True)
        await _cancel_tasks(a_tasks)
    for handle in handles:
        env.complete(handle, response_required=False)
    for lane in range(3):
        assert seen[lane], (
            f"S-LOAD-HIT-PARALLEL random lane {lane} did not match model"
        )
        env.check(
            expected={"selected": expected_masked[lane], "miss": 0, "handled": 0},
            actual={
                "selected": matched[lane]["data"] & expanded[lane],
                "miss": matched[lane]["miss"],
                "handled": matched[lane]["handled"],
            },
        )
    await _assert_no_event(
        env,
        (
            "l2_ch0_a_monitor",
            "l2_ch1_a_monitor",
            "load_0_req_monitor",
            "load_1_req_monitor",
            "load_2_req_monitor",
        ),
        8,
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-LOAD-HIT-PARTIAL-MASK")
async def test_random_s_load_hit_partial_mask(env, request):
    rng = _rng(request, "S-LOAD-HIT-PARTIAL-MASK")
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)
    line_addr = _line_addr(rng, 0x6000, 0xA000)
    line_data = _rand256(rng)
    await _fill_line(env, line_addr, line_data, lane=1)
    await env.wait_cycles(16)

    a_tasks = _a_tasks(env)
    handles = []
    try:
        await env.wait_cycles(8)
        for trial in range(4):
            offset = rng.choice((0x00, 0x10))
            mask = _rand_mask16(rng, partial=True)
            expanded = _expand_mask16(mask)
            chunk = (line_data >> (8 * offset)) & ((1 << 128) - 1)
            expected = chunk & expanded
            vaddr = line_addr + offset
            load = minimal_load_request(
                lane=0,
                vaddr=vaddr,
                vaddr_dup=vaddr,
                mask=mask,
                lqIdx_flag=1,
                lqIdx_value=trial + 2,
                s1_paddr_dup_lsu=vaddr,
                s1_paddr_dup_dcache=vaddr,
            )
            handle = await env.send_load(0, load)
            assert handle.offered and handle.accepted
            handles.append(handle)
            observed = await env.recv("load_0_req_monitor")
            env.check(expected=load.to_bits(), actual=observed.value)
            bits = await _poll_hit(
                env,
                0,
                expanded,
                expected,
                a_tasks,
                label=f"S-LOAD-HIT-PARTIAL-MASK random trial {trial}",
            )
            env.check(
                expected={
                    "selected": expected,
                    "miss": 0,
                    "handled": 0,
                    "error_delayed": 0,
                    "tl_error_delayed": {"tl_denied": 0, "tl_corrupt": 0},
                },
                actual={
                    "selected": bits["data"] & expanded,
                    "miss": bits["miss"],
                    "handled": bits["handled"],
                    "error_delayed": bits["error_delayed"],
                    "tl_error_delayed": bits["tl_error_delayed"],
                },
            )
            await env.wait_cycles(4)
        chunks = [
            (0x00, line_data & ((1 << 128) - 1)),
            (0x10, (line_data >> 128) & ((1 << 128) - 1)),
        ]
        await _read_chunks(
            env,
            line_addr,
            chunks,
            a_tasks,
            label="S-LOAD-HIT-PARTIAL-MASK readback",
        )
    finally:
        await _cancel_tasks(a_tasks)
    for handle in handles:
        env.complete(handle, response_required=False)
    await _assert_no_event(
        env,
        (
            "l2_ch0_a_monitor",
            "l2_ch1_a_monitor",
            "load_0_req_monitor",
            "load_1_req_monitor",
        ),
        8,
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-LOAD-MISS-REFILL")
async def test_random_s_load_miss_refill(env, request):
    rng = _rng(request, "S-LOAD-MISS-REFILL")
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)
    line_addr = _line_addr(rng, 0x10000, 0x20000)
    channel = (line_addr >> 6) & 1
    lane = rng.randrange(3)
    offset = rng.choice((0x00, 0x10))
    vaddr = line_addr + offset
    load = minimal_load_request(
        lane=lane,
        vaddr=vaddr,
        vaddr_dup=vaddr,
        mask=_rand_mask16(rng),
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=vaddr,
        s1_paddr_dup_dcache=vaddr,
    )
    handle = await env.send_load(lane, load)
    assert handle.offered and handle.accepted
    observed = await env.recv(f"load_{lane}_req_monitor")
    env.check(expected=load.to_bits(), actual=observed.value)

    expected_a = f"l2_ch{channel}_a_monitor"
    peer_a = f"l2_ch{1 - channel}_a_monitor"
    tasks = {
        expected_a: asyncio.create_task(env.monitors[expected_a].recv()),
        peer_a: asyncio.create_task(env.monitors[peer_a].recv()),
    }
    acquire = None
    try:
        for _ in range(128):
            if tasks[peer_a].done():
                raise AssertionError(
                    f"unexpected A acquire on peer channel {1 - channel}: "
                    f"{tasks[peer_a].result()}"
                )
            if tasks[expected_a].done():
                acquire = tasks[expected_a].result()
                break
            await env.wait_cycles(1)
        assert acquire is not None, "A acquire not observed for cold miss load"
    finally:
        await _cancel_tasks(tasks)

    env.check(
        expected={
            "address": line_addr & ~0x3F,
            "user_vaddr": (line_addr >> 6) & ((1 << 44) - 1),
        },
        actual={
            "address": acquire.value["address"],
            "user_vaddr": acquire.value["user_vaddr"],
        },
    )
    assert 0 <= acquire.value["user_alias"] < 4
    grant = L2DRequest(
        opcode=5,
        param=0,
        size=5,
        source=acquire.value["source"],
        sink=rng.randrange(0, 1 << 10),
        denied=0,
        echo_isKeyword=0,
        data=_rand256(rng),
        corrupt=0,
    )
    grant_handle = await env.send_l2_d(channel, grant)
    assert grant_handle.accepted
    grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
    env.check(expected=grant.to_bits(), actual=grant_observed.value)
    _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 128)
    env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
    env.complete(grant_handle)
    env.complete(handle, response_required=False)
    await _assert_no_event(
        env,
        (
            f"l2_ch{1 - channel}_a_monitor",
            f"l2_ch{1 - channel}_c_monitor",
            f"l2_ch{1 - channel}_e_monitor",
            f"l2_ch{channel}_a_monitor",
        ),
        8,
    )
    peer_snapshot = (await env.snapshot()).value[f"l2_ch{1 - channel}_monitor"]
    assert peer_snapshot["a"]["valid"] == 0
    assert peer_snapshot["c"]["valid"] == 0
    assert peer_snapshot["e"]["valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-LOAD-REFILL-BACKPRESSURE")
async def test_random_s_load_refill_backpressure(env, request):
    rng = _rng(request, "S-LOAD-REFILL-BACKPRESSURE")
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "c", 1)
        env.set_l2_ready(ch, "e", 1)
        env.set_l2_ready(ch, "a", 0)
    line_addr = _line_addr(rng, 0x7000, 0xB000)
    channel = (line_addr >> 6) & 1
    offset = rng.choice((0x00, 0x10))
    mask = _rand_mask16(rng)
    expanded = _expand_mask16(mask)
    line_data = _rand256(rng)
    chunk = (line_data >> (8 * offset)) & ((1 << 128) - 1)
    expected = chunk & expanded
    vaddr = line_addr + offset
    load = minimal_load_request(
        lane=0,
        vaddr=vaddr,
        vaddr_dup=vaddr,
        mask=mask,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=vaddr,
        s1_paddr_dup_dcache=vaddr,
    )
    a_task = asyncio.create_task(env.monitors[f"l2_ch{channel}_a_monitor"].recv())
    e_task = None
    handle = None
    grant_handle = None
    try:
        handle = await env.send_load(0, load)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=load.to_bits(), actual=observed.value)
        a_view = None
        for _ in range(64):
            a_view = _sample_group(env, f"l2_ch{channel}_monitor")["a"]
            if a_view["valid"] == 1:
                break
            await env.wait_cycles(1)
            await asyncio.sleep(0)
        assert a_view is not None and a_view["valid"] == 1, (
            "A acquire valid not asserted while ready=0"
        )
        held = a_view["bits"]
        assert held["address"] == line_addr & ~0x3F
        assert not a_task.done(), "A acquire consumed while ready=0"
        hold_cycles = rng.randrange(1, 7)
        for _ in range(hold_cycles):
            await env.wait_cycles(1)
            await asyncio.sleep(0)
            a_view = _sample_group(env, f"l2_ch{channel}_monitor")["a"]
            assert a_view["valid"] == 1, "A valid dropped under backpressure"
            assert a_view["bits"] == held, "A payload changed under backpressure"
            assert not a_task.done(), "A acquire consumed while ready=0"

        env.set_l2_ready(channel, "a", 1)
        for _ in range(64):
            if a_task.done():
                break
            await env.wait_cycles(1)
        assert a_task.done(), "A acquire not accepted after ready release"
        acquire = a_task.result()
        env.check(
            expected={"address": line_addr & ~0x3F},
            actual={"address": acquire.value["address"]},
        )

        e_task = asyncio.create_task(
            env.monitors[f"l2_ch{channel}_e_monitor"].recv()
        )
        delay_cycles = rng.randrange(1, 9)
        for _ in range(delay_cycles):
            await env.wait_cycles(1)
            assert not e_task.done(), "E finish observed before D refill"
        in_flight = _sample_group(env, "load_0_monitor")["resp"]["bits"]
        assert (in_flight["data"] & expanded) != expected, (
            "load replay data appeared before D refill"
        )

        grant = L2DRequest(
            opcode=5,
            param=0,
            size=5,
            source=acquire.value["source"],
            sink=rng.randrange(0, 1 << 10),
            denied=0,
            echo_isKeyword=0,
            data=line_data,
            corrupt=0,
        )
        grant_handle = await env.send_l2_d(channel, grant)
        assert grant_handle.accepted
        grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
        env.check(expected=grant.to_bits(), actual=grant_observed.value)
        for _ in range(128):
            if e_task.done():
                break
            await env.wait_cycles(1)
        assert e_task.done(), "E finish not observed after D refill"
        finish = e_task.result()
        env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
        env.complete(grant_handle)
        grant_handle = None

        bits = None
        for _ in range(128):
            bits = _sample_group(env, "load_0_monitor")["resp"]["bits"]
            if (bits["data"] & expanded) == expected:
                break
            await env.wait_cycles(1)
            await asyncio.sleep(0)
        assert bits is not None and (bits["data"] & expanded) == expected, (
            f"replay data did not match model after backpressure; last={bits}"
        )
        env.check(
            expected={"selected": expected, "handled": 0},
            actual={"selected": bits["data"] & expanded, "handled": bits["handled"]},
        )
        env.complete(handle, response_required=False)
        handle = None
        for _ in range(8):
            await env.wait_cycles(1)
            view = _sample_group(env, f"l2_ch{channel}_monitor")["a"]
            assert view["valid"] == 0, "extra A acquire valid after refill"
    finally:
        if not a_task.done():
            a_task.cancel()
        if e_task is not None and not e_task.done():
            e_task.cancel()
        await asyncio.gather(
            a_task, *([] if e_task is None else [e_task]),
            return_exceptions=True,
        )
    if grant_handle is not None:
        env.complete(grant_handle)
    if handle is not None:
        env.complete(handle, response_required=False)
    await _assert_no_event(
        env, (f"l2_ch{channel}_e_monitor", "load_0_req_monitor"), 8
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-STORE-HIT")
async def test_random_s_store_hit(env, request):
    rng = _rng(request, "S-STORE-HIT")
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    paddr = _line_addr(rng, 0x8000, 0xC000)
    line_data = _rand256(rng)
    await _fill_line(env, paddr, line_data)
    await env.wait_cycles(8)

    store_data = rng.getrandbits(512)
    store_mask = _rand_store_mask32(rng)
    store_id = rng.randrange(0, 64)
    expected_line = _merge_store_bytes(line_data, store_data, store_mask)
    expected_line &= (1 << 256) - 1
    chunks = [
        (0x00, expected_line & ((1 << 128) - 1)),
        (0x10, (expected_line >> 128) & ((1 << 128) - 1)),
    ]
    a_tasks = _a_tasks(env)
    try:
        await _store_hit(env, paddr, store_data, store_mask, store_id)
        _assert_no_a(a_tasks, "S-STORE-HIT random store")
        await _read_chunks(
            env, paddr, chunks, a_tasks, label="S-STORE-HIT random readback"
        )
    finally:
        await _cancel_tasks(a_tasks)
    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 8
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-STORE-MISS-REPLAY")
async def test_random_s_store_miss_replay(env, request):
    rng = _rng(request, "S-STORE-MISS-REPLAY")
    await _reset_to_idle(env)
    paddr = _line_addr(rng, 0x20000, 0x30000)
    store = minimal_store_request(
        vaddr=paddr,
        addr=paddr,
        data=rng.getrandbits(512),
        mask=_rand_store_mask32(rng),
        id=rng.randrange(0, 64),
    )
    handle = await env.send_store(store)
    assert handle.offered and handle.accepted
    observed = await env.recv("store_req_monitor")
    env.check(expected=store.to_bits(), actual=observed.value)
    monitor_name, event = await _wait_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 128
    )
    env.check(
        expected={"id": store.id}, actual={"id": event.value["bits"]["id"]}
    )
    env.record_response(handle, event, monitor_name=monitor_name)
    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 8
    )
    env.complete(handle)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-STORE-MERGE-PARTIAL")
async def test_random_s_store_merge_partial(env, request):
    rng = _rng(request, "S-STORE-MERGE-PARTIAL")
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    paddr = _line_addr(rng, 0x9000, 0xD000)
    line_data = _rand256(rng)
    await _fill_line(env, paddr, line_data)
    await env.wait_cycles(8)

    data1 = rng.getrandbits(512)
    mask1 = _rand_store_mask32(rng, partial=True)
    data2 = rng.getrandbits(512)
    mask2 = _rand_store_mask32(rng, partial=True)
    id1 = rng.randrange(0, 32)
    id2 = rng.randrange(32, 64)
    expected = _merge_store_bytes(line_data, data1, mask1)
    expected = _merge_store_bytes(expected, data2, mask2)
    expected &= (1 << 256) - 1
    chunks = [
        (0x00, expected & ((1 << 128) - 1)),
        (0x10, (expected >> 128) & ((1 << 128) - 1)),
    ]
    a_tasks = _a_tasks(env)
    try:
        await _store_hit(env, paddr, data1, mask1, id1)
        await _store_hit(env, paddr, data2, mask2, id2)
        _assert_no_a(a_tasks, "S-STORE-MERGE-PARTIAL random stores")
        await _read_chunks(
            env,
            paddr,
            chunks,
            a_tasks,
            label="S-STORE-MERGE-PARTIAL random readback",
        )
    finally:
        await _cancel_tasks(a_tasks)
    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 8
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-CMO-NORMAL")
async def test_random_s_cmo_normal(env, request):
    rng = _rng(request, "S-CMO-NORMAL")
    await _reset_to_idle(env)
    await env.set_cmo_resp_ready(1)
    env.set_l2_ready(0, "a", 1)
    env.set_l2_ready(1, "a", 1)
    address = rng.getrandbits(48) & ~0x7F
    if address == 0:
        address = 0x80
    cmo = minimal_cmo_request(opcode=0, address=address)
    handle = await env.send_cmo_request(cmo)
    assert handle.offered and handle.accepted
    observed = await env.recv("cmo_req_monitor")
    env.check(expected=cmo.to_bits(), actual=observed.value)
    monitor_name, acquire = await _wait_event(
        env, ("l2_ch0_a_monitor", "l2_ch1_a_monitor"), 128
    )
    env.check(
        expected={"address": address},
        actual={"address": acquire.value["address"]},
    )
    channel = 0 if monitor_name.startswith("l2_ch0") else 1
    grant = L2DRequest(
        opcode=8,
        param=0,
        size=6,
        source=acquire.value["source"],
        sink=0,
        denied=0,
        echo_isKeyword=0,
        data=0,
        corrupt=0,
    )
    grant_handle = await env.send_l2_d(channel, grant)
    assert grant_handle.accepted
    grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
    env.check(expected=grant.to_bits(), actual=grant_observed.value)
    monitor_name, response = await _wait_event(env, ("cmo_resp_monitor",), 64)
    env.check(
        expected={"denied": 0, "corrupt": 0},
        actual={
            "denied": response.value["denied"],
            "corrupt": response.value["corrupt"],
        },
    )
    env.record_response(handle, response, monitor_name=monitor_name)
    env.complete(handle)
    env.complete(grant_handle)
    await _assert_no_event(env, ("cmo_resp_monitor",), 4)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-PROBE-HIT")
async def test_random_s_probe_hit(env, request):
    rng = _rng(request, "S-PROBE-HIT")
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    channel = rng.randrange(2)
    line_addr = _line_addr_channel(rng, channel, 0x10000, 0x20000)
    line_data = _rand256(rng)
    await _fill_line(env, line_addr, line_data)
    await env.wait_cycles(8)
    probe = minimal_l2_b_request(param=0, address=line_addr, data=1)
    handle = await env.send_l2_b(channel, probe)
    assert handle.offered and handle.accepted
    observed = await env.recv(f"l2_ch{channel}_b_monitor")
    env.check(expected=probe.to_bits(), actual=observed.value)
    monitor_name, response = await _wait_event(
        env, (f"l2_ch{channel}_c_monitor",), 128
    )
    value = response.value
    env.check(
        expected={
            "opcode": 4,
            "size": 6,
            "address": line_addr,
            "data": 0,
            "corrupt": 0,
        },
        actual={
            "opcode": value["opcode"],
            "size": value["size"],
            "address": value["address"],
            "data": value["data"],
            "corrupt": value["corrupt"],
        },
    )
    assert 0 <= value["source"] <= 0x3F
    assert 0 <= value["param"] <= 7
    env.record_response(handle, response, monitor_name=monitor_name)
    env.complete(handle)
    await _assert_no_event(
        env, (f"l2_ch{channel}_c_monitor", f"l2_ch{channel}_e_monitor"), 8
    )
    peer_snapshot = (await env.snapshot()).value[f"l2_ch{1 - channel}_monitor"]
    assert peer_snapshot["a"]["valid"] == 0
    assert peer_snapshot["c"]["valid"] == 0
    assert peer_snapshot["e"]["valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-PROBE-MISS")
async def test_random_s_probe_miss(env, request):
    rng = _rng(request, "S-PROBE-MISS")
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("c", "e"):
            env.set_l2_ready(ch, side, 1)
    channel = rng.randrange(2)
    line_addr = _line_addr_channel(rng, channel, 0x20000, 0x30000)
    probe = minimal_l2_b_request(param=0, address=line_addr, data=0)
    handle = await env.send_l2_b(channel, probe)
    assert handle.offered and handle.accepted
    observed = await env.recv(f"l2_ch{channel}_b_monitor")
    env.check(expected=probe.to_bits(), actual=observed.value)
    monitor_name, response = await _wait_event(
        env, (f"l2_ch{channel}_c_monitor",), 128
    )
    env.check(
        expected={"address": line_addr},
        actual={"address": response.value["address"]},
    )
    env.record_response(handle, response, monitor_name=monitor_name)
    env.complete(handle)
    await _assert_no_event(
        env, (f"l2_ch{channel}_c_monitor", f"l2_ch{channel}_e_monitor"), 8
    )
    peer_snapshot = (await env.snapshot()).value[f"l2_ch{1 - channel}_monitor"]
    assert peer_snapshot["a"]["valid"] == 0
    assert peer_snapshot["c"]["valid"] == 0
    assert peer_snapshot["e"]["valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


async def _random_dual_channel_case(env, request, expected_channel: int):
    rng = _rng(request, f"S-DUAL-CH{expected_channel}")
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    paddr = _line_addr_channel(rng, expected_channel, 0x10000, 0x20000)
    load = minimal_load_request(
        lane=0,
        vaddr=paddr,
        vaddr_dup=paddr,
        mask=0xFF,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=paddr,
        s1_paddr_dup_dcache=paddr,
    )
    handle = await env.send_load(0, load)
    assert handle.offered and handle.accepted
    observed = await env.recv("load_0_req_monitor")
    env.check(expected=load.to_bits(), actual=observed.value)
    other = 1 - expected_channel
    expected_name = f"l2_ch{expected_channel}_a_monitor"
    other_name = f"l2_ch{other}_a_monitor"
    tasks = {
        expected_name: asyncio.create_task(env.monitors[expected_name].recv()),
        other_name: asyncio.create_task(env.monitors[other_name].recv()),
    }
    acquire = None
    try:
        for _ in range(128):
            if tasks[other_name].done():
                raise AssertionError(
                    f"unexpected A acquire on idle channel {other}: "
                    f"{tasks[other_name].result()}"
                )
            if tasks[expected_name].done():
                acquire = tasks[expected_name].result()
                break
            await env.wait_cycles(1)
        assert acquire is not None, (
            f"no A acquire on channel {expected_channel} within 128 cycles"
        )
    finally:
        await _cancel_tasks(tasks)
    env.check(
        expected={
            "address": paddr & ~0x3F,
            "user_vaddr": (paddr >> 6) & ((1 << 44) - 1),
        },
        actual={
            "address": acquire.value["address"],
            "user_vaddr": acquire.value["user_vaddr"],
        },
    )
    assert 0 <= acquire.value["user_alias"] < 4
    grant = L2DRequest(
        opcode=5,
        param=0,
        size=5,
        source=acquire.value["source"],
        sink=rng.randrange(0, 1 << 10),
        denied=0,
        echo_isKeyword=0,
        data=_rand256(rng),
        corrupt=0,
    )
    grant_handle = await env.send_l2_d(expected_channel, grant)
    assert grant_handle.accepted
    grant_observed = await env.recv(f"l2_ch{expected_channel}_d_monitor")
    env.check(expected=grant.to_bits(), actual=grant_observed.value)
    _, finish = await _wait_event(
        env, (f"l2_ch{expected_channel}_e_monitor",), 128
    )
    env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
    env.complete(grant_handle)
    env.complete(handle, response_required=False)
    await _assert_no_event(
        env,
        (
            f"l2_ch{other}_a_monitor",
            f"l2_ch{other}_c_monitor",
            f"l2_ch{other}_e_monitor",
        ),
        16,
    )
    peer_snapshot = (await env.snapshot()).value[f"l2_ch{other}_monitor"]
    assert peer_snapshot["a"]["valid"] == 0
    assert peer_snapshot["c"]["valid"] == 0
    assert peer_snapshot["e"]["valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-DUAL-CH0")
async def test_random_s_dual_ch0(env, request):
    await _random_dual_channel_case(env, request, 0)


@pytest.mark.random
@pytest.mark.scenario("S-DUAL-CH1")
async def test_random_s_dual_ch1(env, request):
    await _random_dual_channel_case(env, request, 1)


@pytest.mark.random
@pytest.mark.scenario("S-PREFETCH-REQ")
async def test_random_s_prefetch_req(env, request):
    rng = _rng(request, "S-PREFETCH-REQ")
    await _reset_to_idle(env)
    vaddr = (1 << 49) | rng.getrandbits(49)
    if (vaddr & 0x3F) == 0:
        vaddr |= rng.randrange(1, 0x3F)
    paddr = vaddr & ((1 << 48) - 1)
    prefetch = minimal_prefetch_request(
        paddr=paddr, vaddr=vaddr, pf_source_value=rng.randrange(0, 8)
    )
    handle = await env.send_prefetch(prefetch)
    assert handle.offered and handle.accepted
    observed = await env.recv("prefetch_req_monitor")
    env.check(expected=prefetch.to_bits(), actual=observed.value)
    env.complete(handle)
    await _assert_no_event(env, ("prefetch_req_monitor",), 4)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.random
@pytest.mark.scenario("S-PREFETCH-HINT-LEVEL")
async def test_random_s_prefetch_hint_level(env, request):
    rng = _rng(request, "S-PREFETCH-HINT-LEVEL")
    wrapper_text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    assert not re.search(
        r"\b(?:input|output)\s+(?:\[[^\]]+\]\s+)?"
        r"io_(?:l2_hint_\w+|l2_pf_store_only|pf_ctrl_\w+|sms_agt_evict_req_\w+)_ready\b",
        wrapper_text,
    )
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    all_combos = [
        (v0, v1, so) for v0 in (0, 1) for v1 in (0, 1) for so in (0, 1)
    ]
    combos = rng.sample(all_combos, 4)
    for hint0_valid, hint1_valid, store_only in combos:
        hint0 = {
            "valid": hint0_valid,
            "bits": {"sourceId": rng.randrange(0, 16)},
        }
        hint1 = {
            "valid": hint1_valid,
            "bits": {"sourceId": rng.randrange(0, 16)},
        }
        await env.drivers["l2_hint_0_drive"].send(hint0)
        await env.drivers["l2_hint_1_drive"].send(hint1)
        await env.drivers["pf_store_only_drive"].send({"pf_store_only": store_only})
        await env.wait_cycles(2)
        samples = []
        for _ in range(3):
            samples.append(
                {
                    "pf_ctrl_0": _sample_group(env, "pf_ctrl_0_monitor"),
                    "pf_ctrl_1": _sample_group(env, "pf_ctrl_1_monitor"),
                    "sms_agt_evict": _sample_group(env, "sms_agt_evict_monitor"),
                    "l2_ch0": _sample_group(env, "l2_ch0_monitor"),
                    "l2_ch1": _sample_group(env, "l2_ch1_monitor"),
                }
            )
            await env.wait_cycles(1)
        for sample in samples:
            for key in ("pf_ctrl_0", "pf_ctrl_1"):
                ctrl = sample[key]
                assert ctrl["enable"] in (0, 1)
                assert ctrl["confidence"] in (0, 1)
            evict = sample["sms_agt_evict"]
            assert evict["valid"] in (0, 1)
            assert 0 <= evict["bits"]["vaddr"] < (1 << 50)
            for key in ("l2_ch0", "l2_ch1"):
                assert sample[key]["a"]["valid"] in (0, 1)
                assert sample[key]["c"]["valid"] in (0, 1)
        assert all(sample == samples[0] for sample in samples), (
            "held-level outputs changed while hint levels were held"
        )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
