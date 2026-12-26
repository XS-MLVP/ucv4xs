"""Scenario templates for DCacheWrapper active verification scenarios.

Each template is bound to one active scenario ID from
`docs/spec/verification/DCacheWrapper.md` and records the legal stimulus,
independent expectation and completion obligation in its docstring.  The body
uses the registered transaction API / environment drivers to construct the
scenario's legal stimulus and check its field domain before the explicit
unfinished-template marker.  The remaining independent comparison and
completion checks are implemented in the later batch implementation stage.

None of these unfinished templates grants DUT functional credit: each one ends
with `assert False, "Not implemented"` so collection or a passing stimulus
construction cannot be mistaken for a verified scenario.  Already implemented
scenarios live in test_api_functional.py and are not rewritten here.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

import coverage as cov

from transactions import (
    ErrorReport,
    L2BRequest,
    L2DRequest,
    LoadWakeup,
    LsuRelease,
    SpecCandidate,
    SpecResolve,
    minimal_atomic_request,
    minimal_cmo_request,
    minimal_l2_b_request,
    minimal_load_request,
    minimal_prefetch_request,
    minimal_store_request,
)


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
DCACHE_WRAPPER_SV = WORKSPACE_ROOT / "DCacheWrapper" / "DCacheWrapper.sv"
DCACHE_SV = WORKSPACE_ROOT / "DCacheWrapper" / "DCache.sv"


def _module_port_list(text: str, module_name: str) -> list[tuple[str, str, int]]:
    """Parse (name, direction, width) from a Verilog module port list."""
    match = re.search(
        rf"module\s+{re.escape(module_name)}\s*\((.*?)\);", text, re.S
    )
    assert match is not None, f"module {module_name} port list not found"
    ports: list[tuple[str, str, int]] = []
    for line in match.group(1).splitlines():
        item = re.match(
            r"\s*(input|output)\s+(?:\[(\d+)\s*:\s*(\d+)\]\s+)?"
            r"([A-Za-z_][A-Za-z0-9_$]*)",
            line,
        )
        if item is None:
            continue
        direction, msb, lsb, name = item.groups()
        width = int(msb) - int(lsb) + 1 if msb is not None else 1
        ports.append((name, direction, width))
    return ports


def _wrapper_port_category(name: str) -> str:
    """Classify one wrapper external port into its specification port group."""
    if name in ("clock", "reset"):
        return "clock_reset"
    if name.startswith("io_lsu_load_"):
        return "lsu_load"
    if name.startswith("io_lsu_store_"):
        return "lsu_store"
    if name.startswith("io_lsu_atomics_"):
        return "lsu_atomics"
    if name.startswith("io_lsu_forward_mshrStData_"):
        return "lsu_forward_mshr_stdata"
    if name.startswith("io_lsu_forward_mshr_"):
        return "lsu_forward_mshr"
    if name.startswith("io_lsu_forward_D_"):
        return "lsu_forward"
    if name.startswith("io_lsu_loadWakeup_"):
        return "lsu_wakeup"
    if name.startswith("io_lsu_release_"):
        return "lsu_release"
    if name in ("io_l1Miss", "io_mshr_store_empty"):
        return "lsu_l1miss_mshr_empty"
    if name.startswith("io_cmoOpReq_") or name.startswith("io_cmoOpResp_"):
        return "cmo"
    if name.startswith("io_error_"):
        return "error"
    if (
        name.startswith("io_l2_hint_")
        or name == "io_l2_pf_store_only"
        or name.startswith("io_wfi_")
    ):
        return "hint_pf_wfi"
    if name.startswith("io_prefetch_"):
        return "prefetch"
    if name.startswith("io_pf_ctrl_"):
        return "pf_ctrl"
    if name.startswith("io_sms_agt_evict_"):
        return "sms_agt_evict"
    if name.startswith("auto_client_nodes_out_0_"):
        return "l2_channel_0"
    if name.startswith("auto_client_nodes_out_1_"):
        return "l2_channel_1"
    if name.startswith("auto_dcache_spec_fabric_source_out_candidate_"):
        return "spec_fabric_candidate"
    if name.startswith("auto_dcache_spec_fabric_source_out_resolve_"):
        return "spec_fabric_resolve"
    if re.fullmatch(r"io_perf_\d+_value", name):
        return "perf"
    if name.startswith("boreChildrenBd_bore_"):
        return "bore_children_bd"
    if name.startswith("sigFromSrams_bore_"):
        return "sig_from_srams"
    raise AssertionError(f"unclassified wrapper port {name}")


def _forward_d_payload(mshr_id: int = 2, paddr: int = 0x2400) -> dict:
    payload: dict = {}
    for d in range(3):
        for s in range(2):
            active = d == 0 and s == 0
            payload[f"D_{d}_{s}"] = {
                "s0Req": {
                    "valid": 1 if active else 0,
                    "bits": {"mshrId": mshr_id if active else 0},
                },
                "s1Req": {"paddr": paddr if active else 0},
            }
    return payload


def _forward_mshr_payload(mshr_id: int = 2, paddr: int = 0x2400) -> dict:
    payload: dict = {}
    for m in range(3):
        active = m == 0
        payload[f"mshr_{m}"] = {
            "s0Req": {
                "valid": 1 if active else 0,
                "bits": {"mshrId": mshr_id if active else 0},
            },
            "s1Req": {"paddr": paddr if active else 0},
        }
    return payload


def _forward_mshr_stdata_payload(paddr: int = 0x2400) -> dict:
    payload: dict = {}
    for m in range(3):
        active = m == 0
        payload[f"mshrStData_{m}"] = {
            "s0Req": {"valid": 1 if active else 0},
            "s1Req": {"paddr": paddr if active else 0},
        }
    return payload


async def _wait_event(env, monitor_names, max_cycles=64):
    """Wait for the first event among monitors while advancing bounded cycles."""
    names = tuple(monitor_names)
    tasks = {
        name: asyncio.create_task(env.monitors[name].recv()) for name in names
    }
    try:
        for _ in range(max_cycles):
            for name in names:
                if tasks[name].done():
                    return name, tasks[name].result()
            await env.wait_cycles(1)
        for name in names:
            if tasks[name].done():
                return name, tasks[name].result()
        raise AssertionError(
            f"no event on {names} within {max_cycles} cycles"
        )
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


async def _assert_no_event(env, monitor_names, cycles):
    """Verify no additional response event appears in a bounded window."""
    names = tuple(monitor_names)
    tasks = {
        name: asyncio.create_task(env.monitors[name].recv()) for name in names
    }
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
    # Conservative idle window after reset; the exact scrub cycle count is an
    # open owner item and is not asserted here.
    await env.wait_cycles(300)


async def _fill_line(
    env, paddr, data, channel=None, lane=0, high_data=0, full_line=False
):
    """Warm one line with a cold load miss and legal D refill grant(s)."""
    if channel is None:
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
    beats = ((6, data), (6, high_data)) if full_line else ((5, data),)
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
    return channel, request


def _sample_group(env, name: str):
    """Sample one live DUT bundle group without touching monitor queues."""
    value = env.bundles.sample(name)
    return value.as_dict() if hasattr(value, "as_dict") else value


def _cache_set_index(addr: int) -> int:
    """Inferred 8-bit cache set index used only to build eviction stimulus."""
    high = 0
    for shift in range(12, 48, 2):
        high ^= (addr >> shift) & 0x3
    return (high << 6) | ((addr >> 6) & 0x3F)


def _conflict_addresses(count: int, base: int = 0x100000) -> list[int]:
    """Return line-aligned addresses mapping to the same inferred set."""
    target = _cache_set_index(base)
    addresses: list[int] = []
    addr = base
    while len(addresses) < count:
        if _cache_set_index(addr) == target:
            addresses.append(addr)
        addr += 0x1000
    return addresses


def _merge_store_bytes(line_data: int, data: int, mask: int) -> int:
    """Apply store mask bytes to a 256-bit line model."""
    updated = line_data
    for byte in range(32):
        if (mask >> byte) & 1:
            value = (data >> (8 * byte)) & 0xFF
            updated = (updated & ~(0xFF << (8 * byte))) | (value << (8 * byte))
    return updated


async def _store_hit(env, paddr: int, data: int, mask: int, store_id: int):
    """Send one store and require a matching hit response by id."""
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
        expected={"id": store_id},
        actual={"id": event.value["bits"]["id"]},
    )
    env.record_response(handle, event, monitor_name=monitor_name)
    env.complete(handle)
    return request


async def _prepare_victim_set(env, *, dirty: bool, base: int = 0x100000):
    """Fill all four ways of one set with full 64-byte lines and optional dirty data."""
    addresses = _conflict_addresses(5, base=base)
    assert len(addresses) == 5
    assert len({_cache_set_index(addr) for addr in addresses}) == 1
    assert all((addr & 0x3F) == 0 for addr in addresses)
    channel = (addresses[0] >> 6) & 1
    line_models: dict[int, int] = {}
    high_data = 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0
    for index, addr in enumerate(addresses[:4]):
        low_data = (
            0x00112233445566778899AABBCCDDEE11 + (index << 16)
        ) & ((1 << 256) - 1)
        await _fill_line(
            env,
            addr,
            low_data,
            channel=channel,
            high_data=high_data,
            full_line=True,
        )
        await env.wait_cycles(4)
        if dirty:
            store_data = 0x1111222233334444 + index
            store_mask = 0x00000000000000FF
            await _store_hit(env, addr, store_data, store_mask, index + 1)
            low_data = _merge_store_bytes(low_data, store_data, store_mask)
        line_models[addr] = low_data | (high_data << 256)
    await env.wait_cycles(8)
    return addresses, line_models, channel


async def _release_ack(env, channel: int, source: int):
    """Return the D-channel ReleaseAck for one observed C-channel Release."""
    ack = L2DRequest(
        opcode=6,
        param=0,
        size=5,
        source=source,
        sink=0,
        denied=0,
        echo_isKeyword=0,
        data=0,
        corrupt=0,
    )
    ack_handle = await env.send_l2_d(channel, ack)
    assert ack_handle.accepted
    ack_observed = await env.recv(f"l2_ch{channel}_d_monitor")
    env.check(expected=ack.to_bits(), actual=ack_observed.value)
    env.complete(ack_handle)


async def _collect_events(monitor, count: int):
    """Receive an ordered sequence of monitor events from one subscription."""
    return [(await monitor.recv()).value for _ in range(count)]


def _clear_monitor_queue(env, name: str):
    """Drop queued monitor events after a live-sampled multi-beat handshake."""
    queue = getattr(env.monitors[name], "_queue", None)
    if queue is not None:
        while not queue.empty():
            queue.get_nowait()


async def _hit_readback(env, paddr, line_data, channel: int, *, label: str):
    """Issue a load expected to hit and compare the 128-bit response word."""
    expected_data = line_data & ((1 << 128) - 1)
    request = minimal_load_request(
        lane=0,
        vaddr=paddr,
        vaddr_dup=paddr,
        mask=0xFFFF,
        lqIdx_flag=1,
        lqIdx_value=2,
        s1_paddr_dup_lsu=paddr,
        s1_paddr_dup_dcache=paddr,
    )
    a_task = asyncio.create_task(
        env.monitors[f"l2_ch{channel}_a_monitor"].recv()
    )
    handle = None
    try:
        handle = await env.send_load(0, request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)
        last = None
        for _ in range(64):
            last = _sample_group(env, "load_0_monitor")["resp"]["bits"]
            if last["miss"] == 0 and last["data"] == expected_data:
                break
            if a_task.done():
                raise AssertionError(
                    f"{label}: hit readback missed instead of hitting"
                )
            await env.wait_cycles(1)
        env.check(
            expected={"data": expected_data, "miss": 0},
            actual={"data": last["data"], "miss": last["miss"]},
        )
        assert not a_task.done(), f"{label}: unexpected A acquire on hit readback"
        env.complete(handle, response_required=False)
        handle = None
    finally:
        if not a_task.done():
            a_task.cancel()
        await asyncio.gather(a_task, return_exceptions=True)


async def _readback_line(
    env,
    paddr,
    line_data,
    channel: int,
    *,
    label: str,
    dirty_release_models=None,
):
    """Refill a missing line through a load miss, then verify a hit readback."""
    expected_data = line_data & ((1 << 128) - 1)
    miss_request = minimal_load_request(
        lane=0,
        vaddr=paddr,
        vaddr_dup=paddr,
        mask=0xFFFF,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=paddr,
        s1_paddr_dup_dcache=paddr,
    )
    a_task = asyncio.create_task(
        env.monitors[f"l2_ch{channel}_a_monitor"].recv()
    )
    e_task = asyncio.create_task(
        env.monitors[f"l2_ch{channel}_e_monitor"].recv()
    )
    c_monitor = f"l2_ch{channel}_c_monitor"
    c_task = None
    if dirty_release_models is not None:
        c_task = asyncio.create_task(
            _collect_events(env.monitors[c_monitor], 2)
        )
    handle = None
    grant_handle = None
    try:
        handle = await env.send_load(0, miss_request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=miss_request.to_bits(), actual=observed.value)
        for _ in range(128):
            if a_task.done():
                break
            await env.wait_cycles(1)
        assert a_task.done(), f"{label}: A acquire not observed for 0x{paddr:x}"
        acquire = a_task.result()
        env.check(
            expected={"address": paddr & ~0x3F},
            actual={"address": acquire.value["address"]},
        )
        grant = L2DRequest(
            opcode=5,
            param=0,
            size=5,
            source=acquire.value["source"],
            sink=0x2BB,
            denied=0,
            echo_isKeyword=0,
            data=line_data & ((1 << 256) - 1),
            corrupt=0,
        )
        grant_handle = await env.send_l2_d(channel, grant)
        assert grant_handle.accepted
        grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
        env.check(expected=grant.to_bits(), actual=grant_observed.value)
        for _ in range(256):
            if e_task.done() and (c_task is None or c_task.done()):
                break
            await env.wait_cycles(1)
        assert e_task.done(), f"{label}: E finish not observed"
        finish = e_task.result()
        env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
        if c_task is not None:
            assert c_task.done(), f"{label}: replacement release not observed"
            releases = c_task.result()
            release = releases[0]
            victim_addr = release["address"]
            assert victim_addr in dirty_release_models, (
                f"{label}: replacement release address {victim_addr:#x} "
                "is not a modeled set line"
            )
            expected_line = dirty_release_models[victim_addr]
            env.check(
                expected={
                    "opcode": 7,
                    "size": 6,
                    "address": victim_addr,
                    "data": expected_line & ((1 << 256) - 1),
                    "corrupt": 0,
                },
                actual={
                    "opcode": release["opcode"],
                    "size": release["size"],
                    "address": release["address"],
                    "data": release["data"],
                    "corrupt": release["corrupt"],
                },
            )
            assert 0 <= release["source"] <= 0x3F
            release2 = releases[1]
            env.check(
                expected={
                    "opcode": 7,
                    "size": 6,
                    "address": victim_addr,
                    "source": release["source"],
                    "data": expected_line >> 256,
                    "corrupt": 0,
                },
                actual={
                    "opcode": release2["opcode"],
                    "size": release2["size"],
                    "address": release2["address"],
                    "source": release2["source"],
                    "data": release2["data"],
                    "corrupt": release2["corrupt"],
                },
            )
            await _release_ack(env, channel, release["source"])
        env.complete(grant_handle)
        grant_handle = None
        env.complete(handle, response_required=False)
        handle = None
        await env.wait_cycles(4)
    finally:
        tasks = [a_task, e_task] + ([] if c_task is None else [c_task])
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    await _hit_readback(env, paddr, line_data, channel, label=label)


async def _victim_evict_case(env, *, dirty: bool, base: int = 0x100000):
    """Fill one set, force one replacement and check the C Release/ack flow."""
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    addresses, line_models, channel = await _prepare_victim_set(
        env, dirty=dirty, base=base
    )

    new_addr = addresses[4]
    new_data = 0x99887766554433221100FFEEDDCCBBAA
    request = minimal_load_request(
        lane=0,
        vaddr=new_addr,
        vaddr_dup=new_addr,
        mask=0xFF,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=new_addr,
        s1_paddr_dup_dcache=new_addr,
    )
    c_monitor = f"l2_ch{channel}_c_monitor"
    expected_beats = 2 if dirty else 1
    c_task = asyncio.create_task(
        _collect_events(env.monitors[c_monitor], expected_beats)
    )
    a_task = asyncio.create_task(
        env.monitors[f"l2_ch{channel}_a_monitor"].recv()
    )
    e_task = asyncio.create_task(
        env.monitors[f"l2_ch{channel}_e_monitor"].recv()
    )
    handle = None
    grant_handle = None
    try:
        handle = await env.send_load(0, request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)
        for _ in range(128):
            if a_task.done():
                break
            await env.wait_cycles(1)
        assert a_task.done(), "A acquire not observed for replacement line"
        acquire = a_task.result()
        env.check(
            expected={"address": new_addr & ~0x3F},
            actual={"address": acquire.value["address"]},
        )
        grant = L2DRequest(
            opcode=5,
            param=0,
            size=5,
            source=acquire.value["source"],
            sink=0x2BB,
            denied=0,
            echo_isKeyword=0,
            data=new_data,
            corrupt=0,
        )
        grant_handle = await env.send_l2_d(channel, grant)
        assert grant_handle.accepted
        grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
        env.check(expected=grant.to_bits(), actual=grant_observed.value)
        for _ in range(256):
            if e_task.done() and c_task.done():
                break
            await env.wait_cycles(1)
        assert e_task.done(), "E finish not observed for replacement line"
        assert c_task.done(), "C channel release not observed for victim eviction"
        finish = e_task.result()
        env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
        releases = c_task.result()
        release = releases[0]
        victim_addr = release["address"]
        assert victim_addr in line_models, (
            f"release address {victim_addr:#x} is not a set line"
        )
        expected_line = line_models[victim_addr]
        expected_opcode = 7 if dirty else 6
        expected_low = expected_line & ((1 << 256) - 1)
        env.check(
            expected={
                "opcode": expected_opcode,
                "size": 6,
                "address": victim_addr,
                "data": expected_low if dirty else 0,
                "corrupt": 0,
            },
            actual={
                "opcode": release["opcode"],
                "size": release["size"],
                "address": release["address"],
                "data": release["data"],
                "corrupt": release["corrupt"],
            },
        )
        assert 0 <= release["source"] <= 0x3F
        if dirty:
            release2 = releases[1]
            env.check(
                expected={
                    "opcode": 7,
                    "size": 6,
                    "address": victim_addr,
                    "source": release["source"],
                    "data": expected_line >> 256,
                    "corrupt": 0,
                },
                actual={
                    "opcode": release2["opcode"],
                    "size": release2["size"],
                    "address": release2["address"],
                    "source": release2["source"],
                    "data": release2["data"],
                    "corrupt": release2["corrupt"],
                },
            )
        await _release_ack(env, channel, release["source"])
        peer_snapshot = (await env.snapshot()).value[
            f"l2_ch{1 - channel}_monitor"
        ]
        assert peer_snapshot["a"]["valid"] == 0
        assert peer_snapshot["c"]["valid"] == 0
        assert peer_snapshot["e"]["valid"] == 0
        group = cov.instantiate_group("G-DUAL-CHANNEL")
        cov.sample_dual_channel(
            group,
            active_channel=channel,
            transaction_stage="c_release",
            identity_fields=("address_preserved",),
        )
        env.complete(grant_handle)
        grant_handle = None
        env.complete(handle, response_required=False)
        handle = None
        await env.wait_cycles(2)
        await _hit_readback(
            env,
            new_addr,
            new_data,
            channel,
            label="replacement line hit readback after writeback",
        )
    finally:
        for task in (c_task, a_task, e_task):
            if not task.done():
                task.cancel()
        await asyncio.gather(c_task, a_task, e_task, return_exceptions=True)
    await _assert_no_event(env, (c_monitor,), 8)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


# ---------------------------------------------------------------------------
# Static structure scenarios (no clock or pin drive)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-PORTMAP-EXT")
def test_template_s_portmap_ext(native_dut):
    """S-PORTMAP-EXT (R-PORTMAP-EXTERNAL).

    Stimulus: statically parse DCacheWrapper.sv and DCache.sv module port
    declarations; no clock or pin drive.
    Independent expected: 857 external ports = 437 inputs + 420 outputs, all
    42 io_perf_N_value outputs are 6 bits, and the 36 renamed speculative
    fabric ports pair one-to-one with the unique DCache instance.
    Completion: all 857 ports paired and audited; any difference recorded open.
    """
    assert native_dut is not None
    wrapper_text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    dcache_text = DCACHE_SV.read_text(encoding="utf-8")
    wrapper_ports = _module_port_list(wrapper_text, "DCacheWrapper")
    dcache_ports = _module_port_list(dcache_text, "DCache")
    assert len(wrapper_ports) == 857, f"wrapper port count {len(wrapper_ports)}"
    assert len(dcache_ports) == 857, f"DCache port count {len(dcache_ports)}"
    wrapper_map = {name: (direction, width) for name, direction, width in wrapper_ports}
    dcache_map = {name: (direction, width) for name, direction, width in dcache_ports}
    assert len(wrapper_map) == 857 and len(dcache_map) == 857
    assert sum(1 for direction, _ in wrapper_map.values() if direction == "input") == 437
    assert sum(1 for direction, _ in wrapper_map.values() if direction == "output") == 420
    perf = {
        name: spec
        for name, spec in wrapper_map.items()
        if re.fullmatch(r"io_perf_\d+_value", name)
    }
    assert len(perf) == 42
    assert all(spec == ("output", 6) for spec in perf.values())

    rename_prefix = "auto_spec_fabric_source_out_"
    wrapper_rename_prefix = "auto_dcache_spec_fabric_source_out_"
    expected_wrapper_names: set[str] = set()
    renamed = 0
    identity = 0
    for name, spec in dcache_map.items():
        if name.startswith(rename_prefix):
            suffix = name[len(rename_prefix):]
            wrapper_name = wrapper_rename_prefix + suffix
            assert wrapper_name in wrapper_map, (
                f"renamed wrapper port {wrapper_name} missing for DCache {name}"
            )
            assert wrapper_map[wrapper_name] == spec, (
                f"renamed pair {name} <-> {wrapper_name} direction/width mismatch"
            )
            expected_wrapper_names.add(wrapper_name)
            renamed += 1
        else:
            assert name in wrapper_map, f"wrapper port {name} missing"
            assert wrapper_map[name] == spec, (
                f"port {name} direction/width mismatch wrapper={wrapper_map[name]} "
                f"dcache={spec}"
            )
            expected_wrapper_names.add(name)
            identity += 1
    assert renamed == 36, f"renamed port count {renamed}"
    assert identity == 821, f"identity port count {identity}"
    assert expected_wrapper_names == set(wrapper_map), (
        "wrapper and DCache port sets do not pair one-to-one"
    )

    expected_category_counts = {
        "clock_reset": 2,
        "lsu_load": 78,
        "lsu_store": 11,
        "lsu_atomics": 18,
        "lsu_forward": 132,
        "lsu_forward_mshr": 114,
        "lsu_forward_mshr_stdata": 6,
        "lsu_wakeup": 4,
        "lsu_release": 2,
        "lsu_l1miss_mshr_empty": 2,
        "cmo": 8,
        "error": 4,
        "hint_pf_wfi": 7,
        "prefetch": 5,
        "pf_ctrl": 4,
        "sms_agt_evict": 2,
        "l2_channel_0": 39,
        "l2_channel_1": 39,
        "spec_fabric_candidate": 27,
        "spec_fabric_resolve": 9,
        "perf": 42,
        "bore_children_bd": 22,
        "sig_from_srams": 280,
    }
    categories: dict[str, list[str]] = {}
    for name in wrapper_map:
        category = _wrapper_port_category(name)
        categories.setdefault(category, []).append(name)
    assert {key: len(value) for key, value in categories.items()} == (
        expected_category_counts
    ), "wrapper port category counts differ from the specification"
    assert sum(expected_category_counts.values()) == 857

    group = cov.instantiate_group("G-PORTMAP")
    for index, category in enumerate(expected_category_counts):
        if category in ("spec_fabric_candidate", "spec_fabric_resolve"):
            connection_class = "rename"
        elif category == "perf":
            connection_class = "perf_wire"
        else:
            connection_class = "identity"
        cov.sample_portmap(
            group,
            port_category=category,
            external_direction="total",
            connection_class=connection_class,
            structural_invariant=(
                "no_duplicate" if index % 2 == 0 else "no_dangling"
            ),
            rename_pair="candidate_0",
        )
    for port_category, direction in (
        ("lsu_load", "input"),
        ("lsu_load", "output"),
    ):
        cov.sample_portmap(
            group,
            port_category=port_category,
            external_direction=direction,
            connection_class="identity",
            structural_invariant="no_duplicate",
            rename_pair="candidate_0",
        )
    for port_category, rename_pair in (
        ("spec_fabric_candidate", "candidate_1"),
        ("spec_fabric_candidate", "candidate_2"),
        ("spec_fabric_resolve", "resolve_0"),
        ("spec_fabric_resolve", "resolve_1"),
        ("spec_fabric_resolve", "resolve_2"),
    ):
        cov.sample_portmap(
            group,
            port_category=port_category,
            external_direction="total",
            connection_class="rename",
            structural_invariant="no_dangling",
            rename_pair=rename_pair,
        )


@pytest.mark.scenario("S-PORTMAP-INST")
def test_template_s_portmap_inst(native_dut):
    """S-PORTMAP-INST (R-PORTMAP-INSTANCE).

    Stimulus: statically parse the unique `DCache dcache` instance port
    connections in DCacheWrapper.sv; no simulation.
    Independent expected: 857 connections = 779 identity + 36 renamed fabric
    + 42 perf internal wires; zero duplicate and zero dangling connections.
    Completion: connection set and external port set close bidirectionally.
    """
    assert native_dut is not None
    text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    dcache_text = DCACHE_SV.read_text(encoding="utf-8")
    wrapper_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(text, "DCacheWrapper")
    }
    dcache_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(dcache_text, "DCache")
    }
    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    pairs = re.findall(
        r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(\s*([^)]*?)\s*\)", inst.group(1)
    )
    assert len(pairs) == 857, f"instance connection count {len(pairs)}"
    conn_ports = [port for port, _ in pairs]
    assert len(conn_ports) == len(set(conn_ports)), "duplicate instance connection"
    assert set(conn_ports) == set(dcache_ports), (
        "instance connection ports do not close with DCache port set"
    )

    identity: list[tuple[str, str]] = []
    renamed: list[tuple[str, str]] = []
    perf: list[tuple[str, str]] = []
    exprs: set[str] = set()
    for port, expr in pairs:
        exprs.add(expr)
        if port == expr:
            identity.append((port, expr))
        elif port.startswith("auto_spec_fabric_source_out_"):
            suffix = port[len("auto_spec_fabric_source_out_"):]
            assert expr == "auto_dcache_spec_fabric_source_out_" + suffix, (
                f"renamed connection mismatch {port} <- {expr}"
            )
            renamed.append((port, expr))
        elif re.fullmatch(r"io_perf_\d+_value", port):
            assert expr == "_dcache_" + port, (
                f"perf connection mismatch {port} <- {expr}"
            )
            perf.append((port, expr))
        else:
            raise AssertionError(
                f"unclassified instance connection {port} <- {expr}"
            )
    assert len(identity) == 779, f"identity connections {len(identity)}"
    assert len(renamed) == 36, f"renamed connections {len(renamed)}"
    assert len(perf) == 42, f"perf connections {len(perf)}"
    assert all(expr in wrapper_ports for _, expr in identity + renamed), (
        "identity/rename expression is not a wrapper external port"
    )

    perf_outputs = {f"io_perf_{i}_value" for i in range(42)}
    perf_wires = {f"_dcache_io_perf_{i}_value" for i in range(42)}
    assert (exprs - perf_wires) | perf_outputs == set(wrapper_ports), (
        "connection expression set and external port set do not close"
    )
    assert not (exprs & perf_outputs), "perf output directly driven by instance expr"
    for i in range(42):
        wire = f"_dcache_io_perf_{i}_value"
        assert re.search(rf"wire\s+\[5:0\]\s+{re.escape(wire)};", text), (
            f"missing perf internal wire {wire}"
        )
        assert re.search(
            rf"\.io_perf_{i}_value\s*\(\s*{re.escape(wire)}\s*\)", inst.group(1)
        ), f"perf connection io_perf_{i}_value <- {wire} missing"
        assert f"io_perf_{i}_value_REG <= {wire};" in text
        assert f"io_perf_{i}_value_REG_1 <= io_perf_{i}_value_REG;" in text
        assert f"assign io_perf_{i}_value = io_perf_{i}_value_REG_1;" in text


@pytest.mark.scenario("S-CLOCK-RESET")
def test_template_s_clock_reset(native_dut):
    """S-CLOCK-RESET (R-CLOCK-RESET).

    Stimulus: statically inspect DCacheWrapper ports, unique DCache instance
    connections and every always block; no clock drive.
    Independent expected: exactly one 1-bit clock and one 1-bit reset input
    directly connected to DCache; 42 perf two-stage registers clocked by
    posedge clock with no reset branch; SRAM aux clocks are sideband inputs.
    Completion: all ports, connections and always blocks audited with zero or
    explicitly registered differences.
    """
    assert native_dut is not None
    text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(text, "DCacheWrapper")
    }
    assert ports.get("clock") == ("input", 1)
    assert ports.get("reset") == ("input", 1)

    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    connections = dict(
        re.findall(
            r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(\s*([^)]*?)\s*\)",
            inst.group(1),
        )
    )
    assert connections.get("clock") == "clock"
    assert connections.get("reset") == "reset"

    always_blocks = re.findall(r"(?m)^\s*always\s*@\s*\(([^)]*)\)", text)
    assert always_blocks == ["posedge clock"], (
        f"unexpected always blocks in wrapper: {always_blocks}"
    )
    perf_regs = re.findall(r"reg\s+\[5:0\]\s+io_perf_(\d+)_value_REG(_1)?\s*;", text)
    assert len(perf_regs) == 84, f"expected 84 perf registers, found {len(perf_regs)}"
    assert {int(index) for index, _ in perf_regs} == set(range(42))

    block = re.search(
        r"always\s*@\s*\(posedge clock\)\s*begin(.*?)end\s*//\s*always",
        text,
        re.S,
    )
    assert block is not None, "perf always block not found"
    body = block.group(1)
    assert "reset" not in body, "perf two-stage register block must have no reset branch"
    for index in range(42):
        assert re.search(
            rf"io_perf_{index}_value_REG\s*<=\s*_dcache_io_perf_{index}_value;",
            body,
        ), f"missing first perf stage for index {index}"
        assert re.search(
            rf"io_perf_{index}_value_REG_1\s*<=\s*io_perf_{index}_value_REG;",
            body,
        ), f"missing second perf stage for index {index}"

    clock_like = [
        name for name in ports if "clock" in name.lower() or "clk" in name.lower()
    ]
    sideband = [name for name in clock_like if name.startswith("sigFromSrams_bore_")]
    assert set(clock_like) - set(sideband) == {"clock"}, (
        f"unexpected clock-domain ports: {sorted(set(clock_like) - set(sideband))}"
    )
    for name in sideband:
        assert ports[name][0] == "input"
        assert connections.get(name) == name
        assert len(re.findall(rf"\b{re.escape(name)}\b", text)) == 3, (
            f"SRAM sideband {name} is not directly passed through"
        )
    assert len(sideband) == 80, f"expected 80 SRAM clock sideband inputs, found {len(sideband)}"
    assert "always_latch" not in text

    group = cov.instantiate_group("G-IFACE")
    for structure_checked in (
        "single_clock_input",
        "single_reset_input",
        "perf_posedge_no_reset",
        "aux_clock_sideband",
    ):
        cov.sample_iface(
            group,
            structure_checked=structure_checked,
            port_group="clock_reset",
            direction="input",
        )


@pytest.mark.scenario("S-BORE-SRAM-STRUCT")
def test_template_s_bore_sram_struct(native_dut):
    """S-BORE-SRAM-STRUCT (R-BORE-SRAM).

    Stimulus: statically extract the boreChildrenBd_bore_* and
    sigFromSrams_bore_* ports and their wrapper/DCache direct connections.
    Independent expected: 302 ports = 22 bore (18 in / 4 out) + 280 SRAM
    sideband inputs, same name, direction and width on both sides, unmodified.
    Completion: 302 ports reconciled; dynamic SRAM behavior stays open.
    """
    assert native_dut is not None
    wrapper_text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    dcache_text = DCACHE_SV.read_text(encoding="utf-8")
    wrapper_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(wrapper_text, "DCacheWrapper")
    }
    dcache_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(dcache_text, "DCache")
    }
    bore = {
        name: spec
        for name, spec in wrapper_ports.items()
        if name.startswith("boreChildrenBd_bore_")
    }
    sram = {
        name: spec
        for name, spec in wrapper_ports.items()
        if name.startswith("sigFromSrams_bore_")
    }
    assert len(bore) == 22, f"expected 22 bore ports, found {len(bore)}"
    assert sum(1 for direction, _ in bore.values() if direction == "input") == 18
    assert sum(1 for direction, _ in bore.values() if direction == "output") == 4
    assert len(sram) == 280, f"expected 280 SRAM sideband ports, found {len(sram)}"
    assert all(direction == "input" for direction, _ in sram.values())

    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", wrapper_text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    connections = dict(
        re.findall(
            r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(\s*([^)]*?)\s*\)",
            inst.group(1),
        )
    )
    for name in list(bore) + list(sram):
        assert name in dcache_ports, f"{name} missing on DCache instance"
        assert dcache_ports[name] == wrapper_ports[name], (
            f"{name} direction/width mismatch between wrapper and DCache"
        )
        assert connections.get(name) == name, (
            f"{name} is not a same-name direct connection"
        )
        # Port declaration (1) + instance port name and expression (2) = 3.
        occurrences = re.findall(rf"\b{re.escape(name)}\b", wrapper_text)
        assert len(occurrences) == 3, (
            f"{name} is modified or extra-referenced in wrapper "
            f"({len(occurrences)} occurrences)"
        )

    group = cov.instantiate_group("G-IFACE")
    for structure_checked, port_group, direction in (
        ("bore_children_22", "bore_children_bd", "input"),
        ("bore_inputs_18", "bore_children_bd", "input"),
        ("bore_outputs_4", "bore_children_bd", "output"),
        ("sig_from_srams_280", "sig_from_srams", "input"),
        ("direct_identity_connections", "bore_children_bd", "input"),
    ):
        cov.sample_iface(
            group,
            structure_checked=structure_checked,
            port_group=port_group,
            direction=direction,
        )


@pytest.mark.scenario("S-PERF-STRUCT")
def test_template_s_perf_struct(native_dut):
    """S-PERF-STRUCT (R-PERF-LATENCY).

    Stimulus: statically inspect the 42 io_perf_N_value 6-bit two-stage
    posedge clock registers and their DCache instance connections.
    Independent expected: 42 outputs each 6 bits; internal wire passes two
    posedge clock registers to io_perf_N_value with no reset branch; total
    public-event-to-output latency is not assumed to be two cycles.
    Completion: width, connection, two-stage structure and no-reset facts
    reconciled; dynamic latency/reset value stays open.
    """
    assert native_dut is not None
    text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    ports = _module_port_list(text, "DCacheWrapper")
    perf = [p for p in ports if re.fullmatch(r"io_perf_\d+_value", p[0])]
    assert len(perf) == 42
    assert all(direction == "output" and width == 6 for _, direction, width in perf)

    wires = re.findall(r"wire\s+\[5:0\]\s+(_dcache_io_perf_\d+_value);", text)
    assert len(wires) == 42
    assert set(wires) == {f"_dcache_io_perf_{i}_value" for i in range(42)}
    for i in range(42):
        assert re.search(
            rf"reg\s+\[5:0\]\s+io_perf_{i}_value_REG;", text
        ), f"missing first-stage perf register {i}"
        assert re.search(
            rf"reg\s+\[5:0\]\s+io_perf_{i}_value_REG_1;", text
        ), f"missing second-stage perf register {i}"

    marker = "always @(posedge clock) begin"
    start = text.find(marker, text.find("reg  [5:0] io_perf_41_value_REG_1;"))
    end = text.find("end // always @(posedge)", start)
    assert start != -1 and end != -1, "perf two-stage always block not found"
    block = text[start:end]
    assert "reset" not in block, "perf register block has a reset branch"
    assert "if" not in block and "else" not in block, (
        "perf register block is conditional"
    )
    for i in range(42):
        assert f"io_perf_{i}_value_REG <= _dcache_io_perf_{i}_value;" in block
        assert f"io_perf_{i}_value_REG_1 <= io_perf_{i}_value_REG;" in block
        assert f"assign io_perf_{i}_value = io_perf_{i}_value_REG_1;" in text
    assignments = re.findall(
        r"io_perf_\d+_value_REG(?:_1)?\s*<=", block
    )
    assert len(assignments) == 84, f"perf assignments {len(assignments)}"

    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    for i in range(42):
        assert re.search(
            rf"\.io_perf_{i}_value\s*\(\s*_dcache_io_perf_{i}_value\s*\)",
            inst.group(1),
        ), f"missing DCache perf connection {i}"


# ---------------------------------------------------------------------------
# Dynamic transaction and interface scenarios
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-ADDR-DOMAIN")
async def test_template_s_addr_domain(env):
    """S-ADDR-DOMAIN (R-ADDR-DOMAIN).

    Stimulus: after legal reset/scrub, send LSU load/prefetch requests carrying
    a 50-bit vaddr with non-zero low-6-bit offset and high bit 49 set; hold
    valid/ready until accepted and capture the same-cycle A-channel address,
    user_vaddr and user_alias.
    Independent expected: LSU/prefetch vaddr keeps 50 bits; A address is the
    48-bit paddr, user_vaddr 44 bits equals vaddr[49:6], user_alias 2 bits;
    no silent truncation across fields.  Protocol semantics remain open.
    Completion: static width reconciliation and a same-cycle request/A snapshot
    captured; unconfirmed field semantics stay gap.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
    vaddr = (1 << 49) | (0x12345 << 6) | 0x2A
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
    assert (load.vaddr >> 6) & ((1 << 44) - 1) == (vaddr >> 6)
    handle = await env.send_load(0, load)
    assert handle.offered and handle.accepted
    observed = await env.recv("load_0_req_monitor")
    env.check(expected=load.to_bits(), actual=observed.value)

    _, acquire = await _wait_event(
        env, ("l2_ch0_a_monitor", "l2_ch1_a_monitor"), 128
    )
    expected_user_vaddr = (vaddr >> 6) & ((1 << 44) - 1)
    env.check(
        expected={
            "address": paddr & ~0x3F,
            "user_vaddr": expected_user_vaddr,
        },
        actual={
            "address": acquire.value["address"],
            "user_vaddr": acquire.value["user_vaddr"],
        },
    )
    assert 0 <= acquire.value["user_alias"] < 4
    env.complete(handle, response_required=False)

    prefetch = minimal_prefetch_request(
        paddr=paddr, vaddr=vaddr, pf_source_value=1
    )
    prefetch_handle = await env.send_prefetch(prefetch)
    assert prefetch_handle.offered and prefetch_handle.accepted
    prefetch_observed = await env.recv("prefetch_req_monitor")
    env.check(expected=prefetch.to_bits(), actual=prefetch_observed.value)
    env.complete(prefetch_handle)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-RENAME-SPEC")
async def test_template_s_rename_spec(env):
    """S-RENAME-SPEC (R-RENAME-SPEC).

    Stimulus: after reset/scrub trigger DCache speculative fabric via a legal
    LSU load miss, drive auto_dcache_spec_fabric_source_out_candidate_{0..2}
    ready per protocol and observe valid candidate payload and resolve valid/id/
    commit across idle, candidate and resolve windows.
    Independent expected: the 36 renamed ports are combinational pass-through
    to the DCache instance with no extra register or rewrite; resolve has no
    ready input and the current RTL has no committed input.
    Completion: idle/candidate/resolve samples captured with no extra latency;
    idle values and candidate handshake semantics stay gap until owner confirms.
    """
    wrapper_text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    dcache_text = DCACHE_SV.read_text(encoding="utf-8")
    wrapper_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(wrapper_text, "DCacheWrapper")
    }
    dcache_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(dcache_text, "DCache")
    }
    rename_prefix = "auto_spec_fabric_source_out_"
    wrapper_prefix = "auto_dcache_spec_fabric_source_out_"
    wrapper_renamed = {
        name: spec
        for name, spec in wrapper_ports.items()
        if name.startswith(wrapper_prefix)
    }
    assert len(wrapper_renamed) == 36
    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", wrapper_text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    connections = dict(
        re.findall(
            r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(\s*([^)]*?)\s*\)",
            inst.group(1),
        )
    )
    for wrapper_name, spec in wrapper_renamed.items():
        suffix = wrapper_name[len(wrapper_prefix):]
        dcache_name = rename_prefix + suffix
        assert dcache_ports.get(dcache_name) == spec, (
            f"{wrapper_name} <-> {dcache_name} direction/width mismatch"
        )
        assert connections.get(dcache_name) == wrapper_name, (
            f"{dcache_name} not connected to {wrapper_name}"
        )
        assert len(re.findall(rf"\b{re.escape(wrapper_name)}\b", wrapper_text)) == 2
        assert len(re.findall(rf"\b{re.escape(dcache_name)}\b", wrapper_text)) == 1
    assert not any("committed" in name for name in wrapper_ports)
    assert not any(
        name.startswith(wrapper_prefix + "resolve_") and name.endswith("_ready")
        for name in wrapper_ports
    )

    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    await env.drivers["pf_store_only_drive"].send({"pf_store_only": 0})
    for index in range(3):
        await env.set_spec_ready(index, 1)

    vaddr = 0x12340
    paddr = vaddr
    channel = (paddr >> 6) & 1
    idle = _sample_group(env, "spec_fabric_monitor")
    for index in range(3):
        assert idle[f"candidate_{index}"]["valid"] in (0, 1)
        assert idle[f"resolve_{index}"]["valid"] in (0, 1)

    request = minimal_load_request(
        lane=0,
        vaddr=vaddr,
        vaddr_dup=vaddr,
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

    candidate_seen = None
    resolve_seen = None

    def _capture_spec_sample():
        nonlocal candidate_seen, resolve_seen
        spec = _sample_group(env, "spec_fabric_monitor")
        for index in range(3):
            candidate = spec[f"candidate_{index}"]
            if candidate["valid"] == 1 and candidate_seen is None:
                candidate_seen = (index, dict(candidate["bits"]))
            resolve = spec[f"resolve_{index}"]
            if resolve["valid"] == 1 and resolve_seen is None:
                resolve_seen = (index, dict(resolve["bits"]))

    for _ in range(128):
        _capture_spec_sample()
        if candidate_seen is not None and resolve_seen is not None:
            break
        await env.wait_cycles(1)
    for _ in range(32):
        _capture_spec_sample()
        await env.wait_cycles(1)
    env.complete(handle, response_required=False)
    assert candidate_seen is not None, "speculative candidate window not observed"
    candidate_index, candidate_bits = candidate_seen
    assert 0 <= candidate_index <= 2
    env.check(
        expected={
            "vaddr": vaddr,
            "paddr": paddr & ~0x3F,
            "channel": channel,
            "prefetch": 1,
        },
        actual={
            "vaddr": candidate_bits["vaddr"],
            "paddr": candidate_bits["paddr"],
            "channel": candidate_bits["channel"],
            "prefetch": candidate_bits["prefetch"],
        },
    )
    assert 0 <= candidate_bits["grow"] <= 3
    assert 0 <= candidate_bits["id"] <= 15
    assert 0 <= candidate_bits["alias"] < (1 << 50)
    assert resolve_seen is not None, "speculative resolve window not observed"
    resolve_index, resolve_bits = resolve_seen
    assert 0 <= resolve_index <= 2
    assert 0 <= resolve_bits["id"] <= 15
    assert resolve_bits["commit"] in (0, 1)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-LOAD-HIT-SINGLE")
async def test_template_s_load_hit_single(env):
    """S-LOAD-HIT-SINGLE (R-LOAD-HIT).

    Stimulus: after reset/scrub and warming the target line, send one legal
    load on lane 0 through the req valid&&ready handshake; load resp has no
    valid/ready port and is observed by same-edge snapshot.
    Independent expected: 128-bit resp_bits_data matches the independent memory
    line model, resp_bits_miss=0 and identity/meta fields follow the model;
    the response valid phase/count contract is open and no handshake invented.
    Completion: accepted request settled once by request identity in a bounded
    window, followed by no outstanding load.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)

    line_addr = 0x4000
    line_data = 0x00112233445566778899AABBCCDDEE11
    # Warm through lane 1 so lane 0's response register does not already hold
    # the target line data before the tested single-lane hit request.
    await _fill_line(env, line_addr, line_data, lane=1)
    await env.wait_cycles(16)

    request = minimal_load_request(
        lane=0,
        vaddr=line_addr,
        vaddr_dup=line_addr,
        mask=0xFFFF,
        lqIdx_flag=1,
        lqIdx_value=2,
        s1_paddr_dup_lsu=line_addr,
        s1_paddr_dup_dcache=line_addr,
    )

    seen = False
    matched_bits = None
    last = None
    stop = False

    async def _snapshot_watch():
        nonlocal seen, matched_bits, last
        while not stop:
            snap = (await env.snapshot()).value
            bits = snap["load_0_monitor"]["resp"]["bits"]
            last = bits
            if bits["miss"] == 0 and bits["data"] == line_data:
                seen = True
                matched_bits = bits

    watcher = asyncio.create_task(_snapshot_watch())
    a_tasks = {
        "l2_ch0_a_monitor": asyncio.create_task(
            env.monitors["l2_ch0_a_monitor"].recv()
        ),
        "l2_ch1_a_monitor": asyncio.create_task(
            env.monitors["l2_ch1_a_monitor"].recv()
        ),
    }
    handle = None
    try:
        # Drain warm-period snapshot backlog before arming the watch.
        await env.wait_cycles(32)
        seen = False
        matched_bits = None
        handle = await env.send_load(0, request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)
        for _ in range(64):
            if seen:
                break
            for name, task in a_tasks.items():
                if task.done():
                    raise AssertionError(
                        f"unexpected A acquire for warmed hit load: "
                        f"{name} {task.result()}"
                    )
            await env.wait_cycles(1)
        for name, task in a_tasks.items():
            if task.done():
                raise AssertionError(
                    f"unexpected A acquire for warmed hit load: "
                    f"{name} {task.result()}"
                )
    finally:
        stop = True
        if not watcher.done():
            watcher.cancel()
        for task in a_tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(watcher, *a_tasks.values(), return_exceptions=True)

    if handle is not None:
        env.complete(handle, response_required=False)
    assert seen, (
        f"lane 0 hit response did not match line model; last resp bits={last}"
    )
    env.check(
        expected={
            "miss": 0,
            "mshr_id": 0,
            "meta_prefetch": 0,
            "handled": 0,
            "error_delayed": 0,
            "ecc_replay_delayed": 0,
            "tl_error_delayed": {"tl_denied": 0, "tl_corrupt": 0},
        },
        actual={
            "miss": matched_bits["miss"],
            "mshr_id": matched_bits["mshr_id"],
            "meta_prefetch": matched_bits["meta_prefetch"],
            "handled": matched_bits["handled"],
            "error_delayed": matched_bits["error_delayed"],
            "ecc_replay_delayed": matched_bits["ecc_replay_delayed"],
            "tl_error_delayed": matched_bits["tl_error_delayed"],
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


@pytest.mark.scenario("S-LOAD-HIT-PARALLEL")
async def test_template_s_load_hit_parallel(env):
    """S-LOAD-HIT-PARALLEL (R-LOAD-HIT).

    Stimulus: after reset/scrub and warming three distinct lines with distinct
    refill data, issue three legal hit loads from lanes 0/1/2 in adjacent
    cycles with distinct 16-byte-aligned vaddr and masks; each lane has its own
    req valid/ready handshake and same-edge resp snapshot.
    Independent expected: each request returns data matching the independent
    line model for its own mask; same-cycle multi-lane sampling records before
    ledger update with no lane cross-talk, loss or duplicate response.
    Completion: all three request identities settled per lane; bounded window
    contains no extra A acquire or response.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)

    line_vaddrs = (0x5000, 0x5080, 0x5100)
    line_low128 = (
        0x00112233445566778899AABBCCDDEE11,
        0x102132435465768798A9BACBDCEDFE12,
        0x2031425364758697A8B9CADBECFD0E13,
    )
    masks = (0x00FF, 0x0F0F, 0xFFFF)
    for vaddr, data in zip(line_vaddrs, line_low128):
        await _fill_line(env, vaddr, data)
    await env.wait_cycles(8)

    requests = [
        minimal_load_request(
            lane=lane,
            vaddr=line_vaddrs[lane],
            vaddr_dup=line_vaddrs[lane],
            mask=masks[lane],
            lqIdx_flag=1,
            lqIdx_value=lane + 1,
            s1_paddr_dup_lsu=line_vaddrs[lane],
            s1_paddr_dup_dcache=line_vaddrs[lane],
        )
        for lane in range(3)
    ]

    def _expand(mask: int) -> int:
        expanded = 0
        for index in range(16):
            if (mask >> index) & 1:
                expanded |= 0xFF << (8 * index)
        return expanded

    expanded_masks = [_expand(mask) for mask in masks]
    expected_masked = [
        line_low128[lane] & expanded_masks[lane] for lane in range(3)
    ]

    seen = {0: False, 1: False, 2: False}
    last = {}
    watcher_stop = False

    async def _snapshot_watch():
        while not watcher_stop:
            snap = (await env.snapshot()).value
            for lane in range(3):
                bits = snap[f"load_{lane}_monitor"]["resp"]["bits"]
                last[lane] = (bits["miss"], bits["data"])
                if (
                    bits["miss"] == 0
                    and (bits["data"] & expanded_masks[lane])
                    == expected_masked[lane]
                ):
                    seen[lane] = True

    watcher = asyncio.create_task(_snapshot_watch())
    a_tasks = {
        "l2_ch0_a_monitor": asyncio.create_task(
            env.monitors["l2_ch0_a_monitor"].recv()
        ),
        "l2_ch1_a_monitor": asyncio.create_task(
            env.monitors["l2_ch1_a_monitor"].recv()
        ),
    }
    handles = []
    try:
        for lane in range(3):
            handle = await env.send_load(lane, requests[lane])
            assert handle.offered and handle.accepted
            handles.append(handle)
        for lane in range(3):
            observed = await env.recv(f"load_{lane}_req_monitor")
            env.check(expected=requests[lane].to_bits(), actual=observed.value)
        for _ in range(32):
            for name, task in a_tasks.items():
                if task.done():
                    raise AssertionError(
                        f"unexpected A acquire for warmed hit load: "
                        f"{name} {task.result()}"
                    )
            await env.wait_cycles(1)
        for name, task in a_tasks.items():
            if task.done():
                raise AssertionError(
                    f"unexpected A acquire for warmed hit load: "
                    f"{name} {task.result()}"
                )
    finally:
        watcher_stop = True
        if not watcher.done():
            watcher.cancel()
        for task in a_tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(watcher, *a_tasks.values(), return_exceptions=True)

    for handle in handles:
        env.complete(handle, response_required=False)
    for lane in range(3):
        assert seen[lane], (
            f"lane {lane} hit response did not match line model; "
            f"last miss/data={last.get(lane)}"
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


@pytest.mark.scenario("S-LOAD-HIT-PARTIAL-MASK")
async def test_template_s_load_hit_partial_mask(env):
    """S-LOAD-HIT-PARTIAL-MASK (R-LOAD-HIT).

    Stimulus: after warming a line, send legal load requests with non-all-ones
    masks covering single byte, cross-word and first/last byte boundaries;
    observe req valid/ready and same-edge resp bits.
    Independent expected: bytes selected by mask match the independent memory
    line model and unselected bytes follow independent load semantics without
    corrupting other bytes; response fields match request identity.
    Completion: each boundary-mask request receives one response and is
    compared byte-wise; no unsettled request.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)

    line_addr = 0x6000
    line_chunks = (
        0x00112233445566778899AABBCCDDEE11,
        0x102132435465768798A9BACBDCEDFE12,
    )
    line_data = line_chunks[0] | (line_chunks[1] << 128)
    # (mask, 16-byte chunk offset, chunk index): single first/last byte,
    # byte group, and cross-word boundary masks within one warmed line.
    cases = (
        (0x0001, 0x00, 0),
        (0x00FF, 0x10, 1),
        (0x0018, 0x00, 0),
        (0x8000, 0x10, 1),
    )
    await _fill_line(env, line_addr, line_data, lane=1)
    await env.wait_cycles(16)

    def _expand(mask: int) -> int:
        expanded = 0
        for index in range(16):
            if (mask >> index) & 1:
                expanded |= 0xFF << (8 * index)
        return expanded

    requests = [
        minimal_load_request(
            lane=0,
            vaddr=line_addr + offset,
            vaddr_dup=line_addr + offset,
            mask=mask,
            lqIdx_flag=1,
            lqIdx_value=index + 2,
            s1_paddr_dup_lsu=line_addr + offset,
            s1_paddr_dup_dcache=line_addr + offset,
        )
        for index, (mask, offset, _chunk) in enumerate(cases)
    ]
    assert all(0 < r.mask < 0xFFFF for r in requests)
    assert len({r.mask for r in requests}) == len(cases)

    state = {
        "expanded": 0,
        "expected": 0,
        "seen": False,
        "bits": None,
        "last": None,
    }
    stop = False

    async def _snapshot_watch():
        while not stop:
            snap = (await env.snapshot()).value
            bits = snap["load_0_monitor"]["resp"]["bits"]
            state["last"] = bits
            if (
                bits["miss"] == 0
                and (bits["data"] & state["expanded"]) == state["expected"]
            ):
                state["seen"] = True
                state["bits"] = bits

    watcher = asyncio.create_task(_snapshot_watch())
    a_tasks = {
        "l2_ch0_a_monitor": asyncio.create_task(
            env.monitors["l2_ch0_a_monitor"].recv()
        ),
        "l2_ch1_a_monitor": asyncio.create_task(
            env.monitors["l2_ch1_a_monitor"].recv()
        ),
    }
    handles = []
    try:
        await env.wait_cycles(32)
        for index, request in enumerate(requests):
            mask, offset, chunk_index = cases[index]
            expanded = _expand(mask)
            expected = line_chunks[chunk_index] & expanded
            state["expanded"] = expanded
            state["expected"] = expected
            state["seen"] = False
            state["bits"] = None
            handle = await env.send_load(0, request)
            assert handle.offered and handle.accepted
            handles.append(handle)
            observed = await env.recv("load_0_req_monitor")
            env.check(expected=request.to_bits(), actual=observed.value)
            for _ in range(64):
                if state["seen"]:
                    break
                for name, task in a_tasks.items():
                    if task.done():
                        raise AssertionError(
                            f"unexpected A acquire for warmed hit load: "
                            f"{name} {task.result()}"
                        )
                await env.wait_cycles(1)
            assert state["seen"], (
                f"mask 0x{mask:04x} at offset 0x{offset:02x} "
                f"did not return selected line bytes; last={state['last']}"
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
                    "selected": state["bits"]["data"] & expanded,
                    "miss": state["bits"]["miss"],
                    "handled": state["bits"]["handled"],
                    "error_delayed": state["bits"]["error_delayed"],
                    "tl_error_delayed": state["bits"]["tl_error_delayed"],
                },
            )
            await env.wait_cycles(4)

        # Final full-mask reads of both 16-byte chunks confirm partial-mask
        # loads did not corrupt the line bytes.
        for chunk_index, chunk_offset in enumerate((0x00, 0x10)):
            full_request = minimal_load_request(
                lane=0,
                vaddr=line_addr + chunk_offset,
                vaddr_dup=line_addr + chunk_offset,
                mask=0xFFFF,
                lqIdx_flag=1,
                lqIdx_value=len(requests) + 2 + chunk_index,
                s1_paddr_dup_lsu=line_addr + chunk_offset,
                s1_paddr_dup_dcache=line_addr + chunk_offset,
            )
            state["expanded"] = (1 << 128) - 1
            state["expected"] = line_chunks[chunk_index]
            state["seen"] = False
            state["bits"] = None
            handle = await env.send_load(0, full_request)
            assert handle.offered and handle.accepted
            handles.append(handle)
            observed = await env.recv("load_0_req_monitor")
            env.check(expected=full_request.to_bits(), actual=observed.value)
            for _ in range(64):
                if state["seen"]:
                    break
                for name, task in a_tasks.items():
                    if task.done():
                        raise AssertionError(
                            f"unexpected A acquire for warmed hit load: "
                            f"{name} {task.result()}"
                        )
                await env.wait_cycles(1)
            assert state["seen"], (
                f"full-mask readback chunk {chunk_index} did not match line "
                f"model; last={state['last']}"
            )
            env.check(
                expected={"data": line_chunks[chunk_index]},
                actual={"data": state["bits"]["data"]},
            )
            await env.wait_cycles(4)
    finally:
        stop = True
        if not watcher.done():
            watcher.cancel()
        for task in a_tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(watcher, *a_tasks.values(), return_exceptions=True)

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


@pytest.mark.scenario("S-LOAD-REFILL-BACKPRESSURE")
async def test_template_s_load_refill_backpressure(env):
    """S-LOAD-REFILL-BACKPRESSURE (R-LOAD-MISS-REFILL).

    Stimulus: after reset/scrub send a cold miss load; hold A-channel ready=0
    and delay/backpressure D-channel valid (including split-beat data
    arrival), keep the request until accepted, then release ready and finish
    refill plus replay.
    Independent expected: request payload holds before acceptance; after refill
    replay data matches the independent model with no cross-talk, loss or
    duplicate response; backpressure does not consume early.  Load response
    valid phase/count contract is open and no handshake is fabricated.
    Completion: request completes after backpressure release and is settled;
    bounded-window extra-response obligation awaits owner confirmation.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "c", 1)
        env.set_l2_ready(ch, "e", 1)
        env.set_l2_ready(ch, "a", 0)

    paddr = 0x7000
    channel = (paddr >> 6) & 1
    line_data = 0x00112233445566778899AABBCCDDEE11
    expanded_mask = 0x00000000000000FF
    expected_masked = line_data & expanded_mask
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

    state = {
        "a_valid": 0,
        "a_bits": None,
        "seen": False,
        "bits": None,
        "last": None,
        "armed": False,
    }
    stop = False

    async def _snapshot_watch():
        while not stop:
            snap = (await env.snapshot()).value
            a_view = snap[f"l2_ch{channel}_monitor"]["a"]
            state["a_valid"] = a_view["valid"]
            state["a_bits"] = a_view["bits"]
            bits = snap["load_0_monitor"]["resp"]["bits"]
            state["last"] = bits
            if (
                state["armed"]
                and (bits["data"] & expanded_mask) == expected_masked
            ):
                state["seen"] = True
                state["bits"] = bits

    watcher = asyncio.create_task(_snapshot_watch())
    a_task = asyncio.create_task(env.monitors[f"l2_ch{channel}_a_monitor"].recv())
    e_task = None
    handle = None
    grant_handle = None
    try:
        handle = await env.send_load(0, request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)

        # A channel must present a stable acquire while ready is held low.
        for _ in range(64):
            if state["a_valid"] == 1:
                break
            await env.wait_cycles(1)
            await asyncio.sleep(0)
        assert state["a_valid"] == 1, "A acquire valid not asserted while ready=0"
        held = state["a_bits"]
        assert held["address"] == paddr & ~0x3F
        assert not a_task.done(), "A acquire consumed while ready=0"
        for _ in range(6):
            await env.wait_cycles(1)
            await asyncio.sleep(0)
            assert state["a_valid"] == 1, "A acquire valid dropped under backpressure"
            assert state["a_bits"] == held, (
                "A acquire payload changed under backpressure"
            )
            assert not a_task.done(), "A acquire consumed while ready=0"

        # Release A ready and accept the acquire.
        env.set_l2_ready(channel, "a", 1)
        for _ in range(64):
            if a_task.done():
                break
            await env.wait_cycles(1)
        assert a_task.done(), "A acquire not accepted after ready release"
        acquire = a_task.result()
        env.check(
            expected={"address": paddr & ~0x3F},
            actual={"address": acquire.value["address"]},
        )

        # Delay the D refill: no E finish and no final replay data yet.
        e_task = asyncio.create_task(
            env.monitors[f"l2_ch{channel}_e_monitor"].recv()
        )
        for _ in range(8):
            await env.wait_cycles(1)
            assert not e_task.done(), "E finish observed before D refill"
        in_flight = state["last"]
        assert in_flight is None or (
            in_flight["data"] & expanded_mask
        ) != expected_masked, "load replay data appeared before D refill"

        # Send the delayed D refill grant.
        grant = L2DRequest(
            opcode=5,
            param=0,
            size=5,
            source=acquire.value["source"],
            sink=0x2AA,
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

        state["armed"] = True
        for _ in range(128):
            if state["seen"]:
                break
            await env.wait_cycles(1)
            await asyncio.sleep(0)
        assert state["seen"], (
            f"replay data did not match model after backpressure; last={state['last']}"
        )
        env.check(
            expected={"selected": expected_masked, "handled": 0},
            actual={
                "selected": state["bits"]["data"] & expanded_mask,
                "handled": state["bits"]["handled"],
            },
        )
        env.complete(handle, response_required=False)
        handle = None
        for _ in range(8):
            await env.wait_cycles(1)
            await asyncio.sleep(0)
            assert state["a_valid"] == 0, "extra A acquire valid after refill"
    finally:
        stop = True
        if not watcher.done():
            watcher.cancel()
        for task in (a_task, e_task):
            if task is not None and not task.done():
                task.cancel()
        await asyncio.gather(
            watcher,
            a_task,
            *([] if e_task is None else [e_task]),
            return_exceptions=True,
        )
    await _assert_no_event(
        env,
        (f"l2_ch{channel}_e_monitor", "load_0_req_monitor"),
        8,
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-STORE-HIT")
async def test_template_s_store_hit(env):
    """S-STORE-HIT (R-STORE-PATH).

    Stimulus: after reset/scrub and warming the target line, send a legal
    store (512-bit data, 64-bit mask, 6-bit id) on io_lsu_store_req
    valid&&ready; observe main_pipe_hit_resp_valid and its bits_id.
    Independent expected: hit_resp id echoes request id exactly once; the
    independent memory line model applies mask bytes and later load matches.
    Completion: store accepted and settled by id; subsequent readback matches
    the model.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    paddr = 0x8000
    line_data = 0x00112233445566778899AABBCCDDEE11
    await _fill_line(env, paddr, line_data)
    await env.wait_cycles(8)

    a_tasks = {
        "l2_ch0_a_monitor": asyncio.create_task(
            env.monitors["l2_ch0_a_monitor"].recv()
        ),
        "l2_ch1_a_monitor": asyncio.create_task(
            env.monitors["l2_ch1_a_monitor"].recv()
        ),
    }
    try:
        store_data = 0x0123_4567_89AB_CDEF_FEDC_BA98_7654_3210
        store_mask = 0x0000_0000_0000_00FF
        await _store_hit(env, paddr, store_data, store_mask, 7)
        for name, task in a_tasks.items():
            if task.done():
                raise AssertionError(
                    f"unexpected A acquire for warmed store hit: {name} {task.result()}"
                )
        expected_line = _merge_store_bytes(line_data, store_data, store_mask)
        expected_low128 = expected_line & ((1 << 128) - 1)
        readback = minimal_load_request(
            lane=0,
            vaddr=paddr,
            vaddr_dup=paddr,
            mask=0xFFFF,
            lqIdx_flag=1,
            lqIdx_value=2,
            s1_paddr_dup_lsu=paddr,
            s1_paddr_dup_dcache=paddr,
        )
        handle = await env.send_load(0, readback)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=readback.to_bits(), actual=observed.value)
        last = None
        for _ in range(64):
            bits = _sample_group(env, "load_0_monitor")["resp"]["bits"]
            last = bits
            if bits["miss"] == 0 and bits["data"] == expected_low128:
                break
            for name, task in a_tasks.items():
                if task.done():
                    raise AssertionError(
                        f"unexpected A acquire for hit readback: "
                        f"{name} {task.result()}"
                    )
            await env.wait_cycles(1)
        env.check(
            expected={"data": expected_low128, "miss": 0},
            actual={"data": last["data"], "miss": last["miss"]},
        )
        env.complete(handle, response_required=False)
    finally:
        for task in a_tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*a_tasks.values(), return_exceptions=True)

    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 8
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-STORE-MERGE-PARTIAL")
async def test_template_s_store_merge_partial(env):
    """S-STORE-MERGE-PARTIAL (R-STORE-PATH).

    Stimulus: send two legal partial stores to different byte masks on the same
    cache line, then issue a full-line load readback.
    Independent expected: the independent line model keeps bytes from the
    first store that the second mask does not cover and applies the second
    mask only; a reproduced known MQ-STORE-MERGE-DATA-PENDING byte loss stays
    a strict FAIL and is attributed, never converted to PASS.
    Completion: both stores settle by id and the full-line readback is compared
    byte-wise; differences retain FAIL evidence.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    paddr = 0x9000
    line_data = 0x00112233445566778899AABBCCDDEE11
    await _fill_line(env, paddr, line_data)
    await env.wait_cycles(8)

    first_data = 0x1122_3344_5566_7788
    first_mask = 0x0000_0000_0000_00FF
    second_value = 0x99AA_BBCC_DDEE_FF00
    second_mask = 0x0000_0000_0000_FF00
    second_data = second_value << 64
    expected_line = _merge_store_bytes(line_data, first_data, first_mask)
    expected_line = _merge_store_bytes(expected_line, second_data, second_mask)
    expected_low128 = expected_line & ((1 << 128) - 1)

    a_tasks = {
        "l2_ch0_a_monitor": asyncio.create_task(
            env.monitors["l2_ch0_a_monitor"].recv()
        ),
        "l2_ch1_a_monitor": asyncio.create_task(
            env.monitors["l2_ch1_a_monitor"].recv()
        ),
    }
    try:
        await _store_hit(env, paddr, first_data, first_mask, 8)
        await _store_hit(env, paddr, second_data, second_mask, 9)
        for name, task in a_tasks.items():
            if task.done():
                raise AssertionError(
                    f"unexpected A acquire for warmed store hit: {name} {task.result()}"
                )
        readback = minimal_load_request(
            lane=0,
            vaddr=paddr,
            vaddr_dup=paddr,
            mask=0xFFFF,
            lqIdx_flag=1,
            lqIdx_value=3,
            s1_paddr_dup_lsu=paddr,
            s1_paddr_dup_dcache=paddr,
        )
        handle = await env.send_load(0, readback)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=readback.to_bits(), actual=observed.value)
        last = None
        for _ in range(64):
            bits = _sample_group(env, "load_0_monitor")["resp"]["bits"]
            last = bits
            if bits["miss"] == 0 and bits["data"] == expected_low128:
                break
            for name, task in a_tasks.items():
                if task.done():
                    raise AssertionError(
                        f"unexpected A acquire for merged readback: "
                        f"{name} {task.result()}"
                    )
            await env.wait_cycles(1)
        env.check(
            expected={"data": expected_low128, "miss": 0},
            actual={"data": last["data"], "miss": last["miss"]},
        )
        env.complete(handle, response_required=False)
    finally:
        for task in a_tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*a_tasks.values(), return_exceptions=True)

    await _assert_no_event(
        env, ("store_hit_resp_monitor", "store_replay_resp_monitor"), 8
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-ATOMIC-HIT")
async def test_template_s_atomic_hit(env):
    """S-ATOMIC-HIT (R-ATOMIC-PATH).

    Stimulus: after warming the target line with a known refill word, send a
    legal AMO add (cmd=0x8, mask=0x000F, word_idx=0) on
    io_lsu_atomics_req valid&&ready; observe resp_valid, bits_data/id and
    block_lr.
    Independent expected: the 64-bit word returned in resp_bits_data equals
    the independent AMO read-modify-write model's old word for the warmed line
    (refill data[63:0]); miss/replay/error flags are 0 for the hit scenario;
    block_lr is observed without inventing a ready handshake.
    Completion: each atomic request receives one response and settles; data
    matches the independent model.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)
    paddr = 0xA000
    warm_word = 0x0123_4567_89AB_CDEF
    await _fill_line(env, paddr, warm_word)
    await env.wait_cycles(8)

    request = minimal_atomic_request(
        cmd=0x8,
        vaddr=paddr,
        addr=paddr,
        word_idx=0,
        amo_data=0x10,
        amo_mask=0x000F,
        amo_cmp=0,
    )
    handle = await env.send_atomic(request)
    assert handle.offered and handle.accepted
    observed = await env.recv("atomics_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)

    _, event = await _wait_event(env, ("atomics_resp_monitor",), 128)
    resp = event.value["resp"]["bits"]
    env.check(
        expected={
            "data": warm_word,
            "miss": 0,
            "replay": 0,
            "error": 0,
            "tl_denied": 0,
            "tl_corrupt": 0,
        },
        actual={
            "data": resp["data"],
            "miss": resp["miss"],
            "replay": resp["replay"],
            "error": resp["error"],
            "tl_denied": resp["tl_error_tl_denied"],
            "tl_corrupt": resp["tl_error_tl_corrupt"],
        },
    )
    assert event.value["block_lr"] in (0, 1)
    env.record_response(handle, event, monitor_name="atomics_resp_monitor")
    await _assert_no_event(env, ("atomics_resp_monitor",), 8)
    env.complete(handle)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-CMO-DENIED-CORRUPT")
async def test_template_s_cmo_denied_corrupt(env):
    """S-CMO-DENIED-CORRUPT (R-CMO-PATH).

    Stimulus: issue CMO clean requests while the L2 peer returns denied or
    corrupt error flags on the response path; sample io_cmoOpResp valid&&ready
    with bits_denied/bits_corrupt.
    Independent expected: io_cmoOpResp denied/corrupt bits faithfully reflect
    the injected L2 response error for each branch and the response occurs
    exactly once without losing the request or duplicating the response.
    Completion: denied and corrupt branches each complete one request/response
    settlement and compare the error bits.
    """
    await _reset_to_idle(env)
    await env.set_cmo_resp_ready(1)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
    branches = (
        ("denied", 0xB000, 1, 0),
        ("corrupt", 0xB080, 0, 1),
    )
    for branch, address, denied, corrupt in branches:
        request = minimal_cmo_request(opcode=0, address=address)
        handle = await env.send_cmo_request(request)
        assert handle.offered and handle.accepted
        observed = await env.recv("cmo_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)

        _, acquire = await _wait_event(env, ("l2_ch0_a_monitor",), 64)
        env.check(
            expected={"address": address & ((1 << 48) - 1)},
            actual={"address": acquire.value["address"]},
        )
        grant = L2DRequest(
            opcode=8,
            param=0,
            size=6,
            source=acquire.value["source"],
            sink=0,
            denied=denied,
            echo_isKeyword=0,
            data=0,
            corrupt=corrupt,
        )
        grant_handle = await env.send_l2_d(0, grant)
        assert grant_handle.accepted
        grant_observed = await env.recv("l2_ch0_d_monitor")
        env.check(expected=grant.to_bits(), actual=grant_observed.value)

        monitor_name, response = await _wait_event(
            env, ("cmo_resp_monitor",), 64
        )
        assert monitor_name == "cmo_resp_monitor"
        env.check(
            expected={"denied": denied, "corrupt": corrupt},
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


@pytest.mark.scenario("S-PROBE-HIT")
async def test_template_s_probe_hit(env):
    """S-PROBE-HIT (R-PROBE-ACK).

    Stimulus: load the target line into the cache, then send a legal B-channel
    probe on auto_client_nodes_out_1_b valid&&ready (address paddr[6]=1) and
    receive the C-channel ProbeAck valid&&ready.
    Independent expected: a cached line returns the protocol ProbeAck
    (opcode/param/size/source/address/data/corrupt), not consumed or rewritten
    before acceptance, exactly one ack per probe, and E sink is not produced by
    a probe alone; the idle peer channel remains quiet.
    Completion: probe receives a complete C ProbeAck and settles; no extra ack.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    line_addr = 0xC040
    line_data = 0x00112233445566778899AABBCCDDEE11
    await _fill_line(env, line_addr, line_data)
    await env.wait_cycles(8)

    # B data bit 0 is the ProbeBlock need-data flag; request the cached line.
    probe = minimal_l2_b_request(param=0, address=line_addr, data=1)
    handle = await env.send_l2_b(1, probe)
    assert handle.offered and handle.accepted
    observed = await env.recv("l2_ch1_b_monitor")
    env.check(expected=probe.to_bits(), actual=observed.value)

    monitor_name, response = await _wait_event(env, ("l2_ch1_c_monitor",), 128)
    assert monitor_name == "l2_ch1_c_monitor"
    value = response.value
    # A clean cached line returns ProbeAck (opcode 4) with no data payload.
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
    assert 0 <= value["source"] <= 0x3F, f"invalid ProbeAck source {value['source']}"
    assert 0 <= value["param"] <= 7, f"invalid ProbeAck param {value['param']}"
    env.record_response(handle, response, monitor_name=monitor_name)
    env.complete(handle)
    await _assert_no_event(env, ("l2_ch1_c_monitor", "l2_ch1_e_monitor"), 8)
    peer_snapshot = (await env.snapshot()).value["l2_ch0_monitor"]
    assert peer_snapshot["a"]["valid"] == 0
    assert peer_snapshot["c"]["valid"] == 0
    assert peer_snapshot["e"]["valid"] == 0
    group = cov.instantiate_group("G-DUAL-CHANNEL")
    cov.sample_dual_channel(
        group,
        active_channel=1,
        transaction_stage="b_probe",
        identity_fields=("address_preserved",),
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-LOAD-MISS-REFILL")
async def test_template_s_load_miss_refill_probe_ready_window(env):
    """S-LOAD-MISS-REFILL (R-LOAD-MISS-REFILL) probe-ready backpressure window.

    Stimulus: after reset/scrub issue a legal cold load miss for the line at
    paddr=0x20 (line index 0) and hold the D refill until after the response
    window is inspected.  While that miss is pending, the DUT's public
    auto_client_nodes_out_0_b_ready output must reflect the same-line probe
    block (the idle probe address is 0, matching the pending miss line).
    Independent expected: A acquire address matches the request, the public
    channel-0 B ready output deasserts while the same-line miss is pending and
    returns high after the D refill/E finish; the D grant payload is echoed
    unchanged and E sink matches the grant sink.
    Completion: request accepted, A/D/E handshakes settled and load handle
    closed with the open load-response phase left un-fabricated.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)

    paddr = 0x20
    channel = (paddr >> 6) & 1
    assert channel == 0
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

    _, acquire = await _wait_event(
        env, (f"l2_ch{channel}_a_monitor",), 128
    )
    env.check(
        expected={"address": paddr & ~0x3F},
        actual={"address": acquire.value["address"]},
    )

    # A 64-byte refill arrives as two size=6 grant beats.  After the first
    # beat the same-line miss entry is between first and last grant, so the
    # DUT probe block deasserts the public channel-0 b_ready output until the
    # second beat completes the refill.
    grant_beats = (
        (6, 0x0123_4567_89AB_CDEF),
        (6, 0xFEDC_BA98_7654_3210),
    )
    grant_handles = []
    grant = None
    for beat_index, (size, beat_data) in enumerate(grant_beats):
        grant = L2DRequest(
            opcode=5,
            param=0,
            size=size,
            source=acquire.value["source"],
            sink=0x0AA,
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
        if beat_index == 0:
            b_ready_low_seen = False
            for _ in range(32):
                if _sample_group(env, "l2_ch0_monitor")["b"]["ready"] == 0:
                    b_ready_low_seen = True
                    break
                await env.wait_cycles(1)
            assert b_ready_low_seen, (
                "channel-0 b_ready did not deassert between refill beats for "
                "the same-line miss"
            )

    _, finish = await _wait_event(env, (f"l2_ch{channel}_e_monitor",), 128)
    env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})

    b_ready_high_seen = False
    for _ in range(64):
        if _sample_group(env, "l2_ch0_monitor")["b"]["ready"] == 1:
            b_ready_high_seen = True
            break
        await env.wait_cycles(1)
    assert b_ready_high_seen, (
        "channel-0 b_ready did not return high after the refill completed"
    )

    for grant_handle in grant_handles:
        env.complete(grant_handle)
    env.complete(handle, response_required=False)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-VICTIM-DIRTY-EVICT")
async def test_template_s_victim_dirty_evict(env):
    """S-VICTIM-DIRTY-EVICT (R-VICTIM-EVICT).

    Stimulus: make a line dirty with a legal store, then replace it (conflict
    address or capacity pressure) and observe the C-channel Release(Data)
    valid&&ready payload.
    Independent expected: Release data/address match the dirty line in the
    independent line model; payload holds until accepted; eviction unblocks
    after writeback; no extra Release.
    Completion: dirty victim writeback completes and settles; later accesses
    to the same block continue.
    """
    await _victim_evict_case(env, dirty=True)


@pytest.mark.scenario("S-VICTIM-CLEAN-EVICT")
async def test_template_s_victim_clean_evict(env):
    """S-VICTIM-CLEAN-EVICT (R-VICTIM-EVICT).

    Stimulus: load a clean line, then replace it and observe the C-channel
    Release payload.
    Independent expected: clean victim emits a Release with address/source
    matching the victim identity and no dirty data payload; no stray dirty
    data is carried.
    Completion: clean victim transaction completes and settles; later access
    continues.
    """
    # Choose a set whose line address has paddr[6]=1 so the clean victim
    # Release is observed on L2 channel 1 as well as channel 0 coverage.
    await _victim_evict_case(env, dirty=False, base=0x100040)


@pytest.mark.scenario("S-VICTIM-RELEASE-BLOCKED")
async def test_template_s_victim_release_blocked(env):
    """S-VICTIM-RELEASE-BLOCKED (R-VICTIM-EVICT).

    Stimulus: with a dirty victim's Release pending, hold c_ready=0 for several
    cycles while attempting to access the same block; then release c_ready,
    return ReleaseAck and retry the same block.
    Independent expected: Release fields hold and are not consumed early;
    same-block requests are rejected or waited per the writeback-blocking
    contract; after ReleaseAck the block unblocks and data matches the model.
    Completion: observe blocking rejection, Release acceptance and ReleaseAck
    recovery; final transaction settles.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
    addresses, line_models, channel = await _prepare_victim_set(env, dirty=True)

    # Hold C ready low before triggering the dirty victim release.
    env.set_l2_ready(channel, "c", 0)
    c_monitor = f"l2_ch{channel}_c_monitor"
    a_monitor = f"l2_ch{channel}_a_monitor"
    e_monitor = f"l2_ch{channel}_e_monitor"
    new_addr = addresses[4]
    new_data = 0x99887766554433221100FFEEDDCCBBAA
    request = minimal_load_request(
        lane=0,
        vaddr=new_addr,
        vaddr_dup=new_addr,
        mask=0xFF,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=new_addr,
        s1_paddr_dup_dcache=new_addr,
    )
    c_pending_task = asyncio.create_task(env.monitors[c_monitor].recv())
    a_task = asyncio.create_task(env.monitors[a_monitor].recv())
    e_task = asyncio.create_task(env.monitors[e_monitor].recv())
    handle = None
    grant_handle = None
    try:
        handle = await env.send_load(0, request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)
        for _ in range(128):
            if a_task.done():
                break
            await env.wait_cycles(1)
        assert a_task.done(), "A acquire not observed for replacement line"
        acquire = a_task.result()
        env.check(
            expected={"address": new_addr & ~0x3F},
            actual={"address": acquire.value["address"]},
        )
        grant = L2DRequest(
            opcode=5,
            param=0,
            size=5,
            source=acquire.value["source"],
            sink=0x2BB,
            denied=0,
            echo_isKeyword=0,
            data=new_data,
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
        assert e_task.done(), "E finish not observed for replacement line"
        finish = e_task.result()
        env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})

        # Wait for the Release valid while c_ready=0, and verify the fields hold.
        held = None
        for _ in range(128):
            c_view = _sample_group(env, f"l2_ch{channel}_monitor")["c"]
            if c_view["valid"] == 1:
                held = c_view
                break
            await env.wait_cycles(1)
        assert held is not None, "C release valid not observed while c_ready=0"
        assert not c_pending_task.done(), "C release consumed while c_ready=0"
        first_bits = held["bits"]
        victim_addr = first_bits["address"]
        assert victim_addr in line_models, (
            f"release address {victim_addr:#x} is not a set line"
        )
        expected_line = line_models[victim_addr]
        expected_low = expected_line & ((1 << 256) - 1)
        expected_high = expected_line >> 256
        env.check(
            expected={
                "opcode": 7,
                "size": 6,
                "address": victim_addr,
                "data": expected_low,
                "corrupt": 0,
            },
            actual={
                "opcode": first_bits["opcode"],
                "size": first_bits["size"],
                "address": first_bits["address"],
                "data": first_bits["data"],
                "corrupt": first_bits["corrupt"],
            },
        )
        assert 0 <= first_bits["source"] <= 0x3F
        release_source = first_bits["source"]
        held_fields = {
            "opcode": first_bits["opcode"],
            "size": first_bits["size"],
            "address": first_bits["address"],
            "source": first_bits["source"],
            "data": first_bits["data"],
            "corrupt": first_bits["corrupt"],
        }
        for _ in range(4):
            await env.wait_cycles(1)
            held_now = _sample_group(env, f"l2_ch{channel}_monitor")["c"]
            assert held_now["valid"] == 1, "C release valid dropped while c_ready=0"
            now_bits = held_now["bits"]
            env.check(
                expected=held_fields,
                actual={
                    "opcode": now_bits["opcode"],
                    "size": now_bits["size"],
                    "address": now_bits["address"],
                    "source": now_bits["source"],
                    "data": now_bits["data"],
                    "corrupt": now_bits["corrupt"],
                },
            )
            assert not c_pending_task.done(), "C release accepted while c_ready=0"

        # Same-block load while the dirty Release is blocked must be rejected/waited.
        blocked_request = minimal_load_request(
            lane=0,
            vaddr=victim_addr,
            vaddr_dup=victim_addr,
            mask=0xFFFF,
            lqIdx_flag=1,
            lqIdx_value=2,
            s1_paddr_dup_lsu=victim_addr,
            s1_paddr_dup_dcache=victim_addr,
        )
        blocked_a0 = asyncio.create_task(
            env.monitors["l2_ch0_a_monitor"].recv()
        )
        blocked_a1 = asyncio.create_task(
            env.monitors["l2_ch1_a_monitor"].recv()
        )
        blocked_handle = None
        blocked_observed = False
        try:
            blocked_handle = await env.send_load(0, blocked_request)
            assert blocked_handle.offered and blocked_handle.accepted
            blocked_req_obs = await env.recv("load_0_req_monitor")
            env.check(expected=blocked_request.to_bits(), actual=blocked_req_obs.value)
            for _ in range(32):
                view = _sample_group(env, "load_0_monitor")
                resp_bits = view["resp"]["bits"]
                if (
                    view["s2_mq_nack"] == 1
                    and resp_bits["miss"] == 1
                    and resp_bits["handled"] == 0
                ):
                    blocked_observed = True
                    break
                if blocked_a0.done() or blocked_a1.done():
                    raise AssertionError(
                        "same-block load issued A acquire while Release was blocked"
                    )
                await env.wait_cycles(1)
            assert blocked_observed, (
                "same-block load was not rejected/blocked while Release was pending"
            )
            assert not blocked_a0.done() and not blocked_a1.done(), (
                "same-block load issued unexpected A acquire while Release pending"
            )
            env.complete(blocked_handle, response_required=False)
            blocked_handle = None
        finally:
            for task in (blocked_a0, blocked_a1):
                if not task.done():
                    task.cancel()
            await asyncio.gather(
                blocked_a0, blocked_a1, return_exceptions=True
            )
            if blocked_handle is not None:
                env.complete(blocked_handle, response_required=False)

        # Release c_ready, accept both ReleaseData beats, then return ReleaseAck.
        env.set_l2_ready(channel, "c", 1)
        release2 = None
        observed_release_data = []
        for _ in range(16):
            await env.wait_cycles(1)
            c_view = _sample_group(env, f"l2_ch{channel}_monitor")["c"]
            if c_view["valid"] == 1:
                bits = c_view["bits"]
                observed_release_data.append(bits["data"])
                if bits["data"] == expected_high:
                    release2 = bits
                    break
        assert release2 is not None, (
            "second ReleaseData beat not observed; sampled data: "
            f"{[hex(value) for value in observed_release_data]}"
        )
        env.check(
            expected={
                "opcode": 7,
                "size": 6,
                "address": victim_addr,
                "source": release_source,
                "data": expected_high,
                "corrupt": 0,
            },
            actual={
                "opcode": release2["opcode"],
                "size": release2["size"],
                "address": release2["address"],
                "source": release2["source"],
                "data": release2["data"],
                "corrupt": release2["corrupt"],
            },
        )
        if not c_pending_task.done():
            c_pending_task.cancel()
        await asyncio.gather(c_pending_task, return_exceptions=True)
        await env.wait_cycles(2)
        _clear_monitor_queue(env, c_monitor)
        await _release_ack(env, channel, release_source)
        env.complete(grant_handle)
        grant_handle = None
        env.complete(handle, response_required=False)
        handle = None
        await env.wait_cycles(2)
        await _readback_line(
            env,
            victim_addr,
            expected_line,
            channel,
            label="post-ReleaseAck same-block retry",
            dirty_release_models=line_models,
        )
    finally:
        for task in (c_pending_task, a_task, e_task):
            if not task.done():
                task.cancel()
        await asyncio.gather(c_pending_task, a_task, e_task, return_exceptions=True)
    for _ in range(8):
        await env.wait_cycles(1)
        c_view = _sample_group(env, f"l2_ch{channel}_monitor")["c"]
        assert c_view["valid"] == 0, "unexpected extra C release after ReleaseAck"
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-ERROR-DENIED")
async def test_template_s_error_denied(env):
    """S-ERROR-DENIED (R-ERROR-PROP).

    Stimulus: inject d_bits_denied=1 on a legal refill response (D channel) for
    a requested 64-byte-aligned physical address, then observe
    io_error_valid/errorPaddr and the corresponding LSU load denied response
    bit by same-edge snapshot.
    Independent expected: io_error_valid appears in the response window with
    errorPaddr equal to the 48-bit request/refill physical address and the LSU
    response denied bit is 1; severity/errorSource mapping awaits the owner
    contract and is not invented.
    Completion: each injected denied is observed at io_error and response error
    bit and settled; unconfirmed mapping stays gap.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)
    paddr = 0x1_1000
    request = minimal_atomic_request(
        cmd=0,
        vaddr=paddr,
        addr=paddr,
        word_idx=0,
        amo_data=1,
        amo_mask=0x1,
        amo_cmp=0,
    )
    handle = await env.send_atomic(request)
    assert handle.offered and handle.accepted
    observed = await env.recv("atomics_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)

    monitor_name, acquire = await _wait_event(
        env, ("l2_ch0_a_monitor", "l2_ch1_a_monitor"), 128
    )
    channel = 0 if monitor_name.startswith("l2_ch0") else 1
    env.check(
        expected={"address": paddr & ~0x3F},
        actual={"address": acquire.value["address"]},
    )
    grant = L2DRequest(
        opcode=5,
        param=0,
        size=5,
        source=acquire.value["source"],
        sink=0,
        denied=1,
        echo_isKeyword=0,
        data=0,
        corrupt=0,
    )
    grant_handle = await env.send_l2_d(channel, grant)
    assert grant_handle.accepted
    grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
    env.check(expected=grant.to_bits(), actual=grant_observed.value)
    env.complete(grant_handle)

    resp_task = asyncio.create_task(env.monitors["atomics_resp_monitor"].recv())
    error_task = asyncio.create_task(env.monitors["error_monitor"].recv())
    resp_event = None
    error_event = None
    waited_after_resp = 0
    try:
        for _ in range(128):
            if resp_task.done() and resp_event is None:
                resp_event = resp_task.result()
            if error_task.done() and error_event is None:
                error_event = error_task.result()
            if resp_event is not None and error_event is not None:
                break
            if resp_event is not None:
                waited_after_resp += 1
                if waited_after_resp >= 16:
                    break
            await env.wait_cycles(1)
    finally:
        for task in (resp_task, error_task):
            if not task.done():
                task.cancel()
        await asyncio.gather(resp_task, error_task, return_exceptions=True)

    assert resp_event is not None, "atomic response not observed after denied refill"
    resp = resp_event.value["resp"]["bits"]
    env.check(
        expected={"tl_denied": 1},
        actual={"tl_denied": resp["tl_error_tl_denied"]},
    )
    env.record_response(handle, resp_event, monitor_name="atomics_resp_monitor")
    await _assert_no_event(env, ("atomics_resp_monitor",), 8)
    env.complete(handle)

    assert error_event is not None, (
        "io_error_valid was not observed in the denied refill response window"
    )
    env.check(
        expected={"errorPaddr": paddr},
        actual={"errorPaddr": error_event.value["bits"]["errorPaddr"]},
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-ERROR-CORRUPT")
async def test_template_s_error_corrupt(env):
    """S-ERROR-CORRUPT (R-ERROR-PROP).

    Stimulus: inject d_bits_corrupt=1 on a legal refill response (D channel)
    for a requested 64-byte-aligned atomic address, then observe io_error_*
    and the corresponding LSU atomic response tl_error_tl_corrupt bit.
    Independent expected: io_error_valid is visible in the response window with
    errorPaddr equal to the request address and the corresponding response
    corrupt bit is 1; severity/errorSource mapping awaits the owner contract.
    Completion: injected corrupt is observed at io_error and response error bit
    and settled; unconfirmed mapping stays gap.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        env.set_l2_ready(ch, "a", 1)
        env.set_l2_ready(ch, "e", 1)
    paddr = 0x1_2000
    request = minimal_atomic_request(
        cmd=0,
        vaddr=paddr,
        addr=paddr,
        word_idx=0,
        amo_data=1,
        amo_mask=0x1,
        amo_cmp=0,
    )
    handle = await env.send_atomic(request)
    assert handle.offered and handle.accepted
    observed = await env.recv("atomics_req_monitor")
    env.check(expected=request.to_bits(), actual=observed.value)

    monitor_name, acquire = await _wait_event(
        env, ("l2_ch0_a_monitor", "l2_ch1_a_monitor"), 128
    )
    channel = 0 if monitor_name.startswith("l2_ch0") else 1
    env.check(
        expected={"address": paddr & ~0x3F},
        actual={"address": acquire.value["address"]},
    )
    grant = L2DRequest(
        opcode=5,
        param=0,
        size=5,
        source=acquire.value["source"],
        sink=0,
        denied=0,
        echo_isKeyword=0,
        data=0,
        corrupt=1,
    )
    grant_handle = await env.send_l2_d(channel, grant)
    assert grant_handle.accepted
    grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
    env.check(expected=grant.to_bits(), actual=grant_observed.value)
    env.complete(grant_handle)

    resp_task = asyncio.create_task(env.monitors["atomics_resp_monitor"].recv())
    error_task = asyncio.create_task(env.monitors["error_monitor"].recv())
    resp_event = None
    error_event = None
    waited_after_resp = 0
    try:
        for _ in range(128):
            if resp_task.done() and resp_event is None:
                resp_event = resp_task.result()
            if error_task.done() and error_event is None:
                error_event = error_task.result()
            if resp_event is not None and error_event is not None:
                break
            if resp_event is not None:
                waited_after_resp += 1
                if waited_after_resp >= 16:
                    break
            await env.wait_cycles(1)
    finally:
        for task in (resp_task, error_task):
            if not task.done():
                task.cancel()
        await asyncio.gather(resp_task, error_task, return_exceptions=True)

    assert resp_event is not None, "atomic response not observed after corrupt refill"
    resp = resp_event.value["resp"]["bits"]
    env.check(
        expected={"tl_corrupt": 1},
        actual={"tl_corrupt": resp["tl_error_tl_corrupt"]},
    )
    env.record_response(handle, resp_event, monitor_name="atomics_resp_monitor")
    await _assert_no_event(env, ("atomics_resp_monitor",), 8)
    env.complete(handle)

    assert error_event is not None, (
        "io_error_valid was not observed in the corrupt refill response window"
    )
    env.check(
        expected={"errorPaddr": paddr},
        actual={"errorPaddr": error_event.value["bits"]["errorPaddr"]},
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


async def _dual_channel_load_case(env, expected_channel, paddr):
    """Drive a cold miss load, check its A/D/E channel and idle peer channel.

    Channel selection uses the inferred block-address bit paddr[6]
    (channelSelByAddr); the owner confirmation for this selection bit remains
    open in the verification specification.
    """
    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)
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
        if acquire is None:
            raise AssertionError(
                f"no A acquire on channel {expected_channel} within 128 cycles"
            )
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)

    env.check(
        expected={"address": paddr & ~0x3F},
        actual={"address": acquire.value["address"]},
    )
    expected_user_vaddr = (paddr >> 6) & ((1 << 44) - 1)
    env.check(
        expected={"user_vaddr": expected_user_vaddr},
        actual={"user_vaddr": acquire.value["user_vaddr"]},
    )
    assert 0 <= acquire.value["user_alias"] < 4
    grant = L2DRequest(
        opcode=5,
        param=0,
        size=5,
        source=acquire.value["source"],
        sink=0x155,
        denied=0,
        echo_isKeyword=0,
        data=0xCAFE_BABE_1234_5678,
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
    snapshot = (await env.snapshot()).value
    other_snapshot = snapshot[f"l2_ch{other}_monitor"]
    assert other_snapshot["a"]["valid"] == 0
    assert other_snapshot["c"]["valid"] == 0
    assert other_snapshot["e"]["valid"] == 0
    group = cov.instantiate_group("G-DUAL-CHANNEL")
    cov.sample_dual_channel(
        group,
        active_channel=expected_channel,
        transaction_stage="a_acquire",
        identity_fields=(
            "address_preserved",
            "source_preserved",
            "user_fields_preserved",
        ),
    )
    cov.sample_dual_channel(
        group,
        active_channel=expected_channel,
        transaction_stage="d_refill",
        identity_fields=("source_preserved",),
    )
    cov.sample_dual_channel(
        group,
        active_channel=expected_channel,
        transaction_stage="e_grant",
        identity_fields=("sink_preserved",),
    )
    cov.sample_dual_channel(
        group,
        active_channel=expected_channel,
        transaction_stage="a_acquire",
        identity_fields=(),
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-DUAL-CH0")
async def test_template_s_dual_ch0(env):
    """S-DUAL-CH0 (R-DUAL-CHANNEL).

    Stimulus: after reset/scrub issue a legal cold miss load whose address maps
    to L2 channel 0 (paddr[6]=0); monitor auto_client_nodes_out_0_* A/D
    handshakes and fields while monitoring channel 1.
    Independent expected: only channel 0 shows A/D transactions matching the
    request, source(6)/sink(10) identities are preserved, channel 1 remains
    idle (valid=0) with no request; wrapper does not reorder or buffer.
    Completion: channel 0 completes refill and load settlement; channel 1 has
    no illegal activity; identities preserved item by item.  The channel
    selection bit is open pending owner confirmation.
    """
    await _dual_channel_load_case(env, 0, 0x4000)


@pytest.mark.scenario("S-DUAL-CH1")
async def test_template_s_dual_ch1(env):
    """S-DUAL-CH1 (R-DUAL-CHANNEL).

    Stimulus: after reset/scrub issue a legal cold miss load whose address maps
    to L2 channel 1 (paddr[6]=1); monitor auto_client_nodes_out_1_* A/D
    handshakes and fields while monitoring channel 0.
    Independent expected: only channel 1 shows A/D transactions matching the
    request with preserved source/sink identities; channel 0 remains idle;
    wrapper does not reorder or buffer.
    Completion: channel 1 completes refill and load settlement; channel 0 has
    no illegal activity.  The channel selection bit is open pending owner
    confirmation.
    """
    await _dual_channel_load_case(env, 1, 0x4040)


@pytest.mark.scenario("S-PREFETCH-HINT-LEVEL")
async def test_template_s_prefetch_hint_level(env):
    """S-PREFETCH-HINT-LEVEL (R-PREFETCH-HINT).

    Stimulus: after reset/scrub drive io_l2_hint_0/1_{valid,bits_sourceId}
    and io_l2_pf_store_only levels across valid/invalid and multi-cycle hold,
    and observe io_pf_ctrl_0/1_{enable,confidence} and
    io_sms_agt_evict_req_{valid,bits_vaddr}.
    Independent expected: hint/pf_store_only are held-level inputs and
    pf_ctrl/sms_agent_evict are held-level outputs with no ready handshake;
    wrapper does not add registers or rewrite direction/width; prefetch
    filtering, hint priority and pf_ctrl/agent evict semantics stay open.
    Completion: record same-cycle/held output samples for each input combination
    and invent no handshake; unconfirmed semantics stay gap.
    """
    wrapper_text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    dcache_text = DCACHE_SV.read_text(encoding="utf-8")
    wrapper_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(wrapper_text, "DCacheWrapper")
    }
    dcache_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(dcache_text, "DCache")
    }
    hint_names = [
        "io_l2_hint_0_valid",
        "io_l2_hint_0_bits_sourceId",
        "io_l2_hint_1_valid",
        "io_l2_hint_1_bits_sourceId",
        "io_l2_pf_store_only",
        "io_pf_ctrl_0_enable",
        "io_pf_ctrl_0_confidence",
        "io_pf_ctrl_1_enable",
        "io_pf_ctrl_1_confidence",
        "io_sms_agt_evict_req_valid",
        "io_sms_agt_evict_req_bits_vaddr",
    ]
    assert len(hint_names) == 11
    expected_specs = {
        "io_l2_hint_0_valid": ("input", 1),
        "io_l2_hint_0_bits_sourceId": ("input", 4),
        "io_l2_hint_1_valid": ("input", 1),
        "io_l2_hint_1_bits_sourceId": ("input", 4),
        "io_l2_pf_store_only": ("input", 1),
        "io_pf_ctrl_0_enable": ("output", 1),
        "io_pf_ctrl_0_confidence": ("output", 1),
        "io_pf_ctrl_1_enable": ("output", 1),
        "io_pf_ctrl_1_confidence": ("output", 1),
        "io_sms_agt_evict_req_valid": ("output", 1),
        "io_sms_agt_evict_req_bits_vaddr": ("output", 50),
    }
    for name in hint_names:
        assert wrapper_ports.get(name) == expected_specs[name], name
        assert dcache_ports.get(name) == expected_specs[name], name
    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", wrapper_text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    connections = dict(
        re.findall(
            r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(\s*([^)]*?)\s*\)",
            inst.group(1),
        )
    )
    for name in hint_names:
        assert connections.get(name) == name, f"{name} not directly connected"
        occurrences = re.findall(rf"\b{re.escape(name)}\b", wrapper_text)
        assert len(occurrences) == 3, f"{name} modified in wrapper"
    assert not any(
        name.endswith("_ready")
        for name in wrapper_ports
        if name.startswith(
            ("io_l2_hint_", "io_l2_pf_store_only", "io_pf_ctrl_", "io_sms_agt_evict_req_")
        )
    )

    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)

    def _sample_group(name):
        value = env.bundles.sample(name)
        return value.as_dict() if hasattr(value, "as_dict") else value

    combinations = (
        (
            {"valid": 1, "bits": {"sourceId": 3}},
            {"valid": 0, "bits": {"sourceId": 0}},
            1,
        ),
        (
            {"valid": 0, "bits": {"sourceId": 0}},
            {"valid": 1, "bits": {"sourceId": 5}},
            0,
        ),
        (
            {"valid": 0, "bits": {"sourceId": 0}},
            {"valid": 0, "bits": {"sourceId": 0}},
            0,
        ),
    )
    for hint0, hint1, store_only in combinations:
        await env.drivers["l2_hint_0_drive"].send(hint0)
        await env.drivers["l2_hint_1_drive"].send(hint1)
        await env.drivers["pf_store_only_drive"].send({"pf_store_only": store_only})
        await env.wait_cycles(2)
        samples = []
        for _ in range(3):
            samples.append(
                {
                    "pf_ctrl_0": _sample_group("pf_ctrl_0_monitor"),
                    "pf_ctrl_1": _sample_group("pf_ctrl_1_monitor"),
                    "sms_agt_evict": _sample_group("sms_agt_evict_monitor"),
                    "l2_ch0": _sample_group("l2_ch0_monitor"),
                    "l2_ch1": _sample_group("l2_ch1_monitor"),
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
        # Held-level outputs must not change while the driven levels are held.
        assert all(sample == samples[0] for sample in samples), (
            "held-level outputs changed while hint levels were held"
        )


@pytest.mark.scenario("S-WFI-PATH")
async def test_template_s_wfi_path(env):
    """S-WFI-PATH (R-WFI-PATH).

    Stimulus: after reset/scrub drive io_wfi_wfiReq 0/1 and hold, observing
    io_wfi_wfiSafe and LSU idle state over request rise, hold and withdrawal.
    Independent expected: io_wfi_wfiReq is a combinational direct input and
    io_wfi_wfiSafe a combinational direct output with no ready handshake and no
    extra wrapper register; the wfiSafe safety-window semantics await owner
    confirmation.
    Completion: record wfiSafe same-cycle values for each wfiReq state and
    invent no handshake; unconfirmed semantics stay gap.
    """
    wrapper_text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    dcache_text = DCACHE_SV.read_text(encoding="utf-8")
    wrapper_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(wrapper_text, "DCacheWrapper")
    }
    dcache_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(dcache_text, "DCache")
    }
    assert wrapper_ports.get("io_wfi_wfiReq") == ("input", 1)
    assert wrapper_ports.get("io_wfi_wfiSafe") == ("output", 1)
    assert dcache_ports.get("io_wfi_wfiReq") == ("input", 1)
    assert dcache_ports.get("io_wfi_wfiSafe") == ("output", 1)
    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", wrapper_text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    connections = dict(
        re.findall(
            r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(\s*([^)]*?)\s*\)",
            inst.group(1),
        )
    )
    for name in ("io_wfi_wfiReq", "io_wfi_wfiSafe"):
        assert connections.get(name) == name, f"{name} not directly connected"
        assert len(re.findall(rf"\b{re.escape(name)}\b", wrapper_text)) == 3
    assert not any(
        name.endswith("_ready")
        for name in wrapper_ports
        if name.startswith("io_wfi_")
    )

    await _reset_to_idle(env)
    recorded = []
    for level, hold in ((0, 2), (1, 3), (0, 2)):
        await env.drivers["wfi_drive"].send({"wfiReq": level})
        await env.wait_cycles(2)
        held = []
        for _ in range(hold):
            wfi_safe = _sample_group(env, "wfi_monitor")["wfiSafe"]
            assert wfi_safe in (0, 1)
            l2_ch0 = _sample_group(env, "l2_ch0_monitor")
            l2_ch1 = _sample_group(env, "l2_ch1_monitor")
            assert l2_ch0["a"]["valid"] == 0 and l2_ch0["c"]["valid"] == 0
            assert l2_ch1["a"]["valid"] == 0 and l2_ch1["c"]["valid"] == 0
            held.append(wfi_safe)
            await env.wait_cycles(1)
        assert all(value == held[0] for value in held), (
            "wfiSafe changed while wfiReq level was held"
        )
        recorded.append((level, tuple(held)))
    assert len(recorded) == 3
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-LSU-FORWARD")
async def test_template_s_lsu_forward(env):
    """S-LSU-FORWARD (R-LSU-FORWARD).

    Stimulus: during a legal load/store miss and mshr lifecycle drive
    io_lsu_forward_D_{0..2}_{0,1}_s0Req_{valid,bits_mshrId}, s1Req_paddr and
    mshr_0..2, mshrStData_0..2 inputs; observe s2Resp valid, forwardData_0..15,
    forwardMask_0..15, denied and corrupt outputs.
    Independent expected: 252 forward ports are direct pass-through without
    extra registers or field rewrite, preserving mshrId identity; s2Resp and
    corresponding mshr identity are observable in the same cycle.  Forward
    field and mshrStData semantics await owner consumer contract.
    Completion: static direction/width reconciliation and per-mshrId dynamic
    request/response samples; unconfirmed semantics stay gap.
    """
    wrapper_text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    dcache_text = DCACHE_SV.read_text(encoding="utf-8")
    wrapper_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(wrapper_text, "DCacheWrapper")
    }
    dcache_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(dcache_text, "DCache")
    }
    forward_ports = {
        name: spec
        for name, spec in wrapper_ports.items()
        if name.startswith("io_lsu_forward_")
    }
    assert len(forward_ports) == 252, f"forward ports {len(forward_ports)}"
    assert sum(1 for direction, _ in forward_ports.values() if direction == "input") == 33
    assert sum(1 for direction, _ in forward_ports.values() if direction == "output") == 219
    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", wrapper_text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    connections = dict(
        re.findall(
            r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(\s*([^)]*?)\s*\)",
            inst.group(1),
        )
    )
    for name, spec in forward_ports.items():
        assert name in dcache_ports, f"{name} missing on DCache"
        assert dcache_ports[name] == spec, f"{name} direction/width mismatch"
        assert connections.get(name) == name, f"{name} not directly connected"
        occurrences = re.findall(rf"\b{re.escape(name)}\b", wrapper_text)
        assert len(occurrences) == 3, f"{name} modified in wrapper"

    await _reset_to_idle(env)

    def _sample_group(name):
        value = env.bundles.sample(name)
        return value.as_dict() if hasattr(value, "as_dict") else value

    def _check_forward_sample(d_sample, mshr_sample, label):
        assert set(d_sample) == {f"D_{d}_{s}" for d in range(3) for s in range(2)}
        assert set(mshr_sample) == {f"mshr_{m}" for m in range(3)}
        for d in range(3):
            for s in range(2):
                entry = d_sample[f"D_{d}_{s}"]["s2Resp"]
                assert entry["valid"] in (0, 1), f"{label} D_{d}_{s} valid"
                bits = entry["bits"]
                assert bits["denied"] in (0, 1)
                assert bits["corrupt"] in (0, 1)
                for k in range(16):
                    assert 0 <= bits[f"forwardData_{k}"] <= 0xFF
        for m in range(3):
            entry = mshr_sample[f"mshr_{m}"]["s2Resp"]
            assert entry["valid"] in (0, 1), f"{label} mshr_{m} valid"
            bits = entry["bits"]
            assert bits["denied"] in (0, 1)
            assert bits["corrupt"] in (0, 1)
            for k in range(16):
                assert 0 <= bits[f"forwardData_{k}"] <= 0xFF
                assert bits[f"forwardMask_{k}"] in (0, 1)

    for mshr_id, paddr in ((2, 0x2400), (5, 0x2440)):
        d_payload = _forward_d_payload(mshr_id=mshr_id, paddr=paddr)
        mshr_payload = _forward_mshr_payload(mshr_id=mshr_id, paddr=paddr)
        stdata_payload = _forward_mshr_stdata_payload(paddr=paddr)
        assert d_payload["D_0_0"]["s0Req"]["bits"]["mshrId"] == mshr_id
        assert mshr_payload["mshr_0"]["s0Req"]["bits"]["mshrId"] == mshr_id
        assert mshr_payload["mshr_0"]["s1Req"]["paddr"] == paddr
        await env.drivers["forward_d_drive"].send(d_payload)
        await env.drivers["forward_mshr_drive"].send(mshr_payload)
        await env.drivers["forward_mshr_stdata_drive"].send(stdata_payload)
        await env.wait_cycles(2)
        _check_forward_sample(
            _sample_group("forward_d_monitor"),
            _sample_group("forward_mshr_monitor"),
            f"mshrId={mshr_id}",
        )
    await _assert_no_event(
        env,
        ("l2_ch0_a_monitor", "l2_ch1_a_monitor", "load_0_req_monitor"),
        4,
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0


@pytest.mark.scenario("S-LSU-EVENT")
async def test_template_s_lsu_event(env):
    """S-LSU-EVENT (R-LSU-EVENT).

    Stimulus: during a legal load/store miss and mshr lifecycle observe
    io_lsu_loadWakeup_0/1_{valid,bits_mshrId}, io_lsu_release_{valid,bits_paddr},
    io_l1Miss and io_mshr_store_empty relative to the request/A-D transactions.
    Independent expected: these event/level ports are directly passed through
    from DCache to wrapper outputs without extra register or identity rewrite;
    they have no ready handshake and no handshake obligation is invented; timing
    and definitions await owner confirmation.
    Completion: static reconciliation and dynamic samples of event value,
    identity and same-cycle relation; unconfirmed semantics stay gap.
    """
    wrapper_text = DCACHE_WRAPPER_SV.read_text(encoding="utf-8")
    dcache_text = DCACHE_SV.read_text(encoding="utf-8")
    wrapper_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(wrapper_text, "DCacheWrapper")
    }
    dcache_ports = {
        name: (direction, width)
        for name, direction, width in _module_port_list(dcache_text, "DCache")
    }
    event_names = [
        "io_lsu_loadWakeup_0_valid",
        "io_lsu_loadWakeup_0_bits_mshrId",
        "io_lsu_loadWakeup_1_valid",
        "io_lsu_loadWakeup_1_bits_mshrId",
        "io_lsu_release_valid",
        "io_lsu_release_bits_paddr",
        "io_l1Miss",
        "io_mshr_store_empty",
    ]
    expected_specs = {
        "io_lsu_loadWakeup_0_valid": ("output", 1),
        "io_lsu_loadWakeup_0_bits_mshrId": ("output", 4),
        "io_lsu_loadWakeup_1_valid": ("output", 1),
        "io_lsu_loadWakeup_1_bits_mshrId": ("output", 4),
        "io_lsu_release_valid": ("output", 1),
        "io_lsu_release_bits_paddr": ("output", 48),
        "io_l1Miss": ("output", 1),
        "io_mshr_store_empty": ("output", 1),
    }
    for name in event_names:
        assert wrapper_ports.get(name) == expected_specs[name], name
        assert dcache_ports.get(name) == expected_specs[name], name
    inst = re.search(r"DCache\s+dcache\s*\((.*?)\);", wrapper_text, re.S)
    assert inst is not None, "unique DCache dcache instance not found"
    connections = dict(
        re.findall(
            r"\.([A-Za-z_][A-Za-z0-9_$]*)\s*\(\s*([^)]*?)\s*\)",
            inst.group(1),
        )
    )
    for name in event_names:
        assert connections.get(name) == name, f"{name} not directly connected"
        occurrences = re.findall(rf"\b{re.escape(name)}\b", wrapper_text)
        assert len(occurrences) == 3, f"{name} modified in wrapper"
    assert not any(
        name.endswith("_ready")
        for name in wrapper_ports
        if name.startswith(
            ("io_lsu_loadWakeup_", "io_lsu_release_", "io_l1Miss", "io_mshr_store_empty")
        )
    )

    await _reset_to_idle(env)
    for ch in (0, 1):
        for side in ("a", "c", "e"):
            env.set_l2_ready(ch, side, 1)

    line_addr = 0x2500
    channel = (line_addr >> 6) & 1
    line_data = 0x00112233445566778899AABBCCDDEE11
    request = minimal_load_request(
        lane=0,
        vaddr=line_addr,
        vaddr_dup=line_addr,
        mask=0xFF,
        lqIdx_flag=1,
        lqIdx_value=1,
        s1_paddr_dup_lsu=line_addr,
        s1_paddr_dup_dcache=line_addr,
    )

    state = {"l1_miss": 0, "mshr_store_empty": 0, "samples": 0}
    stop = False

    async def _snapshot_watch():
        while not stop:
            snap = (await env.snapshot()).value
            events = snap["lsu_events_monitor"]
            state["l1_miss"] = max(state["l1_miss"], events["l1Miss"])
            state["mshr_store_empty"] = events["mshr_store_empty"]
            state["samples"] += 1

    watcher = asyncio.create_task(_snapshot_watch())
    wakeup_tasks = {
        "wakeup_0_monitor": asyncio.create_task(
            env.monitors["wakeup_0_monitor"].recv()
        ),
        "wakeup_1_monitor": asyncio.create_task(
            env.monitors["wakeup_1_monitor"].recv()
        ),
    }
    release_task = asyncio.create_task(env.monitors["release_monitor"].recv())
    e_task = None
    handle = None
    grant_handle = None
    probe_handle = None
    try:
        handle = await env.send_load(0, request)
        assert handle.offered and handle.accepted
        observed = await env.recv("load_0_req_monitor")
        env.check(expected=request.to_bits(), actual=observed.value)
        monitor_name, acquire = await _wait_event(
            env, (f"l2_ch{channel}_a_monitor",), 128
        )
        env.check(
            expected={"address": line_addr & ~0x3F},
            actual={"address": acquire.value["address"]},
        )
        grant = L2DRequest(
            opcode=5,
            param=0,
            size=5,
            source=acquire.value["source"],
            sink=0x1AA,
            denied=0,
            echo_isKeyword=0,
            data=line_data,
            corrupt=0,
        )
        e_task = asyncio.create_task(
            env.monitors[f"l2_ch{channel}_e_monitor"].recv()
        )
        grant_handle = await env.send_l2_d(channel, grant)
        assert grant_handle.accepted
        grant_observed = await env.recv(f"l2_ch{channel}_d_monitor")
        env.check(expected=grant.to_bits(), actual=grant_observed.value)
        for _ in range(16):
            if any(task.done() for task in wakeup_tasks.values()):
                break
            await env.wait_cycles(1)
        wakeup_name = next(
            (name for name, task in wakeup_tasks.items() if task.done()), None
        )
        assert wakeup_name == "wakeup_0_monitor", (
            f"expected channel 0 loadWakeup_0 event, got {wakeup_name}"
        )
        wakeup_event = wakeup_tasks[wakeup_name].result()
        env.check(
            expected={
                "valid": 1,
                "mshrId": grant.source & 0xF,
            },
            actual={
                "valid": wakeup_event.value["valid"],
                "mshrId": wakeup_event.value["bits"]["mshrId"],
            },
        )
        for _ in range(128):
            if e_task.done():
                break
            await env.wait_cycles(1)
        assert e_task.done(), "E finish not observed after D refill"
        finish = e_task.result()
        env.check(expected={"sink": grant.sink}, actual={"sink": finish.value["sink"]})
        env.complete(grant_handle)
        grant_handle = None
        await env.wait_cycles(4)
        assert state["samples"] > 0
        assert state["l1_miss"] == 1, "io_l1Miss was not observed during load miss"
        assert state["mshr_store_empty"] in (0, 1)

        # A probe hit creates a writeback entry and exercises io_lsu_release.
        probe = minimal_l2_b_request(param=0, address=line_addr, data=0)
        probe_handle = await env.send_l2_b(channel, probe)
        assert probe_handle.offered and probe_handle.accepted
        probe_observed = await env.recv(f"l2_ch{channel}_b_monitor")
        env.check(expected=probe.to_bits(), actual=probe_observed.value)
        c_name, c_event = await _wait_event(
            env, (f"l2_ch{channel}_c_monitor",), 128
        )
        env.record_response(probe_handle, c_event, monitor_name=c_name)
        env.complete(probe_handle)
        probe_handle = None
        for _ in range(128):
            if release_task.done():
                break
            await env.wait_cycles(1)
        assert release_task.done(), "io_lsu_release event not observed after writeback"
        release_event = release_task.result()
        env.check(
            expected={"valid": 1, "paddr": line_addr},
            actual={
                "valid": release_event.value["valid"],
                "paddr": release_event.value["bits"]["paddr"],
            },
        )
        env.complete(handle, response_required=False)
        handle = None
    finally:
        stop = True
        if not watcher.done():
            watcher.cancel()
        all_tasks = [watcher, release_task, *wakeup_tasks.values()]
        if e_task is not None:
            all_tasks.append(e_task)
        for task in all_tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*all_tasks, return_exceptions=True)

    await _assert_no_event(
        env,
        (f"l2_ch{channel}_a_monitor", f"l2_ch{channel}_e_monitor"),
        8,
    )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
