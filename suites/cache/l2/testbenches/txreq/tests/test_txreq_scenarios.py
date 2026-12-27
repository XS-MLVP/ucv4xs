"""Checked TXREQ leaf scenarios for public-9b0eeb0a5 / DefaultConfig.

The frozen verification-spec tables supply inferred leaf expectations.
Producer permission, CHI and SAM legality remain OPEN.
"""

from dataclasses import replace
from types import MappingProxyType

import pytest

from suites.cache.l2.testbenches.txreq.coverage import Slot, Source
from suites.cache.l2.testbenches.txreq.model import leaf_request
from suites.cache.l2.testbenches.txreq.transactions import Cancellation, Cycle, Expected, IDLE_SLOTS, Uid, first_read_unique

pytestmark = pytest.mark.api

_IDLE = Cycle(slice_id=2)
_SERVICE = replace(_IDLE, ready=True)
_MATCH = Slot(True, True, 1)
_NONMATCH = (Slot(True, False, 0), *IDLE_SLOTS[1:])
_ATTRIBUTES = tuple(f"memAttr_{name}" for name in ("allocate", "cacheable", "device", "ewa"))
_MSHR_BITS = {
    "qos": 3, "tgtID": 2, "txnID": 0x831, "opcode": 1, "size": 6, "addr": 0x40,
    "likelyshared": 0, "allowRetry": 1, "order": 2, "pCrdType": 0,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 0,
    "memAttr_ewa": 0, "snpAttr": 0, "expCompAck": 1,
}
_PIPE_BITS = {
    name: value for name, value in _MSHR_BITS.items()
    if name not in {"qos", "size", "order", "snpAttr"}
}
_PIPE_BITS.update(srcID=3, opcode=0x22, memAttr_allocate=0, memAttr_device=1)


def _request(sequence, source=Source.MSHR, *, generation=1, **changes):
    base = _PIPE_BITS if source is Source.PIPE else _MSHR_BITS
    default_txn = 0x200 if source is Source.PIPE else 0x800
    bits = dict(base, txnID=default_txn + sequence)
    bits.update(changes)
    return leaf_request(Uid(generation, source, sequence), bits)


def _literal_address(request, addresses):
    """Use the frozen table for address. The field model supplies the other 25 fields."""
    base = request.expected

    def fields(slice_id):
        return dict(base.at_slice(slice_id), addr=addresses[slice_id])

    return replace(request, expected=replace(base, payload=fields))


async def _exchange(txreq_env, frame):
    return await txreq_env.exchange(txreq_env.plan(frame))


async def _settle(txreq_env, frame, *, pressure=False):
    return await txreq_env.settle(txreq_env.plan(frame), pressure=pressure)


def _present(observed, request):
    assert observed.out_valid
    assert observed.out_payload == request.expected.at_slice(observed.slice_id)


def _no_ingress(result):
    assert result.pipe_emitted is None and result.mshr_accepted is None
    assert not result.before.accepts_mshr


def _no_delivery(result):
    assert result.delivery is None and not result.before.delivers


def _quiet(result):
    _no_ingress(result)
    _no_delivery(result)
    assert not result.before.out_valid and not result.after.out_valid


def _accepted(txreq_env, result, request):
    assert result.before.accepts_mshr and result.mshr_accepted == request.uid
    status = txreq_env.status(request.uid)
    assert status.accepted_edge == result.before.edge
    assert status.delivered_edge is None and status.cancellation is None


def _delivered(txreq_env, result, request):
    assert result.before.delivers and result.delivery is not None
    assert result.delivery.uid == request.uid
    assert result.delivery.edge == result.before.edge
    assert result.delivery.payload == request.expected.at_slice(result.before.slice_id)
    status = txreq_env.status(request.uid)
    assert status.delivered_edge == result.before.edge
    assert status.cancellation is None and status.unqualified_edge is None
    if request.uid.source is Source.PIPE:
        assert status.accepted_edge is None
        assert status.offered_edge == status.pipe_candidate_edge < status.delivered_edge
    else:
        assert status.pipe_candidate_edge is None
        assert status.offered_edge <= status.accepted_edge < status.delivered_edge


async def _start(txreq_env, idle=_IDLE):
    reset = await _settle(txreq_env, replace(idle, reset=True))
    assert reset.reset and not reset.delivers and not reset.accepts_mshr
    assert not reset.out_valid and not reset.block and reset.mshr_ready
    _quiet(await _exchange(txreq_env, idle))


async def _launch(txreq_env, request, idle=_IDLE):
    result = await _exchange(txreq_env, replace(idle, **{request.uid.source.value: request}))
    _no_delivery(result)
    if request.uid.source is Source.PIPE:
        assert result.before.pipe_valid and not result.before.accepts_mshr
        assert result.pipe_emitted == result.pipe_candidate == request.uid
        assert result.mshr_accepted is None
        status = txreq_env.status(request.uid)
        assert status.offered_edge == status.pipe_candidate_edge == result.before.edge
        assert status.accepted_edge is None and status.delivered_edge is None
    else:
        _accepted(txreq_env, result, request)
        assert result.pipe_emitted is None
    return result


async def _fill(txreq_env, depth, *, first_sequence=0):
    """Build depth from individual observed MSHR accepts while stopped."""
    requests = [_request(first_sequence + index) for index in range(depth)]
    for index, request in enumerate(requests):
        idle = replace(_IDLE, slots=_NONMATCH) if index == 15 else _IDLE
        result = await _launch(txreq_env, request, idle)
        if index == 0:
            assert not result.before.out_valid
        _present(result.after, requests[0])
    return requests


async def _drain(txreq_env, requests, service=_SERVICE):
    """Use one service edge per planned UID, then observe two quiet edges."""
    for request in requests:
        result = await _exchange(txreq_env, service)
        _no_ingress(result)
        _delivered(txreq_env, result, request)
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)


async def _single(txreq_env, request, idle=_IDLE, *, ingress_probe=None, hold_probe=None):
    result = await _launch(txreq_env, request, ingress_probe or idle)
    assert not result.before.out_valid
    _present(result.after, request)
    held = await _exchange(txreq_env, hold_probe or idle)
    _no_ingress(held)
    _no_delivery(held)
    _present(held.before, request)
    _present(held.after, request)
    served = await _exchange(txreq_env, replace(idle, ready=True))
    _no_ingress(served)
    _delivered(txreq_env, served, request)
    assert not served.after.out_valid


def _pressure_levels(observed, blocked):
    assert (observed.block, observed.mshr_ready) == (blocked, not blocked)


async def _pressure_window(txreq_env, frame, blocked, head, edge):
    snapshot = await _settle(txreq_env, frame, pressure=True)
    assert snapshot.edge == edge
    assert not snapshot.pipe_valid and not snapshot.accepts_mshr and not snapshot.delivers
    _pressure_levels(snapshot, blocked)
    _present(snapshot, head)

@pytest.mark.scenario("TXREQ-S-SELECT-IDLE")
async def test_select_idle(txreq_env):
    """Change input bits without changing either valid. Then offer the same M."""
    await _start(txreq_env)
    pipe = _request(0, Source.PIPE)
    offered = _request(1, opcode=0x63)
    probes = replace(_SERVICE, invalid_pipe_bits=pipe.bits, invalid_mshr_bits=offered.bits)
    empty = await _exchange(txreq_env, probes)
    _quiet(empty)
    _pressure_levels(empty.before, False)
    assert empty.before.out_ready

    old = _request(0, opcode=0x12, addr=0x20)
    launch = await _launch(txreq_env, old)
    assert not launch.before.out_valid
    _present(launch.after, old)
    occupied = await _exchange(txreq_env, replace(probes, invalid_pipe_bits=dict(pipe.bits, addr=0x3F)))
    _no_ingress(occupied)
    _pressure_levels(occupied.before, False)
    _delivered(txreq_env, occupied, old)
    assert not occupied.after.out_valid
    assert txreq_env.status(offered.uid).offered_edge is None
    for _ in range(2):
        _quiet(await _exchange(txreq_env, probes))

    control = await _launch(txreq_env, offered, replace(_SERVICE, invalid_pipe_bits=pipe.bits))
    assert not control.before.out_valid
    _present(control.after, offered)
    await _drain(txreq_env, [offered])


@pytest.mark.scenario("TXREQ-S-PRESSURE-FIRST")
async def test_pressure_first(txreq_env):
    """Isolate slot 1 reservation classes at the FILL15 threshold."""
    await _start(txreq_env)
    requests = await _fill(txreq_env, 15)
    edge = (await _settle(txreq_env, _IDLE)).edge
    for slot, blocked in (
        (IDLE_SLOTS[0], True),
        (Slot(True, True, 2), False),
        (Slot(True, False, 1), False),
        (_MATCH, True),
    ):
        frame = replace(_IDLE, slots=(slot, *IDLE_SLOTS[1:]))
        await _pressure_window(txreq_env, frame, blocked, requests[0], edge)
    await _drain(txreq_env, requests)


@pytest.mark.scenario("TXREQ-S-PRESSURE-OTHER-SLOTS")
@pytest.mark.parametrize("index", [1, 2, 3], ids=["slot2", "slot3", "slot4"])
async def test_pressure_other_slots(txreq_env, index):
    await _start(txreq_env)
    requests = await _fill(txreq_env, 14)
    edge = (await _settle(txreq_env, _IDLE)).edge
    for slot, blocked in (
        (IDLE_SLOTS[index], False),
        (_MATCH, True),
        (Slot(False, True, 1), False),
        (Slot(True, False, 1), False),
        (Slot(True, True, 2), False),
        (Slot(True, True, 3), True),
    ):
        slots = list(IDLE_SLOTS)
        slots[index] = slot
        await _pressure_window(txreq_env, replace(_IDLE, slots=tuple(slots)), blocked, requests[0], edge)
    await _check_channel_pairs(txreq_env, index, requests[0], edge)
    await _drain(txreq_env, requests)

@pytest.mark.scenario("TXREQ-S-PRESSURE-ALL")
@pytest.mark.parametrize('depth,all_blocked,one_missing_blocked', [
    (10, False, False), (11, True, False), (12, True, True), (16, True, True),
], ids=["depth10", "depth11", "depth12", "depth16"])
async def test_pressure_all(txreq_env, depth, all_blocked, one_missing_blocked):
    """Check fixed threshold answers across independently built occupancy histories."""
    await _start(txreq_env)
    requests = await _fill(txreq_env, depth)
    full_vector = (_MATCH,) * 4
    vectors = [(full_vector, all_blocked)]
    for slot in range(4):
        missing = list(full_vector)
        missing[slot] = replace(_MATCH, valid=False)
        vectors.append((tuple(missing), one_missing_blocked))
    if depth == 16:
        vectors.append((_NONMATCH, True))
    edge = (await _settle(txreq_env, _IDLE)).edge
    for slots, blocked in vectors:
        frame = replace(_IDLE, slots=slots)
        await _pressure_window(txreq_env, frame, blocked, requests[0], edge)
        held = await _exchange(txreq_env, frame)
        _no_ingress(held)
        _no_delivery(held)
        _pressure_levels(held.before, blocked)
        _pressure_levels(held.after, blocked)
        _present(held.after, requests[0])
        edge += 1
    await _drain(txreq_env, requests)


@pytest.mark.scenario("TXREQ-S-PRESSURE-FULL-RELEASE")
async def test_pressure_full_release(txreq_env):
    await _start(txreq_env)
    old = await _fill(txreq_env, 16)
    pending = _request(16, addr=0x20, opcode=0x45)
    held_frame = replace(_IDLE, slots=_NONMATCH, mshr=pending)
    waiting = await _exchange(txreq_env, held_frame)
    _pressure_levels(waiting.before, True)
    assert waiting.mshr_accepted is None and not waiting.before.accepts_mshr
    _no_delivery(waiting)
    _present(waiting.after, old[0])
    assert txreq_env.status(pending.uid).offered_edge == waiting.before.edge
    assert txreq_env.status(pending.uid).accepted_edge is None

    release = await _exchange(txreq_env, replace(held_frame, ready=True))
    _pressure_levels(release.before, True)
    _pressure_levels(release.after, False)
    assert release.mshr_accepted is None and not release.before.accepts_mshr
    assert txreq_env.status(pending.uid).accepted_edge is None
    _delivered(txreq_env, release, old[0])
    _present(release.after, old[1])

    accept = await _exchange(txreq_env, held_frame)
    assert accept.before.edge == release.before.edge + 1
    _pressure_levels(accept.before, False)
    _accepted(txreq_env, accept, pending)
    _no_delivery(accept)
    _present(accept.after, old[1])
    await _drain(txreq_env, [*old[1:], pending])


@pytest.mark.scenario("TXREQ-S-PRESSURE-PIPE-BLOCK")
@pytest.mark.parametrize("with_pipe", [True, False], ids=["pipe", "no-pipe"])
async def test_pressure_pipe_block(txreq_env, with_pipe):
    await _start(txreq_env)
    old = await _fill(txreq_env, 15)
    pipe = _request(0, Source.PIPE)
    pending = _request(15, opcode=0x42, addr=0x20)
    selected = await _exchange(txreq_env, replace(_IDLE, pipe=pipe if with_pipe else None, mshr=pending))
    _pressure_levels(selected.before, True)
    _no_delivery(selected)
    assert selected.mshr_accepted is None and not selected.before.accepts_mshr
    assert txreq_env.status(pending.uid).accepted_edge is None
    launched = pipe.uid if with_pipe else None
    assert selected.pipe_emitted == selected.pipe_candidate == launched
    _present(selected.after, old[0])

    held_frame = replace(_IDLE, slots=_NONMATCH, mshr=pending)
    release = await _exchange(txreq_env, replace(held_frame, ready=True))
    _pressure_levels(release.before, with_pipe)
    _delivered(txreq_env, release, old[0])
    _present(release.after, old[1])
    if with_pipe:
        assert release.mshr_accepted is None and not release.before.accepts_mshr
        assert txreq_env.status(pending.uid).accepted_edge is None
        _pressure_levels(release.after, False)
        accept = await _exchange(txreq_env, held_frame)
        _accepted(txreq_env, accept, pending)
        _no_delivery(accept)
        assert accept.before.edge == release.before.edge + 1
        _present(accept.after, old[1])
        tail = [pipe, pending]
    else:
        _accepted(txreq_env, release, pending)
        assert txreq_env.status(pipe.uid).offered_edge is None
        tail = [pending]
    assert txreq_env.status(pending.uid).offered_edge == selected.before.edge
    await _drain(txreq_env, [*old[1:], *tail])


@pytest.mark.scenario("TXREQ-S-QUEUE-EMPTY")
@pytest.mark.parametrize("occupied", [False, True], ids=["empty", "old-head"])
async def test_queue_empty(txreq_env, occupied):
    await _start(txreq_env)
    old = _request(0, addr=0x20, opcode=0x12)
    incoming = _request(1)
    if occupied:
        launch = await _launch(txreq_env, old)
        assert not launch.before.out_valid
        _present(launch.after, old)
    result = await _exchange(txreq_env, replace(_SERVICE, mshr=incoming))
    _accepted(txreq_env, result, incoming)
    if occupied:
        _delivered(txreq_env, result, old)
    else:
        assert not result.before.out_valid
        _no_delivery(result)
    _present(result.after, incoming)
    served = await _exchange(txreq_env, _SERVICE)
    _no_ingress(served)
    _delivered(txreq_env, served, incoming)
    assert served.before.edge == result.before.edge + 1
    assert not served.after.out_valid
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)


@pytest.mark.scenario("TXREQ-S-QUEUE-CONCURRENT")
@pytest.mark.parametrize("ready", [True, False], ids=["ready", "stalled"])
async def test_queue_concurrent(txreq_env, ready):
    await _start(txreq_env)
    first, second = await _fill(txreq_env, 2)
    trailing = _request(2, addr=0x20, opcode=0x71)
    event = await _exchange(txreq_env, replace(_IDLE, ready=ready, mshr=trailing))
    _accepted(txreq_env, event, trailing)
    _present(event.before, first)
    if ready:
        _delivered(txreq_env, event, first)
        _present(event.after, second)
        remaining = [second, trailing]
    else:
        _no_delivery(event)
        _present(event.after, first)
        assert txreq_env.status(first.uid).delivered_edge is None
        remaining = [first, second, trailing]
    await _drain(txreq_env, remaining)


@pytest.mark.scenario("TXREQ-S-QUEUE-FULL-PIPE-PROBE")
@pytest.mark.parametrize('depth,ready', [
    (16, False), (16, True), (15, False),
], ids=["full-stalled", "full-serving", "nonfull"])
async def test_queue_full_pipe_probe(txreq_env, depth, ready):
    """Full pipe attempts probe leaf capacity. The product outcome remains OPEN."""
    await _start(txreq_env)
    old = await _fill(txreq_env, depth)
    pipe = _request(0, Source.PIPE)
    attempted = await _exchange(txreq_env, replace(_IDLE, ready=ready, pipe=pipe))
    assert attempted.before.pipe_valid and attempted.pipe_emitted == pipe.uid
    assert attempted.mshr_accepted is None and not attempted.before.accepts_mshr
    status = txreq_env.status(pipe.uid)
    assert status.offered_edge == attempted.before.edge and status.accepted_edge is None
    if depth == 16:
        assert attempted.pipe_candidate is None and status.pipe_candidate_edge is None
        assert status.unqualified_edge == attempted.before.edge
        tail = []
    else:
        assert attempted.pipe_candidate == pipe.uid and status.pipe_candidate_edge == attempted.before.edge
        assert status.unqualified_edge is None
        tail = [pipe]
    if ready:
        _delivered(txreq_env, attempted, old[0])
        _present(attempted.after, old[1])
        remaining = old[1:]
    else:
        _no_delivery(attempted)
        _present(attempted.after, old[0])
        remaining = old
    await _drain(txreq_env, [*remaining, *tail])
    if depth == 16:
        assert txreq_env.status(pipe.uid) == status


@pytest.mark.scenario("TXREQ-S-QUEUE-WRAP")
async def test_full_queue_forward_progress(txreq_env):
    """Fill all sixteen entries, hold the seventeenth, then resume FIFO service."""
    await _start(txreq_env)
    requests = [
        _request(index, opcode=0x07, addr=0x40 + index * 0x40)
        for index in range(16)
    ]

    for index, request in enumerate(requests):
        frame = replace(_IDLE, mshr=request)
        if index == 15:
            frame = replace(frame, slots=_NONMATCH)
        result = await _exchange(txreq_env, frame)
        _accepted(txreq_env, result, request)
        _no_delivery(result)
        if index == 0:
            assert not result.before.out_valid
        _present(result.after, requests[0])

    waiting = _request(16, opcode=0x07, addr=0x40 + 16 * 0x40)
    stalled = await _exchange(txreq_env, replace(_IDLE, mshr=waiting))
    assert stalled.before.mshr_valid and not stalled.before.accepts_mshr
    assert stalled.mshr_accepted is None
    assert not stalled.before.mshr_ready
    _no_delivery(stalled)
    _present(stalled.after, requests[0])

    release = await _exchange(txreq_env, replace(_SERVICE, mshr=waiting))
    assert not release.before.accepts_mshr
    assert release.mshr_accepted is None
    _delivered(txreq_env, release, requests[0])
    _present(release.after, requests[1])

    resumed = await _exchange(txreq_env, replace(_SERVICE, mshr=waiting))
    assert not resumed.before.accepts_mshr
    assert resumed.mshr_accepted is None
    assert not resumed.before.mshr_ready
    _delivered(txreq_env, resumed, requests[1])
    _present(resumed.after, requests[2])

    accepted = await _exchange(txreq_env, replace(_SERVICE, mshr=waiting))
    _accepted(txreq_env, accepted, waiting)
    _delivered(txreq_env, accepted, requests[2])
    _present(accepted.after, requests[3])

    await _drain(txreq_env, [*requests[3:], waiting])


@pytest.mark.scenario("TXREQ-S-QUEUE-WRAP")
@pytest.mark.parametrize("intermittent", [False, True], ids=["continuous", "intermittent"])
async def test_queue_wrap(txreq_env, intermittent):
    """Carry 36 distinct accepts through one epoch with two port milestones."""
    await _start(txreq_env)
    items = await _fill(txreq_env, 2)
    items.extend(_request(i, addr=(i % 4) * 0x20, opcode=i) for i in range(2, 36))
    delivery_edges = []
    for index, request in enumerate(items[2:], start=2):
        if intermittent and index % 4 == 2:
            launch = await _launch(txreq_env, request)
            _present(launch.after, items[len(delivery_edges)])
            hold = await _exchange(txreq_env, _IDLE)
            _no_ingress(hold)
            _no_delivery(hold)
            _present(hold.after, items[len(delivery_edges)])
            served = await _exchange(txreq_env, _SERVICE)
            _no_ingress(served)
        else:
            served = await _exchange(txreq_env, replace(_SERVICE, mshr=request))
            _accepted(txreq_env, served, request)
        _delivered(txreq_env, served, items[len(delivery_edges)])
        delivery_edges.append(served.before.edge)
        _present(served.after, items[len(delivery_edges)])

    await _drain(txreq_env, items[len(delivery_edges):])
    assert all(txreq_env.status(request.uid).accepted_edge is not None for request in items)
    edges = [txreq_env.status(request.uid).delivered_edge for request in items]
    assert edges[:len(delivery_edges)] == delivery_edges
    assert all(first < second for first, second in zip(edges, edges[1:]))
    for ordinal in (16, 32):
        before, milestone, after = edges[ordinal - 2:ordinal + 1]
        assert before < milestone < after


@pytest.mark.scenario("TXREQ-S-DELIVERY-GAPS")
@pytest.mark.parametrize("ready_pattern", [
    (True, True, True), (True, False, True, False, True),
], ids=["continuous", "gaps"])
async def test_delivery_gaps(txreq_env, ready_pattern):
    await _start(txreq_env)
    requests = await _fill(txreq_env, 3)
    next_uid = 0
    for ready in ready_pattern:
        request = requests[next_uid]
        result = await _exchange(txreq_env, replace(_IDLE, ready=ready))
        _no_ingress(result)
        assert result.before.out_ready is ready
        _present(result.before, request)
        if ready:
            _delivered(txreq_env, result, request)
            next_uid += 1
        else:
            _no_delivery(result)
            _present(result.after, request)
            assert txreq_env.status(request.uid).delivered_edge is None
    assert next_uid == len(requests)
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)


@pytest.mark.scenario("TXREQ-S-FIELDS-SOURCES")
async def test_fields_sources(txreq_env):
    await _start(txreq_env)
    pipe = _request(0, Source.PIPE)
    mshr = _request(0)
    await _single(
        txreq_env, pipe, ingress_probe=replace(_IDLE, invalid_mshr_bits=mshr.bits),
        hold_probe=replace(_IDLE, invalid_mshr_bits=dict(mshr.bits, opcode=0x45)),
    )
    await _single(
        txreq_env, mshr, ingress_probe=replace(_IDLE, invalid_pipe_bits=pipe.bits),
        hold_probe=replace(_IDLE, invalid_pipe_bits=dict(pipe.bits, opcode=0x63)),
    )
    await _check_invalid_pipe_and_drain(txreq_env, mshr)


@pytest.mark.scenario("TXREQ-S-FIELDS-BITS")
@pytest.mark.parametrize("source", [Source.PIPE, Source.MSHR], ids=["pipe", "mshr"])
async def test_fields_bits(txreq_env, source):
    """Vary one named field from the zero-attribute baseline per transaction."""
    await _start(txreq_env)
    baseline = dict.fromkeys(_ATTRIBUTES, 0)
    baseline.update(txnID=0x001, opcode=1, pCrdType=0, likelyshared=0,
                    allowRetry=0, expCompAck=0)
    variants = [
        ("txnID", 0x801), ("opcode", 0x41), ("pCrdType", 8),
        ("likelyshared", 1), ("allowRetry", 1), ("expCompAck", 1),
        *((name, 1) for name in _ATTRIBUTES),
    ]
    if source is Source.MSHR:
        variants.extend([("qos", 11), ("order", 1), ("snpAttr", 1)])
    await _single(txreq_env, _request(0, source, **baseline))
    for sequence, (name, value) in enumerate(variants, start=1):
        await _single(txreq_env, _request(sequence, source, **dict(baseline, **{name: value})))
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)


@pytest.mark.scenario("TXREQ-S-FIELDS-HISTORY")
async def test_fields_history(txreq_env):
    await _start(txreq_env)
    pipe = _request(0, Source.PIPE)
    first = _request(0, addr=0x20, opcode=0x15)
    later = _request(1, addr=0, opcode=0x41, expCompAck=0, snpAttr=1)
    sent = await _launch(txreq_env, pipe)
    assert not sent.before.out_valid
    _present(sent.after, pipe)
    accepted = await _launch(txreq_env, first, replace(_IDLE, invalid_pipe_bits=pipe.bits))
    _present(accepted.before, pipe)
    _present(accepted.after, pipe)

    for opcode in (0x55, 0x7F):
        invalid_pipe = dict(pipe.bits, opcode=opcode, addr=0x3F)
        held = await _exchange(txreq_env, replace(
            _IDLE, invalid_pipe_bits=invalid_pipe, invalid_mshr_bits=later.bits,
        ))
        _no_ingress(held)
        _no_delivery(held)
        _present(held.before, pipe)
        _present(held.after, pipe)
        assert txreq_env.status(pipe.uid).delivered_edge is None
    next_item = await _launch(txreq_env, later, replace(_IDLE, invalid_pipe_bits=invalid_pipe))
    _present(next_item.before, pipe)
    _present(next_item.after, pipe)
    await _drain(txreq_env, [pipe, first, later])


# Literal output addresses at each slice for inputs 0, bit 5, bit 6 and bit 45.
_FIXED_ADDRESSES = {
    0: (0x0, 0x20, 0x100, 0x800000000000),
    1: (0x40, 0x60, 0x140, 0x800000000040),
    2: (0x80, 0xA0, 0x180, 0x800000000080),
    3: (0xC0, 0xE0, 0x1C0, 0x8000000000C0),
}


@pytest.mark.scenario("TXREQ-S-ADDRESS-FIXED")
@pytest.mark.parametrize("source", [Source.PIPE, Source.MSHR], ids=["pipe", "mshr"])
@pytest.mark.parametrize("slice_id", [0, 1, 2, 3], ids=["slice0", "slice1", "slice2", "slice3"])
async def test_address_fixed(txreq_env, source, slice_id):
    idle = replace(_IDLE, slice_id=slice_id)
    await _start(txreq_env, idle)
    inputs = (0, 1 << 5, 1 << 6, 1 << 45)
    for sequence, (address, expected) in enumerate(zip(inputs, _FIXED_ADDRESSES[slice_id], strict=True)):
        request = _literal_address(_request(sequence, source, addr=address), {slice_id: expected})
        await _single(txreq_env, request, idle)
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)


@pytest.mark.scenario("TXREQ-S-ADDRESS-HIGH-PROBE")
async def test_address_high_probe(txreq_env):
    """High-bit projection probe and a bit-6-clear control at slice 2."""
    await _start(txreq_env)
    samples = (
        (0x000000000040, 0x180), (0x400000000040, 0x180),
        (0x800000000040, 0x180), (0xC00000000040, 0x180), (0, 0x80),
    )
    for sequence, (address, expected) in enumerate(samples):
        request = _literal_address(_request(sequence, addr=address), {2: expected})
        await _single(txreq_env, request)

    # Isolate address from txnID. Each _single drains before the ID is reused.
    for sequence, (address, expected) in enumerate(samples, start=len(samples)):
        probe = _request(sequence, Source.MSHR, txnID=0x800, addr=address)
        assert probe.bits == dict(_MSHR_BITS, txnID=0x800, addr=address)
        await _single(txreq_env, _literal_address(probe, {2: expected}))
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)


@pytest.mark.scenario("TXREQ-S-ADDRESS-LIVE-PROBE")
async def test_address_live_probe(txreq_env):
    idle = replace(_IDLE, slice_id=0)
    await _start(txreq_env, idle)
    request = _literal_address(_request(0), {0: 0x100, 1: 0x140, 3: 0x1C0, 2: 0x180})
    launch = await _launch(txreq_env, request, idle)
    assert not launch.before.out_valid
    _present(launch.after, request)
    held = await _exchange(txreq_env, idle)
    _no_delivery(held)
    _present(held.before, request)
    assert held.before.out_payload == held.after.out_payload == launch.after.out_payload

    fixed_fields = dict(held.after.out_payload)
    fixed_fields.pop("addr")
    for slice_id in (0, 1, 3, 2):
        settled = await _settle(txreq_env, replace(_IDLE, slice_id=slice_id))
        assert settled.edge == held.before.edge + 1
        assert not settled.accepts_mshr and not settled.delivers
        _present(settled, request)
        assert {name: value for name, value in settled.out_payload.items()
                if name != "addr"} == fixed_fields
        assert txreq_env.status(request.uid).delivered_edge is None
    await _drain(txreq_env, [request])


async def _release_history(txreq_env, empty, request):
    """Run only with a reviewed first issue. Never infer a request from the response."""
    assert request.uid == Uid(0, Source.MSHR, 0)
    expected = request.expected.at_slice(0)
    assert len(expected) == 26

    idle = Cycle(slice_id=0)
    service = replace(idle, ready=True)

    launch = await _launch(txreq_env, request, idle)
    assert launch.before.edge == 2 and not launch.before.out_valid
    assert launch.before.mshr_payload == request.bits
    assert launch.mshr_offered == launch.mshr_accepted == request.uid
    assert launch.after.out_valid and launch.after.out_payload == expected

    served = await _exchange(txreq_env, service)
    _no_ingress(served)
    assert served.before.edge == 3 and served.before.out_payload == expected
    _delivered(txreq_env, served, request)
    assert not served.after.out_valid

    results = [empty, launch, served]
    for _ in range(2):
        tail = await _exchange(txreq_env, service)
        _quiet(tail)
        results.append(tail)
    txreq_env.check_simulation_convergence(results, request.uid)
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
    # Retain only release-relative, qualified observations for the pair.
    return tuple(
        (event.before.edge, event.before.mshr_valid, event.before.mshr_ready,
         event.before.mshr_payload if event.before.mshr_valid else None,
         event.mshr_offered, event.mshr_accepted, event.before.out_ready,
         event.before.out_valid, event.before.delivers, event.delivery,
         event.before.out_payload if event.before.out_valid else None,
         event.after.out_valid, event.after.out_payload if event.after.out_valid else None)
        for event in results
    )


# Only enter a (bits, Expected) pair after reconciling a permitted first issue
# with the pinned MSHR and MSHRCtl history. See PROTOCOL-LEGAL in the spec.
# The constructor selftest and legacy port patterns are deliberately excluded.
# Pinned MSHR.scala 133-156, 273-275, 365-428. One admitted NtoT miss,
# all entries idle before allocation. Entry 0 supplies txnID, not the UID.
_COLD_MISS = MappingProxyType({
    "qos": 14, "tgtID": 0, "txnID": 0, "opcode": 0x07, "size": 6,
    "addr": 0x20000000, "likelyshared": 0, "allowRetry": 1, "order": 0,
    "pCrdType": 0, "memAttr_allocate": 1, "memAttr_cacheable": 1,
    "memAttr_device": 0, "memAttr_ewa": 1, "snpAttr": 1, "expCompAck": 1,
})

# Original system line and E.b read attributes, independent of the drive.
# NS and MPAM check the conditional default profile only (see verification spec).
_COLD_DELIVERY = MappingProxyType({
    "qos": 14, "txnID": 0, "returnNID": 0, "stashNIDValid": 0,
    "returnTxnID": 0, "opcode": 0x07, "addr": 0x80000000, "ns": 0,
    "likelyshared": 0, "allowRetry": 1, "order": 0, "pCrdType": 0,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 0,
    "memAttr_ewa": 1, "snpAttr": 1, "lpIDWithPadding": 0, "snoopMe": 0,
    "expCompAck": 1, "tagOp": 0, "traceTag": 0, "mpam_perfMonGroup": 0,
    "mpam_partID": 0, "mpam_mpamNS": 0, "rsvdc": 0,
})


def _cold_delivery(slice_id):
    if slice_id != 0:
        raise ValueError("cold miss is bound to Slice 0")
    return _COLD_DELIVERY


# The prior delivery froze the producer precondition and the 26-field answer
# in previous_project/docs/spec/verification/txreq.md ("Slice 0 冷态首发的条件与字段").
# Reuse that reviewed profile for the current baseline only after checking the
# current TXREQ and Queue16_CHIREQ interfaces/projection against that record.
# Product CHI/reset legality remains OPEN-PROTOCOL-01 and OPEN-RESET-01.
_COLD_MISS_BASIS = (
    "inherited reviewed producer/CHI profile; current TXREQ interface and "
    "projection checked; OPEN-PROTOCOL-01, OPEN-RESET-01"
)

# Reviewed first-issue profiles are baseline-specific. Keep each binding with
# its exact provenance and never derive an expected payload from DUT output.
_CURRENT_BASELINE = "public-9b0eeb0a5"
_REVIEWED_FIRST_ISSUES = {
    ("public-292ba8ef6", "DefaultConfig", 0): (
        _COLD_MISS,
        Expected("TXREQ-S-RESET-CONVERGENCE, admitted Slice 0 NtoT, CHI E.b A-2/A-3",
                 _cold_delivery),
    ),
    ("public-9b0eeb0a5", "DefaultConfig", 0): (
        _COLD_MISS,
        Expected(_COLD_MISS_BASIS, _cold_delivery),
    ),
}
_RESET_PAIR = pytest.StashKey[dict]()


@pytest.mark.scenario("TXREQ-S-RESET-CONVERGENCE")
@pytest.mark.parametrize("txreq_precondition", ["high", "low"], indirect=True)
@pytest.mark.parametrize('txreq_native_dut', [None, 0, 1], indirect=True)
async def test_reset_convergence(txreq_env, txreq_precondition, txreq_seed, request):
    """Check independent release obligations, then compare both histories."""
    level = {"high": 1, "low": 0}[txreq_precondition]
    assert txreq_env._reset_trace == ((0, level),) + ((1, 1), (0, 1), (0, 0)) * 50
    session = request.session
    mode = request.node.callspec.params['txreq_native_dut']
    selected = [
        item.callspec.params["txreq_precondition"] for item in session.items
        if item.parent is request.node.parent
        and getattr(item, "originalname", None) == request.node.originalname
        and item.callspec.params['txreq_native_dut'] == mode
    ]
    assert sorted(selected) == ["high", "low"], "select both reset preconditions together"
    pairs = session.stash.setdefault(_RESET_PAIR, {})
    pair = pairs.setdefault(mode, {})
    assert level not in pair

    # Bind the same reviewed input and independent answer before observing
    # either output. Never select a payload in response to DUT readback.
    profile = _REVIEWED_FIRST_ISSUES.get((_CURRENT_BASELINE, "DefaultConfig", 0))
    issued = None
    if profile is not None:
        bits, expected = profile
        issued = first_read_unique(bits, expected=expected)

    empty = await _exchange(txreq_env, Cycle(slice_id=0))
    _quiet(empty)
    _pressure_levels(empty.before, False)
    _pressure_levels(empty.after, False)
    assert empty.before.edge == 1
    if issued is None:
        await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
        raise LookupError(
            f"PROTOCOL-LEGAL: no reviewed {_CURRENT_BASELINE} DefaultConfig Slice 0 "
            "MSHR first issue with CHI field applicability. Only empty release checked."
        )

    history = await _release_history(txreq_env, empty, issued)
    pair[level] = (txreq_seed, issued.uid, issued.bits, issued.expected.at_slice(0), history)
    if len(pair) == 2:
        assert pair[1] == pair[0], "post-reset histories differ"
        for prior in pairs.values():
            if len(prior) == 2:
                assert pair[1] == prior[1], "startup modes changed checked delivery"


@pytest.mark.scenario("TXREQ-S-RESET-EMPTY")
@pytest.mark.parametrize("assert_reset", [True, False], ids=["reset", "no-reset"])
async def test_reset_empty(txreq_env, assert_reset):
    await _start(txreq_env)
    old = await _settle(txreq_env, _IDLE)
    window = await _settle(txreq_env, replace(_IDLE, reset=assert_reset))
    assert window.edge == old.edge and window.reset is assert_reset
    assert not window.delivers and not window.accepts_mshr and not window.out_valid
    _pressure_levels(window, False)
    _quiet(await _exchange(txreq_env, _IDLE))

    fresh = _request(0, generation=2 if assert_reset else 1, opcode=0x21)
    launch = await _launch(txreq_env, fresh)
    assert not launch.before.out_valid
    _present(launch.after, fresh)
    await _drain(txreq_env, [fresh])


@pytest.mark.scenario("TXREQ-S-RESET-OCCUPIED")
@pytest.mark.parametrize('depth,assert_reset', [
    (4, True), (4, False), (16, True), (16, False),
], ids=["partial-reset", "partial-no-reset", "full-reset", "full-no-reset"])
async def test_occupied_reset_depth_variants(txreq_env, depth, assert_reset):
    """Withdraw multiple old local obligations, including a FILL16 history."""
    await _start(txreq_env)
    old = await _fill(txreq_env, depth)
    delivered = None
    if depth == 4:
        delivered, *old = old
        result = await _exchange(txreq_env, _SERVICE)
        _delivered(txreq_env, result, delivered)
        delivered_status = txreq_env.status(delivered.uid)

    held = await _settle(txreq_env, _IDLE)
    _present(held, old[0])
    assert not held.accepts_mshr and not held.delivers
    for request in old:
        status = txreq_env.status(request.uid)
        assert status.accepted_edge is not None and status.delivered_edge is None
    window = await _settle(txreq_env, replace(_IDLE, reset=assert_reset))
    assert window.edge == held.edge and window.reset is assert_reset
    assert not window.accepts_mshr and not window.delivers
    if assert_reset:
        assert not window.out_valid
        _pressure_levels(window, False)
        cancelled = [txreq_env.status(request.uid) for request in old]
        for status in cancelled:
            assert status.offered_edge == status.accepted_edge
            assert status.delivered_edge is None and status.unqualified_edge is None
            assert status.cancellation == Cancellation("local", window.edge)
        for _ in range(2):
            _quiet(await _exchange(txreq_env, _SERVICE))
        fresh = _request(depth, generation=2, addr=0x20, opcode=0x6A)
        launch = await _launch(txreq_env, fresh)
        assert not launch.before.out_valid
        _present(launch.after, fresh)
        await _drain(txreq_env, [fresh])
        assert [txreq_env.status(request.uid) for request in old] == cancelled
    else:
        _present(window, old[0])
        _pressure_levels(window, depth == 16)
        await _drain(txreq_env, old)
    if delivered is not None:
        assert txreq_env.status(delivered.uid) == delivered_status


@pytest.mark.random
@pytest.mark.native_seed(1)
@pytest.mark.scenario("TXREQ-S-FIELDS-BITS")
@pytest.mark.scenario("TXREQ-S-QUEUE-WRAP")
@pytest.mark.scenario("TXREQ-S-QUEUE-CONCURRENT")
async def test_random_queue_history(txreq_env, txreq_rng):
    """Exercise seeded MSHR payload combinations and FIFO service histories."""
    await _start(txreq_env)
    pending = []
    txn_ids = txreq_rng.sample(range(1 << 12), 40)

    def check_head(observed):
        if pending:
            _present(observed, pending[0])
        else:
            assert not observed.out_valid

    for sequence, txn_id in enumerate(txn_ids):
        if len(pending) == 15:
            release = await _exchange(txreq_env, _SERVICE)
            _no_ingress(release)
            check_head(release.before)
            _delivered(txreq_env, release, pending.pop(0))
            check_head(release.after)

        for _ in range(txreq_rng.randrange(3)):
            held = await _exchange(txreq_env, _IDLE)
            _no_ingress(held)
            _no_delivery(held)
            check_head(held.before)
            check_head(held.after)

        request = _request(
            sequence,
            txnID=txn_id,
            tgtID=txreq_rng.randrange(1 << 11),
            addr=txreq_rng.getrandbits(48),
            opcode=txreq_rng.randrange(1 << 7),
            qos=txreq_rng.randrange(1 << 4),
            size=txreq_rng.randrange(1 << 3),
            likelyshared=txreq_rng.randrange(2),
            allowRetry=txreq_rng.randrange(2),
            order=txreq_rng.randrange(1 << 2),
            pCrdType=txreq_rng.randrange(1 << 4),
            memAttr_allocate=txreq_rng.randrange(2),
            memAttr_cacheable=txreq_rng.randrange(2),
            memAttr_device=txreq_rng.randrange(2),
            memAttr_ewa=txreq_rng.randrange(2),
            snpAttr=txreq_rng.randrange(2),
            expCompAck=txreq_rng.randrange(2),
        )
        ready = bool(txreq_rng.getrandbits(1))
        event = await _exchange(txreq_env, replace(_IDLE, ready=ready, mshr=request))
        check_head(event.before)
        if pending and ready:
            _delivered(txreq_env, event, pending.pop(0))
        else:
            _no_delivery(event)
        _accepted(txreq_env, event, request)
        pending.append(request)
        check_head(event.after)

    await _drain(txreq_env, pending)


@pytest.mark.scenario("TXREQ-S-PRESSURE-FIRST")
async def test_first_slot_at_fourteen(txreq_env):
    """The reserved slot alone fits at 14. A matching task consumes the margin."""
    await _start(txreq_env)
    old = await _fill(txreq_env, 14)
    edge = (await _settle(txreq_env, _IDLE)).edge
    await _pressure_window(txreq_env, _IDLE, False, old[0], edge)
    # Frozen leaf contrasts, with the same old head and no intervening clock.
    for channel, blocked in ((1, True), (3, True), (5, True), (7, True),
                             (0, False), (2, False), (4, False), (6, False)):
        slot = Slot(True, True, channel)
        frame = replace(_IDLE, slots=(slot, *IDLE_SLOTS[1:]))
        await _pressure_window(txreq_env, frame, blocked, old[0], edge)
    non_task = (Slot(True, False, 1), *IDLE_SLOTS[1:])
    await _pressure_window(txreq_env, replace(_IDLE, slots=non_task), False, old[0], edge)
    await _pressure_window(txreq_env, _IDLE, False, old[0], edge)
    await _drain(txreq_env, old)


@pytest.mark.scenario("TXREQ-S-PRESSURE-FIRST")
async def test_slot_return_without_service(txreq_env):
    """At 15 entries only the s2 return can admit the held sixteenth UID."""
    await _start(txreq_env)
    old = await _fill(txreq_env, 15)
    pending = _request(15)
    reserved = replace(_IDLE, mshr=pending)
    waiting = await _exchange(txreq_env, reserved)
    _pressure_levels(waiting.before, True)
    _no_ingress(waiting)
    _no_delivery(waiting)
    _present(waiting.after, old[0])
    assert waiting.mshr_offered == pending.uid
    assert txreq_env.status(pending.uid).accepted_edge is None

    returned = replace(reserved, slots=_NONMATCH)
    window = await _settle(txreq_env, returned)
    assert window.edge == waiting.before.edge + 1 and not window.out_ready
    _pressure_levels(window, False)
    _present(window, old[0])
    assert window.mshr_payload == waiting.before.mshr_payload == pending.bits
    assert txreq_env.status(pending.uid).accepted_edge is None
    accepted = await _exchange(txreq_env, returned)
    assert accepted.before.edge == window.edge
    _pressure_levels(accepted.before, False)
    _accepted(txreq_env, accepted, pending)
    _no_delivery(accepted)
    _present(accepted.after, old[0])
    _pressure_levels(accepted.after, True)
    assert txreq_env.status(pending.uid).offered_edge == waiting.before.edge
    await _drain(txreq_env, [*old, pending])


async def _check_channel_pairs(txreq_env, index, head, edge):
    """Probe the q=14 threshold without clocking or sampling functional bins."""
    async def observe(slots, blocked):
        sample = await _settle(txreq_env, replace(_IDLE, slots=slots))
        assert sample.edge == edge and sample.observed_depth == 14
        assert sample.slots == slots and sample.slice_id == _IDLE.slice_id
        assert not sample.reset and not sample.pipe_valid and not sample.mshr_valid
        assert not sample.out_ready and not sample.accepts_mshr and not sample.delivers
        _present(sample, head)
        _pressure_levels(sample, blocked)
        return sample

    # Frozen OTHER-SLOTS answers. Channel zero is still a valid task.
    for low, high, blocked in ((0, 4, False), (1, 5, True), (2, 6, False), (3, 7, True)):
        for channel in (low, high):
            slots = list(IDLE_SLOTS)
            slots[index] = Slot(True, True, channel)
            sample = await observe(tuple(slots), blocked)

        # A decoder that inverts its decision on bit 2 must fail on each high member.
        wrong_block = blocked ^ bool(sample.slots[index].channel & 4)
        wrong = replace(sample, block=wrong_block, mshr_ready=not wrong_block)
        with pytest.raises(AssertionError):
            _pressure_levels(wrong, blocked)

    await observe(IDLE_SLOTS, False)


async def _check_invalid_pipe_and_drain(txreq_env, reference):
    """Keep M fixed. Change one invalid P field in just one of two windows."""
    # Match M in the three fields under test. Other invalid inputs stay idle.
    baseline = dict.fromkeys(_PIPE_BITS, 0)
    baseline.update(addr=0x40, txnID=0x800, tgtID=2)
    control = replace(_IDLE, invalid_pipe_bits=baseline)
    # Complements distinguish even a single wrong source bit. Slice 2 stays fixed.
    changes = [("addr", 0xFFFFFFFFFFBF), ("txnID", 0x7FF), ("tgtID", 0x7FD)]
    # Drive one SrcID bit per trial, only on the invalid Pipe input.
    changes.extend(("srcID", 1 << bit) for bit in (2, 7, 8))
    trials = [(None, None, None)]
    trials.extend((phase, field, value) for phase in ("accept", "stall") for field, value in changes)
    for sequence, (phase, field, value) in enumerate(trials, start=1):
        request = _literal_address(_request(sequence, txnID=0x800), {2: 0x180})
        assert request.bits == reference.bits
        assert request.expected.at_slice(2) == reference.expected.at_slice(2)
        ingress = hold = control
        if field is not None:
            variant = replace(control, invalid_pipe_bits={**baseline, field: value})
            if phase == "accept":
                ingress = variant
            else:
                hold = variant

        accepted = await _launch(txreq_env, request, ingress)
        assert not accepted.before.out_valid
        assert accepted.before.mshr_payload == request.bits
        assert accepted.mshr_offered == accepted.mshr_accepted == request.uid
        _present(accepted.after, request)

        stalled = await _exchange(txreq_env, hold)
        _no_ingress(stalled)
        _no_delivery(stalled)
        _present(stalled.before, request)
        _present(stalled.after, request)
        assert txreq_env.status(request.uid).delivered_edge is None
        for result, frame in ((accepted, ingress), (stalled, hold)):
            assert result.pipe_candidate is None and result.pipe_emitted is None
            for sample in (result.before, result.after):
                assert not sample.pipe_valid and not sample.out_ready
                assert sample.invalid_pipe_bits == frame.invalid_pipe_bits
                assert sample.slice_id == 2
                _pressure_levels(sample, False)

        # Inject only into a copy of a checked, valid head. P.addr[45] would
        # leak to O.addr[47], P.txnID[4] to O.txnID[4]. No O.tgtID exists.
        if field in ("addr", "txnID"):
            observed = accepted.after if phase == "accept" else stalled.before
            src_bit, out_bit = (45, 47) if field == "addr" else (4, 4)
            assert (observed.invalid_pipe_bits[field] >> src_bit) & 1
            mixed = dict(observed.out_payload)
            mixed[field] |= 1 << out_bit
            corrupt = replace(observed, out_payload=mixed)
            with pytest.raises(AssertionError):
                _present(corrupt, request)

        served = await _exchange(txreq_env, replace(control, ready=True))
        _no_ingress(served)
        assert not served.before.pipe_valid
        assert served.before.invalid_pipe_bits == baseline
        _present(served.before, request)
        _delivered(txreq_env, served, request)
        assert not served.after.out_valid
        assert served.before.edge == stalled.before.edge + 1 == accepted.before.edge + 2
        _quiet(await _exchange(txreq_env, _SERVICE))
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
