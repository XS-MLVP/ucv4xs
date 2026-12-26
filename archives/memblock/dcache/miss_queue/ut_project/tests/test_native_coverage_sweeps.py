"""Native toggle coverage sweeps for legal MissQueue input families.

These tests exist to close real native line/branch/toggle coverage gaps that
remain after the declared scenario suite.  Every scenario drives only the
public MissQueueEnv transaction API with legal input-domain values, records
real DUT outputs through the environment monitors, and compares observable
fields against independent expectations computed from the accepted request
history (never from DUT outputs).  Open contracts (store_block and BtoT
occupy-set outputs) remain observations and are not promoted to PASS oracles.

The sweeps deliberately pair complementary legal patterns across two rounds so
that address, vaddr, AMO/store payload, opcode/word/way fields and both L2
channels change at least once for every MSHR slot.  All entries are settled
through the full grant -> install -> refill_info -> release flow so each
round starts from an empty queue and the checker obligations are reconciled.
"""

from __future__ import annotations

import pytest

from env import (
    CBO_ACK_OPCODE,
    CMO_OPCODE_CLEAN,
    CMO_OPCODE_FLUSH,
    CMO_OPCODE_INVAL,
    GRANT_DATA_OPCODE,
    SOURCE_AMO,
    SOURCE_LOAD,
    SOURCE_STORE,
    CmoRequest,
    GrantBeat,
    QueryRequest,
    S2Info,
    S3Info,
    expected_acquire_fields,
    expected_install_fields,
)

ALL48 = (1 << 48) - 1
ALL50 = (1 << 50) - 1
ALL42 = (1 << 42) - 1
ALL64 = (1 << 64) - 1
ALL128 = (1 << 128) - 1
ALL256 = (1 << 256) - 1
ALL512 = (1 << 512) - 1
CMO_SOURCE = 17
LINE_BYTES = 64


def _channel(addr: int) -> int:
    return (addr >> 6) & 1


def _grant_data(channel: int, source: int, sink: int, data: int) -> GrantBeat:
    return GrantBeat(
        channel=channel,
        opcode=GRANT_DATA_OPCODE,
        param=0,
        size=6,
        source=source,
        sink=sink,
        data=data,
    )


def _cbo_ack(channel: int, sink: int = 0x3FE) -> GrantBeat:
    return GrantBeat(
        channel=channel,
        opcode=CBO_ACK_OPCODE,
        param=0,
        size=6,
        source=CMO_SOURCE,
        sink=sink,
        data=0,
    )


def _expected_line(store_data: int, store_mask: int, beat0: int, beat1: int) -> int:
    data_bytes = store_data.to_bytes(LINE_BYTES, "little")
    b0 = beat0.to_bytes(32, "little")
    b1 = beat1.to_bytes(32, "little")
    line = bytearray()
    for index in range(LINE_BYTES):
        if (store_mask >> index) & 1:
            line.append(data_bytes[index])
        elif index < 32:
            line.append(b0[index])
        else:
            line.append(b1[index - 32])
    return int.from_bytes(line, "little")


def _assert_acquire(event, request: QueryRequest, expected_source: int) -> None:
    assert event.channel == (request.addr >> 6) & 1
    assert event.size == 6
    assert event.address == request.addr
    assert event.source == expected_source
    assert event.user_alias == request.vaddr_alias
    assert event.user_vaddr == request.vaddr >> 6
    if request.source != SOURCE_AMO:
        expected = expected_acquire_fields(request, expected_source=expected_source)
        assert event.opcode == expected["opcode"]
    else:
        # AMO opcode mapping is open/inferred under document_mode=derive.
        assert event.opcode in (6, 7)
        assert 0 <= event.param < 8


def _assert_install(snapshot, request: QueryRequest, miss_id: int) -> None:
    expected = expected_install_fields(request, miss_id=miss_id)
    for name, value in expected.items():
        assert snapshot[name] == value, (name, snapshot[name], value)
    assert snapshot["miss_fail_cause_evict_btot"] == 0


async def _settle_and_release(
    env,
    miss_id: int,
    request: QueryRequest,
    beat0: int,
    beat1: int,
    sink: int,
) -> None:
    channel = _channel(request.addr)
    await env.send_grant(
        channel, _grant_data(channel, miss_id, sink, beat0), timeout_cycles=16
    )
    await env.send_grant(
        channel, _grant_data(channel, miss_id, sink, beat1), timeout_cycles=16
    )
    finish = await env.wait_finish(timeout_cycles=16)
    assert (finish.channel, finish.sink) == (channel, sink)

    install = await env.wait_install(timeout_cycles=16)
    assert install.snapshot["miss_id"] == miss_id
    _assert_install(install.snapshot, request, miss_id)

    await env.send_s2_info(S2Info(miss_id=miss_id))
    refill = await env.wait_refill_info(timeout_cycles=16)
    assert refill.s2_miss_id == miss_id
    assert refill.snapshot["store_mask"] == ALL64
    assert refill.snapshot["error_denied"] == 0
    assert refill.snapshot["error_corrupt"] == 0
    assert refill.snapshot["refill_latency"] == 0
    expected_line = _expected_line(
        request.store_data, request.store_mask, beat0, beat1
    )
    assert refill.snapshot["store_data"] == expected_line

    await env.send_s3_info(S3Info(miss_id=miss_id, refill_resp=1))
    await env.send_main_pipe_resp(miss_id)
    await env.step(2)
    env.checker.note_release(miss_id)


async def _allocate_all(env, requests: list[QueryRequest]) -> None:
    for index, request in enumerate(requests):
        accept = await env.accept(request, timeout_cycles=16)
        assert accept.port == request.port
        if request.port == 0:
            assert accept.resp_id is None and accept.resp_handled is None
        else:
            assert accept.resp_handled == 1
            assert accept.resp_id == index

    expected = {request.addr: (index, request) for index, request in enumerate(requests)}
    seen: dict[int, object] = {}
    for _ in range(len(requests)):
        event = await env.response(timeout_cycles=64)
        assert event.address in expected
        seen[event.address] = event
    assert len(seen) == len(requests)
    for index, request in enumerate(requests):
        _assert_acquire(seen[request.addr], request, index)


@pytest.mark.api
@pytest.mark.scenario(
    "S-ALLOC-BITMAP-SWEEP",
    "S-ACQ-FIELDS-STORE-AMO",
    "S-STORE-DATA-FULL-MASK",
    "S-REFILL-ASSEMBLY",
    "S-REFILL-INFO-HIT",
    "S-REUSE-ALL-FREE-ID0",
)
async def test_native_toggle_amo_store_full_slot_sweep(env):
    """Legal AMO (round 0) then full-mask store (round 1) on all 16 MSHR slots.

    Independent expected: for each round the independent lowest-free bitmap
    assigns ids 0..15 in accept order, every Acquire carries the request's
    channel/address/source/alias/vaddr and the proper AcquireBlock/Perm or open
    AMO opcode; every two-beat GrantData refill triggers exactly one install
    with the request fields and one refill_info whose store_data is the
    independent byte-merged 64B line.  Complementary request patterns toggle
    every legal address/vaddr/AMO/store/way/word/id bit on all 16 slots while
    64B-aligned low address bits remain contractually zero.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    for round_index in range(2):
        requests: list[QueryRequest] = []
        for slot in range(16):
            block0 = 0x1550 + slot
            block = block0 if round_index == 0 else (ALL42 ^ block0)
            addr = block << 6
            vaddr0 = ALL50 ^ slot
            vaddr = vaddr0 if round_index == 0 else (ALL50 ^ vaddr0)
            if round_index == 0:
                requests.append(
                    QueryRequest(
                        port=0,
                        source=SOURCE_AMO,
                        cmd=0x1F,
                        addr=addr,
                        vaddr=vaddr,
                        vaddr_alias=3,
                        vaddr_set=0xFF,
                        coh_state=3,
                        request_id=63,
                        is_btot=0,
                        occupy_way=0xF,
                        word_idx=7,
                        amo_data=ALL128,
                        amo_mask=0xFFFF,
                        amo_cmp=ALL128,
                    )
                )
            else:
                requests.append(
                    QueryRequest(
                        port=0,
                        source=SOURCE_STORE,
                        cmd=0x00,
                        addr=addr,
                        vaddr=vaddr,
                        vaddr_alias=0,
                        vaddr_set=0x00,
                        coh_state=0,
                        request_id=0,
                        is_btot=0,
                        occupy_way=0x0,
                        word_idx=0,
                        full_overwrite=0,
                        store_mask=ALL64,
                        store_data=ALL512,
                    )
                )

        await _allocate_all(env, requests)
        for slot, request in enumerate(requests):
            beat0 = ALL256 if round_index == 0 else 0
            beat1 = 0 if round_index == 0 else ALL256
            sink = 0x100 + round_index * 16 + slot
            await _settle_and_release(env, slot, request, beat0, beat1, sink)

        await env.step(2)
        assert env.observe("main_pipe_req_out")["valid"] == 0
        assert env.observe("refill_info_out")["valid"] == 0

    summary = await env.end(timeout_cycles=16, observe_cycles=2)
    assert summary["accepted"] == 32
    assert summary["acquires"] == 32
    assert summary["installs"] == 32
    assert summary["refills"] == 32
    assert summary["finishes"] == 32
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario(
    "S-ALLOC-BITMAP-SWEEP",
    "S-ACQ-FIELDS-LOAD",
    "S-MERGE-LOAD-HIT",
    "S-MERGE-WINDOW-CLOSED",
    "S-BTOT-WAY",
    "S-REFILL-INFO-HIT",
    "S-REUSE-ALL-FREE-ID0",
)
async def test_native_toggle_load_merge_pipelock_and_ports_sweep(env):
    """Legal load misses across all four query ports with pre-grant merges.

    Two complementary rounds submit 16 load misses through ports 0..3
    (round-robin); each accepted entry receives a same-block same-alias load
    merge inside the open merge window, then completes two grant beats, install,
    refill_info and consensus release.  Independent expected: unique ids 0..15,
    each follower returns the owner id with no extra Acquire, install/refill
    fields match the accepted owner request, and the merged line is the ordered
    two-beat concatenation.  BtoT occupy_way fields are driven with legal
    isBtoT=1/0 pairs; occupy_fail ownership remains out of this layer.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    for round_index in range(2):
        requests: list[QueryRequest] = []
        for slot in range(16):
            port = slot % 4
            block0 = 0x2550 + slot
            block = block0 if round_index == 0 else (ALL42 ^ block0)
            addr = block << 6
            vaddr0 = ALL50 ^ (slot * 0x40 + 1)
            vaddr = vaddr0 if round_index == 0 else (ALL50 ^ vaddr0)
            common = dict(
                port=port,
                source=SOURCE_LOAD,
                cmd=0x1F if round_index == 0 else 0x00,
                addr=addr,
                vaddr=vaddr,
                vaddr_alias=3 if round_index == 0 else 0,
                vaddr_set=0xFF if round_index == 0 else 0x00,
                coh_state=3 if round_index == 0 else 0,
                request_id=63 if round_index == 0 else 0,
                is_btot=1 if round_index == 0 else 0,
                occupy_way=0xF if round_index == 0 else 0,
            )
            if port == 0:
                common["word_idx"] = 7 if round_index == 0 else 0
            requests.append(QueryRequest(**common))

        await _allocate_all(env, requests)
        acquire_count = len(env.checker.acquires)
        assert acquire_count == 32 * 0 + 16 * (round_index + 1)

        for slot, owner in enumerate(requests):
            follower = QueryRequest(
                port=1,
                source=SOURCE_LOAD,
                cmd=0,
                addr=owner.addr,
                vaddr=owner.vaddr,
                vaddr_alias=owner.vaddr_alias,
                request_id=(32 + slot + round_index * 16) & 0x3F,
            )
            accept = await env.accept(follower, timeout_cycles=16)
            assert accept.port == 1
            assert accept.resp_handled == 1
            assert accept.resp_id == slot
        await env.step(1)
        assert len(env.checker.acquires) == acquire_count

        for slot, request in enumerate(requests):
            beat0 = ALL256 if round_index == 0 else 0
            beat1 = 0 if round_index == 0 else ALL256
            sink = 0x200 + round_index * 16 + slot
            await _settle_and_release(env, slot, request, beat0, beat1, sink)

        await env.step(2)
        assert env.observe("main_pipe_req_out")["valid"] == 0
        assert env.observe("refill_info_out")["valid"] == 0

    summary = await env.end(timeout_cycles=16, observe_cycles=2)
    assert summary["accepted"] == 64
    assert summary["acquires"] == 32
    assert summary["installs"] == 32
    assert summary["refills"] == 32
    assert summary["finishes"] == 32
    assert summary["pending"] == {}


def _assert_cmo_a(event, address: int, opcode: int) -> None:
    expected_channel = (address >> 6) & 1
    expected_opcode = {CMO_OPCODE_CLEAN: 12, CMO_OPCODE_FLUSH: 13, CMO_OPCODE_INVAL: 14}[
        opcode
    ]
    assert event.channel == expected_channel
    assert event.opcode == expected_opcode
    assert event.size == 6
    assert event.source == CMO_SOURCE
    assert event.address == (address & ALL48)
    assert event.param == 0
    assert event.user_alias == 0
    assert event.user_vaddr == 0
    assert event.user_req_source == 0
    assert event.user_need_hint == 0


@pytest.mark.api
@pytest.mark.scenario("S-CMO-OPCODES", "S-CMO-CHANNEL-PAIR")
async def test_native_toggle_cmo_probe_storeblock_and_capacity_sweep(env):
    """Auxiliary input address/data sweeps without promoting open contracts.

    CMO requests sweep all three opcodes and four complementary 64-bit address
    patterns; each is checked against the independent MQ-FP-008 mapping
    (A-channel opcode 12/13/14, size 6, source 17, 48-bit address, channel from
    address[6]) and its CBOAck response.  With an empty entry array, legal
    probe/replace address/vaddr sweeps must report block=0 (MQ-FP-007: only
    matching in-flight entries block).  store_block and capacity/occupy-set
    inputs are driven as legal fields for native toggle coverage; their outputs
    are observed as Booleans only because their contracts (MQ-STORE-BLOCK and
    MQ-OCCUPY) remain open/out-of-domain.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
    await env.set_cmo_resp_ready(1)

    address_patterns = (
        0x0000000000000000,
        ALL64,
        0xAAAAAAAAAAAAAAAA,
        0x5555555555555555,
    )
    for opcode in (CMO_OPCODE_CLEAN, CMO_OPCODE_FLUSH, CMO_OPCODE_INVAL):
        for address in address_patterns:
            request = CmoRequest(opcode=opcode, address=address)
            await env.send_cmo_request(request, timeout_cycles=8)
            assert env.observe("cmo_req_out")["ready"] == 0
            channel = (address >> 6) & 1
            event = await env.wait_acquire(channel, timeout_cycles=8)
            _assert_cmo_a(event, address, opcode)
            await env.send_grant(channel, _cbo_ack(channel), timeout_cycles=8)
            resp = await env.wait_cmo_resp(timeout_cycles=8)
            assert resp["valid"] == 1 and resp["ready"] == 1
            assert (resp["denied"], resp["corrupt"]) == (0, 0)
            await env.wait_until(
                lambda: env.observe("cmo_req_out")["ready"] == 1,
                timeout_cycles=8,
                what="CMO idle ready",
            )

    probe_patterns = (
        (0, 0),
        (ALL48, ALL50),
        (0xAAAAAAAAAAAA, 0x2AAAAAAAAAAAA),
        (0x555555555555, 0x1555555555555),
    )
    for addr, vaddr in probe_patterns:
        await env.set_probe(addr, vaddr)
        await env.set_replace(addr, vaddr)
        await env.step(1)
        probe = env.observe("probe_out")
        replace = env.observe("replace_out")
        assert probe["block"] == 0
        assert replace["block"] == 0

    for addr in (0, ALL48, 0xAAAAAAAAAAAA, 0x555555555555):
        await env.set_store_block(1, addr)
        await env.step(1)
        block = env.observe("store_block_out")
        assert block["block"] in (0, 1)

    for evict_set, occupy_sets in (
        (0xAA, (0xAA, 0x55, 0xFF)),
        (0x55, (0x55, 0xAA, 0x00)),
        (0x00, (0xFF, 0x00, 0xAA)),
    ):
        await env.set_capacity(evict_set=evict_set, occupy_sets=occupy_sets)
        await env.step(1)
        capacity = env.observe("capacity_out")
        assert capacity["full"] in (0, 1)
        assert capacity["btot_ways_for_set"] >= 0
        for index in range(3):
            assert capacity[f"occupy_fail_{index}"] in (0, 1)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 12
    assert summary["grants"] == 12
    assert summary["installs"] == 0
    assert summary["finishes"] == 0
    assert summary["pending"] == {}
