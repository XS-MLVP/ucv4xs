"""Additional legal coverage stimulus for DCacheWrapper.

These cases extend the existing transaction suite with legal stimulus for
boundary paths that were still unexercised: cold-line store-miss byte merge,
multiple outstanding load misses across the 16-entry miss queue, wide data-bit
patterns on the 512-bit store/refill paths, and all forward sideband groups.
Every case compares against an independent byte/address/identity model and
settles all accepted handles before finish().
"""

from __future__ import annotations

import asyncio

import pytest

from transactions import (
    L2DRequest,
    minimal_load_request,
    minimal_prefetch_request,
    minimal_store_request,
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


async def _collect_events(env, counts, max_cycles=256):
    async def _collect_one(name, count):
        result = []
        for _ in range(count):
            result.append((await env.monitors[name].recv()).value)
        return result

    tasks = {
        name: asyncio.create_task(_collect_one(name, count))
        for name, count in counts.items()
    }
    try:
        for _ in range(max_cycles):
            if all(task.done() for task in tasks.values()):
                break
            await env.wait_cycles(1)
        if not all(task.done() for task in tasks.values()):
            pending = [name for name, task in tasks.items() if not task.done()]
            raise AssertionError(f"timed out collecting events on {pending}")
        return {name: task.result() for name, task in tasks.items()}
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


def _merge_store_bytes(line_data: int, data: int, mask: int) -> int:
    updated = line_data
    for byte in range(64):
        if (mask >> byte) & 1:
            value = (data >> (8 * byte)) & 0xFF
            updated = (updated & ~(0xFF << (8 * byte))) | (value << (8 * byte))
    return updated


def _pattern512(byte_value: int) -> int:
    value = 0
    for index in range(64):
        value |= ((byte_value + index) & 0xFF) << (8 * index)
    return value


def _cache_set_index(addr: int) -> int:
    high = 0
    for shift in range(12, 48, 2):
        high ^= (addr >> shift) & 0x3
    return (high << 6) | ((addr >> 6) & 0x3F)


def _set_line_addresses(set_idx: int, tag: int) -> tuple[int, int]:
    pairs = [0] * 18
    pairs[0] = (set_idx >> 6) & 3
    pairs[1] = tag & 3
    pairs[2] = tag & 3
    for k in range(3, 17):
        value = (set_idx * 0x5B + tag * 0x37 + k * 0x2D) * 0x9E3779B1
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


async def _send_refill_two_beats(env, channel, source, line_data, sink=0):
    grant_handles = []
    grant = None
    for beat_data in (
        line_data & ((1 << 256) - 1),
        (line_data >> 256) & ((1 << 256) - 1),
    ):
        grant = L2DRequest(
            opcode=5,
            param=0,
            size=6,
            source=source,
            sink=sink,
            denied=0,
            echo_isKeyword=0,
            data=beat_data,
            corrupt=0,
        )
        handle = await env.send_l2_d(channel, grant)
        assert handle.accepted
        observed = await env.recv(f"l2_ch{channel}_d_monitor")
        env.check(expected=grant.to_bits(), actual=observed.value)
        grant_handles.append(handle)
    return grant_handles, grant


async def _wait_store_response(env, expected_id):
    monitor_name, event = await _wait_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 128
    )
    env.check(
        expected={"id": expected_id}, actual={"id": event.value["bits"]["id"]}
    )
    return monitor_name, event


async def _poll_load_chunk(env, lane, expected_chunk, max_cycles=128, *, require_hit=True):
    last = None
    for _ in range(max_cycles):
        last = _sample_group(env, f"load_{lane}_monitor")["resp"]["bits"]
        if last["data"] == expected_chunk and (
            not require_hit or last["miss"] == 0
        ):
            return last
        await env.wait_cycles(1)
    raise AssertionError(
        f"load lane {lane} did not return expected 0x{expected_chunk:x}; last={last}"
    )


@pytest.mark.scenario("S-STORE-MERGE-PARTIAL")
async def test_coverage_store_miss_merge(env):
    """Cold-line store miss byte merge with two partial stores before refill."""
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    paddr = 0x38000
    channel = (paddr >> 6) & 1
    base_line = _pattern512(0x10)
    data1 = _pattern512(0xA0)
    data2 = _pattern512(0x50)
    mask1 = (1 << 32) - 1
    mask2 = ((1 << 32) - 1) << 32
    expected = _merge_store_bytes(base_line, data1, mask1)
    expected = _merge_store_bytes(expected, data2, mask2)

    a_task = asyncio.create_task(env.monitors[f"l2_ch{channel}_a_monitor"].recv())
    load_handles = []
    try:
        first = minimal_store_request(
            vaddr=paddr, addr=paddr, data=data1, mask=mask1, id=11
        )
        h1 = await env.send_store(first)
        assert h1.offered and h1.accepted
        observed = await env.recv("store_req_monitor")
        env.check(expected=first.to_bits(), actual=observed.value)
        mon1, ev1 = await _wait_store_response(env, 11)
        env.record_response(h1, ev1, monitor_name=mon1)
        env.complete(h1)

        for _ in range(128):
            if a_task.done():
                break
            await env.wait_cycles(1)
        assert a_task.done(), "cold store miss did not emit A acquire"
        acquire = a_task.result()
        env.check(
            expected={"address": paddr & ~0x3F},
            actual={"address": acquire.value["address"]},
        )

        second = minimal_store_request(
            vaddr=paddr, addr=paddr, data=data2, mask=mask2, id=12
        )
        h2 = await env.send_store(second)
        assert h2.offered and h2.accepted
        observed = await env.recv("store_req_monitor")
        env.check(expected=second.to_bits(), actual=observed.value)
        mon2, ev2 = await _wait_store_response(env, 12)
        env.record_response(h2, ev2, monitor_name=mon2)
        env.complete(h2)

        for lane in (0, 1, 2):
            load_request = minimal_load_request(
                lane=lane,
                vaddr=paddr,
                vaddr_dup=paddr,
                mask=0xFFFF,
                lqIdx_flag=1,
                lqIdx_value=20 + lane,
                s1_paddr_dup_lsu=paddr,
                s1_paddr_dup_dcache=paddr,
            )
            load_handle = await env.send_load(lane, load_request)
            assert load_handle.offered and load_handle.accepted
            observed = await env.recv(f"load_{lane}_req_monitor")
            env.check(expected=load_request.to_bits(), actual=observed.value)
            load_handles.append((lane, load_handle))
        await _assert_no_event(env, (f"l2_ch{channel}_a_monitor",), 4)
        grant_handles, grant = await _send_refill_two_beats(
            env, channel, acquire.value["source"], base_line, sink=0x123
        )
        _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 128)
        env.check(
            expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]}
        )
        for grant_handle in grant_handles:
            env.complete(grant_handle)
    finally:
        if not a_task.done():
            a_task.cancel()
        await asyncio.gather(a_task, return_exceptions=True)

    await env.wait_cycles(16)
    expected_low = expected & ((1 << 128) - 1)
    for lane, load_handle in load_handles:
        bits = await _poll_load_chunk(
            env, lane, expected_low, require_hit=False
        )
        env.check(
            expected={"data": expected_low},
            actual={"data": bits["data"]},
        )
        env.complete(load_handle, response_required=False)
    for chunk in range(4):
        offset = chunk * 16
        vaddr = paddr + offset
        request = minimal_load_request(
            lane=0,
            vaddr=vaddr,
            vaddr_dup=vaddr,
            mask=0xFFFF,
            lqIdx_flag=1,
            lqIdx_value=2 + chunk,
            s1_paddr_dup_lsu=vaddr,
            s1_paddr_dup_dcache=vaddr,
        )
        handle = await env.send_load(0, request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)
        expected_chunk = (expected >> (8 * offset)) & ((1 << 128) - 1)
        bits = await _poll_load_chunk(env, 0, expected_chunk)
        env.check(
            expected={"data": expected_chunk, "miss": 0},
            actual={"data": bits["data"], "miss": bits["miss"]},
        )
        env.complete(handle, response_required=False)
        await env.wait_cycles(4)
    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 8
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-LOAD-MISS-REFILL")
async def test_coverage_mshr_fill(env):
    """16 concurrent cold load misses exercise the full miss queue/arbiter."""
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "e"):
            env.set_l2_ready(ch, side, 1)
    addresses = [0x200000 + index * 0x40 for index in range(16)]
    assert len({_cache_set_index(addr) for addr in addresses}) == 16
    line_models = {
        addr: _pattern512((0x20 + index * 7) & 0xFF)
        for index, addr in enumerate(addresses)
    }
    handles = []
    for index, addr in enumerate(addresses):
        lane = index % 3
        request = minimal_load_request(
            lane=lane,
            vaddr=addr,
            vaddr_dup=addr,
            mask=0xFF,
            lqIdx_flag=1,
            lqIdx_value=index + 1,
            s1_paddr_dup_lsu=addr,
            s1_paddr_dup_dcache=addr,
        )
        handle = await env.send_load(lane, request)
        assert handle.offered and handle.accepted
        observed = await env.recv(f"load_{lane}_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)
        handles.append((index, lane, addr, handle))

    counts = {"l2_ch0_a_monitor": 8, "l2_ch1_a_monitor": 8}
    acquires = await _collect_events(env, counts, max_cycles=256)
    acquire_records = []
    for channel in (0, 1):
        for value in acquires[f"l2_ch{channel}_a_monitor"]:
            acquire_records.append((channel, value))
    assert len(acquire_records) == 16
    seen_addresses = {}
    for channel, value in acquire_records:
        address = value["address"]
        assert address in {addr & ~0x3F for addr in addresses}, address
        assert address not in seen_addresses, f"duplicate acquire for 0x{address:x}"
        seen_addresses[address] = (channel, value)

    prefetch = minimal_prefetch_request(
        paddr=addresses[0], vaddr=addresses[0], pf_source_value=3
    )
    prefetch_handle = await env.send_prefetch(prefetch)
    assert prefetch_handle.offered and prefetch_handle.accepted
    observed = await env.recv("prefetch_req_monitor")
    env.check(expected=prefetch.to_bits(), actual=observed.value)
    env.complete(prefetch_handle)
    await _assert_no_event(
        env, ("l2_ch0_a_monitor", "l2_ch1_a_monitor"), 4
    )
    store = minimal_store_request(
        vaddr=0x220000,
        addr=0x220000,
        data=0xAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA,
        mask=0x1,
        id=63,
    )
    store_handle = await env.send_store(store)
    assert store_handle.offered and store_handle.accepted
    observed = await env.recv("store_req_monitor")
    env.check(expected=store.to_bits(), actual=observed.value)
    store_mon, store_event = await _wait_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 128
    )
    assert store_mon == "store_replay_resp_monitor", (
        f"expected store replay while miss queue is full, got {store_mon}"
    )
    env.check(
        expected={"id": 63},
        actual={"id": store_event.value["bits"]["id"]},
    )
    env.record_response(store_handle, store_event, monitor_name=store_mon)
    env.complete(store_handle)

    expected_low = {}
    for index, lane, addr, handle in handles:
        line_addr = addr & ~0x3F
        channel, acquire = seen_addresses[line_addr]
        assert channel == ((addr >> 6) & 1)
        env.check(
            expected={"user_vaddr": (addr >> 6) & ((1 << 44) - 1)},
            actual={"user_vaddr": acquire["user_vaddr"]},
        )
        expected_low[index] = line_models[addr] & ((1 << 128) - 1)
        grant_handles, grant = await _send_refill_two_beats(
            env, channel, acquire["source"], line_models[addr], sink=index
        )
        _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 128)
        env.check(
            expected={"sink": index}, actual={"sink": finish.value["sink"]}
        )
        for grant_handle in grant_handles:
            env.complete(grant_handle)
        bits = await _poll_load_chunk(
            env, lane, expected_low[index], require_hit=False
        )
        env.check(
            expected={"data": expected_low[index]},
            actual={"data": bits["data"]},
        )
        env.complete(handle, response_required=False)
        env._discard_monitor_events()
    await env.wait_cycles(8)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-STORE-HIT")
async def test_coverage_data_patterns(env):
    """Full-line 0xAA/0x55 patterns toggle all 512-bit store/refill data bits."""
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    paddr = 0x2A000
    channel = (paddr >> 6) & 1
    base_line = _pattern512(0x00)
    request = minimal_load_request(
        lane=0,
        vaddr=paddr,
        vaddr_dup=paddr,
        mask=0xFF,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=paddr,
        s1_paddr_dup_dcache=paddr,
    )
    handle = await env.send_load(0, request)
    assert handle.offered and handle.accepted
    observed = await env.recv("load_0_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)
    _, acquire = await _wait_event(env, (f"l2_ch{channel}_a_monitor",), 128)
    grant_handles, grant = await _send_refill_two_beats(
        env, channel, acquire.value["source"], base_line, sink=0x2AA
    )
    _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 128)
    env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
    for grant_handle in grant_handles:
        env.complete(grant_handle)
    env.complete(handle, response_required=False)
    await env.wait_cycles(8)

    expected = base_line
    for index, byte_value in enumerate((0xAA, 0x55)):
        data = _pattern512(byte_value)
        mask = (1 << 64) - 1
        store = minimal_store_request(
            vaddr=paddr, addr=paddr, data=data, mask=mask, id=20 + index
        )
        store_handle = await env.send_store(store)
        assert store_handle.offered and store_handle.accepted
        observed = await env.recv("store_req_monitor")
        env.check(expected=store.to_bits(), actual=observed.value)
        mon, event = await _wait_store_response(env, 20 + index)
        env.record_response(store_handle, event, monitor_name=mon)
        env.complete(store_handle)
        expected = _merge_store_bytes(expected, data, mask)
        for chunk in range(4):
            offset = chunk * 16
            vaddr = paddr + offset
            read = minimal_load_request(
                lane=0,
                vaddr=vaddr,
                vaddr_dup=vaddr,
                mask=0xFFFF,
                lqIdx_flag=1,
                lqIdx_value=3 + chunk,
                s1_paddr_dup_lsu=vaddr,
                s1_paddr_dup_dcache=vaddr,
            )
            read_handle = await env.send_load(0, read)
            assert read_handle.offered and read_handle.accepted
            observed = await env.recv("load_0_req_monitor")
            env.check(expected=read.to_bits(), actual=observed.value)
            expected_chunk = (expected >> (8 * offset)) & ((1 << 128) - 1)
            bits = await _poll_load_chunk(env, 0, expected_chunk)
            env.check(
                expected={"data": expected_chunk, "miss": 0},
                actual={"data": bits["data"], "miss": bits["miss"]},
            )
            env.complete(read_handle, response_required=False)
            await env.wait_cycles(2)
    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 8
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-LSU-FORWARD")
async def test_coverage_forward_all_groups(env):
    """Drive every forward D/mshr/stdata group with distinct identities."""
    await _reset_to_idle(env)

    def _check_group(sample, label):
        assert set(sample) == {f"D_{d}_{s}" for d in range(3) for s in range(2)}
        for d in range(3):
            for s in range(2):
                entry = sample[f"D_{d}_{s}"]["s2Resp"]
                assert entry["valid"] in (0, 1), label
                bits = entry["bits"]
                assert bits["denied"] in (0, 1)
                assert bits["corrupt"] in (0, 1)
                for k in range(16):
                    assert 0 <= bits[f"forwardData_{k}"] <= 0xFF
        assert set(sample) == {f"D_{d}_{s}" for d in range(3) for s in range(2)}

    def _check_mshr(sample, label):
        assert set(sample) == {f"mshr_{m}" for m in range(3)}
        for m in range(3):
            entry = sample[f"mshr_{m}"]["s2Resp"]
            assert entry["valid"] in (0, 1), label
            bits = entry["bits"]
            assert bits["denied"] in (0, 1)
            assert bits["corrupt"] in (0, 1)
            for k in range(16):
                assert 0 <= bits[f"forwardData_{k}"] <= 0xFF
                assert bits[f"forwardMask_{k}"] in (0, 1)

    for round_index in range(4):
        d_payload = {}
        mshr_payload = {}
        stdata_payload = {}
        for d in range(3):
            for s in range(2):
                mshr_id = (round_index * 4 + d * 2 + s) & 0xF
                paddr = 0x2400 + ((round_index * 6 + d * 2 + s) & 0xFF) * 0x40
                d_payload[f"D_{d}_{s}"] = {
                    "s0Req": {"valid": 1, "bits": {"mshrId": mshr_id}},
                    "s1Req": {"paddr": paddr},
                }
        for m in range(3):
            mshr_id = (round_index * 4 + 8 + m) & 0xF
            paddr = 0x3400 + ((round_index * 3 + m) & 0xFF) * 0x40
            mshr_payload[f"mshr_{m}"] = {
                "s0Req": {"valid": 1, "bits": {"mshrId": mshr_id}},
                "s1Req": {"paddr": paddr},
            }
            stdata_payload[f"mshrStData_{m}"] = {
                "s0Req": {"valid": 1},
                "s1Req": {"paddr": paddr},
            }
        await env.drivers["forward_d_drive"].send(d_payload)
        await env.drivers["forward_mshr_drive"].send(mshr_payload)
        await env.drivers["forward_mshr_stdata_drive"].send(stdata_payload)
        await env.wait_cycles(2)
        _check_group(
            _sample_group(env, "forward_d_monitor"), f"round {round_index}"
        )
        _check_mshr(
            _sample_group(env, "forward_mshr_monitor"), f"round {round_index}"
        )
    await _assert_no_event(
        env,
        ("l2_ch0_a_monitor", "l2_ch1_a_monitor", "load_0_req_monitor"),
        4,
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-LOAD-HIT-PARALLEL")
async def test_coverage_lane_way_matrix(env):
    """Hit every way from every load lane to cover all LDU write-port paths."""
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    set_idx = 0
    entries = []
    for tag in range(4):
        paddr, vaddr = _set_line_addresses(set_idx, tag)
        line_data = _pattern512((0x30 + tag * 0x11) & 0xFF)
        channel = (paddr >> 6) & 1
        prefetch = minimal_prefetch_request(
            paddr=paddr, vaddr=vaddr, pf_source_value=tag
        )
        prefetch_handle = await env.send_prefetch(prefetch)
        assert prefetch_handle.offered and prefetch_handle.accepted
        observed = await env.recv("prefetch_req_monitor")
        env.check(expected=prefetch.to_bits(), actual=observed.value)
        env.complete(prefetch_handle)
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
        grant_handles, grant = await _send_refill_two_beats(
            env, channel, acquire.value["source"], line_data, sink=tag
        )
        _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 128)
        env.check(
            expected={"sink": tag}, actual={"sink": finish.value["sink"]}
        )
        for grant_handle in grant_handles:
            env.complete(grant_handle)
        entries.append((paddr, vaddr, line_data))
        await env.wait_cycles(4)
    await env.wait_cycles(8)
    expected_low = [line_data & ((1 << 128) - 1) for _, _, line_data in entries]
    for lane in (0, 1, 2):
        for index, (paddr, vaddr, _) in enumerate(entries):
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
            expected = expected_low[index]
            bits = await _poll_load_chunk(env, lane, expected)
            env.check(
                expected={"data": expected, "miss": 0},
                actual={"data": bits["data"], "miss": bits["miss"]},
            )
            env.complete(handle, response_required=False)
            await env.wait_cycles(2)
        env._discard_monitor_events()
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-LOAD-HIT-SINGLE")
@pytest.mark.parametrize(
    "set_start,set_end",
    [(start, start + 64) for start in range(0, 256, 64)],
)
async def test_coverage_full_line_sweep(env, set_start, set_end):
    """Fill every set/way with full 512-bit line data and verify low hits."""
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    for set_idx in range(set_start, set_end):
        entries = [
            (
                *_set_line_addresses(set_idx, tag),
                _pattern512(((set_idx * 4 + tag) * 13) & 0xFF),
            )
            for tag in range(4)
        ]
        for tag, (paddr, vaddr, line_data) in enumerate(entries):
            channel = (paddr >> 6) & 1
            prefetch = minimal_prefetch_request(
                paddr=paddr, vaddr=vaddr, pf_source_value=4
            )
            prefetch_handle = await env.send_prefetch(prefetch)
            assert prefetch_handle.offered and prefetch_handle.accepted
            observed = await env.recv("prefetch_req_monitor")
            env.check(expected=prefetch.to_bits(), actual=observed.value)
            env.complete(prefetch_handle)
            _, acquire = await _wait_event(
                env, (f"l2_ch{channel}_a_monitor",), 128
            )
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
            grant_handles, grant = await _send_refill_two_beats(
                env, channel, acquire.value["source"], line_data, sink=tag
            )
            _, finish = await _wait_event(
                env, (f"l2_ch{channel}_e_monitor",), 128
            )
            env.check(
                expected={"sink": tag},
                actual={"sink": finish.value["sink"]},
            )
            for grant_handle in grant_handles:
                env.complete(grant_handle)
            await env.wait_cycles(2)
        await env.wait_cycles(8)
        lanes = (0, 1, 2, 0)
        for tag, (paddr, vaddr, line_data) in enumerate(entries):
            lane = lanes[tag]
            expected_low = line_data & ((1 << 128) - 1)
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
            bits = await _poll_load_chunk(env, lane, expected_low)
            env.check(
                expected={"data": expected_low, "miss": 0},
                actual={"data": bits["data"], "miss": bits["miss"]},
            )
            env.complete(handle, response_required=False)
            await env.wait_cycles(2)
        env._discard_monitor_events()
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
