"""Fixed Slice 2 leaf checks from the TXREQ verification spec.

Opcode 1 and the literal field answers characterize this local interface.
They provide no evidence of producer permission or product reset behavior.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txreq.coverage import Source
from suites.cache.l2.testbenches.txreq.model import leaf_request
from suites.cache.l2.testbenches.txreq.transactions import Cancellation, Cycle, Uid

pytestmark = pytest.mark.api

_IDLE = Cycle(slice_id=2)
_SERVICE = replace(_IDLE, ready=True)

# Frozen field sample from the verification spec and test_envcheck.py.
_MSHR_BITS = {
    "qos": 3, "tgtID": 2, "txnID": 0x831, "opcode": 1, "size": 6, "addr": 0x40,
    "likelyshared": 0, "allowRetry": 1, "order": 2, "pCrdType": 0,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 0,
    "memAttr_ewa": 0, "snpAttr": 0, "expCompAck": 1,
}
_MSHR_HEAD = {
    "qos": 3, "txnID": 0x831, "returnNID": 0, "stashNIDValid": 0,
    "returnTxnID": 0, "opcode": 1, "addr": 0x180, "ns": 0, "likelyshared": 0,
    "allowRetry": 1, "order": 2, "pCrdType": 0, "memAttr_allocate": 1,
    "memAttr_cacheable": 1, "memAttr_device": 0, "memAttr_ewa": 0,
    "snpAttr": 0, "lpIDWithPadding": 0, "snoopMe": 0, "expCompAck": 1,
    "tagOp": 0, "traceTag": 0, "mpam_perfMonGroup": 0, "mpam_partID": 0,
    "mpam_mpamNS": 0, "rsvdc": 0,
}
_PIPE_BITS = {
    name: value for name, value in _MSHR_BITS.items()
    if name not in {"qos", "size", "order", "snpAttr"}
}
_PIPE_BITS.update(srcID=3, txnID=0x341)
_PIPE_HEAD = dict(_MSHR_HEAD, txnID=0x341, qos=14, order=0, snpAttr=1)


def _mshr(sequence=0, *, generation=1, **changes):
    fields = dict(_MSHR_BITS, txnID=_MSHR_BITS["txnID"] + sequence)
    fields.update(changes)
    return leaf_request(Uid(generation, Source.MSHR, sequence), fields)


def _pipe():
    return leaf_request(Uid(1, Source.PIPE, 0), _PIPE_BITS)


async def _exchange(txreq_env, frame):
    result = await txreq_env.exchange(txreq_env.plan(frame))
    sampled = result.before
    # Match the public event API to the original input and the observed edge.
    # A waiting offer keeps its UID, even when an older head is delivered.
    mshr_uid = frame.mshr.uid if frame.mshr is not None else None
    assert result.mshr_offered == mshr_uid
    assert sampled.mshr_valid == (mshr_uid is not None)
    if frame.mshr is not None:
        assert sampled.mshr_payload == frame.mshr.bits
    handshake = sampled.mshr_valid and sampled.mshr_ready and not sampled.reset
    assert result.mshr_accepted == (mshr_uid if handshake else None)

    pipe_uid = frame.pipe.uid if frame.pipe is not None else None
    assert result.pipe_emitted == pipe_uid
    assert sampled.pipe_valid == (pipe_uid is not None)
    if frame.pipe is not None:
        assert sampled.pipe_payload == frame.pipe.bits
    # These histories stay non-full. A candidate has no hardware acknowledgement.
    assert result.pipe_candidate == pipe_uid
    assert (result.delivery is not None) == (
        sampled.out_valid and sampled.out_ready and not sampled.reset
    )
    return result


async def _settle(txreq_env, frame):
    return await txreq_env.settle(txreq_env.plan(frame))


def _check_quiet(result):
    assert result.pipe_emitted is None
    assert result.mshr_accepted is None
    assert result.delivery is None
    assert not result.before.out_valid and not result.after.out_valid


def _check_delivery(result, request, payload):
    assert result.delivery is not None
    assert result.delivery.uid == request.uid
    assert result.delivery.edge == result.before.edge
    assert result.before.delivers
    assert result.before.out_payload == result.delivery.payload == payload


async def _start(txreq_env):
    reset = await _settle(txreq_env, replace(_IDLE, reset=True))
    assert reset.reset and not reset.accepts_mshr and not reset.delivers
    _check_quiet(await _exchange(txreq_env, _IDLE))


@pytest.mark.scenario("TXREQ-S-SELECT-PIPE")
async def test_pipe_presentation_and_local_delivery(txreq_env):
    await _start(txreq_env)
    pipe = _pipe()

    probe = replace(_IDLE, pipe=pipe, invalid_mshr_bits=dict(_MSHR_BITS, opcode=0x61))
    launch = await _exchange(txreq_env, probe)
    assert launch.before.pipe_valid and not launch.before.mshr_valid
    assert not launch.before.mshr_ready and not launch.before.block
    assert launch.pipe_emitted == launch.pipe_candidate == pipe.uid
    assert launch.mshr_accepted is None
    assert launch.delivery is None and not launch.before.out_valid
    assert launch.after.out_valid and launch.after.out_payload == _PIPE_HEAD
    assert txreq_env.status(pipe.uid).delivered_edge is None

    held = await _exchange(txreq_env, _IDLE)
    assert held.pipe_emitted is None and held.mshr_accepted is None
    assert held.before.out_valid and held.before.out_payload == _PIPE_HEAD
    assert held.after.out_valid and held.after.out_payload == _PIPE_HEAD
    assert held.delivery is None and txreq_env.status(pipe.uid).delivered_edge is None

    served = await _exchange(txreq_env, _SERVICE)
    _check_delivery(served, pipe, _PIPE_HEAD)
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
    status = txreq_env.status(pipe.uid)
    assert status.offered_edge == status.pipe_candidate_edge == launch.before.edge
    assert status.accepted_edge is None
    assert status.delivered_edge == served.before.edge
    assert status.cancellation is None and status.unqualified_edge is None


@pytest.mark.scenario("TXREQ-S-SELECT-MSHR", "TXREQ-S-DELIVERY-STALL")
async def test_mshr_acceptance_and_backpressure(txreq_env):
    await _start(txreq_env)
    first, second = _mshr(), _mshr(1, addr=0, allowRetry=0)
    second_head = dict(_MSHR_HEAD, txnID=0x832, addr=0x80, allowRetry=0)

    for _ in range(2):
        idle = await _exchange(txreq_env, _SERVICE)
        assert idle.before.mshr_ready and idle.before.out_ready
        _check_quiet(idle)
    assert txreq_env.status(first.uid).offered_edge is None

    launch = await _exchange(txreq_env, replace(_IDLE, mshr=first))
    assert launch.before.accepts_mshr and launch.mshr_accepted == first.uid
    assert launch.delivery is None and not launch.before.out_valid
    assert launch.after.out_valid and launch.after.out_payload == _MSHR_HEAD
    enqueue = await _exchange(txreq_env, replace(_IDLE, mshr=second))
    assert enqueue.mshr_accepted == second.uid and enqueue.delivery is None
    assert enqueue.before.out_valid and enqueue.before.out_payload == _MSHR_HEAD
    assert enqueue.after.out_valid and enqueue.after.out_payload == _MSHR_HEAD

    for opcode in (0x11, 0x42, 0x73):
        probe = replace(
            _IDLE,
            invalid_pipe_bits=dict(_PIPE_BITS, opcode=opcode, addr=0),
            invalid_mshr_bits=dict(_MSHR_BITS, opcode=opcode, addr=0x20),
        )
        held = await _exchange(txreq_env, probe)
        assert not held.before.pipe_valid and not held.before.mshr_valid
        assert held.before.out_valid and held.before.out_payload == _MSHR_HEAD
        assert held.after.out_valid and held.after.out_payload == _MSHR_HEAD
        assert held.mshr_accepted is None and held.delivery is None
    for request in (first, second):
        assert txreq_env.status(request.uid).delivered_edge is None

    served_first = await _exchange(txreq_env, _SERVICE)
    _check_delivery(served_first, first, _MSHR_HEAD)
    assert served_first.after.out_valid and served_first.after.out_payload == second_head
    served_second = await _exchange(txreq_env, _SERVICE)
    _check_delivery(served_second, second, second_head)
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
    for request, accepted, served in (
        (first, launch, served_first), (second, enqueue, served_second)
    ):
        status = txreq_env.status(request.uid)
        assert status.offered_edge == status.accepted_edge == accepted.before.edge
        assert status.delivered_edge == served.before.edge
        assert status.pipe_candidate_edge is None and status.cancellation is None


@pytest.mark.scenario("TXREQ-S-SELECT-BOTH")
@pytest.mark.parametrize("with_pipe", [True, False], ids=["competing", "mshr-only"])
async def test_source_selection_with_old_head(txreq_env, with_pipe):
    await _start(txreq_env)
    old, waiting, pipe = _mshr(), _mshr(1, addr=0, allowRetry=0), _pipe()
    waiting_head = dict(_MSHR_HEAD, txnID=0x832, addr=0x80, allowRetry=0)
    accepted_old = await _exchange(txreq_env, replace(_IDLE, mshr=old))
    assert accepted_old.mshr_accepted == old.uid
    assert not accepted_old.before.out_valid and accepted_old.delivery is None
    assert accepted_old.after.out_valid and accepted_old.after.out_payload == _MSHR_HEAD

    selected = await _exchange(
        txreq_env, replace(_SERVICE, pipe=pipe if with_pipe else None, mshr=waiting)
    )
    _check_delivery(selected, old, _MSHR_HEAD)
    assert not selected.before.block
    assert txreq_env.status(waiting.uid).offered_edge == selected.before.edge
    if with_pipe:
        assert selected.pipe_emitted == selected.pipe_candidate == pipe.uid
        assert not selected.before.mshr_ready and selected.mshr_accepted is None
        assert txreq_env.status(waiting.uid).accepted_edge is None
        assert selected.after.out_valid and selected.after.out_payload == _PIPE_HEAD
        accepted = await _exchange(txreq_env, replace(_SERVICE, mshr=waiting))
        assert accepted.before.mshr_ready and accepted.mshr_accepted == waiting.uid
        assert accepted.pipe_emitted is None
        assert accepted.before.edge == selected.before.edge + 1
        _check_delivery(accepted, pipe, _PIPE_HEAD)
        pipe_status = txreq_env.status(pipe.uid)
        assert pipe_status.offered_edge == pipe_status.pipe_candidate_edge == selected.before.edge
        assert pipe_status.accepted_edge is None
        assert pipe_status.delivered_edge == accepted.before.edge
    else:
        assert selected.pipe_emitted is None and selected.pipe_candidate is None
        assert selected.before.mshr_ready and selected.mshr_accepted == waiting.uid
        accepted = selected

    assert accepted.after.out_valid and accepted.after.out_payload == waiting_head
    served = await _exchange(txreq_env, _SERVICE)
    _check_delivery(served, waiting, waiting_head)
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
    assert txreq_env.status(old.uid).delivered_edge == selected.before.edge
    assert txreq_env.status(waiting.uid).offered_edge == selected.before.edge
    assert txreq_env.status(waiting.uid).accepted_edge == selected.before.edge + int(with_pipe)
    assert txreq_env.status(waiting.uid).accepted_edge == accepted.before.edge
    assert txreq_env.status(waiting.uid).delivered_edge == served.before.edge


@pytest.mark.scenario("TXREQ-S-RESET-OCCUPIED")
@pytest.mark.parametrize("assert_reset", [True, False], ids=["reset", "no-reset"])
async def test_occupied_reset_local_obligations(txreq_env, assert_reset):
    await _start(txreq_env)
    old, pending = _mshr(), _mshr(1, addr=0, allowRetry=0)
    pending_head = dict(_MSHR_HEAD, txnID=0x832, addr=0x80, allowRetry=0)
    launch_old = await _exchange(txreq_env, replace(_IDLE, mshr=old))
    assert launch_old.mshr_accepted == old.uid
    assert not launch_old.before.out_valid and launch_old.delivery is None
    assert launch_old.after.out_valid and launch_old.after.out_payload == _MSHR_HEAD
    turned = await _exchange(txreq_env, replace(_SERVICE, mshr=pending))
    _check_delivery(turned, old, _MSHR_HEAD)
    assert turned.mshr_accepted == pending.uid
    assert turned.after.out_valid and turned.after.out_payload == pending_head
    delivered = txreq_env.status(old.uid)

    stalled = await _settle(txreq_env, _IDLE)
    assert stalled.out_valid and stalled.out_payload == pending_head and not stalled.delivers
    assert txreq_env.status(pending.uid).delivered_edge is None
    window = await _settle(txreq_env, replace(_IDLE, reset=assert_reset))
    assert window.edge == stalled.edge
    assert not window.accepts_mshr and not window.delivers
    assert txreq_env.status(old.uid) == delivered

    if assert_reset:
        assert window.reset and not window.out_valid
        status = txreq_env.status(pending.uid)
        assert status.accepted_edge == turned.before.edge and status.delivered_edge is None
        assert status.cancellation == Cancellation("local", window.edge)

        for _ in range(2):
            _check_quiet(await _exchange(txreq_env, _SERVICE))
        fresh = _mshr(2, generation=2)
        fresh_head = dict(_MSHR_HEAD, txnID=0x833)
        launch = await _exchange(txreq_env, replace(_IDLE, mshr=fresh))
        assert launch.mshr_accepted == fresh.uid
        assert launch.delivery is None and not launch.before.out_valid
        assert launch.after.out_valid and launch.after.out_payload == fresh_head
        await _settle(txreq_env, _SERVICE)
        await txreq_env.finish(timeout_cycles=1, observe_cycles=2)
        terminal = txreq_env.status(fresh.uid)
        assert terminal.accepted_edge == launch.before.edge
        assert terminal.delivered_edge == launch.before.edge + 1
        assert terminal.cancellation is None
        assert txreq_env.status(pending.uid) == status
    else:
        assert not window.reset and window.out_valid
        served = await _exchange(txreq_env, _SERVICE)
        _check_delivery(served, pending, pending_head)
        await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
        terminal = txreq_env.status(pending.uid)
        assert terminal.accepted_edge == turned.before.edge
        assert terminal.delivered_edge == served.before.edge
        assert terminal.cancellation is None
    assert txreq_env.status(old.uid) == delivered


@pytest.mark.scenario("TXREQ-S-SELECT-BOTH")
async def test_empty_competition_no_bypass(txreq_env):
    """Remove only the old head from the competing Slice 2 leaf control."""
    await _start(txreq_env)
    pipe = _pipe()
    waiting = _mshr(1, addr=0, allowRetry=0)
    waiting_head = dict(_MSHR_HEAD, txnID=0x832, addr=0x80, allowRetry=0)
    compete = await _exchange(txreq_env, replace(_SERVICE, pipe=pipe, mshr=waiting))
    assert not compete.before.block and not compete.before.mshr_ready
    assert not compete.before.out_valid and compete.delivery is None
    assert compete.pipe_candidate == pipe.uid and compete.mshr_accepted is None
    assert compete.after.out_valid and compete.after.out_payload == _PIPE_HEAD
    assert txreq_env.status(waiting.uid).accepted_edge is None

    take = await _exchange(txreq_env, replace(_SERVICE, mshr=waiting))
    assert take.before.edge == compete.before.edge + 1
    assert take.before.mshr_ready and take.mshr_accepted == waiting.uid
    _check_delivery(take, pipe, _PIPE_HEAD)
    assert take.after.out_valid and take.after.out_payload == waiting_head
    last = await _exchange(txreq_env, _SERVICE)
    _check_delivery(last, waiting, waiting_head)
    assert not last.after.out_valid
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
    p, m = txreq_env.status(pipe.uid), txreq_env.status(waiting.uid)
    assert p.offered_edge == p.pipe_candidate_edge == m.offered_edge == compete.before.edge
    assert p.accepted_edge is None and p.delivered_edge == m.accepted_edge == take.before.edge
    assert m.delivered_edge == last.before.edge == take.before.edge + 1
    assert p.cancellation is None and m.cancellation is None


@pytest.mark.scenario("TXREQ-S-DELIVERY-STALL")
async def test_one_stall_then_two_deliveries(txreq_env):
    """Resume immediately after accepting B behind the stalled A."""
    await _start(txreq_env)
    for _ in range(2):
        _check_quiet(await _exchange(txreq_env, _SERVICE))
    a, b = _mshr(), _mshr(1, addr=0, allowRetry=0)
    b_head = dict(_MSHR_HEAD, txnID=0x832, addr=0x80, allowRetry=0)
    launch = await _exchange(txreq_env, replace(_IDLE, mshr=a))
    assert launch.mshr_accepted == a.uid and not launch.before.out_valid
    assert launch.after.out_valid and launch.after.out_payload == _MSHR_HEAD
    stall = await _exchange(txreq_env, replace(_IDLE, mshr=b))
    assert stall.mshr_accepted == b.uid and stall.delivery is None
    assert not stall.before.out_ready and stall.before.out_valid and stall.after.out_valid
    assert stall.before.out_payload == stall.after.out_payload == _MSHR_HEAD
    assert txreq_env.status(a.uid).delivered_edge is None
    assert txreq_env.status(b.uid).delivered_edge is None

    resume = replace(_SERVICE, invalid_mshr_bits=dict(_MSHR_BITS, opcode=0x11, addr=0x20))
    first = await _exchange(txreq_env, resume)
    assert first.before.edge == stall.before.edge + 1
    assert first.mshr_accepted is None
    _check_delivery(first, a, _MSHR_HEAD)
    assert first.after.out_valid and first.after.out_payload == b_head
    second = await _exchange(txreq_env, _SERVICE)
    _check_delivery(second, b, b_head)
    assert second.before.edge == first.before.edge + 1 and not second.after.out_valid
    await txreq_env.finish(timeout_cycles=0, observe_cycles=2)
    for req, entry, exit_event in ((a, launch, first), (b, stall, second)):
        status = txreq_env.status(req.uid)
        assert status.offered_edge == status.accepted_edge == entry.before.edge
        assert status.delivered_edge == exit_event.before.edge and status.cancellation is None
