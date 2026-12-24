"""Real-DUT scenarios for R-FLUSH (ROB-driven cancellation family).

Each case fills the entry/second/third stages with distinct in-flight UIDs (three
consecutive accepted requests leave the third, second and entry stages occupied),
then drives one ``control.flush`` at the next posedge.  The independent cancel
function is the documented younger-than ROB comparison (same flag, value greater
than the flush point) for level 0, and the level-1 same-entry relation
(flag/value/isFormer equal) for the level-1 case.  The observed hit set is checked
against that function before the env drops the cancelled UID obligations; the
unmatched UIDs must still appear at ``ex0.uop``/writeback.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.tests.scenario_support import (
    assert_ex0_matches,
    legal_request,
    same_entry,
    younger_than,
)
from suites.backend.vec_region.testbenches.pipe_vstd.transactions import FlushRequest

_FLAG = 1


async def _send_three(env, entries):
    """Send three consecutive legal UIDs (uid, robIdx_value, robIdx_isFormer)."""
    requests = [
        legal_request(
            uid,
            robIdx_flag=_FLAG,
            robIdx_value=value,
            robIdx_isFormer=is_former,
            vpRen=1,
        )
        for uid, value, is_former in entries
    ]
    for request in requests:
        acceptance = await env.send(request)
        assert acceptance.accepted is True
    return requests


def _cancel_matched(env, in_flight, predicate):
    """Compute the independent hit set, then cancel exactly those UID obligations."""
    hits = tuple(
        request.uid
        for request in in_flight
        if predicate(request.uid, request.independent_expected(0))
    )
    removed = env.cancel_pending(lambda uid, expected: uid in hits)
    assert removed == hits, f"model cancelled {removed} != independent hit set {hits}"
    return hits


@pytest.mark.scenario("S-FLUSH-L0-MATCH")
async def test_flush_level0_matching_uid_is_cancelled(pipe_vstd__env):
    """R-FLUSH: a level-0 flush removes the younger in-flight UID.

    Three distinct UIDs fill the third/second/entry stages (values 0x30/0x20/
    0x10).  A level-0 flush at value 0x28 must hit only the younger third-stage
    UID (0x30); it disappears from the next-cycle ``ex0.uop``/``rob.wb``/
    ``sq.wb`` while the other two continue.
    """
    env = pipe_vstd__env
    requests = await _send_three(env, [(1, 0x30, 0), (2, 0x20, 1), (3, 0x10, 0)])
    flush = FlushRequest.create(
        level=0, robIdx_flag=_FLAG, robIdx_value=0x28, robIdx_isFormer=0
    )
    await env.flush_edge(flush)
    await env.idle(1)

    assert int(env.monitor.channel("ex0_uop")["valid"]) == 0
    assert int(env.monitor.channel("rob_wb")["valid"]) == 0
    assert int(env.monitor.channel("sq_wb")["valid"]) == 0

    hit = _cancel_matched(env, requests, younger_than(_FLAG, 0x28))
    assert hit == (requests[0].uid,)

    first = await env.receive_ex0(timeout_cycles=6)
    assert_ex0_matches(requests[1], first["ex0_uop"], env.raw_vp_data)
    second = await env.receive_ex0(timeout_cycles=6)
    assert_ex0_matches(requests[2], second["ex0_uop"], env.raw_vp_data)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (requests[1].uid, requests[2].uid)
    assert summary["outstanding"] == 0
    assert requests[0].uid not in summary["delivered_uids"]


@pytest.mark.scenario("S-FLUSH-L1-MATCH")
async def test_flush_level1_matching_scope_is_cancelled(pipe_vstd__env):
    """R-FLUSH: a level-1 flush cancels the same-entry in-flight UID.

    Three in-flight UIDs carry distinct ROB values; the third-stage UID shares
    its exact (flag, value, isFormer) with the level-1 flush, so it is cancelled
    by the same-entry relation while the two unmatched UIDs (one with isFormer 0
    and the flush-configuration isFormer 1) continue.
    """
    env = pipe_vstd__env
    requests = await _send_three(env, [(11, 0x30, 1), (12, 0x20, 0), (13, 0x10, 0)])
    flush = FlushRequest.create(
        level=1, robIdx_flag=_FLAG, robIdx_value=0x30, robIdx_isFormer=1
    )
    await env.flush_edge(flush)
    await env.idle(1)

    assert int(env.monitor.channel("ex0_uop")["valid"]) == 0
    assert int(env.monitor.channel("rob_wb")["valid"]) == 0
    assert int(env.monitor.channel("sq_wb")["valid"]) == 0

    hit = _cancel_matched(env, requests, same_entry(_FLAG, 0x30, 1))
    assert hit == (requests[0].uid,)

    for expected in requests[1:]:
        snapshot = await env.receive_ex0(timeout_cycles=6)
        assert_ex0_matches(expected, snapshot["ex0_uop"], env.raw_vp_data)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (requests[1].uid, requests[2].uid)
    assert requests[0].uid not in summary["delivered_uids"]


@pytest.mark.scenario("S-FLUSH-MISS")
async def test_flush_with_no_match_keeps_pipeline(pipe_vstd__env):
    """R-FLUSH: a flush that matches no in-flight UID cancels nothing.

    The flush point (0xFF) is older than every in-flight value and shares no
    exact entry, so the independent hit set is empty; the third-stage UID still
    advances to ``ex0`` at that edge and every UID is delivered in order.
    """
    env = pipe_vstd__env
    requests = await _send_three(env, [(21, 0x30, 0), (22, 0x20, 0), (23, 0x10, 0)])
    flush = FlushRequest.create(
        level=0, robIdx_flag=_FLAG, robIdx_value=0xFF, robIdx_isFormer=0
    )
    await env.flush_edge(flush)
    await env.idle(1)

    hit = _cancel_matched(env, requests, younger_than(_FLAG, 0xFF))
    assert hit == ()

    assert int(env.monitor.channel("ex0_uop")["valid"]) == 1
    assert_ex0_matches(requests[0], env.monitor.latest["ex0_uop"], env.raw_vp_data)

    for expected in requests[1:]:
        snapshot = await env.receive_ex0(timeout_cycles=6)
        assert_ex0_matches(expected, snapshot["ex0_uop"], env.raw_vp_data)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == tuple(r.uid for r in requests)
    assert summary["outstanding"] == 0


@pytest.mark.scenario("S-FLUSH-SAMECYCLE-PRIORITY")
async def test_same_cycle_flush_beats_advance(pipe_vstd__env):
    """R-FLUSH: same-cycle cancellation wins over an otherwise valid advance.

    At the flush posedge the third-stage UID meets its advance condition, but the
    matching flush suppresses it (cancellation priority); the concurrent second
    and entry UIDs advance normally and are delivered afterwards.  No replay or
    dedicated cancel response is produced.
    """
    env = pipe_vstd__env
    requests = await _send_three(env, [(31, 0x30, 0), (32, 0x20, 1), (33, 0x10, 1)])
    flush = FlushRequest.create(
        level=1, robIdx_flag=_FLAG, robIdx_value=0x28, robIdx_isFormer=0
    )
    await env.flush_edge(flush)
    await env.idle(1)

    assert int(env.monitor.channel("ex0_uop")["valid"]) == 0
    assert int(env.monitor.channel("rob_wb")["valid"]) == 0
    assert int(env.monitor.channel("sq_wb")["valid"]) == 0

    hit = _cancel_matched(env, requests, younger_than(_FLAG, 0x28))
    assert hit == (requests[0].uid,)

    for expected in requests[1:]:
        snapshot = await env.receive_ex0(timeout_cycles=6)
        assert_ex0_matches(expected, snapshot["ex0_uop"], env.raw_vp_data)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (requests[1].uid, requests[2].uid)
    assert requests[0].uid not in summary["delivered_uids"]
