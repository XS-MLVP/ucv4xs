"""Constrained-random real-DUT scenarios for MissQueue.

Each test derives stimulus from the requested native seed (the same seed is
passed to the Verilator constructor by conftest.native_dut) and checks DUT
outputs against independent input-history models in env.transactions or local
64B byte-array models.  Expected values are never read back from DUT outputs.
"""

from __future__ import annotations

import random

import pytest

from env import (
    CBO_ACK_OPCODE,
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

LINE_BYTES = 64
STORE_MASK_ALL = (1 << 64) - 1
ADDR48_MASK = (1 << 48) - 1
CMO_SOURCE = 17


def _requested_seed(request) -> int:
    try:
        seed = request.config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        seed = None
    if seed is None:
        try:
            seed = request.config.getoption("--toffee-ut-seed")
        except (AttributeError, ValueError):
            seed = None
    if seed is None:
        try:
            seed = request.config.getoption("--seed")
        except (AttributeError, ValueError):
            seed = 1
    return int(seed) if seed is not None else 1


def _rng_for(request) -> random.Random:
    seed = _requested_seed(request)
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    return random.Random(seed)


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


def _unique_sink(rng, used):
    while True:
        sink = rng.randrange(0, 1024)
        if sink not in used:
            used.add(sink)
            return sink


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


@pytest.mark.random
@pytest.mark.scenario(
    "S-ACQ-FIELDS-LOAD",
    "S-ACQ-BACKPRESSURE",
    "S-REFILL-ASSEMBLY",
    "S-REFILL-BACKPRESSURE",
    "S-REFILL-INCOMPLETE-HOLD",
    "S-ALLOC-SINGLE",
    "S-REUSE-CONSENSUS-RELEASE",
    "S-REUSE-ALL-FREE-ID0",
)
async def test_random_load_fields_backpressure_refill_and_reuse(env, request):
    rng = _rng_for(request)
    await env.reset()
    for channel in (0, 1):
        await env.set_finish_ready(channel, 1)
        await env.set_acquire_ready(channel, 0)
    await env.set_main_pipe_ready(0)

    used_sinks = set()
    iterations = 4
    for iteration in range(iterations):
        port = rng.randrange(4)
        channel = iteration % 2
        block_index = rng.randrange(0x1000, 0x2000)
        block_index = (block_index & ~1) | channel
        addr = block_index << 6
        vaddr = addr + rng.randrange(64)
        alias = rng.randrange(4)
        req = QueryRequest(
            port=port,
            source=SOURCE_LOAD,
            cmd=rng.randrange(32),
            addr=addr,
            vaddr=vaddr,
            vaddr_alias=alias,
            vaddr_set=rng.randrange(256),
            coh_state=rng.randrange(4),
            request_id=rng.randrange(64),
        )
        assert env.observe(f"acquire_ready_in_{channel}")["ready"] == 0, (
            "iteration", iteration, "channel", channel,
            env.observe(f"acquire_ready_in_{channel}"),
        )
        accept = await env.accept(req, timeout_cycles=8)
        if port != 0:
            assert accept.resp_handled == 1
            assert accept.resp_id == 0
        else:
            assert accept.resp_id is None and accept.resp_handled is None
        assert len(env.checker.acquires) == iteration, (
            "after accept", iteration, channel, accept.tick,
            env.observe(f"acquire_ready_in_{channel}"),
            env.checker.acquires,
        )

        await env.step(1)
        held = env.observe(f"acquire_out_{channel}")
        assert held["valid"] == 1
        assert held["opcode"] == 6
        assert held["size"] == 6
        assert held["address"] == addr
        assert held["source"] == 0
        assert held["user_alias"] == alias
        assert held["user_vaddr"] == vaddr >> 6
        assert env.observe(f"acquire_out_{1 - channel}")["valid"] == 0
        assert len(env.checker.acquires) == iteration, (
            "after step", iteration, channel, accept.tick, held,
            env.observe(f"acquire_ready_in_{channel}"),
            env.checker.acquires,
        )
        for _ in range(rng.randrange(0, 3)):
            await env.step(1)
            again = env.observe(f"acquire_out_{channel}")
            for key in ("valid", "opcode", "param", "size", "source", "address", "user_alias", "user_vaddr"):
                assert again[key] == held[key], key
            assert len(env.checker.acquires) == iteration

        await env.set_acquire_ready(channel, 1)
        event = await env.response(channel, timeout_cycles=8)
        expected_acq = expected_acquire_fields(req, expected_source=0)
        for name, value in expected_acq.items():
            assert getattr(event, name) == value, (name, getattr(event, name), value)
        assert 0 <= event.param < 8
        assert len(env.checker.acquires) == iteration + 1
        await env.set_acquire_ready(channel, 0)
        await env.step(1)
        assert env.observe(f"acquire_out_{channel}")["valid"] == 0

        beat0_data = rng.getrandbits(256)
        beat1_data = rng.getrandbits(256)
        param = rng.randrange(4)
        sink = _unique_sink(rng, used_sinks)
        await env.send_grant(
            channel,
            _grant_data(channel, 0, sink, beat0_data, param=param),
            timeout_cycles=8,
        )
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)

        for _ in range(rng.randrange(1, 3)):
            await env.step(1)
            assert env.observe("main_pipe_req_out")["valid"] == 0
            assert env.observe("refill_info_out")["valid"] == 0
            assert len(env.checker.installs) == iteration

        await env.send_grant(
            channel,
            _grant_data(channel, 0, sink, beat1_data, param=param),
            timeout_cycles=8,
        )
        await env.step(1)
        pending_install = env.observe("main_pipe_req_out")
        assert pending_install["valid"] == 1
        assert pending_install["miss_id"] == 0
        assert pending_install["addr"] == addr
        assert len(env.checker.installs) == iteration
        for _ in range(rng.randrange(1, 4)):
            await env.step(1)
            snap = env.observe("main_pipe_req_out")
            for key in ("valid", "miss_id", "addr", "vaddr", "cmd", "source", "word_idx",
                        "amo_data", "amo_mask", "amo_cmp", "pf_source", "request_id", "occupy_way"):
                assert snap[key] == pending_install[key], key
            assert len(env.checker.installs) == iteration

        await env.set_main_pipe_ready(1)
        install = await env.wait_install(timeout_cycles=8)
        _assert_install_fields(install.snapshot, req, 0)

        await env.send_s2_info(miss_id=0)
        refill = await env.wait_refill_info(timeout_cycles=8)
        assert refill.s2_miss_id == 0
        assert refill.snapshot["valid"] == 1
        assert refill.snapshot["store_mask"] == STORE_MASK_ALL
        assert refill.snapshot["store_data"] == (beat0_data | (beat1_data << 256))
        assert refill.snapshot["miss_param"] == param
        assert refill.snapshot["error_denied"] == 0
        assert refill.snapshot["error_corrupt"] == 0
        assert refill.snapshot["refill_latency"] == 0

        await _release_entry(env, 0)
        env.checker.note_release(0)
        await env.set_main_pipe_ready(0)
        await env.step(1)
        assert env.observe("main_pipe_req_out")["valid"] == 0
        assert env.observe("refill_info_out")["valid"] == 0

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == iterations
    assert summary["acquires"] == iterations
    assert summary["installs"] == iterations
    assert summary["finishes"] == iterations
    assert summary["refills"] == iterations
    assert summary["pending"] == {}


@pytest.mark.random
@pytest.mark.scenario(
    "S-STORE-DATA-SINGLE",
    "S-STORE-DATA-CROSS-BEAT",
    "S-STORE-DATA-SECOND-MERGE",
    "S-STORE-PERM-PARTIAL",
    "S-MERGE-STORE-HIT",
    "S-STORE-FLAG-BASIC",
)
async def test_random_store_byte_merge_second_store_and_flag(env, request):
    rng = _rng_for(request)
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)
    assert env.observe("status_out")["mshr_store_empty"] == 1

    used_sinks = set()
    iterations = 3
    for iteration in range(iterations):
        channel = iteration % 2
        block_index = rng.randrange(0x3000, 0x4000)
        block_index = (block_index & ~1) | channel
        addr = block_index << 6
        alias = rng.randrange(4)
        request_id = rng.randrange(64)
        cmd = rng.randrange(32)
        mask = (rng.getrandbits(32) | 1) | ((rng.getrandbits(32) | 1) << 32)
        data = rng.getrandbits(512)
        owner = QueryRequest(
            port=0,
            source=SOURCE_STORE,
            cmd=cmd,
            addr=addr,
            vaddr=addr,
            vaddr_alias=alias,
            request_id=request_id,
            full_overwrite=0,
            store_mask=mask,
            store_data=data,
        )
        accept_owner = await env.accept(owner, timeout_cycles=8)
        assert accept_owner.resp_id is None and accept_owner.resp_handled is None
        assert env.observe("status_out")["mshr_store_empty"] == 0
        acq = await env.response(channel, timeout_cycles=8)
        _assert_acquire_common(acq, owner, 0, expected_opcode=6)

        follower_port = rng.choice([1, 2, 3])
        follower = QueryRequest(
            port=follower_port,
            source=SOURCE_STORE,
            cmd=cmd,
            addr=addr,
            vaddr=addr,
            vaddr_alias=alias,
            request_id=request_id,
        )
        accept_follower = await env.accept(follower, timeout_cycles=8)
        assert accept_follower.resp_handled == 1
        assert accept_follower.resp_id == 0
        assert len(env.checker.acquires) == iteration + 1

        second_mask = rng.getrandbits(64) | 1
        second_data = rng.getrandbits(512)
        second = QueryRequest(
            port=0,
            source=SOURCE_STORE,
            cmd=cmd,
            addr=addr,
            vaddr=addr,
            vaddr_alias=alias,
            request_id=rng.randrange(64),
            full_overwrite=0,
            store_mask=second_mask,
            store_data=second_data,
        )
        accept_second = await env.accept(second, timeout_cycles=8)
        assert accept_second.resp_id is None and accept_second.resp_handled is None
        assert len(env.checker.acquires) == iteration + 1

        beat0_data = rng.getrandbits(256)
        beat1_data = rng.getrandbits(256)
        line = bytearray(
            beat0_data.to_bytes(32, "little") + beat1_data.to_bytes(32, "little")
        )
        for store_mask, store_data in ((mask, data), (second_mask, second_data)):
            data_bytes = store_data.to_bytes(LINE_BYTES, "little")
            for byte_index in range(LINE_BYTES):
                if (store_mask >> byte_index) & 1:
                    line[byte_index] = data_bytes[byte_index]
        expected_line = int.from_bytes(line, "little")

        sink = _unique_sink(rng, used_sinks)
        await _send_two_beats(env, channel, 0, sink, beat0_data, beat1_data)
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
        install = await env.wait_install(timeout_cycles=8)
        assert install.snapshot["miss_id"] == 0
        matched = owner
        if install.snapshot["request_id"] == second.request_id:
            matched = second
        _assert_install_fields(install.snapshot, matched, 0)

        await env.send_s2_info(miss_id=0)
        refill = await env.wait_refill_info(timeout_cycles=8)
        assert refill.s2_miss_id == 0
        assert refill.snapshot["store_mask"] == STORE_MASK_ALL
        assert refill.snapshot["store_data"] == expected_line
        assert refill.snapshot["miss_param"] == 0
        assert refill.snapshot["error_denied"] == 0
        assert refill.snapshot["error_corrupt"] == 0
        assert refill.snapshot["refill_latency"] == 0

        await _release_entry(env, 0)
        env.checker.note_release(0)
        await env.wait_until(
            lambda: env.observe("status_out")["mshr_store_empty"] == 1,
            timeout_cycles=8,
            what="store flag restored after release",
        )

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3 * iterations
    assert summary["acquires"] == iterations
    assert summary["installs"] == iterations
    assert summary["finishes"] == iterations
    assert summary["refills"] == iterations
    assert summary["pending"] == {}


@pytest.mark.random
@pytest.mark.scenario(
    "S-MERGE-LOAD-HIT",
    "S-MERGE-ALIAS-MISS",
    "S-MERGE-BLOCK-MISS",
    "S-MERGE-AMO-NOMERGE",
    "S-MERGE-WINDOW-CLOSED",
    "S-ACQ-NO-DUP",
)
async def test_random_merge_hit_alias_block_amo_and_window(env, request):
    rng = _rng_for(request)
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)
    used_sinks = set()
    iterations = 3
    for iteration in range(iterations):
        owner_channel = iteration % 2
        block_index = rng.randrange(0x5000, 0x6000)
        block_index = (block_index & ~1) | owner_channel
        owner_addr = block_index << 6
        control_channel = 1 - owner_channel
        control_index = rng.randrange(0x6000, 0x7000)
        control_index = (control_index & ~1) | control_channel
        control_addr = control_index << 6
        alias = rng.randrange(4)
        owner_port = rng.randrange(4)
        follower_candidates = [p for p in (1, 2, 3) if p != owner_port]
        follower_port = rng.choice(follower_candidates)
        control_port = rng.choice(follower_candidates)
        owner = _load_request(owner_port, owner_addr, rng.randrange(64), vaddr_alias=alias)
        accept_owner = await env.accept(owner, timeout_cycles=8)
        if owner_port != 0:
            assert (accept_owner.resp_id, accept_owner.resp_handled) == (0, 1)
        else:
            assert accept_owner.resp_id is None and accept_owner.resp_handled is None
        acq_owner = await env.response(owner_channel, timeout_cycles=8)
        _assert_acquire_common(acq_owner, owner, 0, expected_opcode=6)

        follower = _load_request(follower_port, owner_addr, rng.randrange(64), vaddr_alias=alias)
        accept_follower = await env.accept(follower, timeout_cycles=8)
        assert accept_follower.resp_handled == 1
        assert accept_follower.resp_id == 0
        assert len(env.checker.acquires) == 2 * iteration + 1

        mismatch_alias = (alias + 1 + rng.randrange(3)) % 4
        alias_mismatch = _load_request(
            follower_port, owner_addr, rng.randrange(64), vaddr_alias=mismatch_alias
        )
        assert await env.offer(alias_mismatch, timeout_cycles=2, require_accept=False) is None
        assert len(env.checker.acquires) == 2 * iteration + 1

        amo = QueryRequest(
            port=0,
            source=SOURCE_AMO,
            cmd=rng.randrange(32),
            addr=owner_addr,
            vaddr=owner_addr,
            vaddr_alias=alias,
            request_id=rng.randrange(64),
            full_overwrite=0,
            word_idx=rng.randrange(8),
            amo_data=rng.getrandbits(128),
            amo_mask=rng.getrandbits(16),
            amo_cmp=rng.getrandbits(128),
            coh_state=rng.randrange(4),
        )
        assert await env.offer(amo, timeout_cycles=2, require_accept=False) is None
        assert len(env.checker.acquires) == 2 * iteration + 1

        control = _load_request(control_port, control_addr, rng.randrange(64), vaddr_alias=alias)
        accept_control = await env.accept(control, timeout_cycles=8)
        assert accept_control.resp_handled == 1
        assert accept_control.resp_id == 1
        acq_control = await env.response(control_channel, timeout_cycles=8)
        _assert_acquire_common(acq_control, control, 1, expected_opcode=6)
        assert len(env.checker.acquires) == 2 * iteration + 2

        owner_sink = _unique_sink(rng, used_sinks)
        owner_beat0 = rng.getrandbits(256)
        owner_beat1 = rng.getrandbits(256)
        await env.send_grant(
            owner_channel,
            _grant_data(owner_channel, 0, owner_sink, owner_beat0),
            timeout_cycles=8,
        )
        finish_owner = await env.wait_finish(timeout_cycles=8)
        assert (finish_owner.channel, finish_owner.sink) == (owner_channel, owner_sink)
        await env.step(1)
        window_closed = _load_request(
            follower_port, owner_addr, rng.randrange(64), vaddr_alias=alias
        )
        assert await env.offer(window_closed, timeout_cycles=2, require_accept=False) is None
        assert len(env.checker.acquires) == 2 * iteration + 2

        await env.send_grant(
            owner_channel,
            _grant_data(owner_channel, 0, owner_sink, owner_beat1),
            timeout_cycles=8,
        )
        install_owner = await env.wait_install(timeout_cycles=8)
        assert install_owner.snapshot["miss_id"] == 0
        owner_matched = owner
        if install_owner.snapshot["request_id"] == follower.request_id:
            owner_matched = follower
        _assert_install_fields(install_owner.snapshot, owner_matched, 0)
        await env.send_s2_info(miss_id=0)
        refill_owner = await env.wait_refill_info(timeout_cycles=8)
        assert refill_owner.s2_miss_id == 0
        assert refill_owner.snapshot["store_data"] == (owner_beat0 | (owner_beat1 << 256))

        control_sink = _unique_sink(rng, used_sinks)
        control_beat0 = rng.getrandbits(256)
        control_beat1 = rng.getrandbits(256)
        await _send_two_beats(env, control_channel, 1, control_sink, control_beat0, control_beat1)
        finish_control = await env.wait_finish(timeout_cycles=8)
        assert (finish_control.channel, finish_control.sink) == (control_channel, control_sink)
        install_control = await env.wait_install(timeout_cycles=8)
        assert install_control.snapshot["miss_id"] == 1
        _assert_install_fields(install_control.snapshot, control, 1)
        await env.send_s2_info(miss_id=1)
        refill_control = await env.wait_refill_info(timeout_cycles=8)
        assert refill_control.s2_miss_id == 1
        assert refill_control.snapshot["store_data"] == (control_beat0 | (control_beat1 << 256))

        await _release_entry(env, 0)
        await _release_entry(env, 1)
        env.checker.note_release(0)
        env.checker.note_release(1)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3 * iterations
    assert summary["rejected"] == 3 * iterations
    assert summary["acquires"] == 2 * iterations
    assert summary["installs"] == 2 * iterations
    assert summary["finishes"] == 2 * iterations
    assert summary["refills"] == 2 * iterations
    assert summary["pending"] == {}


@pytest.mark.random
@pytest.mark.scenario(
    "S-ALLOC-SAME-CYCLE",
    "S-ACQ-NO-DUP",
    "S-IF-READY-BASIC",
    "S-CHANNEL-PAIR",
)
async def test_random_multiport_same_cycle_alloc_and_acquire(env, request):
    rng = _rng_for(request)
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(1)

    for port in range(4):
        assert env.observe(f"query_req_{port}")["valid"] == 0
        assert env.observe(f"query_out_{port}")["ready"] == 0

    used_sinks = set()
    iterations = 2
    total_accepted = 0
    for iteration in range(iterations):
        k = rng.choice([2, 3, 4])
        ports = rng.sample([0, 1, 2, 3], k)
        base = 0x7000 + iteration * 0x100
        used_blocks = set()
        requests = []
        for index, port in enumerate(ports):
            channel = (index % 2) if index < 2 else rng.randrange(2)
            while True:
                block_index = rng.randrange(base, base + 0x100)
                block_index = (block_index & ~1) | channel
                if block_index not in used_blocks:
                    used_blocks.add(block_index)
                    break
            addr = block_index << 6
            vaddr = addr + rng.randrange(64)
            alias = rng.randrange(4)
            requests.append(
                QueryRequest(
                    port=port,
                    source=SOURCE_LOAD,
                    cmd=rng.randrange(32),
                    addr=addr,
                    vaddr=vaddr,
                    vaddr_alias=alias,
                    vaddr_set=rng.randrange(256),
                    coh_state=rng.randrange(4),
                    request_id=rng.randrange(64),
                )
            )
        accepts = await env.offer_many(requests, timeout_cycles=8)
        assert len(accepts) == k
        assert len({accept.tick for accept in accepts}) == 1
        assert {accept.port for accept in accepts} == set(ports)
        visible_ids = []
        for accept in accepts:
            if accept.port == 0:
                assert accept.resp_id is None and accept.resp_handled is None
            else:
                assert accept.resp_handled == 1
                visible_ids.append(accept.resp_id)
        assert len(visible_ids) == k - (1 if 0 in ports else 0)
        assert len(set(visible_ids)) == len(visible_ids)
        assert set(visible_ids) <= set(range(k))
        total_accepted += k

        events = {}
        for _ in range(k):
            event = await env.wait_acquire(timeout_cycles=16)
            assert event.address not in events
            events[event.address] = event
        assert set(events) == {req.addr for req in requests}
        sources = [event.source for event in events.values()]
        assert sorted(sources) == list(range(k))
        for req in requests:
            event = events[req.addr]
            _assert_acquire_common(event, req, event.source, expected_opcode=6)
            if req.port != 0:
                accept = next(a for a in accepts if a.port == req.port)
                assert event.source == accept.resp_id
        assert len(env.checker.acquires) == total_accepted

        for source in range(k):
            event = next(e for e in events.values() if e.source == source)
            req = next(r for r in requests if r.addr == event.address)
            channel = event.channel
            beat0 = rng.getrandbits(256)
            beat1 = rng.getrandbits(256)
            sink = _unique_sink(rng, used_sinks)
            await _send_two_beats(env, channel, source, sink, beat0, beat1)
            finish = await env.wait_finish(timeout_cycles=8)
            assert (finish.channel, finish.sink) == (channel, sink)
            install = await env.wait_install(timeout_cycles=8)
            assert install.snapshot["miss_id"] == source
            _assert_install_fields(install.snapshot, req, source)
            await env.send_s2_info(miss_id=source)
            refill = await env.wait_refill_info(timeout_cycles=8)
            assert refill.s2_miss_id == source
            assert refill.snapshot["store_data"] == (beat0 | (beat1 << 256))
            assert refill.snapshot["store_mask"] == STORE_MASK_ALL
        for source in range(k):
            await _release_entry(env, source)
            env.checker.note_release(source)
        await env.step(1)
        assert env.observe("main_pipe_req_out")["valid"] == 0
        assert env.observe("refill_info_out")["valid"] == 0

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == total_accepted
    assert summary["acquires"] == total_accepted
    assert summary["installs"] == total_accepted
    assert summary["finishes"] == total_accepted
    assert summary["refills"] == total_accepted
    assert summary["pending"] == {}


@pytest.mark.random
@pytest.mark.scenario(
    "S-ACQ-FIELDS-STORE-AMO",
    "S-AMO-FIELDS",
    "S-BTOT-WAY",
    "S-STORE-DATA-FULL-MASK",
)
async def test_random_amo_btot_and_full_store_fields(env, request):
    rng = _rng_for(request)
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 1)
    await env.set_main_pipe_ready(0)
    used_sinks = set()

    configs = [
        ("amo_btot", 0),
        ("amo", 1),
        ("full_store", 0),
    ]
    refill_count = 0
    for kind, channel in configs:
        block_index = (rng.randrange(0x9000, 0xA000) & ~1) | channel
        addr = block_index << 6
        alias = rng.randrange(4)
        request_id = rng.randrange(64)
        cmd = rng.randrange(32)
        if kind == "full_store":
            req = QueryRequest(
                port=0,
                source=SOURCE_STORE,
                cmd=cmd,
                addr=addr,
                vaddr=addr,
                vaddr_alias=alias,
                request_id=request_id,
                full_overwrite=1,
                store_mask=STORE_MASK_ALL,
                store_data=rng.getrandbits(512),
                occupy_way=rng.randrange(16),
                coh_state=rng.randrange(4),
            )
            expected_opcode = 7
            is_btot_case = False
        else:
            req = QueryRequest(
                port=0,
                source=SOURCE_AMO,
                cmd=cmd,
                addr=addr,
                vaddr=addr,
                vaddr_alias=alias,
                request_id=request_id,
                full_overwrite=0,
                word_idx=rng.randrange(8),
                amo_data=rng.getrandbits(128),
                amo_mask=rng.getrandbits(16),
                amo_cmp=rng.getrandbits(128),
                occupy_way=rng.randrange(16),
                is_btot=1 if kind == "amo_btot" else 0,
                coh_state=rng.randrange(4),
            )
            expected_opcode = None
            is_btot_case = kind == "amo_btot"
        accept = await env.accept(req, timeout_cycles=8)
        assert accept.resp_id is None and accept.resp_handled is None
        acquire = await env.response(channel, timeout_cycles=8)
        _assert_acquire_common(acquire, req, 0, expected_opcode=expected_opcode)

        beat0 = rng.getrandbits(256)
        beat1 = rng.getrandbits(256)
        param = rng.randrange(4)
        sink = _unique_sink(rng, used_sinks)
        await _send_two_beats(env, channel, 0, sink, beat0, beat1, param=param)
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)

        expected_occupy = req.occupy_way
        expected_evict = 0
        if is_btot_case:
            await env.step(1)
            initial = env.observe("main_pipe_req_out")
            assert initial["valid"] == 1
            assert initial["occupy_way"] == req.occupy_way
            assert initial["miss_fail_cause_evict_btot"] == 0
            next_way = rng.randrange(16)
            await env.send_s2_info(
                S2Info(miss_id=0, evict_btot_way=1, next_evict_way=next_way)
            )
            probe_refill = await env.wait_refill_info(timeout_cycles=8)
            refill_count += 1
            assert probe_refill.s2_miss_id == 0
            assert probe_refill.snapshot["miss_param"] == param
            assert probe_refill.snapshot["store_mask"] == STORE_MASK_ALL
            await env.step(1)
            updated = env.observe("main_pipe_req_out")
            assert updated["valid"] == 1
            assert updated["occupy_way"] == next_way
            assert updated["miss_fail_cause_evict_btot"] == 1
            expected_occupy = next_way
            expected_evict = 1
            await env.send_s2_info(S2Info(miss_id=0, replay_to_mq=1))
            replay_refill = await env.wait_refill_info(timeout_cycles=8)
            refill_count += 1
            assert replay_refill.s2_miss_id == 0
            assert replay_refill.snapshot["miss_param"] == param
            await env.step(1)
            replayed = env.observe("main_pipe_req_out")
            assert replayed["valid"] == 1
            assert replayed["occupy_way"] == next_way
            assert replayed["miss_fail_cause_evict_btot"] == 0
            expected_evict = 0
        else:
            await env.step(1)
            pending = env.observe("main_pipe_req_out")
            assert pending["valid"] == 1
            assert pending["miss_id"] == 0

        await env.set_main_pipe_ready(1)
        install = await env.wait_install(timeout_cycles=8)
        assert install.snapshot["miss_id"] == 0
        _assert_install_fields(
            install.snapshot,
            req,
            0,
            occupy_way=expected_occupy,
            evict_btot=expected_evict,
        )
        await env.set_main_pipe_ready(0)

        await env.send_s2_info(miss_id=0)
        refill = await env.wait_refill_info(timeout_cycles=8)
        refill_count += 1
        assert refill.s2_miss_id == 0
        assert refill.snapshot["store_mask"] == STORE_MASK_ALL
        assert refill.snapshot["miss_param"] == param, (
            kind, channel, param, dict(refill.snapshot)
        )
        assert refill.snapshot["error_denied"] == 0
        assert refill.snapshot["error_corrupt"] == 0
        assert refill.snapshot["refill_latency"] == 0
        if kind == "full_store":
            assert refill.snapshot["store_data"] == req.store_data

        await _release_entry(env, 0)
        env.checker.note_release(0)
        await env.step(1)
        assert env.observe("main_pipe_req_out")["valid"] == 0

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == 3
    assert summary["acquires"] == 3
    assert summary["installs"] == 3
    assert summary["finishes"] == 3
    assert summary["refills"] == refill_count
    assert refill_count == 5
    assert summary["pending"] == {}


@pytest.mark.random
@pytest.mark.scenario(
    "S-REFILL-ERR-DENIED",
    "S-REFILL-ERR-CORRUPT",
    "S-REFILL-ERR-OR-COMBO",
    "S-FINISH-SINK-SAME-CHANNEL",
    "S-FINISH-BACKPRESSURE",
    "S-FINISH-ONCE",
    "S-REFILL-INFO-HIT",
    "S-CHANNEL-PAIR",
)
async def test_random_refill_error_finish_backpressure(env, request):
    rng = _rng_for(request)
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 1)
        await env.set_finish_ready(channel, 0)
    await env.set_main_pipe_ready(1)
    used_sinks = set()
    iterations = 4
    for iteration in range(iterations):
        channel = iteration % 2
        port = rng.choice([1, 2, 3])
        block_index = (rng.randrange(0xB000, 0xC000) & ~1) | channel
        addr = block_index << 6
        vaddr = addr + rng.randrange(64)
        alias = rng.randrange(4)
        req = QueryRequest(
            port=port,
            source=SOURCE_LOAD,
            cmd=rng.randrange(32),
            addr=addr,
            vaddr=vaddr,
            vaddr_alias=alias,
            request_id=rng.randrange(64),
        )
        accept = await env.accept(req, timeout_cycles=8)
        assert (accept.resp_id, accept.resp_handled) == (iteration, 1)
        acquire = await env.response(channel, timeout_cycles=8)
        _assert_acquire_common(acquire, req, iteration, expected_opcode=6)

        denied0 = rng.randrange(2)
        corrupt0 = rng.randrange(2)
        denied1 = rng.randrange(2)
        corrupt1 = rng.randrange(2)
        beat0 = rng.getrandbits(256)
        beat1 = rng.getrandbits(256)
        param = rng.randrange(4)
        sink = _unique_sink(rng, used_sinks)

        await env.send_grant(
            channel,
            _grant_data(channel, iteration, sink, beat0, param=param,
                        denied=denied0, corrupt=corrupt0),
            timeout_cycles=8,
        )
        await env.step(1)
        held = env.observe(f"finish_out_{channel}")
        assert held["valid"] == 1
        assert held["sink"] == sink
        assert env.observe(f"finish_out_{1 - channel}")["valid"] == 0
        for _ in range(rng.randrange(1, 4)):
            await env.step(1)
            snap = env.observe(f"finish_out_{channel}")
            assert snap["valid"] == 1
            assert snap["sink"] == sink
        assert len(env.checker.finishes) == iteration
        await env.set_finish_ready(channel, 1)
        finish = await env.wait_finish(timeout_cycles=8)
        assert (finish.channel, finish.sink) == (channel, sink)
        await env.set_finish_ready(channel, 0)
        await env.step(2)
        assert env.observe(f"finish_out_{channel}")["valid"] == 0
        assert len(env.checker.finishes) == iteration + 1

        await env.send_grant(
            channel,
            _grant_data(channel, iteration, sink, beat1, param=param,
                        denied=denied1, corrupt=corrupt1),
            timeout_cycles=8,
        )
        install = await env.wait_install(timeout_cycles=8)
        assert install.snapshot["miss_id"] == iteration
        _assert_install_fields(install.snapshot, req, iteration)
        await env.send_s2_info(miss_id=iteration)
        refill = await env.wait_refill_info(timeout_cycles=8)
        assert refill.s2_miss_id == iteration
        assert refill.snapshot["valid"] == 1
        assert refill.snapshot["store_mask"] == STORE_MASK_ALL
        assert refill.snapshot["store_data"] == (beat0 | (beat1 << 256))
        assert refill.snapshot["miss_param"] == param
        assert refill.snapshot["error_denied"] == (denied0 | denied1)
        assert refill.snapshot["error_corrupt"] == (corrupt0 | corrupt1)
        assert refill.snapshot["refill_latency"] == 0
        await env.step(2)
        assert len(env.checker.finishes) == iteration + 1

    for miss_id in range(iterations):
        await _release_entry(env, miss_id)
        env.checker.note_release(miss_id)
    await env.step(1)
    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["accepted"] == iterations
    assert summary["acquires"] == iterations
    assert summary["installs"] == iterations
    assert summary["finishes"] == iterations
    assert summary["refills"] == iterations
    assert summary["grants"] == 2 * iterations
    assert summary["pending"] == {}


@pytest.mark.random
@pytest.mark.scenario(
    "S-CMO-OPCODES",
    "S-CMO-CHANNEL-PAIR",
    "S-CMO-ACK-ERROR",
    "S-CMO-BACKPRESSURE",
)
async def test_random_cmo_opcode_channel_ack_and_backpressure(env, request):
    rng = _rng_for(request)
    await env.reset()
    for channel in (0, 1):
        await env.set_acquire_ready(channel, 0)
    await env.set_cmo_resp_ready(0)
    iterations = 4
    for iteration in range(iterations):
        opcode = rng.randrange(3)
        channel = iteration % 2
        block_index = (rng.randrange(0xD000, 0xE000) & ~1) | channel
        address = block_index << 6
        denied = rng.randrange(2)
        corrupt = rng.randrange(2)
        sink = rng.randrange(1024)
        await _start_cmo(env, opcode, address)
        assert env.observe("cmo_req_out")["ready"] == 0
        second = CmoRequest(opcode=(opcode + 1) % 3, address=address + 0x40)
        assert await env.send_cmo_request(second, timeout_cycles=2, require_accept=False) is None
        assert env.observe("cmo_req_out")["ready"] == 0
        await env.step(1)
        snap = env.observe(f"acquire_out_{channel}")
        assert snap["valid"] == 1
        assert snap["opcode"] == {0: 12, 1: 13, 2: 14}[opcode]
        assert snap["size"] == 6
        assert snap["source"] == CMO_SOURCE
        assert snap["address"] == address & ADDR48_MASK
        assert env.observe(f"acquire_out_{1 - channel}")["valid"] == 0
        for _ in range(rng.randrange(1, 3)):
            await env.step(1)
            again = env.observe(f"acquire_out_{channel}")
            for key in ("valid", "opcode", "size", "source", "address", "param"):
                assert again[key] == snap[key], key
        assert len(env.checker.acquires) == iteration
        await env.set_acquire_ready(channel, 1)
        event = await env.wait_acquire(channel, timeout_cycles=8)
        _assert_cmo_a(event, address, opcode)
        assert len(env.checker.acquires) == iteration + 1
        await env.set_acquire_ready(channel, 0)
        await env.send_grant(
            channel,
            _cbo_ack(channel, denied=denied, corrupt=corrupt, sink=sink),
            timeout_cycles=8,
        )
        await env.step(1)
        held = env.observe("cmo_resp_out")
        assert held["valid"] == 1
        assert held["denied"] == denied
        assert held["corrupt"] == corrupt
        for _ in range(rng.randrange(1, 3)):
            await env.step(1)
            held2 = env.observe("cmo_resp_out")
            assert held2["valid"] == 1
            assert held2["denied"] == denied
            assert held2["corrupt"] == corrupt
        await env.set_cmo_resp_ready(1)
        resp = await env.wait_cmo_resp(timeout_cycles=8)
        assert resp["valid"] == 1
        assert resp["ready"] == 1
        assert (resp["denied"], resp["corrupt"]) == (denied, corrupt)
        await env.set_cmo_resp_ready(0)
        await _await_cmo_idle(env)
        await env.step(1)
        assert env.observe("cmo_resp_out")["valid"] == 0

    summary = await env.end(timeout_cycles=8, observe_cycles=2)
    assert summary["acquires"] == iterations
    assert summary["grants"] == iterations
    assert summary["installs"] == 0
    assert summary["finishes"] == 0
    assert summary["pending"] == {}
