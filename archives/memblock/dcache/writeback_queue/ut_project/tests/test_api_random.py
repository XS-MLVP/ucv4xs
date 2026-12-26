"""Constrained-random real-DUT scenario tests for WritebackQueue.

Each test derives its random stream from the requested RunToffee/pytest seed
(--seed or TOFFEE_SEED), drives only legal io.req/C/D transactions through the
environment transaction API, compares every C beat and D ack against the
independent expected values in transactions.py, and settles every accepted
obligation with env.finish().

Open/deferred behaviors (address/miss granularity, cross-channel D ack,
arbitration priority/stability under ready=0, in-flight reset cancellation and
perf events) are not asserted here: random stimulus keeps outstanding addresses
in distinct 64B blocks and sends matching D ReleaseAcks on the request's own
addr[6] channel.  Scenarios that are simple exhaustive sets keep their directed
tests and are recorded as not-applicable in the stage review instead of forcing
random tests.
"""

import os
import random

import pytest

from transactions import (
    FIRST_SOURCE_ID,
    NUM_ENTRIES,
    WritebackRequest,
    expected_opcode,
    expected_release_fields,
    requires_grant_ack,
    source_for_index,
)


def _requested_seed(request):
    """Return the seed requested by RunToffee/pytest for this test run."""

    try:
        value = request.config.getoption("--seed")
    except (AttributeError, ValueError):
        value = None
    if value is None:
        value = os.environ.get("TOFFEE_SEED", "1")
    return int(value)


@pytest.fixture
def rng(request):
    """Deterministic Python-side random stream derived from the requested seed."""

    return random.Random(_requested_seed(request))


def assert_release_event(event, request, source, beat_index):
    """Compare one C response event against the independent request history."""

    expected = expected_release_fields(request, source, beat_index)
    assert event.channel == request.channel, (
        f"channel: expected {request.channel}, observed {event.channel}"
    )
    assert event.source == source, (
        f"source: expected 0x{source:x}, observed 0x{event.source:x}"
    )
    assert event.beat_index == beat_index
    assert event.final_beat is (beat_index == request.beats - 1)
    for field in ("opcode", "param", "size", "address", "data", "corrupt"):
        actual = getattr(event, field)
        assert actual == expected[field], (
            f"{field}: expected 0x{expected[field]:x}, observed 0x{actual:x}"
        )


class ExpectedLedger:
    """Independent accepted-source/beat/completion model driven only by inputs."""

    def __init__(self):
        self.occupied_indices = set()
        self.entries = {}
        self.events = []
        self.accepted = 0
        self.completed = 0
        self.release_beats = 0
        self.grant_acks = 0

    def allocate(self, request):
        free = [
            index
            for index in range(NUM_ENTRIES)
            if index not in self.occupied_indices
        ]
        assert free, "accepted request while all 18 entries are occupied"
        index = free[0]
        source = source_for_index(index)
        assert source not in self.entries
        self.occupied_indices.add(index)
        self.entries[source] = {"request": request, "beats_seen": 0}
        self.accepted += 1
        return source

    def _finish(self, source):
        self.entries.pop(source)
        self.occupied_indices.discard(source - FIRST_SOURCE_ID)
        self.completed += 1

    def expect_release(self, event):
        assert event.source in self.entries, (
            f"unexpected response source 0x{event.source:x}; expected active "
            f"sources {sorted(self.entries)}"
        )
        entry = self.entries[event.source]
        request = entry["request"]
        beat_index = entry["beats_seen"]
        assert beat_index < request.beats
        assert_release_event(event, request, event.source, beat_index)
        entry["beats_seen"] += 1
        self.release_beats += 1
        self.events.append(event)
        if beat_index == request.beats - 1 and not requires_grant_ack(request):
            self._finish(event.source)

    def expect_grant_ack(self, event):
        assert event.source in self.entries, (
            f"unexpected D ack source 0x{event.source:x}"
        )
        entry = self.entries[event.source]
        request = entry["request"]
        assert entry["beats_seen"] == request.beats
        assert requires_grant_ack(request)
        assert event.channel == request.channel
        self.grant_acks += 1
        self._finish(event.source)


def unique_block(rng, used_blocks, *, channel=None):
    """Pick a random 64B block not used by any outstanding request."""

    while True:
        block = rng.getrandbits(42)
        if channel is not None:
            block = (block & ~1) | (channel & 1)
        if block not in used_blocks:
            used_blocks.add(block)
            return block


def random_request(
    rng,
    used_blocks,
    *,
    voluntary=None,
    hasData=None,
    channel=None,
    param=None,
    corrupt=None,
):
    block = unique_block(rng, used_blocks, channel=channel)
    return WritebackRequest(
        param=rng.randrange(8) if param is None else param,
        voluntary=rng.randint(0, 1) if voluntary is None else voluntary,
        hasData=rng.randint(0, 1) if hasData is None else hasData,
        corrupt=rng.randint(0, 1) if corrupt is None else corrupt,
        addr=(block << 6) | rng.getrandbits(6),
        data=rng.getrandbits(512),
    )


async def consume_release_events(env, ledger):
    while len(env.checker.release_events) > ledger.release_beats:
        event = await env.next_release_response(timeout_cycles=0)
        ledger.expect_release(event)


def check_stalled_snapshot(snapshot, ledger):
    for channel in (0, 1):
        release = snapshot.release[channel]
        if not (release.valid and not release.ready):
            continue
        assert release.source in ledger.entries, (
            f"stalled release_{channel} source=0x{release.source:x} has no "
            "active accepted entry"
        )
        entry = ledger.entries[release.source]
        request = entry["request"]
        beat_index = entry["beats_seen"]
        assert beat_index < request.beats, (
            f"stalled release_{channel} source=0x{release.source:x} after "
            "all expected beats"
        )
        expected = expected_release_fields(
            request, release.source, beat_index
        )
        actual = {
            "opcode": release.opcode,
            "param": release.param,
            "size": release.size,
            "source": release.source,
            "address": release.address,
            "data": release.data,
            "corrupt": release.corrupt,
        }
        assert actual == expected, (
            f"stalled release_{channel} source=0x{release.source:x} "
            f"beat={beat_index}: expected {expected}, observed {actual}"
        )


async def accept_requests(env, ledger, requests, rng, *, idle_max=1):
    for request in requests:
        idle = rng.randint(0, idle_max)
        if idle:
            snapshots = await env.advance(idle)
            for snapshot in snapshots:
                assert snapshot.req_valid == 0
        snapshot = await env.offer(request, timeout_cycles=40)
        assert snapshot.req_fire is True
        assert snapshot.req_addr == request.addr
        ledger.allocate(request)


async def drain_c_beats(
    env,
    ledger,
    rng,
    *,
    random_ready=True,
    check_stall=False,
    max_cycles=800,
):
    cycles = 0
    while any(
        entry["beats_seen"] < entry["request"].beats
        for entry in ledger.entries.values()
    ):
        assert cycles < max_cycles, "timed out draining C response beats"
        for channel in (0, 1):
            ready = rng.randint(0, 1) if random_ready else 1
            await env.set_release_ready(channel, ready)
        snapshot = (await env.advance(1))[0]
        if check_stall:
            check_stalled_snapshot(snapshot, ledger)
        await consume_release_events(env, ledger)
        cycles += 1


async def ack_waiting_entries(env, ledger, rng):
    waiting = [
        source
        for source, entry in ledger.entries.items()
        if requires_grant_ack(entry["request"])
    ]
    for source in waiting:
        entry = ledger.entries[source]
        assert entry["beats_seen"] == entry["request"].beats
    rng.shuffle(waiting)
    for source in waiting:
        request = ledger.entries[source]["request"]
        await env.wait_for_ack_waiter(source=source, timeout_cycles=30)
        snapshot = await env.send_grant(
            request.channel, source, timeout_cycles=30
        )
        assert snapshot.grant[request.channel].fire is True
        ack = await env.next_grant_ack(timeout_cycles=2)
        ledger.expect_grant_ack(ack)


async def finish_and_check(env, ledger):
    await env.finish(timeout_cycles=80, observe_cycles=2)
    assert ledger.entries == {}
    assert ledger.accepted == ledger.completed
    assert ledger.accepted == env.checker.accepted_count
    assert ledger.completed == env.checker.completed_count
    assert ledger.release_beats == env.checker.release_beats
    assert ledger.grant_acks == env.checker.grant_acks
    assert env.checker.outstanding_sources == ()


# ----------------------------------------------------------------------
# WQ-SC-REQ-HANDSHAKE
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-REQ-HANDSHAKE")
async def test_random_handshake_stream(env, rng):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    ledger = ExpectedLedger()
    used_blocks = set()
    requests = [
        random_request(rng, used_blocks) for _ in range(rng.randint(4, 7))
    ]
    for request in requests:
        idle = rng.randint(0, 2)
        if idle:
            snapshots = await env.advance(idle)
            for snapshot in snapshots:
                assert snapshot.req_valid == 0
                assert snapshot.req_ready == 1
                assert snapshot.release_fires == (False, False)
        snapshot = await env.offer(request, timeout_cycles=40)
        assert snapshot.req_fire is True
        assert snapshot.req_addr == request.addr
        ledger.allocate(request)
    assert sorted(ledger.entries) == [
        source_for_index(index) for index in range(len(requests))
    ]
    await drain_c_beats(
        env, ledger, rng, random_ready=True, check_stall=True
    )
    await ack_waiting_entries(env, ledger, rng)
    await finish_and_check(env, ledger)


# ----------------------------------------------------------------------
# WQ-SC-REQ-CAPACITY
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-REQ-CAPACITY")
async def test_random_capacity_fill_block_and_reuse(env, rng):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    ledger = ExpectedLedger()
    used_blocks = set()
    free_index = rng.randrange(NUM_ENTRIES)
    requests = []
    for index in range(NUM_ENTRIES):
        # Exactly one entry is on channel 0 so enabling channel 0 releases
        # only that entry before the held 19th request is accepted.
        channel = 0 if index == free_index else 1
        voluntary = 0 if index == free_index else rng.randint(0, 1)
        has_data = 1 if index == free_index else rng.randint(0, 1)
        requests.append(
            random_request(
                rng,
                used_blocks,
                channel=channel,
                voluntary=voluntary,
                hasData=has_data,
            )
        )
    for request in requests:
        snapshot = await env.offer(request, timeout_cycles=40)
        assert snapshot.req_fire is True
        ledger.allocate(request)
    assert sorted(ledger.entries) == [
        source_for_index(index) for index in range(NUM_ENTRIES)
    ]

    blocked = random_request(rng, used_blocks)
    await env.issue(blocked)
    held = await env.advance(rng.randint(1, 3))
    for snapshot in held:
        assert snapshot.req_valid == 1
        assert snapshot.req_ready == 0
        assert snapshot.req_fire is False
        assert snapshot.req_param == blocked.param
        assert snapshot.req_voluntary == blocked.voluntary
        assert snapshot.req_hasData == blocked.hasData
        assert snapshot.req_corrupt == blocked.corrupt
        assert snapshot.req_addr == blocked.addr
        assert snapshot.req_data == blocked.data
    assert ledger.accepted == NUM_ENTRIES

    # Release the single channel-0 entry and accept the held 19th request.
    await env.set_release_ready(0, 1)
    accepted = await env.accept(timeout_cycles=80)
    assert accepted.req_fire is True
    assert accepted.req_addr == blocked.addr
    await consume_release_events(env, ledger)
    assert source_for_index(free_index) not in ledger.entries
    reused_source = ledger.allocate(blocked)
    assert reused_source == source_for_index(free_index)
    assert env.checker.accepted_count == NUM_ENTRIES + 1

    await env.set_release_ready(0, 1)
    await env.set_release_ready(1, 1)
    await drain_c_beats(
        env, ledger, rng, random_ready=True, check_stall=True, max_cycles=1200
    )
    await ack_waiting_entries(env, ledger, rng)
    await finish_and_check(env, ledger)
    assert ledger.accepted == NUM_ENTRIES + 1
    assert ledger.completed == NUM_ENTRIES + 1
    assert any(event.source == reused_source for event in ledger.events)


# ----------------------------------------------------------------------
# WQ-SC-RESP-PARAM-BOUNDARY
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-RESP-PARAM-BOUNDARY")
async def test_random_response_field_boundaries(env, rng):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    ledger = ExpectedLedger()
    used_blocks = set()
    opcode_combos = [(1, 1), (0, 1), (1, 0), (0, 0)]
    rng.shuffle(opcode_combos)
    params = [0, 1, 7] + [rng.randrange(8) for _ in range(3)]
    requests = []
    for index in range(6):
        voluntary, has_data = opcode_combos[index % 4]
        requests.append(
            random_request(
                rng,
                used_blocks,
                voluntary=voluntary,
                hasData=has_data,
                param=params[index],
                corrupt=index % 2,
            )
        )
    for _ in range(rng.randint(1, 3)):
        requests.append(random_request(rng, used_blocks))
    await accept_requests(env, ledger, requests, rng, idle_max=1)
    await drain_c_beats(
        env, ledger, rng, random_ready=True, check_stall=True
    )
    await ack_waiting_entries(env, ledger, rng)
    await finish_and_check(env, ledger)
    observed_params = {event.param for event in ledger.events}
    observed_corrupt = {event.corrupt for event in ledger.events}
    assert {0, 1, 7}.issubset(observed_params)
    assert observed_corrupt == {0, 1}
    assert {event.opcode for event in ledger.events} == {4, 5, 6, 7}


# ----------------------------------------------------------------------
# WQ-SC-LIFECYCLE-ACK
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-LIFECYCLE-ACK")
async def test_random_lifecycle_ack_and_negative_controls(env, rng):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    ledger = ExpectedLedger()
    used_blocks = set()
    count = rng.randint(3, 5)
    has_data_list = [1, 0] + [
        rng.randint(0, 1) for _ in range(count - 2)
    ]
    rng.shuffle(has_data_list)
    requests = [
        random_request(
            rng, used_blocks, voluntary=1, hasData=has_data
        )
        for has_data in has_data_list
    ]
    await accept_requests(env, ledger, requests, rng, idle_max=0)

    # Premature matching-source ack while C is not complete is ignored.
    premature_source = rng.choice(sorted(ledger.entries))
    premature_request = ledger.entries[premature_source]["request"]
    await env.drive_grant(premature_request.channel, 1, premature_source)
    snapshot = (await env.advance(1))[0]
    grant = snapshot.grant[premature_request.channel]
    assert grant.valid == 1 and grant.source == premature_source
    assert grant.ready == 0 and grant.fire is False
    assert env.checker.grant_acks == 0
    await env.drive_grant(premature_request.channel, 0, 0)

    await drain_c_beats(
        env, ledger, rng, random_ready=True, check_stall=True
    )
    assert all(
        entry["beats_seen"] == entry["request"].beats
        for entry in ledger.entries.values()
    )
    assert env.checker.grant_acks == 0

    # Wrong source and valid=0 matching source must both be ignored.
    waiting_sources = sorted(ledger.entries)
    wrong_target = rng.choice(waiting_sources)
    wrong_request = ledger.entries[wrong_target]["request"]
    wrong_source = next(
        source for source in range(0x40) if source not in ledger.entries
    )
    await env.drive_grant(wrong_request.channel, 1, wrong_source)
    snapshot = (await env.advance(1))[0]
    grant = snapshot.grant[wrong_request.channel]
    assert grant.valid == 1 and grant.source == wrong_source
    assert grant.ready == 0 and grant.fire is False
    assert env.checker.grant_acks == 0
    await env.drive_grant(wrong_request.channel, 0, 0)

    valid_low_target = rng.choice(waiting_sources)
    valid_low_request = ledger.entries[valid_low_target]["request"]
    await env.drive_grant(valid_low_request.channel, 0, valid_low_target)
    snapshot = (await env.advance(1))[0]
    assert snapshot.grant[valid_low_request.channel].ready == 0
    assert snapshot.grant[valid_low_request.channel].fire is False
    assert env.checker.grant_acks == 0
    await env.drive_grant(valid_low_request.channel, 0, 0)

    await ack_waiting_entries(env, ledger, rng)
    await finish_and_check(env, ledger)
    assert ledger.grant_acks == count
    assert ledger.completed == count


# ----------------------------------------------------------------------
# WQ-SC-LIFECYCLE-HOLD
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-LIFECYCLE-HOLD")
async def test_random_lifecycle_hold_and_reuse(env, rng):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    ledger = ExpectedLedger()
    used_blocks = set()

    req_a = random_request(
        rng, used_blocks, voluntary=1, hasData=1
    )
    await env.offer(req_a, timeout_cycles=40)
    src_a = ledger.allocate(req_a)
    assert src_a == FIRST_SOURCE_ID
    loading = await env.advance(1)
    assert loading[0].release[req_a.channel].valid == 0
    for _ in range(rng.randint(2, 5)):
        snapshot = (await env.advance(1))[0]
        release = snapshot.release[req_a.channel]
        assert release.valid == 1 and release.ready == 0
        assert release.fire is False
        assert release.source == src_a
        assert release.opcode == expected_opcode(1, 1)
        assert release.param == req_a.param
        assert release.address == req_a.addr
        assert release.data == req_a.beat_data(0)
        assert release.corrupt == req_a.corrupt
        assert release.size == 6
        assert snapshot.release[1 - req_a.channel].valid == 0
    assert env.checker.release_beats == 0

    req_b = random_request(rng, used_blocks, voluntary=0)
    await env.offer(req_b, timeout_cycles=40)
    src_b = ledger.allocate(req_b)
    assert src_b == source_for_index(1)
    await env.advance(1)
    assert env.checker.release_beats == 0

    await drain_c_beats(
        env, ledger, rng, random_ready=True, check_stall=True
    )
    assert src_a in ledger.entries and src_b not in ledger.entries
    assert env.checker.grant_acks == 0

    # Hold the completed voluntary=1 entry while it waits for its D ack.
    for _ in range(rng.randint(1, 3)):
        await env.advance(1)
        assert src_a in ledger.entries
        assert env.checker.grant_acks == 0

    req_c = random_request(rng, used_blocks, voluntary=0)
    await env.offer(req_c, timeout_cycles=40)
    src_c = ledger.allocate(req_c)
    assert src_c == src_b

    await env.wait_for_ack_waiter(source=src_a, timeout_cycles=20)
    snapshot = await env.send_grant(
        req_a.channel, src_a, timeout_cycles=20
    )
    assert snapshot.grant[req_a.channel].fire is True
    ack = await env.next_grant_ack(timeout_cycles=2)
    ledger.expect_grant_ack(ack)
    assert src_a not in ledger.entries

    # Reuse the released source and address with new distinguishable fields.
    req_d = WritebackRequest(
        param=(req_a.param + 1) % 8,
        voluntary=1,
        hasData=0,
        corrupt=1 - req_a.corrupt,
        addr=req_a.addr,
        data=0,
    )
    await env.offer(req_d, timeout_cycles=40)
    src_d = ledger.allocate(req_d)
    assert src_d == src_a
    await drain_c_beats(
        env, ledger, rng, random_ready=True, check_stall=True
    )
    await ack_waiting_entries(env, ledger, rng)
    await finish_and_check(env, ledger)
    assert src_a == FIRST_SOURCE_ID and src_b == source_for_index(1)


# ----------------------------------------------------------------------
# WQ-SC-MULTIBEAT-ORDER
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-MULTIBEAT-ORDER")
async def test_random_multibeat_order_and_data(env, rng):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    ledger = ExpectedLedger()
    used_blocks = set()
    count = rng.randint(5, 8)
    has_data_list = [1, 0] + [
        rng.randint(0, 1) for _ in range(count - 2)
    ]
    rng.shuffle(has_data_list)
    requests = [
        random_request(
            rng,
            used_blocks,
            voluntary=rng.randint(0, 1),
            hasData=has_data,
        )
        for has_data in has_data_list
    ]
    await accept_requests(env, ledger, requests, rng, idle_max=1)
    await drain_c_beats(
        env, ledger, rng, random_ready=False, check_stall=False
    )
    await ack_waiting_entries(env, ledger, rng)
    await finish_and_check(env, ledger)
    assert ledger.release_beats == sum(req.beats for req in requests)


# ----------------------------------------------------------------------
# WQ-SC-MULTIBEAT-STALL
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-MULTIBEAT-STALL")
async def test_random_multibeat_stall_patterns(env, rng):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    ledger = ExpectedLedger()
    used_blocks = set()
    count = rng.randint(3, 5)
    requests = [
        random_request(
            rng,
            used_blocks,
            voluntary=rng.randint(0, 1),
            hasData=1,
        )
        for _ in range(count)
    ]
    await accept_requests(env, ledger, requests, rng, idle_max=0)

    target_source = rng.choice(sorted(ledger.entries))
    target_request = ledger.entries[target_source]["request"]
    await env.drive_grant(target_request.channel, 1, target_source)
    snapshot = (await env.advance(1))[0]
    grant = snapshot.grant[target_request.channel]
    assert grant.valid == 1 and grant.ready == 0 and grant.fire is False
    assert env.checker.grant_acks == 0
    await env.drive_grant(target_request.channel, 0, 0)

    await drain_c_beats(
        env,
        ledger,
        rng,
        random_ready=True,
        check_stall=True,
        max_cycles=1000,
    )
    await ack_waiting_entries(env, ledger, rng)
    await finish_and_check(env, ledger)
    assert ledger.release_beats == 2 * count


# ----------------------------------------------------------------------
# WQ-SC-ARB-LOCK
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-ARB-LOCK")
async def test_random_arb_lock_and_channel_independence(env, rng):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    ledger = ExpectedLedger()
    used_blocks = set()
    requests = []
    has_data_ch0 = [1, 1, 0]
    rng.shuffle(has_data_ch0)
    for has_data in has_data_ch0:
        requests.append(
            random_request(
                rng,
                used_blocks,
                channel=0,
                voluntary=rng.randint(0, 1),
                hasData=has_data,
            )
        )
    has_data_ch1 = [1, 0]
    rng.shuffle(has_data_ch1)
    for has_data in has_data_ch1:
        requests.append(
            random_request(
                rng,
                used_blocks,
                channel=1,
                voluntary=rng.randint(0, 1),
                hasData=has_data,
            )
        )
    if rng.randint(0, 1):
        requests.append(
            random_request(
                rng,
                used_blocks,
                channel=rng.randint(0, 1),
                voluntary=rng.randint(0, 1),
                hasData=rng.randint(0, 1),
            )
        )
    rng.shuffle(requests)
    await accept_requests(env, ledger, requests, rng, idle_max=0)
    await drain_c_beats(
        env,
        ledger,
        rng,
        random_ready=True,
        check_stall=True,
        max_cycles=1000,
    )

    per_channel = {0: [], 1: []}
    for event in ledger.events:
        per_channel[event.channel].append(event)
    for channel in (0, 1):
        open_source = None
        for event in per_channel[channel]:
            if open_source is not None:
                assert event.source == open_source, (
                    f"channel {channel}: beat interleaved for source "
                    f"0x{open_source:x} with 0x{event.source:x}"
                )
                assert event.beat_index == 1 and event.final_beat is True
                open_source = None
            elif event.final_beat:
                assert event.beat_index == 0
            else:
                assert event.beat_index == 0
                open_source = event.source
        assert open_source is None

    await ack_waiting_entries(env, ledger, rng)
    await finish_and_check(env, ledger)
    assert {event.channel for event in ledger.events} == {0, 1}


# ----------------------------------------------------------------------
# WQ-SC-RESET-RECOVER
# ----------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("WQ-SC-RESET-RECOVER")
async def test_random_reset_recover_sequence(env, rng):
    await env.reset()
    ledger = ExpectedLedger()
    used_blocks = set()
    for _ in range(rng.randint(2, 3)):
        count = rng.randint(1, 3)
        requests = [
            random_request(
                rng,
                used_blocks,
                voluntary=rng.randint(0, 1),
                hasData=rng.randint(0, 1),
            )
            for _ in range(count)
        ]
        await accept_requests(env, ledger, requests, rng, idle_max=1)
        await drain_c_beats(
            env, ledger, rng, random_ready=True, check_stall=True
        )
        await ack_waiting_entries(env, ledger, rng)
        await env.finish(timeout_cycles=80, observe_cycles=2)
        assert ledger.entries == {}
        assert env.checker.outstanding_sources == ()

        await env.reset(cycles=rng.randint(2, 6))
        snapshot = env.last_snapshot
        assert snapshot is not None and snapshot.reset == 0
        assert snapshot.req_ready == 1
        assert snapshot.release[0].valid == 0
        assert snapshot.release[1].valid == 0
        assert snapshot.grant[0].ready == 0
        assert snapshot.grant[1].ready == 0
        assert snapshot.miss.blocked == (0, 0, 0, 0)
        assert env.checker.outstanding_sources == ()

        request = random_request(
            rng,
            used_blocks,
            voluntary=rng.randint(0, 1),
            hasData=rng.randint(0, 1),
        )
        snapshot = await env.offer(request, timeout_cycles=40)
        assert snapshot.req_fire is True
        source = ledger.allocate(request)
        assert source == FIRST_SOURCE_ID
        await drain_c_beats(
            env, ledger, rng, random_ready=True, check_stall=True
        )
        await ack_waiting_entries(env, ledger, rng)
        await env.finish(timeout_cycles=80, observe_cycles=2)
        assert ledger.entries == {}
    assert ledger.accepted == ledger.completed
    assert ledger.accepted == env.checker.accepted_count
    assert ledger.completed == env.checker.completed_count
    assert env.checker.outstanding_sources == ()
