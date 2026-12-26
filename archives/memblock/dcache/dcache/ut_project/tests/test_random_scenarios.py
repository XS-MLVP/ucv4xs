"""Constrained-random scenario tests on the real native DCache DUT.

Each node is tagged `@pytest.mark.random` and linked to a declared scenario
from `ut_project/docs/spec/verification/DCache.md` with
`@pytest.mark.scenario(...)`.  Stimulus values (addresses/sets, line data,
masks, store data, atomic operands and backpressure choice) are drawn from a
bounded legal subset using `random.Random(seed)` with the requested runner
seed injected through the root `seed` fixture, so every node is reproducible.

Expected values come only from the existing independent oracles
(O-BYTE/O-ALU/O-TL/O-VICTIM/O-ID/O-INPUT) implemented in `checker.py` and
`env`: the independent byte ledger is updated only by input requests and the
environment-returned GrantData; the atomics ALU is independent of the DUT;
and each request obligation is settled through the public env API with a
bounded `finish()`.  No test reads DUT internal state or weakens comparisons.
"""

from __future__ import annotations

import asyncio
import random

import pytest

from transactions import (
    AtomicRequest,
    L2GrantData,
    LoadRequest,
    PrefetchRequest,
    ProbeRequest,
    StoreRequest,
)

from test_scenario_templates import (
    REFILL_WINDOW_CYCLES,
    RESPONSE_OFFSET,
    _c_handshakes,
    _collect_store_responses,
    _evict_release_scenario,
    _fill_line,
    _hit_load,
    _line_pattern,
    _merge_store_line,
    _reset_and_settle,
    _snapshot_at,
    _store_and_wait_response,
    _wait_for_snapshot,
)

pytestmark = [pytest.mark.random]

MASK64 = (1 << 64) - 1
MASK128 = (1 << 128) - 1


class _Uids:
    """Unique per-test UID allocator (checker rejects duplicate UIDs)."""

    def __init__(self, start: int) -> None:
        self.value = start

    def next(self) -> int:
        self.value += 1
        return self.value


def _rand_line_address(rng, used, *, channel=None):
    """Draw a 64B-aligned 48-bit line address; optionally fix paddr[6]."""

    while True:
        set_index = rng.randrange(256)
        if channel is not None:
            set_index = (set_index & 0xFE) | channel
        tag = rng.randrange(1, 1 << 20)
        address = (tag << 14) | (set_index << 6)
        if address not in used:
            used.add(address)
            return address


def _pair_xor(address):
    """Candidate vaddr set-hash upper 2 bits from the real set-index hash."""

    value = 0
    for shift in range(12, 48, 2):
        value ^= (address >> shift) & 0x3
    return value


def _set_index(address):
    """Candidate 8-bit set index hash (upper pair XOR, low vaddr[11:6])."""

    return (_pair_xor(address) << 6) | ((address >> 6) & 0x3F)


def _rand_same_set_lines(rng, count=5):
    """Draw distinct line addresses that hash to one set index."""

    set_low6 = rng.randrange(64)
    target = rng.randrange(4)
    lines = []
    seen = set()
    while len(lines) < count:
        pairs = [rng.randrange(4) for _ in range(17)]
        last = target
        for pair in pairs:
            last ^= pair
        upper = 0
        for index, pair in enumerate(pairs + [last]):
            upper |= pair << (2 * index)
        address = (upper << 12) | (set_low6 << 6)
        if address not in seen:
            seen.add(address)
            lines.append(address)
    return lines


def _rand_distinct_set_lines(rng, count=3):
    """Draw distinct line addresses with distinct candidate set indices."""

    lines = []
    used = set()
    seen_sets = set()
    while len(lines) < count:
        address = _rand_line_address(rng, used)
        index = _set_index(address)
        if index in seen_sets:
            continue
        seen_sets.add(index)
        lines.append(address)
    return lines


def _rand_line_data(rng):
    return _line_pattern(rng.randrange(256))


def _rand_mask16(rng):
    return rng.randrange(1, 1 << 16)


def _rand_store_mask(rng, *, low16_required=True):
    mask = rng.getrandbits(64)
    if low16_required:
        mask |= rng.randrange(1, 1 << 16)
    return mask & MASK64


def _rand_partial_store_mask(rng):
    low = rng.randrange(1, 1 << 16)
    high = rng.getrandbits(48) << 16
    if high == 0:
        high = 1 << rng.randrange(16, 64)
    return (low | high) & MASK64


def _fresh_store_id(rng, exclude):
    for _ in range(64):
        candidate = rng.randrange(64)
        if candidate not in exclude:
            return candidate
    raise AssertionError("could not draw a fresh 6-bit store id")


async def _ensure_cycle(env, cycle):
    if env.monitor.cycle < cycle:
        await env.advance(cycle - env.monitor.cycle)
    return _snapshot_at(env, cycle)


async def _atomic_response(env, context):
    checked = env.monitor.cycle - 1
    snapshots = []
    for _ in range(80):
        for snap in env.snapshots():
            if snap.cycle <= checked:
                continue
            if snap.u("io_lsu_atomics_resp_valid") == 1:
                snapshots.append(snap)
        checked = env.monitor.cycle
        if snapshots:
            break
        await env.advance(1)
    assert snapshots, f"{context}: no resp_valid observed"
    await env.advance(8)
    for snap in env.snapshots():
        if snap.cycle > checked and snap.u("io_lsu_atomics_resp_valid") == 1:
            snapshots.append(snap)
    assert len(snapshots) == 1, (
        f"{context}: expected exactly one resp_valid, got {len(snapshots)}"
    )
    return snapshots[0]


async def _check_full_line_readback(env, address, expected_line, uid, context):
    for offset in (0, 16, 32, 48):
        readback = await _hit_load(
            env, address=address + offset, mask=0xFFFF, uid=uid
        )
        expected_mem = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address + offset, 16), 0xFFFF
        )
        expected_indep = env.checker.memory.mask_window(
            (expected_line >> (8 * offset)) & MASK128, 0xFFFF
        )
        assert readback == expected_mem == expected_indep, (
            f"{context} offset={offset}: readback={readback:#034x} "
            f"ledger={expected_mem:#034x} independent={expected_indep:#034x}"
        )
        print(
            f"RANDOM-READBACK {context} addr={address + offset:#x} "
            f"data={readback:#034x}"
        )
        uid += 1
    return uid


@pytest.mark.scenario("S-LOAD-MASK")
async def test_random_load_mask_windows(env, seed):
    """S-LOAD-MASK constrained random: random window/mask/data vs O-BYTE."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(11000)
    used = set()
    for _ in range(3):
        line_addr = _rand_line_address(rng, used)
        line_data = _rand_line_data(rng)
        await _fill_line(
            env, address=line_addr, line_data=line_data, uid=uids.next()
        )
        for _ in range(3):
            offset = rng.choice((0, 16, 32, 48))
            address = line_addr + offset
            mask = _rand_mask16(rng)
            compared = await _hit_load(
                env, address=address, mask=mask, uid=uids.next()
            )
            expected = env.checker.memory.mask_window(
                env.checker.memory.read_aligned_window(address, 16), mask
            )
            assert compared == expected, (
                f"random load-mask addr={address:#x} mask={mask:#06x}: "
                f"{compared:#034x} != {expected:#034x}"
            )
            print(
                f"RANDOM-LOAD-MASK addr={address:#x} mask={mask:#06x} "
                f"data={compared:#034x}"
            )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-LOAD-LANE")
async def test_random_load_lane_concurrent(env, seed):
    """S-LOAD-LANE constrained random: three lanes, random lines/masks."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(12000)
    used = set()
    lane_addresses = _rand_distinct_set_lines(rng, 3)
    specs = []
    for lane, address in enumerate(lane_addresses):
        line_data = _rand_line_data(rng)
        if lane == 0:
            mask = rng.randrange(1, 1 << 8)
        elif lane == 1:
            mask = rng.randrange(1, 1 << 4) << 8
        else:
            mask = rng.randrange(1, 1 << 4) << 12
        await _fill_line(
            env, address=address, line_data=line_data, uid=uids.next()
        )
        specs.append((lane, address, line_data, mask, uids.next()))

    requests = [
        LoadRequest.minimal(address=address, lane=lane, mask=mask, uid=uid)
        for lane, address, line_data, mask, uid in specs
    ]
    receipts = await asyncio.gather(*(env.send_load(req) for req in requests))
    assert len(receipts) == 3
    for req, receipt in zip(requests, receipts):
        assert receipt.accepted
        assert (
            receipt.kind == "load"
            and receipt.uid == req.uid
            and receipt.lane == req.lane
        )
        assert receipt.offered_cycle <= receipt.accepted_cycle

    max_accepted = max(r.accepted_cycle for r in receipts)
    if env.monitor.cycle < max_accepted + RESPONSE_OFFSET:
        await env.advance(max_accepted + RESPONSE_OFFSET - env.monitor.cycle)
    for (
        lane,
        address,
        line_data,
        mask,
        uid,
    ), req, receipt in zip(specs, requests, receipts):
        response = _snapshot_at(env, receipt.accepted_cycle + RESPONSE_OFFSET)
        env.checker.check_fields(
            response,
            {f"io_lsu_load_{lane}_resp_bits_miss": 0},
            context=f"random-lane{lane}-hit uid={uid}",
        )
        compared = env.check_load_response(
            response,
            lane=lane,
            address=address,
            mask=mask,
            context=f"random-lane{lane} uid={uid} mask={mask:#06x}",
        )
        expected = env.checker.memory.mask_window(line_data, mask)
        assert compared == expected, (
            f"random lane{lane}: compared={compared:#034x} "
            f"expected={expected:#034x}"
        )
        print(
            f"RANDOM-LOAD-LANE lane={lane} addr={address:#x} "
            f"mask={mask:#06x} data={compared:#034x}"
        )
        env.record_response(
            ("load", uid),
            cycle=response.cycle,
            detail=f"random lane{lane} mask={mask:#06x}",
        )
        env.complete_obligation(("load", uid), cycle=response.cycle)
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-MISS-LOAD")
async def test_random_miss_load_refill_readback(env, seed):
    """S-MISS-LOAD constrained random: random cold line address/data refill."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(13000)
    used = set()
    for _ in range(2):
        address = _rand_line_address(rng, used)
        line_data = _rand_line_data(rng)
        request = LoadRequest.minimal(address=address, uid=uids.next())
        receipt = await env.send_load(request)
        assert receipt.accepted
        observation = await env.wait_for_l2_a_request(timeout_cycles=32)
        env.check_l2_a_request(
            observation,
            request,
            expected_channel=(address >> 6) & 1,
            expected_opcode=6,
            context=f"random-miss-load-A uid={request.uid}",
        )
        assert observation.opcode == 6 and observation.size == 6
        assert 0 <= observation.source <= 15
        await env.advance(1)
        miss_snapshot = await _ensure_cycle(
            env, receipt.accepted_cycle + RESPONSE_OFFSET
        )
        env.checker.check_fields(
            miss_snapshot,
            {"io_lsu_load_0_resp_bits_miss": 1},
            context=f"random-miss-load-first-miss uid={request.uid}",
        )
        env.record_response(
            ("load", request.uid),
            cycle=miss_snapshot.cycle,
            detail="random cold miss response",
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
        assert len(events) == 2
        await env.advance(REFILL_WINDOW_CYCLES)
        env.complete_obligation(("load", request.uid), cycle=miss_snapshot.cycle)

        for offset in (0, 16):
            mask = _rand_mask16(rng)
            compared = await _hit_load(
                env,
                address=address + offset,
                mask=mask,
                uid=uids.next(),
            )
            expected = env.checker.memory.mask_window(
                env.checker.memory.read_aligned_window(address + offset, 16),
                mask,
            )
            line_window = (line_data >> (8 * offset)) & MASK128
            assert (
                compared
                == expected
                == env.checker.memory.mask_window(line_window, mask)
            ), (
                f"random miss-load replay addr={address + offset:#x} "
                f"mask={mask:#06x}: {compared:#034x} != {expected:#034x}"
            )
            print(
                f"RANDOM-MISS-LOAD addr={address + offset:#x} "
                f"mask={mask:#06x} data={compared:#034x}"
            )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-STORE-MISS")
async def test_random_store_miss_full_partial(env, seed):
    """S-STORE-MISS constrained random: full-mask vs random partial mask."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(14000)
    used = set()
    for label in ("full", "partial"):
        address = _rand_line_address(rng, used)
        line_data = _rand_line_data(rng)
        store_data = _rand_line_data(rng)
        if label == "full":
            mask = MASK64
            expected_opcode = 7
        else:
            mask = _rand_partial_store_mask(rng)
            expected_opcode = 6
        store_id = rng.randrange(64)
        request = StoreRequest.minimal(
            address=address,
            data=store_data,
            mask=mask,
            id=store_id,
            uid=uids.next(),
        )
        receipt = await env.send_store(request)
        assert receipt.accepted
        observation = await env.wait_for_l2_a_request(timeout_cycles=64)
        env.check_l2_a_request(
            observation,
            request,
            expected_channel=(address >> 6) & 1,
            expected_opcode=expected_opcode,
            context=f"random-store-miss-{label}-A uid={request.uid}",
        )
        assert observation.opcode == expected_opcode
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
        events = await env.send_grant_data(grant, line_address=address)
        assert len(events) == 2
        env.checker.memory.apply_store(address, store_data, mask)
        await env.advance(REFILL_WINDOW_CYCLES)
        found = await _collect_store_responses(env, [(request, receipt)])
        kind, _ = found[store_id]
        print(
            f"RANDOM-STORE-MISS {label}: addr={address:#x} mask={mask:#018x} "
            f"kind={kind} id={store_id}"
        )
        expected_line = _merge_store_line(line_data, store_data, mask)
        next_uid = await _check_full_line_readback(
            env,
            address,
            expected_line,
            uids.next(),
            f"random-store-miss-{label}",
        )
        uids.value = max(uids.value, next_uid - 1)
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-MISS-CH")
async def test_random_miss_channel_backpressure(env, seed):
    """S-MISS-CH constrained random: random channel-0/1 lines and backpressure."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(15000)
    used = set()
    addr0 = _rand_line_address(rng, used, channel=0)
    addr1 = _rand_line_address(rng, used, channel=1)
    line0 = _rand_line_data(rng)
    line1 = _rand_line_data(rng)

    env.set_l2_ready(0, a=0)
    req0 = LoadRequest.minimal(address=addr0, lane=0, uid=uids.next())
    receipt0 = await env.send_load(req0)
    assert receipt0.accepted
    held = await _wait_for_snapshot(
        env,
        lambda s: s.u("auto_client_nodes_out_0_a_valid") == 1
        and s.u("auto_client_nodes_out_0_a_ready") == 0,
        min_cycle=receipt0.accepted_cycle,
        timeout_cycles=32,
        context="random-miss-ch blocked channel0 A offer",
    )
    env.checker.check_outputs_known(held)

    req1 = LoadRequest.minimal(address=addr1, lane=1, uid=uids.next())
    receipt1 = await env.send_load(req1)
    assert receipt1.accepted
    obs1 = await env.wait_for_l2_a_request(channel=1, timeout_cycles=32)
    env.check_l2_a_request(
        obs1,
        req1,
        expected_channel=1,
        expected_opcode=6,
        context=f"random-miss-ch A channel1 uid={req1.uid}",
    )

    miss0 = await _ensure_cycle(env, receipt0.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        miss0,
        {"io_lsu_load_0_resp_bits_miss": 1},
        context=f"random-miss-ch channel0 first miss uid={req0.uid}",
    )
    env.record_response(
        ("load", req0.uid), cycle=miss0.cycle, detail="random ch0 cold miss"
    )
    miss1 = await _ensure_cycle(env, receipt1.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        miss1,
        {"io_lsu_load_1_resp_bits_miss": 1},
        context=f"random-miss-ch channel1 first miss uid={req1.uid}",
    )
    env.record_response(
        ("load", req1.uid), cycle=miss1.cycle, detail="random ch1 cold miss"
    )

    await env.advance(1)
    bit5_1 = (addr1 >> 5) & 1
    grant1 = L2GrantData(
        channel=obs1.channel,
        source=obs1.source,
        data=line1,
        echo0=bit5_1,
        echo1=bit5_1 ^ 1,
    )
    events1 = await env.send_grant_data(grant1, line_address=addr1)
    assert len(events1) == 2
    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("load", req1.uid), cycle=miss1.cycle)
    compared1 = await _hit_load(
        env, address=addr1, lane=1, mask=0xFFFF, uid=uids.next()
    )
    expected1 = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(addr1, 16), 0xFFFF
    )
    assert compared1 == expected1 == env.checker.memory.mask_window(line1, 0xFFFF)

    env.set_l2_ready(0, a=1)
    obs0 = await env.wait_for_l2_a_request(channel=0, timeout_cycles=32)
    env.check_l2_a_request(
        obs0,
        req0,
        expected_channel=0,
        expected_opcode=6,
        context=f"random-miss-ch A channel0 uid={req0.uid}",
    )
    await env.advance(1)
    bit5_0 = (addr0 >> 5) & 1
    grant0 = L2GrantData(
        channel=obs0.channel,
        source=obs0.source,
        data=line0,
        echo0=bit5_0,
        echo1=bit5_0 ^ 1,
    )
    events0 = await env.send_grant_data(grant0, line_address=addr0)
    assert len(events0) == 2
    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("load", req0.uid), cycle=miss0.cycle)
    compared0 = await _hit_load(env, address=addr0, mask=0xFFFF, uid=uids.next())
    expected0 = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(addr0, 16), 0xFFFF
    )
    assert compared0 == expected0 == env.checker.memory.mask_window(line0, 0xFFFF)
    print(
        f"RANDOM-MISS-CH addr0={addr0:#x} addr1={addr1:#x} "
        f"line0={compared0:#034x} line1={compared1:#034x}"
    )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-PREFETCH")
async def test_random_prefetch_install_demand_load(env, seed):
    """S-PREFETCH constrained random: random line/data, fixed candidate source."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(16000)
    used = set()
    for _ in range(2):
        address = _rand_line_address(rng, used)
        line_data = _rand_line_data(rng)
        source_value = 2
        request = PrefetchRequest(
            paddr=address,
            vaddr=address,
            pf_source_value=source_value,
            uid=uids.next(),
        )
        receipt = await env.send_prefetch(request)
        assert receipt.accepted
        assert receipt.kind == "prefetch" and receipt.uid == request.uid
        env.record_response(
            ("prefetch", request.uid),
            cycle=receipt.accepted_cycle,
            detail=f"random prefetch pf_source={source_value}",
        )
        observation = await env.wait_for_l2_a_request(timeout_cycles=64)
        env.check_l2_a_request(
            observation,
            request,
            expected_channel=(address >> 6) & 1,
            expected_opcode=6,
            context=f"random-prefetch-A uid={request.uid}",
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
        env.complete_obligation(("prefetch", request.uid), cycle=receipt.accepted_cycle)

        demand = LoadRequest.minimal(address=address, mask=0xFFFF, uid=uids.next())
        demand_receipt = await env.send_load(demand)
        assert demand_receipt.accepted
        await env.advance(RESPONSE_OFFSET)
        response = _snapshot_at(
            env, demand_receipt.accepted_cycle + RESPONSE_OFFSET
        )
        env.checker.check_fields(
            response,
            {"io_lsu_load_0_resp_bits_miss": 0},
            context=f"random-prefetch-demand-hit uid={demand.uid}",
        )
        compared = env.check_load_response(
            response,
            lane=0,
            address=address,
            mask=0xFFFF,
            context=f"random-prefetch-demand-data uid={demand.uid}",
        )
        expected = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), 0xFFFF
        )
        assert compared == expected == env.checker.memory.mask_window(
            line_data, 0xFFFF
        )
        print(
            f"RANDOM-PREFETCH addr={address:#x} pf_source={source_value} "
            f"meta_prefetch={response.u('io_lsu_load_0_resp_bits_meta_prefetch')} "
            f"data={compared:#034x}"
        )
        env.record_response(
            ("load", demand.uid),
            cycle=response.cycle,
            detail=f"random demand hit meta_prefetch="
            f"{response.u('io_lsu_load_0_resp_bits_meta_prefetch')}",
        )
        env.complete_obligation(("load", demand.uid), cycle=response.cycle)
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-STORE-HIT")
async def test_random_store_hit_mask_update(env, seed):
    """S-STORE-HIT constrained random: random mask/data store hit + readback."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(17000)
    used = set()
    for _ in range(2):
        address = _rand_line_address(rng, used)
        line_data = _rand_line_data(rng)
        await _fill_line(
            env, address=address, line_data=line_data, uid=uids.next()
        )
        store_data = _rand_line_data(rng)
        mask = _rand_store_mask(rng, low16_required=True)
        store_id = rng.randrange(64)
        request = StoreRequest.minimal(
            address=address,
            data=store_data,
            mask=mask,
            id=store_id,
            uid=uids.next(),
        )
        receipt = await env.send_store(request)
        assert receipt.accepted
        found = await _collect_store_responses(env, [(request, receipt)])
        kind, snap = found[store_id]
        assert kind == "hit", (
            f"random store-hit addr={address:#x} expected hit, got {kind}"
        )
        env.checker.check_fields(
            snap,
            {"io_lsu_store_main_pipe_hit_resp_bits_id": store_id},
            context=f"random-store-hit-id uid={request.uid}",
        )
        expected_line = _merge_store_line(line_data, store_data, mask)
        print(
            f"RANDOM-STORE-HIT addr={address:#x} mask={mask:#018x} "
            f"id={store_id}"
        )
        next_uid = await _check_full_line_readback(
            env,
            address,
            expected_line,
            uids.next(),
            "random-store-hit",
        )
        uids.value = max(uids.value, next_uid - 1)
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-STORE-MERGE")
async def test_random_store_merge_partial_masks(env, seed):
    """S-STORE-MERGE constrained random: two random partial masks/data."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(18000)
    used = set()
    address = _rand_line_address(rng, used)
    line_data = _rand_line_data(rng)
    data1 = _rand_line_data(rng)
    data2 = _rand_line_data(rng)
    mask1 = _rand_store_mask(rng, low16_required=True)
    mask2 = _rand_store_mask(rng, low16_required=True)
    id1 = rng.randrange(64)
    id2 = _fresh_store_id(rng, {id1})

    req1 = StoreRequest.minimal(
        address=address, data=data1, mask=mask1, id=id1, uid=uids.next()
    )
    receipt1 = await env.send_store(req1)
    assert receipt1.accepted
    observation = await env.wait_for_l2_a_request(timeout_cycles=64)
    env.check_l2_a_request(
        observation,
        req1,
        expected_channel=(address >> 6) & 1,
        expected_opcode=6,
        context=f"random-store-merge-A uid={req1.uid}",
    )
    assert 0 <= observation.source <= 15

    req2 = StoreRequest.minimal(
        address=address, data=data2, mask=mask2, id=id2, uid=uids.next()
    )
    receipt2 = await env.send_store(req2)
    assert receipt2.accepted
    await env.advance(1)
    bit5 = (address >> 5) & 1
    grant = L2GrantData(
        channel=observation.channel,
        source=observation.source,
        data=line_data,
        echo0=bit5,
        echo1=bit5 ^ 1,
    )
    events = await env.send_grant_data(grant, line_address=address)
    assert len(events) == 2
    env.checker.memory.apply_store(address, data1, mask1)
    env.checker.memory.apply_store(address, data2, mask2)
    await env.advance(REFILL_WINDOW_CYCLES)

    found = await _collect_store_responses(
        env, [(req1, receipt1), (req2, receipt2)]
    )
    kind1, snap1 = found[id1]
    kind2, snap2 = found[id2]
    print(
        f"RANDOM-STORE-MERGE addr={address:#x} mask1={mask1:#018x} "
        f"mask2={mask2:#018x} first={kind1}@{snap1.cycle} "
        f"second={kind2}@{snap2.cycle}"
    )

    retry_exclude = {id1, id2}
    for label, kind, data, mask in (
        ("first", kind1, data1, mask1),
        ("second", kind2, data2, mask2),
    ):
        if kind != "replay":
            continue
        retry_id = _fresh_store_id(rng, retry_exclude)
        retry_exclude.add(retry_id)
        retry = StoreRequest.minimal(
            address=address,
            data=data,
            mask=mask,
            id=retry_id,
            uid=uids.next(),
        )
        retry_receipt = await env.send_store(retry)
        assert retry_receipt.accepted
        retry_found = await _collect_store_responses(
            env, [(retry, retry_receipt)]
        )
        kind_retry, _ = retry_found[retry_id]
        assert kind_retry == "hit", (
            f"random store-merge {label} replay retry expected hit, "
            f"got {kind_retry}"
        )

    expected_line = _merge_store_line(line_data, data1, mask1)
    expected_line = _merge_store_line(expected_line, data2, mask2)
    next_uid = await _check_full_line_readback(
        env, address, expected_line, uids.next(), "random-store-merge"
    )
    uids.value = max(uids.value, next_uid - 1)
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-EVICT-DIRTY")
async def test_random_evict_dirty_release(env, seed):
    """S-EVICT-DIRTY constrained random: random set/tags/data/masks."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(19000)
    lines = _rand_same_set_lines(rng, 5)
    for tag in range(4):
        await _fill_line(
            env,
            address=lines[tag],
            line_data=_rand_line_data(rng),
            uid=uids.next(),
        )
    for tag in range(4):
        store = StoreRequest.minimal(
            address=lines[tag],
            data=_rand_line_data(rng),
            mask=_rand_store_mask(rng, low16_required=True),
            id=tag,
            uid=uids.next(),
        )
        _, kind = await _store_and_wait_response(env, store)
        assert kind == "hit", (
            f"random evict-dirty store {tag} expected hit, got {kind}"
        )
    await _evict_release_scenario(
        env,
        lines=lines,
        new_line_data=_rand_line_data(rng),
        uid_load=uids.next(),
        uid_readback=uids.next(),
        expect_dirty=True,
    )
    print(
        f"RANDOM-EVICT-DIRTY set={lines[0] >> 6 & 0xFF:#x} "
        f"lines={[hex(x) for x in lines]}"
    )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-EVICT-CLEAN")
async def test_random_evict_clean_release(env, seed):
    """S-EVICT-CLEAN constrained random: random set/tags/data."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(20000)
    lines = _rand_same_set_lines(rng, 5)
    for tag in range(4):
        await _fill_line(
            env,
            address=lines[tag],
            line_data=_rand_line_data(rng),
            uid=uids.next(),
        )
    await _evict_release_scenario(
        env,
        lines=lines,
        new_line_data=_rand_line_data(rng),
        uid_load=uids.next(),
        uid_readback=uids.next(),
        expect_dirty=False,
    )
    print(
        f"RANDOM-EVICT-CLEAN set={lines[0] >> 6 & 0xFF:#x} "
        f"lines={[hex(x) for x in lines]}"
    )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-PROBE")
async def test_random_probe_resident_response(env, seed):
    """S-PROBE constrained random: random lines/data, clean/dirty + backpressure."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(21000)
    used = set()

    def collect_c(start_cycle):
        events = []
        for snap in env.snapshots():
            if snap.cycle < start_cycle:
                continue
            events.extend(_c_handshakes(snap))
        return events

    async def probe_case(label, *, need_data, setup_dirty, backpressure):
        address = _rand_line_address(rng, used, channel=0)
        line_data = _rand_line_data(rng)
        await _fill_line(
            env, address=address, line_data=line_data, uid=uids.next()
        )
        if setup_dirty:
            store = StoreRequest.minimal(
                address=address,
                data=_rand_line_data(rng),
                mask=_rand_store_mask(rng, low16_required=True),
                id=rng.randrange(64),
                uid=uids.next(),
            )
            _, kind = await _store_and_wait_response(env, store)
            assert kind == "hit", (
                f"random probe {label}: dirty store expected hit, got {kind}"
            )
        if backpressure:
            env.set_l2_ready(0, c=0)
            env.set_l2_ready(1, c=0)
        probe_start = env.monitor.cycle
        probe = ProbeRequest(
            channel=0,
            address=address,
            param=0,
            data=(_pair_xor(address) << 1) | (1 if need_data else 0),
        )
        b_event = await env.send_probe(probe)
        assert b_event is not None
        if backpressure:
            held = await _wait_for_snapshot(
                env,
                lambda s: (
                    s.u("auto_client_nodes_out_0_c_valid") == 1
                    and s.u("auto_client_nodes_out_0_c_ready") == 0
                )
                or (
                    s.u("auto_client_nodes_out_1_c_valid") == 1
                    and s.u("auto_client_nodes_out_1_c_ready") == 0
                ),
                min_cycle=probe_start,
                timeout_cycles=40,
                context=f"random-probe-{label} C backpressure",
            )
            env.checker.check_outputs_known(held)
            env.set_l2_ready(0, c=1)
            env.set_l2_ready(1, c=1)
        needed_beats = 2 if need_data else 1
        c_events = []
        for _ in range(80):
            c_events = collect_c(probe_start)
            if len(c_events) >= needed_beats:
                break
            await env.advance(1)
        assert c_events, f"random probe {label}: no C response handshake observed"
        await env.advance(8)
        c_events = collect_c(probe_start)
        assert len(c_events) == needed_beats, (
            f"random probe {label}: expected {needed_beats} C handshake(s), "
            f"got {len(c_events)}"
        )
        expected_opcode = 5 if need_data else 4
        for ch, opcode, c_address, source, data, snap in c_events:
            assert opcode == expected_opcode, (
                f"random probe {label}: C opcode {opcode} != {expected_opcode}"
            )
            assert c_address == address, (
                f"random probe {label}: C address {c_address:#x} != {address:#x}"
            )
            assert 0x11 <= source <= 0x22, (
                f"random probe {label}: C source {source:#x} out of 0x11..0x22"
            )
            env.checker.check_outputs_known(snap)
        if expected_opcode == 5:
            expected_line = env.checker.memory.read_window(address, 64)
            low = expected_line & ((1 << 256) - 1)
            high = (expected_line >> 256) & ((1 << 256) - 1)
            beats = [event[4] for event in c_events]
            assert beats == [low, high], (
                f"random probe {label}: ProbeAckData beats mismatch"
            )
        print(
            f"RANDOM-PROBE {label}: addr={address:#x} "
            f"backpressure={backpressure} "
            f"C={[(e[0], e[1], hex(e[2]), hex(e[3])) for e in c_events]}"
        )
        return c_events

    await probe_case(
        "clean",
        need_data=0,
        setup_dirty=False,
        backpressure=rng.choice((False, True)),
    )
    await probe_case(
        "dirty",
        need_data=1,
        setup_dirty=True,
        backpressure=rng.choice((False, True)),
    )
    fresh_addr = _rand_line_address(rng, used, channel=0)
    await _fill_line(
        env, address=fresh_addr, line_data=_rand_line_data(rng), uid=uids.next()
    )
    compared = await _hit_load(env, address=fresh_addr, mask=0xFFFF, uid=uids.next())
    expected = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(fresh_addr, 16), 0xFFFF
    )
    assert compared == expected
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-ATOMIC-HIT")
async def test_random_atomic_hit_alu_writeback(env, seed):
    """S-ATOMIC-HIT constrained random: random old data and swap/add operands."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(22000)
    used = set()
    address = _rand_line_address(rng, used)
    current_line = _rand_line_data(rng)
    await _fill_line(
        env, address=address, line_data=current_line, uid=uids.next()
    )
    for name, cmd in (("swap", 1), ("add", 8)):
        old_window = current_line & MASK128
        old_word = current_line & MASK64
        amo_data = rng.getrandbits(64)
        request = AtomicRequest(
            cmd=cmd,
            vaddr=address,
            addr=address,
            word_idx=0,
            amo_data=amo_data,
            amo_mask=0x00FF,
            amo_cmp=0,
            uid=uids.next(),
        )
        receipt = await env.send_atomic(request)
        assert receipt.accepted
        response = await _atomic_response(
            env, f"random atomic-hit {name} uid={request.uid}"
        )
        env.checker.check_fields(
            response,
            {"io_lsu_atomics_resp_bits_data": old_window},
            context=f"random-atomic-hit-old {name} uid={request.uid}",
        )
        print(
            f"RANDOM-ATOMIC-HIT {name}: addr={address:#x} "
            f"old={old_window:#034x} amo_data={amo_data:#018x}"
        )
        env.record_response(
            ("atomic", request.uid),
            cycle=response.cycle,
            detail=f"random hit {name}",
        )
        env.complete_obligation(("atomic", request.uid), cycle=response.cycle)
        if cmd == 1:
            new_word = amo_data & MASK64
        else:
            new_word = (old_word + amo_data) & MASK64
        current_line = (current_line & ~MASK64) | new_word
        env.checker.memory.apply_store(address, new_word, 0x00FF)
        readback = await _hit_load(
            env, address=address, mask=0xFFFF, uid=uids.next()
        )
        expected = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), 0xFFFF
        )
        assert readback == expected, (
            f"random atomic-hit {name}: readback={readback:#034x} "
            f"ledger={expected:#034x}"
        )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-ATOMIC-MISS")
async def test_random_atomic_miss_refill_writeback(env, seed):
    """S-ATOMIC-MISS constrained random: random uncached data/swap/add operand."""

    rng = random.Random(seed)
    await _reset_and_settle(env)
    uids = _Uids(23000)
    used = set()
    for name, cmd in (("swap", 1), ("add", 8)):
        address = _rand_line_address(rng, used)
        line_data = _rand_line_data(rng)
        amo_data = rng.getrandbits(64)
        request = AtomicRequest(
            cmd=cmd,
            vaddr=address,
            addr=address,
            word_idx=0,
            amo_data=amo_data,
            amo_mask=0x00FF,
            amo_cmp=0,
            uid=uids.next(),
        )
        receipt = await env.send_atomic(request)
        assert receipt.accepted
        observation = await env.wait_for_l2_a_request(timeout_cycles=64)
        expected_address = address & ((1 << 48) - 1)
        assert observation.address == expected_address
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
        response = await _atomic_response(
            env, f"random atomic-miss {name} uid={request.uid}"
        )
        old_window = line_data & MASK128
        env.checker.check_fields(
            response,
            {"io_lsu_atomics_resp_bits_data": old_window},
            context=f"random-atomic-miss-old {name} uid={request.uid}",
        )
        print(
            f"RANDOM-ATOMIC-MISS {name}: addr={address:#x} "
            f"old={old_window:#034x} amo_data={amo_data:#018x}"
        )
        env.record_response(
            ("atomic", request.uid),
            cycle=response.cycle,
            detail=f"random miss {name}",
        )
        env.complete_obligation(("atomic", request.uid), cycle=response.cycle)
        old_word = line_data & MASK64
        if cmd == 1:
            new_word = amo_data & MASK64
        else:
            new_word = (old_word + amo_data) & MASK64
        env.checker.memory.apply_store(address, new_word, 0x00FF)
        readback = await _hit_load(
            env, address=address, mask=0xFFFF, uid=uids.next()
        )
        expected = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), 0xFFFF
        )
        assert readback == expected, (
            f"random atomic-miss {name}: readback={readback:#034x} "
            f"ledger={expected:#034x}"
        )
    await env.finish(timeout_cycles=40, observe_cycles=2)
