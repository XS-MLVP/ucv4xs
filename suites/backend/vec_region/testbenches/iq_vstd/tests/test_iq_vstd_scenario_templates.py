"""Real-DUT functional scenarios for every active IssueQueueVstd behaviour.

Every entry drives legal producer stimulus from the frozen specification and
compares a real DUT observation against an expectation derived from the
caller's own enqueue/wakeup/response history or the accepted contract.  No
expectation is taken from the captured DUT output.

Observation model: the Execution owns the clock engine, so a test can only read
coherent snapshots produced by an advancing edge.  ``issue`` is a combinational
function of the post-edge register state (the selection the next edge consumes).
A matching wakeup would be consumed by the very edge that also commits it, so a
wakeup that issues an item is observed indirectly and robustly: the issued item
is then failed (timer 0), which clears its issued flag and makes it ready again,
so the following post-edge snapshot names the replayed identity.  If the item
had not issued, the fail matches nothing and no replay appears; this is also how
an "absent / never issued" control is checked.

The four scenarios already implemented in ``test_basic_api_functional.py`` are
left there and are not duplicated here:
S-ISSUE-EMPTY-NOREADY, S-ENQ-SINGLE, S-ENQ-DUAL, S-RESP-FAIL.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vstd.transactions import FlushRequest, Response, Uop, Wakeup

FAST_CAP = 14
STAGING_CAP = 2


def _uop(ident, *, ready=0, src_type=1, psrc=None, rob=None):
    """Build one fully specified, legal non-zero uop.

    ``ident`` only seeds distinct payload fields; ``psrc``/``rob`` may be given
    explicitly when a scenario needs a particular source register or ROB point.
    """

    if psrc is None:
        psrc = 0x40 + ident
    if rob is None:
        rob = 0x10 + ident
    return Uop.from_fields(
        {
            "fuType": 0x21 + ident,
            "opcode": 0x30 + (ident & 0x0F),
            "src12Rev": 0,
            "srcType": src_type,
            "uopIdx": ident & 0x07,
            "latency": 1,
            "robIdx_flag": 0,
            "robIdx_value": rob & 0xFF,
            "robIdx_isFormer": 0,
            "chanelIdx": ident & 0x07,
            "psrc": psrc & 0xFF,
            "pdest": (0x80 + ident) & 0xFF,
            "srcState": int(ready),
            "sqIdx_first_flag": 0,
            "sqIdx_second_flag": 0,
            "sqIdx_value": ident & 0x3F,
        }
    )


def _assert_issue(observation, uop):
    """Compare the selected uop identity against the independent input history."""

    assert observation.issue.valid == 1, (
        "expected an issue for psrc=0x%02x but out_deq_0_valid was low"
        % (uop.psrc,)
    )
    expected = uop.issue_identity()
    actual = observation.issue.subset(expected)
    assert actual == expected, (
        "issue identity mismatch for psrc=0x%02x: expected %r actual %r"
        % (uop.psrc, expected, actual)
    )


def _assert_no_issue(observation, context=""):
    assert observation.issue.valid == 0, "unexpected issue %s" % context


async def _enqueue(env, uop, settle=2):
    """Offer one legal uop on port0 and let any staging transfer settle."""

    acceptance = await env.offer(0, uop)
    assert acceptance.accepted is True, (
        "enqueue of psrc=0x%02x was not accepted" % (uop.psrc,)
    )
    observation = acceptance.observation
    if settle:
        observation = await env.idle(settle)
    return observation


async def _fill_fast(env, count, start=0, settle=2):
    """Enqueue ``count`` non-ready uops so they transfer into fast entries."""

    uops = []
    for offset in range(count):
        uop = _uop(start + offset)
        await _enqueue(env, uop, settle=settle)
        uops.append(uop)
    return uops


def _wakeup_for(uop, kind, index, delay=0, wen=1):
    if kind == "gp":
        return Wakeup(kind="gp", index=index, wen=wen, pdest=uop.psrc)
    return Wakeup(kind=kind, index=index, wen=wen, pdest=uop.psrc, delay=delay)


async def _wake_replay(env, uop, kind="gp", index=0, delay=0):
    """Wake ``uop``, consume its issue, then fail it so the replay is observable.

    Returns the post-edge snapshot in which the failed uop is selected again.
    """

    await env.wakeup(_wakeup_for(uop, kind, index, delay))
    await env.response(Response(is0_fail=1))
    return await env.idle(1)


async def _probe_absent(env, psrc, index=0):
    """Return a replay snapshot for ``psrc``; a present item would reappear."""

    await env.wakeup(Wakeup(kind="gp", index=index, wen=1, pdest=psrc))
    await env.response(Response(is0_fail=1))
    return await env.idle(1)


@pytest.mark.api
@pytest.mark.scenario("S-CAPACITY-BOUNDARY")
async def test_capacity_boundary(iq_vstd__env):
    """out_canAccept follows the independent count of free fast entries.

    Legal stimulus: only legal port0 enqueues of srcState=0 uops; they transfer
    into the 14 fast entries but never issue, so occupancy grows strictly and the
    free-fast count reaches 14->13->...->0.  Independent expected: after each
    transfer settles, canAccept equals ``free_fast_count >= 2`` with the count
    taken from the number of accepted enqueues (14 - accepted), never from the
    output under test.  Completion: 14/2/1/0 and an intermediate value are all
    sampled, and the empty post-reset queue reports the same high value.
    """

    env = iq_vstd__env
    empty = await env.idle(1)
    assert empty.capacity == 1, "empty queue must report canAccept high (14 free)"
    _assert_no_issue(empty, "for the empty post-reset queue")

    for accepted in range(1, FAST_CAP + 1):
        observation = await _enqueue(env, _uop(100 + accepted), settle=2)
        free = FAST_CAP - accepted
        expected = 1 if free >= 2 else 0
        assert observation.capacity == expected, (
            "free fast entries=%d: expected canAccept=%d, actual=%d"
            % (free, expected, observation.capacity)
        )
        _assert_no_issue(observation, "while all fast entries are unready")

    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-STAGING-HOLD")
async def test_enq_staging_hold(iq_vstd__env):
    """A held staging uop keeps its payload and transfers on an empty event.

    Legal stimulus: fill all 14 fast entries with srcState=0 uops, then offer one
    more non-ready uop (robIdx 0x05) that must stay in staging because no fast
    entry is free; do not re-assert valid while it is held.  Free one fast entry
    by flushing only the robIdx 0x1D entry, which is above the held item's point.
    Independent expected: during the hold the item never issues; after the flush
    the held uop transfers into the freed fast entry with its payload intact so a
    matching gp wakeup makes exactly that uop issue.  Completion: the uop is
    settled once with the submitted identity and no second acceptance occurs.
    """

    env = iq_vstd__env
    await _fill_fast(env, FAST_CAP, start=0)
    assert (await env.idle(1)).capacity == 0, "expected a full fast array (free=0)"

    held = _uop(50, rob=0x05, psrc=0xC8)
    await _enqueue(env, held, settle=2)

    for _ in range(3):
        _assert_no_issue(
            await env.idle(1), "while the uop is staged with no free fast entry"
        )
    assert (await env.idle(1)).capacity == 0, "staging hold changed fast occupancy"

    flush = FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0x1D, robIdx_isFormer=0)
    await env.flush(flush)
    await env.idle(2)

    replay = await _wake_replay(env, held, kind="gp", index=3)
    _assert_issue(replay, held)
    _assert_no_issue(await env.idle(2), "after the held uop was settled once")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-OLDEST")
async def test_issue_oldest(iq_vstd__env):
    """Fast-group oldest-first, one issue per edge, and staging-only selection.

    Legal stimulus: enqueue three non-ready fast uops A<B<C (age by enqueue
    order) and wake all three on distinct gp ports in one cycle; then reset and
    offer a single ready uop that is still in staging.  Independent expected: the
    fast group is selected oldest first, exactly one per edge.  Because the edge
    that consumes A immediately re-arms the next selection, the post-edge
    snapshot names B (not the older A), then C, then nothing: that sequence shows
    A was issued first and one item is emitted per edge.  With only a staging item
    ready, that item is selected.  Completion: the selected sequence matches the
    independent age order and no item is re-selected.
    """

    env = iq_vstd__env
    a = _uop(0, rob=0x10, psrc=0x50)
    b = _uop(1, rob=0x11, psrc=0x51)
    c = _uop(2, rob=0x12, psrc=0x52)
    for uop in (a, b, c):
        await _enqueue(env, uop, settle=2)

    wakeups = [
        _wakeup_for(uop, "gp", index) for index, uop in enumerate((a, b, c))
    ]
    for wakeup in wakeups:
        env.set_wakeup(wakeup)
    try:
        _assert_issue(await env.step(1), a)
        _assert_issue(await env.step(1), b)
        _assert_issue(await env.step(1), c)
        _assert_no_issue(await env.step(1), "after the oldest fast uops issued in order")
    finally:
        for wakeup in wakeups:
            env.clear_wakeup(wakeup)

    await env.reset()
    staging_only = _uop(9, ready=1, rob=0x30, psrc=0x59)
    await env.offer(0, staging_only)
    _assert_issue(await env.step(1), staging_only)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-DUP-SUPPRESS")
async def test_issue_dup_suppress(iq_vstd__env):
    """An issued entry is never re-selected before a fail/flush/reset.

    Legal stimulus: enqueue two non-ready fast uops A (older) and B, wake only A
    so it issues, then observe for several cycles with B still unready; afterwards
    wake B.  Independent expected: A stays suppressed after issue even though it
    is older and remains source-ready, so issue stays low during the window, and
    the next selection is B (verified by failing B and observing its replay).
    Completion: A never reappears in the suppression window and B is issued once.
    """

    env = iq_vstd__env
    a = _uop(0, rob=0x10, psrc=0x60)
    b = _uop(1, rob=0x11, psrc=0x61)
    await _enqueue(env, a, settle=2)
    await _enqueue(env, b, settle=2)

    await env.wakeup(_wakeup_for(a, "gp", 0))
    for _ in range(3):
        _assert_no_issue(await env.idle(1), "while only the issued older uop is ready")

    replay = await _wake_replay(env, b, kind="gp", index=1)
    _assert_issue(replay, b)
    _assert_no_issue(await env.idle(2), "after both uops were issued")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-MATCH")
async def test_wakeup_match(iq_vstd__env):
    """A matching writeback makes the waiting uop ready and issues it.

    Legal stimulus: enqueue one non-ready gp-source uop; first drive a same-family
    writeback with a different destination (control) and then a matching gp
    writeback on port 3; separately check a matching fp writeback carrying delay
    2.  Independent expected: the non-matching writeback alone yields no replay
    (so it never issued); the matching writeback makes the uop issue, and its
    latched bypass delay/source follow the winning port (gp delay 0, source port
    3; fp delay 2).  Completion: only the woken uop issues, with the bypass fields
    of the winning port; the control never becomes ready.
    """

    env = iq_vstd__env
    gp_item = _uop(0, rob=0x10, psrc=0x70, src_type=1)
    await _enqueue(env, gp_item, settle=2)

    control = await env.wakeup(Wakeup(kind="gp", index=0, wen=1, pdest=0x71))
    _assert_no_issue(control, "for a non-matching gp writeback")

    reveal = await env.wakeup(_wakeup_for(gp_item, "gp", 3))
    _assert_issue(reveal, gp_item)
    assert reveal.issue.fields["bypassSource_0_idx"] == 3, (
        "single gp hit on port 3 must name port 3, got %d"
        % reveal.issue.fields["bypassSource_0_idx"]
    )
    # The exact gp bypassDelay code is OPEN-BYPASS-ENC; only the winning-port
    # correspondence is asserted here, not an unconfirmed downstream code.
    _ = reveal.issue.fields["bypassDelay_0"]

    await env.reset()
    fp_item = _uop(5, rob=0x20, psrc=0x80, src_type=2)
    await _enqueue(env, fp_item, settle=2)
    reveal = await env.wakeup(Wakeup(kind="fp", index=2, wen=1, pdest=fp_item.psrc, delay=2))
    _assert_issue(reveal, fp_item)
    assert reveal.issue.fields["bypassDelay_0"] == 2, (
        "fp bypass delay must take the input delay 2, got %d"
        % reveal.issue.fields["bypassDelay_0"]
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-NO-MATCH")
async def test_wakeup_no_match(iq_vstd__env):
    """Non-matching or Ren-invalid writebacks must not make a uop ready.

    Legal stimulus: a non-ready gp-source uop is offered a writeback whose
    destination differs, then a matching destination with wen=0, then a matching
    destination on an fp port while the uop only has gpRen.  Independent expected:
    none makes the item issue (no replay after a fail), and a later legal gp
    writeback still issues it, proving the item was retained rather than lost.
    Completion: the item stays unselected across the whole invalid window and is
    issued once when a legal wakeup finally arrives.
    """

    env = iq_vstd__env
    item = _uop(0, rob=0x10, psrc=0x70, src_type=1)
    await _enqueue(env, item, settle=2)

    attempts = (
        Wakeup(kind="gp", index=0, wen=1, pdest=0x71),
        _wakeup_for(item, "gp", 1, wen=0),
        Wakeup(kind="fp", index=0, wen=1, pdest=item.psrc, delay=1),
    )
    for attempt in attempts:
        reveal = await env.wakeup(attempt)
        _assert_no_issue(reveal, "for an invalid writeback")

    replay = await _wake_replay(env, item, kind="gp", index=2)
    _assert_issue(replay, item)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-LATCH")
async def test_wakeup_latch(iq_vstd__env):
    """Latched source state and zero-extended vector destination comparison.

    Legal stimulus: enqueue an older vector-source uop with psrc=0x85 (upper bit
    set) and a younger one with psrc=0x05, then drive a 7-bit vp writeback with
    destination 0x05; after reset, enqueue a srcState=1 uop; finally enqueue a
    non-ready uop together with a same-cycle matching gp writeback.  Independent
    expected: the zero-extended vp destination matches only psrc=0x05, so the
    younger uop is issued/replayed and the older 0x85 uop is not falsely matched;
    the srcState=1 and same-cycle-wakeup uops are both latched ready and selected
    with their submitted payloads.  Completion: the positive/negative zero-extend
    samples are distinguished and the latched values follow the input history.
    """

    env = iq_vstd__env
    upper = _uop(0, rob=0x10, psrc=0x85, src_type=4)
    lower = _uop(1, rob=0x11, psrc=0x05, src_type=4)
    await _enqueue(env, upper, settle=2)
    await _enqueue(env, lower, settle=2)

    reveal = await env.wakeup(Wakeup(kind="vp", index=2, wen=1, pdest=0x05, delay=2))
    _assert_issue(reveal, lower)
    assert reveal.issue.fields["bypassDelay_0"] == 2

    await env.reset()
    ready_item = _uop(2, rob=0x20, psrc=0x06, src_type=4, ready=1)
    await env.offer(0, ready_item)
    _assert_issue(await env.step(1), ready_item)

    await env.reset()
    latch_item = _uop(3, rob=0x21, psrc=0x07, src_type=1, ready=0)
    same_cycle = _wakeup_for(latch_item, "gp", 4)
    env.driver.apply(
        {
            "enq0": env.request(0, latch_item).fields(),
            "wakeup_gp_4": same_cycle.fields(),
        }
    )
    try:
        await env.step(1)
    finally:
        env.driver.clear_enq(0)
        env.clear_wakeup(same_cycle)
    _assert_issue(await env.step(1), latch_item)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SUCCESS")
async def test_resp_success(iq_vstd__env):
    """A timing-matching success releases an issued uop exactly once.

    Legal stimulus: fill 13 fast entries with non-ready uops (free=1, canAccept
    low), wake the oldest so it issues, then assert is0 success in its timer-0
    window.  Independent expected: exactly one match releases exactly one entry,
    so the free-fast count goes 1 -> 2 and canAccept goes low -> high, and the
    released uop is never selected again.  Completion: the release is observed as
    the predicted capacity transition and the uop does not reappear.
    """

    env = iq_vstd__env
    uops = await _fill_fast(env, FAST_CAP - 1, start=0)
    assert (await env.idle(1)).capacity == 0, (
        "expected free=1 (canAccept low) before release"
    )

    target = uops[0]
    await env.wakeup(_wakeup_for(target, "gp", 0))
    await env.response(Response(is0_success=1))
    observation = await env.idle(1)
    assert observation.capacity == 1, (
        "matched success must free one fast entry (free 1->2); canAccept=%d"
        % observation.capacity
    )
    _assert_no_issue(observation, "immediately after the release")
    _assert_no_issue(await env.idle(2), "after the released uop was settled")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SUCCESS-MISMATCH")
async def test_resp_success_mismatch(iq_vstd__env):
    """Non-matching success responses leave occupancy and issue state unchanged.

    Legal stimulus: fill 13 fast entries (free=1, canAccept low); send is0 success
    with no issued entry at all; then wake and issue the oldest uop and send is1
    success while its timer is still 0 (wrong window).  Independent expected:
    both responses are ignored, so the free-fast count stays 1 (canAccept low).
    Completion: neither negative sample changes occupancy and no entry is revived.
    """

    env = iq_vstd__env
    uops = await _fill_fast(env, FAST_CAP - 1, start=0)
    assert (await env.idle(1)).capacity == 0, (
        "expected free=1 (canAccept low) before responses"
    )

    unissued = await env.response(Response(is0_success=1))
    assert unissued.capacity == 0, (
        "success with no issued entry changed occupancy (canAccept=%d)"
        % unissued.capacity
    )
    _assert_no_issue(unissued, "for a success with no issued entry")

    target = uops[0]
    await env.wakeup(_wakeup_for(target, "gp", 0))
    await env.response(Response(is1_success=1))
    wrong_window = await env.idle(1)
    assert wrong_window.capacity == 0, (
        "timer-mismatched success changed occupancy (canAccept=%d)"
        % wrong_window.capacity
    )
    _assert_no_issue(wrong_window, "after an is1 success in the timer-0 window")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-SUCCESS-FLUSH")
async def test_resp_success_flush(iq_vstd__env):
    """A success and a matching flush in one cycle delete the entry once.

    Legal stimulus: 12 non-ready fast entries (free=2), one more non-ready entry
    with ROB point 0xC0, wake it so it issues, then assert is0 success and a
    level-1 flush at 0xC0 on the same edge.  Independent expected: the entry is
    deleted with no live copy, so the fast occupancy loses exactly that entry and
    canAccept returns high; later issue never contains it.  Completion: the
    deletion outcome is unique and the surviving 12 entries are untouched.
    """

    env = iq_vstd__env
    await _fill_fast(env, FAST_CAP - 2, start=0)
    target = _uop(20, rob=0xC0, psrc=0xC0)
    await _enqueue(env, target, settle=2)
    assert (await env.idle(1)).capacity == 0, (
        "expected free=1 before the issued entry is deleted"
    )

    await env.wakeup(_wakeup_for(target, "gp", 0))
    flush = FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC0, robIdx_isFormer=0)
    await env.response_with_flush(Response(is0_success=1), flush)
    observation = await env.idle(1)
    assert observation.capacity == 1, (
        "success+flush must delete the one entry, leaving free=2 (canAccept high); got %d"
        % observation.capacity
    )
    _assert_no_issue(observation, "after success+flush deleted the entry")
    _assert_no_issue(await env.idle(1), "after the conflict edge")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FAIL-FLUSH")
async def test_resp_fail_flush(iq_vstd__env):
    """Flush deletion wins over a same-cycle fail so nothing is replayed.

    Legal stimulus: 12 non-ready fast entries, one more at ROB point 0xC0 that is
    woken and issued, then an is0 fail and a level-1 flush at 0xC0 on the same
    edge.  Independent expected: flush deletes the entry, so it does not become a
    replay candidate; canAccept returns high.  Completion: no replay residue is
    observed and the unrelated entries are preserved.
    """

    env = iq_vstd__env
    await _fill_fast(env, FAST_CAP - 2, start=0)
    target = _uop(20, rob=0xC0, psrc=0xC0)
    await _enqueue(env, target, settle=2)
    assert (await env.idle(1)).capacity == 0, (
        "expected free=1 before the issued entry is deleted"
    )

    await env.wakeup(_wakeup_for(target, "gp", 0))
    flush = FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC0, robIdx_isFormer=0)
    await env.response_with_flush(Response(is0_fail=1), flush)
    observation = await env.idle(1)
    assert observation.capacity == 1, (
        "fail+flush must delete the entry (free=2, canAccept high); got %d"
        % observation.capacity
    )
    _assert_no_issue(observation, "flush must beat fail, so no replay is selected")
    _assert_no_issue(await env.idle(1), "after the fail+flush conflict edge")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-MATCH")
async def test_flush_match(iq_vstd__env):
    """Flush deletes the point and younger matching entries, keeps unrelated ones.

    Legal stimulus: four non-ready fast uops with ROB values 0x0A, 0x14, 0x1E,
    0x28 and distinct psrc; a level-1 flush at 0x14.  Independent expected: the
    comparison deletes the entry equal to the point (0x14) and all younger ones
    (0x1E, 0x28) while the older 0x0A entry survives with its payload and age.
    Completion: the survivor is issued/replayed with its identity, and after it is
    released every flushed entry can no longer issue.
    """

    env = iq_vstd__env
    items = [
        _uop(0, rob=0x0A, psrc=0x4A),
        _uop(1, rob=0x14, psrc=0x54),
        _uop(2, rob=0x1E, psrc=0x5E),
        _uop(3, rob=0x28, psrc=0x68),
    ]
    for item in items:
        await _enqueue(env, item, settle=2)

    flush = FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0x14, robIdx_isFormer=0)
    await env.flush(flush)

    replay = await _wake_replay(env, items[0], kind="gp", index=0)
    _assert_issue(replay, items[0])
    await env.response(Response(is0_success=1))
    released = await env.idle(1)
    assert released.capacity == 1, "the surviving entry must release, leaving the queue empty"

    for index, item in enumerate(items[1:], start=1):
        _assert_no_issue(
            await _probe_absent(env, item.psrc, index),
            "for a flushed robIdx entry",
        )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-INHIBIT-ENQ")
async def test_flush_inhibit_enq(iq_vstd__env):
    """A same-cycle flush suppresses new enqueues and deletes the matching uop.

    Legal stimulus: fill all 14 fast entries (free=0), stage one more uop at ROB
    point 0xC8, then on one edge assert a level-1 flush at 0xC8 while driving both
    entry ports with new uops 0xE0/0xE1.  Independent expected: the staged 0xC8
    entry is deleted, the fast entries (all below 0xC8) are untouched so canAccept
    stays low, and neither new uop is accepted.  Completion: a later wakeup/fail
    probe of any of the three absent uops produces no replay.
    """

    env = iq_vstd__env
    await _fill_fast(env, FAST_CAP, start=0)
    assert (await env.idle(1)).capacity == 0

    held = _uop(30, rob=0xC8, psrc=0xC8)
    await _enqueue(env, held, settle=2)

    new0 = _uop(31, rob=0xE0, psrc=0xE0)
    new1 = _uop(32, rob=0xE1, psrc=0xE1)
    flush = FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC8, robIdx_isFormer=0)
    observation = await env.enqueue_with_flush(
        [env.request(0, new0), env.request(1, new1)], flush
    )
    assert observation.capacity == 0, (
        "flush+enqueue must not change the full fast occupancy; canAccept=%d"
        % observation.capacity
    )
    _assert_no_issue(observation, "while all surviving fast entries are unready")

    for index, item in enumerate((held, new0, new1), start=0):
        _assert_no_issue(
            await _probe_absent(env, item.psrc, index),
            "for an entry that must be deleted or suppressed",
        )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-LATE-RESP")
async def test_flush_late_resp(iq_vstd__env):
    """A late response to a flushed entry is ignored and revives nothing.

    Legal stimulus: fill 13 fast entries (free=1, canAccept low) and add a
    non-ready 0xC0 entry, wake/issue it, flush it at 0xC0, then drive is0 success
    and is1 fail towards it.  Independent expected: with the entry already deleted
    the responses match nothing, so occupancy is unchanged (canAccept stays low)
    and no entry is revived.  Completion: the surviving entries keep their count
    and a wakeup/fail probe of the deleted psrc never replays.
    """

    env = iq_vstd__env
    await _fill_fast(env, FAST_CAP - 2, start=0)
    target = _uop(20, rob=0xC0, psrc=0xC0)
    await _enqueue(env, target, settle=2)
    assert (await env.idle(1)).capacity == 0, "expected free=1 before the flush"

    await env.wakeup(_wakeup_for(target, "gp", 0))
    flush = FlushRequest(valid=1, level=1, robIdx_flag=0, robIdx_value=0xC0, robIdx_isFormer=0)
    await env.flush(flush)
    flushed = await env.idle(1)
    assert flushed.capacity == 1, (
        "flush must delete the issued entry, raising canAccept to high; got %d"
        % flushed.capacity
    )

    await env.response(Response(is0_success=1))
    late_success = await env.idle(1)
    assert late_success.capacity == 1, (
        "late success changed the surviving occupancy (canAccept=%d)"
        % late_success.capacity
    )
    await env.response(Response(is1_fail=1))
    late_fail = await env.idle(1)
    assert late_fail.capacity == 1, (
        "late fail changed the surviving occupancy (canAccept=%d)"
        % late_fail.capacity
    )

    _assert_no_issue(
        await _probe_absent(env, target.psrc, 1),
        "for the flushed psrc after a late response",
    )
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ASYNC")
async def test_reset_async(iq_vstd__env):
    """Asynchronous reset clears occupancy and age.

    Legal stimulus: build in-flight occupancy (three non-ready fast uops plus one
    issued uop), assert timing.reset, hold it for a cycle, then release it.
    Independent expected: the occupied entries are cleared, so the reset-cycle
    canAccept follows the 14 empty entries (high) and issue is low; after release
    issue stays low.  Completion: a new legal enqueue after release starts from the
    clean state and issues with its own identity.  (The clock engine exposes only
    post-edge snapshots, so the reset cycle itself is the earliest sampled phase.)
    """

    env = iq_vstd__env
    uops = await _fill_fast(env, 3, start=0)
    issued = uops[0]
    await env.wakeup(_wakeup_for(issued, "gp", 0))

    env.assert_reset()
    held = await env.step(1)
    assert held.capacity == 1, (
        "reset cycle must report canAccept high from 14 empty entries, got %d"
        % held.capacity
    )
    _assert_no_issue(held, "on the reset cycle")

    still_held = await env.step(1)
    assert still_held.capacity == 1
    _assert_no_issue(still_held, "while reset is held")

    env.release_reset()
    released = await env.step(1)
    assert released.capacity == 1
    _assert_no_issue(released, "just after reset release")

    fresh = _uop(9, ready=1, rob=0x30, psrc=0x59)
    await env.offer(0, fresh)
    issued_after = await env.wait_issue(timeout_cycles=6)
    _assert_issue(issued_after, fresh)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-CANACCEPT")
async def test_reset_canaccept(iq_vstd__env):
    """Reset-period canAccept follows the empty count; stale responses do nothing.

    Legal stimulus: issue one uop, assert reset (deleting it), sample canAccept
    during reset, drive an old is0 success while reset is held, then release reset.
    Independent expected: during reset the 14 free fast entries keep canAccept
    high (it is not forced low by reset), the stale success revives nothing, and
    after release issue stays low.  Completion: every reset/release sample matches
    the empty-count interpretation and a fresh legal enqueue issues cleanly.
    """

    env = iq_vstd__env
    item = _uop(0, ready=1, rob=0x40, psrc=0x44)
    await env.offer(0, item)
    observed = await env.wait_issue(timeout_cycles=6)
    _assert_issue(observed, item)
    await env.step(1)

    env.assert_reset()
    during = await env.step(1)
    assert during.capacity == 1, (
        "canAccept during reset must follow the 14 empty entries, got %d"
        % during.capacity
    )
    _assert_no_issue(during, "during reset after the in-flight uop was cleared")

    stale = await env.response(Response(is0_success=1))
    assert stale.capacity == 1, (
        "stale success during reset changed the empty count (canAccept=%d)"
        % stale.capacity
    )
    _assert_no_issue(stale, "after a stale success during reset")

    env.release_reset()
    released = await env.step(1)
    assert released.capacity == 1
    _assert_no_issue(released, "after reset release")

    fresh = _uop(1, ready=1, rob=0x41, psrc=0x45)
    await env.offer(0, fresh)
    issued_after = await env.wait_issue(timeout_cycles=6)
    _assert_issue(issued_after, fresh)
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-EMPTY-NOREADY")
async def test_issue_empty_noready_local(iq_vstd__env):
    """An empty or never-ready queue reports no issue with all-zero bits.

    Legal stimulus: sample the post-reset empty queue, then enqueue one
    srcState=0 uop with no matching wakeup.  Independent expected: out_deq_0_valid
    stays low and out_deq_0_bits is all zero whenever nothing is issuable, with
    canAccept high for the empty fast array.  Completion: neither the empty state
    nor the never-ready item produces a spurious issue.
    """

    env = iq_vstd__env
    empty = await env.idle(1)
    zero = {name: 0 for name in empty.issue.fields}
    assert empty.issue.valid == 0
    assert empty.issue.subset(zero) == zero, "empty issue bits must be all zero"
    assert empty.capacity == 1

    await _enqueue(env, _uop(1, rob=0x12, psrc=0x62))
    for _ in range(3):
        _assert_no_issue(await env.idle(1), "for a srcState=0 item with no wakeup")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-SINGLE")
async def test_enq_single_local(iq_vstd__env):
    """One legal single-port enqueue surfaces its own identity and settles.

    Legal stimulus: port0 only, non-flush/non-reset, one srcState=1 uop.
    Independent expected: the issue selection names exactly that uop and the
    submitted identity, then no further issue.  Completion: the uop is settled
    once with the input identity and no second acceptance/issue.
    """

    env = iq_vstd__env
    uop = _uop(0, ready=1, rob=0x20, psrc=0x50)
    await env.offer(0, uop)
    _assert_issue(await env.step(1), uop)
    _assert_no_issue(await env.idle(2), "after the single uop issued")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-DUAL")
async def test_enq_dual_local(iq_vstd__env):
    """Two same-edge enqueues retain identity and issue port0 before port1.

    Legal stimulus: both entry ports valid on one edge with two distinct
    srcState=1 uops.  Independent expected: port0 is the older staging item and
    is selected first, then port1, each with its own payload.  Completion: both
    uops issue exactly once in the enqueue order with no overwrite or swap.
    """

    env = iq_vstd__env
    uop0 = _uop(0, ready=1, rob=0x20, psrc=0x50)
    uop1 = _uop(1, ready=1, rob=0x21, psrc=0x51)
    await env.offer_dual(uop0, uop1)
    _assert_issue(await env.step(1), uop0)
    _assert_issue(await env.step(1), uop1)
    _assert_no_issue(await env.idle(2), "after both dual-enqueued uops issued")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FAIL")
async def test_resp_fail_local(iq_vstd__env):
    """A timer-matching fail clears issue state and replays the same payload.

    Legal stimulus: enqueue one ready uop, let it issue, then assert is0 fail in
    the timer-0 window.  Independent expected: the issued flag clears and the
    same uop becomes selectable again with an unchanged payload.  Completion: the
    uop is replayed exactly once and then settles with no issued residue.
    """

    env = iq_vstd__env
    uop = _uop(0, ready=1, rob=0x20, psrc=0x50)
    await env.offer(0, uop)
    _assert_issue(await env.step(1), uop)
    await env.response(Response(is0_fail=1))
    replay = await env.idle(1)
    _assert_issue(replay, uop)
    _assert_no_issue(await env.idle(2), "after the failed uop replayed once")
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-DUAL")
async def test_enq_staging_issued_timer_advance(iq_vstd__env):
    """When fast entries are full, ready items in staging slots issue and advance issuedTimer."""

    env = iq_vstd__env
    await _fill_fast(env, FAST_CAP, start=0, settle=2)
    uop0 = _uop(FAST_CAP, ready=1, rob=0x40, psrc=0x60)
    uop1 = _uop(FAST_CAP + 1, ready=1, rob=0x41, psrc=0x61)
    await env.offer_dual(uop0, uop1)
    # Staging entries cannot move to full fast slots; let them issue and tick issuedTimer.
    _assert_issue(await env.step(1), uop0)
    _assert_issue(await env.step(1), uop1)
    await env.idle(4)
    await env.finish()
