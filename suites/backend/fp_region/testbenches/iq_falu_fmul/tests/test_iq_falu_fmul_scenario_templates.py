"""Per-scenario functional tests for the remaining active IssueQueueFaluFmul scenarios.

These replace the stage-13 ``assert False`` placeholders with real stimulus,
independent expectations (derived from ``IssueQueueFaluFmul.md#P-*`` clauses and
the enqueue/transfer/response history -- never from the observed DUT output) and
actual comparisons.  Every test drives the real native DUT only through the
validated transaction objects in ``transactions.py`` via the ``env`` API; no
physical pin is written here and no extra edge is advanced.

The DUT keeps an issued item ``valid`` (counted by ``out_validNum``) until a
matching success response (``P-RESP``) or flush frees it, so occupancy checks
below use that invariant.  ``out_deq_0`` is combinational and has no ready; each
cycle carries at most one identity (``P-ISSUE``).

Deferred / out-of-domain scenarios (SC-BYPASS, SC-CANCEL,
SC-RESP-MATCH-TIMING, SC-FLUSH-RANGE-BOUNDARY, SC-ENQ-OVERWRITE,
SC-BUSYTABLE-SHIFT, SC-WAKEUP-MATCH, SC-DEQ-BACKPRESSURE) remain absent with the
disposition recorded in the verification spec.
"""

import pytest

import suites.backend.fp_region.testbenches.iq_falu_fmul.transactions as tx
from suites.backend.fp_region.testbenches.iq_falu_fmul.checker import StatusExpectation


# A latency-0 item with fpWen=1 and fuType[23]=0 is gated by busy bit 4
# (``table >> (latency + 4)`` low bit, P-WAKE-READY), so this value is a legal
# busy-table conflict used to hold a ready item out of the deq port without
# touching its source state.
BUSY_CONFLICT = 0x10


def _outputs(snapshot):
    return snapshot.outputs_plain()


def _deq(snapshot):
    return _outputs(snapshot)["deq"]


def _issued(candidates):
    return [_deq(snapshot) for snapshot in candidates if _deq(snapshot)["valid"]]


def _enq(port, request):
    """Build an ``enq`` overlay tuple that drives only ``port``."""

    if port == 0:
        return (request,)
    return (None, request)


def _ready(robidx, *, pdest, flag=0, is_former=0, fu_type=0x100,
           fp_wen=1, latency=0):
    return tx.EnqRequest.minimal(
        robIdx_flag=flag,
        robIdx_value=robidx,
        robIdx_isFormer=is_former,
        pdest=pdest,
        fuType=fu_type,
        opcode=0x10,
        uopIdx=1,
        latency=latency,
        fpWen=fp_wen,
        srcState=(1, 1, 1),
    )


def _staged_nonissuable(robidx, *, pdest):
    return tx.EnqRequest.minimal(
        robIdx_value=robidx, pdest=pdest, srcState=(0, 0, 0)
    )


async def _enqueue_paced(env, requests, *, busy=None):
    """Enqueue requests in pairs and let each pair transfer to a free fast slot.

    ``EnqRequest`` offers on the two staging ports register at the clock edge;
    the transfer into a fast slot is registered at the following edge, so two
    idle edges between pairs respect the documented enqueue interval
    (OPEN-ENQ-OVERWRITE): the staging slot is free again before the next offer.
    """

    for start in range(0, len(requests), 2):
        pair = tuple(requests[start:start + 2])
        await env.apply_cycle(enq=pair, busy_table=busy)
        await env.apply_cycle(busy_table=busy)


@pytest.mark.scenario("SC-PROMOTE-TRANSFER")
async def test_promote_transfer_moves_staged_item_into_fast_slot(iq_falu_fmul__env):
    """R-PROMOTE / C-PROMOTE: staging -> fast transfer preserves payload and frees staging.

    Independent expected (P-PROMOTE): the transfer releases the staging lane, so
    a later legal enqueue on the same port registers instead of OR-merging into
    the un-moved item (occupancy 2 instead of 1).  The moved item's payload still
    matches the enqueue history when it later issues.  The dual control transfers
    two staging lanes at once into distinct fast slots (occupancy 4).
    """

    env = iq_falu_fmul__env
    busy = tx.BusyTableRead(BUSY_CONFLICT)

    # Single transfer: A (ready but busy-gated so it stays in the queue).
    await env.reset()
    a = _ready(0x31, pdest=1, fu_type=0x201)
    await env.apply_cycle(enq=(a,), busy_table=busy)
    await env.apply_cycle(busy_table=busy)  # A moves to a fast slot, still gated

    b = _staged_nonissuable(0x32, pdest=2)
    await env.apply_cycle(enq=(b,), busy_table=busy)  # staging lane 0 was freed
    held = await env.apply_cycle(busy_table=busy)
    assert _outputs(held.snapshot)["validNum"] == 2, (
        "staging lane not released by transfer: expected A(fast)+B, got "
        f"validNum={_outputs(held.snapshot)['validNum']}"
    )

    issue = await env.apply_cycle()
    issued = _issued([issue.snapshot, *await env.observe(2)])
    assert issued, "transferred item A never issued after busy release"
    assert issued[0]["robIdx_value"] == 0x31
    assert issued[0]["pdest"] == 1
    assert issued[0]["fuType"] == 0x201
    assert issued[0]["opcode"] == 0x10
    assert issued[0]["uopIdx"] == 1

    # Dual transfer control.
    await env.reset()
    a0 = _ready(0x41, pdest=3, fu_type=0x202)
    a1 = _ready(0x42, pdest=4, fu_type=0x202)
    await env.apply_cycle(enq=(a0, a1), busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    b0 = _staged_nonissuable(0x43, pdest=5)
    b1 = _staged_nonissuable(0x44, pdest=6)
    await env.apply_cycle(enq=(b0, b1), busy_table=busy)
    held = await env.apply_cycle(busy_table=busy)
    assert _outputs(held.snapshot)["validNum"] == 4, (
        "dual transfer did not free both staging lanes: expected 4, got "
        f"{_outputs(held.snapshot)['validNum']}"
    )

    issue = await env.apply_cycle()
    issued = _issued([issue.snapshot, *await env.observe(3)])
    assert {d["robIdx_value"] for d in issued} >= {0x41, 0x42}, (
        f"dual-transferred identities not seen on deq: {issued}"
    )


@pytest.mark.scenario("SC-PROMOTE-NO-FREE")
async def test_promote_blocked_when_no_fast_slot_is_free(iq_falu_fmul__env):
    """R-PROMOTE / C-PROMOTE: with all 18 fast slots full no transfer occurs.

    Independent expected (P-PROMOTE): once the 18 fast entries are occupied the
    two staging lanes keep their items and nothing is overwritten, so total
    occupancy is 20 (2 staging + 18 fast) and ``canAccept`` is 0 (fast free < 2).
    """

    env = iq_falu_fmul__env
    await env.reset()
    fillers = [_staged_nonissuable(0x50 + i, pdest=(i % 16) + 1) for i in range(18)]
    await _enqueue_paced(env, fillers)

    staged = [_staged_nonissuable(0x70, pdest=1), _staged_nonissuable(0x71, pdest=2)]
    await env.apply_cycle(enq=(staged[0], staged[1]))
    snapshots = await env.observe(2)
    for snapshot in snapshots:
        outputs = _outputs(snapshot)
        assert outputs["validNum"] == 20, (
            f"expected 20 (18 fast + 2 staged), got {outputs['validNum']}"
        )
        assert outputs["canAccept"] == 0, "canAccept must be 0 with no free fast slot"
        assert _deq(snapshot)["valid"] == 0, "non-issuable items must not issue"


@pytest.mark.scenario("SC-ISSUE-FAST-FIRST")
async def test_issue_prefers_fast_slot_over_staging(iq_falu_fmul__env):
    """R-ISSUE-PRIORITY / C-ISSUE-PRIORITY: a ready fast item wins over staged.

    With all 18 fast slots occupied, the ready item F in a fast slot and a ready
    staging item S are both issuable on the clear edge.  Independent expected
    (P-ISSUE fast-first): ``out_deq_0`` selects F first, then S, one identity per
    cycle.
    """

    env = iq_falu_fmul__env
    busy = tx.BusyTableRead(BUSY_CONFLICT)
    await env.reset()

    fast = _ready(0x11, pdest=1, fu_type=0x201)
    others = [_staged_nonissuable(0x20 + i, pdest=(i % 16) + 2) for i in range(17)]
    await _enqueue_paced(env, [fast, *others], busy=busy)

    staged = _ready(0xAA, pdest=9, fu_type=0x202)
    await env.apply_cycle(enq=(staged,), busy_table=busy)
    hold = await env.apply_cycle(busy_table=busy)
    assert _deq(hold.snapshot)["valid"] == 0, "gated items issued while busy conflicted"

    clear = await env.apply_cycle()
    issued = _issued([clear.snapshot, *await env.observe(4)])
    assert issued, "no issue after clearing the busy-table conflict"
    assert issued[0]["robIdx_value"] == 0x11, (
        "fast item must win over staged item, first issue was "
        f"{issued[0]['robIdx_value']}"
    )
    assert issued[0]["fuType"] == 0x201
    assert len(issued) >= 2 and issued[1]["robIdx_value"] == 0xAA, (
        f"staged item did not issue after the fast item: {issued}"
    )


@pytest.mark.scenario("SC-ISSUE-OLDEST")
async def test_issue_selects_oldest_candidate_within_group(iq_falu_fmul__env):
    """R-ISSUE-PRIORITY / C-ISSUE-PRIORITY: oldest issuable item is selected.

    Fast group: A, B, C are transferred to fast slots in enqueue order and held
    by a legal busy-table conflict; after release the independent oldest model
    (enqueue order) expects A, B, C.  Control: with all fast slots full of
    non-issuable items, two ready staging items p (older) and q are selected in
    order p, q.
    """

    env = iq_falu_fmul__env
    busy = tx.BusyTableRead(BUSY_CONFLICT)
    await env.reset()
    for item in (
        _ready(0x71, pdest=1, fu_type=0x201),
        _ready(0x72, pdest=2, fu_type=0x201),
        _ready(0x73, pdest=3, fu_type=0x201),
    ):
        await env.apply_cycle(enq=(item,), busy_table=busy)
        await env.apply_cycle(busy_table=busy)

    hold = await env.apply_cycle(busy_table=busy)
    assert _outputs(hold.snapshot)["validNum"] == 3
    assert _deq(hold.snapshot)["valid"] == 0

    clear = await env.apply_cycle()
    issued = _issued([clear.snapshot, *await env.observe(4)])
    assert [d["robIdx_value"] for d in issued] == [0x71, 0x72, 0x73], (
        f"fast group issued out of oldest order: {[d['robIdx_value'] for d in issued]}"
    )

    # Staged control: no issuable fast item, two ready staged items.
    await env.reset()
    fillers = [_staged_nonissuable(0x30 + i, pdest=(i % 16) + 1) for i in range(18)]
    await _enqueue_paced(env, fillers)
    p = _ready(0x81, pdest=1, fu_type=0x201)
    q = _ready(0x82, pdest=2, fu_type=0x201)
    await env.apply_cycle(enq=(p,), busy_table=busy)
    await env.apply_cycle(enq=_enq(1, q), busy_table=busy)
    hold = await env.apply_cycle(busy_table=busy)
    assert _deq(hold.snapshot)["valid"] == 0

    clear = await env.apply_cycle()
    issued = _issued([clear.snapshot, *await env.observe(3)])
    assert [d["robIdx_value"] for d in issued][:2] == [0x81, 0x82], (
        "staged oldest control issued out of order: "
        f"{[d['robIdx_value'] for d in issued]}"
    )


@pytest.mark.scenario("SC-READY-ENQ")
async def test_not_ready_item_is_gated_until_sources_ready(iq_falu_fmul__env):
    """R-ISSUE-READY / C-ISSUE-READY: srcState=0 item waits, ready item issues.

    Independent expected (P-WAKE-READY): N with ``srcState=(0,0,0)`` and no
    wakeup is not issuable and is never consumed; R with all sources ready issues
    exactly once.  Occupancy stays 2 (N waiting + R issued-but-not-freed).
    """

    env = iq_falu_fmul__env
    await env.reset()
    waiting = _staged_nonissuable(0x51, pdest=5)
    ready = _ready(0x52, pdest=6, fu_type=0x201)
    result = await env.apply_cycle(enq=(waiting, ready))

    snapshots = [result.snapshot, *await env.observe(5)]
    issued = _issued(snapshots)
    assert len(issued) == 1, f"expected exactly one issue (ready item), got {issued}"
    assert issued[0]["robIdx_value"] == 0x52, "wrong identity issued"
    assert all(d["robIdx_value"] != 0x51 for d in issued), "not-ready item was issued"

    last = snapshots[-1]
    env.checker.check_status(
        last,
        StatusExpectation(valid_num=2, can_accept=1, busytable_valid=0),
        context="ready-enq-waiting-held",
    )


@pytest.mark.scenario("SC-READY-BUSYTABLE-MASK")
async def test_busytable_conflict_gates_only_when_fpwen_and_futype23(iq_falu_fmul__env):
    """R-ISSUE-READY / C-BUSYTABLE: gate only when fpWen=1 and fuType[23]=0.

    With busy bit ``latency+4 = 4`` set (value 0x10) a latency-0 item is gated
    only when ``fpWen=1`` and ``fuType[23]=0``.  Independent expected
    (P-WAKE-READY): case A (fpWen=1, fuType[23]=0) never issues while the conflict
    is held and issues after release; case B (fuType[23]=1) and case C
    (fpWen=0) are not gated and issue immediately.
    """

    env = iq_falu_fmul__env
    busy = tx.BusyTableRead(BUSY_CONFLICT)

    # Case A: gated.
    await env.reset()
    gated = _ready(0x61, pdest=1, fu_type=0x201, fp_wen=1, latency=0)
    first = await env.apply_cycle(enq=(gated,), busy_table=busy)
    second = await env.apply_cycle(busy_table=busy)
    assert _deq(first.snapshot)["valid"] == 0
    assert _deq(second.snapshot)["valid"] == 0, "fpWen=1/fuType[23]=0 not gated"
    clear = await env.apply_cycle()
    issued = _issued([clear.snapshot, *await env.observe(2)])
    assert issued and issued[0]["robIdx_value"] == 0x61, (
        "gated item did not issue after conflict release"
    )

    # Case B: fuType[23]=1 kills the gate.
    await env.reset()
    futype23 = _ready(0x62, pdest=2, fu_type=(1 << 23) | 0x201, fp_wen=1, latency=0)
    first = await env.apply_cycle(enq=(futype23,), busy_table=busy)
    second = await env.apply_cycle(busy_table=busy)
    issued = _issued([first.snapshot, second.snapshot])
    assert issued and issued[0]["robIdx_value"] == 0x62, (
        "fuType[23]=1 item was wrongly gated by the busy table"
    )

    # Case C: fpWen=0 kills the gate.
    await env.reset()
    no_fpwen = _ready(0x63, pdest=3, fu_type=0x201, fp_wen=0, latency=0)
    first = await env.apply_cycle(enq=(no_fpwen,), busy_table=busy)
    second = await env.apply_cycle(busy_table=busy)
    issued = _issued([first.snapshot, second.snapshot])
    assert issued and issued[0]["robIdx_value"] == 0x63, (
        "fpWen=0 item was wrongly gated by the busy table"
    )


@pytest.mark.scenario("SC-RESP-SUCCESS")
async def test_success_response_releases_matching_inflight_item(iq_falu_fmul__env):
    """R-RESP-CONSUME / C-RESP-CONSUME: success frees the in-flight item exactly once.

    Independent expected (P-RESP): a legal success on the response channels frees
    the issued item within the bounded window (the matching channel/cycle is the
    deferred SC-RESP-MATCH-TIMING residual, so all four result channels are
    exercised).  The non-issuable item N stays, so ``out_validNum`` drops by
    exactly one (2 -> 1) and never below.  A success stream with no in-flight
    issued item is the control and must have no side effect.
    """

    env = iq_falu_fmul__env
    successes = [tx.Response(channel=channel, success=1) for channel in tx.RESP_CHANNELS]

    await env.reset()
    kept = _staged_nonissuable(0x91, pdest=1)
    await env.apply_cycle(enq=(kept,))
    await env.observe(2)

    # Control: successes while nothing is issued must not change occupancy.
    for _ in range(2):
        await env.apply_cycle(responses=successes)
    control = (await env.observe(1))[-1]
    assert _outputs(control)["validNum"] == 1, "unmatched success changed occupancy"
    assert _deq(control)["valid"] == 0

    issued_item = _ready(0x92, pdest=2, fu_type=0x201)
    result = await env.apply_cycle(enq=(issued_item,))
    snapshots = [result.snapshot, *await env.observe(3)]
    issued = _issued(snapshots)
    assert issued and issued[0]["robIdx_value"] == 0x92, "ready item did not issue"
    assert _outputs(snapshots[-1])["validNum"] == 2, (
        "issued item must stay counted until a success frees it"
    )

    for _ in range(5):
        await env.apply_cycle(responses=successes)
    tail = await env.observe(2)
    for snapshot in tail:
        assert _outputs(snapshot)["validNum"] == 1, (
            "success did not release exactly one (kept item N must remain): "
            f"validNum={_outputs(snapshot)['validNum']}"
        )
        assert _deq(snapshot)["valid"] == 0, "released item issued again"


@pytest.mark.scenario("SC-FLUSH-BRANCH")
async def test_flush_clears_three_branch_set_and_keeps_out_of_range(iq_falu_fmul__env):
    """R-FLUSH / C-FLUSH: the flush hit set is the OR of the three branches.

    Phase 1 (level=0): flush {flag=0, value=15, isFormer=0} hits newer items
    B(20), C(30) (branch 2, same flag/value greater) and D (flag differs), keeps
    A(10), E(5): occupancy 5 -> 2 and the kept items then issue as A, E.

    Phase 2: flush {flag=0, value=30, isFormer=1} (branch 3) hits C2(30,
    isFormer=0) only; then a level=1 exact flush {flag=0, value=10, isFormer=0}
    (branch 1) hits A2 only, leaving E2 which then issues.
    """

    env = iq_falu_fmul__env
    busy = tx.BusyTableRead(BUSY_CONFLICT)

    # Phase 1: branch 2 (newer + flag-different).
    await env.reset()
    items = [
        _ready(10, pdest=1, flag=0, is_former=0, fu_type=0x201),  # A kept
        _ready(20, pdest=2, flag=0, is_former=0, fu_type=0x201),  # B branch2
        _ready(30, pdest=3, flag=0, is_former=0, fu_type=0x201),  # C branch2
        _ready(5, pdest=4, flag=1, is_former=0, fu_type=0x201),   # D flag-diff
        _ready(5, pdest=5, flag=0, is_former=0, fu_type=0x201),   # E kept
    ]
    await _enqueue_paced(env, items, busy=busy)
    before = await env.apply_cycle(busy_table=busy)
    assert _outputs(before.snapshot)["validNum"] == 5

    flush1 = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=15, robIdx_isFormer=0)
    await env.apply_cycle(flush=flush1, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    after = await env.apply_cycle(busy_table=busy)
    assert _outputs(after.snapshot)["validNum"] == 2, (
        "level=0 branch-2 flush kept wrong set: expected 2 (A,E), got "
        f"{_outputs(after.snapshot)['validNum']}"
    )

    clear = await env.apply_cycle()
    issued = _issued([clear.snapshot, *await env.observe(3)])
    assert [d["robIdx_value"] for d in issued] == [10, 5], (
        f"kept items did not issue as A(10) then E(5): {[d['robIdx_value'] for d in issued]}"
    )

    # Phase 2: branch 3 then branch 1.
    await env.reset()
    items = [
        _ready(30, pdest=1, flag=0, is_former=0, fu_type=0x201),  # C2 branch3 target
        _ready(10, pdest=2, flag=0, is_former=0, fu_type=0x201),  # A2 branch1 target
        _ready(5, pdest=3, flag=0, is_former=0, fu_type=0x201),   # E2 kept
    ]
    await _enqueue_paced(env, items, busy=busy)
    before = await env.apply_cycle(busy_table=busy)
    assert _outputs(before.snapshot)["validNum"] == 3

    flush2 = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=30, robIdx_isFormer=1)
    await env.apply_cycle(flush=flush2, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    after2 = await env.apply_cycle(busy_table=busy)
    assert _outputs(after2.snapshot)["validNum"] == 2, (
        "branch-3 flush did not clear exactly C2: got "
        f"{_outputs(after2.snapshot)['validNum']}"
    )

    flush3 = tx.FlushRequest(level=1, robIdx_flag=0, robIdx_value=10, robIdx_isFormer=0)
    await env.apply_cycle(flush=flush3, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    after3 = await env.apply_cycle(busy_table=busy)
    assert _outputs(after3.snapshot)["validNum"] == 1, (
        "level=1 exact flush did not clear exactly A2: got "
        f"{_outputs(after3.snapshot)['validNum']}"
    )

    clear = await env.apply_cycle()
    issued = _issued([clear.snapshot, *await env.observe(2)])
    assert issued and issued[0]["robIdx_value"] == 5, (
        "only E2(5) should survive and issue; got "
        f"{[d['robIdx_value'] for d in issued]}"
    )
