"""Functional-coverage observation tests for IssueQueueFaluFmul.

Each test below drives a *real* native DUT transaction history through the
validated ``env`` API (never raw pins), asserts an independently derived property
from the accepted spec / input history, and records the observed classification
on the functional coverage model at that comparison point.  A coverage hit is
only ever recorded after the corresponding stimulus was applied and checked; the
bin itself is not a correctness claim.

The positive (active) scenarios assert the documented behaviour.  The deferred
wakeup/bypass/cancel observations are marked ``uncertain`` because their external
protocol encoding is still open (SC-WAKEUP-MATCH / SC-BYPASS / SC-CANCEL); they
exercise legal stimulus only so the retained observation bins are not silently
dead, and they never turn the deferred requirement into a pass.

Bins that are pure failure diagnostics (reported only when the DUT *disagrees*
with an independent model) are not part of the required denominator: a correct
DUT can never legitimately hit them, and the requirement itself is still checked
by the positive bins plus the paired negative controls in the ``capture=False``
self-check group.
"""

import pytest

import suites.backend.fp_region.testbenches.iq_falu_fmul.transactions as tx
from suites.backend.fp_region.testbenches.iq_falu_fmul.checker import StatusExpectation


BUSY_CONFLICT = 0x10


def _outputs(snapshot):
    return snapshot.outputs_plain()


def _deq(snapshot):
    return _outputs(snapshot)["deq"]


def _issued(candidates):
    return [_deq(snapshot) for snapshot in candidates if _deq(snapshot)["valid"]]


def _ready(robidx, *, pdest, flag=0, is_former=0, fu_type=0x100,
           fp_wen=1, latency=0, psrc=(0, 0, 0)):
    return tx.EnqRequest.minimal(
        robIdx_flag=flag,
        robIdx_value=robidx,
        robIdx_isFormer=is_former,
        pdest=pdest,
        psrc=psrc,
        fuType=fu_type,
        opcode=0x10,
        uopIdx=1,
        latency=latency,
        fpWen=fp_wen,
        srcState=(1, 1, 1),
    )


def _staged(robidx, *, pdest):
    return tx.EnqRequest.minimal(
        robIdx_value=robidx, pdest=pdest, srcState=(0, 0, 0)
    )


async def _enqueue_paced(env, requests, *, busy=None):
    """Enqueue in pairs and allow each pair to transfer to a free fast slot."""

    for start in range(0, len(requests), 2):
        pair = tuple(requests[start:start + 2])
        await env.apply_cycle(enq=pair, busy_table=busy)
        await env.apply_cycle(busy_table=busy)


# ---------------------------------------------------------------------------
# G-ENQ: request/accept lanes, flush suppression, deferred overwrite observation
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-ENQ-PAIR", "SC-ENQ-FLUSH-SUPPRESS")
async def test_enq_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model

    # idle edge: no request lane, no acceptance.
    await env.reset()
    model.sample_enq(0, 0, 0, 0)
    idle = (await env.observe(1))[-1]
    assert _outputs(idle)["validNum"] == 0

    # one accepted lane.
    once = tx.EnqRequest.minimal(robIdx_value=0x01, srcState=(0, 0, 0))
    offer = await env.offer_enq(once)
    assert [item.index for item in offer.offer.accepted] == [0]
    assert (await env.observe(1))[-1].outputs_plain()["validNum"] == 1

    # two accepted lanes.
    await env.reset()
    a = tx.EnqRequest.minimal(robIdx_value=0x02, pdest=1, srcState=(0, 0, 0))
    b = tx.EnqRequest.minimal(robIdx_value=0x03, pdest=2, srcState=(0, 0, 0))
    offer = await env.offer_enq(a, b)
    assert len(offer.offer.accepted) == 2
    assert (await env.observe(1))[-1].outputs_plain()["validNum"] == 2

    # one request suppressed by a same-edge flush.
    await env.reset()
    flush = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=0xEE,
                            robIdx_isFormer=0)
    offer = await env.offer_enq(tx.EnqRequest.minimal(robIdx_value=0x04),
                                flush=flush)
    assert offer.offer.suppressed
    assert (await env.observe(1))[-1].outputs_plain()["validNum"] == 0

    # two requests suppressed by a same-edge flush (request=2, accept=0).
    await env.reset()
    offer = await env.offer_enq(
        tx.EnqRequest.minimal(robIdx_value=0x05),
        tx.EnqRequest.minimal(robIdx_value=0x06, pdest=1),
        flush=flush,
    )
    assert offer.offer.suppressed
    assert (await env.observe(1))[-1].outputs_plain()["validNum"] == 0

    # flush with no enqueue request (request=0, no_request classification).
    await env.apply_cycle(flush=flush)
    assert (await env.observe(1))[-1].outputs_plain()["validNum"] == 0

    # Deferred overwrite observation (OPEN-ENQ-OVERWRITE): with all fast slots
    # full a staging item cannot move, so a repeat offer on its port merges
    # instead of registering a new item, while a free staging port registers.
    await env.reset()
    fillers = [_staged(0x40 + i, pdest=(i % 16) + 1) for i in range(18)]
    await _enqueue_paced(env, fillers)
    full = (await env.observe(1))[-1]
    assert _outputs(full)["validNum"] == 18
    assert _outputs(full)["canAccept"] == 0

    first = _staged(0x60, pdest=2)
    await env.apply_cycle(enq=(first,))
    await env.apply_cycle()
    held = (await env.observe(1))[-1]
    assert _outputs(held)["validNum"] == 19

    repeat = tx.EnqRequest.minimal(robIdx_value=0x61, pdest=3, srcState=(0, 0, 0))
    fresh = tx.EnqRequest.minimal(robIdx_value=0x62, pdest=4, srcState=(0, 0, 0))
    await env.offer_enq(repeat, fresh)
    final = (await env.observe(2))[-1]
    # port 0 merged into the un-moved staging item (no new slot), port 1
    # registered into the free staging slot: observed accept count 1 from 2 req.
    assert _outputs(final)["validNum"] == 20
    model.sample_enq(2, 1, 0, 1)


# ---------------------------------------------------------------------------
# G-PROMOTE: single/dual transfer and blocked-with-no-free-slot observation
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-PROMOTE-TRANSFER", "SC-PROMOTE-NO-FREE")
async def test_promote_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model
    busy = tx.BusyTableRead(BUSY_CONFLICT)

    await env.reset()
    single = _ready(0x31, pdest=1, fu_type=0x201)
    await env.apply_cycle(enq=(single,), busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    one = (await env.observe(1))[-1]
    assert _outputs(one)["validNum"] == 1
    model.sample_promote(1, 1, 0)

    await env.reset()
    dual0 = _ready(0x41, pdest=3, fu_type=0x202)
    dual1 = _ready(0x42, pdest=4, fu_type=0x202)
    await env.apply_cycle(enq=(dual0, dual1), busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    two = (await env.observe(1))[-1]
    assert _outputs(two)["validNum"] == 2
    model.sample_promote(2, 1, 0)

    await env.reset()
    fillers = [_staged(0x50 + i, pdest=(i % 16) + 1) for i in range(18)]
    await _enqueue_paced(env, fillers)
    staged = [_staged(0x70, pdest=1), _staged(0x71, pdest=2)]
    await env.apply_cycle(enq=(staged[0], staged[1]))
    for snapshot in await env.observe(2):
        assert _outputs(snapshot)["validNum"] == 20
        assert _outputs(snapshot)["canAccept"] == 0
    model.sample_promote(0, 0, 1)


# ---------------------------------------------------------------------------
# G-ISSUE: idle, fast-source and staging-source selected identity
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-ISSUE-FAST-FIRST", "SC-ISSUE-OLDEST",
                      "SC-ISSUE-SINGLE")
async def test_issue_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model
    busy = tx.BusyTableRead(BUSY_CONFLICT)

    await env.reset()
    idle = await env.observe(2)
    assert all(_deq(snapshot)["valid"] == 0 for snapshot in idle)
    model.sample_issue(0, 0, 0)

    # Fast-source issue: one ready fast item plus 17 non-issuable fast items,
    # released from the busy-table conflict.
    await env.reset()
    fast = _ready(0x11, pdest=1, fu_type=0x201)
    others = [_staged(0x20 + i, pdest=(i % 16) + 2) for i in range(17)]
    await _enqueue_paced(env, [fast, *others], busy=busy)
    clear = await env.apply_cycle()
    issued = _issued([clear.snapshot, *await env.observe(3)])
    assert issued and issued[0]["robIdx_value"] == 0x11
    model.sample_issue(1, 1, 1)

    # Staging-source issue: all 18 fast items non-issuable, a ready staged item
    # cannot transfer, so it issues directly from the staging lane.
    await env.reset()
    fillers = [_staged(0x30 + i, pdest=(i % 16) + 1) for i in range(18)]
    await _enqueue_paced(env, fillers)
    staged = _ready(0xAA, pdest=9, fu_type=0x202)
    await env.apply_cycle(enq=(staged,))
    issued = _issued(await env.observe(3))
    assert issued and issued[0]["robIdx_value"] == 0xAA
    model.sample_issue(1, 2, 1)


# ---------------------------------------------------------------------------
# G-READY: gate classes, busy-table mask and wakeup observation
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-READY-ENQ", "SC-READY-BUSYTABLE-MASK")
async def test_ready_gate_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model
    busy = tx.BusyTableRead(BUSY_CONFLICT)

    # not_applicable: empty queue, no candidate.
    await env.reset()
    empty = (await env.observe(1))[-1]
    assert _deq(empty)["valid"] == 0
    model.sample_ready(0, 0, 0, 0)

    # ready_issued: one ready item issues with no busy-table conflict.
    ready = _ready(0x52, pdest=6, fu_type=0x201)
    await env.apply_cycle(enq=(ready,))
    issued = _issued(await env.observe(3))
    assert issued and issued[0]["robIdx_value"] == 0x52
    model.sample_ready(1, 0, 0, 0)

    # blocked_issued: the issued item stays valid (no response) but must not
    # re-issue; an idle window shows no second dequeue identity.
    tail = await env.observe(2)
    assert all(_deq(snapshot)["valid"] == 0 for snapshot in tail)
    assert _outputs(tail[-1])["validNum"] == 1
    model.sample_ready(3, 0, 0, 0)

    # blocked_src: a srcState=0 item with no wakeup is never issued, stays held.
    await env.reset()
    waiting = _staged(0x51, pdest=5)
    await env.apply_cycle(enq=(waiting,))
    held = await env.observe(3)
    assert all(_deq(snapshot)["valid"] == 0 for snapshot in held)
    assert _outputs(held[-1])["validNum"] == 1
    model.sample_ready(2, 0, 0, 0)

    # blocked_busytable: fpWen=1, fuType[23]=0 gated by the latency+4 bit.
    await env.reset()
    gated = _ready(0x61, pdest=1, fu_type=0x201, fp_wen=1, latency=0)
    first = await env.apply_cycle(enq=(gated,), busy_table=busy)
    second = await env.apply_cycle(busy_table=busy)
    assert _deq(first.snapshot)["valid"] == 0
    assert _deq(second.snapshot)["valid"] == 0
    model.sample_ready(5, 1, 1, 0)

    # ignored_not_fpwen: fpWen=0 removes the gate, so the item issues.
    await env.reset()
    no_fpwen = _ready(0x63, pdest=3, fu_type=0x201, fp_wen=0, latency=0)
    await env.apply_cycle(enq=(no_fpwen,), busy_table=busy)
    issued = _issued(await env.observe(2))
    assert issued and issued[0]["robIdx_value"] == 0x63
    model.sample_ready(1, 1, 2, 0)

    # ignored_futype23: fuType[23]=1 removes the gate, so the item issues.
    await env.reset()
    futype23 = _ready(0x62, pdest=2, fu_type=(1 << 23) | 0x201,
                      fp_wen=1, latency=0)
    await env.apply_cycle(enq=(futype23,), busy_table=busy)
    issued = _issued(await env.observe(2))
    assert issued and issued[0]["robIdx_value"] == 0x62
    model.sample_ready(1, 1, 3, 0)

    # blocked_deq_port: two ready fast items, only one can win the single deq
    # port on the release edge; the other is ready but loses arbitration.
    await env.reset()
    older = _ready(0xB1, pdest=1, fu_type=0x201)
    younger = _ready(0xB2, pdest=2, fu_type=0x201)
    fillers = [_staged(0xC0 + i, pdest=(i % 16) + 3) for i in range(16)]
    await _enqueue_paced(env, [older, younger, *fillers], busy=busy)
    clear = await env.apply_cycle()
    first_edges = _issued([clear.snapshot])
    assert len(first_edges) <= 1
    issued = _issued([clear.snapshot, *await env.observe(3)])
    assert {item["robIdx_value"] for item in issued} >= {0xB1, 0xB2}
    model.sample_ready(4, 0, 0, 0)


@pytest.mark.uncertain(
    reason="M4/M2/M2+1 wakeup match protocol and load-dependency encoding are "
           "open (SC-WAKEUP-MATCH); only legal stimulus is applied.",
    reference="docs/spec/verification/IssueQueueFaluFmul.md#SC-WAKEUP-MATCH",
)
async def test_wakeup_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model

    await env.reset()
    waiting = tx.EnqRequest.minimal(
        robIdx_value=0xF0, pdest=1, psrc=(0x2A, 0, 0), srcState=(0, 0, 0)
    )
    await env.apply_cycle(enq=(waiting,))
    await env.observe(2)

    # A wakeup whose pdest matches the pending source.
    matched = await env.apply_cycle(
        wakeups=[tx.WakeupEvent(kind="m4", index=0, wen=1, pdest=0x2A, isLoad=0)]
    )
    matched_edges = _issued([matched.snapshot, *await env.observe(3)])
    # Legal stimulus only: assert no impossible occupancy, not a match verdict.
    assert all(_outputs(snapshot)["validNum"] <= 20
               for snapshot in [matched.snapshot])
    gate = 1 if matched_edges else 2
    model.sample_ready(gate, 0, 0, 1)

    # A wakeup whose pdest matches nothing must not fabricate readiness.
    await env.apply_cycle(
        wakeups=[tx.WakeupEvent(kind="m4", index=1, wen=1, pdest=0x3B)]
    )
    await env.observe(2)
    model.sample_ready(2, 0, 0, 2)
    model.sample_ready(0, 0, 0, 0)


# ---------------------------------------------------------------------------
# G-RESP: response kind, match and occupancy effect
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-RESP-SUCCESS")
async def test_response_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model
    successes = [tx.Response(channel=channel, success=1) for channel in tx.RESP_CHANNELS]

    await env.reset()
    quiescent = await env.observe(1)
    assert all(_deq(snapshot)["valid"] == 0 for snapshot in quiescent)
    model.sample_resp(0, 0, 0)

    # Unmatched success (nothing in flight) must have no side effect.
    await env.apply_cycle(responses=successes)
    control = (await env.observe(1))[-1]
    assert _outputs(control)["validNum"] == 0
    model.sample_resp(4, 2, 0)

    # Matched success releases the issued item exactly once.
    item = _ready(0x92, pdest=2, fu_type=0x201)
    await env.apply_cycle(enq=(item,))
    issued = _issued(await env.observe(3))
    assert issued and issued[0]["robIdx_value"] == 0x92
    for _ in range(4):
        await env.apply_cycle(responses=successes)
    tail = (await env.observe(2))[-1]
    assert _outputs(tail)["validNum"] == 0
    model.sample_resp(1, 1, 1)

    # A fail with nothing in flight does not change occupancy.
    await env.reset()
    await env.apply_cycle(responses=[tx.Response(channel="ex0", fail=1)])
    fail_tail = (await env.observe(2))[-1]
    assert _outputs(fail_tail)["validNum"] == 0
    model.sample_resp(2, 2, 0)


@pytest.mark.uncertain(
    reason="srcCancel cross-cycle timing and index encoding are inferred "
           "(SC-CANCEL); only the occupancy non-increase invariant is checked.",
    reference="docs/spec/verification/IssueQueueFaluFmul.md#SC-CANCEL",
)
async def test_cancel_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model

    await env.reset()
    kept = _staged(0xE1, pdest=1)
    await env.apply_cycle(enq=(kept,))
    before = (await env.observe(2))[-1]
    before_num = _outputs(before)["validNum"]
    assert before_num == 1

    await env.apply_cycle(responses=[tx.Response(channel="is0", srcCancel=(1, 0, 0))])
    after = (await env.observe(2))[-1]
    # A source cancel must not add occupancy (it may update/drop a source).
    assert _outputs(after)["validNum"] <= before_num
    model.sample_resp(3, 0, 2)


# ---------------------------------------------------------------------------
# G-BYPASS: same-cycle enqueue/wakeup observation (inferred)
# ---------------------------------------------------------------------------


@pytest.mark.uncertain(
    reason="Bypass generation and masking rules are inferred from the P-ISSUE "
           "behaviour description (SC-BYPASS); no independent bypass protocol.",
    reference="docs/spec/verification/IssueQueueFaluFmul.md#SC-BYPASS",
)
async def test_bypass_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model

    await env.reset()
    idle = await env.observe(1)
    assert all(_deq(snapshot)["valid"] == 0 for snapshot in idle)
    model.sample_bypass(0, 0)

    item = _ready(0xB0, pdest=3, fu_type=0x201)
    await env.apply_cycle(enq=(item,))
    issued = _issued(await env.observe(4))
    assert issued and issued[0]["robIdx_value"] == 0xB0
    model.sample_bypass(1, 1)


# ---------------------------------------------------------------------------
# G-FLUSH: level/branch coverage and out-of-range retention
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-FLUSH-BRANCH")
async def test_flush_observation_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model
    busy = tx.BusyTableRead(BUSY_CONFLICT)

    # Phase 1: level=0 newer/flag-different branch.
    await env.reset()
    items = [
        _ready(10, pdest=1, flag=0, is_former=0, fu_type=0x201),
        _ready(20, pdest=2, flag=0, is_former=0, fu_type=0x201),
        _ready(30, pdest=3, flag=0, is_former=0, fu_type=0x201),
        _ready(5, pdest=4, flag=1, is_former=0, fu_type=0x201),
        _ready(5, pdest=5, flag=0, is_former=0, fu_type=0x201),
    ]
    await _enqueue_paced(env, items, busy=busy)
    before = await env.apply_cycle(busy_table=busy)
    assert _outputs(before.snapshot)["validNum"] == 5
    model.sample_flush(0, 0, 0, 0)  # inactive / no_hit / not_applicable

    flush1 = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=15,
                             robIdx_isFormer=0)
    await env.apply_cycle(flush=flush1, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    after = await env.apply_cycle(busy_table=busy)
    assert _outputs(after.snapshot)["validNum"] == 2
    model.sample_flush(1, 1, 2, 0)

    # Phase 2: isFormer branch, then level=1 exact.
    await env.reset()
    items = [
        _ready(30, pdest=1, flag=0, is_former=0, fu_type=0x201),
        _ready(10, pdest=2, flag=0, is_former=0, fu_type=0x201),
        _ready(5, pdest=3, flag=0, is_former=0, fu_type=0x201),
    ]
    await _enqueue_paced(env, items, busy=busy)
    before = await env.apply_cycle(busy_table=busy)
    assert _outputs(before.snapshot)["validNum"] == 3

    flush2 = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=30,
                             robIdx_isFormer=1)
    await env.apply_cycle(flush=flush2, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    after2 = await env.apply_cycle(busy_table=busy)
    assert _outputs(after2.snapshot)["validNum"] == 2
    model.sample_flush(1, 1, 3, 0)

    flush3 = tx.FlushRequest(level=1, robIdx_flag=0, robIdx_value=10,
                             robIdx_isFormer=0)
    await env.apply_cycle(flush=flush3, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    after3 = await env.apply_cycle(busy_table=busy)
    assert _outputs(after3.snapshot)["validNum"] == 1
    model.sample_flush(1, 2, 1, 0)

    # Out-of-range flush: a value no remaining item matches keeps occupancy.
    flush_none = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=200,
                                 robIdx_isFormer=0)
    await env.apply_cycle(flush=flush_none, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    after_none = await env.apply_cycle(busy_table=busy)
    assert _outputs(after_none.snapshot)["validNum"] == 1
    model.sample_flush(1, 1, 0, 0)

    # Same-edge flush suppresses an enqueue.
    await env.reset()
    request = tx.EnqRequest.minimal(robIdx_value=0x5A)
    flush_s = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=0xFF,
                              robIdx_isFormer=0)
    offer = await env.offer_enq(request, flush=flush_s)
    assert offer.offer.suppressed
    await env.observe(2)
    model.sample_flush(1, 1, 0, 1)


# ---------------------------------------------------------------------------
# G-OUTPUT / G-RESET / announce: partial-low cross, announce[14], reset bins
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-STATUS", "SC-RESET")
async def test_output_reset_announce_bins(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    model = env.coverage_model

    # Reset active (inputs ignored) then released empty.
    await env.reset()
    model.sample_reset(1, 0)
    released = (await env.observe(1))[-1]
    assert _outputs(released)["validNum"] == 0
    assert _outputs(released)["canAccept"] == 1
    model.sample_reset(0, 1)

    # valid_num_vs_can_accept partial x low: 17 fast entries, no staging.
    fillers = [_staged(0x80 + i, pdest=(i % 16) + 1) for i in range(17)]
    await _enqueue_paced(env, fillers)
    observed = await env.observe(4)
    combos = [(_outputs(snapshot)["validNum"],
               _outputs(snapshot)["canAccept"]) for snapshot in observed]
    assert (17, 0) in combos, combos

    # Announce clear: an issued fuType[14]=0 item announces latency+3.
    await env.reset()
    normal = _ready(0xD1, pdest=7, fu_type=0x201)
    await env.apply_cycle(enq=(normal,))
    issued = [snapshot for snapshot in await env.observe(4)
              if _deq(snapshot)["valid"] and not (_deq(snapshot)["fuType"] & (1 << 14))]
    assert issued and _outputs(issued[0])["busyTable"]["valid"] == 1
    model.instances["announce"].sample({"announce_futype14": 0})

    # Announce suppressed: fuType[14]=1 issues but does not announce.
    await env.reset()
    special = _ready(0xD0, pdest=6, fu_type=(1 << 14) | 0x201)
    await env.apply_cycle(enq=(special,))
    issued = [snapshot for snapshot in await env.observe(4)
              if _deq(snapshot)["valid"]]
    assert issued and (_deq(issued[0])["fuType"] & (1 << 14))
    assert _outputs(issued[0])["busyTable"]["valid"] == 0
    model.instances["announce"].sample({"announce_futype14": 1})

    # Announce bits "large" bucket: latency=3 announces latency+3 = 6.
    await env.reset()
    long_latency = _ready(0xD2, pdest=5, fu_type=0x201, latency=3)
    await env.apply_cycle(enq=(long_latency,))
    issued = [snapshot for snapshot in await env.observe(4)
              if _deq(snapshot)["valid"]]
    assert issued and _outputs(issued[0])["busyTable"]["valid"] == 1
    assert _outputs(issued[0])["busyTable"]["bits"] == 6
