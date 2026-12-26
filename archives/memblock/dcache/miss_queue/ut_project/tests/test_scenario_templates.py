"""Per-scenario test templates for MissQueue active verification scenarios.

Stage 13 (create_test_case_templates): each active scenario in
`ut_project/docs/spec/verification/MissQueue.md` that has no entry in the
already-implemented API functional suite gets one explicit, scenario-tagged
test entry here.  Every template documents its legal stimulus, independent
expected values and completion obligation, and ends in
`assert False, "Not implemented"` so an unimplemented scenario can never
accidentally report PASS.

These templates are not DUT functional evidence.  Later implementation stages
replace the placeholder with real MissQueueEnv transaction API stimulus,
independent expected comparison and completion obligation.
"""

from __future__ import annotations

import asyncio

import pytest

from env import (
    CBO_ACK_OPCODE,
    CMO_OPCODE_CLEAN,
    CMO_OPCODE_FLUSH,
    CMO_OPCODE_INVAL,
    GRANT_DATA_OPCODE,
    GRANT_OPCODE,
    SOURCE_AMO,
    SOURCE_LOAD,
    SOURCE_STORE,
    CmoRequest,
    GrantBeat,
    QueryRequest,
    S2Info,
    S3Info,
    expected_install_fields,
)

LINE_BYTES = 64
STORE_MASK_ALL = (1 << 64) - 1
ADDR48_MASK = (1 << 48) - 1
CMO_SOURCE = 17


def _channel(addr: int) -> int:
    return (addr >> 6) & 1


def _load_request(port, addr, request_id, *, vaddr=None, vaddr_alias=0, **extra):
    return QueryRequest(
        port=port,
        source=SOURCE_LOAD,
        cmd=extra.pop("cmd", 0),
        addr=addr,
        vaddr=addr if vaddr is None else vaddr,
        vaddr_alias=vaddr_alias,
        request_id=request_id,
        **extra,
    )


def _store_request(addr, request_id, *, full_overwrite, store_mask, store_data, **extra):
    return QueryRequest(
        port=0,
        source=SOURCE_STORE,
        cmd=extra.pop("cmd", 0),
        addr=addr,
        vaddr=extra.pop("vaddr", addr),
        vaddr_alias=extra.pop("vaddr_alias", 0),
        request_id=request_id,
        full_overwrite=full_overwrite,
        store_mask=store_mask,
        store_data=store_data,
        **extra,
    )


def _amo_request(addr, request_id, *, cmd, amo_data, amo_mask, amo_cmp, word_idx, **extra):
    return QueryRequest(
        port=0,
        source=SOURCE_AMO,
        cmd=cmd,
        addr=addr,
        vaddr=extra.pop("vaddr", addr),
        vaddr_alias=extra.pop("vaddr_alias", 0),
        request_id=request_id,
        full_overwrite=0,
        word_idx=word_idx,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=amo_cmp,
        **extra,
    )


def _grant_data(channel, source, sink, data, *, param=0, denied=0, corrupt=0):
    return GrantBeat(
        channel=channel,
        opcode=GRANT_DATA_OPCODE,
        param=param,
        size=6,
        source=source,
        sink=sink,
        denied=denied,
        data=data,
        corrupt=corrupt,
    )


def _cbo_ack(channel, *, denied=0, corrupt=0, sink=0x3FE):
    return GrantBeat(
        channel=channel,
        opcode=CBO_ACK_OPCODE,
        param=0,
        size=6,
        source=CMO_SOURCE,
        sink=sink,
        denied=denied,
        data=0,
        corrupt=corrupt,
    )


def _assert_acquire_common(event, request, expected_source, *, expected_opcode=None):
    assert event.channel == _channel(request.addr)
    assert event.size == 6
    assert event.address == request.addr
    assert event.source == expected_source
    assert event.user_alias == request.vaddr_alias
    assert event.user_vaddr == request.vaddr >> 6
    if expected_opcode is not None:
        assert event.opcode == expected_opcode
    assert 0 <= event.param < 8


def _assert_install_fields(snapshot, request, miss_id, *, occupy_way=None, evict_btot=0):
    expected = expected_install_fields(request, miss_id=miss_id)
    if occupy_way is not None:
        expected["occupy_way"] = occupy_way
    for name, value in expected.items():
        assert snapshot[name] == value, (name, snapshot[name], value)
    assert snapshot["miss_fail_cause_evict_btot"] == evict_btot


def _expected_store_line(store_data, store_mask, beat0_data, beat1_data):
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


async def _send_two_beats(env, channel, source, sink, beat0_data, beat1_data, *, param=0,
                          denied0=0, corrupt0=0, denied1=0, corrupt1=0):
    beat0 = _grant_data(channel, source, sink, beat0_data, param=param,
                        denied=denied0, corrupt=corrupt0)
    beat1 = _grant_data(channel, source, sink, beat1_data, param=param,
                        denied=denied1, corrupt=corrupt1)
    await env.send_grant(channel, beat0, timeout_cycles=8)
    await env.send_grant(channel, beat1, timeout_cycles=8)
    return beat0, beat1


async def _release_entry(env, miss_id):
    await env.send_s3_info(S3Info(miss_id=miss_id, refill_resp=1))
    await env.send_main_pipe_resp(miss_id)
    await env.step(2)


async def _start_cmo(env, opcode, address):
    request = CmoRequest(opcode=opcode, address=address)
    await env.send_cmo_request(request, timeout_cycles=8)
    return request


def _assert_cmo_a(event, address, opcode):
    expected_channel = _channel(address)
    expected_a = {0: 12, 1: 13, 2: 14}[opcode]
    assert event.channel == expected_channel
    assert event.opcode == expected_a
    assert event.size == 6
    assert event.source == CMO_SOURCE
    assert event.address == address & ADDR48_MASK
    assert event.param == 0
    assert event.user_alias == 0
    assert event.user_vaddr == 0
    assert event.user_req_source == 0
    assert event.user_need_hint == 0


async def _await_cmo_idle(env):
    await env.wait_until(
        lambda: env.observe("cmo_req_out")["ready"] == 1,
        timeout_cycles=8,
        what="CMO idle ready",
    )


def _slot_bin(slot_id: int) -> str:
    if slot_id == 0:
        return "slot0"
    if slot_id == 1:
        return "slot1"
    if slot_id <= 7:
        return "slot_mid"
    return "slot_high"


def _cmo_opcode_name(opcode: int) -> str:
    return {CMO_OPCODE_CLEAN: "clean", CMO_OPCODE_FLUSH: "flush", CMO_OPCODE_INVAL: "inval"}[opcode]


@pytest.mark.scenario("S-ALLOC-BITMAP-SWEEP")
async def test_template_alloc_bitmap_sweep_and_full_boundary(env):
    """Legal stimulus: after reset with all L2 channels ready, submit 16
    block-disjoint legal load misses one per cycle/port so all MSHR entries
    are occupied; sample Acquire source/address on every handshake and record
    io_full as an auxiliary observation only.

    Independent expected: the independent lowest-free bitmap assigns ids
    0..15 in accept order with no duplicate id or owner; every accepted
    request produces exactly one Acquire with matching channel/address/
    source; the 16th allocation is the capacity boundary. io_full has an open
    contract and is only recorded, never used as an oracle.

    Completion: all 16 identities reconciled, no duplicate Acquire, boundary
    allocation and post-release auxiliary io_full observations recorded.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    initial_capacity = env.observe("capacity_out")
    if initial_capacity["full"] == 0:
        env.sample_capacity(full="not_full")

    requests = []
    for index in range(16):
        addr = 0x20000 + 0x40 * index
        # Mix ports 0..3; all are legal load sources.
        port = index % 4
        requests.append(_load_request(port, addr, index))

    for index, request in enumerate(requests):
        accept = await env.accept(request, timeout_cycles=8)
        if request.port == 0:
            assert accept.resp_id is None and accept.resp_handled is None
        else:
            assert (accept.resp_id, accept.resp_handled) == (index, 1)
        env.sample_alloc(
            mode="consecutive", slot=_slot_bin(index), accept="accepted"
        )
        if index < 15:
            snapshot = env.observe("capacity_out")
            if snapshot["full"] == 0:
                env.sample_capacity(full="not_full")
        else:
            # Capacity boundary observation: 16 independently tracked entries.
            boundary = env.observe("capacity_out")
            assert boundary["full"] in (0, 1)

    events = {}
    for _ in range(16):
        event = await env.response(timeout_cycles=16)
        events[event.address] = event
    assert set(events) == {request.addr for request in requests}
    for index, request in enumerate(requests):
        event = events[request.addr]
        _assert_acquire_common(event, request, index, expected_opcode=6)
        assert event.channel == _channel(request.addr)
    env.sample_capacity(full="alloc_boundary")
    await env.step(1)
    full_snapshot = env.observe("capacity_out")
    if full_snapshot["full"] == 1:
        env.sample_capacity(full="full_16")

    # Release entry 0 through the consensus confirmation sequence and record
    # the post-release auxiliary io_full value (open contract, no oracle).
    await env.send_grant(
        0, _grant_data(0, 0, 0x51, 0x1111, denied=0, corrupt=0), timeout_cycles=8
    )
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x51)
    await _release_entry(env, 0)
    await env.step(2)
    after_release = env.observe("capacity_out")
    if after_release["full"] == 0:
        env.sample_capacity(full="after_release")
        env.sample_release_reuse(state="released")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 16
    assert summary["acquires"] == 16
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Request handshake (G-REQ-HANDSHAKE)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-IF-READY-BASIC")
async def test_template_if_ready_basic(env):
    """Legal stimulus: after reset in idle, drive legal req_bits on
    io_queryMQ_0 (MainPipe role) and io_queryMQ_1..3 (LoadPipe role) with
    aligned block addr, legal vaddr/vaddrAlias, source in {0,1,2},
    req_bits_cancel=0, io_wbq_block_miss_req_<n>=0; toggle req_valid 0->1 per
    port and sample ready on the same rising clock edge, with req_valid=0
    controls and free-slot/nonconflicting-block requests.

    Independent expected: io_queryMQ_<0..3>_ready is same-cycle combinational,
    only 1 when same-cycle req_valid=1, cancel=0, not wbq-blocked and
    alloc/merge eligible; req_valid=0 gives ready=0; acceptance only on
    req_valid&&ready rising edge; port 1..3 io_resp_<n>_handled=1 with id
    pointing to the owner at accept; io_resp_0 is not exported and is never
    fabricated.

    Completion: four-port valid=0/1 boundary sampled same-cycle; every accepted
    request reconciled by identity through Acquire/response; unaccepted or
    req_valid=0 inputs create no entry/Acquire; direct port 0 handled/id and
    merged observation remains recorded as gap.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    # req_valid=0 control on all four ports: ready is combinational ANDed with
    # req_valid and must be 0; no entry/Acquire may be created.
    for port in range(4):
        assert env.observe(f"query_out_{port}")["ready"] == 0
    env.sample_idle_handshake_controls()
    await env.step(2)
    assert env.checker.acquires == []
    assert env.checker.installs == []
    assert env.checker.finishes == []

    requests = [
        _load_request(0, 0x9000, 11),
        _load_request(1, 0x9040, 12),
        _load_request(2, 0x9080, 13),
        _load_request(3, 0x90C0, 14),
    ]
    for expected_id, request in enumerate(requests):
        accept = await env.accept(request, timeout_cycles=8)
        assert accept.port == request.port
        assert accept.ready == 1
        if request.port == 0:
            # io_resp_0 is not exported; never fabricate a direct read.
            assert accept.resp_id is None
            assert accept.resp_handled is None
        else:
            assert accept.resp_handled == 1
            assert accept.resp_id == expected_id

    # Every accepted request reconciles one-to-one through its Acquire.
    for expected_id, request in enumerate(requests):
        event = await env.response(_channel(request.addr), timeout_cycles=8)
        _assert_acquire_common(event, request, expected_id, expected_opcode=6)
    assert len(env.checker.acquires) == 4

    # Settle all four entries through one grant/finish and consensus release.
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    for expected_id, request in enumerate(requests):
        channel = _channel(request.addr)
        sink = 0x40 + expected_id
        await env.send_grant(
            channel,
            _grant_data(channel, expected_id, sink, 0x100 + expected_id),
            timeout_cycles=8,
        )
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
    for expected_id in range(4):
        await _release_entry(env, expected_id)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 4
    assert summary["acquires"] == 4
    assert summary["finishes"] == 4
    assert summary["installs"] == 0
    assert summary["pending"] == {}


@pytest.mark.scenario("S-IF-READY-PORT0-INDIRECT")
async def test_template_if_ready_port0_indirect(env):
    """Legal stimulus: MainPipe role drives only io_queryMQ_0 with a legal
    miss (load/store/AMO with distinguishable source); after acceptance on
    req_valid&&ready rising edge observe selected L2 channel
    io_mem_acquire_<ch> source/address and later
    io_main_pipe_req_bits_miss_id/source; no other query port is driven.

    Independent expected: exactly one Acquire after acceptance; bits_source and
    the later install miss_id point to the same entry derived from the
    independent lowest-free bitmap; if merge occurs no new Acquire appears and
    owner identity is unchanged; test API names never stand in for port
    signals.

    Completion: one port 0 allocation/merge identity indirectly reconciled; do
    not claim io_resp_0 or merged was directly verified.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)
    for port in (1, 2, 3):
        assert env.observe(f"query_out_{port}")["ready"] == 0

    req = _amo_request(
        0x1180,
        61,
        cmd=0b01110,
        amo_data=0x11112222333344445555666677778888,
        amo_mask=0x0F0F,
        amo_cmp=0x88887777666655554444333322221111,
        word_idx=2,
        coh_state=1,
        vaddr_alias=3,
    )
    accept = await env.accept(req, timeout_cycles=8)
    assert accept.port == 0
    # io_resp_0 and io_resp(i).merged are not exported; keep them unclaimed.
    assert accept.resp_id is None
    assert accept.resp_handled is None
    assert not accept.resp_observable

    acquire = await env.response(0, timeout_cycles=8)
    # Independent lowest-free bitmap on a reset-empty queue predicts entry 0.
    assert acquire.source == 0
    _assert_acquire_common(acquire, req, 0, expected_opcode=6)

    await _send_two_beats(env, 0, 0, 0x61, 0xAAAA, 0xBBBB, param=1)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x61)

    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == acquire.source
    assert install.snapshot["source"] == req.source
    _assert_install_fields(install.snapshot, req, 0)

    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    await _release_entry(env, 0)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Acquire fields (G-ACQUIRE)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-ACQ-FIELDS-STORE-AMO")
async def test_template_acq_fields_store_amo(env):
    """Legal stimulus: from port 0 submit legal store and AMO misses with
    distinguishable store_data/store_mask and amo_* fields, legal
    full_overwrite/req_coh_state; observe the selected channel Acquire
    handshake after acceptance; AMO keeps legal req_coh input.

    Independent expected: store/AMO Acquire opcode/param follow the
    independent permission table from full_overwrite/req_coh_state; size=6,
    address/source/user.* match the request; AMO fields are not lost or
    rewritten on Acquire (retained for install); valid holds until ready and
    only one handshake occurs.

    Completion: each accepted transaction has one Acquire handshake with
    per-field comparison, no duplicate, and the transaction is settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 0)
    await env.set_acquire_ready(1, 0)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    partial = _store_request(
        0x1100,
        31,
        full_overwrite=0,
        store_mask=0x0000_0000_0000_00FF,
        store_data=0x11223344,
        coh_state=1,
        vaddr_alias=2,
    )
    full = _store_request(
        0x1140,
        32,
        full_overwrite=1,
        store_mask=STORE_MASK_ALL,
        store_data=0xFEDCBA9876543210FEDCBA9876543210,
        coh_state=2,
        vaddr_alias=1,
    )
    amo = _amo_request(
        0x11C0,
        33,
        cmd=0b01011,
        amo_data=0x0123456789ABCDEF0123456789ABCDEF,
        amo_mask=0xA5A5,
        amo_cmp=0xFEDCBA9876543210FEDCBA9876543210,
        word_idx=5,
        coh_state=3,
        vaddr_alias=3,
    )

    # Partial-write store: hold Acquire ready low, check stable valid/fields,
    # then release exactly one handshake.
    accept = await env.accept(partial, timeout_cycles=8)
    assert accept.port == 0
    assert accept.resp_id is None and accept.resp_handled is None
    await env.step(2)
    held = env.observe("acquire_out_0")
    assert held["valid"] == 1
    assert held["opcode"] == 6
    assert held["size"] == 6
    assert held["address"] == partial.addr
    assert held["source"] == 0
    assert held["user_alias"] == partial.vaddr_alias
    assert held["user_vaddr"] == partial.vaddr >> 6
    assert env.checker.acquires == []
    env.sample_acquire_backpressure_hold(channel=0, kind="store_partial")
    await env.set_acquire_ready(0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, partial, 0, expected_opcode=6)
    env.sample_store_amo(perm="partial_block")

    # Full-overwrite store on channel 1 -> AcquirePerm opcode 7.
    await env.set_acquire_ready(1, 1)
    await env.accept(full, timeout_cycles=8)
    acquire_full = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acquire_full, full, 1, expected_opcode=7)
    env.sample_store_amo(perm="full_overwrite_perm")

    # AMO on channel 1 -> AcquireBlock opcode 6; fields retained for install.
    await env.accept(amo, timeout_cycles=8)
    acquire_amo = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acquire_amo, amo, 2, expected_opcode=6)
    env.sample_store_amo(amo_btot="amo_fields")

    # Finish the two single-beat transactions (no install without last beat).
    await env.send_grant(0, _grant_data(0, 0, 0x101, 0xAA), timeout_cycles=8)
    finish_partial = await env.wait_finish(timeout_cycles=8)
    assert (finish_partial.channel, finish_partial.sink) == (0, 0x101)
    await env.send_grant(1, _grant_data(1, 1, 0x102, 0xBB), timeout_cycles=8)
    finish_full = await env.wait_finish(timeout_cycles=8)
    assert (finish_full.channel, finish_full.sink) == (1, 0x102)

    # AMO completes two beats and one install; passthrough fields must match.
    await _send_two_beats(env, 1, 2, 0x103, 0x1111222233334444, 0x5555666677778888, param=1)
    finish_amo = await env.wait_finish(timeout_cycles=8)
    assert (finish_amo.channel, finish_amo.sink) == (1, 0x103)
    install = await env.wait_install(timeout_cycles=8)
    _assert_install_fields(install.snapshot, amo, 2)
    await env.send_s2_info(miss_id=2)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 2
    assert refill.snapshot["miss_param"] == 1
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill.snapshot["error_denied"] == 0
    assert refill.snapshot["error_corrupt"] == 0

    for miss_id in range(3):
        await _release_entry(env, miss_id)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3
    assert summary["acquires"] == 3
    assert summary["installs"] == 1
    assert summary["finishes"] == 3
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Merge behavior (G-MERGE)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-MERGE-STORE-HIT")
async def test_template_merge_store_hit(env):
    """Legal stimulus: port 0 accepts a first partial-write store miss as
    owner before the MainPipe refill response; within the merge window
    port 1..3 sends a second legal same-block same-alias store miss carrying
    distinguishable store_data/store_mask; sample the second port's
    ready/handled/id and monitor for new Acquire.

    Independent expected: second store merges into owner, port 1..3
    handled=1 with id=owner id; no new allocation and no second Acquire;
    merged bytes are not lost (data correctness is judged by the independent
    64B line model in MQ-STORE-DATA scenarios).

    Completion: merged accept identity and owner matched, no new entry or
    Acquire; second store bytes later checked in refill_info by the
    independent line model; any real failure is retained as FAIL and archived.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    owner_mask = 0x0000_0000_0000_0003
    owner_data = 0xBBAA
    owner = _store_request(
        0xD000,
        31,
        full_overwrite=0,
        store_mask=owner_mask,
        store_data=owner_data,
        vaddr_alias=1,
    )
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert accept_owner.port == 0
    assert accept_owner.resp_id is None and accept_owner.resp_handled is None
    acq_owner = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

    # LoadPipe ports 1..3 carry no store_data/store_mask field; their legal
    # second store merges into the owner and returns the owner id.
    second_pipe = QueryRequest(
        port=2,
        source=SOURCE_STORE,
        cmd=0,
        addr=0xD000,
        vaddr=0xD000,
        vaddr_alias=1,
        request_id=32,
    )
    accept_pipe = await env.accept(second_pipe, timeout_cycles=8)
    assert accept_pipe.resp_handled == 1
    assert accept_pipe.resp_id == 0
    assert len(env.checker.acquires) == 1
    env.sample_merge(hit="store_hit")

    # Only port 0 carries the second store's distinguishable bytes.
    second_mask = 0x0000_0000_0000_0005
    second_data = 0x00220011
    second_port0 = _store_request(
        0xD000,
        33,
        full_overwrite=0,
        store_mask=second_mask,
        store_data=second_data,
        vaddr_alias=1,
    )
    accept_second = await env.accept(second_port0, timeout_cycles=8)
    assert accept_second.port == 0
    assert accept_second.resp_id is None and accept_second.resp_handled is None
    assert len(env.checker.acquires) == 1

    beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    beat1_data = int.from_bytes(bytes(range(0x80, 0xA0)), "little")
    expected_bytes = bytearray(
        beat0_data.to_bytes(32, "little") + beat1_data.to_bytes(32, "little")
    )
    for mask, data in ((owner_mask, owner_data), (second_mask, second_data)):
        data_bytes = data.to_bytes(LINE_BYTES, "little")
        for byte_index in range(LINE_BYTES):
            if (mask >> byte_index) & 1:
                expected_bytes[byte_index] = data_bytes[byte_index]
    expected_line = int.from_bytes(expected_bytes, "little")

    await _send_two_beats(env, 0, 0, 0x92, beat0_data, beat1_data)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x92)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 0
    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill.snapshot["store_data"] == expected_line

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-MERGE-ALIAS-MISS")
async def test_template_merge_alias_miss(env):
    """Legal stimulus: after an owner entry exists, within the merge window
    submit a legal miss with the same block address but a different
    vaddrAlias, paired with a same-alias different-block control; sample ready
    and io_resp_<1..3> handled/id and monitor new entry/Acquire.

    Independent expected: alias mismatch does not merge; no owner-merge
    semantics are returned and the request follows independent new-allocation
    or rejection rules; if newly allocated it gets an independent id and one
    new Acquire.

    Completion: each candidate checked for absence of wrong merge; new
    allocation/rejection matches the model and all transactions settle.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)

    owner = _load_request(1, 0xA000, 1, vaddr_alias=1)
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert (accept_owner.resp_id, accept_owner.resp_handled) == (0, 1)
    acq_owner = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

    # Same block but a different alias does not merge and, because the block
    # is already occupied, it is rejected rather than given a second owner.
    mismatched = _load_request(2, 0xA000, 2, vaddr_alias=2)
    mismatch_uid = 1
    rejected = await env.offer(mismatched, timeout_cycles=2, require_accept=False)
    assert rejected is None
    assert mismatch_uid in env.checker.rejected
    assert "no acceptance" in env.rejected(mismatch_uid)
    assert len(env.checker.acquires) == 1
    env.sample_merge(miss="alias_miss")

    # Same block and matching alias inside the open load window merges into
    # the owner and does not produce a second Acquire.
    matching = _load_request(2, 0xA000, 2, vaddr_alias=1)
    accept_match = await env.accept(matching, timeout_cycles=8)
    assert accept_match.resp_handled == 1
    assert accept_match.resp_id == accept_owner.resp_id
    assert len(env.checker.acquires) == 1

    # Same alias but a different 64B block allocates an independent owner.
    different_block = _load_request(3, 0xA040, 3, vaddr_alias=1)
    accept_block = await env.accept(different_block, timeout_cycles=8)
    assert (accept_block.resp_id, accept_block.resp_handled) == (1, 1)
    acq_block = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acq_block, different_block, 1, expected_opcode=6)

    await env.send_grant(0, _grant_data(0, 0, 0x71, 0x11), timeout_cycles=8)
    finish0 = await env.wait_finish(timeout_cycles=8)
    assert (finish0.channel, finish0.sink) == (0, 0x71)
    await env.send_grant(1, _grant_data(1, 1, 0x72, 0x22), timeout_cycles=8)
    finish1 = await env.wait_finish(timeout_cycles=8)
    assert (finish1.channel, finish1.sink) == (1, 0x72)
    await _release_entry(env, 0)
    await _release_entry(env, 1)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3
    assert summary["rejected"] == 1
    assert summary["acquires"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


@pytest.mark.scenario("S-MERGE-BLOCK-MISS")
async def test_template_merge_block_miss(env):
    """Legal stimulus: after an owner entry exists, within the merge window
    submit a legal miss with the same alias but a different 64B block address
    as the control; record accept-edge ready/handled/id and subsequent
    entry/Acquire.

    Independent expected: different block address does not merge; old owner
    identity is not returned; independent new allocation or rejection applies;
    old and new transaction identities are independent with no duplicate
    owner.

    Completion: no erroneous merge observed, identities are independent and
    all transactions settle.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)

    owner = _load_request(1, 0xB000, 11, vaddr_alias=1)
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert (accept_owner.resp_id, accept_owner.resp_handled) == (0, 1)
    acq_owner = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

    # Same alias but a different 64B block allocates an independent owner.
    control = _load_request(2, 0xB040, 12, vaddr_alias=1)
    accept_control = await env.accept(control, timeout_cycles=8)
    assert accept_control.resp_handled == 1
    assert accept_control.resp_id == 1
    assert accept_control.resp_id != accept_owner.resp_id
    acq_control = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acq_control, control, 1, expected_opcode=6)
    assert len(env.checker.acquires) == 2
    env.sample_merge(miss="block_miss")

    await env.send_grant(0, _grant_data(0, 0, 0x81, 0x11), timeout_cycles=8)
    finish0 = await env.wait_finish(timeout_cycles=8)
    assert (finish0.channel, finish0.sink) == (0, 0x81)
    await env.send_grant(1, _grant_data(1, 1, 0x82, 0x22), timeout_cycles=8)
    finish1 = await env.wait_finish(timeout_cycles=8)
    assert (finish1.channel, finish1.sink) == (1, 0x82)
    await _release_entry(env, 0)
    await _release_entry(env, 1)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


@pytest.mark.scenario("S-MERGE-AMO-NOMERGE")
async def test_template_merge_amo_nomerge(env):
    """Legal stimulus: within an owner load/store merge window submit an AMO
    miss (source=2, legal amo_* fields, matching block/alias), paired with a
    normal load mergeable control; sample ready/handled/id and later Acquire.

    Independent expected: AMO does not merge into a normal owner (handled per
    independent rules); the load control can merge inside the window; AMO does
    not produce owner-merge handled/id; the new transaction gets an
    independent id and Acquire per allocation rules or is rejected.

    Completion: paired AMO/load results match the model and all transactions
    subsequently settle.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)

    owner = _load_request(1, 0xC000, 21, vaddr_alias=0)
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert (accept_owner.resp_id, accept_owner.resp_handled) == (0, 1)
    acq_owner = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

    # AMO with matching block/alias cannot merge into the load owner and the
    # occupied block cannot be re-allocated, so it is rejected.
    amo = _amo_request(
        0xC000,
        22,
        cmd=0b00101,
        amo_data=0x1234567890ABCDEF1234567890ABCDEF,
        amo_mask=0x5555,
        amo_cmp=0x0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F0F,
        word_idx=4,
        coh_state=1,
        vaddr_alias=0,
    )
    amo_uid = 1
    rejected = await env.offer(amo, timeout_cycles=2, require_accept=False)
    assert rejected is None
    assert amo_uid in env.checker.rejected
    assert "no acceptance" in env.rejected(amo_uid)
    assert len(env.checker.acquires) == 1
    env.sample_merge(miss="amo_nomerge")

    # Paired load control inside the open window merges into the load owner.
    load_control = _load_request(2, 0xC000, 23, vaddr_alias=0)
    accept_control = await env.accept(load_control, timeout_cycles=8)
    assert accept_control.resp_handled == 1
    assert accept_control.resp_id == accept_owner.resp_id
    assert len(env.checker.acquires) == 1

    await env.send_grant(0, _grant_data(0, 0, 0x91, 0x33), timeout_cycles=8)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x91)
    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["rejected"] == 1
    assert summary["acquires"] == 1
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-MERGE-WINDOW-CLOSED")
async def test_template_merge_window_closed(env):
    """Legal stimulus: establish an owner load and deliver the first 32B
    GrantData beat handshake (closing the merge window), then submit a legal
    same-block same-alias load miss; also submit the same condition before the
    first beat as a control; sample ready/io_resp and later entry/Acquire.

    Independent expected: after the first beat the window is closed, so the
    load candidate no longer merges (reject or independent handling, never
    owner merged semantics); the pre-first-beat control can merge; no second
    Acquire to the old owner; when rejected no new entry is created.

    Completion: paired before/after window behavior differences checked, no
    erroneous merge; rejection/allocation result recorded and transactions
    settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)

    owner = _load_request(1, 0xE000, 41, vaddr_alias=0)
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert (accept_owner.resp_id, accept_owner.resp_handled) == (0, 1)
    acq_owner = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

    # Pre-first-beat control merges into the owner without a new Acquire.
    pre_control = _load_request(2, 0xE000, 42, vaddr_alias=0)
    accept_pre = await env.accept(pre_control, timeout_cycles=8)
    assert accept_pre.resp_handled == 1
    assert accept_pre.resp_id == accept_owner.resp_id
    assert len(env.checker.acquires) == 1

    # Deliver the first 32B GrantData beat: the load merge window closes.
    sink = 0xA1
    await env.send_grant(0, _grant_data(0, 0, sink, 0x1111), timeout_cycles=8)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, sink)
    await env.step(1)

    post_candidate = _load_request(3, 0xE000, 43, vaddr_alias=0)
    post_uid = 2
    rejected = await env.offer(post_candidate, timeout_cycles=2, require_accept=False)
    assert rejected is None
    assert post_uid in env.checker.rejected
    assert "no acceptance" in env.rejected(post_uid)
    assert len(env.checker.acquires) == 1
    env.sample_merge(miss="window_closed")

    await env.send_grant(0, _grant_data(0, 0, sink, 0x2222), timeout_cycles=8)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 0
    _assert_install_fields(install.snapshot, owner, 0)
    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["rejected"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-MERGE-PORT0-INDIRECT")
async def test_template_merge_port0_indirect(env):
    """Legal stimulus: MainPipe role on io_queryMQ_0 establishes an owner
    (load/store), then within the window port 0 sends a same-block same-alias
    candidate; observe via later io_mem_acquire source counts and
    io_main_pipe_req_bits_miss_id whether a new entry/Acquire appeared.

    Independent expected: on a port 0 hit no new Acquire or new entry is
    produced (owner miss_id unchanged); on a miss an extra Acquire/new id
    appears; judgment uses indirect counts only and never fabricates an
    io_resp_0/merged read.

    Completion: indirect count reconciliation completed and direct-visibility
    gap recorded; do not claim io_resp_0 was directly verified.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    owner = _store_request(
        0xF000,
        31,
        full_overwrite=0,
        store_mask=0x0000_0000_0000_0003,
        store_data=0xBBAA,
        vaddr_alias=1,
    )
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert accept_owner.port == 0
    # io_resp_0/merged are not exported; only indirect evidence is used.
    assert accept_owner.resp_id is None and accept_owner.resp_handled is None
    acq_owner = await env.response(0, timeout_cycles=8)
    assert acq_owner.source == 0
    _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

    candidate = _store_request(
        0xF000,
        32,
        full_overwrite=0,
        store_mask=0x0000_0000_0000_000C,
        store_data=0xCCBBAA00,
        vaddr_alias=1,
    )
    accept_candidate = await env.accept(candidate, timeout_cycles=8)
    assert accept_candidate.port == 0
    assert accept_candidate.resp_id is None and accept_candidate.resp_handled is None
    # No new Acquire on a merged port-0 hit.
    assert len(env.checker.acquires) == 1

    # Control: a different block allocates an independent new entry/Acquire.
    other = _store_request(
        0xF040,
        33,
        full_overwrite=0,
        store_mask=0x0000_0000_0000_0001,
        store_data=0x77,
        vaddr_alias=1,
    )
    await env.accept(other, timeout_cycles=8)
    acq_other = await env.response(1, timeout_cycles=8)
    assert acq_other.source == 1
    _assert_acquire_common(acq_other, other, 1, expected_opcode=6)
    assert len(env.checker.acquires) == 2

    await _send_two_beats(env, 0, 0, 0x93, 0x1111, 0x2222)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x93)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 0
    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0

    await env.send_grant(1, _grant_data(1, 1, 0x94, 0x33), timeout_cycles=8)
    finish1 = await env.wait_finish(timeout_cycles=8)
    assert (finish1.channel, finish1.sink) == (1, 0x94)
    await _release_entry(env, 0)
    await _release_entry(env, 1)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3
    assert summary["acquires"] == 2
    assert summary["installs"] == 1
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Multi-port merge (G-MERGE, MQ-MERGE-MULTI)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-MULTI-LEADER-FOLLOWER")
async def test_template_multi_leader_follower(env):
    """Legal stimulus: on one clock rising edge multiple queryMQ ports (for
    example port 0 MainPipe with port 1 LoadPipe, or two LoadPipe ports)
    submit same-block same-alias legal load requests covering follower-after-
    leader combinations; sample each port's ready, io_resp_<1..3> handled/id
    and count Acquires and entry occupancy.

    Independent expected: one same-cycle group produces exactly one owner
    entry and one Acquire; the accepted leader lets followers see ready=1
    returning the same owner id (port 1..3 directly observed); no second owner
    or second Acquire; a follower is ready only when the leader is accepted
    and the target can accept a load.

    Completion: each combination's ready/id/owner count checked, unique owner
    and single Acquire confirmed, all transactions settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)

    # Combination 1: MainPipe port 0 load leads, LoadPipe port 1 follows.
    req0 = _load_request(0, 0x10000, 1)
    req1 = _load_request(1, 0x10000, 2)
    accepts = await env.offer_many([req0, req1], timeout_cycles=8)
    assert len(accepts) == 2
    assert len({accept.tick for accept in accepts}) == 1
    accept0 = next(a for a in accepts if a.port == 0)
    accept1 = next(a for a in accepts if a.port == 1)
    assert accept0.ready == 1
    assert accept0.resp_id is None and accept0.resp_handled is None
    assert accept1.resp_handled == 1
    assert accept1.resp_id == 0
    acq0 = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq0, req0, 0, expected_opcode=6)
    assert len(env.checker.acquires) == 1

    # Combination 2: two LoadPipe ports 2 and 3, same block and alias.
    req2 = _load_request(2, 0x10040, 3)
    req3 = _load_request(3, 0x10040, 4)
    accepts_b = await env.offer_many([req2, req3], timeout_cycles=8)
    assert len(accepts_b) == 2
    assert len({accept.tick for accept in accepts_b}) == 1
    accept2 = next(a for a in accepts_b if a.port == 2)
    accept3 = next(a for a in accepts_b if a.port == 3)
    assert (accept2.resp_id, accept2.resp_handled) == (1, 1)
    assert (accept3.resp_id, accept3.resp_handled) == (1, 1)
    acq1 = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acq1, req2, 1, expected_opcode=6)
    assert len(env.checker.acquires) == 2

    # Combination 3: MainPipe store leads, LoadPipe port 1 load follows.
    req_store = _store_request(
        0x10080,
        5,
        full_overwrite=0,
        store_mask=0x1,
        store_data=0x5A,
    )
    req_follow = _load_request(1, 0x10080, 6)
    accepts_c = await env.offer_many([req_store, req_follow], timeout_cycles=8)
    assert len(accepts_c) == 2
    assert len({accept.tick for accept in accepts_c}) == 1
    accept_s = next(a for a in accepts_c if a.port == 0)
    accept_f = next(a for a in accepts_c if a.port == 1)
    assert accept_s.resp_id is None and accept_s.resp_handled is None
    assert (accept_f.resp_id, accept_f.resp_handled) == (2, 1)
    acq2 = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq2, req_store, 2, expected_opcode=6)
    assert len(env.checker.acquires) == 3

    # Settle the three unique owners (one per same-cycle group).
    for expected_id, address in ((0, 0x10000), (1, 0x10040), (2, 0x10080)):
        channel = _channel(address)
        sink = 0xA1 + expected_id
        await env.send_grant(
            channel,
            _grant_data(channel, expected_id, sink, 0x10 + expected_id),
            timeout_cycles=8,
        )
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
    for expected_id in range(3):
        await _release_entry(env, expected_id)

    env.sample_merge(multi="leader_follower")
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 6
    assert summary["acquires"] == 3
    assert summary["finishes"] == 3
    assert summary["pending"] == {}


@pytest.mark.scenario("S-MULTI-INCOMPATIBLE-NOMERGE")
async def test_template_multi_incompatible_nomerge(env):
    """Legal stimulus: same-cycle multi-port requests to the same block with
    an incompatible type combination (for example LoadPipe AMO together with a
    normal load, or an owner combination incompatible with the new request;
    prefetch out-of-domain excluded), paired with a compatible load
    combination control; sample each port's ready and resp id.

    Independent expected: incompatible combinations do not share an owner;
    only rule-compatible combinations share; no two owners and no wrong
    follower ready appear; every accepted transaction identity is independently
    reconcilable.

    Completion: each combination's compatible/incompatible result matches the
    model and all transactions settle.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)

    # Incompatible same-cycle pair: MainPipe AMO leads, LoadPipe load targeting
    # the same block must not follow an AMO leader and cannot become a second
    # owner in the same cycle.
    amo = _amo_request(
        0x11000,
        11,
        cmd=0b00011,
        amo_data=0x11112222333344445555666677778888,
        amo_mask=0x0F0F,
        amo_cmp=0x99998888777766665555444433332222,
        word_idx=3,
        coh_state=1,
    )
    load_bad = _load_request(1, 0x11000, 12)
    results = await asyncio.gather(
        env.offer(amo, timeout_cycles=2, require_accept=False),
        env.offer(load_bad, timeout_cycles=2, require_accept=False),
    )
    accept_amo = results[0]
    reject_load = results[1]
    assert accept_amo is not None
    assert accept_amo.port == 0
    assert accept_amo.resp_id is None and accept_amo.resp_handled is None
    assert reject_load is None
    assert 1 in env.checker.rejected
    acq_amo = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_amo, amo, 0, expected_opcode=6)
    assert len(env.checker.acquires) == 1

    # Compatible control: MainPipe load + LoadPipe load on the same block share
    # one owner and one Acquire.
    load_lead = _load_request(0, 0x11040, 13)
    load_follow = _load_request(1, 0x11040, 14)
    accepts = await env.offer_many([load_lead, load_follow], timeout_cycles=8)
    assert len(accepts) == 2
    assert len({accept.tick for accept in accepts}) == 1
    lead = next(a for a in accepts if a.port == 0)
    follow = next(a for a in accepts if a.port == 1)
    assert lead.resp_id is None and lead.resp_handled is None
    assert (follow.resp_id, follow.resp_handled) == (1, 1)
    acq_load = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acq_load, load_lead, 1, expected_opcode=6)
    assert len(env.checker.acquires) == 2

    await env.send_grant(0, _grant_data(0, 0, 0xB1, 0x1), timeout_cycles=8)
    finish0 = await env.wait_finish(timeout_cycles=8)
    assert (finish0.channel, finish0.sink) == (0, 0xB1)
    await env.send_grant(1, _grant_data(1, 1, 0xB2, 0x2), timeout_cycles=8)
    finish1 = await env.wait_finish(timeout_cycles=8)
    assert (finish1.channel, finish1.sink) == (1, 0xB2)
    await _release_entry(env, 0)
    await _release_entry(env, 1)
    env.sample_merge(multi="incompatible_nomerge")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3
    assert summary["rejected"] == 1
    assert summary["acquires"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


@pytest.mark.scenario("S-MULTI-PORT0-ACCT")
async def test_template_multi_port0_acct(env):
    """Legal stimulus: same-cycle multi-port same-block combinations including
    port 0 and a non-zero port, constructing both merge and allocation
    outcomes; sample port 1..3 handled/id and later Acquire source/miss_id
    counts.

    Independent expected: port 1..3 accounting matches the unique owner; port 0
    is checked only through indirect Acquire/miss_id evidence and is not
    treated as a direct resp0 read; no duplicate owner or second Acquire.

    Completion: indirect identity reconciliation completed and the
    OBS-RESP0/OBS-MERGED gap retained.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    # Owner entry id 0 on block 0x12000.
    owner = _load_request(1, 0x12000, 1, vaddr_alias=0)
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert (accept_owner.resp_id, accept_owner.resp_handled) == (0, 1)
    acq_owner = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

    # Same-cycle port 0 + port 2 merge combination into existing owner id 0.
    merge0 = _load_request(0, 0x12000, 2, vaddr_alias=0)
    merge2 = _load_request(2, 0x12000, 2, vaddr_alias=0)
    accepts_merge = await env.offer_many([merge0, merge2], timeout_cycles=8)
    assert len(accepts_merge) == 2
    assert len({accept.tick for accept in accepts_merge}) == 1
    port0_merge = next(a for a in accepts_merge if a.port == 0)
    port2_merge = next(a for a in accepts_merge if a.port == 2)
    assert port0_merge.resp_id is None and port0_merge.resp_handled is None
    assert (port2_merge.resp_id, port2_merge.resp_handled) == (0, 1)
    assert len(env.checker.acquires) == 1

    # Same-cycle port 0 + port 1 allocation combination on a different block.
    alloc0 = _load_request(0, 0x12040, 4, vaddr_alias=2)
    alloc1 = _load_request(1, 0x12040, 5, vaddr_alias=2)
    accepts_alloc = await env.offer_many([alloc0, alloc1], timeout_cycles=8)
    assert len(accepts_alloc) == 2
    assert len({accept.tick for accept in accepts_alloc}) == 1
    port0_alloc = next(a for a in accepts_alloc if a.port == 0)
    port1_alloc = next(a for a in accepts_alloc if a.port == 1)
    assert port0_alloc.resp_id is None and port0_alloc.resp_handled is None
    assert (port1_alloc.resp_id, port1_alloc.resp_handled) == (1, 1)
    acq_alloc = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acq_alloc, alloc0, 1, expected_opcode=6)
    assert len(env.checker.acquires) == 2

    # Reconcile both owners through their install miss_id.
    await _send_two_beats(env, 0, 0, 0xC1, 0x1111, 0x2222)
    finish0 = await env.wait_finish(timeout_cycles=8)
    assert (finish0.channel, finish0.sink) == (0, 0xC1)
    install0 = await env.wait_install(timeout_cycles=8)
    assert install0.snapshot["miss_id"] == 0
    _assert_install_fields(install0.snapshot, owner, 0)

    await _send_two_beats(env, 1, 1, 0xC2, 0x3333, 0x4444)
    finish1 = await env.wait_finish(timeout_cycles=8)
    assert (finish1.channel, finish1.sink) == (1, 0xC2)
    install1 = await env.wait_install(timeout_cycles=8)
    assert install1.snapshot["miss_id"] == 1
    _assert_install_fields(install1.snapshot, alloc0, 1)

    env.sample_merge(multi="port0_accounting")
    await _release_entry(env, 0)
    await _release_entry(env, 1)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 5
    assert summary["acquires"] == 2
    assert summary["installs"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Store permission and data (G-STORE-AMO)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-STORE-PERM-COH-PAIR")
async def test_template_store_perm_coh_pair(env):
    """Legal stimulus: for a partial-write store apply a paired control that
    changes req_coh_state between two distinguishable legal-domain values
    while keeping all other fields/address identical; record Acquire
    opcode/param/size/address/source.

    Independent expected: only the req_coh_state-dependent permission param
    changes according to the independent table; opcode/size/address/source
    stay unchanged; if the independent table is unconfirmed, record the
    difference as an inferred gap and do not claim confirmation.

    Completion: paired observations recorded completely, changed field range
    checked against the independent table, and transactions settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)

    address = 0x1D000
    store_mask = 0x0000_0000_0000_00FF
    store_data = 0x11223344

    async def run_one(coh_state: int, sink: int):
        request = _store_request(
            address,
            61,
            full_overwrite=0,
            store_mask=store_mask,
            store_data=store_data,
            coh_state=coh_state,
            vaddr_alias=1,
        )
        accept = await env.accept(request, timeout_cycles=8)
        assert accept.port == 0
        assert accept.resp_id is None and accept.resp_handled is None
        acquire = await env.response(0, timeout_cycles=8)
        assert acquire.channel == _channel(address)
        assert acquire.opcode == 6
        assert acquire.size == 6
        assert acquire.address == address
        assert acquire.source == 0
        assert acquire.user_alias == 1
        assert acquire.user_vaddr == address >> 6
        beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
        beat1_data = int.from_bytes(bytes(range(0x40, 0x60)), "little")
        await _send_two_beats(env, 0, 0, sink, beat0_data, beat1_data)
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (0, sink)
        install = await env.wait_install(timeout_cycles=8)
        assert install.snapshot["miss_id"] == 0
        _assert_install_fields(install.snapshot, request, 0)
        await _release_entry(env, 0)
        env.checker.note_release(0)
        return acquire

    # Paired control: identical fields/address, only req_coh_state differs.
    acq_coh0 = await run_one(coh_state=0, sink=0x61)
    acq_coh1 = await run_one(coh_state=1, sink=0x62)

    assert acq_coh0.channel == acq_coh1.channel == _channel(address)
    assert acq_coh0.opcode == acq_coh1.opcode == 6
    assert acq_coh0.size == acq_coh1.size == 6
    assert acq_coh0.address == acq_coh1.address == address
    assert acq_coh0.source == acq_coh1.source == 0
    assert acq_coh0.user_alias == acq_coh1.user_alias == 1
    assert acq_coh0.user_vaddr == acq_coh1.user_vaddr == address >> 6
    assert 0 <= acq_coh0.param < 8
    assert 0 <= acq_coh1.param < 8
    # Independent req_coh_state -> grow-permissions param table is inferred
    # (unconfirmed): record the observed param pair as an inferred gap and do
    # not claim confirmation of a specific mapping.
    observed_param_pair = (acq_coh0.param, acq_coh1.param)
    assert isinstance(observed_param_pair, tuple)
    env.sample_store_amo(perm="coh_pair_change")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["installs"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


@pytest.mark.scenario("S-STORE-DATA-SECOND-MERGE")
async def test_template_store_data_second_merge(env):
    """Legal stimulus: port 0 accepts a partial-write store owner and keeps
    the merge window open; another port sends a same-block same-alias second
    partial-write store whose store_data/store_mask covers distinguishable
    bytes from the first, and the merge is confirmed accepted; then L2 sends
    the owner's two legal beats and s2 hit is driven to sample
    bits_store_data[511:0]/bits_store_mask[63:0].

    Independent expected: the independent 64B line must contain masked bytes
    from both stores (the second overrides corresponding bytes); if byte loss
    occurs retain the real FAIL and archive it under
    MQ-STORE-MERGE-DATA-PENDING without deleting assertions or changing
    expected.

    Completion: byte comparison covers both stores' contributions; merge
    accounting and data settle; on failure retain FAIL and record evidence.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)

    first_mask = 0x0000_0000_0000_010F
    first_data = int.from_bytes(bytes((0x11 + i) & 0xFF for i in range(64)), "little")
    second_mask = 0x0000_0300_0000_0006
    second_data = int.from_bytes(bytes((0xA0 + i) & 0xFF for i in range(64)), "little")
    owner = _store_request(
        0x19000,
        21,
        full_overwrite=0,
        store_mask=first_mask,
        store_data=first_data,
        vaddr_alias=1,
    )
    accept_owner = await env.accept(owner, timeout_cycles=8)
    assert accept_owner.port == 0
    assert accept_owner.resp_id is None and accept_owner.resp_handled is None
    acq_owner = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

    second = _store_request(
        0x19000,
        22,
        full_overwrite=0,
        store_mask=second_mask,
        store_data=second_data,
        vaddr_alias=1,
    )
    accept_second = await env.accept(second, timeout_cycles=8)
    assert accept_second.port == 0
    assert accept_second.resp_id is None and accept_second.resp_handled is None
    assert len(env.checker.acquires) == 1

    beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    beat1_data = int.from_bytes(bytes(range(0x80, 0xA0)), "little")
    # Independent 64B byte model: L2 beats then first store then second store
    # (the second store overrides overlapping bytes).
    line = bytearray(
        beat0_data.to_bytes(32, "little") + beat1_data.to_bytes(32, "little")
    )
    for mask, data in ((first_mask, first_data), (second_mask, second_data)):
        data_bytes = data.to_bytes(LINE_BYTES, "little")
        for byte_index in range(LINE_BYTES):
            if (mask >> byte_index) & 1:
                line[byte_index] = data_bytes[byte_index]
    expected_line = int.from_bytes(line, "little")
    assert line[1] == (second_data >> 8) & 0xFF
    assert line[0] == first_data & 0xFF
    assert line[40] == (second_data >> (8 * 40)) & 0xFF

    await _send_two_beats(env, 0, 0, 0x91, beat0_data, beat1_data)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x91)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 0
    matched = second if install.snapshot["request_id"] == second.request_id else owner
    _assert_install_fields(install.snapshot, matched, 0)
    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill.snapshot["store_data"] == expected_line
    env.sample_store_amo(perm="partial_block", data="second_merge")

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-STORE-DATA-CROSS-BEAT")
async def test_template_store_data_cross_beat(env):
    """Legal stimulus: a partial-write store whose store_mask hits multiple
    bytes in both beat 0 and beat 1, with unique patterns in the two L2 beats,
    driving s2 hit refill_info and subsequent install.

    Independent expected: every masked byte, whether in the low or high 32B,
    takes the corresponding store_data byte and unmasked bytes take the
    corresponding L2 beat byte; the line concatenation order is beat0 -> low
    32B and beat1 -> high 32B; byte-exact across the full 64B line.

    Completion: all cross-beat bytes compared and install fields consistent,
    both beats settled.
    """
    await env.reset()
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    store_mask = (
        (1 << 0) | (1 << 1) | (1 << 15) | (1 << 31)
        | (1 << 32) | (1 << 33) | (1 << 47) | (1 << 63)
    )
    store_data = int.from_bytes(
        bytes((0x40 + i) & 0xFF for i in range(64)), "little"
    )
    request = _store_request(
        0x19440,
        31,
        full_overwrite=0,
        store_mask=store_mask,
        store_data=store_data,
    )
    accept = await env.accept(request, timeout_cycles=8)
    assert accept.port == 0
    assert accept.resp_id is None and accept.resp_handled is None
    acquire = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acquire, request, 0, expected_opcode=6)

    beat0_data = int.from_bytes(bytes(range(0x10, 0x30)), "little")
    beat1_data = int.from_bytes(bytes(range(0x90, 0xB0)), "little")
    expected_line = _expected_store_line(
        store_data, store_mask, beat0_data, beat1_data
    )
    expected_bytes = expected_line.to_bytes(LINE_BYTES, "little")
    assert expected_bytes[0] == (store_data >> 0) & 0xFF
    assert expected_bytes[31] == (store_data >> (8 * 31)) & 0xFF
    assert expected_bytes[32] == (store_data >> (8 * 32)) & 0xFF
    assert expected_bytes[63] == (store_data >> (8 * 63)) & 0xFF
    assert expected_bytes[2] == beat0_data.to_bytes(32, "little")[2]
    assert expected_bytes[40] == beat1_data.to_bytes(32, "little")[8]

    await _send_two_beats(env, 1, 0, 0x92, beat0_data, beat1_data)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (1, 0x92)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 0
    _assert_install_fields(install.snapshot, request, 0)
    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill.snapshot["store_data"] == expected_line
    env.sample_store_amo(perm="partial_block", data="cross_beat")

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-AMO-FIELDS")
async def test_template_amo_fields(env):
    """Legal stimulus: from port 0 submit an AMO miss (source=2) with
    distinguishable amo_data[127:0], amo_mask[15:0], amo_cmp[127:0],
    word_idx[2:0] and cmd; complete two legal refill beats and s2 hit, sampling
    io_main_pipe_req handshake bits_*.

    Independent expected: io_main_pipe_req bits_amo_data/amo_mask/amo_cmp/
    word_idx/cmd pass through unchanged from the input; miss_id/addr/vaddr/
    source correspond to the entry request; no loss or misalignment; install
    request handshakes exactly once (replay excepted).

    Completion: all passthrough fields compared, one install handshake
    confirmed, subsequent flow settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)

    req = _amo_request(
        0x1180,
        41,
        cmd=0b10101,
        amo_data=0x0123456789ABCDEF0123456789ABCDEF,
        amo_mask=0xA5A5,
        amo_cmp=0xFEDCBA9876543210FEDCBA9876543210,
        word_idx=6,
        coh_state=1,
        vaddr_alias=2,
    )
    accept = await env.accept(req, timeout_cycles=8)
    assert accept.port == 0
    assert accept.resp_id is None and accept.resp_handled is None
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, req, 0, expected_opcode=6)

    beat0_data = 0x00112233445566778899AABBCCDDEEFF
    beat1_data = 0xFFEEDDCCBBAA99887766554433221100
    await _send_two_beats(env, 0, 0, 0x21, beat0_data, beat1_data, param=3)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x21)

    install = await env.wait_install(timeout_cycles=8)
    expected = expected_install_fields(req, miss_id=0)
    for name in (
        "miss_id",
        "occupy_way",
        "source",
        "cmd",
        "vaddr",
        "addr",
        "word_idx",
        "amo_data",
        "amo_mask",
        "amo_cmp",
        "pf_source",
        "request_id",
    ):
        assert install.snapshot[name] == expected[name], (
            name,
            install.snapshot[name],
            expected[name],
        )
    assert install.snapshot["miss_fail_cause_evict_btot"] == 0

    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["valid"] == 1
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill.snapshot["miss_param"] == 3
    assert refill.snapshot["error_denied"] == 0
    assert refill.snapshot["error_corrupt"] == 0
    assert refill.snapshot["refill_latency"] == 0
    env.sample_store_amo(amo_btot="amo_fields")

    await env.step(2)
    assert len(env.checker.installs) == 1
    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-BTOT-WAY")
async def test_template_btot_way(env):
    """Legal stimulus: from port 0 submit a legal isBtoT=1 miss with a
    distinguishable occupy_way; after refill and before install drive MainPipe
    s2 information (s2_evict_BtoT_way, s2_next_evict_way, s2_replay_to_mq)
    legal combinations; sample io_main_pipe_req bits_occupy_way/
    miss_fail_cause_evict_btot and replay fields; io_occupy_fail_<0..2> is
    recorded only.

    Independent expected: occupy_way passes through initially; s2
    evict_BtoT_way/replay updates the current way per independent rules;
    replay install fields match the updated way; io_occupy_fail feedback is
    owned by DCache top and is not a pass basis here.

    Completion: passthrough and updated fields compared; occupy_fail
    out-of-domain ownership marked.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    # main_pipe_req_ready stays 0 so the install request is observable while
    # the s2 evict/replay information updates the entry way.
    # BtoT occupy set input for vaddr=0x2000 computes to (2<<6)|0 = 0x80;
    # the output relationship is out-of-domain and recorded only.
    await env.set_capacity(evict_set=0x80, occupy_sets=(0x80, 0x5, 0x9))
    initial_capacity = env.observe("capacity_out")
    assert all(
        initial_capacity[f"occupy_fail_{i}"] in (0, 1) for i in range(3)
    )
    env.sample_capacity(occupy_fail="not_failed")
    env.sample_capacity(occupy="occupy_set_present", occupy_fail="not_failed")

    req = _load_request(0, 0x2000, 51, is_btot=1, occupy_way=0x7, vaddr_alias=1)
    accept = await env.accept(req, timeout_cycles=8)
    assert accept.port == 0
    assert accept.resp_id is None and accept.resp_handled is None
    pipe_capacity = env.observe("capacity_out")
    pipe_failed = any(pipe_capacity[f"occupy_fail_{i}"] == 1 for i in range(3))
    env.sample_capacity(
        occupy="btot_pipe_reg",
        occupy_fail="failed" if pipe_failed else "not_failed",
    )
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, req, 0, expected_opcode=6)
    await env.step(1)
    entry_capacity = env.observe("capacity_out")
    entry_failed = any(entry_capacity[f"occupy_fail_{i}"] == 1 for i in range(3))
    assert entry_failed, (
        "BtoT occupy_way 0x7 in matching set 0x80 should set occupy_fail_0 "
        f"(observed capacity_out={entry_capacity})"
    )
    env.sample_capacity(occupy="btot_entry", occupy_fail="failed")

    await _send_two_beats(env, 0, 0, 0x31, 0x1111, 0x2222)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0x31)

    # Initial install request carries the request's occupy_way unchanged.
    await env.step(1)
    initial = env.observe("main_pipe_req_out")
    assert initial["valid"] == 1
    assert initial["miss_id"] == 0
    assert initial["occupy_way"] == 0x7
    assert initial["miss_fail_cause_evict_btot"] == 0
    assert initial["source"] == SOURCE_LOAD
    assert env.checker.installs == []
    env.sample_store_amo(amo_btot="btot_way")

    # s2 evict_BtoT_way updates the way to next_evict_way and sets the marker.
    await env.send_s2_info(S2Info(miss_id=0, evict_btot_way=1, next_evict_way=0xA))
    await env.step(1)
    updated = env.observe("main_pipe_req_out")
    assert updated["valid"] == 1
    assert updated["occupy_way"] == 0xA
    assert updated["miss_fail_cause_evict_btot"] == 1
    # io_occupy_fail belongs to DCache top; record only, never a pass basis.
    occupation = env.observe("capacity_out")
    recorded_occupy_fail = (
        occupation["occupy_fail_0"],
        occupation["occupy_fail_1"],
        occupation["occupy_fail_2"],
    )
    assert all(value in (0, 1) for value in recorded_occupy_fail)

    # s2 replay re-issues the install, clears the evict marker and keeps the
    # already-updated way.
    await env.send_s2_info(S2Info(miss_id=0, replay_to_mq=1))
    await env.step(1)
    replayed = env.observe("main_pipe_req_out")
    assert replayed["valid"] == 1
    assert replayed["occupy_way"] == 0xA
    assert replayed["miss_fail_cause_evict_btot"] == 0

    await env.set_main_pipe_ready(1)
    install = await env.wait_install(timeout_cycles=8)
    _assert_install_fields(install.snapshot, req, 0, occupy_way=0xA, evict_btot=0)

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Refill and install (G-REFILL-INSTALL)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-REFILL-ASSEMBLY")
async def test_template_refill_assembly(env):
    """Legal stimulus: allocate a legal load/store entry, then L2 on the
    selected channel sends two legal 32B GrantData beats with source=entry id
    (size=6, opcode GrantData, distinguishable data), recorded on grant
    valid&&ready rising edges; after the last beat sample io_main_pipe_req
    valid handshake bits_miss_id/addr/vaddr/cmd/source/word_idx/amo_*/
    pf_source/access/id/occupy_way, and drive MainPipe s2 same miss_id hit to
    sample io_refill_info.

    Independent expected: the two beats assemble in order into a 64B line
    (low 32B from beat0, high 32B from beat1); no early install after the first
    beat; after the last beat exactly one install request with fields matching
    request/entry; s2 same miss_id hit triggers refill_info; w_l2hint path is
    not enabled (bypass neutral).

    Completion: both beats accepted and byte-compared; install and refill_info
    each complete once; no missing beat or extra install.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)

    req = _load_request(1, 0x13000, 11, vaddr_alias=1)
    accept = await env.accept(req, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, req, 0, expected_opcode=6)

    beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    beat1_data = int.from_bytes(bytes(range(0x40, 0x60)), "little")
    sink = 0xB5

    # First beat alone must not install or raise refill_info.
    await env.send_grant(0, _grant_data(0, 0, sink, beat0_data, param=2), timeout_cycles=8)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, sink)
    await env.step(2)
    assert env.checker.installs == []
    assert env.checker.refills == []
    assert env.observe("main_pipe_req_out")["valid"] == 0
    assert env.observe("refill_info_out")["valid"] == 0

    # Second beat completes the 64B line and triggers one install handshake.
    await env.send_grant(0, _grant_data(0, 0, sink, beat1_data, param=2), timeout_cycles=8)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["valid"] == 1
    expected = expected_install_fields(req, miss_id=0)
    for name, value in expected.items():
        assert install.snapshot[name] == value, (name, install.snapshot[name], value)
    assert install.snapshot["miss_fail_cause_evict_btot"] == 0
    assert env.observe("main_pipe_req_out")["valid"] == 0
    recorded_access = install.snapshot["access"]
    assert recorded_access in (0, 1)

    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["valid"] == 1
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill.snapshot["miss_param"] == 2
    assert refill.snapshot["error_denied"] == 0
    assert refill.snapshot["error_corrupt"] == 0
    assert refill.snapshot["refill_latency"] == 0
    expected_line = beat0_data | (beat1_data << 256)
    assert refill.snapshot["store_data"] == expected_line

    await env.step(2)
    assert len(env.checker.installs) == 1
    assert len(env.checker.refills) == 1
    for field in (
        "store_data",
        "store_mask_all_ones",
        "miss_param",
        "error_bits",
        "refill_latency_zero",
    ):
        env.sample_refill_install(
            behaviour="two_beat_assembly", outcome="hit", field=field
        )
    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-REFILL-BACKPRESSURE")
async def test_template_refill_backpressure(env):
    """Legal stimulus: within a legal two-beat grant and install flow apply
    multi-cycle 0 backpressure to io_mem_grant_<ch>_ready and
    io_main_pipe_req_ready then release, interleaving the two backpressure
    phases; sample valid/ready rising edges and field stability.

    Independent expected: grant is consumed only on valid&&ready rising edges;
    main_pipe_req valid holds with stable fields while ready=0 and complete
    installation happens only on the handshake edge; backpressure loses no
    beat and does not install early or duplicate.

    Completion: hold cycles and handshake edges recorded, both beats consumed,
    unique install, no duplicate; transaction settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    # io_main_pipe_req_ready is a real DUT input: hold it at 0 for several
    # cycles while the install request is pending.
    await env.set_main_pipe_ready(0)

    req = _load_request(1, 0x13400, 12, vaddr_alias=2)
    accept = await env.accept(req, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(1 if _channel(0x13400) else 0, timeout_cycles=8)
    _assert_acquire_common(acquire, req, 0, expected_opcode=6)
    channel = _channel(req.addr)

    beat0_data = int.from_bytes(bytes(range(0x20, 0x40)), "little")
    beat1_data = int.from_bytes(bytes(range(0x60, 0x80)), "little")
    sink = 0xB6

    # Note: io_mem_grant_<ch>_ready is a DUT output, so a legal active-source
    # grant cannot be forced ready=0 from the port. Exercise an idle gap
    # between beats and the real main_pipe_req backpressure instead.
    await env.send_grant(channel, _grant_data(channel, 0, sink, beat0_data, param=1), timeout_cycles=8)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (channel, sink)
    await env.step(2)
    assert env.observe("main_pipe_req_out")["valid"] == 0
    assert env.checker.installs == []

    await env.send_grant(channel, _grant_data(channel, 0, sink, beat1_data, param=1), timeout_cycles=8)
    await env.step(2)
    held = env.observe("main_pipe_req_out")
    assert held["valid"] == 1
    assert held["miss_id"] == 0
    assert held["addr"] == req.addr
    assert held["source"] == req.source
    assert env.checker.installs == []
    for _ in range(3):
        await env.step(1)
        snap = env.observe("main_pipe_req_out")
        assert snap["valid"] == 1
        for key in (
            "miss_id",
            "addr",
            "vaddr",
            "cmd",
            "source",
            "word_idx",
            "amo_data",
            "amo_mask",
            "amo_cmp",
            "pf_source",
            "request_id",
            "occupy_way",
        ):
            assert snap[key] == held[key], key
        assert env.checker.installs == []

    await env.set_main_pipe_ready(1)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 0
    _assert_install_fields(install.snapshot, req, 0)
    await env.step(2)
    assert len(env.checker.installs) == 1

    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["store_data"] == (beat0_data | (beat1_data << 256))
    env.sample_refill_install(behaviour="backpressure")

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-REFILL-REPLAY")
async def test_template_refill_replay(env):
    """Legal stimulus: after the install handshake complete, drive legal
    MainPipe timing s2/s3 io_mainpipe_info_replay_to_mq information and record
    io_main_pipe_req reissue valid/handshake edges plus later s2 hit
    refill_info.

    Independent expected: each replay clears pending-install state and
    reissues one install request with fields matching the independently
    updated model; transactions are not lost and accounting is not duplicated;
    later s2 hit can still trigger refill_info.

    Completion: each replay corresponds one-to-one with a reissue, fields are
    consistent, no duplicate install; transaction settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)

    request = _load_request(1, 0x1A000, 41, vaddr_alias=2)
    accept = await env.accept(request, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, request, 0, expected_opcode=6)

    beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    beat1_data = int.from_bytes(bytes(range(0x40, 0x60)), "little")
    expected_line = beat0_data | (beat1_data << 256)
    await _send_two_beats(env, 0, 0, 0xA1, beat0_data, beat1_data, param=2)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0xA1)
    install1 = await env.wait_install(timeout_cycles=8)
    assert install1.snapshot["miss_id"] == 0
    _assert_install_fields(install1.snapshot, request, 0)

    # Replay via s2 hit with replay_to_mq=1: clears pending-install state and
    # reissues one install with identical fields; the same s2 hit is also a
    # valid refill_info cycle.
    await env.send_s2_info(miss_id=0, replay_to_mq=1)
    refill1 = await env.wait_refill_info(timeout_cycles=8)
    assert refill1.s2_miss_id == 0
    assert refill1.snapshot["store_data"] == expected_line
    assert refill1.snapshot["miss_param"] == 2
    install2 = await env.wait_install(timeout_cycles=8)
    assert install2.snapshot["miss_id"] == 0
    _assert_install_fields(install2.snapshot, request, 0)

    # Replay via s3 replay_to_mq=1 (refill_resp=0, pure replay): one more
    # reissue with identical fields and no refill_info event.
    await env.send_s3_info(S3Info(miss_id=0, refill_resp=0, replay_to_mq=1))
    install3 = await env.wait_install(timeout_cycles=8)
    assert install3.snapshot["miss_id"] == 0
    _assert_install_fields(install3.snapshot, request, 0)
    assert len(env.checker.installs) == 3

    # Later plain s2 hit still triggers refill_info.
    await env.send_s2_info(miss_id=0)
    refill2 = await env.wait_refill_info(timeout_cycles=8)
    assert refill2.s2_miss_id == 0
    assert refill2.snapshot["store_data"] == expected_line
    assert refill2.snapshot["miss_param"] == 2
    assert refill2.snapshot["store_mask"] == STORE_MASK_ALL
    env.sample_refill_install(behaviour="replay")

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 3
    assert summary["finishes"] == 1
    assert summary["refills"] == 2
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Refill info and errors (G-REFILL-INFO / G-REFILL-ERROR-FINISH)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-REFILL-INFO-NEGATIVE")
async def test_template_refill_info_negative(env):
    """Legal stimulus: under three negative controls (entry not at final beat,
    s2_valid=0, s2_miss_id unequal to a valid entry or pointing to an idle id)
    sample same-cycle io_refill_info_valid and fields; add an entry-not-yet-
    valid control.

    Independent expected: whenever any negative condition holds
    io_refill_info_valid=0 and no fake data is output; only a positive hit
    cycle is valid.

    Completion: all three negative controls confirm valid=0, paired with a
    positive sample, and transactions settle.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 1)
    await env.set_main_pipe_ready(1)

    request = _load_request(1, 0x1A400, 42)
    accept = await env.accept(request, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, request, 0, expected_opcode=6)

    # Negative 1a: entry valid but not at final beat (no grant yet).
    await env.send_s2_info(miss_id=0)
    await env.step(1)
    assert env.checker.refills == []
    assert env.observe("refill_info_out")["valid"] == 0
    env.sample_refill_install(outcome="not_last_beat")

    # Negative 1b: s2_miss_id points to an idle/invalid entry id.
    await env.send_s2_info(miss_id=5)
    await env.step(1)
    assert env.checker.refills == []
    assert env.observe("refill_info_out")["valid"] == 0
    env.sample_refill_install(outcome="invalid_entry")

    # Negative 1c: entry still not at final beat after only beat0.
    beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    beat1_data = int.from_bytes(bytes(range(0x40, 0x60)), "little")
    await env.send_grant(0, _grant_data(0, 0, 0xA2, beat0_data, param=1), timeout_cycles=8)
    await env.step(1)
    await env.send_s2_info(miss_id=0)
    await env.step(1)
    assert env.checker.refills == []
    assert env.observe("refill_info_out")["valid"] == 0
    env.sample_refill_install(outcome="not_last_beat")

    # Complete the final beat; without an s2 hit (s2_valid=0) refill_info must
    # stay 0.
    await env.send_grant(0, _grant_data(0, 0, 0xA2, beat1_data, param=1), timeout_cycles=8)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, 0xA2)
    install = await env.wait_install(timeout_cycles=8)
    assert install.snapshot["miss_id"] == 0
    await env.step(2)
    assert env.checker.refills == []
    assert env.observe("refill_info_out")["valid"] == 0
    env.sample_refill_install(outcome="s2_miss")

    # Positive control: matching s2 hit on the final-beat entry.
    await env.send_s2_info(miss_id=0)
    refill = await env.wait_refill_info(timeout_cycles=8)
    assert refill.s2_miss_id == 0
    assert refill.snapshot["valid"] == 1
    assert refill.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill.snapshot["store_data"] == beat0_data | (beat1_data << 256)
    assert refill.snapshot["miss_param"] == 1
    assert refill.snapshot["error_denied"] == 0
    assert refill.snapshot["error_corrupt"] == 0
    assert refill.snapshot["refill_latency"] == 0
    assert len(env.checker.refills) == 1
    env.sample_refill_install(outcome="hit")

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["installs"] == 1
    assert summary["finishes"] == 1
    assert summary["refills"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-REFILL-ERR-DENIED")
async def test_template_refill_err_denied(env):
    """Legal stimulus: on one of the two legal GrantData beats inject
    tl_denied=1 (corrupt=0) for paired channel-0 and channel-1 entries;
    record at the grant handshake, drive s2 hit to sample io_refill_info
    error_tl_denied/error_tl_corrupt, and observe Finish plus the subsequent
    release-prerequisite flow.

    Independent expected: error_tl_denied=1 accumulates into refill_info and
    error_tl_corrupt=0; the error does not block Finish response or normal
    flow completion; no extra side effects.

    Completion: error bits match the independent OR model, Finish and
    subsequent flow complete on both channels, transactions settled.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    beat1_data = int.from_bytes(bytes(range(0x40, 0x60)), "little")

    async def run_denied(port, addr, request_id, miss_id, channel, sink, param):
        request = _load_request(port, addr, request_id)
        accept = await env.accept(request, timeout_cycles=8)
        if port == 0:
            assert accept.resp_id is None and accept.resp_handled is None
        else:
            assert (accept.resp_id, accept.resp_handled) == (miss_id, 1)
        acquire = await env.response(channel, timeout_cycles=8)
        _assert_acquire_common(acquire, request, miss_id, expected_opcode=6)
        await env.send_grant(
            channel,
            _grant_data(channel, miss_id, sink, beat0_data, param=param, denied=1),
            timeout_cycles=8,
        )
        await env.send_grant(
            channel,
            _grant_data(channel, miss_id, sink, beat1_data, param=param),
            timeout_cycles=8,
        )
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
        install = await env.wait_install(timeout_cycles=8)
        assert install.snapshot["miss_id"] == miss_id
        _assert_install_fields(install.snapshot, request, miss_id)
        await env.send_s2_info(miss_id=miss_id)
        refill = await env.wait_refill_info(timeout_cycles=8)
        assert refill.s2_miss_id == miss_id
        assert refill.snapshot["error_denied"] == 1
        assert refill.snapshot["error_corrupt"] == 0
        assert refill.snapshot["store_mask"] == STORE_MASK_ALL
        assert refill.snapshot["store_data"] == beat0_data | (beat1_data << 256)
        assert refill.snapshot["miss_param"] == param
        env.sample_refill_error_finish(
            error="denied",
            finish_outcome="sink_same_channel",
            finish_channel=f"channel{channel}",
        )

    await run_denied(1, 0x1A800, 43, 0, 0, 0xA3, 2)
    await run_denied(2, 0x1A840, 46, 1, 1, 0xA7, 3)
    await _release_entry(env, 0)
    await _release_entry(env, 1)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["installs"] == 2
    assert summary["finishes"] == 2
    assert summary["refills"] == 2
    assert summary["grants"] == 4
    assert summary["pending"] == {}


@pytest.mark.scenario("S-REFILL-ERR-CORRUPT")
async def test_template_refill_err_corrupt(env):
    """Legal stimulus: inject tl_corrupt=1 (denied=0) on a two-beat GrantData
    for paired channel-0 and channel-1 entries; sample refill_info error bits
    and the subsequent Finish flow.

    Independent expected: error_tl_corrupt=1 accumulates and denied=0; the
    error does not block Finish or later flow completion.

    Completion: error bits match the OR model, Finish flow completes on both
    channels with no extra side effects.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    beat1_data = int.from_bytes(bytes(range(0x40, 0x60)), "little")

    async def run_corrupt(port, addr, request_id, miss_id, channel, sink, param):
        request = _load_request(port, addr, request_id)
        accept = await env.accept(request, timeout_cycles=8)
        if port == 0:
            assert accept.resp_id is None and accept.resp_handled is None
        else:
            assert (accept.resp_id, accept.resp_handled) == (miss_id, 1)
        acquire = await env.response(channel, timeout_cycles=8)
        _assert_acquire_common(acquire, request, miss_id, expected_opcode=6)
        await env.send_grant(
            channel,
            _grant_data(channel, miss_id, sink, beat0_data, param=param),
            timeout_cycles=8,
        )
        await env.send_grant(
            channel,
            _grant_data(channel, miss_id, sink, beat1_data, param=param, corrupt=1),
            timeout_cycles=8,
        )
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
        install = await env.wait_install(timeout_cycles=8)
        assert install.snapshot["miss_id"] == miss_id
        _assert_install_fields(install.snapshot, request, miss_id)
        await env.send_s2_info(miss_id=miss_id)
        refill = await env.wait_refill_info(timeout_cycles=8)
        assert refill.s2_miss_id == miss_id
        assert refill.snapshot["error_denied"] == 0
        assert refill.snapshot["error_corrupt"] == 1
        assert refill.snapshot["store_mask"] == STORE_MASK_ALL
        assert refill.snapshot["store_data"] == beat0_data | (beat1_data << 256)
        assert refill.snapshot["miss_param"] == param
        env.sample_refill_error_finish(
            error="corrupt",
            finish_outcome="sink_same_channel",
            finish_channel=f"channel{channel}",
        )

    await run_corrupt(1, 0x1AC00, 44, 0, 0, 0xA4, 1)
    await run_corrupt(2, 0x1AC40, 47, 1, 1, 0xA8, 2)
    await _release_entry(env, 0)
    await _release_entry(env, 1)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["installs"] == 2
    assert summary["finishes"] == 2
    assert summary["refills"] == 2
    assert summary["grants"] == 4
    assert summary["pending"] == {}


@pytest.mark.scenario("S-REFILL-ERR-NODATA-GRANT")
async def test_template_refill_err_nodata_grant(env):
    """Legal stimulus: return a legal no-data Grant/permission response per
    protocol opcode to paired channel-0 and channel-1 entries, record the
    grant handshake and entry beat state; check whether protocol sets the
    final beat and triggers the install/refill_info flow; pair with a
    two-beat GrantData control.

    Independent expected: a no-data Grant does not set data bytes and sets the
    final beat per protocol; error bits accumulate from input; install/
    refill_info flow follows the independent protocol model; no fake data is
    written into the independent line model.

    Completion: no-data final-beat and subsequent flow recorded on both
    channels, checked against the no-fake-data rule and settled.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    store_line = int.from_bytes(
        bytes((0x30 + i) & 0xFF for i in range(64)), "little"
    )
    store_req = _store_request(
        0x1B000,
        44,
        full_overwrite=1,
        store_mask=STORE_MASK_ALL,
        store_data=store_line,
    )
    control_req = _load_request(1, 0x1B040, 45)
    nodata_ch1_req = _load_request(3, 0x1B0C0, 46)
    accept_store = await env.accept(store_req, timeout_cycles=8)
    assert accept_store.port == 0
    assert accept_store.resp_id is None and accept_store.resp_handled is None
    accept_control = await env.accept(control_req, timeout_cycles=8)
    assert (accept_control.resp_id, accept_control.resp_handled) == (1, 1)
    accept_nodata_ch1 = await env.accept(nodata_ch1_req, timeout_cycles=8)
    assert (accept_nodata_ch1.resp_id, accept_nodata_ch1.resp_handled) == (2, 1)
    acquire_store = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire_store, store_req, 0, expected_opcode=7)
    ch1_events = {}
    for _ in range(2):
        event = await env.wait_acquire(1, timeout_cycles=8)
        ch1_events[event.address] = event
    assert set(ch1_events) == {control_req.addr, nodata_ch1_req.addr}
    _assert_acquire_common(ch1_events[control_req.addr], control_req, 1, expected_opcode=6)
    _assert_acquire_common(
        ch1_events[nodata_ch1_req.addr], nodata_ch1_req, 2, expected_opcode=6
    )

    # Legal no-data Grant (opcode=4) for a full-overwrite store entry on
    # channel 0; denied accumulates and no data bytes are written into the
    # line model.
    no_data_grant = GrantBeat(
        channel=0,
        opcode=GRANT_OPCODE,
        param=2,
        size=6,
        source=0,
        sink=0xA5,
        denied=1,
        data=0,
        corrupt=0,
    )
    await env.send_grant(0, no_data_grant, timeout_cycles=8)
    finish_store = await env.wait_finish(timeout_cycles=8)
    assert (finish_store.channel, finish_store.sink) == (0, 0xA5)
    install_store = await env.wait_install(timeout_cycles=8)
    assert install_store.snapshot["miss_id"] == 0
    _assert_install_fields(install_store.snapshot, store_req, 0)
    await env.send_s2_info(miss_id=0)
    refill_store = await env.wait_refill_info(timeout_cycles=8)
    assert refill_store.s2_miss_id == 0
    assert refill_store.snapshot["error_denied"] == 1
    assert refill_store.snapshot["error_corrupt"] == 0
    assert refill_store.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill_store.snapshot["store_data"] == store_line
    assert refill_store.snapshot["miss_param"] == 2
    env.sample_refill_error_finish(
        error="nodata_grant",
        finish_outcome="sink_same_channel",
        finish_channel="channel0",
    )

    # Paired channel-1 no-data Grant on a load entry.
    no_data_grant_ch1 = GrantBeat(
        channel=1,
        opcode=GRANT_OPCODE,
        param=1,
        size=6,
        source=2,
        sink=0xA7,
        denied=0,
        data=0,
        corrupt=0,
    )
    await env.send_grant(1, no_data_grant_ch1, timeout_cycles=8)
    finish_nodata_ch1 = await env.wait_finish(timeout_cycles=8)
    assert (finish_nodata_ch1.channel, finish_nodata_ch1.sink) == (1, 0xA7)
    install_nodata_ch1 = await env.wait_install(timeout_cycles=8)
    assert install_nodata_ch1.snapshot["miss_id"] == 2
    _assert_install_fields(install_nodata_ch1.snapshot, nodata_ch1_req, 2)
    await env.send_s2_info(miss_id=2)
    refill_nodata_ch1 = await env.wait_refill_info(timeout_cycles=8)
    assert refill_nodata_ch1.s2_miss_id == 2
    assert refill_nodata_ch1.snapshot["error_denied"] == 0
    assert refill_nodata_ch1.snapshot["error_corrupt"] == 0
    assert refill_nodata_ch1.snapshot["store_mask"] == STORE_MASK_ALL
    assert refill_nodata_ch1.snapshot["miss_param"] == 1
    env.sample_refill_error_finish(
        error="nodata_grant",
        finish_outcome="sink_same_channel",
        finish_channel="channel1",
    )

    # Two-beat GrantData control on the separate channel-1 load entry.
    beat0_data = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    beat1_data = int.from_bytes(bytes(range(0x40, 0x60)), "little")
    await _send_two_beats(env, 1, 1, 0xA6, beat0_data, beat1_data, param=1)
    finish_control = await env.wait_finish(timeout_cycles=8)
    assert (finish_control.channel, finish_control.sink) == (1, 0xA6)
    install_control = await env.wait_install(timeout_cycles=8)
    assert install_control.snapshot["miss_id"] == 1
    _assert_install_fields(install_control.snapshot, control_req, 1)
    await env.send_s2_info(miss_id=1)
    refill_control = await env.wait_refill_info(timeout_cycles=8)
    assert refill_control.s2_miss_id == 1
    assert refill_control.snapshot["store_data"] == beat0_data | (beat1_data << 256)
    assert refill_control.snapshot["error_denied"] == 0
    assert refill_control.snapshot["error_corrupt"] == 0
    await _release_entry(env, 0)
    await _release_entry(env, 1)
    await _release_entry(env, 2)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3
    assert summary["acquires"] == 3
    assert summary["installs"] == 3
    assert summary["finishes"] == 3
    assert summary["refills"] == 3
    assert summary["grants"] == 4
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Finish (G-REFILL-ERROR-FINISH)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-FINISH-BACKPRESSURE")
async def test_template_finish_backpressure(env):
    """Legal stimulus: after a grant is accepted hold io_mem_finish_<ch>_ready
    at 0 for several cycles then raise to 1, continuing observation; record
    valid/bits_sink stability.

    Independent expected: Finish valid stays asserted and bits_sink/channel
    remain stable while ready=0; exactly one handshake occurs on a
    valid&&ready rising edge; valid does not re-assert after the handshake.

    Completion: hold cycles and unique handshake edge recorded, no duplicate
    Finish.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_finish_ready(0, 0)
    await env.set_finish_ready(1, 0)

    request = _load_request(1, 0x7100, 52)
    accept = await env.accept(request, timeout_cycles=8)
    assert (accept.resp_id, accept.resp_handled) == (0, 1)
    acquire = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire, request, 0, expected_opcode=6)

    sink = 0x2A5
    await env.send_grant(0, _grant_data(0, 0, sink, 0x1234), timeout_cycles=8)
    await env.step(1)
    held = env.observe("finish_out_0")
    assert held["valid"] == 1
    assert held["sink"] == sink
    assert env.observe("finish_out_1")["valid"] == 0
    for _ in range(3):
        await env.step(1)
        snap = env.observe("finish_out_0")
        assert snap["valid"] == 1
        assert snap["sink"] == sink
    assert env.checker.finishes == []

    await env.set_finish_ready(0, 1)
    finish = await env.wait_finish(timeout_cycles=8)
    assert (finish.channel, finish.sink) == (0, sink)
    await env.step(2)
    assert env.observe("finish_out_0")["valid"] == 0
    assert len(env.checker.finishes) == 1
    env.sample_refill_error_finish(
        finish_outcome="backpressure", finish_channel="channel0"
    )

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 1
    assert summary["acquires"] == 1
    assert summary["finishes"] == 1
    assert summary["pending"] == {}


@pytest.mark.scenario("S-FINISH-ONCE")
async def test_template_finish_once(env):
    """Legal stimulus: after one Finish handshake keep the entry unreleased and
    run several cycles while generating another entry's grant/finish control;
    continuously monitor finish_valid on each channel.

    Independent expected: an entry that already sent Finish does not send a
    second Finish; other entries' sink and count are independently correct;
    no extra Finish handshakes occur.

    Completion: per-entry Finish count equals 1 and transactions are settled
    by identity.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)

    req_a = _load_request(1, 0x8000, 53)
    req_b = _load_request(2, 0x8040, 54)
    accept_a = await env.accept(req_a, timeout_cycles=8)
    assert (accept_a.resp_id, accept_a.resp_handled) == (0, 1)
    acq_a = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_a, req_a, 0, expected_opcode=6)

    sink_a = 0x111
    await env.send_grant(0, _grant_data(0, 0, sink_a, 0xAA), timeout_cycles=8)
    finish_a = await env.wait_finish(timeout_cycles=8)
    assert (finish_a.channel, finish_a.sink) == (0, sink_a)

    # Entry A stays unreleased while entry B is allocated, granted and finished.
    accept_b = await env.accept(req_b, timeout_cycles=8)
    assert (accept_b.resp_id, accept_b.resp_handled) == (1, 1)
    acq_b = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acq_b, req_b, 1, expected_opcode=6)
    sink_b = 0x222
    await env.send_grant(1, _grant_data(1, 1, sink_b, 0xBB), timeout_cycles=8)
    finish_b = await env.wait_finish(timeout_cycles=8)
    assert (finish_b.channel, finish_b.sink) == (1, sink_b)
    assert len(env.checker.finishes) == 2

    for _ in range(5):
        await env.step(1)
        assert env.observe("finish_out_0")["valid"] == 0
        assert env.observe("finish_out_1")["valid"] == 0
    assert len(env.checker.finishes) == 2

    env.sample_refill_error_finish(
        finish_outcome="single_finish", finish_channel="channel0"
    )
    await _release_entry(env, 0)
    await _release_entry(env, 1)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["finishes"] == 2
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Release / reuse (G-RELEASE-REUSE)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-REUSE-CONSENSUS-RELEASE")
async def test_template_reuse_consensus_release(env):
    """Legal stimulus: release one entry using the documented/RTL-consensus
    full confirmation sequence (Finish handshake complete plus MainPipe
    ack_miss_queue/refill_resp aligned to the same miss_id, all three
    present, legal MainPipe timing), then immediately submit a nonconflicting
    new legal miss in the same session; observe new Acquire source,
    io_main_pipe_req miss_id and whether old outputs remain.

    Independent expected: after consensus release the slot is immediately
    reallocatable and the new transaction gets the lowest-free correct id; old
    Acquire/Finish/refill_info do not repeat; no slot leak; no conclusion is
    drawn on minimal release-condition differences (MQ-RELEASE open).

    Completion: new id, Acquire/install/refill attribution and absence of old
    residue checked; new transaction settled; shared release-precondition
    assumption recorded.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    old = _load_request(1, 0x17000, 51, vaddr_alias=0)
    accept_old = await env.accept(old, timeout_cycles=8)
    assert (accept_old.resp_id, accept_old.resp_handled) == (0, 1)
    acq_old = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acq_old, old, 0, expected_opcode=6)
    old_beat0 = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    old_beat1 = int.from_bytes(bytes(range(0x40, 0x60)), "little")
    await _send_two_beats(env, 0, 0, 0x71, old_beat0, old_beat1)
    finish_old = await env.wait_finish(timeout_cycles=8)
    assert (finish_old.channel, finish_old.sink) == (0, 0x71)
    install_old = await env.wait_install(timeout_cycles=8)
    assert install_old.snapshot["miss_id"] == 0
    _assert_install_fields(install_old.snapshot, old, 0)
    await env.send_s2_info(miss_id=0)
    refill_old = await env.wait_refill_info(timeout_cycles=8)
    assert refill_old.s2_miss_id == 0
    assert refill_old.snapshot["store_data"] == old_beat0 | (old_beat1 << 256)
    env.sample_release_reuse(state="in_flight")

    # Consensus release: Finish handshake already done; now s3 refill_resp and
    # MainPipe ack_miss_queue both aligned to miss_id 0.
    await _release_entry(env, 0)
    env.checker.note_release(0)
    env.sample_release_reuse(reuse="consensus_release", state="released")
    baseline = (
        len(env.checker.acquires),
        len(env.checker.installs),
        len(env.checker.finishes),
        len(env.checker.refills),
    )
    await env.step(4)
    assert (
        len(env.checker.acquires),
        len(env.checker.installs),
        len(env.checker.finishes),
        len(env.checker.refills),
    ) == baseline
    assert env.observe("main_pipe_req_out")["valid"] == 0
    assert env.observe("finish_out_0")["valid"] == 0
    assert env.observe("refill_info_out")["valid"] == 0

    # Immediately reallocate: lowest-free slot id 0 is reused for the new miss.
    new = _load_request(2, 0x17040, 52, vaddr_alias=0)
    accept_new = await env.accept(new, timeout_cycles=8)
    assert (accept_new.resp_id, accept_new.resp_handled) == (0, 1)
    env.sample_alloc(mode="after_free", slot="slot0", accept="accepted")
    acq_new = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acq_new, new, 0, expected_opcode=6)
    new_beat0 = int.from_bytes(bytes(range(0x10, 0x30)), "little")
    new_beat1 = int.from_bytes(bytes(range(0x70, 0x90)), "little")
    await _send_two_beats(env, 1, 0, 0x72, new_beat0, new_beat1)
    finish_new = await env.wait_finish(timeout_cycles=8)
    assert (finish_new.channel, finish_new.sink) == (1, 0x72)
    install_new = await env.wait_install(timeout_cycles=8)
    assert install_new.snapshot["miss_id"] == 0
    _assert_install_fields(install_new.snapshot, new, 0)
    await env.send_s2_info(miss_id=0)
    refill_new = await env.wait_refill_info(timeout_cycles=8)
    assert refill_new.s2_miss_id == 0
    assert refill_new.snapshot["store_data"] == new_beat0 | (new_beat1 << 256)

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["installs"] == 2
    assert summary["finishes"] == 2
    assert summary["refills"] == 2
    assert summary["pending"] == {}


@pytest.mark.scenario("S-REUSE-ALL-FREE-ID0")
async def test_template_reuse_all_free_id0(env):
    """Legal stimulus: after multiple entries are all released to empty via
    the consensus confirmation sequence, submit the next single legal miss;
    observe Acquire source, install miss_id and io_full (auxiliary only).

    Independent expected: after the queue is fully empty the first new
    allocation id=0 (lowest-bit priority); each transaction has one Acquire/
    install; no old transaction outputs remain; io_full contract is open so
    only auxiliary recording, never an oracle.

    Completion: new id=0 confirmed, no old residue, occupancy count zero
    before allocation, transaction settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    requests = [
        _load_request(1, 0x18000, 21, vaddr_alias=0),
        _load_request(2, 0x18040, 22, vaddr_alias=1),
        _load_request(3, 0x18080, 23, vaddr_alias=2),
    ]
    for expected_id, request in enumerate(requests):
        accept = await env.accept(request, timeout_cycles=8)
        assert (accept.resp_id, accept.resp_handled) == (expected_id, 1)
    for expected_id, request in enumerate(requests):
        channel = _channel(request.addr)
        acquire = await env.response(channel, timeout_cycles=8)
        _assert_acquire_common(acquire, request, expected_id, expected_opcode=6)
    for expected_id, request in enumerate(requests):
        channel = _channel(request.addr)
        sink = 0x81 + expected_id
        beat0 = int.from_bytes(bytes([0x10 + expected_id] * 32), "little")
        beat1 = int.from_bytes(bytes([0x80 + expected_id] * 32), "little")
        await _send_two_beats(env, channel, expected_id, sink, beat0, beat1)
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
        install = await env.wait_install(timeout_cycles=8)
        assert install.snapshot["miss_id"] == expected_id
        _assert_install_fields(install.snapshot, request, expected_id)
        await env.send_s2_info(miss_id=expected_id)
        refill = await env.wait_refill_info(timeout_cycles=8)
        assert refill.s2_miss_id == expected_id
        assert refill.snapshot["store_data"] == beat0 | (beat1 << 256)
    for expected_id in range(3):
        await _release_entry(env, expected_id)
        env.checker.note_release(expected_id)
    await env.step(4)
    assert env.observe("main_pipe_req_out")["valid"] == 0
    assert env.observe("finish_out_0")["valid"] == 0
    assert env.observe("finish_out_1")["valid"] == 0
    assert env.observe("refill_info_out")["valid"] == 0
    # io_full contract is open: record auxiliary value only, never an oracle.
    full_aux = env.observe("capacity_out")["full"]
    assert full_aux in (0, 1)
    env.sample_release_reuse(reuse="all_free_id0", state="released")

    new = _load_request(1, 0x180C0, 24, vaddr_alias=0)
    accept_new = await env.accept(new, timeout_cycles=8)
    assert (accept_new.resp_id, accept_new.resp_handled) == (0, 1)
    new_channel = _channel(new.addr)
    acq_new = await env.response(new_channel, timeout_cycles=8)
    _assert_acquire_common(acq_new, new, 0, expected_opcode=6)
    new_beat0 = int.from_bytes(bytes(range(0x20, 0x40)), "little")
    new_beat1 = int.from_bytes(bytes(range(0xA0, 0xC0)), "little")
    await _send_two_beats(env, new_channel, 0, 0x85, new_beat0, new_beat1)
    finish_new = await env.wait_finish(timeout_cycles=8)
    assert (finish_new.channel, finish_new.sink) == (new_channel, 0x85)
    install_new = await env.wait_install(timeout_cycles=8)
    assert install_new.snapshot["miss_id"] == 0
    _assert_install_fields(install_new.snapshot, new, 0)
    await env.send_s2_info(miss_id=0)
    refill_new = await env.wait_refill_info(timeout_cycles=8)
    assert refill_new.s2_miss_id == 0
    assert refill_new.snapshot["store_data"] == new_beat0 | (new_beat1 << 256)

    await _release_entry(env, 0)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 4
    assert summary["acquires"] == 4
    assert summary["installs"] == 4
    assert summary["finishes"] == 4
    assert summary["refills"] == 4
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# CMO (G-CMO)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-CMO-OPCODES")
async def test_template_cmo_opcodes(env):
    """Legal stimulus: with CMOUnit idle send io_cmo_req_valid=1 and
    opcode=0/1/2 with a legal address; sample io_cmo_req_ready at accept, then
    at the A-channel handshake sample io_mem_acquire_<ch>_valid/opcode/size/
    source/address; return CBOAck via io_mem_grant with legal denied/corrupt
    controls and sample resp on io_cmo_resp_ready handshake.

    Independent expected: io_cmo_req_ready=1 when idle; after accept one
    transaction is serial; A-channel opcode 12/13/14 maps 0/1/2, size=6,
    source=17, address=request address[47:0]; after CBOAck,
    io_cmo_resp_valid returns denied/corrupt, resp handshake returns to idle;
    io_cmo_req_ready=0 during the transaction.

    Completion: each opcode completes accept->A handshake->CBOAck->resp->idle
    with per-field comparison; no second CMO in flight.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
    await env.set_cmo_resp_ready(1)
    assert env.observe("cmo_req_out")["ready"] == 1

    # Every opcode on both channels covers the opcode x channel cross.
    for opcode in (CMO_OPCODE_CLEAN, CMO_OPCODE_FLUSH, CMO_OPCODE_INVAL):
        for address in (0x3000, 0x3040):
            await _start_cmo(env, opcode, address)
            # Non-idle: ready drops to 0 while the single CMO is in flight.
            assert env.observe("cmo_req_out")["ready"] == 0
            channel = _channel(address)
            a_event = await env.wait_acquire(channel, timeout_cycles=8)
            _assert_cmo_a(a_event, address, opcode)
            assert env.observe("cmo_resp_out")["valid"] == 0
            await env.send_grant(channel, _cbo_ack(channel), timeout_cycles=8)
            resp = await env.wait_cmo_resp(timeout_cycles=8)
            assert resp["valid"] == 1
            assert resp["ready"] == 1
            assert resp["denied"] == 0
            assert resp["corrupt"] == 0
            env.sample_cmo(
                opcode=_cmo_opcode_name(opcode),
                channel=channel,
                ack="none",
            )
            await _await_cmo_idle(env)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 6
    assert summary["grants"] == 6
    assert summary["installs"] == 0
    assert summary["finishes"] == 0
    assert summary["pending"] == {}


@pytest.mark.scenario("S-CMO-CHANNEL-PAIR")
async def test_template_cmo_channel_pair(env):
    """Legal stimulus: paired opcode=0 CMO requests with address[6]=0 and
    address[6]=1; sample io_mem_acquire_<0/1>_valid/address/source at the
    A-channel handshake.

    Independent expected: the address[6]=0 CMO A request appears only on
    channel 0 and the address[6]=1 one only on channel 1; source=17 and
    address[47:0] match the request; no leakage to the other channel.

    Completion: each CMO channel attribution is checked and the full response
    flow completes.
    """
    await env.reset()
    await env.set_cmo_resp_ready(1)
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 0)

    for address in (0x4000, 0x4040):
        expected_channel = _channel(address)
        other_channel = 1 - expected_channel
        await _start_cmo(env, CMO_OPCODE_CLEAN, address)
        assert env.observe("cmo_req_out")["ready"] == 0
        await env.step(1)
        selected = env.observe(f"acquire_out_{expected_channel}")
        leaked = env.observe(f"acquire_out_{other_channel}")
        assert selected["valid"] == 1
        assert selected["opcode"] == 12
        assert selected["size"] == 6
        assert selected["source"] == CMO_SOURCE
        assert selected["address"] == address & ADDR48_MASK
        assert leaked["valid"] == 0

        await env.set_acquire_ready(expected_channel, 1)
        a_event = await env.wait_acquire(expected_channel, timeout_cycles=8)
        _assert_cmo_a(a_event, address, CMO_OPCODE_CLEAN)
        await env.set_acquire_ready(expected_channel, 0)

        await env.send_grant(expected_channel, _cbo_ack(expected_channel), timeout_cycles=8)
        resp = await env.wait_cmo_resp(timeout_cycles=8)
        assert resp["valid"] == 1
        assert (resp["denied"], resp["corrupt"]) == (0, 0)
        await _await_cmo_idle(env)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 2
    assert summary["grants"] == 2
    assert summary["installs"] == 0
    assert summary["finishes"] == 0
    assert summary["pending"] == {}


@pytest.mark.scenario("S-CMO-ACK-ERROR")
async def test_template_cmo_ack_error(env):
    """Legal stimulus: after the CMO A handshake return CBOAck opcode via
    io_mem_grant with different denied/corrupt combinations (00/10/01/11);
    sample io_cmo_resp_valid&&ready bits_denied/bits_corrupt.

    Independent expected: io_cmo_resp bits_denied/bits_corrupt pass through
    from the CBOAck input; after the error response the resp handshake
    completes, the unit returns to idle and can accept the next CMO; no extra
    side effects.

    Completion: every combination compared, each CMO completes the full flow
    and can proceed to the next one.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
    await env.set_cmo_resp_ready(0)

    combos = [(0, 0), (1, 0), (0, 1), (1, 1)]
    addresses = [0x5000, 0x5040, 0x5080, 0x50C0]
    for index, ((denied, corrupt), address) in enumerate(zip(combos, addresses)):
        channel = _channel(address)
        opcode = CMO_OPCODE_INVAL if index % 2 else CMO_OPCODE_FLUSH
        await _start_cmo(env, opcode, address)
        a_event = await env.wait_acquire(channel, timeout_cycles=8)
        _assert_cmo_a(a_event, address, opcode)
        await env.send_grant(
            channel,
            _cbo_ack(channel, denied=denied, corrupt=corrupt, sink=0x3FD - index),
            timeout_cycles=8,
        )
        await env.step(1)
        held = env.observe("cmo_resp_out")
        assert held["valid"] == 1
        assert held["denied"] == denied
        assert held["corrupt"] == corrupt

        await env.set_cmo_resp_ready(1)
        resp = await env.wait_cmo_resp(timeout_cycles=8)
        assert resp["valid"] == 1
        assert resp["ready"] == 1
        assert resp["denied"] == denied
        assert resp["corrupt"] == corrupt
        ack_name = (
            "none"
            if (denied, corrupt) == (0, 0)
            else "both"
            if (denied, corrupt) == (1, 1)
            else "denied"
            if denied
            else "corrupt"
        )
        env.sample_cmo(
            opcode=_cmo_opcode_name(opcode),
            channel=channel,
            ack=ack_name,
        )
        env.sample_cmo(
            opcode=_cmo_opcode_name(opcode),
            channel=channel,
            ack=ack_name,
            backpressure="resp_bp",
        )
        await env.set_cmo_resp_ready(0)
        await _await_cmo_idle(env)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 4
    assert summary["grants"] == 4
    assert summary["installs"] == 0
    assert summary["finishes"] == 0
    assert summary["pending"] == {}


@pytest.mark.scenario("S-CMO-BACKPRESSURE")
async def test_template_cmo_backpressure(env):
    """Legal stimulus: after a CMO request is accepted apply multi-cycle
    backpressure on the A-channel ready, then on io_cmo_resp_ready; while
    non-idle keep driving the next CMO req_valid high and observe ready; sample
    valid hold and field stability.

    Independent expected: io_cmo_req_ready=0 while non-idle so the next CMO is
    not accepted; A-channel valid holds with stable opcode/size/source/address
    while ready=0; io_cmo_resp_valid holds with stable denied/corrupt while
    resp_ready=0; each backpressure release produces exactly one handshake.

    Completion: hold cycles and unique handshake edges recorded, single
    transaction serial confirmed without overwrite or duplicate, transaction
    settled.
    """
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 0)
    await env.set_cmo_resp_ready(0)

    first_address = 0x6000
    await _start_cmo(env, CMO_OPCODE_FLUSH, first_address)
    assert env.observe("cmo_req_out")["ready"] == 0
    await env.step(1)

    snap0 = env.observe("acquire_out_0")
    assert snap0["valid"] == 1
    assert snap0["opcode"] == 13
    assert snap0["size"] == 6
    assert snap0["source"] == CMO_SOURCE
    assert snap0["address"] == first_address & ADDR48_MASK
    assert env.observe("acquire_out_1")["valid"] == 0
    await env.step(2)
    snap1 = env.observe("acquire_out_0")
    for key in ("valid", "opcode", "size", "source", "address", "param"):
        assert snap1[key] == snap0[key], key
    assert env.checker.acquires == []
    env.sample_cmo(
        opcode="flush", channel=0, ack="not_applicable", backpressure="a_channel_bp"
    )

    # While non-idle, a second CMO valid cannot be accepted.
    second_request = CmoRequest(opcode=CMO_OPCODE_CLEAN, address=0x6040)
    rejected = await env.send_cmo_request(
        second_request, timeout_cycles=3, require_accept=False
    )
    assert rejected is None
    assert env.observe("cmo_req_out")["ready"] == 0
    env.sample_cmo(
        opcode="clean", channel=1, ack="not_applicable", backpressure="serial_reject"
    )

    await env.set_acquire_ready(0, 1)
    a_event = await env.wait_acquire(0, timeout_cycles=8)
    _assert_cmo_a(a_event, first_address, CMO_OPCODE_FLUSH)
    await env.set_acquire_ready(0, 0)
    await env.step(1)
    assert env.observe("acquire_out_0")["valid"] == 0

    await env.send_grant(0, _cbo_ack(0, denied=1, corrupt=0, sink=0x3FB), timeout_cycles=8)
    await env.step(1)
    held = env.observe("cmo_resp_out")
    assert held["valid"] == 1
    assert held["denied"] == 1
    assert held["corrupt"] == 0
    await env.step(2)
    held2 = env.observe("cmo_resp_out")
    assert held2["valid"] == 1
    assert held2["denied"] == 1
    assert held2["corrupt"] == 0
    env.sample_cmo(
        opcode="flush", channel=0, ack="denied", backpressure="resp_bp"
    )

    await env.set_cmo_resp_ready(1)
    resp = await env.wait_cmo_resp(timeout_cycles=8)
    assert resp["valid"] == 1
    assert (resp["denied"], resp["corrupt"]) == (1, 0)
    await env.set_cmo_resp_ready(0)
    await _await_cmo_idle(env)
    await env.step(1)
    assert env.observe("cmo_resp_out")["valid"] == 0

    # The rejected request is now accepted and completes normally.
    await env.set_acquire_ready(1, 1)
    await env.set_cmo_resp_ready(1)
    await env.send_cmo_request(second_request, timeout_cycles=8)
    a_event2 = await env.wait_acquire(1, timeout_cycles=8)
    _assert_cmo_a(a_event2, second_request.address, CMO_OPCODE_CLEAN)
    await env.set_acquire_ready(1, 0)
    await env.send_grant(1, _cbo_ack(1, denied=0, corrupt=1, sink=0x3FA), timeout_cycles=8)
    resp2 = await env.wait_cmo_resp(timeout_cycles=8)
    assert resp2["valid"] == 1
    assert (resp2["denied"], resp2["corrupt"]) == (0, 1)
    env.sample_cmo(opcode="clean", channel=1, ack="corrupt")
    await _await_cmo_idle(env)

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == 2
    assert summary["grants"] == 2
    assert summary["installs"] == 0
    assert summary["finishes"] == 0
    assert summary["pending"] == {}


# ---------------------------------------------------------------------------
# Store-in-flight flag (G-STORE-FLAG)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-STORE-FLAG-PIPE-REG")
async def test_template_store_flag_pipe_reg(env):
    """Legal stimulus: while idle, port 0 submits a store miss and
    io_mshr_store_empty is sampled on the accept cycle and the following
    pipe_reg cycle before the entry becomes active (entry-not-yet-effective
    boundary); paired with a same-cycle load control.

    Independent expected: per RTL inference, a store still in pipe_reg also
    makes io_mshr_store_empty=0; load does not set it to 0; it stays 0 once
    the entry becomes active; after release it returns to 1. If an independent
    contract says only entries count, preserve the discrepancy as an inferred
    item for this scenario.

    Completion: per-cycle values at accept cycle and entry-active cycle
    recorded, pipe_reg scope difference marked; do not write confirmed before
    the contract is confirmed.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)

    def flag() -> int:
        return env.observe("status_out")["mshr_store_empty"]

    assert flag() == 1
    env.sample_store_flag(value="empty")

    # Load control: load accept/pipe/entry cycles never clear the flag.
    load_req = _load_request(1, 0x1D040, 62)
    accept_load = await env.accept(load_req, timeout_cycles=8)
    assert (accept_load.resp_id, accept_load.resp_handled) == (0, 1)
    load_accept_flag = flag()
    assert load_accept_flag == 1
    env.sample_store_flag(value="empty", transition="load_no_change")
    await env.step(1)
    assert flag() == 1
    await env.step(1)
    assert flag() == 1
    acquire_load = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acquire_load, load_req, 0, expected_opcode=6)
    load_beat0 = int.from_bytes(bytes(range(0x00, 0x20)), "little")
    load_beat1 = int.from_bytes(bytes(range(0x40, 0x60)), "little")
    await _send_two_beats(env, 1, 0, 0x41, load_beat0, load_beat1)
    finish_load = await env.wait_finish(timeout_cycles=8)
    assert (finish_load.channel, finish_load.sink) == (1, 0x41)
    install_load = await env.wait_install(timeout_cycles=8)
    assert install_load.snapshot["miss_id"] == 0
    _assert_install_fields(install_load.snapshot, load_req, 0)
    await env.send_s2_info(miss_id=0)
    refill_load = await env.wait_refill_info(timeout_cycles=8)
    assert refill_load.s2_miss_id == 0
    await _release_entry(env, 0)
    env.checker.note_release(0)
    assert flag() == 1

    # Store miss: sample idle, accept cycle, pipe_reg cycle and entry-active
    # cycle. Per RTL inference the pipe_reg store already drives the flag low.
    store_req = _store_request(
        0x1D000,
        63,
        full_overwrite=0,
        store_mask=0x0000_0000_0000_00FF,
        store_data=0xAABBCCDD,
    )
    assert flag() == 1
    accept_store = await env.accept(store_req, timeout_cycles=8)
    assert accept_store.port == 0
    assert accept_store.resp_id is None and accept_store.resp_handled is None
    accept_cycle_flag = flag()
    assert accept_cycle_flag == 0
    env.sample_store_flag(
        value="busy", transition="empty_to_busy", edge="pipe_reg_accept"
    )
    await env.step(1)
    pipe_reg_cycle_flag = flag()
    assert pipe_reg_cycle_flag == 0
    env.sample_store_flag(value="busy", edge="entry_after_pipe")
    await env.step(1)
    entry_active_flag = flag()
    assert entry_active_flag == 0
    acquire_store = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire_store, store_req, 0, expected_opcode=6)
    store_beat0 = int.from_bytes(bytes(range(0x20, 0x40)), "little")
    store_beat1 = int.from_bytes(bytes(range(0x60, 0x80)), "little")
    await _send_two_beats(env, 0, 0, 0x42, store_beat0, store_beat1)
    finish_store = await env.wait_finish(timeout_cycles=8)
    assert (finish_store.channel, finish_store.sink) == (0, 0x42)
    install_store = await env.wait_install(timeout_cycles=8)
    assert install_store.snapshot["miss_id"] == 0
    _assert_install_fields(install_store.snapshot, store_req, 0)
    await env.send_s2_info(miss_id=0)
    refill_store = await env.wait_refill_info(timeout_cycles=8)
    assert refill_store.s2_miss_id == 0
    assert flag() == 0
    await _release_entry(env, 0)
    env.checker.note_release(0)
    await env.wait_until(
        lambda: flag() == 1,
        timeout_cycles=8,
        what="store flag restored after release",
    )
    env.sample_store_flag(value="empty", transition="busy_to_empty")

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 2
    assert summary["acquires"] == 2
    assert summary["installs"] == 2
    assert summary["finishes"] == 2
    assert summary["refills"] == 2
    assert summary["pending"] == {}


@pytest.mark.scenario("S-STORE-FLAG-MULTI-RELEASE")
async def test_template_store_flag_multi_release(env):
    """Legal stimulus: keep two store misses in flight (different blocks),
    release one first via the consensus confirmation sequence and then the
    other, sampling io_mshr_store_empty every cycle; insert a load control.

    Independent expected: the flag is 0 while two stores are in flight; it
    remains 0 after only one is released; it returns to 1 after the second
    release empties stores; load does not affect it; transition points match
    the independent in-flight count cycle by cycle.

    Completion: per-cycle check of sustained 0 and final restore to 1, with
    both transactions settled.
    """
    await env.reset()
    await env.set_acquire_ready(0, 1)
    await env.set_acquire_ready(1, 1)
    await env.set_finish_ready(0, 1)
    await env.set_finish_ready(1, 1)
    await env.set_main_pipe_ready(1)
    assert env.observe("status_out")["mshr_store_empty"] == 1

    def flag() -> int:
        return env.observe("status_out")["mshr_store_empty"]

    # Load control first: it must not clear mshr_store_empty.
    load_req = _load_request(1, 0x1C000, 51)
    accept_load = await env.accept(load_req, timeout_cycles=8)
    assert (accept_load.resp_id, accept_load.resp_handled) == (0, 1)
    acquire_load = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire_load, load_req, 0, expected_opcode=6)
    env.sample_store_flag(value="empty", transition="load_no_change")
    for _ in range(3):
        assert flag() == 1
        await env.step(1)

    # Two store misses in flight on different blocks.
    store1 = _store_request(
        0x1C040,
        52,
        full_overwrite=0,
        store_mask=0x0000_0000_0000_00FF,
        store_data=0x11223344,
    )
    accept_s1 = await env.accept(store1, timeout_cycles=8)
    assert accept_s1.port == 0
    await env.wait_until(
        lambda: flag() == 0,
        timeout_cycles=8,
        what="store flag low for first store",
    )
    acquire_s1 = await env.response(1, timeout_cycles=8)
    _assert_acquire_common(acquire_s1, store1, 1, expected_opcode=6)

    store2 = _store_request(
        0x1C080,
        53,
        full_overwrite=0,
        store_mask=0x0000_0000_0000_FF00,
        store_data=0x55667788,
    )
    accept_s2 = await env.accept(store2, timeout_cycles=8)
    assert accept_s2.port == 0
    acquire_s2 = await env.response(0, timeout_cycles=8)
    _assert_acquire_common(acquire_s2, store2, 2, expected_opcode=6)
    for _ in range(3):
        assert flag() == 0
        await env.step(1)

    entries = [
        (0, load_req, 0, 0x31),
        (1, store1, 1, 0x32),
        (2, store2, 0, 0x33),
    ]
    for miss_id, request, channel, sink in entries:
        beat0_data = int.from_bytes(bytes([0x10 + miss_id] * 32), "little")
        beat1_data = int.from_bytes(bytes([0x80 + miss_id] * 32), "little")
        await _send_two_beats(env, channel, miss_id, sink, beat0_data, beat1_data)
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
        install = await env.wait_install(timeout_cycles=8)
        assert install.snapshot["miss_id"] == miss_id
        _assert_install_fields(install.snapshot, request, miss_id)
        await env.send_s2_info(miss_id=miss_id)
        refill = await env.wait_refill_info(timeout_cycles=8)
        assert refill.s2_miss_id == miss_id
        if miss_id == 0:
            expected_line = beat0_data | (beat1_data << 256)
        else:
            expected_line = _expected_store_line(
                request.store_data,
                request.store_mask,
                beat0_data,
                beat1_data,
            )
        assert refill.snapshot["store_data"] == expected_line
        if miss_id != 0:
            assert flag() == 0

    # Release store1 first: store2 still in flight -> flag stays 0 per cycle.
    await _release_entry(env, 1)
    env.checker.note_release(1)
    env.sample_store_flag(value="busy", edge="multi_release_first")
    for _ in range(3):
        assert flag() == 0
        await env.step(1)

    # Release store2: stores now empty -> flag restores to 1 while load remains.
    await _release_entry(env, 2)
    env.checker.note_release(2)
    await env.wait_until(
        lambda: flag() == 1,
        timeout_cycles=8,
        what="store flag restored after both stores released",
    )
    env.sample_store_flag(
        value="empty", transition="busy_to_empty", edge="multi_release_last"
    )
    for _ in range(3):
        assert flag() == 1
        await env.step(1)

    await _release_entry(env, 0)
    env.checker.note_release(0)
    assert flag() == 1
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3
    assert summary["acquires"] == 3
    assert summary["installs"] == 3
    assert summary["finishes"] == 3
    assert summary["refills"] == 3
    assert summary["pending"] == {}
