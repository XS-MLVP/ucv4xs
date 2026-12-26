"""Real-DUT basic transaction-API functional scenarios for MissQueue.

Every test in this module drives only the MissQueueEnv transaction API
(offer/accept, ready inputs, grant/response waiters, finish/end).  No test
writes a physical pin or calls DUT Step directly; all simulation progress goes
through the environment's single Execution.

Expected values are derived from the accepted input request history and the
independent field-mapping helpers in `env.transactions`; no expected value is
read back from DUT outputs.  Scenario ids refer to
`ut_project/docs/spec/verification/MissQueue.md`.  Under document_mode=derive
the underlying requirements remain inferred; these API checks establish the
inferred basic contract only and do not turn them into confirmed requirements.
"""

from __future__ import annotations

import pytest

from env import (
    GRANT_DATA_OPCODE,
    SOURCE_LOAD,
    SOURCE_STORE,
    GrantBeat,
    QueryRequest,
    S2Info,
    S3Info,
    expected_acquire_fields,
    expected_finish_fields,
    expected_install_fields,
    make_minimal_load_request,
)

LINE_BYTES = 64
STORE_MASK_ALL = (1 << 64) - 1


def _load_request(
    port: int,
    addr: int,
    request_id: int,
    *,
    vaddr: int | None = None,
    vaddr_alias: int = 0,
) -> QueryRequest:
    return QueryRequest(
        port=port,
        source=SOURCE_LOAD,
        cmd=0,
        addr=addr,
        vaddr=addr if vaddr is None else vaddr,
        vaddr_alias=vaddr_alias,
        request_id=request_id,
    )


def _store_request(
    addr: int,
    request_id: int,
    *,
    full_overwrite: int,
    store_mask: int,
    store_data: int,
) -> QueryRequest:
    return QueryRequest(
        port=0,
        source=SOURCE_STORE,
        cmd=0,
        addr=addr,
        vaddr=addr,
        request_id=request_id,
        full_overwrite=full_overwrite,
        store_mask=store_mask,
        store_data=store_data,
    )


def _grant_beat(channel: int, source: int, sink: int, data: int) -> GrantBeat:
    return GrantBeat(
        channel=channel,
        opcode=GRANT_DATA_OPCODE,
        param=0,
        size=6,
        source=source,
        sink=sink,
        data=data,
    )


def _assert_acquire(event, request: QueryRequest, expected_source: int) -> None:
    expected = expected_acquire_fields(request, expected_source=expected_source)
    assert event.channel == expected["channel"]
    assert event.opcode == expected["opcode"]
    assert event.size == expected["size"]
    assert event.address == expected["address"]
    assert event.source == expected["source"]
    assert event.user_alias == expected["user_alias"]
    assert event.user_vaddr == expected["user_vaddr"]


def _assert_install(snapshot, request: QueryRequest, miss_id: int) -> None:
    expected = expected_install_fields(request, miss_id=miss_id)
    for name, value in expected.items():
        assert snapshot[name] == value, (name, snapshot[name], value)


def _expected_store_line(
    store_data: int,
    store_mask: int,
    beat0_data: int,
    beat1_data: int,
) -> int:
    """Independent 64-byte line: store bytes where mask=1, else L2 beat bytes."""
    data_bytes = store_data.to_bytes(LINE_BYTES, "little")
    beat0 = beat0_data.to_bytes(32, "little")
    beat1 = beat1_data.to_bytes(32, "little")
    line = bytearray()
    for byte_index in range(LINE_BYTES):
        if (store_mask >> byte_index) & 1:
            line.append(data_bytes[byte_index])
        elif byte_index < 32:
            line.append(beat0[byte_index])
        else:
            line.append(beat1[byte_index - 32])
    return int.from_bytes(line, "little")


async def _grant_two_beats(
    env,
    channel: int,
    source: int,
    sink: int,
    beat0_data: int,
    beat1_data: int,
) -> None:
    beat0 = _grant_beat(channel, source, sink, beat0_data)
    beat1 = _grant_beat(channel, source, sink, beat1_data)
    await env.send_grant(channel, beat0, timeout_cycles=8)
    await env.send_grant(channel, beat1, timeout_cycles=8)
    finish = await env.wait_finish(timeout_cycles=8)
    expected_finish = expected_finish_fields(beat0)
    assert finish.channel == expected_finish["channel"]
    assert finish.sink == expected_finish["sink"]


async def _release_entry(env, miss_id: int) -> None:
    """Drive the consensus release inputs for a non-AMO entry."""
    await env.send_s3_info(S3Info(miss_id=miss_id, refill_resp=1))
    await env.send_main_pipe_resp(miss_id)
    await env.step(2)


# ---------------------------------------------------------------------------
# Allocation and Acquire basics.
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-SINGLE", "S-ACQ-FIELDS-LOAD")
async def test_api_load_accept_and_first_acquire(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)

    request = make_minimal_load_request()
    accept = await env.accept(request, timeout_cycles=8)
    assert accept.uid == 0
    assert accept.port == 1
    assert accept.ready == 1
    assert accept.resp_id == 0
    assert accept.resp_handled == 1
    assert env.accepted(accept.uid) is accept
    assert accept.snapshot["addr"] == request.addr
    assert accept.snapshot["request_id"] == request.request_id

    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)
    env.sample_alloc(mode="single", slot="slot0", accept="accepted")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["offers"] == 1
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-ACQ-BACKPRESSURE")
async def test_api_acquire_backpressure_holds_valid(env):
    await env.reset()
    request = _load_request(port=1, addr=0x2000, request_id=11)
    accept = await env.accept(request, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)

    await env.step(2)
    held = env.observe("acquire_out_0")
    assert held["valid"] == 1
    assert held["opcode"] == 6
    assert held["size"] == 6
    assert held["address"] == 0x2000
    assert env.checker.acquires == []
    env.sample_acquire_backpressure_hold(channel=0, kind="load")

    await env.set_acquire_ready(0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)
    env.sample_alloc(mode="single", slot="slot0", accept="accepted")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 1
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-ACQ-NO-DUP")
async def test_api_acquire_not_repeated_while_unreleased(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    request = _load_request(port=1, addr=0x2400, request_id=13)
    await env.accept(request, timeout_cycles=8)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)
    env.sample_alloc(mode="single", slot="slot0", accept="accepted")

    summary = await env.end(timeout_cycles=8, observe_cycles=6)
    assert summary["acquires"] == 1
    assert summary["pending"] == {}
    env.sample_acquire_post_hold(channel=0, kind="load")


@pytest.mark.api
@pytest.mark.scenario("S-CHANNEL-PAIR", "S-FINISH-SINK-SAME-CHANNEL")
async def test_api_channel_pair_acquire_and_finish(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)

    req0 = _load_request(port=1, addr=0x1000, request_id=21)
    req1 = _load_request(port=2, addr=0x1040, request_id=22)
    assert ((req0.addr >> 6) & 1) == 0
    assert ((req1.addr >> 6) & 1) == 1

    accept0 = await env.accept(req0, timeout_cycles=8)
    accept1 = await env.accept(req1, timeout_cycles=8)
    assert (accept0.resp_id, accept0.resp_handled) == (0, 1)
    assert (accept1.resp_id, accept1.resp_handled) == (1, 1)

    acq0 = await env.response(0, timeout_cycles=8)
    acq1 = await env.response(1, timeout_cycles=8)
    _assert_acquire(acq0, req0, expected_source=0)
    _assert_acquire(acq1, req1, expected_source=1)

    await _grant_two_beats(env, 0, 0, 5, 0x1111, 0x2222)
    await _grant_two_beats(env, 1, 1, 6, 0x3333, 0x4444)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-CONSEC-MULTI")
async def test_api_consecutive_allocations_get_lowest_free_ids(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)

    requests = [
        _load_request(port=1, addr=0x3000, request_id=31),
        _load_request(port=2, addr=0x3040, request_id=32),
        _load_request(port=3, addr=0x3080, request_id=33),
        QueryRequest(
            port=0,
            source=SOURCE_LOAD,
            cmd=0,
            addr=0x30C0,
            vaddr=0x30C0,
            request_id=34,
        ),
    ]
    expected_ids = [0, 1, 2, 3]
    for request, expected_id in zip(requests, expected_ids):
        accept = await env.accept(request, timeout_cycles=8)
        if request.port != 0:
            assert accept.resp_id == expected_id
            assert accept.resp_handled == 1

    events_by_addr = {}
    for _ in range(4):
        event = await env.response(timeout_cycles=16)
        events_by_addr[event.address] = event
    assert set(events_by_addr) == {request.addr for request in requests}
    for request, expected_id in zip(requests, expected_ids):
        _assert_acquire(events_by_addr[request.addr], request, expected_source=expected_id)
    for expected_id in expected_ids:
        slot = "slot0" if expected_id == 0 else "slot1" if expected_id == 1 else "slot_mid"
        env.sample_alloc(mode="consecutive", slot=slot, accept="accepted")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 4
    assert summary["acquires"] == 4
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-SAME-CYCLE")
async def test_api_same_cycle_four_port_allocations(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)

    requests = [
        QueryRequest(
            port=port,
            source=SOURCE_LOAD,
            cmd=0,
            addr=0x4000 + 0x40 * port,
            vaddr=0x4000 + 0x40 * port,
            request_id=40 + port,
        )
        for port in range(4)
    ]
    accepts = await env.offer_many(requests, timeout_cycles=8)
    assert len(accepts) == 4
    assert {accept.port for accept in accepts} == {0, 1, 2, 3}
    assert len({accept.tick for accept in accepts}) == 1
    for accept in accepts:
        if accept.port != 0:
            assert accept.resp_handled == 1
            assert 0 <= accept.resp_id <= 3
    visible_ids = [accept.resp_id for accept in accepts if accept.port != 0]
    assert len(set(visible_ids)) == 3

    events = [await env.response(timeout_cycles=16) for _ in range(4)]
    assert {event.source for event in events} == {0, 1, 2, 3}
    events_by_addr = {event.address: event for event in events}
    assert set(events_by_addr) == {request.addr for request in requests}
    for request in requests:
        event = events_by_addr[request.addr]
        assert event.channel == (request.addr >> 6) & 1
        assert event.opcode == 6
        assert event.size == 6
        assert event.user_alias == request.vaddr_alias
        assert event.user_vaddr == request.vaddr >> 6
    for expected_id in range(4):
        slot = "slot0" if expected_id == 0 else "slot1" if expected_id == 1 else "slot_mid"
        env.sample_alloc(mode="same_cycle", slot=slot, accept="accepted")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 4
    assert summary["acquires"] == 4
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Refill, install and refill_info basics.
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-REFILL-INFO-HIT", "S-FINISH-SINK-SAME-CHANNEL")
async def test_api_load_refill_install_and_refill_info(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    request = _load_request(port=1, addr=0x6000, request_id=41)
    accept = await env.accept(request, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)

    await _grant_two_beats(env, 0, 0, 5, 0x1111, 0x2222)

    await env.set_main_pipe_ready(1)
    install = await env.wait_install(timeout_cycles=8)
    _assert_install(install.snapshot, request, miss_id=0)

    await env.send_s2_info(S2Info(miss_id=0))
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["valid"] == 1
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill.snapshot["error_denied"] == 0
    assert refill.snapshot["error_corrupt"] == 0
    assert refill.snapshot["refill_latency"] == 0

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 1
    assert summary["grants"] == 2
    assert summary["installs"] == 1
    assert summary["refills"] == 1
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-REFILL-INCOMPLETE-HOLD")
async def test_api_incomplete_refill_holds_install_and_refill_info(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)
    request = _load_request(port=1, addr=0x6400, request_id=43)
    await env.accept(request, timeout_cycles=8)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)

    beat0 = _grant_beat(0, 0, 5, 0xA1)
    await env.send_grant(0, beat0, timeout_cycles=8)
    await env.step(2)
    assert env.checker.installs == []
    assert env.checker.refills == []
    assert env.observe("main_pipe_req_out")["valid"] == 0
    assert env.observe("refill_info_out")["valid"] == 0
    env.sample_refill_install(behaviour="incomplete_hold")

    await env.send_s2_info(S2Info(miss_id=0))
    await env.step(1)
    assert env.checker.installs == []
    assert env.checker.refills == []
    assert env.observe("main_pipe_req_out")["valid"] == 0
    assert env.observe("refill_info_out")["valid"] == 0
    env.sample_refill_install(outcome="not_last_beat")

    beat1 = _grant_beat(0, 0, 5, 0xB2)
    await env.send_grant(0, beat1, timeout_cycles=8)
    await env.wait_finish(timeout_cycles=8)
    install = await env.wait_install(timeout_cycles=8)
    _assert_install(install.snapshot, request, miss_id=0)
    assert env.observe("refill_info_out")["valid"] == 0
    env.sample_refill_install(outcome="s2_miss")

    await env.send_s2_info(S2Info(miss_id=0))
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["installs"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Store permission and byte-merge basics.
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-STORE-PERM-PARTIAL")
async def test_api_store_partial_uses_acquire_block(env):
    await env.reset()
    await env.set_acquire_ready(1, 1)
    store_mask = 0x00FF
    request = _store_request(
        0x7040,
        51,
        full_overwrite=0,
        store_mask=store_mask,
        store_data=0x00112233,
    )
    accept = await env.accept(request, timeout_cycles=8)
    assert accept.resp_id is None
    assert accept.resp_handled is None

    acquire = await env.response(1, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)
    assert acquire.opcode == 6
    env.sample_store_amo(perm="partial_block", data=None, amo_btot=None)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 1
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-STORE-PERM-FULL")
async def test_api_store_full_overwrite_uses_acquire_perm(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    request = _store_request(
        0x7000,
        53,
        full_overwrite=1,
        store_mask=STORE_MASK_ALL,
        store_data=0xFEDCBA9876543210FEDCBA9876543210,
    )
    await env.accept(request, timeout_cycles=8)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)
    assert acquire.opcode == 7
    env.sample_store_amo(perm="full_overwrite_perm", data=None, amo_btot=None)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 1
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-STORE-DATA-FULL-MASK")
async def test_api_store_full_mask_refill_uses_store_data(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    store_data = 0xFEDCBA9876543210FEDCBA9876543210
    request = _store_request(
        0x7400,
        55,
        full_overwrite=1,
        store_mask=STORE_MASK_ALL,
        store_data=store_data,
    )
    await env.accept(request, timeout_cycles=8)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)

    beat0_data = 0x00112233445566778899AABBCCDDEEFF
    beat1_data = 0xFFEEDDCCBBAA99887766554433221100
    await _grant_two_beats(env, 0, 0, 5, beat0_data, beat1_data)

    await env.set_main_pipe_ready(1)
    install = await env.wait_install(timeout_cycles=8)
    _assert_install(install.snapshot, request, miss_id=0)

    await env.send_s2_info(S2Info(miss_id=0))
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    expected_line = _expected_store_line(
        store_data, STORE_MASK_ALL, beat0_data, beat1_data
    )
    assert refill.snapshot["store_data"] == expected_line
    env.sample_store_amo(
        perm="full_overwrite_perm", data="full_mask", amo_btot=None
    )

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["installs"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-STORE-DATA-SINGLE")
async def test_api_store_partial_mask_merges_byte_line(env):
    await env.reset()
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(1, 1)
    store_mask = 0x0F0F_00FF_0000_F00F
    store_data = 0xA1B2C3D4E5F60718293A4B5C6D7E8F90A1B2C3D4E5F60718293A4B5C6D7E8F90
    request = _store_request(
        0x7440,
        57,
        full_overwrite=0,
        store_mask=store_mask,
        store_data=store_data,
    )
    await env.accept(request, timeout_cycles=8)
    acquire = await env.response(1, timeout_cycles=8)
    _assert_acquire(acquire, request, expected_source=0)

    beat0_data = 0x00112233445566778899AABBCCDDEEFF
    beat1_data = 0xFFEEDDCCBBAA99887766554433221100
    await _grant_two_beats(env, 1, 0, 6, beat0_data, beat1_data)

    await env.set_main_pipe_ready(1)
    install = await env.wait_install(timeout_cycles=8)
    _assert_install(install.snapshot, request, miss_id=0)

    await env.send_s2_info(S2Info(miss_id=0))
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    expected_line = _expected_store_line(
        store_data, store_mask, beat0_data, beat1_data
    )
    assert refill.snapshot["store_data"] == expected_line
    env.sample_store_amo(
        perm="partial_block", data="single_partial", amo_btot=None
    )

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["refills"] == 1
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-REFILL-ERR-OR-COMBO")
async def test_api_refill_denied_corrupt_accumulate_by_or(env):
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    async def run_or_combo(port, addr, request_id, miss_id, channel, sink):
        request = _load_request(port=port, addr=addr, request_id=request_id)
        accept = await env.accept(request, timeout_cycles=8)
        if port == 0:
            assert accept.resp_id is None and accept.resp_handled is None
        else:
            assert accept.resp_id == miss_id
            assert accept.resp_handled == 1
        acquire = await env.response(channel, timeout_cycles=8)
        _assert_acquire(acquire, request, expected_source=miss_id)
        beat0 = GrantBeat(
            channel=channel,
            opcode=GRANT_DATA_OPCODE,
            param=0,
            size=6,
            source=miss_id,
            sink=sink,
            denied=1,
            data=0x1,
        )
        beat1 = GrantBeat(
            channel=channel,
            opcode=GRANT_DATA_OPCODE,
            param=0,
            size=6,
            source=miss_id,
            sink=sink,
            corrupt=1,
            data=0x2,
        )
        await env.send_grant(channel, beat0, timeout_cycles=8)
        await env.send_grant(channel, beat1, timeout_cycles=8)
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
        install = await env.wait_install(timeout_cycles=8)
        _assert_install(install.snapshot, request, miss_id=miss_id)
        await env.send_s2_info(S2Info(miss_id=miss_id))
        refill = await env.wait_refill_info(timeout_cycles=8)
        assert refill.s2_miss_id == miss_id
        assert refill.snapshot["error_denied"] == 1
        assert refill.snapshot["error_corrupt"] == 1
        env.sample_refill_error_finish(
            error="or_combo",
            finish_outcome="sink_same_channel",
            finish_channel=f"channel{channel}",
        )
        return miss_id

    # Paired channels: denied beat on channel 0 and the same OR combo on
    # channel 1 complete independently (error kind x Finish channel cross).
    await run_or_combo(1, 0x7800, 61, 0, 0, 7)
    await run_or_combo(2, 0x7840, 62, 1, 1, 8)
    await _release_entry(env, 0)
    await _release_entry(env, 1)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["installs"] == 2
    assert summary["refills"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Merge and store-in-flight flag basics.
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-MERGE-LOAD-HIT")
async def test_api_merge_load_hit_returns_owner_id(env):
    await env.reset()
    await env.set_acquire_ready(0, 1)
    owner = _load_request(port=1, addr=0x8000, request_id=58)
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert (accept_owner.resp_id, accept_owner.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire(acquire, owner, expected_source=0)

    follower = _load_request(port=2, addr=0x8000, request_id=59)
    accept_follower = await env.accept(follower, timeout_cycles=8)
    assert accept_follower.resp_handled == 1
    assert accept_follower.resp_id == accept_owner.resp_id
    env.sample_merge(hit="load_hit")

    summary = await env.end(timeout_cycles=8, observe_cycles=4)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 1
    assert summary["pending"] == {}


@pytest.mark.api
@pytest.mark.scenario("S-STORE-FLAG-BASIC")
async def test_api_store_flag_tracks_store_in_flight(env):
    await env.reset()
    assert env.observe("status_out")["mshr_store_empty"] == 1
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    load_req = _load_request(port=1, addr=0x9000, request_id=60)
    accept_load = await env.accept(load_req, timeout_cycles=8)
    assert accept_load.resp_id == 0
    await env.response(0, timeout_cycles=8)
    assert env.observe("status_out")["mshr_store_empty"] == 1

    store_req = _store_request(
        0x9040,
        62,
        full_overwrite=0,
        store_mask=0x00FF,
        store_data=0x11223344,
    )
    await env.accept(store_req, timeout_cycles=8)
    await env.wait_until(
        lambda: env.observe("status_out")["mshr_store_empty"] == 0,
        timeout_cycles=8,
        what="mshr_store_empty low while store is in flight",
    )

    store_acquire = await env.response(1, timeout_cycles=8)
    _assert_acquire(store_acquire, store_req, expected_source=1)
    await _grant_two_beats(env, 1, 1, 6, 0x5555, 0x6666)
    install = await env.wait_install(timeout_cycles=8)
    _assert_install(install.snapshot, store_req, miss_id=1)
    await env.send_s2_info(S2Info(miss_id=1))
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 1

    await _release_entry(env, 1)
    await env.wait_until(
        lambda: env.observe("status_out")["mshr_store_empty"] == 1,
        timeout_cycles=8,
        what="mshr_store_empty restored after store release",
    )
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["pending"] == {}
