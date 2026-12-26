"""Scenario tests for active DCache verification-spec scenarios.

Each test is linked to its real scenario ID from
`ut_project/docs/spec/verification/DCache.md` with
`@pytest.mark.scenario(...)`.  The docstrings state the legal stimulus,
independent expected result, oracle source and bounded completion obligation
defined by that specification.

S-RST-IDLE, S-LOAD-BASIC and S-LOAD-MASK are implemented in
`test_basic_api.py` and are intentionally not duplicated here.

The remaining active scenarios are implemented in Check-reported batches.
Scenarios whose legal domain or expected behaviour is still an open
specification gap keep that gap explicit (for example with
`@pytest.mark.uncertain`) and never turn an unconfirmed behaviour into a
confirmed expectation.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import pytest

from transactions import (
    AtomicRequest,
    CMORequest,
    L2GrantData,
    L2ReleaseAck,
    LoadRequest,
    PrefetchRequest,
    ProbeRequest,
    StoreRequest,
)

# TagSRAMBank performs a 256-cycle post-reset tag sweep (rst_cnt[8]) before
# normal tag read/write requests are serviced.  Waiting this bounded settling
# window is an inferred precondition (DC-R-001 admission window is open).
RESET_SETTLE_CYCLES = 260
# Bounded window allowed for an L2 GrantData refill write to land.
REFILL_WINDOW_CYCLES = 20
# Candidate response beat for the load pipeline (s2 data/miss fields).
RESPONSE_OFFSET = 2


def _line_pattern(seed: int) -> int:
    """Return a 64B line with 64 distinct bytes (little-endian 512-bit value)."""

    raw = bytes((seed + index * 37) & 0xFF for index in range(64))
    assert len(set(raw)) == 64
    return int.from_bytes(raw, "little")


def _merge_store_line(line_value: int, store_data: int, mask64: int) -> int:
    """Apply a 64-bit byte mask to a 512-bit line value independently."""

    merged = line_value
    for index in range(64):
        if (mask64 >> index) & 1:
            byte_mask = 0xFF << (8 * index)
            merged = (merged & ~byte_mask) | (store_data & byte_mask)
    return merged


def _snapshot_at(env, cycle: int):
    for snapshot in reversed(env.snapshots()):
        if snapshot.cycle == cycle:
            return snapshot
    raise AssertionError(f"no recorded monitor snapshot at cycle {cycle}")


async def _reset_and_settle(env):
    released = await env.reset(cycles=4, release_cycles=2)
    for snapshot in env.snapshots():
        env.checker.check_outputs_known(snapshot)
    env.checker.check_reset_idle(released)
    await env.advance(RESET_SETTLE_CYCLES)
    settled = env.last_snapshot
    assert settled is not None
    env.checker.check_reset_idle(settled)
    return settled


async def _fill_line(env, *, address: int, line_data: int, uid: int, lane: int = 0):
    request = LoadRequest.minimal(address=address, lane=lane, uid=uid)
    receipt = await env.send_load(request)
    assert receipt.accepted
    assert receipt.kind == "load" and receipt.uid == uid and receipt.lane == lane
    assert receipt.offered_cycle <= receipt.accepted_cycle
    observation = await env.wait_for_l2_a_request(timeout_cycles=32)
    env.check_l2_a_request(
        observation,
        request,
        expected_channel=(address >> 6) & 1,
        context=f"l2-a-request uid={uid}",
    )
    await env.advance(1)
    miss_snapshot = _snapshot_at(env, receipt.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        miss_snapshot,
        {f"io_lsu_load_{lane}_resp_bits_miss": 1},
        context=f"cold-miss-first-response uid={uid}",
    )
    env.record_response(
        ("load", uid), cycle=miss_snapshot.cycle, detail="cold miss response"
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
    env.complete_obligation(("load", uid))
    return observation


async def _hit_load(env, *, address: int, mask: int, uid: int, lane: int = 0):
    request = LoadRequest.minimal(address=address, lane=lane, mask=mask, uid=uid)
    receipt = await env.send_load(request)
    assert receipt.accepted
    assert receipt.kind == "load" and receipt.uid == uid and receipt.lane == lane
    advanced = await env.advance(RESPONSE_OFFSET)
    response = advanced[-1]
    assert response.cycle == receipt.accepted_cycle + RESPONSE_OFFSET
    env.checker.check_fields(
        response,
        {f"io_lsu_load_{lane}_resp_bits_miss": 0},
        context=f"hit-response uid={uid} mask={mask:#06x}",
    )
    compared = env.check_load_response(
        response,
        lane=lane,
        address=address,
        mask=mask,
        context=f"load-response uid={uid} mask={mask:#06x}",
    )
    env.record_response(
        ("load", uid),
        cycle=response.cycle,
        detail=f"mask={mask:#06x} compared={compared:#034x}",
    )
    env.complete_obligation(("load", uid), cycle=response.cycle)
    return compared


async def _wait_for_snapshot(
    env,
    predicate,
    *,
    min_cycle: int,
    timeout_cycles: int,
    context: str,
):
    checked = min_cycle - 1
    for _ in range(timeout_cycles + 1):
        for snap in env.snapshots():
            if snap.cycle > checked and predicate(snap):
                return snap
        checked = env.monitor.cycle
        await env.advance(1)
    raise AssertionError(
        f"{context}: expected snapshot not observed within {timeout_cycles} cycles"
    )


async def _store_and_wait_response(env, request: StoreRequest, *, timeout_cycles: int = 40):
    receipt = await env.send_store(request)
    assert receipt.accepted
    snap = await _wait_for_snapshot(
        env,
        lambda s: s.u("io_lsu_store_main_pipe_hit_resp_valid") == 1
        or s.u("io_lsu_store_replay_resp_valid") == 1,
        min_cycle=receipt.accepted_cycle,
        timeout_cycles=timeout_cycles,
        context=f"store-response uid={request.uid}",
    )
    if snap.u("io_lsu_store_main_pipe_hit_resp_valid") == 1:
        env.checker.check_fields(
            snap,
            {"io_lsu_store_main_pipe_hit_resp_bits_id": request.id},
            context=f"store-hit-id uid={request.uid}",
        )
        env.record_response(("store", receipt.uid), cycle=snap.cycle, detail="hit_resp")
        env.complete_obligation(("store", receipt.uid), cycle=snap.cycle)
        return snap, "hit"
    env.checker.check_fields(
        snap,
        {"io_lsu_store_replay_resp_bits_id": request.id},
        context=f"store-replay-id uid={request.uid}",
    )
    env.record_response(("store", receipt.uid), cycle=snap.cycle, detail="replay_resp")
    env.complete_obligation(("store", receipt.uid), cycle=snap.cycle)
    return snap, "replay"


async def _collect_store_responses(
    env, request_receipts, *, timeout_cycles: int = 80
):
    """Wait for store hit/replay responses matched by request id.

    Each request gets its obligation recorded/responded/completed once on the
    first matching response beat.  Returns a map id -> (kind, snapshot).
    """

    pending = {req.id: (req, receipt) for req, receipt in request_receipts}
    found = {}
    checked = min(receipt.accepted_cycle for _, receipt in request_receipts) - 1
    for _ in range(timeout_cycles + 1):
        for snap in env.snapshots():
            if snap.cycle <= checked:
                continue
            if snap.u("io_lsu_store_main_pipe_hit_resp_valid") == 1:
                rid = snap.u("io_lsu_store_main_pipe_hit_resp_bits_id")
                if rid in pending and rid not in found:
                    found[rid] = ("hit", snap)
            if snap.u("io_lsu_store_replay_resp_valid") == 1:
                rid = snap.u("io_lsu_store_replay_resp_bits_id")
                if rid in pending and rid not in found:
                    found[rid] = ("replay", snap)
        checked = env.monitor.cycle
        if len(found) == len(pending):
            break
        await env.advance(1)
    else:
        missing = sorted(set(pending) - set(found))
        raise AssertionError(
            f"store responses not observed within {timeout_cycles} cycles: "
            f"missing ids={missing}"
        )
    for rid, (kind, snap) in found.items():
        req, receipt = pending[rid]
        env.record_response(("store", receipt.uid), cycle=snap.cycle, detail=kind)
        env.complete_obligation(("store", receipt.uid), cycle=snap.cycle)
    return found


@dataclass
class _AObservation:
    channel: int
    cycle: int
    opcode: int
    param: int
    size: int
    address: int
    source: int
    snapshot: Any


def _a_handshakes(snap):
    found = []
    for ch in (0, 1):
        prefix = f"auto_client_nodes_out_{ch}_a_"
        if snap.u(prefix + "valid") == 1 and snap.u(prefix + "ready") == 1:
            found.append(
                _AObservation(
                    channel=ch,
                    cycle=snap.cycle,
                    opcode=snap.u(prefix + "bits_opcode"),
                    param=snap.u(prefix + "bits_param"),
                    size=snap.u(prefix + "bits_size"),
                    address=snap.u(prefix + "bits_address"),
                    source=snap.u(prefix + "bits_source"),
                    snapshot=snap,
                )
            )
    return found


def _c_handshakes(snap):
    found = []
    for ch in (0, 1):
        prefix = f"auto_client_nodes_out_{ch}_c_"
        if snap.u(prefix + "valid") == 1 and snap.u(prefix + "ready") == 1:
            found.append(
                (
                    ch,
                    snap.u(prefix + "bits_opcode"),
                    snap.u(prefix + "bits_address"),
                    snap.u(prefix + "bits_source"),
                    snap.u(prefix + "bits_data"),
                    snap,
                )
            )
    return found




async def _evict_release_scenario(
    env,
    *,
    lines,
    new_line_data: int,
    uid_load: int,
    uid_readback: int,
    expect_dirty: bool,
):
    """Run the 5th-line miss, C release, D Ack, refill and readback."""

    request = LoadRequest.minimal(address=lines[4], uid=uid_load)
    receipt = await env.send_load(request)
    assert receipt.accepted
    accepted = receipt.accepted_cycle
    checked = accepted - 1
    pending_a = []
    served_addresses = set()
    c_events = []
    ack_sent = False
    miss_snapshot = None
    needed_beats = 2 if expect_dirty else 1

    for _ in range(200):
        for obs, addr in list(pending_a):
            if env.monitor.cycle >= obs.cycle + 1:
                req_for_addr = LoadRequest.minimal(
                    address=addr,
                    uid=uid_load if addr == lines[4] else uid_readback,
                )
                env.check_l2_a_request(
                    obs,
                    req_for_addr,
                    expected_channel=(addr >> 6) & 1,
                    expected_opcode=6,
                    context=f"evict-A addr={addr:#x}",
                )
                bit5 = (addr >> 5) & 1
                grant = L2GrantData(
                    channel=obs.channel,
                    source=obs.source,
                    data=new_line_data,
                    echo0=bit5,
                    echo1=bit5 ^ 1,
                )
                events = await env.send_grant_data(grant, line_address=addr)
                assert len(events) == 2
                served_addresses.add(addr)
                pending_a.remove((obs, addr))
        if len(c_events) >= needed_beats and not ack_sent:
            first_ch, first_op, first_addr, first_src, first_data, _ = c_events[0]
            assert first_addr in lines[:4], (
                f"victim {first_addr:#x} not in prior resident set "
                f"{[hex(x) for x in lines[:4]]}"
            )
            assert first_addr != lines[4]
            assert 0x11 <= first_src <= 0x22, (
                f"victim source {first_src:#x} out of range"
            )
            if expect_dirty:
                assert first_op == 7, (
                    f"dirty victim opcode {first_op} != ReleaseData(7)"
                )
                assert len(c_events) == 2
                beats = [event[4] for event in c_events[:2]]
                expected_line = env.checker.memory.read_window(first_addr, 64)
                low = expected_line & ((1 << 256) - 1)
                high = (expected_line >> 256) & ((1 << 256) - 1)
                assert beats == [low, high], (
                    f"victim data mismatch: beats={[hex(x) for x in beats]} "
                    f"expected={[hex(low), hex(high)]}"
                )
            else:
                assert first_op == 6, (
                    f"clean victim opcode {first_op} != Release(6)"
                )
                assert len(c_events) == 1
            await env.send_release_ack(
                L2ReleaseAck(channel=first_ch, source=first_src)
            )
            ack_sent = True

        for snap in env.snapshots():
            if snap.cycle <= checked:
                continue
            checked = snap.cycle
            if snap.cycle == accepted + RESPONSE_OFFSET and miss_snapshot is None:
                env.checker.check_fields(
                    snap,
                    {"io_lsu_load_0_resp_bits_miss": 1},
                    context=f"evict-new-miss uid={uid_load}",
                )
                env.record_response(
                    ("load", uid_load),
                    cycle=snap.cycle,
                    detail="cold miss response",
                )
                miss_snapshot = snap
            for obs in _a_handshakes(snap):
                if obs.address not in served_addresses and not any(
                    existing[1] == obs.address for existing in pending_a
                ):
                    pending_a.append((obs, obs.address))
            for event in _c_handshakes(snap):
                c_events.append(event)

        if (
            miss_snapshot is not None
            and ack_sent
            and not pending_a
            and len(c_events) >= needed_beats
            and served_addresses == {lines[4]}
        ):
            break
        await env.advance(1)
    else:
        raise AssertionError(
            f"evict scenario incomplete: miss={miss_snapshot is not None} "
            f"ack={ack_sent} c_events={len(c_events)} pending={len(pending_a)} "
            f"served={sorted(served_addresses)}"
        )

    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("load", uid_load))
    compared = await _hit_load(env, address=lines[4], mask=0xFFFF, uid=uid_readback)
    expected = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(lines[4], 16), 0xFFFF
    )
    assert compared == expected, (
        f"new-line readback {compared:#034x} != {expected:#034x}"
    )
    return c_events


@pytest.mark.scenario("S-LOAD-LANE")
async def test_load_lane_independent(env):
    """S-LOAD-LANE (DC-R-004): 3-lane independent legal loads.

    Legal stimulus: after reset/preheat, LSU drives legal loads on
    io_lsu_load_0/1/2 at the same or adjacent clock edges (different cache
    lines or parallel banks), holding each req_valid until the real
    req_valid && req_ready handshake; L2 manager returns GrantData for any
    required miss.
    Independent expected: each lane is accepted independently and returns the
    bytes selected by its own address/mask (O-BYTE); one lane's valid or
    response must not corrupt another lane's data or handshake; no unrequested
    extra response.
    Completion: all three lanes show a real handshake and response snapshot,
    per-lane mask-selected bytes are compared and every issued request is
    settled within a bounded window.
    """

    await _reset_and_settle(env)

    line_specs = [
        (0, 0x1000, _line_pattern(0x11), 0x00FF, 120),
        (1, 0x2000, _line_pattern(0x53), 0x0F00, 121),
        (2, 0x3000, _line_pattern(0xA7), 0xC000, 122),
    ]
    for lane, address, line_data, mask, uid in line_specs:
        await _fill_line(env, address=address, line_data=line_data, uid=uid)

    requests = [
        LoadRequest.minimal(address=address, lane=lane, mask=mask, uid=uid + 10)
        for lane, address, line_data, mask, uid in line_specs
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

    for (lane, address, line_data, mask, uid), req, receipt in zip(
        line_specs, requests, receipts
    ):
        response = _snapshot_at(env, receipt.accepted_cycle + RESPONSE_OFFSET)
        env.checker.check_fields(
            response,
            {f"io_lsu_load_{lane}_resp_bits_miss": 0},
            context=f"lane{lane}-hit uid={req.uid}",
        )
        compared = env.check_load_response(
            response,
            lane=lane,
            address=address,
            mask=mask,
            context=f"lane{lane}-load-response uid={req.uid}",
        )
        expected = env.checker.memory.mask_window(line_data, mask)
        assert compared == expected, (
            f"lane{lane}: compared={compared:#034x} expected={expected:#034x}"
        )
        env.record_response(
            ("load", req.uid),
            cycle=response.cycle,
            detail=f"lane{lane} mask={mask:#06x}",
        )
        env.complete_obligation(("load", req.uid), cycle=response.cycle)

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.uncertain(
    reason="same-beat conflict legal domain and arbitration semantics are "
    "unconfirmed (DC-R-004); candidate conflict outputs are recorded as a gap",
    reference="ut_project/docs/spec/verification/DCache.md#S-LOAD-CONFLICT",
)
@pytest.mark.scenario("S-LOAD-CONFLICT")
async def test_load_conflict_same_line_or_bank(env):
    """S-LOAD-CONFLICT (DC-R-004): same-beat same-line/same-bank load conflict.

    Legal stimulus: after reset/preheat, LSU drives legal loads to the same
    cache line or same bank on io_lsu_load_0/1 (and optionally _2) in the same
    clock cycle, holding each req_valid until handshake, with L2 responses for
    corresponding misses.
    Independent expected: candidate observation of
    io_lsu_load_N_s2_bank_conflict, s2_rr_bank_conflict, s2_mq_nack and each
    lane response; unresolved conflict arbitration (DC-R-004 inferred) is a
    specification gap and no priority may be assumed as contract.
    Completion: requires owner confirmation of legal same-beat conflict
    combinations and arbitration semantics before comparing responses and
    checking no request loss/duplicate response; gap must remain recorded.
    """

    await _reset_and_settle(env)

    address = 0x4000
    line_data = _line_pattern(0x29)
    await _fill_line(env, address=address, line_data=line_data, uid=960)

    request0 = LoadRequest.minimal(address=address, lane=0, mask=0x00FF, uid=961)
    request1 = LoadRequest.minimal(address=address, lane=1, mask=0xFF00, uid=962)
    start_cycle = env.monitor.cycle
    receipts = await asyncio.gather(
        env.send_load(request0), env.send_load(request1)
    )
    for request, receipt in zip((request0, request1), receipts):
        assert receipt.accepted
        assert (
            receipt.kind == "load"
            and receipt.uid == request.uid
            and receipt.lane == request.lane
        )

    conflict_pins = (
        "io_lsu_load_0_s2_bank_conflict",
        "io_lsu_load_0_s2_rr_bank_conflict",
        "io_lsu_load_0_s2_mq_nack",
        "io_lsu_load_1_s2_bank_conflict",
        "io_lsu_load_1_s2_rr_bank_conflict",
        "io_lsu_load_1_s2_mq_nack",
    )
    conflict_observed = {pin: [] for pin in conflict_pins}
    await env.advance(6)
    for snap in env.snapshots():
        if snap.cycle <= start_cycle:
            continue
        env.checker.check_outputs_known(snap)
        for pin in conflict_pins:
            if snap.u(pin) == 1:
                conflict_observed[pin].append(snap.cycle)
    print(f"LOAD-CONFLICT candidate conflict pins: {conflict_observed}")

    # Conflict arbitration is an open specification gap (DC-R-004).  Record
    # the legal same-beat stimulus and candidate outputs, and explicitly close
    # the ledger as unconfirmed instead of inventing a priority/response rule.
    for request in (request0, request1):
        env.cancel_obligation(
            ("load", request.uid),
            detail="DC-R-004 conflict arbitration gap; candidate outputs recorded",
        )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.uncertain(
    reason="s1_kill/s2_kill legal beat and cancellation contract are unconfirmed "
    "(DC-R-016); only the no-kill legal boundary is exercised",
    reference="ut_project/docs/spec/verification/DCache.md#S-LOAD-KILL",
)
@pytest.mark.scenario("S-LOAD-KILL")
async def test_load_kill_s1_s2(env):
    """S-LOAD-KILL (DC-R-016): legal s1_kill/s2_kill beat and cancel effect.

    Legal stimulus: after reset, LSU issues a legal load through the real
    io_lsu_load_0_req handshake and drives io_lsu_load_0_s1_kill /
    io_lsu_load_0_s2_kill on the candidate s1/s2 beats only within the legal
    kill beats to be confirmed by the owner; unconfirmed beats are not used as
    normal stimuli.
    Independent expected: per confirmed kill contract, s1_kill cancels the
    corresponding response and s2_kill cancels the corresponding miss without
    side effects on later unrelated transactions; candidate expectation (s1
    clears s2_valid, s2 cancels miss) is not yet confirmed.
    Completion: after owner confirms kill beats and expectations, verify the
    killed request has no response/extra side effect while a subsequent legal
    request completes normally; current legal boundary is recorded with gap.
    """

    await _reset_and_settle(env)

    address = 0x4800
    line_data = _line_pattern(0x44)
    await _fill_line(env, address=address, line_data=line_data, uid=950)

    # Legal boundary exercised: the no-kill baseline with candidate s1/s2 kill
    # inputs left deasserted.  The kill beat window and cancellation contract
    # remain an open gap (DC-R-016), so no unconfirmed kill beat is driven as a
    # normal stimulus and no confirmed cancellation assertion is made.
    request = LoadRequest.minimal(address=address, mask=0x00FF, uid=951)
    receipt = await env.send_load(request)
    assert receipt.accepted
    advanced = await env.advance(RESPONSE_OFFSET)
    response = advanced[-1]
    env.checker.check_fields(
        response,
        {"io_lsu_load_0_resp_bits_miss": 0},
        context="load-kill baseline hit miss",
    )
    compared = env.check_load_response(
        response,
        lane=0,
        address=address,
        mask=0x00FF,
        context="load-kill baseline data",
    )
    expected = env.checker.memory.mask_window(line_data, 0x00FF)
    assert compared == expected
    for snap in env.snapshots():
        if snap.cycle >= receipt.accepted_cycle:
            assert snap.u("io_lsu_load_0_s1_kill") == 0
            assert snap.u("io_lsu_load_0_s2_kill") == 0
    env.record_response(("load", 951), cycle=response.cycle, detail="no-kill baseline")
    env.complete_obligation(("load", 951), cycle=response.cycle)
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-MISS-LOAD")
async def test_miss_load_acquire_grantdata_two_beats(env):
    """S-MISS-LOAD (DC-R-005): cold load miss AcquireBlock/GrantData refill.

    Legal stimulus: after reset, LSU issues a legal load to an uncached line
    and completes the real req_valid && req_ready handshake; the environment
    L2 manager accepts AcquireBlock on auto_client_nodes_out_0/1_a_valid &&
    a_ready and returns the two GrantData beats on d_valid && d_ready.
    Independent expected: A channel emits AcquireBlock(opcode=6, size=6) for
    the target line with source in 0..15; the two D GrantData beats are
    accepted/assembled so the refilled line replays with mask-selected bytes
    matching O-BYTE and the independent returned row; no duplicate miss
    response. Opcode/size/source/beat completion remains DC-R-005 inferred.
    Completion: observe A request and two D handshakes, sample and compare the
    replayed load response mask-selected bytes, and settle all miss/A
    obligations within a bounded window.
    """

    await _reset_and_settle(env)

    address = 0x4000
    line_data = _line_pattern(0x3C)
    request = LoadRequest.minimal(address=address, uid=1000)
    receipt = await env.send_load(request)
    assert receipt.accepted
    assert receipt.kind == "load" and receipt.uid == 1000
    observation = await env.wait_for_l2_a_request(timeout_cycles=32)
    env.check_l2_a_request(
        observation,
        request,
        expected_channel=(address >> 6) & 1,
        expected_opcode=6,
        context="miss-load-A uid=1000",
    )
    assert observation.opcode == 6, f"A opcode {observation.opcode} != AcquireBlock(6)"
    assert observation.size == 6, f"A size {observation.size} != 6"
    assert 0 <= observation.source <= 15, (
        f"A source {observation.source} out of identity range 0..15"
    )
    await env.advance(1)
    miss_snapshot = _snapshot_at(env, receipt.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        miss_snapshot,
        {"io_lsu_load_0_resp_bits_miss": 1},
        context="miss-load-first-miss uid=1000",
    )
    env.record_response(
        ("load", 1000), cycle=miss_snapshot.cycle, detail="cold miss response"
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
    assert len(events) == 2, "GrantData must complete two D-channel handshakes"
    for index, event in enumerate(events):
        assert event is not None, f"missing D beat {index} handshake record"
    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("load", 1000), cycle=miss_snapshot.cycle)

    # Both 256-bit beats must be assembled: read low and high 8-byte windows.
    for mask, uid in ((0x00FF, 1001), (0xFF00, 1002)):
        compared = await _hit_load(env, address=address, mask=mask, uid=uid)
        expected = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), mask
        )
        assert compared == expected, (
            f"miss-load readback mask={mask:#06x}: "
            f"{compared:#034x} != {expected:#034x}"
        )
        assert compared == env.checker.memory.mask_window(line_data, mask)

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-STORE-MISS")
async def test_store_miss_full_overwrite_vs_partial_mask(env):
    """S-STORE-MISS (DC-R-006): full-mask vs partial-mask store miss.

    Legal stimulus: after reset, LSU handshakes store misses on
    io_lsu_store_req_valid && io_lsu_store_req_ready: one with all 64 mask bits
    set (full-line overwrite) and another with a partial mask; L2 manager
    returns required GrantData/Grant on A/D handshakes.
    Independent expected: the all-1 mask store miss issues AcquirePerm
    (opcode=7) and the partial-mask store miss issues AcquireBlock(opcode=6) on
    A; after refill the store bytes merge/overwrite per the independent byte
    ledger and a following load reads back the same bytes; unconfirmed
    grow/param combinations are not asserted.
    Completion: observe both store-miss A opcode/address/source handshakes,
    necessary D completion and store responses, then compare a load readback
    byte-by-byte and settle all transactions; retain grow/param and beat gaps.
    """

    await _reset_and_settle(env)

    cases = (
        (
            "full",
            0x9000,
            _line_pattern(0xB1),
            (1 << 64) - 1,
            7,
            _line_pattern(0x91),
            2200,
            5,
        ),
        (
            "partial",
            0x9040,
            _line_pattern(0xD3),
            0x00FF,
            6,
            _line_pattern(0xA7),
            2210,
            6,
        ),
    )
    for (
        label,
        address,
        store_data,
        mask,
        expected_opcode,
        line_data,
        uid,
        store_id,
    ) in cases:
        request = StoreRequest.minimal(
            address=address, data=store_data, mask=mask, id=store_id, uid=uid
        )
        receipt = await env.send_store(request)
        assert receipt.accepted
        observation = await env.wait_for_l2_a_request(timeout_cycles=64)
        env.check_l2_a_request(
            observation,
            request,
            expected_channel=(address >> 6) & 1,
            expected_opcode=expected_opcode,
            context=f"store-miss-A {label} uid={uid}",
        )
        assert observation.opcode == expected_opcode, (
            f"store-miss {label}: A opcode {observation.opcode} != "
            f"{expected_opcode}"
        )
        assert 0 <= observation.source <= 15, (
            f"store-miss {label}: A source {observation.source} out of 0..15"
        )
        # param/grow encodings remain DC-R-006 inferred gap: record raw value.
        print(
            f"STORE-MISS {label}: A opcode={observation.opcode} "
            f"param={observation.param} size={observation.size} "
            f"channel={observation.channel} source={observation.source}"
        )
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
        assert len(events) == 2, "store-miss refill must complete two D beats"
        # send_grant_data installs the returned line in the independent byte
        # ledger; re-apply the accepted store to keep refill-then-store order.
        env.checker.memory.apply_store(address, store_data, mask)
        await env.advance(REFILL_WINDOW_CYCLES)
        found = await _collect_store_responses(env, [(request, receipt)])
        kind, resp_snap = found[store_id]
        print(
            f"STORE-MISS {label}: store response kind={kind} "
            f"cycle={resp_snap.cycle} id={store_id}"
        )

        readback = await _hit_load(env, address=address, mask=0xFFFF, uid=uid + 1)
        expected_mem = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), 0xFFFF
        )
        assert readback == expected_mem, (
            f"store-miss {label}: readback {readback:#034x} != "
            f"ledger {expected_mem:#034x}"
        )
        if label == "full":
            assert readback == env.checker.memory.mask_window(store_data, 0xFFFF)
        else:
            expected_line = _merge_store_line(line_data, store_data, mask)
            assert readback == env.checker.memory.mask_window(expected_line, 0xFFFF), (
                f"store-miss partial merge mismatch: {readback:#034x} != "
                f"{env.checker.memory.mask_window(expected_line, 0xFFFF):#034x}"
            )

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-MISS-CH")
async def test_miss_channel_selection_paddr_bit6(env):
    """S-MISS-CH (DC-R-007): paddr[6] selects L2 channel, backpressure recovery.

    Legal stimulus: after reset, LSU issues legal load misses to addresses with
    paddr[6]=0 and paddr[6]=1; the environment L2 manager accepts A requests
    independently on each channel and returns D GrantData, with optional
    backpressure applied to one channel before recovery.
    Independent expected: per the channel-selection candidate model,
    paddr[6]=0 Acquire uses auto_client_nodes_out_0_a and paddr[6]=1 uses
    auto_client_nodes_out_1_a; both channels complete GrantData/refill and
    return correct bytes; backpressure on one channel must not lose responses
    from the other. address[6] selection is DC-R-007 inferred.
    Completion: observe real A handshakes on both channels, D completion and
    load response comparisons with channel/address identity matched, and all
    transactions settled after backpressure recovery within a bounded window.
    """

    await _reset_and_settle(env)

    addr0 = 0x4100  # paddr[6] = 0 -> channel 0
    addr1 = 0x4140  # paddr[6] = 1 -> channel 1
    line0 = _line_pattern(0x21)
    line1 = _line_pattern(0x42)

    # Backpressure channel 0 A acceptance, then issue miss 0 on lane 0.
    env.set_l2_ready(0, a=0)
    req0 = LoadRequest.minimal(address=addr0, lane=0, uid=1100)
    receipt0 = await env.send_load(req0)
    assert receipt0.accepted

    held = await _wait_for_snapshot(
        env,
        lambda s: s.u("auto_client_nodes_out_0_a_valid") == 1
        and s.u("auto_client_nodes_out_0_a_ready") == 0,
        min_cycle=receipt0.accepted_cycle,
        timeout_cycles=32,
        context="miss-ch blocked channel0 A offer",
    )
    env.checker.check_outputs_known(held)

    # While channel 0 is backpressured, issue the channel-1 miss on lane 1.
    req1 = LoadRequest.minimal(address=addr1, lane=1, uid=1101)
    receipt1 = await env.send_load(req1)
    assert receipt1.accepted
    obs1 = await env.wait_for_l2_a_request(channel=1, timeout_cycles=32)
    env.check_l2_a_request(
        obs1,
        req1,
        expected_channel=1,
        expected_opcode=6,
        context="miss-ch A channel1 uid=1101",
    )

    # Record/check the cold miss responses at the candidate s2 beat.
    miss0 = _snapshot_at(env, receipt0.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        miss0,
        {"io_lsu_load_0_resp_bits_miss": 1},
        context="miss-ch channel0 first miss uid=1100",
    )
    env.record_response(
        ("load", 1100), cycle=miss0.cycle, detail="channel0 cold miss response"
    )
    miss1 = _snapshot_at(env, receipt1.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        miss1,
        {"io_lsu_load_1_resp_bits_miss": 1},
        context="miss-ch channel1 first miss uid=1101",
    )
    env.record_response(
        ("load", 1101), cycle=miss1.cycle, detail="channel1 cold miss response"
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
    env.complete_obligation(("load", 1101), cycle=miss1.cycle)
    compared1 = await _hit_load(
        env, address=addr1, lane=1, mask=0xFFFF, uid=1102
    )
    expected1 = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(addr1, 16), 0xFFFF
    )
    assert compared1 == expected1
    assert compared1 == env.checker.memory.mask_window(line1, 0xFFFF)

    # Release channel 0 backpressure; its held A request must complete.
    env.set_l2_ready(0, a=1)
    obs0 = await env.wait_for_l2_a_request(channel=0, timeout_cycles=32)
    env.check_l2_a_request(
        obs0,
        req0,
        expected_channel=0,
        expected_opcode=6,
        context="miss-ch A channel0 uid=1100",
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
    env.complete_obligation(("load", 1100), cycle=miss0.cycle)
    compared0 = await _hit_load(env, address=addr0, mask=0xFFFF, uid=1103)
    expected0 = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(addr0, 16), 0xFFFF
    )
    assert compared0 == expected0
    assert compared0 == env.checker.memory.mask_window(line0, 0xFFFF)

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-PREFETCH")
async def test_prefetch_handshake_row_install_and_demand_load(env):
    """S-PREFETCH (DC-R-008): prefetch handshake, row install, demand readback.

    Legal stimulus: after reset, upstream completes the
    io_prefetch_req_valid && io_prefetch_req_ready handshake with a legal
    aligned paddr/vaddr and a to-be-confirmed pf_source_value; the L2 manager
    returns target-line GrantData over A/D; LSU then issues a demand load to
    the same line and reads the response after its real req handshake.
    Independent expected: prefetch is accepted and installs the target line via
    miss/refill, and the demand load reads mask-selected bytes matching O-BYTE;
    meta_prefetch echo, pf_source encoding, clear value and CounterFilter
    suppression remain pending owner confirmation (OBS-11) and are not hard
    coded as expected.
    Completion: observe prefetch request handshake, matching A/D refill and
    demand-load byte comparison, record raw meta_prefetch values, and keep
    encoding-related checks as gap rather than confirmed expectations.
    """

    await _reset_and_settle(env)

    address = 0x6000
    line_data = _line_pattern(0x6D)
    # Candidate pf_source=2 (STRIDE from historical L1PrefetchInterface);
    # encoding remains OBS-11 gap and is recorded, not asserted as contract.
    source_value = 2
    request = PrefetchRequest(
        paddr=address,
        vaddr=address,
        pf_source_value=source_value,
        uid=1200,
    )
    receipt = await env.send_prefetch(request)
    assert receipt.accepted
    assert receipt.kind == "prefetch" and receipt.uid == 1200
    env.record_response(
        ("prefetch", 1200),
        cycle=receipt.accepted_cycle,
        detail=f"prefetch accepted pf_source={source_value}",
    )

    observation = await env.wait_for_l2_a_request(timeout_cycles=64)
    env.check_l2_a_request(
        observation,
        request,
        expected_channel=(address >> 6) & 1,
        expected_opcode=6,
        context="prefetch-A uid=1200",
    )
    assert 0 <= observation.source <= 15, (
        f"prefetch A source {observation.source} out of 0..15"
    )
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
    env.complete_obligation(("prefetch", 1200), cycle=receipt.accepted_cycle)

    # Demand load to the prefetched line must hit and return the exact bytes.
    demand = LoadRequest.minimal(address=address, mask=0xFFFF, uid=1201)
    demand_receipt = await env.send_load(demand)
    assert demand_receipt.accepted
    await env.advance(RESPONSE_OFFSET)
    response = _snapshot_at(
        env, demand_receipt.accepted_cycle + RESPONSE_OFFSET
    )
    env.checker.check_fields(
        response,
        {"io_lsu_load_0_resp_bits_miss": 0},
        context="prefetch-demand-hit uid=1201",
    )
    compared = env.check_load_response(
        response,
        lane=0,
        address=address,
        mask=0xFFFF,
        context="prefetch-demand-data uid=1201",
    )
    expected = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(address, 16), 0xFFFF
    )
    assert compared == expected
    assert compared == env.checker.memory.mask_window(line_data, 0xFFFF)
    print(
        "PREFETCH meta_prefetch raw="
        f"{response.u('io_lsu_load_0_resp_bits_meta_prefetch')} "
        f"pf_source_value={source_value}"
    )
    env.record_response(
        ("load", 1201),
        cycle=response.cycle,
        detail=f"demand hit, raw meta_prefetch="
        f"{response.u('io_lsu_load_0_resp_bits_meta_prefetch')}",
    )
    env.complete_obligation(("load", 1201), cycle=response.cycle)

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-STORE-HIT")
async def test_store_hit_mask_update_and_load_readback(env):
    """S-STORE-HIT (DC-R-009): resident store hit updates masked bytes.

    Legal stimulus: after reset, first make the target line resident via
    load/refill, then LSU completes a store-hit handshake on
    io_lsu_store_req_valid && io_lsu_store_req_ready driving data/mask/addr/
    vaddr/id; after the store response LSU issues a load to the same address.
    Independent expected: mask-selected bytes take the new values and
    unselected bytes keep old values (independent byte ledger updated by
    mask); the following load returns the updated bytes; the store response is
    observed as candidate io_lsu_store_main_pipe_hit_resp_valid with bits_id
    echoing request identity; unconfirmed store error delivery (OBS-04) is a
    gap and not asserted.
    Completion: observe store request handshake and store response event plus
    following load response, compare line bytes and id echo, and verify no
    extra response within a bounded window.
    """

    await _reset_and_settle(env)

    address = 0x9400
    line_data = _line_pattern(0x63)
    await _fill_line(env, address=address, line_data=line_data, uid=2300)

    new_bytes = bytes((0xC0 + index) & 0xFF for index in range(8))
    store_data = int.from_bytes(new_bytes + bytes(56), "little")
    mask = 0x00FF
    request = StoreRequest.minimal(
        address=address, data=store_data, mask=mask, id=17, uid=2301
    )
    receipt = await env.send_store(request)
    assert receipt.accepted

    found = await _collect_store_responses(env, [(request, receipt)])
    kind, resp_snap = found[request.id]
    assert kind == "hit", (
        f"store-hit expected main-pipe hit response, got {kind}"
    )
    print(
        f"STORE-HIT response: kind={kind} cycle={resp_snap.cycle} "
        f"id={resp_snap.u('io_lsu_store_main_pipe_hit_resp_bits_id')}"
    )

    readback = await _hit_load(env, address=address, mask=0xFFFF, uid=2302)
    expected_mem = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(address, 16), 0xFFFF
    )
    assert readback == expected_mem, (
        f"store-hit readback {readback:#034x} != ledger {expected_mem:#034x}"
    )
    expected_line = _merge_store_line(line_data, store_data, mask)
    expected_masked = env.checker.memory.mask_window(expected_line, 0xFFFF)
    assert readback == expected_masked, (
        f"store-hit masked merge mismatch: {readback:#034x} != "
        f"{expected_masked:#034x} (selected bytes new, unselected preserved)"
    )

    # Store error delivery to LSU/BEU (OBS-04) remains an open gap and is not
    # asserted here; only the legal hit path above is compared.
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-STORE-MERGE")
async def test_store_merge_same_line_partial_masks(env):
    """S-STORE-MERGE (DC-R-009): two same-line partial stores merge correctly.

    Legal stimulus: after reset, issue a store miss to a cache line, then while
    refill is in flight or complete LSU sends a second partial-mask store to
    different bytes of the same line over io_lsu_store_req, followed by a load
    reading back the line; record store replay_resp_valid/bits_id or hit_resp.
    Independent expected: in input order the two stores' mask-selected bytes
    merge into the independent byte ledger (later write wins on overlaps,
    disjoint bytes preserved) and the load's mask-selected bytes match the
    final ledger; replay_resp/hit_resp id echoes request identity.  If the
    historical MQ-STORE-MERGE-DATA-PENDING defect reproduces, keep the raw
    FAIL and attribution without weakening expected.
    Completion: observe both store handshakes, response events and following
    load comparison, check final line bytes and settle all requests; preserve
    raw failure evidence if the defect appears.
    """

    await _reset_and_settle(env)

    address = 0x9800
    line_data = _line_pattern(0xE1)
    mask1 = 0x000000000000000F
    store1_data = int.from_bytes(
        bytes((0x11, 0x22, 0x33, 0x44)) + bytes(60), "little"
    )
    mask2 = 0x00000000000000F0
    store2_data = int.from_bytes(
        bytes(4) + bytes((0x55, 0x66, 0x77, 0x88)) + bytes(56), "little"
    )

    request1 = StoreRequest.minimal(
        address=address, data=store1_data, mask=mask1, id=21, uid=2400
    )
    receipt1 = await env.send_store(request1)
    assert receipt1.accepted
    observation = await env.wait_for_l2_a_request(timeout_cycles=64)
    env.check_l2_a_request(
        observation,
        request1,
        expected_channel=(address >> 6) & 1,
        expected_opcode=6,
        context="store-merge-A uid=2400",
    )
    assert 0 <= observation.source <= 15

    # Issue the second partial store while the first miss refill is still in
    # flight so the DUT must merge both masks into the same line.
    request2 = StoreRequest.minimal(
        address=address, data=store2_data, mask=mask2, id=22, uid=2401
    )
    receipt2 = await env.send_store(request2)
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
    # Re-apply both accepted stores in input order after the returned line was
    # installed in the independent ledger.
    env.checker.memory.apply_store(address, store1_data, mask1)
    env.checker.memory.apply_store(address, store2_data, mask2)
    await env.advance(REFILL_WINDOW_CYCLES)

    found = await _collect_store_responses(
        env, [(request1, receipt1), (request2, receipt2)]
    )
    kind1, snap1 = found[request1.id]
    kind2, snap2 = found[request2.id]
    print(
        f"STORE-MERGE responses: first={kind1}@{snap1.cycle} "
        f"second={kind2}@{snap2.cycle}"
    )

    if kind2 == "replay":
        retry = StoreRequest.minimal(
            address=address, data=store2_data, mask=mask2, id=23, uid=2402
        )
        retry_receipt = await env.send_store(retry)
        assert retry_receipt.accepted
        env.checker.memory.apply_store(address, store2_data, mask2)
        retry_found = await _collect_store_responses(
            env, [(retry, retry_receipt)]
        )
        kind_retry, snap_retry = retry_found[retry.id]
        print(
            f"STORE-MERGE replay retry: kind={kind_retry} cycle={snap_retry.cycle}"
        )
        assert kind_retry == "hit", (
            f"store-merge replay retry expected hit, got {kind_retry}"
        )

    readback = await _hit_load(env, address=address, mask=0xFFFF, uid=2403)
    expected_line = _merge_store_line(line_data, store1_data, mask1)
    expected_line = _merge_store_line(expected_line, store2_data, mask2)
    expected_masked = env.checker.memory.mask_window(expected_line, 0xFFFF)
    assert readback == expected_masked, (
        f"store-merge readback {readback:#034x} != expected "
        f"{expected_masked:#034x}"
    )
    expected_mem = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(address, 16), 0xFFFF
    )
    assert readback == expected_mem, (
        f"store-merge readback {readback:#034x} != ledger {expected_mem:#034x}"
    )

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-EVICT-DIRTY")
async def test_evict_dirty_release_data_and_ack(env):
    """S-EVICT-DIRTY (DC-R-010): dirty victim ReleaseData with data and Ack.

    Legal stimulus: after reset, fill all 4 ways of one set with 4 distinct
    line addresses via load/refill, dirty at least one line with a store, then
    issue a load miss to a 5th distinct line in the same set to trigger victim
    replacement; the L2 manager allows C handshakes and returns matching D
    ReleaseAck, with optional c_ready backpressure.
    Independent expected: the selected dirty victim is released on C with
    ReleaseData carrying the complete line data matching the independent
    ledger's final victim content and the victim line address, source in
    0x11..0x22, and the D ReleaseAck source correlates with the C transaction;
    no fixed replacement way is assumed, only that the victim is one of the 4
    resident lines with consistent data.
    Completion: observe one real victim C transaction after filling 4 ways, C
    handshake with correlated D Ack, compare address/data/source to the
    independent resident-set ledger, and verify the 5th load returns correct
    bytes after ReleaseAck within a bounded window.
    """

    await _reset_and_settle(env)

    set_base = 0x10 << 6
    lines = [(tag * 0x14000) | set_base for tag in range(5)]
    for tag in range(4):
        await _fill_line(
            env,
            address=lines[tag],
            line_data=_line_pattern(0x20 + tag),
            uid=800 + tag,
        )
    for tag in range(4):
        store_bytes = bytes((0x80 + tag + index) & 0xFF for index in range(8))
        store_data = int.from_bytes(store_bytes + bytes(56), "little")
        request = StoreRequest.minimal(
            address=lines[tag],
            data=store_data,
            mask=0x00FF,
            id=tag,
            uid=830 + tag,
        )
        _, kind = await _store_and_wait_response(env, request)
        assert kind == "hit", f"dirty store {tag} expected hit, got {kind}"

    await _evict_release_scenario(
        env,
        lines=lines,
        new_line_data=_line_pattern(0xD1),
        uid_load=810,
        uid_readback=811,
        expect_dirty=True,
    )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-EVICT-CLEAN")
async def test_evict_clean_release_and_refill(env):
    """S-EVICT-CLEAN (DC-R-010): clean victim Release address/source, refill.

    Legal stimulus: after reset, fill one set with 4 distinct clean lines
    (without store), then issue a load miss to a 5th line in the same set to
    trigger replacement; the environment L2 manager accepts the C response and
    returns D Ack.
    Independent expected: the clean victim is released on C as Release without
    data payload, with address equal to a selected resident victim line and
    source in 0x11..0x22; that victim is removed from the independent resident
    ledger, and the new line refill makes the 5th load return correct bytes.
    No fixed replacement way is assumed.
    Completion: observe the clean-victim C Release handshake and associated D
    Ack, compare the new load response data, confirm victim address belongs to
    the prior resident set and is not the new line, and settle all transactions
    within a bounded window.
    """

    await _reset_and_settle(env)

    set_base = 0x10 << 6
    lines = [(tag * 0x14000) | set_base for tag in range(5)]
    for tag in range(4):
        await _fill_line(
            env,
            address=lines[tag],
            line_data=_line_pattern(0x40 + tag),
            uid=850 + tag,
        )

    await _evict_release_scenario(
        env,
        lines=lines,
        new_line_data=_line_pattern(0xC3),
        uid_load=860,
        uid_readback=861,
        expect_dirty=False,
    )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-EVICT-BLOCK")
async def test_evict_block_blocks_same_block_miss_until_ack(env):
    """S-EVICT-BLOCK (DC-R-010): in-flight release blocks same-block miss.

    Legal stimulus: after a victim C transaction has been issued (as in
    S-EVICT-DIRTY/CLEAN) while c_ready is backpressured or D Ack is pending,
    LSU issues a new legal load/store miss to the same victim block; c_ready
    is then released and the L2 manager completes D Ack.
    Independent expected: while the release is incomplete no second concurrent
    A transaction may cover the same block; the following request waits or
    returns the candidate block indication (load miss=1/handled=0 or store
    replay_resp); after Ack the block lifts, the new request completes with
    correct data; exact blocked response fields and recovery beat remain
    DC-R-010 inferred gap.
    Completion: observe no same-block second A overwrite before release
    completes, no data corruption during the blocked window, and final
    request completion with correct readback after Ack; retain precise
    blocked-field/beat gap.
    """

    await _reset_and_settle(env)

    set_base = 0x10 << 6
    lines = [(tag * 0x14000) | set_base for tag in range(5)]
    for tag in range(4):
        await _fill_line(
            env,
            address=lines[tag],
            line_data=_line_pattern(0x60 + tag),
            uid=900 + tag,
        )
    new_line_data = _line_pattern(0xE5)

    env.set_l2_ready(0, c=0)
    request5 = LoadRequest.minimal(address=lines[4], uid=910)
    receipt5 = await env.send_load(request5)
    assert receipt5.accepted
    accepted5 = receipt5.accepted_cycle
    checked = accepted5 - 1
    pending_a = []
    served = set()
    c_valid_snap = None
    miss5 = None
    c_events = []

    for _ in range(120):
        for obs, addr in list(pending_a):
            if env.monitor.cycle >= obs.cycle + 1:
                assert addr == lines[4], f"unexpected A {addr:#x} before victim known"
                env.check_l2_a_request(
                    obs,
                    request5,
                    expected_channel=(addr >> 6) & 1,
                    expected_opcode=6,
                    context="evict-block A new line",
                )
                bit5 = (addr >> 5) & 1
                grant = L2GrantData(
                    channel=obs.channel,
                    source=obs.source,
                    data=new_line_data,
                    echo0=bit5,
                    echo1=bit5 ^ 1,
                )
                events = await env.send_grant_data(grant, line_address=addr)
                assert len(events) == 2
                served.add(addr)
                pending_a.remove((obs, addr))
        for snap in env.snapshots():
            if snap.cycle <= checked:
                continue
            checked = snap.cycle
            if snap.cycle == accepted5 + RESPONSE_OFFSET and miss5 is None:
                env.checker.check_fields(
                    snap,
                    {"io_lsu_load_0_resp_bits_miss": 1},
                    context="evict-block 5th miss response",
                )
                env.record_response(
                    ("load", 910), cycle=snap.cycle, detail="5th cold miss"
                )
                miss5 = snap
            if c_valid_snap is None and snap.u(
                "auto_client_nodes_out_0_c_valid"
            ) == 1:
                c_valid_snap = snap
            for obs in _a_handshakes(snap):
                if obs.address not in served and not any(
                    existing[1] == obs.address for existing in pending_a
                ):
                    pending_a.append((obs, obs.address))
        if c_valid_snap is not None:
            break
        await env.advance(1)
    assert c_valid_snap is not None, "victim C valid not observed with c_ready=0"
    victim_addr = c_valid_snap.u("auto_client_nodes_out_0_c_bits_address")
    victim_opcode = c_valid_snap.u("auto_client_nodes_out_0_c_bits_opcode")
    victim_source = c_valid_snap.u("auto_client_nodes_out_0_c_bits_source")
    assert victim_addr in lines[:4], (
        f"victim {victim_addr:#x} not in resident set {[hex(x) for x in lines[:4]]}"
    )
    assert victim_addr != lines[4]
    assert victim_opcode == 6, f"clean victim opcode {victim_opcode} != 6"
    assert 0x11 <= victim_source <= 0x22
    victim_line_data = env.checker.memory.read_window(victim_addr, 64)

    request6 = LoadRequest.minimal(address=victim_addr, uid=911)
    task6 = asyncio.ensure_future(env.send_load(request6))
    receipt6 = None
    accepted6 = None
    miss6 = None

    for _ in range(8):
        for obs, addr in list(pending_a):
            if env.monitor.cycle >= obs.cycle + 1:
                assert addr == lines[4]
                env.check_l2_a_request(
                    obs,
                    request5,
                    expected_channel=(addr >> 6) & 1,
                    expected_opcode=6,
                    context="evict-block A new line",
                )
                bit5 = (addr >> 5) & 1
                grant = L2GrantData(
                    channel=obs.channel,
                    source=obs.source,
                    data=new_line_data,
                    echo0=bit5,
                    echo1=bit5 ^ 1,
                )
                events = await env.send_grant_data(grant, line_address=addr)
                assert len(events) == 2
                served.add(addr)
                pending_a.remove((obs, addr))
        for snap in env.snapshots():
            if snap.cycle <= checked:
                continue
            checked = snap.cycle
            for obs in _a_handshakes(snap):
                if obs.address == victim_addr:
                    raise AssertionError(
                        "same-block A issued before release Ack"
                    )
                if obs.address not in served and not any(
                    existing[1] == obs.address for existing in pending_a
                ):
                    pending_a.append((obs, obs.address))
        if task6.done() and receipt6 is None:
            receipt6 = task6.result()
            accepted6 = receipt6.accepted_cycle
        await env.advance(1)

    env.set_l2_ready(0, c=1)
    ack_sent = False
    for _ in range(240):
        for obs, addr in list(pending_a):
            if env.monitor.cycle >= obs.cycle + 1:
                if addr == victim_addr and not ack_sent:
                    raise AssertionError(
                        "same-block A issued before release Ack"
                    )
                data = new_line_data if addr == lines[4] else victim_line_data
                req_obj = request5 if addr == lines[4] else request6
                env.check_l2_a_request(
                    obs,
                    req_obj,
                    expected_channel=(addr >> 6) & 1,
                    expected_opcode=6,
                    context=f"evict-block A {addr:#x}",
                )
                bit5 = (addr >> 5) & 1
                grant = L2GrantData(
                    channel=obs.channel,
                    source=obs.source,
                    data=data,
                    echo0=bit5,
                    echo1=bit5 ^ 1,
                )
                events = await env.send_grant_data(grant, line_address=addr)
                assert len(events) == 2
                served.add(addr)
                pending_a.remove((obs, addr))
        if len(c_events) >= 1 and not ack_sent:
            first_ch, first_op, first_addr, first_src, _, _ = c_events[0]
            assert first_op == 6, f"clean victim opcode {first_op} != 6"
            assert first_addr == victim_addr
            assert 0x11 <= first_src <= 0x22
            await env.send_release_ack(
                L2ReleaseAck(channel=first_ch, source=first_src)
            )
            ack_sent = True
        for snap in env.snapshots():
            if snap.cycle <= checked:
                continue
            checked = snap.cycle
            if snap.cycle == accepted5 + RESPONSE_OFFSET and miss5 is None:
                env.checker.check_fields(
                    snap,
                    {"io_lsu_load_0_resp_bits_miss": 1},
                    context="evict-block 5th miss response",
                )
                env.record_response(
                    ("load", 910), cycle=snap.cycle, detail="5th cold miss"
                )
                miss5 = snap
            if (
                accepted6 is not None
                and snap.cycle == accepted6 + RESPONSE_OFFSET
                and miss6 is None
            ):
                print(
                    "EVICT-BLOCK blocked 6th response: "
                    f"miss={snap.u('io_lsu_load_0_resp_bits_miss')} "
                    f"handled={snap.u('io_lsu_load_0_resp_bits_handled')} "
                    f"mshr={snap.u('io_lsu_load_0_resp_bits_mshr_id')}"
                )
                env.record_response(
                    ("load", 911),
                    cycle=snap.cycle,
                    detail="blocked/miss response candidate",
                )
                miss6 = snap
            for event in _c_handshakes(snap):
                c_events.append(event)
            for obs in _a_handshakes(snap):
                if obs.address == victim_addr and not ack_sent:
                    raise AssertionError(
                        "same-block A issued before release Ack"
                    )
                if obs.address not in served and not any(
                    existing[1] == obs.address for existing in pending_a
                ):
                    pending_a.append((obs, obs.address))
        if task6.done() and receipt6 is None:
            receipt6 = task6.result()
            accepted6 = receipt6.accepted_cycle
        if receipt6 is not None and accepted6 is not None and miss6 is None:
            for snap6 in env.snapshots():
                if snap6.cycle == accepted6 + RESPONSE_OFFSET:
                    print(
                        "EVICT-BLOCK 6th response: "
                        f"miss={snap6.u('io_lsu_load_0_resp_bits_miss')} "
                        f"handled={snap6.u('io_lsu_load_0_resp_bits_handled')} "
                        f"mshr={snap6.u('io_lsu_load_0_resp_bits_mshr_id')}"
                    )
                    env.record_response(
                        ("load", 911),
                        cycle=snap6.cycle,
                        detail="6th load response candidate",
                    )
                    miss6 = snap6
                    break
        if (
            ack_sent
            and receipt6 is not None
            and miss5 is not None
            and miss6 is not None
            and not pending_a
            and len(c_events) >= 1
        ):
            break
        await env.advance(1)
    else:
        if not task6.done():
            task6.cancel()
        raise AssertionError(
            f"evict-block incomplete: ack={ack_sent} receipt6={receipt6 is not None} "
            f"miss5={miss5 is not None} miss6={miss6 is not None} "
            f"pending={len(pending_a)} c_events={len(c_events)} "
            f"served={sorted(served)}"
        )

    if not task6.done():
        receipt6 = await task6
    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("load", 910))
    env.complete_obligation(("load", 911))

    # The blocked load returned the candidate miss=1/handled=0 response; the
    # LSU re-issues it after release Ack.  Verify the block lifts and the
    # retried miss/refill/readback completes with the victim line data.
    retry_uid = 914
    retry_req = LoadRequest.minimal(address=victim_addr, uid=retry_uid)
    retry_receipt = await env.send_load(retry_req)
    assert retry_receipt.accepted
    retry_obs = await env.wait_for_l2_a_request(
        channel=(victim_addr >> 6) & 1, timeout_cycles=32
    )
    env.check_l2_a_request(
        retry_obs,
        retry_req,
        expected_channel=(victim_addr >> 6) & 1,
        expected_opcode=6,
        context=f"evict-block retry A {victim_addr:#x}",
    )
    await env.advance(1)
    retry_miss = _snapshot_at(env, retry_receipt.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        retry_miss,
        {"io_lsu_load_0_resp_bits_miss": 1},
        context="evict-block retry miss",
    )
    env.record_response(
        ("load", retry_uid), cycle=retry_miss.cycle, detail="retry cold miss"
    )
    bit5 = (victim_addr >> 5) & 1
    retry_grant = L2GrantData(
        channel=retry_obs.channel,
        source=retry_obs.source,
        data=victim_line_data,
        echo0=bit5,
        echo1=bit5 ^ 1,
    )
    retry_events = await env.send_grant_data(retry_grant, line_address=victim_addr)
    assert len(retry_events) == 2
    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("load", retry_uid))

    for addr, uid in ((lines[4], 912), (victim_addr, 915)):
        compared = await _hit_load(env, address=addr, mask=0xFFFF, uid=uid)
        expected = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(addr, 16), 0xFFFF
        )
        assert compared == expected, (
            f"evict-block readback {addr:#x}: {compared:#034x} != {expected:#034x}"
        )
    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-PROBE")
async def test_probe_resident_b_to_c_response(env):
    """S-PROBE (DC-R-011): resident line B probe to C response completion.

    Legal stimulus: after reset, make the target line resident via
    load/refill (optionally dirty it by store), then the environment L2
    manager drives a legal probe on auto_client_nodes_out_0/1_b_valid with
    b_ready handshake from DUT; the DUT then outputs the response on C which
    the environment accepts via c_ready and returns D Ack as needed.
    Independent expected: a probe to a resident line produces C
    ProbeAck(opcode=4) or ProbeAckData(opcode=5) with target line address
    echoed and data equal to the independent line ledger (dirty line carries
    data); a voluntary=0 probe ack completes after the C handshake without
    waiting for D Ack; param encoding and non-hit probe behavior remain
    inferred gap.
    Completion: observe B acceptance, C response handshake and
    address/data/opcode comparison, confirm no erroneous wait for D Ack after
    C handshake, and settle the probe within a bounded window.
    """

    await _reset_and_settle(env)

    def collect_c(start_cycle):
        events = []
        for snap in env.snapshots():
            if snap.cycle < start_cycle:
                continue
            events.extend(_c_handshakes(snap))
        return events

    async def probe_case(
        label,
        address,
        *,
        need_data,
        setup_dirty,
        backpressure,
        uid_base,
    ):
        await _fill_line(
            env, address=address, line_data=_line_pattern(0x71), uid=uid_base
        )
        if setup_dirty:
            store = StoreRequest.minimal(
                address=address,
                data=_line_pattern(0x5A),
                mask=0x00FF,
                id=9,
                uid=uid_base + 1,
            )
            _, kind = await _store_and_wait_response(env, store)
            assert kind == "hit", (
                f"probe {label}: dirtying store expected hit response, got {kind}"
            )
        if backpressure:
            env.set_l2_ready(0, c=0)
            env.set_l2_ready(1, c=0)
        probe_start = env.monitor.cycle
        probe = ProbeRequest(
            channel=0,
            address=address,
            param=0,
            data=1 if need_data else 0,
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
                context=f"probe-{label} C backpressure",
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
        assert c_events, f"probe {label}: no C response handshake observed"
        await env.advance(8)
        c_events = collect_c(probe_start)
        assert len(c_events) == needed_beats, (
            f"probe {label}: expected {needed_beats} C handshake(s), got "
            f"{len(c_events)}"
        )
        expected_opcode = 5 if need_data else 4
        for ch, opcode, c_address, source, data, snap in c_events:
            assert opcode == expected_opcode, (
                f"probe {label}: C opcode {opcode} != expected {expected_opcode}"
            )
            assert c_address == address, (
                f"probe {label}: C address {c_address:#x} != {address:#x}"
            )
            assert 0x11 <= source <= 0x22, (
                f"probe {label}: C source {source:#x} not in 0x11..0x22"
            )
            env.checker.check_outputs_known(snap)
        if expected_opcode == 5:
            expected_line = env.checker.memory.read_window(address, 64)
            low = expected_line & ((1 << 256) - 1)
            high = (expected_line >> 256) & ((1 << 256) - 1)
            beats = [event[4] for event in c_events]
            assert beats == [low, high], (
                f"probe {label}: ProbeAckData beats mismatch: "
                f"{[hex(x) for x in beats]} vs {[hex(low), hex(high)]}"
            )
        print(
            f"PROBE {label}: C events="
            f"{[(e[0], e[1], hex(e[2]), hex(e[3])) for e in c_events]}"
        )
        return c_events

    # Clean line: no need_data -> ProbeAck(opcode 4), with C backpressure.
    await probe_case(
        "clean",
        0x9800,
        need_data=0,
        setup_dirty=False,
        backpressure=True,
        uid_base=1300,
    )
    # Dirty line: need_data=1 -> ProbeAckData(opcode 5) with full line data.
    await probe_case(
        "dirty",
        0xA400,
        need_data=1,
        setup_dirty=True,
        backpressure=False,
        uid_base=1310,
    )

    # No D Ack was returned for either probe; a fresh unrelated load/refill
    # must still complete in a bounded window (no erroneous wait for D Ack).
    await _fill_line(
        env, address=0xAC00, line_data=_line_pattern(0xB5), uid=1320
    )
    compared = await _hit_load(env, address=0xAC00, mask=0xFFFF, uid=1321)
    expected = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(0xAC00, 16), 0xFFFF
    )
    assert compared == expected

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-ATOMIC-HIT")
async def test_atomic_hit_swap_add_old_value_and_writeback(env):
    """S-ATOMIC-HIT (DC-R-012): resident swap/add hit returns old value.

    Legal stimulus: after reset, make the target line resident with a known
    old value; LSU completes a legal swap/add hit request handshake on
    io_lsu_atomics_req_valid && io_lsu_atomics_req_ready driving
    vaddr/addr/word_idx/amo_data/amo_mask/amo_cmp/cmd; after observing
    io_lsu_atomics_resp_valid LSU reads the target window with a following
    load.
    Independent expected: swap/add hit asserts io_lsu_atomics_resp_valid
    exactly once; resp_bits_data applicable window returns the old value; the
    written-back result equals the independent ALU model (swap=amo_data,
    add=old+amo_data), and the following load reads the new value;
    word_idx/amo_mask mapping and command set remain inferred pending owner
    confirmation.
    Completion: observe atomics request handshake, single resp_valid,
    old-value/new-value comparisons and following load verification; no extra
    response within a bounded window.
    """

    await _reset_and_settle(env)

    address = 0x6000
    line_data = _line_pattern(0x55)
    await _fill_line(env, address=address, line_data=line_data, uid=700)

    ops = (
        ("swap", 1, 0x0F1E2D3C4B5A6978),
        ("add", 8, 0x11),
    )
    current_line = line_data
    uid = 701
    for name, cmd, amo_data in ops:
        old_window = current_line & ((1 << 128) - 1)
        old_word = current_line & ((1 << 64) - 1)
        request = AtomicRequest(
            cmd=cmd,
            vaddr=address,
            addr=address,
            word_idx=0,
            amo_data=amo_data,
            amo_mask=0x00FF,
            amo_cmp=0,
            uid=uid,
        )
        receipt = await env.send_atomic(request)
        assert receipt.accepted

        checked = env.monitor.cycle - 1
        resp_snapshots = []
        for _ in range(80):
            for snap in env.snapshots():
                if snap.cycle <= checked:
                    continue
                if snap.u("io_lsu_atomics_resp_valid") == 1:
                    resp_snapshots.append(snap)
            checked = env.monitor.cycle
            if resp_snapshots:
                break
            await env.advance(1)
        assert resp_snapshots, f"atomic hit {name}: no resp_valid observed"
        await env.advance(8)
        for snap in env.snapshots():
            if snap.cycle > checked and snap.u("io_lsu_atomics_resp_valid") == 1:
                resp_snapshots.append(snap)
        assert len(resp_snapshots) == 1, (
            f"atomic hit {name}: expected exactly one resp_valid, "
            f"got {len(resp_snapshots)}"
        )
        response = resp_snapshots[0]
        env.checker.check_fields(
            response,
            {"io_lsu_atomics_resp_bits_data": old_window},
            context=f"atomic-hit-old-value {name} uid={uid}",
        )
        print(
            f"ATOMIC-HIT {name}: resp miss="
            f"{response.u('io_lsu_atomics_resp_bits_miss')} replay="
            f"{response.u('io_lsu_atomics_resp_bits_replay')} error="
            f"{response.u('io_lsu_atomics_resp_bits_error')}"
        )
        env.record_response(
            ("atomic", uid), cycle=response.cycle, detail=f"hit {name}"
        )
        env.complete_obligation(("atomic", uid), cycle=response.cycle)

        if cmd == 1:
            new_word = amo_data & ((1 << 64) - 1)
        else:
            new_word = (old_word + amo_data) & ((1 << 64) - 1)
        current_line = (current_line & ~((1 << 64) - 1)) | new_word
        env.checker.memory.apply_store(address, new_word, 0x00FF)
        uid += 1
        compared = await _hit_load(env, address=address, mask=0xFFFF, uid=uid)
        expected = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), 0xFFFF
        )
        assert compared == expected, (
            f"atomic hit {name}: readback {compared:#034x} != {expected:#034x}"
        )
        uid += 1

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-ATOMIC-MISS")
async def test_atomic_miss_refill_alu_and_single_response(env):
    """S-ATOMIC-MISS (DC-R-012): uncached swap/add miss refill and writeback.

    Legal stimulus: after reset, LSU completes a legal swap/add miss
    handshake on io_lsu_atomics_req to an uncached line; the L2 manager
    returns refill line data per A/D protocol, then DUT completes read-modify-
    write and outputs the response, followed by a load readback.
    Independent expected: after refill, the miss returns the old value and
    writes back the result per the independent ALU model, with exactly one
    response; the following load sees the new value; A/D transaction
    address/source correlates with the miss.
    Completion: observe legal request handshake, refill A/D completion, single
    atomics response and following load comparison; no outstanding
    transaction within a bounded window.
    """

    await _reset_and_settle(env)

    cases = (
        ("swap", 1, 0x7000, _line_pattern(0x33), 0x1122334455667788),
        ("add", 8, 0x7400, _line_pattern(0x77), 0x11),
    )
    for index, (name, cmd, address, line_data, amo_data) in enumerate(cases):
        uid = 600 + index
        request = AtomicRequest(
            cmd=cmd,
            vaddr=address,
            addr=address,
            word_idx=0,
            amo_data=amo_data,
            amo_mask=0x00FF,
            amo_cmp=0,
            uid=uid,
        )
        receipt = await env.send_atomic(request)
        assert receipt.accepted

        observation = await env.wait_for_l2_a_request(timeout_cycles=64)
        expected_address = address & ((1 << 48) - 1)
        assert observation.address == expected_address, (
            f"atomic miss {name}: A address {observation.address:#x} != "
            f"{expected_address:#x}"
        )
        assert 0 <= observation.source <= 15
        print(
            f"ATOMIC-MISS {name}: candidate A opcode={observation.opcode} "
            f"size={observation.size} channel={observation.channel} "
            f"source={observation.source}"
        )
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

        checked = env.monitor.cycle - 1
        resp_snapshots = []
        for _ in range(80):
            for snap in env.snapshots():
                if snap.cycle <= checked:
                    continue
                if snap.u("io_lsu_atomics_resp_valid") == 1:
                    resp_snapshots.append(snap)
            checked = env.monitor.cycle
            if resp_snapshots:
                break
            await env.advance(1)
        assert resp_snapshots, f"atomic miss {name}: no resp_valid observed"
        await env.advance(8)
        for snap in env.snapshots():
            if snap.cycle > checked and snap.u("io_lsu_atomics_resp_valid") == 1:
                resp_snapshots.append(snap)
        assert len(resp_snapshots) == 1, (
            f"atomic miss {name}: expected exactly one resp_valid, "
            f"got {len(resp_snapshots)}"
        )
        response = resp_snapshots[0]
        old_window = line_data & ((1 << 128) - 1)
        env.checker.check_fields(
            response,
            {"io_lsu_atomics_resp_bits_data": old_window},
            context=f"atomic-miss-old-value {name} uid={uid}",
        )
        print(
            f"ATOMIC-MISS {name}: resp miss="
            f"{response.u('io_lsu_atomics_resp_bits_miss')} replay="
            f"{response.u('io_lsu_atomics_resp_bits_replay')} error="
            f"{response.u('io_lsu_atomics_resp_bits_error')}"
        )
        env.record_response(
            ("atomic", uid), cycle=response.cycle, detail=f"miss {name}"
        )
        env.complete_obligation(("atomic", uid), cycle=response.cycle)

        old_word = line_data & ((1 << 64) - 1)
        if cmd == 1:
            new_word = amo_data & ((1 << 64) - 1)
        else:
            new_word = (old_word + amo_data) & ((1 << 64) - 1)
        env.checker.memory.apply_store(address, new_word, 0x00FF)
        compared = await _hit_load(env, address=address, mask=0xFFFF, uid=uid + 10)
        expected = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), 0xFFFF
        )
        assert compared == expected, (
            f"atomic miss {name}: readback {compared:#034x} != {expected:#034x}"
        )

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-CMO-BASIC")
async def test_cmo_basic_handshake_address_and_error_response(env):
    """S-CMO-BASIC (DC-R-013): CMO request/response, A address, errors.

    Legal stimulus: after reset, upper layer completes the
    io_cmoOpReq_valid && io_cmoOpReq_ready handshake sending a legal
    cmoOpReq_bits_opcode and address with io_cmoOpResp_ready asserted to
    accept the response; the L2 manager responds on D Grant/Ack (optionally
    denied/corrupt) after the A handshake, then a second CMO is issued.
    Independent expected: after cmoOpReq acceptance the A-channel request
    address equals input address[47:0]; the D response drives cmoOpResp_valid
    and reflects denied/corrupt from the environment; after the response
    handshake the next CMO is accepted again. A-channel opcode mapping
    (OBS-07 mapping conflict) and high 16-bit address legality (OBS-06) are
    unconfirmed gaps and must not be written as confirmed expectations.
    Completion: observe CMO request handshake, A request address, D response
    to cmoOpResp denied/corrupt propagation and next-CMO acceptance; retain
    mapping/high-bit gap.
    """

    await _reset_and_settle(env)

    cases = (
        # opcode, address, denied, corrupt, resp_ready backpressure
        (0, 0x5000, 0, 0, False),
        (1, 0x5040, 1, 0, False),
        (2, 0x5080, 0, 1, True),
        (0, 0x50C0, 0, 0, False),
    )
    for index, (opcode, address, denied, corrupt, backpressure) in enumerate(cases):
        uid = 500 + index
        label = f"op{opcode}-{['ok', 'denied', 'corrupt'][0 if denied == 0 and corrupt == 0 else 1 if denied else 2]}"
        env.set_cmo_resp_ready(0 if backpressure else 1)
        request = CMORequest(opcode=opcode, address=address, uid=uid)
        receipt = await env.send_cmo(request)
        assert receipt.accepted
        observation = await env.wait_for_l2_a_request(timeout_cycles=32)
        expected_address = address & ((1 << 48) - 1)
        assert observation.address == expected_address, (
            f"CMO A address {observation.address:#x} != {expected_address:#x}"
        )
        print(
            f"CMO-BASIC {label}: candidate A opcode={observation.opcode} "
            f"size={observation.size} channel={observation.channel} "
            f"source={observation.source:#x}"
        )
        assert 0 <= observation.source <= 0x22
        await env.advance(1)
        await env.send_d_ack(
            channel=observation.channel,
            source=observation.source,
            denied=denied,
            corrupt=corrupt,
        )
        if backpressure:
            held = await _wait_for_snapshot(
                env,
                lambda s: s.u("io_cmoOpResp_valid") == 1
                and s.u("io_cmoOpResp_ready") == 0,
                min_cycle=env.monitor.cycle - 1,
                timeout_cycles=32,
                context=f"cmo-resp-backpressure {label} uid={uid}",
            )
            env.checker.check_outputs_known(held)
            await env.advance(2)
            env.set_cmo_resp_ready(1)
            response = await _wait_for_snapshot(
                env,
                lambda s: s.u("io_cmoOpResp_valid") == 1
                and s.u("io_cmoOpResp_ready") == 1,
                min_cycle=held.cycle + 1,
                timeout_cycles=32,
                context=f"cmo-response-after-backpressure {label} uid={uid}",
            )
        else:
            response = await _wait_for_snapshot(
                env,
                lambda s: s.u("io_cmoOpResp_valid") == 1
                and s.u("io_cmoOpResp_ready") == 1,
                min_cycle=env.monitor.cycle - 1,
                timeout_cycles=32,
                context=f"cmo-response {label} uid={uid}",
            )
        env.checker.check_fields(
            response,
            {
                "io_cmoOpResp_bits_denied": denied,
                "io_cmoOpResp_bits_corrupt": corrupt,
            },
            context=f"cmo-response-bits {label} uid={uid}",
        )
        env.checker.check_outputs_known(response)
        env.record_response(
            ("cmo", uid),
            cycle=response.cycle,
            detail=f"{label} denied={denied} corrupt={corrupt}",
        )
        env.complete_obligation(("cmo", uid), cycle=response.cycle)
        await env.advance(2)

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.scenario("S-ERR-REFILL")
async def test_err_refill_d_denied_corrupt_error_propagation(env):
    """S-ERR-REFILL (DC-R-014): D denied/corrupt propagates response error.

    Legal stimulus: after reset, LSU issues a legal load/store/atomics miss;
    the environment L2 manager returns GrantData on D with denied or corrupt
    set in the legal error domain, completing the d_valid && d_ready
    handshake; observe the corresponding response error bits and
    io_error_valid/fields.
    Independent expected: D denied/corrupt is consumed by the corresponding
    request: load's io_lsu_load_N_resp_bits_tl_error_delayed_tl_denied/corrupt
    or atomics resp_bits_tl_error is set by error domain, and io_error_valid
    produces an error event; do not assert unconfirmed errorPaddr/severity/
    errorSource encodings. Oracle is the environment-injected D error source
    plus an independent error-propagation model (O-ERR).
    Completion: observe the error D handshake, corresponding request error
    field changes and io_error_valid event; record field snapshots against
    environment error source; retain encoding/recovery gap.
    """

    await _reset_and_settle(env)

    missing_io_error = []
    io_error_events = []
    domains = (
        ("denied", 1, 0, "io_lsu_load_0_resp_bits_tl_error_delayed_tl_denied"),
        ("corrupt", 0, 1, "io_lsu_load_0_resp_bits_tl_error_delayed_tl_corrupt"),
    )
    for index, (name, denied, corrupt, error_pin) in enumerate(domains):
        address = 0x8000 + index * 0x40
        uid = 400 + index
        request = LoadRequest.minimal(address=address, uid=uid)
        receipt = await env.send_load(request)
        assert receipt.accepted
        observation = await env.wait_for_l2_a_request(timeout_cycles=32)
        env.check_l2_a_request(
            observation,
            request,
            expected_channel=(address >> 6) & 1,
            context=f"err-refill-A {name} uid={uid}",
        )
        await env.advance(1)
        miss_snapshot = _snapshot_at(env, receipt.accepted_cycle + RESPONSE_OFFSET)
        env.checker.check_fields(
            miss_snapshot,
            {"io_lsu_load_0_resp_bits_miss": 1},
            context=f"err-refill-first-miss {name} uid={uid}",
        )
        env.record_response(
            ("load", uid),
            cycle=miss_snapshot.cycle,
            detail=f"cold miss before {name}",
        )
        bit5 = (address >> 5) & 1
        grant = L2GrantData(
            channel=observation.channel,
            source=observation.source,
            data=_line_pattern(0x90 + index),
            denied=denied,
            corrupt=corrupt,
            echo0=bit5,
            echo1=bit5 ^ 1,
        )
        grant_start = env.monitor.cycle
        events = await env.send_grant_data(grant)
        assert len(events) == 2

        # A load miss returns miss=1 first; the error-marked refill metadata is
        # observed on a following load to the same line (LSU re-issues after
        # wakeup).  Advance enough cycles for the miss entry to install the
        # error metadata before issuing the follow-up load.
        await env.advance(12)

        followup_uid = uid + 10
        followup_req = LoadRequest.minimal(address=address, uid=followup_uid)
        followup_receipt = await env.send_load(followup_req)
        assert followup_receipt.accepted
        await env.advance(12)
        followup_response = _snapshot_at(
            env, followup_receipt.accepted_cycle + RESPONSE_OFFSET
        )
        env.checker.check_fields(
            followup_response,
            {
                "io_lsu_load_0_resp_bits_tl_error_delayed_tl_denied": denied,
                "io_lsu_load_0_resp_bits_tl_error_delayed_tl_corrupt": corrupt,
            },
            context=f"err-refill-followup-error {name} uid={uid}",
        )
        env.checker.check_outputs_known(followup_response)
        print(
            f"ERR-REFILL load {name}: followup cycle={followup_response.cycle} "
            f"denied="
            f"{followup_response.u('io_lsu_load_0_resp_bits_tl_error_delayed_tl_denied')} "
            f"corrupt="
            f"{followup_response.u('io_lsu_load_0_resp_bits_tl_error_delayed_tl_corrupt')}"
        )
        env.record_response(
            ("load", followup_uid),
            cycle=followup_response.cycle,
            detail=f"follow-up load after {name}",
        )
        env.complete_obligation(("load", uid), cycle=miss_snapshot.cycle)
        env.complete_obligation(
            ("load", followup_uid), cycle=followup_response.cycle
        )
        await env.advance(8)
        domain_end = env.monitor.cycle
        observed = [
            snap
            for snap in env.snapshots()
            if grant_start <= snap.cycle <= domain_end
            and snap.u("io_error_valid") == 1
        ]
        if observed:
            for snap in observed:
                io_error_events.append((name, snap))
                print(
                    f"ERR-REFILL load {name}: io_error_valid cycle={snap.cycle} "
                    f"paddr={snap.u('io_error_bits_errorPaddr'):#x} "
                    f"severity={snap.u('io_error_bits_severity')} "
                    f"source={snap.u('io_error_bits_errorSource')}"
                )
        else:
            missing_io_error.append(f"load-{name}")

    # Atomic miss: D denied/corrupt must also appear on atomics resp error
    # fields, with io_error_valid producing an error event.
    for index, (name, denied, corrupt) in enumerate(
        (("denied", 1, 0), ("corrupt", 0, 1))
    ):
        address = 0x8200 + index * 0x40
        uid = 420 + index
        request = AtomicRequest(
            cmd=1,
            vaddr=address,
            addr=address,
            word_idx=0,
            amo_data=0x1122334455667788,
            amo_mask=0x00FF,
            amo_cmp=0,
            uid=uid,
        )
        receipt = await env.send_atomic(request)
        assert receipt.accepted
        observation = await env.wait_for_l2_a_request(timeout_cycles=64)
        expected_address = address & ((1 << 48) - 1)
        assert observation.address == expected_address, (
            f"err-refill atomic {name}: A address {observation.address:#x} != "
            f"{expected_address:#x}"
        )
        await env.advance(1)
        bit5 = (address >> 5) & 1
        grant = L2GrantData(
            channel=observation.channel,
            source=observation.source,
            data=_line_pattern(0xA0 + index),
            denied=denied,
            corrupt=corrupt,
            echo0=bit5,
            echo1=bit5 ^ 1,
        )
        atomic_grant_start = env.monitor.cycle
        events = await env.send_grant_data(grant)
        assert len(events) == 2

        checked = env.monitor.cycle - 1
        resp_snapshots = []
        for _ in range(80):
            for snap in env.snapshots():
                if snap.cycle <= checked:
                    continue
                if snap.u("io_lsu_atomics_resp_valid") == 1:
                    resp_snapshots.append(snap)
            checked = env.monitor.cycle
            if resp_snapshots:
                break
            await env.advance(1)
        assert resp_snapshots, (
            f"err-refill atomic {name}: no atomics resp_valid observed"
        )
        await env.advance(8)
        for snap in env.snapshots():
            if snap.cycle > checked and snap.u("io_lsu_atomics_resp_valid") == 1:
                resp_snapshots.append(snap)
        assert len(resp_snapshots) == 1, (
            f"err-refill atomic {name}: expected exactly one resp_valid, "
            f"got {len(resp_snapshots)}"
        )
        response = resp_snapshots[0]
        env.checker.check_fields(
            response,
            {
                "io_lsu_atomics_resp_bits_tl_error_tl_denied": denied,
                "io_lsu_atomics_resp_bits_tl_error_tl_corrupt": corrupt,
            },
            context=f"err-refill-atomics-error {name} uid={uid}",
        )
        env.checker.check_outputs_known(response)
        print(
            f"ERR-REFILL atomic {name}: cycle={response.cycle} "
            f"denied="
            f"{response.u('io_lsu_atomics_resp_bits_tl_error_tl_denied')} "
            f"corrupt="
            f"{response.u('io_lsu_atomics_resp_bits_tl_error_tl_corrupt')} "
            f"error={response.u('io_lsu_atomics_resp_bits_error')} "
            f"miss={response.u('io_lsu_atomics_resp_bits_miss')}"
        )
        env.record_response(
            ("atomic", uid),
            cycle=response.cycle,
            detail=f"atomic miss with {name} grant",
        )
        env.complete_obligation(("atomic", uid), cycle=response.cycle)
        atomic_end = env.monitor.cycle
        observed = [
            snap
            for snap in env.snapshots()
            if atomic_grant_start <= snap.cycle <= atomic_end
            and snap.u("io_error_valid") == 1
        ]
        if observed:
            for snap in observed:
                io_error_events.append((f"atomic-{name}", snap))
                print(
                    f"ERR-REFILL atomic {name}: io_error_valid "
                    f"cycle={snap.cycle} "
                    f"paddr={snap.u('io_error_bits_errorPaddr'):#x} "
                    f"severity={snap.u('io_error_bits_severity')} "
                    f"source={snap.u('io_error_bits_errorSource')}"
                )
        else:
            missing_io_error.append(f"atomic-{name}")

    assert not missing_io_error, (
        "io_error_valid event not observed after injected D error domains: "
        + ", ".join(missing_io_error)
        + " (load/atomics response error fields matched the injected domain)"
    )

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.uncertain(
    reason="wfiReq/wfiSafe pending definition, registered beat and drain "
    "guarantee are unconfirmed (DC-R-020/OBS-12); raw observations recorded",
    reference="ut_project/docs/spec/verification/DCache.md#S-WFI",
)
@pytest.mark.scenario("S-WFI")
async def test_wfi_safe_and_a_channel_masking(env):
    """S-WFI (DC-R-020): wfiSafe idle/pending and A-channel masking.

    Legal stimulus: after reset, upper layer drives io_wfi_wfiReq=1/0 at
    clock edges and holds for several cycles both with no pending transaction
    (idle) and while an incomplete miss/CMO is pending; observe
    io_wfi_wfiSafe and A-channel a_valid simultaneously.
    Independent expected: candidate expectation is wfiSafe rises with no
    pending and is 0 while pending exists; while wfiReq=1 the CMO/A-channel
    valid is masked and restored after deassert; exact registered beat and
    drain guarantee remain pending owner confirmation (OBS-12) and must not be
    asserted as confirmed.
    Completion: observe real wfiReq driving with wfiSafe/A-valid snapshots and
    record them against the candidate contract as gap; do not pass until the
    independent contract is confirmed.
    """

    await _reset_and_settle(env)
    sideband = env.drivers["sideband"]

    # Idle wfiReq=1: record candidate wfiSafe and A-valid values.
    sideband.drive_values({"io_wfi_wfiReq": 1})
    idle_snaps = await env.advance(4)
    for snap in idle_snaps:
        env.checker.check_outputs_known(snap)
    print(
        "WFI idle wfiReq=1: "
        + ", ".join(
            f"c{snap.cycle}:safe={snap.u('io_wfi_wfiSafe')}"
            f",a0={snap.u('auto_client_nodes_out_0_a_valid')}"
            f",a1={snap.u('auto_client_nodes_out_1_a_valid')}"
            for snap in idle_snaps
        )
    )
    sideband.drive_values({"io_wfi_wfiReq": 0})
    await env.advance(2)

    # Pending load miss: complete A handshake first, then hold wfiReq=1 while
    # the miss is outstanding and record wfiSafe.
    address = 0xA400
    line_data = _line_pattern(0x2D)
    request = LoadRequest.minimal(address=address, uid=3400)
    receipt = await env.send_load(request)
    assert receipt.accepted
    observation = await env.wait_for_l2_a_request(timeout_cycles=64)
    env.check_l2_a_request(
        observation,
        request,
        expected_channel=(address >> 6) & 1,
        expected_opcode=6,
        context="wfi-pending-A uid=3400",
    )
    miss_snapshot = _snapshot_at(env, receipt.accepted_cycle + RESPONSE_OFFSET)
    env.checker.check_fields(
        miss_snapshot,
        {"io_lsu_load_0_resp_bits_miss": 1},
        context="wfi-pending-miss uid=3400",
    )
    env.record_response(
        ("load", 3400), cycle=miss_snapshot.cycle, detail="wfi pending miss"
    )
    sideband.drive_values({"io_wfi_wfiReq": 1})
    pending_snaps = await env.advance(4)
    for snap in pending_snaps:
        env.checker.check_outputs_known(snap)
    print(
        "WFI pending miss wfiReq=1: "
        + ", ".join(
            f"c{snap.cycle}:safe={snap.u('io_wfi_wfiSafe')}"
            f",a0={snap.u('auto_client_nodes_out_0_a_valid')}"
            f",a1={snap.u('auto_client_nodes_out_1_a_valid')}"
            for snap in pending_snaps
        )
    )
    sideband.drive_values({"io_wfi_wfiReq": 0})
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
    await env.advance(REFILL_WINDOW_CYCLES)
    env.complete_obligation(("load", 3400), cycle=miss_snapshot.cycle)
    compared = await _hit_load(env, address=address, mask=0xFFFF, uid=3401)
    expected = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(address, 16), 0xFFFF
    )
    assert compared == expected, (
        f"wfi pending readback {compared:#034x} != {expected:#034x}"
    )

    # Pending CMO with wfiReq=1: observe whether the A-channel valid is masked
    # while wfiReq is held and restored after deassert (candidate gap).
    cmo_address = 0xB000
    sideband.drive_values({"io_wfi_wfiReq": 1})
    await env.advance(1)
    cmo_request = CMORequest(opcode=0, address=cmo_address, uid=3410)
    cmo_receipt = await env.send_cmo(cmo_request)
    assert cmo_receipt.accepted
    cmo_masked_snaps = await env.advance(6)
    for snap in cmo_masked_snaps:
        env.checker.check_outputs_known(snap)
    print(
        "WFI CMO pending wfiReq=1: "
        + ", ".join(
            f"c{snap.cycle}:safe={snap.u('io_wfi_wfiSafe')}"
            f",a0={snap.u('auto_client_nodes_out_0_a_valid')}"
            f",a1={snap.u('auto_client_nodes_out_1_a_valid')}"
            for snap in cmo_masked_snaps
        )
    )
    sideband.drive_values({"io_wfi_wfiReq": 0})
    cmo_obs = await env.wait_for_l2_a_request(timeout_cycles=64)
    assert cmo_obs.address == (cmo_address & ((1 << 48) - 1)), (
        f"wfi CMO A address {cmo_obs.address:#x} mismatch"
    )
    await env.advance(1)
    await env.send_d_ack(channel=cmo_obs.channel, source=cmo_obs.source)
    cmo_resp = await _wait_for_snapshot(
        env,
        lambda s: s.u("io_cmoOpResp_valid") == 1
        and s.u("io_cmoOpResp_ready") == 1,
        min_cycle=env.monitor.cycle - 1,
        timeout_cycles=32,
        context="wfi-cmo-response uid=3410",
    )
    env.checker.check_outputs_known(cmo_resp)
    env.record_response(
        ("cmo", 3410), cycle=cmo_resp.cycle, detail="wfi cmo response"
    )
    env.complete_obligation(("cmo", 3410), cycle=cmo_resp.cycle)
    await env.advance(2)

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.uncertain(
    reason="status output semantics and registered sampling beat are "
    "unconfirmed (DC-R-022); raw snapshots recorded against independent ledger",
    reference="ut_project/docs/spec/verification/DCache.md#S-STATUS",
)
@pytest.mark.scenario("S-STATUS")
async def test_status_store_empty_l1miss_evict_outputs(env):
    """S-STATUS (DC-R-022): mshr_store_empty, l1Miss, evict_req outputs.

    Legal stimulus: after reset observe the idle state, then LSU issues a
    legal request containing a store miss and observes io_mshr_store_empty
    before/after refill completes; observe io_l1Miss when a miss occurs and
    io_sms_agt_evict_req_valid/bits_vaddr when an eviction request is
    triggered.
    Independent expected: candidate expectation is io_mshr_store_empty
    reflects that none of the 16 MissEntry and 4 parallel pipes has a store;
    io_l1Miss is a registered miss event output; io_sms_agt_evict_req comes
    from MissQueue eviction; exact semantics and sampling beat remain pending
    owner confirmation (DC-R-022), with an independent in-flight
    store/miss/eviction ledger as partial input.
    Completion: observe real snapshots of each status signal under
    idle/store-miss/miss/eviction conditions and record their correspondence
    to the independent ledger; retain gap until contract confirmation.
    """

    await _reset_and_settle(env)

    idle = env.last_snapshot
    env.checker.check_outputs_known(idle)
    print(
        "STATUS idle: "
        f"mshr_store_empty={idle.u('io_mshr_store_empty')} "
        f"l1Miss={idle.u('io_l1Miss')} "
        f"evict_valid={idle.u('io_sms_agt_evict_req_valid')} "
        f"evict_vaddr={idle.u('io_sms_agt_evict_req_bits_vaddr'):#x}"
    )

    # Store miss: partial-mask store to a cold line; record status outputs
    # against the independent in-flight store ledger.
    address = 0xC000
    line_data = _line_pattern(0x3A)
    store_data = int.from_bytes(bytes((0x5A,)) * 8 + bytes(56), "little")
    store_request = StoreRequest.minimal(
        address=address, data=store_data, mask=0x00FF, id=31, uid=3300
    )
    store_start = env.monitor.cycle
    store_receipt = await env.send_store(store_request)
    assert store_receipt.accepted
    observation = await env.wait_for_l2_a_request(timeout_cycles=64)
    env.check_l2_a_request(
        observation,
        store_request,
        expected_channel=(address >> 6) & 1,
        expected_opcode=6,
        context="status-store-miss-A uid=3300",
    )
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
    env.checker.memory.apply_store(address, store_data, 0x00FF)
    await env.advance(REFILL_WINDOW_CYCLES)
    found = await _collect_store_responses(
        env, [(store_request, store_receipt)]
    )
    store_kind, store_resp = found[store_request.id]
    store_end = env.monitor.cycle
    store_empty_trace = []
    l1miss_store_cycles = []
    for snap in env.snapshots():
        if snap.cycle < store_start or snap.cycle > store_end:
            continue
        env.checker.check_outputs_known(snap)
        store_empty_trace.append((snap.cycle, snap.u("io_mshr_store_empty")))
        if snap.u("io_l1Miss") == 1:
            l1miss_store_cycles.append(snap.cycle)
    print(
        "STATUS store-miss: "
        f"kind={store_kind} response_cycle={store_resp.cycle} "
        f"mshr_store_empty_trace={store_empty_trace} "
        f"l1Miss_cycles={l1miss_store_cycles}"
    )
    compared = await _hit_load(env, address=address, mask=0xFFFF, uid=3301)
    expected = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(address, 16), 0xFFFF
    )
    assert compared == expected

    # Eviction condition: fill one set with four clean lines, then issue the
    # fifth-line miss and record eviction status outputs.
    set_base = 0x10 << 6
    lines = [(tag * 0x14000) | set_base for tag in range(5)]
    for tag in range(4):
        await _fill_line(
            env,
            address=lines[tag],
            line_data=_line_pattern(0x70 + tag),
            uid=3310 + tag,
        )
    evict_start = env.monitor.cycle
    await _evict_release_scenario(
        env,
        lines=lines,
        new_line_data=_line_pattern(0xD5),
        uid_load=3320,
        uid_readback=3321,
        expect_dirty=False,
    )
    evict_end = env.monitor.cycle
    evict_req_events = []
    l1miss_evict_cycles = []
    store_empty_evict_trace = []
    for snap in env.snapshots():
        if snap.cycle < evict_start or snap.cycle > evict_end:
            continue
        env.checker.check_outputs_known(snap)
        store_empty_evict_trace.append((snap.cycle, snap.u("io_mshr_store_empty")))
        if snap.u("io_sms_agt_evict_req_valid") == 1:
            evict_req_events.append(
                (
                    snap.cycle,
                    snap.u("io_sms_agt_evict_req_bits_vaddr"),
                )
            )
        if snap.u("io_l1Miss") == 1:
            l1miss_evict_cycles.append(snap.cycle)
    print(
        "STATUS eviction: "
        f"evict_req_events={[(c, hex(v)) for c, v in evict_req_events]} "
        f"l1Miss_cycles={l1miss_evict_cycles} "
        f"mshr_store_empty_trace={store_empty_evict_trace[:12]}"
    )

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.uncertain(
    reason="idle bore/SRAM tie-off legal values and perf/bore functional "
    "semantics are unconfirmed (DC-R-023); only non-X/no-spurious and the "
    "legal transaction are checked",
    reference="ut_project/docs/spec/verification/DCache.md#S-PERF-BORE",
)
@pytest.mark.scenario("S-PERF-BORE")
async def test_perf_bore_idle_tieoff_nonx_no_spurious(env):
    """S-PERF-BORE (DC-R-023): idle tie-off non-X, no spurious events.

    Legal stimulus: the test environment provides the owner-confirmed legal
    idle tie-off (currently candidate all-0) for boreChildrenBd_bore/bore_1
    and sigFromSrams_bore_* req/all/writeen/readen/be/addr/indata/ram_* pins,
    runs reset and one legal load/store transaction, and observes
    io_perf_0..41_value, bore ack/outdata and all public outputs.
    Independent expected: under legal idle tie-off all public outputs are
    non-X, there are no spurious ack/outdata or functional interference, and
    the planned load/store completes correctly; perf mapping and bore/SRAM/
    MBIST functional semantics have no functional pass contract and are not a
    PASS basis.
    Completion: observe non-X public outputs and correct functional response
    with no spurious bore ack during reset and one legal transaction; record
    candidate tie-off values and gap; mark semantics na with owner
    responsibility.
    """

    await _reset_and_settle(env)

    perf_pins = [f"io_perf_{index}_value" for index in range(42)]
    idle = env.last_snapshot
    env.checker.check_outputs_known(idle)
    idle_outdata = []
    for snap in env.snapshots()[-8:]:
        env.checker.check_outputs_known(snap)
        assert snap.u("boreChildrenBd_bore_ack") == 0, "spurious bore ack at idle"
        assert snap.u("boreChildrenBd_bore_1_ack") == 0, (
            "spurious bore_1 ack at idle"
        )
        # bore/SRAM outdata functional semantics are unconfirmed (DC-R-023):
        # record raw outdata instead of asserting an unconfirmed idle value.
        idle_outdata.append(
            (
                snap.cycle,
                snap.u("boreChildrenBd_bore_outdata"),
                snap.u("boreChildrenBd_bore_1_outdata"),
            )
        )
    print(f"PERF-BORE idle outdata raw={idle_outdata}")
    print(
        "PERF-BORE idle perf values: "
        + ", ".join(f"{pin}={idle.u(pin)}" for pin in perf_pins)
    )
    print(
        "PERF-BORE candidate tie-off: all bore/SRAM sideband inputs driven 0 "
        "(owner confirmation pending)"
    )

    # One legal load/store transaction under the candidate idle tie-off.
    address = 0xC800
    line_data = _line_pattern(0x47)
    start_cycle = env.monitor.cycle
    await _fill_line(env, address=address, line_data=line_data, uid=3500)
    store_data = int.from_bytes(bytes((0x99,)) * 8 + bytes(56), "little")
    store_request = StoreRequest.minimal(
        address=address, data=store_data, mask=0x00FF, id=41, uid=3501
    )
    receipt = await env.send_store(store_request)
    assert receipt.accepted
    found = await _collect_store_responses(env, [(store_request, receipt)])
    kind, _ = found[store_request.id]
    assert kind == "hit", f"perf-bore store expected hit, got {kind}"
    compared = await _hit_load(env, address=address, mask=0xFFFF, uid=3502)
    expected = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(address, 16), 0xFFFF
    )
    assert compared == expected, (
        f"perf-bore load/store readback {compared:#034x} != {expected:#034x}"
    )

    tx_outdata_nonzero = []
    for snap in env.snapshots():
        if snap.cycle < start_cycle:
            continue
        env.checker.check_outputs_known(snap)
        assert snap.u("boreChildrenBd_bore_ack") == 0, (
            f"spurious bore ack at cycle {snap.cycle}"
        )
        assert snap.u("boreChildrenBd_bore_1_ack") == 0, (
            f"spurious bore_1 ack at cycle {snap.cycle}"
        )
        if (
            snap.u("boreChildrenBd_bore_outdata") != 0
            or snap.u("boreChildrenBd_bore_1_outdata") != 0
        ):
            tx_outdata_nonzero.append(
                (
                    snap.cycle,
                    snap.u("boreChildrenBd_bore_outdata"),
                    snap.u("boreChildrenBd_bore_1_outdata"),
                )
            )
    print(f"PERF-BORE transaction outdata nonzero raw={tx_outdata_nonzero[:8]}")
    final = env.last_snapshot
    print(
        "PERF-BORE post-transaction perf values: "
        + ", ".join(f"{pin}={final.u(pin)}" for pin in perf_pins)
    )

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.uncertain(
    reason="16+4 saturation threshold, blocked response form and recovery "
    "beat are unconfirmed (DC-R-024); raw pool behavior and source ledger "
    "are recorded with legal 21-line miss burst",
    reference="ut_project/docs/spec/verification/DCache.md#S-MISSPOOL",
)
@pytest.mark.scenario("S-MISSPOOL")
async def test_misspool_sources_unique_and_capacity_recovery(env):
    """S-MISSPOOL (DC-R-024): unique sources, capacity block and recovery.

    Legal stimulus: after reset, LSU issues legal load/store misses to 17+
    distinct cache lines while the environment L2 manager deliberately delays
    D responses (or only grants part of them) to occupy the 16 MissEntry and
    candidate parallel pipe resources; then issues one more new miss and
    finally returns D responses incrementally for recovery.
    Independent expected: the independent resource ledger tracks in-flight
    miss resources (up to 16 MissEntry and candidate 4 pipe) and concurrent
    A requests use non-duplicate source IDs within 0..15/0x11..0x22; a new
    miss after saturation returns the candidate handled=0/miss=1 or
    s2_mq_nack/store replay_resp without corrupting existing transactions;
    after recovery all requests complete with correct data. 16+4 saturation
    threshold, blocked response exact form and recovery beat are DC-R-024
    inferred gap.
    Completion: observe saturation trigger, new-request blocked response and
    post-recovery completion/byte comparisons of all original requests; check
    no duplicate source or lost request; retain threshold/block-form gap.
    """

    await _reset_and_settle(env)

    total_loads = 21
    base_address = 0x10000
    addresses = [base_address + index * 0x40 for index in range(total_loads)]
    line_for_addr = {
        address: _line_pattern(0x100 + index)
        for index, address in enumerate(addresses)
    }

    loads = []
    start_cycle = env.monitor.cycle
    for index, address in enumerate(addresses):
        lane = index % 3
        uid = 4000 + index
        request = LoadRequest.minimal(
            address=address, lane=lane, mask=0x00FF, uid=uid
        )
        receipt = await env.send_load(request)
        assert receipt.accepted
        assert receipt.uid == uid and receipt.lane == lane
        loads.append(
            {
                "index": index,
                "address": address,
                "lane": lane,
                "uid": uid,
                "request": request,
                "receipt": receipt,
                "responded": False,
                "miss": None,
                "handled": None,
                "mq_nack": None,
            }
        )

    checked = start_cycle - 1
    pending_a = []
    a_seen = set()
    a_events = []
    initial_wave_sources = []
    served_addresses = {}
    mq_nack_cycles = {0: [], 1: [], 2: []}
    first_grant_sent = False

    def scan_snapshots():
        nonlocal checked
        activity = False
        for snap in env.snapshots():
            if snap.cycle <= checked:
                continue
            checked = snap.cycle
            for lane in (0, 1, 2):
                if snap.u(f"io_lsu_load_{lane}_s2_mq_nack") == 1:
                    mq_nack_cycles[lane].append(snap.cycle)
            for item in loads:
                if (
                    not item["responded"]
                    and snap.cycle
                    == item["receipt"].accepted_cycle + RESPONSE_OFFSET
                ):
                    lane = item["lane"]
                    miss = snap.u(f"io_lsu_load_{lane}_resp_bits_miss")
                    handled = snap.u(f"io_lsu_load_{lane}_resp_bits_handled")
                    mq_nack = snap.u(f"io_lsu_load_{lane}_s2_mq_nack")
                    item["miss"] = miss
                    item["handled"] = handled
                    item["mq_nack"] = mq_nack
                    item["responded"] = True
                    env.record_response(
                        ("load", item["uid"]),
                        cycle=snap.cycle,
                        detail=(
                            f"misspool s2 miss={miss} handled={handled} "
                            f"mq_nack={mq_nack}"
                        ),
                    )
                    activity = True
            for obs in _a_handshakes(snap):
                key = (obs.channel, obs.address, obs.source, obs.cycle)
                if key in a_seen:
                    continue
                a_seen.add(key)
                a_events.append(obs)
                pending_a.append(obs)
                if not first_grant_sent:
                    initial_wave_sources.append(obs.source)
                activity = True
        return activity

    # Let the first concurrent miss wave reach the A channels without serving
    # D responses, then check source uniqueness across the initial wave.
    await env.advance(12)
    scan_snapshots()
    print(
        "MISSPOOL initial A wave: "
        f"count={len(a_events)} sources={sorted(set(initial_wave_sources))}"
    )
    assert len(initial_wave_sources) == len(set(initial_wave_sources)), (
        f"duplicate concurrent A sources: {initial_wave_sources}"
    )
    assert all(0 <= source <= 15 for source in initial_wave_sources), (
        f"A source outside 0..15: {initial_wave_sources}"
    )

    max_cycles = start_cycle + 700
    idle_cycles = 0
    while env.monitor.cycle < max_cycles:
        activity = scan_snapshots()
        for obs in list(pending_a):
            if env.monitor.cycle < obs.cycle + 1:
                continue
            address = obs.address
            assert address in line_for_addr, (
                f"unexpected A address {address:#x} in misspool"
            )
            request_for_addr = LoadRequest.minimal(
                address=address, uid=0
            )
            env.check_l2_a_request(
                obs,
                request_for_addr,
                expected_channel=(address >> 6) & 1,
                expected_opcode=6,
                context=f"misspool A addr={address:#x}",
            )
            assert obs.opcode == 6 and obs.size == 6
            assert 0 <= obs.source <= 15
            bit5 = (address >> 5) & 1
            grant = L2GrantData(
                channel=obs.channel,
                source=obs.source,
                data=line_for_addr[address],
                echo0=bit5,
                echo1=bit5 ^ 1,
            )
            events = await env.send_grant_data(grant, line_address=address)
            assert len(events) == 2
            served_addresses[address] = obs
            pending_a.remove(obs)
            first_grant_sent = True
            activity = True

        all_responded = all(item["responded"] for item in loads)
        if all_responded and not pending_a:
            if idle_cycles >= 32:
                break
            idle_cycles = 0 if activity else idle_cycles + 1
        else:
            idle_cycles = 0
        await env.advance(1)
    else:
        raise AssertionError(
            f"misspool loop incomplete: responded="
            f"{sum(1 for item in loads if item['responded'])}/{len(loads)} "
            f"pending_a={len(pending_a)} served={len(served_addresses)}"
        )

    print(
        "MISSPOOL responses: "
        + ", ".join(
            f"#{item['index']}:miss={item['miss']},handled={item['handled']},"
            f"nack={item['mq_nack']}"
            for item in loads
        )
    )
    print(
        f"MISSPOOL A handshakes={len(a_events)} served={len(served_addresses)} "
        f"unique_sources={len(set(obs.source for obs in a_events))}"
    )

    allocated = []
    blocked = []
    for item in loads:
        nack_window = [
            cycle
            for cycle in mq_nack_cycles[item["lane"]]
            if item["receipt"].accepted_cycle
            <= cycle
            <= item["receipt"].accepted_cycle + 8
        ]
        item["nack_seen"] = bool(nack_window)
        # Allocate classification by actual observed A/served address; the
        # s2 handled field is not treated as a confirmed validity indicator
        # (OBS-03 gap).
        if item["address"] in served_addresses:
            allocated.append(item)
        else:
            blocked.append(item)
    print(
        f"MISSPOOL classified: allocated={len(allocated)} "
        f"blocked={len(blocked)} "
        f"nack_seen={[item['index'] for item in loads if item['nack_seen']]}"
    )

    await env.advance(REFILL_WINDOW_CYCLES)
    for item in allocated:
        env.complete_obligation(("load", item["uid"]), cycle=env.monitor.cycle)
    for item in blocked:
        env.cancel_obligation(
            ("load", item["uid"]),
            detail=(
                f"nack/no-mshr candidate response handled={item['handled']} "
                f"mq_nack={item['nack_seen']}; retry scheduled"
            ),
        )

    retry_uid = 5000
    for item in blocked:
        address = item["address"]
        retry_request = LoadRequest.minimal(
            address=address, lane=0, mask=0x00FF, uid=retry_uid
        )
        retry_receipt = await env.send_load(retry_request)
        assert retry_receipt.accepted
        observation = await env.wait_for_l2_a_request(timeout_cycles=64)
        env.check_l2_a_request(
            observation,
            retry_request,
            expected_channel=(address >> 6) & 1,
            expected_opcode=6,
            context=f"misspool retry A {address:#x}",
        )
        await env.advance(1)
        miss_snapshot = _snapshot_at(
            env, retry_receipt.accepted_cycle + RESPONSE_OFFSET
        )
        env.checker.check_fields(
            miss_snapshot,
            {"io_lsu_load_0_resp_bits_miss": 1},
            context=f"misspool retry miss {address:#x}",
        )
        env.record_response(
            ("load", retry_uid),
            cycle=miss_snapshot.cycle,
            detail="retry miss after pool recovery",
        )
        bit5 = (address >> 5) & 1
        grant = L2GrantData(
            channel=observation.channel,
            source=observation.source,
            data=line_for_addr[address],
            echo0=bit5,
            echo1=bit5 ^ 1,
        )
        events = await env.send_grant_data(grant, line_address=address)
        assert len(events) == 2
        await env.advance(REFILL_WINDOW_CYCLES)
        env.complete_obligation(
            ("load", retry_uid), cycle=miss_snapshot.cycle
        )
        retry_uid += 1

    readback_uid = 6000
    for address in addresses:
        compared = await _hit_load(
            env, address=address, mask=0x00FF, uid=readback_uid
        )
        expected = env.checker.memory.mask_window(
            line_for_addr[address], 0x00FF
        )
        assert compared == expected, (
            f"misspool readback {address:#x}: {compared:#034x} != "
            f"{expected:#034x}"
        )
        readback_uid += 1

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.uncertain(
    reason="sideband functional semantics and candidate all-0 idle tie-off "
    "are unconfirmed (DC-R-015); only non-X/no-spurious and the planned "
    "load/store transaction are checked",
    reference="ut_project/docs/spec/verification/DCache.md#S-SIDEBAND-IDLE",
)
@pytest.mark.scenario("S-SIDEBAND-IDLE")
async def test_sideband_idle_nonx_no_spurious_events(env):
    """S-SIDEBAND-IDLE (DC-R-015): idle sideband non-X and spurious-event check.

    Legal stimulus: after reset provide candidate legal idle values for all
    unconfirmed sideband inputs (io_l2_hint_0/1, io_l2_pf_store_only,
    io_wfi_wfiReq, spec fabric candidate ready/spec_query grant, prefetch
    sideband and bore/DFT sideband), then LSU issues one legal load/store
    transaction while all public outputs are observed.
    Independent expected: under idle driving all public outputs are non-X and
    the planned load/store completes normally without unrequested
    A/C/E/error/forward/candidate/fabric events; each sideband port's actual
    functional semantics remains a gap (S-WFI/S-L2HINT/S-STATUS/S-PERF-BORE/
    S-SPEC/S-FORWARD) pending owner confirmation, so idle tie-off is not
    treated as functional contract.
    Completion: observe non-X public outputs, no spurious events and the
    planned transaction passing; register sideband functional semantics as
    gaps for owner confirmation.
    """

    await _reset_and_settle(env)

    idle = env.last_snapshot
    for snap in env.snapshots()[-8:]:
        env.checker.check_outputs_known(snap)
        env.checker.check_reset_idle(snap)
    tieoff_pins = (
        "io_l2_hint_0_valid",
        "io_l2_hint_0_bits_sourceId",
        "io_l2_hint_1_valid",
        "io_l2_hint_1_bits_sourceId",
        "io_l2_pf_store_only",
        "io_wfi_wfiReq",
        "auto_spec_fabric_source_out_candidate_0_ready",
        "auto_spec_fabric_source_out_candidate_1_ready",
        "auto_spec_fabric_source_out_candidate_2_ready",
    )
    print(
        "SIDEBAND-IDLE candidate tie-off inputs: "
        + ", ".join(f"{pin}={idle.u(pin)}" for pin in tieoff_pins)
    )

    address = 0xCC00
    line_data = _line_pattern(0x5C)
    start_cycle = env.monitor.cycle
    await _fill_line(env, address=address, line_data=line_data, uid=3600)
    store_data = int.from_bytes(bytes((0x77,)) * 8 + bytes(56), "little")
    store_request = StoreRequest.minimal(
        address=address, data=store_data, mask=0x00FF, id=51, uid=3601
    )
    receipt = await env.send_store(store_request)
    assert receipt.accepted
    found = await _collect_store_responses(env, [(store_request, receipt)])
    kind, _ = found[store_request.id]
    assert kind == "hit", f"sideband store expected hit, got {kind}"
    compared = await _hit_load(env, address=address, mask=0xFFFF, uid=3602)
    expected = env.checker.memory.mask_window(
        env.checker.memory.read_aligned_window(address, 16), 0xFFFF
    )
    assert compared == expected, (
        f"sideband readback {compared:#034x} != {expected:#034x}"
    )

    forward_valid_pins = (
        "io_lsu_forward_D_0_0_s2Resp_valid",
        "io_lsu_forward_D_0_1_s2Resp_valid",
        "io_lsu_forward_D_1_0_s2Resp_valid",
        "io_lsu_forward_D_1_1_s2Resp_valid",
        "io_lsu_forward_D_2_0_s2Resp_valid",
        "io_lsu_forward_D_2_1_s2Resp_valid",
        "io_lsu_forward_mshr_0_s2Resp_valid",
        "io_lsu_forward_mshr_1_s2Resp_valid",
        "io_lsu_forward_mshr_2_s2Resp_valid",
    )
    fabric_valid_pins = (
        "auto_spec_fabric_source_out_candidate_0_valid",
        "auto_spec_fabric_source_out_candidate_1_valid",
        "auto_spec_fabric_source_out_candidate_2_valid",
        "auto_spec_fabric_source_out_resolve_0_valid",
        "auto_spec_fabric_source_out_resolve_1_valid",
        "auto_spec_fabric_source_out_resolve_2_valid",
    )
    fabric_events = []
    e_events = []
    evict_events = []
    for snap in env.snapshots():
        if snap.cycle < start_cycle:
            continue
        env.checker.check_outputs_known(snap)
        assert snap.u("io_error_valid") == 0, f"spurious error at {snap.cycle}"
        assert snap.u("auto_client_nodes_out_0_c_valid") == 0
        assert snap.u("auto_client_nodes_out_1_c_valid") == 0
        for e_channel in (0, 1):
            e_prefix = f"auto_client_nodes_out_{e_channel}_e_"
            if snap.u(e_prefix + "valid") == 1:
                # E GrantAck is a D-response-triggered protocol output; record
                # raw handshakes instead of calling them spurious.
                e_events.append(
                    (
                        snap.cycle,
                        e_channel,
                        snap.u(e_prefix + "ready"),
                        snap.u(e_prefix + "bits_sink"),
                    )
                )
        assert snap.u("io_lsu_release_valid") == 0
        assert snap.u("io_lsu_atomics_resp_valid") == 0
        assert snap.u("io_cmoOpResp_valid") == 0
        if snap.u("io_sms_agt_evict_req_valid") == 1:
            evict_events.append(
                (snap.cycle, snap.u("io_sms_agt_evict_req_bits_vaddr"))
            )
        for pin in forward_valid_pins:
            assert snap.u(pin) == 0, f"spurious {pin} at {snap.cycle}"
        for pin in fabric_valid_pins:
            if snap.u(pin) == 1:
                # Speculative fabric candidate/resolve semantics are open
                # (DC-R-015/OBS-10): record raw events against the planned miss.
                fabric_events.append((snap.cycle, pin))
        for channel in (0, 1):
            prefix = f"auto_client_nodes_out_{channel}_a_"
            if snap.u(prefix + "valid") == 1:
                assert snap.u(prefix + "bits_address") == address, (
                    f"unrequested A address at {snap.cycle}: "
                    f"{snap.u(prefix + 'bits_address'):#x}"
                )
            wakeup = f"io_lsu_loadWakeup_{channel}_valid"
            if snap.u(wakeup) == 1:
                assert snap.u(f"auto_client_nodes_out_{channel}_d_valid") == 1, (
                    f"spurious {wakeup} without D valid at {snap.cycle}"
                )
        if snap.u("io_lsu_store_main_pipe_hit_resp_valid") == 1:
            assert snap.u("io_lsu_store_main_pipe_hit_resp_bits_id") == (
                store_request.id
            ), f"unexpected store hit response at {snap.cycle}"
    print(
        f"SIDEBAND-IDLE fabric candidate/resolve raw events={fabric_events} "
        f"E GrantAck raw events={e_events} "
        f"evict_req raw events={[(c, hex(v)) for c, v in evict_events]}"
    )

    await env.finish(timeout_cycles=40, observe_cycles=2)


@pytest.mark.uncertain(
    reason="loadWakeup trigger condition, valid beat and mshrId consumption "
    "are unconfirmed (DC-R-017); D source and raw loadWakeup correspondence "
    "are recorded",
    reference="ut_project/docs/spec/verification/DCache.md#S-WAKEUP",
)
@pytest.mark.scenario("S-WAKEUP")
async def test_wakeup_load_d_event_and_mshrid(env):
    """S-WAKEUP (DC-R-017): loadWakeup vs D Grant/GrantData source.

    Legal stimulus: after reset, while an incomplete load miss is
    outstanding, the environment L2 manager returns Grant or GrantData on
    auto_client_nodes_out_0/1_d_valid && d_ready; observe
    io_lsu_loadWakeup_0/1_valid, bits_mshrId and D-channel opcode/source.
    Independent expected: candidate expectation is that the corresponding
    channel's loadWakeup_N_valid asserts on the D Grant/GrantData event with
    mshrId equal to D source[3:0]; there is no ready handshake; exact trigger
    condition, valid beat and consumption semantics remain pending owner
    confirmation (DC-R-017).
    Completion: observe the incomplete-miss D response and loadWakeup output
    snapshot, record valid/mshrId correspondence against D source; retain gap
    until contract confirmation, no pass.
    """

    await _reset_and_settle(env)

    cases = (
        (0, 0xD000, _line_pattern(0x31), 3700),
        (1, 0xD040, _line_pattern(0x62), 3710),
    )
    for channel, address, line_data, uid in cases:
        assert ((address >> 6) & 1) == channel
        request = LoadRequest.minimal(address=address, uid=uid)
        receipt = await env.send_load(request)
        assert receipt.accepted
        observation = await env.wait_for_l2_a_request(
            channel=channel, timeout_cycles=64
        )
        env.check_l2_a_request(
            observation,
            request,
            expected_channel=channel,
            expected_opcode=6,
            context=f"wakeup-A ch{channel} uid={uid}",
        )
        await env.advance(1)
        miss_snapshot = _snapshot_at(
            env, receipt.accepted_cycle + RESPONSE_OFFSET
        )
        env.checker.check_fields(
            miss_snapshot,
            {"io_lsu_load_0_resp_bits_miss": 1},
            context=f"wakeup-miss ch{channel} uid={uid}",
        )
        env.record_response(
            ("load", uid),
            cycle=miss_snapshot.cycle,
            detail=f"wakeup ch{channel} cold miss",
        )
        grant_start = env.monitor.cycle
        bit5 = (address >> 5) & 1
        grant = L2GrantData(
            channel=channel,
            source=observation.source,
            data=line_data,
            echo0=bit5,
            echo1=bit5 ^ 1,
        )
        events = await env.send_grant_data(grant, line_address=address)
        assert len(events) == 2
        grant_end = env.monitor.cycle
        d_prefix = f"auto_client_nodes_out_{channel}_d_"
        wakeup_valid_pin = f"io_lsu_loadWakeup_{channel}_valid"
        wakeup_mshr_pin = f"io_lsu_loadWakeup_{channel}_bits_mshrId"
        d_events = []
        for snap in env.snapshots():
            if snap.cycle < grant_start or snap.cycle > grant_end:
                continue
            if snap.u(d_prefix + "valid") != 1:
                continue
            opcode = snap.u(d_prefix + "bits_opcode")
            if opcode not in (4, 5):
                continue
            source = snap.u(d_prefix + "bits_source")
            env.checker.check_outputs_known(snap)
            lw_valid = snap.u(wakeup_valid_pin)
            lw_mshr = snap.u(wakeup_mshr_pin)
            d_events.append(
                (snap.cycle, opcode, source, lw_valid, lw_mshr)
            )
        assert len(d_events) >= 2, (
            f"wakeup ch{channel}: expected two D GrantData beats, got "
            f"{len(d_events)}"
        )
        for cycle, opcode, source, lw_valid, lw_mshr in d_events:
            assert opcode == 5, f"wakeup ch{channel}: D opcode {opcode} != 5"
            assert source == observation.source, (
                f"wakeup ch{channel}: D source {source:#x} != A source "
                f"{observation.source:#x}"
            )
            candidate_match = (lw_valid == 1) and (lw_mshr == (source & 0xF))
            print(
                f"WAKEUP ch{channel} cycle={cycle}: opcode={opcode} "
                f"d_source={source:#x} wakeup_valid={lw_valid} "
                f"wakeup_mshr={lw_mshr} candidate_match={candidate_match}"
            )
            assert candidate_match, (
                f"wakeup ch{channel}: loadWakeup valid={lw_valid} "
                f"mshrId={lw_mshr} does not correspond to D source={source:#x}"
            )
        await env.advance(REFILL_WINDOW_CYCLES)
        env.complete_obligation(("load", uid), cycle=miss_snapshot.cycle)
        compared = await _hit_load(
            env, address=address, mask=0xFFFF, uid=uid + 1
        )
        expected = env.checker.memory.mask_window(
            env.checker.memory.read_aligned_window(address, 16), 0xFFFF
        )
        assert compared == expected, (
            f"wakeup ch{channel} readback {compared:#034x} != {expected:#034x}"
        )

    await env.finish(timeout_cycles=40, observe_cycles=2)

@pytest.mark.scenario("S-PROBE")
async def test_probe_backpressure_fills_probe_queue_b_ready_low(env):
    """S-PROBE (DC-R-011): legal C backpressure until DUT deasserts b_ready.

    Legal stimulus: after reset, fill distinct cache lines through legal cold
    load/refill transactions, then apply sustained C-channel backpressure
    (c_ready=0) and send legal B probes (param=0, needData=0) to resident
    lines one by one using the real b_valid && b_ready handshake.  The DUT
    eventually deasserts b_ready because its probe/writeback buffering is
    full; the producer stops offering new probes.  Then C backpressure is
    released and all accepted probes drain.

    Independent expected: each accepted probe to a clean resident line yields
    exactly one C ProbeAck (opcode=4) whose address is one of the accepted
    probe target addresses, with source in 0x11..0x22 and no duplicate or
    extra response.  No fixed queue-depth threshold is asserted; the key
    pin-level observation is that b_ready reaches the low level.

    Completion: every accepted probe receives its compared C handshake in a
    bounded window after c_ready is restored, and finish settles all
    obligations.
    """

    await _reset_and_settle(env)
    line_count = 36
    addresses = [0x40000 + index * 0x40 for index in range(line_count)]
    for index, address in enumerate(addresses):
        await _fill_line(
            env,
            address=address,
            line_data=_line_pattern(0x90 + index),
            uid=2100 + index,
        )
    env.set_l2_ready(0, c=0)
    env.set_l2_ready(1, c=0)
    probe_start = env.monitor.cycle
    accepted_addresses = []
    low_ready_cycles = []
    checked_cycle = probe_start - 1
    try:
        for address in addresses:
            if low_ready_cycles:
                break
            probe = ProbeRequest(
                channel=0,
                address=address,
                param=0,
                data=0,
            )
            b_event = await env.send_probe(probe)
            assert b_event is not None
            accepted_addresses.append(address)
            snap = (await env.advance(1))[-1]
            env.checker.check_outputs_known(snap)
            for snap in env.snapshots():
                if snap.cycle <= checked_cycle:
                    continue
                checked_cycle = snap.cycle
                if snap.u("auto_client_nodes_out_0_b_ready") == 0:
                    low_ready_cycles.append(snap.cycle)
        assert low_ready_cycles, (
            "expected b_ready low after sustained C backpressure with legal "
            "B probes (pin-level C-R-011 coverage)"
        )
        probe_targets = set(accepted_addresses)
        env.set_l2_ready(0, c=1)
        env.set_l2_ready(1, c=1)
        seen = {}
        for _ in range(400):
            for snap in env.snapshots():
                if snap.cycle <= checked_cycle:
                    continue
                checked_cycle = snap.cycle
                for ch, opcode, c_address, source, data, event_snap in _c_handshakes(
                    snap
                ):
                    env.checker.check_outputs_known(event_snap)
                    assert opcode == 4, (
                        f"probe C opcode {opcode} != ProbeAck(4) for "
                        f"{c_address:#x}"
                    )
                    assert c_address in probe_targets, (
                        f"probe C address {c_address:#x} not in accepted "
                        f"probe targets"
                    )
                    assert 0x11 <= source <= 0x22, (
                        f"probe C source {source:#x} not in 0x11..0x22"
                    )
                    assert c_address not in seen, (
                        f"duplicate probe C response for {c_address:#x}"
                    )
                    seen[c_address] = event_snap.cycle
            if len(seen) == len(probe_targets):
                break
            await env.advance(1)
        assert set(seen) == probe_targets, (
            f"probe responses incomplete: missing="
            f"{sorted(hex(x) for x in probe_targets - set(seen))}"
        )
    finally:
        env.set_l2_ready(0, c=1)
        env.set_l2_ready(1, c=1)
    await env.finish(timeout_cycles=40, observe_cycles=2)
