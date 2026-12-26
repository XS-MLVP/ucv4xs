"""Real-DUT basic transaction API functional tests for WritebackQueue.

Every case drives the DUT only through the environment transaction API
(reset/issue/accept/offer/set_release_ready/next_release_response/drive_grant/
send_grant/finish), compares against the independent expected values in
transactions.py, and relies on the environment checker for same-cycle
all-channel sampling, field/lifecycle comparison and bounded completion.
Scenarios reference the active IDs in docs/spec/verification/WritebackQueue.md;
deferred/open-granularity items are not asserted here.
"""

import pytest

from transactions import (
    WritebackRequest,
    expected_opcode,
    expected_release_fields,
    requires_grant_ack,
    source_for_index,
)

SOURCE0 = source_for_index(0)
SOURCE1 = source_for_index(1)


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


async def collect_request(env, request, source):
    """Consume and independently compare all beats of one expected request."""

    events = []
    for beat_index in range(request.beats):
        event = await env.next_release_response(timeout_cycles=30)
        assert_release_event(event, request, source, beat_index)
        events.append(event)
    return events


async def ack_entry(env, source, channel):
    """Wait for the entry to wait for D ack and complete the matching handshake."""

    await env.wait_for_ack_waiter(source=source, timeout_cycles=20)
    snapshot = await env.send_grant(channel, source, timeout_cycles=20)
    assert snapshot.grant[channel].fire is True
    ack = await env.next_grant_ack(timeout_cycles=2)
    assert ack.source == source
    assert ack.channel == channel
    return ack


def make_probe(index, *, base=0x1000, param=None, corrupt=None):
    addr = base + (index << 7) + ((index & 1) << 6)
    return WritebackRequest(
        param=index % 8 if param is None else param,
        voluntary=0,
        hasData=0,
        corrupt=index % 2 if corrupt is None else corrupt,
        addr=addr,
        data=0,
    )


# ----------------------------------------------------------------------
# WQ-SC-REQ-HANDSHAKE
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-REQ-HANDSHAKE")
async def test_handshake_and_idle(env):
    await env.reset()
    # valid=0 idle segment: no allocation and no C response
    idle = await env.advance(3)
    for snap in idle:
        assert snap.req_valid == 0
        assert snap.req_ready == 1
        assert snap.release_fires == (False, False)
    assert env.checker.accepted_count == 0
    assert env.checker.offered_count == 0
    assert env.checker.release_beats == 0

    # issue only drives the request; acceptance is observable at the edge
    req1 = WritebackRequest(
        param=1, voluntary=0, hasData=0, corrupt=0, addr=0x1000, data=0
    )
    assert await env.issue(req1) is req1
    assert env.pending_issued is req1
    assert env.checker.accepted_count == 0
    accepted1 = await env.accept(timeout_cycles=20)
    assert accepted1.req_fire
    assert (
        accepted1.req_param,
        accepted1.req_voluntary,
        accepted1.req_hasData,
        accepted1.req_corrupt,
        accepted1.req_addr,
        accepted1.req_data,
    ) == (
        req1.param,
        req1.voluntary,
        req1.hasData,
        req1.corrupt,
        req1.addr,
        req1.data,
    )
    assert env.pending_issued is None
    assert env.checker.accepted_count == 1
    assert env.checker.outstanding_sources == (SOURCE0,)

    # two accepted entries get the lowest free sources 0x11 and 0x12
    req2 = WritebackRequest(
        param=6, voluntary=0, hasData=0, corrupt=1, addr=0x1040, data=0
    )
    accepted2 = await env.offer(req2)
    assert accepted2.req_fire
    assert env.checker.accepted_count == 2
    assert env.checker.outstanding_sources == (SOURCE0, SOURCE1)
    assert req1.channel == 0 and req2.channel == 1

    # C ready=0 hold: no release handshake happens while backpressured
    held = await env.advance(2)
    for snap in held:
        assert snap.release_fires == (False, False)
    assert env.checker.release_beats == 0

    await env.set_release_ready(0, 1)
    await env.set_release_ready(1, 1)
    events = [
        await env.next_release_response(timeout_cycles=20),
        await env.next_release_response(timeout_cycles=20),
    ]
    by_source = {event.source: event for event in events}
    assert set(by_source) == {SOURCE0, SOURCE1}
    assert_release_event(by_source[SOURCE0], req1, SOURCE0, 0)
    assert_release_event(by_source[SOURCE1], req2, SOURCE1, 0)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 2
    assert env.checker.completed_count == 2
    assert env.checker.outstanding_sources == ()


@pytest.mark.api
@pytest.mark.scenario("WQ-SC-REQ-HANDSHAKE")
async def test_request_backpressure_hold(env):
    """Hold io_req_valid while io_req_ready=0 (full occupancy) and verify stability."""

    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    requests = []
    for index in range(18):
        request = make_probe(index)
        requests.append(request)
        snapshot = await env.offer(request, timeout_cycles=20)
        assert snapshot.req_fire
    assert env.checker.accepted_count == 18

    blocked = WritebackRequest(
        param=5, voluntary=0, hasData=0, corrupt=1, addr=0x5000, data=0
    )
    await env.issue(blocked)
    held = await env.advance(4)
    for snap in held:
        assert snap.req_valid == 1
        assert snap.req_ready == 0
        assert snap.req_fire is False
        assert snap.req_param == blocked.param
        assert snap.req_voluntary == blocked.voluntary
        assert snap.req_hasData == blocked.hasData
        assert snap.req_corrupt == blocked.corrupt
        assert snap.req_addr == blocked.addr
        assert snap.req_data == blocked.data
    assert env.checker.accepted_count == 18
    assert env.checker.release_beats == 0
    assert len(env.checker.pending_offers) == 1

    # free one entry and let the held request be accepted on the handshake edge
    await env.set_release_ready(0, 1)
    accepted = await env.accept(timeout_cycles=20)
    assert accepted.req_fire and accepted.req_addr == blocked.addr
    await env.set_release_ready(1, 1)
    events = []
    for _ in range(19):
        events.append(await env.next_release_response(timeout_cycles=40))
    assert len(events) == 19
    assert sum(1 for event in events if event.source == SOURCE0) == 2
    assert sorted(event.address for event in events) == sorted(
        [request.addr for request in requests] + [blocked.addr]
    )
    await env.finish(timeout_cycles=40, observe_cycles=2)
    assert env.checker.accepted_count == 19
    assert env.checker.completed_count == 19


# ----------------------------------------------------------------------
# WQ-SC-REQ-CAPACITY
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-REQ-CAPACITY")
async def test_capacity_block_source_boundary_and_reuse(env):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)

    requests = []
    for index in range(18):
        request = make_probe(index)
        requests.append(request)
        snapshot = await env.offer(request, timeout_cycles=20)
        assert snapshot.req_fire
        assert env.checker.accepted_count == index + 1
    assert env.checker.release_beats == 0
    sources = env.checker.outstanding_sources
    assert sources == tuple(range(SOURCE0, SOURCE0 + 18))
    # index 14 -> 0x1F (5-bit zero-extended), index 15..17 -> 0x20..0x22
    assert sources[14] == 0x1F
    assert (sources[15], sources[16], sources[17]) == (0x20, 0x21, 0x22)

    # 19th request is blocked (ready=0) while all 18 entries are occupied
    blocked = WritebackRequest(
        param=3, voluntary=0, hasData=0, corrupt=1, addr=0x6000, data=0
    )
    await env.issue(blocked)
    held = await env.advance(2)
    for snap in held:
        assert snap.req_ready == 0 and snap.req_fire is False
        assert snap.req_addr == blocked.addr
    assert env.checker.accepted_count == 18
    assert env.checker.release_beats == 0

    # release entry 0 (source 0x11, channel 0); blocked reuses the lowest free source
    await env.set_release_ready(0, 1)
    accepted = await env.accept(timeout_cycles=20)
    assert accepted.req_fire and accepted.req_addr == blocked.addr
    assert env.checker.accepted_count == 19
    assert len(env.checker.pending_offers) == 0

    await env.set_release_ready(1, 1)
    events = []
    for _ in range(19):
        events.append(await env.next_release_response(timeout_cycles=40))
    assert len(events) == 19
    assert events[0].source == SOURCE0
    assert events[0].address == requests[0].addr
    src0 = [event for event in events if event.source == SOURCE0]
    assert len(src0) == 2
    assert src0[1].address == blocked.addr
    for source in range(SOURCE0 + 1, SOURCE0 + 18):
        matches = [event for event in events if event.source == source]
        assert len(matches) == 1, f"source 0x{source:x} seen {len(matches)} times"
    assert sorted(event.address for event in events) == sorted(
        [request.addr for request in requests] + [blocked.addr]
    )
    for event in events:
        assert event.beat_index == 0
        assert event.final_beat is True
        assert event.opcode == 4
        assert event.size == 6
        assert event.data == 0
        assert event.channel == ((event.address >> 6) & 1)
    await env.finish(timeout_cycles=40, observe_cycles=2)
    assert env.checker.accepted_count == 19
    assert env.checker.completed_count == 19
    assert env.checker.outstanding_sources == ()


# ----------------------------------------------------------------------
# WQ-SC-RESP-OPCODE
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-RESP-OPCODE")
@pytest.mark.parametrize(
    "voluntary,hasData,expected_op",
    [(1, 1, 7), (0, 1, 5), (1, 0, 6), (0, 0, 4)],
    ids=["ReleaseData", "ProbeAckData", "Release", "ProbeAck"],
)
async def test_response_opcode(env, voluntary, hasData, expected_op):
    await env.reset()
    index = (voluntary << 1) | hasData
    request = WritebackRequest(
        param=index,
        voluntary=voluntary,
        hasData=hasData,
        corrupt=index & 1,
        addr=0x2000 + (index << 7) + ((index & 1) << 6),
        data=((0xAA00 + index) << 256) | (0x5500 + index),
    )
    assert expected_opcode(voluntary, hasData) == expected_op
    await env.set_release_ready(request.channel, 1)
    await env.offer(request)
    assert env.checker.accepted_count == 1

    # first contract response: no valid during the accepting and loading cycles
    accepted = env.last_snapshot
    assert accepted.release[request.channel].valid == 0
    loading = await env.advance(1)
    assert loading[0].release[request.channel].valid == 0
    assert env.checker.release_beats == 0
    first = await env.advance(1)
    assert first[0].release[request.channel].valid == 1
    event0 = await env.next_release_response(timeout_cycles=2)
    assert event0.cycle_index == first[0].index
    assert event0.opcode == expected_op
    assert_release_event(event0, request, SOURCE0, 0)

    for beat_index in range(1, request.beats):
        nxt = await env.advance(1)
        assert nxt[0].release[request.channel].valid == 1
        event = await env.next_release_response(timeout_cycles=2)
        assert event.cycle_index == nxt[0].index
        assert event.opcode == expected_op
        assert_release_event(event, request, SOURCE0, beat_index)

    after = await env.advance(1)
    assert after[0].release[request.channel].valid == 0
    if requires_grant_ack(request):
        await ack_entry(env, SOURCE0, request.channel)
    else:
        assert env.checker.grant_acks == 0
        assert env.checker.outstanding_sources == ()
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 1
    assert env.checker.completed_count == 1
    assert env.checker.release_beats == request.beats


# ----------------------------------------------------------------------
# WQ-SC-RESP-PARAM-BOUNDARY
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-RESP-PARAM-BOUNDARY")
async def test_response_param_and_address_boundaries(env):
    await env.reset()
    await env.set_release_ready(0, 1)
    await env.set_release_ready(1, 1)
    cases = [
        (0, 0, 0x0000_0000_0001, 1, 1),
        (1, 1, 0x8000_0000_0000, 1, 0),
        (7, 0, 0x0000_0000_0040, 0, 1),
        (0, 1, 0xFFFF_FFFF_FFBF, 0, 0),
        (7, 1, 0x0000_1234_5640, 1, 1),
        (1, 0, 0x0000_0000_0041, 0, 0),
        (3, 1, 0x0000_0FED_CA40, 1, 0),
    ]
    total_beats = 0
    for index, (param, corrupt, addr, voluntary, hasData) in enumerate(cases):
        request = WritebackRequest(
            param=param,
            voluntary=voluntary,
            hasData=hasData,
            corrupt=corrupt,
            addr=addr,
            data=((0x1000 + index) << 256) | (0x2000 + index),
        )
        await env.offer(request)
        assert env.checker.accepted_count == index + 1
        assert env.checker.outstanding_sources == (SOURCE0,)
        events = await collect_request(env, request, SOURCE0)
        assert len(events) == request.beats
        for beat_index, event in enumerate(events):
            expected = expected_release_fields(request, SOURCE0, beat_index)
            assert event.opcode == expected_opcode(voluntary, hasData)
            assert event.size == 6
            assert event.param == param
            assert event.corrupt == corrupt
            assert event.address == addr
            assert event.data == expected["data"]
        total_beats += len(events)
        if requires_grant_ack(request):
            await ack_entry(env, SOURCE0, request.channel)
        assert env.checker.outstanding_sources == ()
    await env.finish(timeout_cycles=30, observe_cycles=2)
    assert env.checker.accepted_count == len(cases)
    assert env.checker.completed_count == len(cases)
    assert env.checker.release_beats == total_beats


# ----------------------------------------------------------------------
# WQ-SC-CHANNEL-SELECT
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-CHANNEL-SELECT")
async def test_channel_select_single_and_concurrent(env):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    req0 = WritebackRequest(
        param=0, voluntary=0, hasData=0, corrupt=0, addr=0x1000, data=0
    )
    req1 = WritebackRequest(
        param=1, voluntary=0, hasData=0, corrupt=0, addr=0x1040, data=0
    )
    assert req0.channel == 0 and req1.channel == 1

    # single this-side request: only the addr[6]-selected channel is valid
    await env.offer(req0)
    loaded = await env.advance(2)
    snap = loaded[-1]
    assert snap.release[0].valid == 1
    assert snap.release[0].source == SOURCE0
    assert snap.release[1].valid == 0
    assert env.checker.release_beats == 0

    # add a second entry on the other channel: both channels valid together
    await env.offer(req1)
    both = await env.advance(2)
    snap = both[-1]
    assert snap.release[0].valid == 1 and snap.release[0].source == SOURCE0
    assert snap.release[1].valid == 1 and snap.release[1].source == SOURCE1
    assert snap.release[0].source != SOURCE1
    assert snap.release[1].source != SOURCE0

    await env.set_release_ready(0, 1)
    await env.set_release_ready(1, 1)
    events = [
        await env.next_release_response(timeout_cycles=20),
        await env.next_release_response(timeout_cycles=20),
    ]
    by_source = {event.source: event for event in events}
    assert set(by_source) == {SOURCE0, SOURCE1}
    assert_release_event(by_source[SOURCE0], req0, SOURCE0, 0)
    assert_release_event(by_source[SOURCE1], req1, SOURCE1, 0)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 2
    assert env.checker.completed_count == 2
    assert env.checker.outstanding_sources == ()


# ----------------------------------------------------------------------
# WQ-SC-LIFECYCLE-ACK
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-LIFECYCLE-ACK")
async def test_lifecycle_ack_and_negative_controls(env):
    await env.reset()
    channel = 0
    await env.set_release_ready(channel, 0)
    request = WritebackRequest(
        param=3, voluntary=1, hasData=0, corrupt=1, addr=0x3000, data=0
    )
    assert request.channel == channel
    await env.offer(request)
    assert env.checker.accepted_count == 1

    # early D ack while C is not complete is ignored (grant_ready=0)
    await env.drive_grant(channel, 1, SOURCE0)
    early = await env.advance(1)
    assert early[0].grant[channel].valid == 1
    assert early[0].grant[channel].ready == 0
    assert early[0].grant[channel].fire is False
    assert env.checker.grant_acks == 0
    await env.drive_grant(channel, 0, 0)

    await env.set_release_ready(channel, 1)
    events = await collect_request(env, request, SOURCE0)
    assert len(events) == 1
    assert env.checker.outstanding_sources == (SOURCE0,)
    entry = env.checker.outstanding[0]
    assert entry.c_complete is True and entry.waiting_ack is True
    assert env.checker.completed_count == 0

    # valid=0 with matching source: grant_ready must stay 0
    await env.drive_grant(channel, 0, SOURCE0)
    snap = await env.advance(1)
    assert snap[0].grant[channel].ready == 0
    assert env.checker.grant_acks == 0
    await env.drive_grant(channel, 0, 0)

    # wrong source with valid=1 is ignored and keeps the entry occupied
    wrong = 0x30
    await env.drive_grant(channel, 1, wrong)
    snap = await env.advance(1)
    assert snap[0].grant[channel].valid == 1
    assert snap[0].grant[channel].source == wrong
    assert snap[0].grant[channel].ready == 0
    assert snap[0].grant[channel].fire is False
    assert env.checker.outstanding_sources == (SOURCE0,)
    await env.drive_grant(channel, 0, 0)

    # matching ack releases the entry; no extra C response appears
    await ack_entry(env, SOURCE0, channel)
    assert env.checker.outstanding_sources == ()
    assert env.checker.completed_count == 1
    after_ack = await env.advance(2)
    assert env.checker.release_beats == 1
    assert after_ack[-1].req_ready == 1

    # the released source/address can be reused with a fresh transaction
    reuse = WritebackRequest(
        param=0, voluntary=0, hasData=0, corrupt=0, addr=request.addr, data=0
    )
    await env.offer(reuse)
    assert env.checker.accepted_count == 2
    await collect_request(env, reuse, SOURCE0)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 2
    assert env.checker.completed_count == 2
    assert env.checker.release_beats == 2
    assert env.checker.grant_acks == 1


# ----------------------------------------------------------------------
# WQ-SC-LIFECYCLE-PROBE
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-LIFECYCLE-PROBE")
async def test_lifecycle_probe_no_ack(env):
    await env.reset()
    await env.set_release_ready(0, 1)
    await env.set_release_ready(1, 1)
    channel = 1
    request = WritebackRequest(
        param=4,
        voluntary=0,
        hasData=1,
        corrupt=0,
        addr=0x4040,
        data=(0x1111 << 256) | 0x2222,
    )
    assert request.channel == channel
    await env.offer(request)
    events = await collect_request(env, request, SOURCE0)
    assert len(events) == 2
    assert env.checker.completed_count == 1
    assert env.checker.outstanding_sources == ()
    assert env.checker.grant_acks == 0

    # voluntary=0 has no ack obligation: a matching D grant must not be accepted
    await env.drive_grant(channel, 1, SOURCE0)
    snap = await env.advance(1)
    assert snap[0].grant[channel].ready == 0
    assert snap[0].grant[channel].fire is False
    await env.drive_grant(channel, 0, 0)

    ready_snap = await env.advance(1)
    assert ready_snap[0].req_ready == 1

    # source 0x11 is reusable for a new probe
    req2 = WritebackRequest(
        param=0, voluntary=0, hasData=0, corrupt=1, addr=0x1001, data=0
    )
    await env.offer(req2)
    assert env.checker.accepted_count == 2
    await collect_request(env, req2, SOURCE0)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 2
    assert env.checker.completed_count == 2
    assert env.checker.release_beats == 3
    assert env.checker.grant_acks == 0


# ----------------------------------------------------------------------
# WQ-SC-LIFECYCLE-HOLD
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-LIFECYCLE-HOLD")
async def test_lifecycle_hold_and_reuse(env):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    low_a = (1 << 200) | 0x7654_3210
    high_a = (1 << 190) | 0xFEDC_BA98
    req_a = WritebackRequest(
        param=2,
        voluntary=1,
        hasData=1,
        corrupt=0,
        addr=0x2000,
        data=(high_a << 256) | low_a,
    )
    assert req_a.channel == 0
    await env.offer(req_a)
    snapped = await env.advance(3)
    held = snapped[-1]
    assert held.release[0].valid == 1
    assert held.release[0].source == SOURCE0
    assert held.release[0].opcode == expected_opcode(1, 1)
    assert held.release[0].address == req_a.addr
    assert held.release[0].data == low_a

    # while C is not complete, source/payload stay stable and no handshake occurs
    more = await env.advance(2)
    for snap in more:
        release = snap.release[0]
        assert release.valid == 1 and release.fire is False
        assert release.source == SOURCE0
        assert release.opcode == expected_opcode(1, 1)
        assert release.param == req_a.param
        assert release.address == req_a.addr
        assert release.data == low_a
        assert release.corrupt == req_a.corrupt
    assert env.checker.release_beats == 0
    assert env.checker.outstanding_sources == (SOURCE0,)

    # a new different-address request gets the next free source, not 0x11
    req_b = WritebackRequest(
        param=5,
        voluntary=0,
        hasData=1,
        corrupt=1,
        addr=0x2040,
        data=(0x3333 << 256) | 0x4444,
    )
    assert req_b.channel == 1
    await env.offer(req_b)
    assert env.checker.accepted_count == 2
    assert env.checker.outstanding_sources == (SOURCE0, SOURCE1)

    # complete A's C beats; entry stays occupied and waits for D ack
    await env.set_release_ready(0, 1)
    await collect_request(env, req_a, SOURCE0)
    assert env.checker.outstanding_sources == (SOURCE0, SOURCE1)
    entry_a = next(
        entry for entry in env.checker.outstanding if entry.source == SOURCE0
    )
    assert entry_a.waiting_ack is True
    assert env.checker.release_beats == 2

    # acknowledge A so entry 0 / source 0x11 is released and reusable
    await ack_entry(env, SOURCE0, 0)
    assert env.checker.outstanding_sources == (SOURCE1,)

    # reuse the same address with new fields: accepted at source 0x11 again
    req_d = WritebackRequest(
        param=7, voluntary=0, hasData=0, corrupt=1, addr=req_a.addr, data=0
    )
    await env.offer(req_d)
    assert env.checker.accepted_count == 3
    assert env.checker.outstanding_sources == (SOURCE0, SOURCE1)

    await env.set_release_ready(1, 1)
    events = [
        await env.next_release_response(timeout_cycles=30) for _ in range(3)
    ]
    d_events = [event for event in events if event.source == SOURCE0]
    b_events = sorted(
        (event for event in events if event.source == SOURCE1),
        key=lambda event: event.beat_index,
    )
    assert len(d_events) == 1
    assert_release_event(d_events[0], req_d, SOURCE0, 0)
    assert len(b_events) == 2
    for beat_index, event in enumerate(b_events):
        assert_release_event(event, req_b, SOURCE1, beat_index)

    await env.finish(timeout_cycles=30, observe_cycles=2)
    assert env.checker.accepted_count == 3
    assert env.checker.completed_count == 3
    assert env.checker.release_beats == 5
    assert env.checker.grant_acks == 1
    assert env.checker.outstanding_sources == ()


# ----------------------------------------------------------------------
# WQ-SC-MULTIBEAT-ORDER
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-MULTIBEAT-ORDER")
async def test_multibeat_order_and_first_response_phase(env):
    await env.reset()
    channel = 0
    await env.set_release_ready(channel, 1)
    low = (1 << 220) | 0x1234_5678
    high = (1 << 210) | 0x9ABC_DEF0
    req = WritebackRequest(
        param=6,
        voluntary=0,
        hasData=1,
        corrupt=0,
        addr=0x5000,
        data=(high << 256) | low,
    )
    assert req.channel == channel
    accepted = await env.offer(req)
    # first beat must not appear in the accepting cycle or the loading cycle
    assert accepted.release[channel].valid == 0
    loading = await env.advance(1)
    assert loading[0].release[channel].valid == 0
    assert env.checker.release_beats == 0

    beat0_cycle = await env.advance(1)
    assert beat0_cycle[0].release[channel].valid == 1
    assert beat0_cycle[0].release[channel].data == low
    e0 = await env.next_release_response(timeout_cycles=2)
    assert e0.cycle_index == beat0_cycle[0].index
    assert_release_event(e0, req, SOURCE0, 0)
    assert e0.data == low and e0.beat_index == 0 and e0.final_beat is False

    beat1_cycle = await env.advance(1)
    assert beat1_cycle[0].release[channel].valid == 1
    assert beat1_cycle[0].release[channel].data == high
    e1 = await env.next_release_response(timeout_cycles=2)
    assert e1.cycle_index == beat1_cycle[0].index
    assert_release_event(e1, req, SOURCE0, 1)
    assert e1.data == high and e1.beat_index == 1 and e1.final_beat is True

    after = await env.advance(1)
    assert after[0].release[channel].valid == 0
    assert env.checker.completed_count == 1

    # hasData=0: exactly one beat with data=0
    req0 = WritebackRequest(
        param=2,
        voluntary=0,
        hasData=0,
        corrupt=0,
        addr=0x5040,
        data=(1 << 400) | 0x55,
    )
    assert req0.channel == 1
    await env.set_release_ready(1, 1)
    await env.offer(req0)
    loading0 = await env.advance(1)
    assert loading0[0].release[1].valid == 0
    beat_only = await env.advance(1)
    assert beat_only[0].release[1].valid == 1
    assert beat_only[0].release[1].data == 0
    e2 = await env.next_release_response(timeout_cycles=2)
    assert e2.cycle_index == beat_only[0].index
    assert_release_event(e2, req0, SOURCE0, 0)
    assert e2.beat_index == 0 and e2.final_beat is True and e2.data == 0
    after0 = await env.advance(1)
    assert after0[0].release[1].valid == 0

    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 2
    assert env.checker.completed_count == 2
    assert env.checker.release_beats == 3


# ----------------------------------------------------------------------
# WQ-SC-MULTIBEAT-STALL
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-MULTIBEAT-STALL")
async def test_multibeat_stall_backpressure(env):
    await env.reset()
    channel = 0
    await env.set_release_ready(channel, 0)
    low = (1 << 180) | 0xCAFE
    high = (1 << 170) | 0xBEEF
    req = WritebackRequest(
        param=1,
        voluntary=1,
        hasData=1,
        corrupt=0,
        addr=0x6000,
        data=(high << 256) | low,
    )
    await env.offer(req)
    snaps = await env.advance(2)
    first_valid = snaps[-1]
    assert first_valid.release[channel].valid == 1
    assert first_valid.release[channel].data == low
    assert first_valid.release[channel].source == SOURCE0

    # ready=0 before the first beat: valid holds with a stable payload
    held = await env.advance(3)
    for snap in held:
        release = snap.release[channel]
        assert release.valid == 1 and release.ready == 0 and release.fire is False
        assert release.source == SOURCE0
        assert release.opcode == expected_opcode(1, 1)
        assert release.param == req.param
        assert release.address == req.addr
        assert release.data == low
        assert release.corrupt == req.corrupt
        assert release.size == 6
    assert env.checker.release_beats == 0
    assert env.checker.outstanding_sources == (SOURCE0,)

    # early ack before any C beat is ignored
    await env.drive_grant(channel, 1, SOURCE0)
    early = await env.advance(1)
    assert early[0].grant[channel].ready == 0
    assert early[0].grant[channel].fire is False
    assert env.checker.grant_acks == 0
    await env.drive_grant(channel, 0, 0)

    # accept beat 0, then stall between the two beats
    await env.set_release_ready(channel, 1)
    beat0_cycle = await env.advance(1)
    assert beat0_cycle[0].release[channel].valid == 1
    e0 = await env.next_release_response(timeout_cycles=2)
    assert e0.cycle_index == beat0_cycle[0].index
    assert_release_event(e0, req, SOURCE0, 0)

    await env.set_release_ready(channel, 0)
    between = await env.advance(3)
    for snap in between:
        release = snap.release[channel]
        assert release.valid == 1 and release.ready == 0 and release.fire is False
        assert release.source == SOURCE0
        assert release.data == high
        assert release.opcode == expected_opcode(1, 1)
    assert env.checker.release_beats == 1
    entry = env.checker.outstanding[0]
    assert entry.waiting_ack is False and entry.c_complete is False

    # early ack between beats is also ignored (no ack waiting before last beat)
    await env.drive_grant(channel, 1, SOURCE0)
    early2 = await env.advance(1)
    assert early2[0].grant[channel].ready == 0
    assert early2[0].grant[channel].fire is False
    await env.drive_grant(channel, 0, 0)
    assert env.checker.outstanding_sources == (SOURCE0,)

    # resume ready: second (final) beat completes and then waits for D ack
    await env.set_release_ready(channel, 1)
    beat1_cycle = await env.advance(1)
    assert beat1_cycle[0].release[channel].valid == 1
    e1 = await env.next_release_response(timeout_cycles=2)
    assert e1.cycle_index == beat1_cycle[0].index
    assert_release_event(e1, req, SOURCE0, 1)
    assert e1.data == high and e1.final_beat is True and e1.beat_index == 1
    assert env.checker.release_beats == 2
    entry = env.checker.outstanding[0]
    assert entry.waiting_ack is True and entry.c_complete is True

    await ack_entry(env, SOURCE0, channel)
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 1
    assert env.checker.completed_count == 1
    assert env.checker.release_beats == 2
    assert env.checker.grant_acks == 1


# ----------------------------------------------------------------------
# WQ-SC-ARB-LOCK
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-ARB-LOCK")
async def test_arb_lock_no_interleave_and_channel_independence(env):
    await env.reset()
    await env.set_release_ready(0, 0)
    await env.set_release_ready(1, 0)
    low0 = (1 << 150) | 0x0A0A
    high0 = (1 << 140) | 0x1A1A
    low1 = (1 << 130) | 0x0B0B
    high1 = (1 << 120) | 0x1B1B
    reqs = [
        WritebackRequest(
            param=1, voluntary=0, hasData=1, corrupt=0, addr=0x7000,
            data=(high0 << 256) | low0,
        ),
        WritebackRequest(
            param=2, voluntary=0, hasData=1, corrupt=0, addr=0x7080,
            data=(high1 << 256) | low1,
        ),
        WritebackRequest(
            param=3, voluntary=0, hasData=0, corrupt=0, addr=0x7100, data=0
        ),
        WritebackRequest(
            param=4, voluntary=0, hasData=1, corrupt=0, addr=0x7040,
            data=(high0 << 256) | low0,
        ),
    ]
    assert [req.channel for req in reqs] == [0, 0, 0, 1]
    for index, request in enumerate(reqs):
        await env.offer(request)
        assert env.checker.accepted_count == index + 1
    assert env.checker.outstanding_sources == tuple(
        range(SOURCE0, SOURCE0 + 4)
    )
    assert env.checker.release_beats == 0

    await env.set_release_ready(0, 1)
    await env.set_release_ready(1, 1)
    total = sum(request.beats for request in reqs)
    assert total == 7
    events = [
        await env.next_release_response(timeout_cycles=40) for _ in range(total)
    ]

    per_channel = {0: [], 1: []}
    for event in events:
        per_channel[event.channel].append(event)
    for channel in (0, 1):
        open_source = None
        for event in per_channel[channel]:
            if open_source is not None:
                # the second beat of a locked source must follow immediately
                assert event.source == open_source
                assert event.beat_index == 1 and event.final_beat is True
                open_source = None
            elif event.final_beat:
                assert event.beat_index == 0
            else:
                assert event.beat_index == 0
                open_source = event.source
        assert open_source is None

    expected_by_source = {
        SOURCE0 + index: request for index, request in enumerate(reqs)
    }
    by_source = {}
    for event in events:
        by_source.setdefault(event.source, []).append(event)
    assert set(by_source) == set(expected_by_source)
    for source, request in expected_by_source.items():
        ordered = sorted(by_source[source], key=lambda event: event.beat_index)
        assert len(ordered) == request.beats
        for beat_index, event in enumerate(ordered):
            assert_release_event(event, request, source, beat_index)
    assert {event.source for event in per_channel[0]} == {
        SOURCE0, SOURCE0 + 1, SOURCE0 + 2
    }
    assert {event.source for event in per_channel[1]} == {SOURCE0 + 3}
    assert len(by_source[SOURCE0 + 2]) == 1

    await env.finish(timeout_cycles=40, observe_cycles=2)
    assert env.checker.accepted_count == 4
    assert env.checker.completed_count == 4
    assert env.checker.release_beats == total
    assert env.checker.outstanding_sources == ()


# ----------------------------------------------------------------------
# WQ-SC-RESET-RECOVER
# ----------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("WQ-SC-RESET-RECOVER")
async def test_reset_recover_idle_and_after_completion(env):
    await env.reset()
    first = env.last_snapshot
    assert first is not None
    assert first.reset == 0
    assert first.req_ready == 1
    assert first.release[0].valid == 0 and first.release[1].valid == 0
    assert first.grant[0].ready == 0 and first.grant[1].ready == 0
    assert first.miss.blocked == (0, 0, 0, 0)
    assert env.checker.accepted_count == 0
    assert env.checker.outstanding_sources == ()

    await env.set_release_ready(0, 1)
    await env.set_release_ready(1, 1)
    req1 = WritebackRequest(
        param=2, voluntary=0, hasData=0, corrupt=0, addr=0x8000, data=0
    )
    await env.offer(req1)
    assert env.checker.accepted_count == 1
    assert env.checker.outstanding_sources == (SOURCE0,)

    # legal miss conflict observation while req1 occupies its exact address;
    # exact match, different block and valid=0 are common to both open
    # granularity readings, while same-block-different-offset stays deferred.
    await env.drive_miss_check(0, 1, req1.addr)
    blocked = await env.advance(1)
    assert blocked[0].miss.blocked == (1, 0, 0, 0)
    await env.drive_miss_check(0, 0, 0)
    restored = await env.advance(1)
    assert restored[0].miss.blocked == (0, 0, 0, 0)

    event = await env.next_release_response(timeout_cycles=20)
    assert_release_event(event, req1, SOURCE0, 0)
    await env.finish(timeout_cycles=20, observe_cycles=0)
    assert env.checker.completed_count == 1
    assert env.checker.outstanding_sources == ()

    # reset after a completed transaction returns to the idle state
    await env.reset()
    post_reset = env.last_snapshot
    assert post_reset is not None
    assert post_reset.reset == 0
    assert post_reset.req_ready == 1
    assert post_reset.release[0].valid == 0 and post_reset.release[1].valid == 0
    assert post_reset.grant[0].ready == 0 and post_reset.grant[1].ready == 0
    assert post_reset.miss.blocked == (0, 0, 0, 0)

    # next transaction starts from source 0x11 with no stale response
    release_before = env.checker.release_beats
    req2 = WritebackRequest(
        param=7,
        voluntary=0,
        hasData=1,
        corrupt=1,
        addr=0x8040,
        data=(0x5555 << 256) | 0x6666,
    )
    assert req2.channel == 1
    await env.offer(req2)
    assert env.checker.accepted_count == 2
    assert env.checker.outstanding_sources == (SOURCE0,)
    events = await collect_request(env, req2, SOURCE0)
    assert len(events) == 2
    assert env.checker.release_beats == release_before + 2
    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.checker.accepted_count == 2
    assert env.checker.completed_count == 2
    assert env.checker.outstanding_sources == ()
