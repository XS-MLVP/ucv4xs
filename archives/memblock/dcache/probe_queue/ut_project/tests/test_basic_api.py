"""Real-DUT basic transaction API functional tests (@pytest.mark.api).

Each case drives the native ProbeQueue only through ProbeQueueEnv's transaction
API.  Acceptance is the real valid && ready rising edge recorded in the
same-edge public snapshot.  The first MainPipe request handshake is sampled at
the first io_pipe_req_valid && io_pipe_req_ready edge and compared field by
field with an independent expected value derived from the offered input
snapshot and the declared contract formulas.  Every obligation is then settled
through the real response / evict-done path and a bounded env.finish(); no
timeout wait or injected response is used to make a case pass.
"""

import asyncio

import pytest


def _expected_probe_pipe(*, slot, param, address, data):
    """Independent probe request expectation from the offered input fields."""

    return {
        "local_evict": 0,
        "local_evict_tag": 0,
        "local_evict_clean_only": 0,
        "local_evict_way_en": 0,
        "probe_param": param,
        "probe_need_data": data & 1,
        "cmd": 0,
        "addr": address,
        "vaddr": (((data >> 1) & 0x3) << 12) | (address & 0xFFF),
        "id": slot & 0x7,
    }


def _expected_evict_pipe(*, kind, addr, vaddr, way_en, clean_only, probe_id):
    """Independent tag/data evict request expectation from the input fields."""

    return {
        "local_evict": 1,
        "local_evict_tag": 1 if kind == "tag" else 0,
        "local_evict_clean_only": clean_only,
        "local_evict_way_en": way_en,
        "probe_param": 2,
        "probe_need_data": 1,
        "cmd": 0x10,
        "addr": (addr >> 6) << 6,
        "vaddr": (vaddr >> 6) << 6,
        "id": probe_id & 0x7,
    }


def _assert_pipe_fields(snapshot, expected, *, context):
    actual = snapshot.pipe_bits().as_dict()
    assert set(actual) == set(expected), f"{context}: field set mismatch"
    for field, exp in expected.items():
        assert actual[field] == exp, (
            f"{context}: io_pipe_req_bits_{field} expected {exp:#x} "
            f"actual {actual[field]:#x}"
        )


def _is_pipe_handshake(snapshot):
    return bool(
        snapshot is not None
        and not snapshot.reset
        and snapshot.pipe_valid
        and snapshot.pipe_ready
    )


async def _collect_pipe_handshakes(
    env, *, after_tick, count, max_cycles=40, context=""
):
    """Step one cycle at a time and collect the first real request handshakes."""

    found = []
    seen_ticks = set()
    snapshot = env.latest_snapshot()
    if (
        snapshot is not None
        and snapshot.tick > after_tick
        and _is_pipe_handshake(snapshot)
    ):
        found.append(snapshot)
        seen_ticks.add(snapshot.tick)
    cycles = 0
    while len(found) < count and cycles < max_cycles:
        await env.wait_cycles(1)
        cycles += 1
        snapshot = env.latest_snapshot()
        if (
            snapshot is not None
            and snapshot.tick > after_tick
            and snapshot.tick not in seen_ticks
            and _is_pipe_handshake(snapshot)
        ):
            found.append(snapshot)
            seen_ticks.add(snapshot.tick)
    assert len(found) == count, (
        f"{context}: expected {count} io_pipe_req handshakes within "
        f"{max_cycles} cycles after tick {after_tick}, observed "
        f"{len(found)} at ticks {[item.tick for item in found]}"
    )
    return found


async def _first_pipe_handshake(env, *, after_tick, context, max_cycles=20):
    handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=after_tick,
        count=1,
        max_cycles=max_cycles,
        context=context,
    )
    return handshakes[0]


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-RESP-COMPLETE")
@pytest.mark.asyncio
async def test_probe_minimal_accept_first_request_and_complete(env):
    """Minimal legal probe: accept, first contract request, matching completion."""

    await env.pipe_ready(1)
    param, address, data = 1, 0x40, 0b110
    handle = await env.submit_probe(
        param=param, address=address, data=data, uid="api-min-probe"
    )
    assert handle.offered and handle.emitted
    record = await handle.wait_accepted()
    assert record.accepted and record.uid == "api-min-probe"
    assert record.slot == 0
    assert record.accepted_tick is not None
    assert record.snapshot is not None
    assert record.snapshot.mem_probe_valid == 1
    assert record.snapshot.mem_probe_ready == 1
    assert handle.phase == "accepted"
    assert handle.status().outstanding

    after_accept = env.latest_snapshot().tick
    handshake = await _first_pipe_handshake(
        env, after_tick=after_accept, context="minimal probe"
    )
    _assert_pipe_fields(
        handshake,
        _expected_probe_pipe(slot=0, param=param, address=address, data=data),
        context="minimal probe first request",
    )
    # No second request may be issued while the accepted probe waits for its response.
    await env.wait_cycles(2)
    latest = env.latest_snapshot()
    assert latest is not None and latest.pipe_valid == 0
    assert not handle.completed

    await env.respond(0, 0)
    status = await handle.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding
    assert status.retried == 0
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 1 and final.accepted == 1
    assert final.completed == 1 and final.cancelled == 0
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-ACCEPT-ALLOC")
@pytest.mark.asyncio
async def test_probe_accept_alloc_full_ready_zero_and_reuse(env):
    """Lowest-free allocation over 0..8 occupancy and reuse after release."""

    await env.pipe_ready(0)
    handles = []
    expected_by_slot = {}
    for index in range(8):
        param = index % 3
        address = (index + 1) * 0x40
        data = ((index & 0x3) << 1) | (index & 1)
        handle = await env.submit_probe(
            param=param, address=address, data=data, uid=f"api-alloc-{index}"
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == index
        assert record.snapshot is not None
        assert record.snapshot.mem_probe_valid == 1
        assert record.snapshot.mem_probe_ready == 1
        handles.append(handle)
        expected_by_slot[index] = _expected_probe_pipe(
            slot=index, param=param, address=address, data=data
        )

    before_ready = env.latest_snapshot().tick
    overflow = await env.submit_probe(
        param=1, address=9 * 0x40, data=0b001, uid="api-alloc-overflow"
    )
    assert overflow.emitted and overflow.offered
    await env.wait_cycles(2)
    assert not overflow.accepted
    assert overflow.phase == "offered"
    snapshot = env.latest_snapshot()
    assert snapshot is not None
    assert snapshot.mem_probe_valid == 1 and snapshot.mem_probe_ready == 0
    ledger = env.ledger_status()
    assert ledger.pending_offer == 1
    assert "api-alloc-overflow" in ledger.pending_uids

    await env.pipe_ready(1)
    handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=before_ready,
        count=8,
        max_cycles=24,
        context="full occupancy",
    )
    seen_slots = set()
    for handshake in handshakes:
        slot = handshake.pipe_bits().id
        assert slot in expected_by_slot, f"unexpected request id {slot:#x}"
        assert slot not in seen_slots, f"duplicate request for slot {slot}"
        seen_slots.add(slot)
        _assert_pipe_fields(handshake, expected_by_slot[slot], context=f"slot {slot}")
    assert seen_slots == set(range(8))

    await env.respond(3, 0)
    record = await overflow.wait_accepted()
    assert record.accepted and record.slot == 3
    assert record.snapshot is not None
    assert record.snapshot.mem_probe_valid == 1
    assert record.snapshot.mem_probe_ready == 1
    overflow_expected = _expected_probe_pipe(
        slot=3, param=1, address=9 * 0x40, data=0b001
    )
    overflow_after = env.latest_snapshot().tick
    overflow_handshake = await _first_pipe_handshake(
        env, after_tick=overflow_after, context="overflow probe"
    )
    _assert_pipe_fields(overflow_handshake, overflow_expected, context="overflow probe")

    for slot in (0, 1, 2, 4, 5, 6, 7):
        await env.respond(slot, 0)
    await env.respond(3, 0)
    for handle in handles:
        status = await handle.wait_completed(timeout_cycles=10)
        assert status.completed and not status.outstanding
    overflow_status = await overflow.wait_completed(timeout_cycles=10)
    assert overflow_status.completed and not overflow_status.outstanding
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 9 and final.accepted == 9
    assert final.completed == 9 and final.cancelled == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-PROBE-VADDR")
@pytest.mark.asyncio
async def test_probe_vaddr_alias_and_address_boundaries(env):
    """Probe vaddr alias bits, address boundaries and high-bit zero extension."""

    await env.pipe_ready(1)
    cases = [
        (0, 0x000, 0b000, 0),
        (1, 0x1001, 0b010, 1),
        (2, 0x2FFF, 0b100, 2),
        (3, 0x3ABC, 0b110, 1),
        (3, 0x123456789ABC, 0b111, 0),
        (1, 0x123456789001, 0b011, 2),
    ]
    for index, (alias, address, data, param) in enumerate(cases):
        assert ((data >> 1) & 0x3) == alias
        handle = await env.submit_probe(
            param=param, address=address, data=data, uid=f"api-vaddr-{index}"
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == 0
        after_accept = env.latest_snapshot().tick
        handshake = await _first_pipe_handshake(
            env, after_tick=after_accept, context=f"vaddr case {index}"
        )
        expected = _expected_probe_pipe(
            slot=0, param=param, address=address, data=data
        )
        assert expected["vaddr"] == ((alias << 12) | (address & 0xFFF))
        assert (expected["vaddr"] >> 14) == 0
        _assert_pipe_fields(handshake, expected, context=f"vaddr case {index}")
        await env.respond(0, 0)
        status = await handle.wait_completed(timeout_cycles=10)
        assert status.completed and not status.outstanding
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == len(cases) and final.accepted == len(cases)
    assert final.completed == len(cases) and final.outstanding == 0


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-PROBE-FIELDS")
@pytest.mark.asyncio
async def test_probe_fields_param_and_need_data(env):
    """All legal param encodings with need_data 0/1 and fixed-zero fields."""

    await env.pipe_ready(1)
    cases = []
    for param in (0, 1, 2):
        for need_data in (0, 1):
            data = (0b10 << 1) | need_data
            cases.append((param, need_data, data))
    for index, (param, need_data, data) in enumerate(cases):
        address = (index + 1) * 0x40
        handle = await env.submit_probe(
            param=param, address=address, data=data, uid=f"api-fields-{index}"
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == 0
        after_accept = env.latest_snapshot().tick
        handshake = await _first_pipe_handshake(
            env, after_tick=after_accept, context=f"fields case {index}"
        )
        expected = _expected_probe_pipe(
            slot=0, param=param, address=address, data=data
        )
        assert expected["probe_param"] == param
        assert expected["probe_need_data"] == need_data
        _assert_pipe_fields(handshake, expected, context=f"fields case {index}")
        bits = handshake.pipe_bits()
        assert bits.id >> 3 == 0
        assert bits.local_evict == 0 and bits.cmd == 0
        await env.respond(0, 0)
        status = await handle.wait_completed(timeout_cycles=10)
        assert status.completed and not status.outstanding
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == len(cases) and final.accepted == len(cases)
    assert final.completed == len(cases) and final.outstanding == 0


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-RESP-COMPLETE")
@pytest.mark.asyncio
async def test_probe_response_complete_ignores_early_and_mismatched(env):
    """Only a matching response in the waiting state completes the probe."""

    await env.pipe_ready(1)
    param, address, data = 1, 0x40, 0b110
    handle = await env.submit_probe(
        param=param, address=address, data=data, uid="api-resp-probe"
    )
    record = await handle.wait_accepted()
    assert record.accepted and record.slot == 0
    await env.respond(0, 0)
    assert not handle.completed and handle.phase == "accepted"
    after_early = env.latest_snapshot().tick
    handshake = await _first_pipe_handshake(
        env, after_tick=after_early, context="response control probe"
    )
    _assert_pipe_fields(
        handshake,
        _expected_probe_pipe(slot=0, param=param, address=address, data=data),
        context="response control first request",
    )
    await env.wait_cycles(2)
    latest = env.latest_snapshot()
    assert latest is not None
    assert latest.pipe_valid == 0 and latest.resp_valid == 0
    assert not handle.completed
    await env.respond(1, 0)
    assert not handle.completed and handle.phase == "accepted"
    await env.respond(0, 0)
    status = await handle.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding and status.retried == 0
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 1 and final.accepted == 1
    assert final.completed == 1 and final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-EVICT-REQ")
@pytest.mark.asyncio
async def test_evict_tag_and_data_request_fields_and_completion(env):
    """Minimal tag/data evicts: accept, block-aligned request fields, done recycle."""

    await env.pipe_ready(1)
    tag = await env.submit_evict(
        "tag",
        addr=0x83,
        vaddr=0x183,
        way_en=0xF,
        clean_only=1,
        probe=0,
        probe_id=3,
        uid="api-evict-tag",
    )
    assert tag.emitted and tag.offered
    tag_record = await tag.wait_accepted()
    assert tag_record.accepted and tag_record.slot is None
    assert tag_record.snapshot is not None
    assert tag_record.snapshot.tag_valid == 1 and tag_record.snapshot.tag_ready == 1
    tag_after = env.latest_snapshot().tick
    tag_handshake = await _first_pipe_handshake(
        env, after_tick=tag_after, context="tag evict"
    )
    _assert_pipe_fields(
        tag_handshake,
        _expected_evict_pipe(
            kind="tag",
            addr=0x83,
            vaddr=0x183,
            way_en=0xF,
            clean_only=1,
            probe_id=3,
        ),
        context="tag evict first request",
    )
    tag_bits = tag_handshake.pipe_bits()
    assert tag_bits.id == 3 and (tag_bits.id >> 3) == 0
    assert (tag_bits.addr & 0x3F) == 0 and (tag_bits.vaddr & 0x3F) == 0
    await env.evict_done(1)
    tag_status = await tag.wait_completed(timeout_cycles=10)
    assert tag_status.completed and not tag_status.outstanding

    data = await env.submit_evict(
        "data",
        addr=0x103,
        vaddr=0x203,
        way_en=0x3,
        clean_only=0,
        probe=0,
        probe_id=5,
        uid="api-evict-data",
    )
    assert data.emitted and data.offered
    data_record = await data.wait_accepted()
    assert data_record.accepted and data_record.slot is None
    assert data_record.snapshot is not None
    assert data_record.snapshot.data_valid == 1 and data_record.snapshot.data_ready == 1
    data_after = env.latest_snapshot().tick
    data_handshake = await _first_pipe_handshake(
        env, after_tick=data_after, context="data evict"
    )
    _assert_pipe_fields(
        data_handshake,
        _expected_evict_pipe(
            kind="data",
            addr=0x103,
            vaddr=0x203,
            way_en=0x3,
            clean_only=0,
            probe_id=5,
        ),
        context="data evict first request",
    )
    await env.evict_done(0)
    data_status = await data.wait_completed(timeout_cycles=10)
    assert data_status.completed and not data_status.outstanding
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 2 and final.accepted == 2
    assert final.completed == 2 and final.outstanding == 0


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-EVICT-DONE")
@pytest.mark.asyncio
async def test_evict_probe_done_resp_merged_replay_retries_probe(env):
    """probe=1 evict done_resp merges into the probe path with forced replay=1."""

    await env.pipe_ready(1)
    probe_param, probe_address, probe_data = 2, 0x80, 0b101
    probe = await env.submit_probe(
        param=probe_param,
        address=probe_address,
        data=probe_data,
        uid="api-evict-merge-probe",
    )
    probe_record = await probe.wait_accepted()
    assert probe_record.accepted and probe_record.slot == 0
    probe_after = env.latest_snapshot().tick
    first_handshake = await _first_pipe_handshake(
        env, after_tick=probe_after, context="merged replay probe first request"
    )
    probe_expected = _expected_probe_pipe(
        slot=0, param=probe_param, address=probe_address, data=probe_data
    )
    _assert_pipe_fields(first_handshake, probe_expected, context="probe first request")

    tag = await env.submit_evict(
        "tag",
        addr=0x183,
        vaddr=0x203,
        way_en=0x5,
        clean_only=1,
        probe=1,
        probe_id=0,
        uid="api-evict-merge-tag",
    )
    tag_record = await tag.wait_accepted()
    assert tag_record.accepted and tag_record.slot is None
    tag_after = env.latest_snapshot().tick
    tag_handshake = await _first_pipe_handshake(
        env, after_tick=tag_after, context="merged replay tag evict"
    )
    _assert_pipe_fields(
        tag_handshake,
        _expected_evict_pipe(
            kind="tag",
            addr=0x183,
            vaddr=0x203,
            way_en=0x5,
            clean_only=1,
            probe_id=0,
        ),
        context="tag evict request",
    )
    await env.evict_done(1)
    assert not tag.completed
    done_tick = env.latest_snapshot().tick
    retry_handshake = await _first_pipe_handshake(
        env,
        after_tick=done_tick,
        context="retried probe request",
        max_cycles=24,
    )
    _assert_pipe_fields(retry_handshake, probe_expected, context="retried probe request")
    tag_status = await tag.wait_completed(timeout_cycles=10)
    assert tag_status.completed and not tag_status.outstanding
    probe_status = probe.status()
    assert probe_status.accepted and not probe_status.completed
    assert probe_status.retried == 1

    await env.respond(0, 0)
    status = await probe.wait_completed(timeout_cycles=10)
    assert status.completed and not status.outstanding
    assert status.retried == 1
    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 2 and final.accepted == 2
    assert final.completed == 2 and final.retried == 1
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-EVICT-REQ")
@pytest.mark.asyncio
async def test_evict_way_en_zero_and_aligned_block_fields(env):
    """Legal evict edges: way_en=0 and low-6-bit-zero addresses are forwarded."""

    await env.pipe_ready(1)

    tag = await env.submit_evict(
        "tag",
        addr=0x180,
        vaddr=0x200,
        way_en=0,
        clean_only=0,
        probe=0,
        probe_id=2,
        uid="api-evict-way-zero-tag",
    )
    assert tag.emitted and tag.offered
    tag_record = await tag.wait_accepted()
    assert tag_record.accepted and tag_record.slot is None
    tag_after = env.latest_snapshot().tick
    tag_handshake = await _first_pipe_handshake(
        env, after_tick=tag_after, context="way-en-zero aligned tag evict"
    )
    tag_expected = _expected_evict_pipe(
        kind="tag",
        addr=0x180,
        vaddr=0x200,
        way_en=0,
        clean_only=0,
        probe_id=2,
    )
    _assert_pipe_fields(
        tag_handshake, tag_expected, context="way-en-zero aligned tag evict"
    )
    tag_bits = tag_handshake.pipe_bits()
    assert tag_bits.local_evict == 1 and tag_bits.local_evict_tag == 1
    assert tag_bits.local_evict_way_en == 0
    assert tag_bits.addr == 0x180 and tag_bits.vaddr == 0x200
    assert (tag_bits.addr & 0x3F) == 0 and (tag_bits.vaddr & 0x3F) == 0
    await env.evict_done(1)
    tag_status = await tag.wait_completed(timeout_cycles=10)
    assert tag_status.completed and not tag_status.outstanding

    data = await env.submit_evict(
        "data",
        addr=0x2C5,
        vaddr=0x305,
        way_en=0,
        clean_only=1,
        probe=0,
        probe_id=6,
        uid="api-evict-way-zero-data",
    )
    assert data.emitted and data.offered
    data_record = await data.wait_accepted()
    assert data_record.accepted and data_record.slot is None
    data_after = env.latest_snapshot().tick
    data_handshake = await _first_pipe_handshake(
        env, after_tick=data_after, context="way-en-zero data evict"
    )
    data_expected = _expected_evict_pipe(
        kind="data",
        addr=0x2C5,
        vaddr=0x305,
        way_en=0,
        clean_only=1,
        probe_id=6,
    )
    _assert_pipe_fields(
        data_handshake, data_expected, context="way-en-zero data evict"
    )
    data_bits = data_handshake.pipe_bits()
    assert data_bits.local_evict == 1 and data_bits.local_evict_tag == 0
    assert data_bits.local_evict_way_en == 0
    assert (data_bits.addr & 0x3F) == 0 and (data_bits.vaddr & 0x3F) == 0
    await env.evict_done(0)
    data_status = await data.wait_completed(timeout_cycles=10)
    assert data_status.completed and not data_status.outstanding

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 2 and final.accepted == 2
    assert final.completed == 2 and final.cancelled == 0
    assert final.retried == 0
    assert final.outstanding == 0 and final.pending_offer == 0


@pytest.mark.api
@pytest.mark.scenario("PQ-SCN-EVICT-DONE")
@pytest.mark.asyncio
async def test_evict_done_resp_priority_probe_resp_then_tag_over_data(env):
    """External probe_resp wins over done_resp; tag done_resp wins over data."""

    await env.pipe_ready(0)
    probe_specs = [
        (0, 1, 0x100, 0b010),
        (1, 2, 0x140, 0b011),
        (2, 0, 0x180, 0b100),
    ]
    probes = {}
    expected_probes = {}
    for slot, param, address, data in probe_specs:
        handle = await env.submit_probe(
            param=param, address=address, data=data, uid=f"prio-probe-{slot}"
        )
        record = await handle.wait_accepted()
        assert record.accepted and record.slot == slot
        probes[slot] = handle
        expected_probes[slot] = _expected_probe_pipe(
            slot=slot, param=param, address=address, data=data
        )

    tag = await env.submit_evict(
        "tag",
        addr=0x183,
        vaddr=0x203,
        way_en=0xF,
        clean_only=1,
        probe=1,
        probe_id=0,
        uid="prio-tag",
    )
    assert (await tag.wait_accepted()).accepted
    data_evict = await env.submit_evict(
        "data",
        addr=0x203,
        vaddr=0x303,
        way_en=0x3,
        clean_only=0,
        probe=1,
        probe_id=1,
        uid="prio-data",
    )
    assert (await data_evict.wait_accepted()).accepted
    expected_tag = _expected_evict_pipe(
        kind="tag", addr=0x183, vaddr=0x203, way_en=0xF, clean_only=1, probe_id=0
    )
    expected_data = _expected_evict_pipe(
        kind="data", addr=0x203, vaddr=0x303, way_en=0x3, clean_only=0, probe_id=1
    )

    before_release = env.latest_snapshot().tick
    await env.pipe_ready(1)
    handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=before_release,
        count=5,
        max_cycles=30,
        context="priority initial requests",
    )
    seen = set()
    for handshake in handshakes:
        bits = handshake.pipe_bits()
        if bits.local_evict == 0:
            slot = bits.id & 0x7
            seen.add(("probe", slot))
            _assert_pipe_fields(
                handshake,
                expected_probes[slot],
                context=f"priority initial probe {slot}",
            )
        elif bits.local_evict_tag == 1:
            seen.add(("evict", "tag"))
            _assert_pipe_fields(
                handshake, expected_tag, context="priority initial tag evict"
            )
        else:
            seen.add(("evict", "data"))
            _assert_pipe_fields(
                handshake, expected_data, context="priority initial data evict"
            )
    assert seen == {
        ("probe", 0),
        ("probe", 1),
        ("probe", 2),
        ("evict", "tag"),
        ("evict", "data"),
    }

    # Edge A: tag evict (probe=1) completes its MainPipe request and enters
    # the done_resp wait state.
    await env.evict_done(1)
    assert not tag.completed and not data_evict.completed
    assert not probes[0].completed and not probes[1].completed
    assert not probes[2].completed

    # Edge B: external probe_resp for slot 2 arrives in the same cycle as the
    # data evict_done.  probe_resp takes priority over the pending tag
    # done_resp, and the data entry moves to done_resp wait.
    await asyncio.gather(env.evict_done(0), env.respond(2, 0))
    assert probes[2].completed and not probes[0].completed and not probes[1].completed
    assert not tag.completed and not data_evict.completed

    # Edge C: with no external response, both tag and data done_resp are
    # pending; tag wins priority, completes, and forces replay=1 on slot 0.
    await env.wait_cycles(1)
    assert tag.completed and not data_evict.completed
    assert probes[0].status().retried == 1 and not probes[0].completed
    assert probes[1].status().retried == 0 and not probes[1].completed
    assert env.latest_snapshot().pipe_valid == 0, "data evict still holds retry_ready=0"

    # Edge D: data done_resp then merges and forces replay=1 on slot 1.
    await env.wait_cycles(1)
    assert data_evict.completed
    assert probes[1].status().retried == 1 and not probes[1].completed
    assert tag.completed and probes[2].completed

    retry_tick = env.latest_snapshot().tick
    retry_handshakes = await _collect_pipe_handshakes(
        env,
        after_tick=retry_tick,
        count=2,
        max_cycles=20,
        context="priority forced replay resends",
    )
    retried_slots = []
    for handshake in retry_handshakes:
        slot = handshake.pipe_bits().id & 0x7
        assert handshake.pipe_bits().local_evict == 0
        retried_slots.append(slot)
        _assert_pipe_fields(
            handshake,
            expected_probes[slot],
            context=f"priority forced replay slot {slot}",
        )
    assert sorted(retried_slots) == [0, 1]

    await env.respond(0, 0)
    await env.respond(1, 0)
    for slot in (0, 1):
        status = await probes[slot].wait_completed(timeout_cycles=10)
        assert status.completed and not status.outstanding
        assert status.retried == 1
    assert (await tag.wait_completed(timeout_cycles=10)).completed
    assert (await data_evict.wait_completed(timeout_cycles=10)).completed

    final = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert final.settled
    assert final.offered == 5 and final.accepted == 5
    assert final.completed == 5 and final.cancelled == 0
    assert final.retried == 2
    assert final.outstanding == 0 and final.pending_offer == 0
