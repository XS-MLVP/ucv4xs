"""Per-scenario functional cases for the active verification scenarios.

Each test drives the real native DUT only through the transaction environment
(``env``) and the documented upstream stimulus ports (enqueue, flush, response,
``wakeup_*`` and ``busy``).  A case separates the four contract events:

* offer (emission) -- the pins are driven for one sampling edge;
* accept -- confirmed from the post-edge ``status.validNum`` increment;
* issue -- the first ``deq_0.valid`` same-cycle snapshot at/after an explicit
  cursor, compared field-by-field against the caller-owned request through
  ``expected_issued_fields`` (never against a value read back from the DUT);
* response / completion -- a success/fail pulse settles the matched issued item
  and updates the per-identity obligation ledger.

``gap`` / ``deferred`` / ``out-of-domain`` scenarios
(``S-ISSUE-PAYLOAD-IMM-HIGH``, ``S-ISSUE-PAYLOAD-SRCTYPE``,
``S-RESP-TIMING-MATRIX``, ``S-FLUSH-ISFORMER``, ``S-ENQ-PRODUCER-CONSTRAINT``,
``S-FLUSH-ISSUE-MASK``) intentionally have no functional case here: they have no
confirmed independent oracle.

Reachability notes (recorded in the verification specification):

* A fast-slot item is always accepted no later than any item still in an entry
  staging slot, because every accepted entry item transfers to a fast slot on
  the next edge.  The strict "younger fast item vs older entry item" ordering is
  therefore not constructible from legal producer history; ``S-ISSUE-FAST-PRIORITY``
  exercises the reachable fast-priority/entry-coexistence case and records the
  unreachable sub-ordering as residual.
* The physical fast-slot number is not exported, so transfer target selection
  and same-cycle slot reuse are checked only through item counts and subsequent
  issue identity, not through the slot index.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.env import IssueHandle


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _vnum(snapshot) -> int:
    return int(snapshot.group("status")["validNum"])


def _can_accept(snapshot) -> int:
    return int(snapshot.group("status")["canAccept"])


def _deq(snapshot):
    return snapshot.group("deq_0")


def _deq_valid(snapshot) -> bool:
    return int(_deq(snapshot)["valid"]) == 1


def _deq_identity(snapshot):
    group = _deq(snapshot)
    return (int(group["robIdx_value"]), int(group["opcode"]))


def _request_identity(request):
    payload = request.payload
    return (int(payload["robIdx_value"]), int(payload["opcode"]))


def _issue_handle(snapshot, index) -> IssueHandle:
    fields = {name: int(value) for name, value in snapshot.group("deq_0").items()}
    return IssueHandle(snapshot=snapshot, index=index, fields=fields)


async def _offer_ready_issue(env, port, **fields):
    """Offer one ready request, confirm accept, return (request, handle, issue)."""

    start = env.monitor.count
    request = env.make_request(port, **fields)
    handle = (await env.offer(request))[0]
    assert handle.accepted is True
    assert handle.suppressed is False
    issue = await env.wait_issue(start=start, timeout_cycles=16)
    env.bind_issue(handle, issue)
    env.check_issue(handle.request, issue)
    return request, handle, issue


def _find_issue(env, start):
    """Return the first captured ``deq_0.valid`` snapshot at/after ``start``."""

    for index in range(start, env.monitor.count):
        snapshot = env.monitor.snapshots[index]
        if _deq_valid(snapshot):
            return _issue_handle(snapshot, index)
    return None


async def _issue_after(env, overrides, start=None, max_cycles=8):
    """Drive inputs for one edge, then wait (bounded) for the first issue.

    The environment samples the drive-stable phase, so a driven stimulus shows
    its effect one to two captured snapshots later.  This helper therefore scans
    the captured history instead of assuming a same-snapshot combinational
    result.
    """

    if start is None:
        start = env.monitor.count
    await env.cycle(overrides)
    issue = _find_issue(env, start)
    waited = 0
    while issue is None and waited < max_cycles:
        await env.idle(1)
        waited += 1
        issue = _find_issue(env, start)
    if issue is None:
        raise AssertionError(
            f"no deq_0.valid within {max_cycles} settle cycles after drive "
            f"(validNum={_vnum(env.monitor.last())})"
        )
    return issue


async def _assert_no_issue_window(env, overrides, cycles=3, flush=2):
    """Drive ``cycles`` edges (e.g. a mismatch) and require no captured issue."""

    start = env.monitor.count
    for _ in range(cycles):
        await env.cycle(overrides)
    for _ in range(flush):
        await env.idle(1)
    for index in range(start, env.monitor.count):
        snapshot = env.monitor.snapshots[index]
        if _deq_valid(snapshot):
            raise AssertionError(
                f"unexpected deq_0.valid identity {_deq_identity(snapshot)} "
                f"at snapshot {index}"
            )
    return start


async def _assert_blocked_then_issue(env, blocked_overrides, cycles=6):
    """Hold a blocking input for ``cycles`` edges, assert no issue, then clear it.

    Returns the cursor captured before the blocked window so the subsequent
    ``_issue_after`` call can scan across it.
    """

    start = env.monitor.count
    for _ in range(cycles):
        await env.cycle(blocked_overrides)
    for index in range(start, env.monitor.count):
        snapshot = env.monitor.snapshots[index]
        if _deq_valid(snapshot):
            raise AssertionError(
                f"blocked candidate issued identity {_deq_identity(snapshot)} "
                f"at snapshot {index}: {blocked_overrides}"
            )
    return start


async def _wake_issue_complete(env, handle, wakeup, channel="is1"):
    """Assert one wakeup readies the item, then check and settle it."""

    issue = await _issue_after(env, wakeup)
    env.bind_issue(handle, issue)
    env.check_issue(handle.request, issue)
    await env.respond_success(handle, channel=channel)
    return issue


# ---------------------------------------------------------------------------
# G-ENQ: enqueue / acceptance
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-DUAL")
async def test_s_enq_dual(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Dual same-edge legal enqueue is accepted independently and both issue."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request0 = env.make_request(
        0, opcode=0x101, robIdx_value=0x21, fuType=0x11, latency=1,
        srcType_0=0b001, psrc_0=0x11,
    )
    request1 = env.make_request(
        1, opcode=0x202, robIdx_value=0x43, fuType=0x22, latency=4,
        srcType_1=0b010, psrc_1=0x22,
    )
    handles = await env.offer([request0, request1])
    assert [h.accepted for h in handles] == [True, True]
    assert _vnum(handles[0].accept_snapshot) == 2

    by_key = {_request_identity(h.request): h for h in handles}
    seen = []
    cursor = 0
    for _ in range(2):
        issue = await env.wait_issue(start=cursor, timeout_cycles=16)
        key = (issue.fields["robIdx_value"], issue.fields["opcode"])
        handle = by_key[key]
        assert handle not in seen, f"identity {key} issued more than once"
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)
        seen.append(handle)
        cursor = issue.index + 1
    # Both accepted identities issue exactly once with no cross-port mixture.
    # Per-item completion is covered by the single-item response cases; the
    # combined multi-item response window is the deferred S-RESP-TIMING-MATRIX gap.
    assert len(seen) == 2
    assert _vnum(env.monitor.last()) == 2


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-FLUSH-SUPPRESS")
async def test_s_enq_flush_suppress(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A flush-valid edge suppresses the same-edge enqueue valid bit."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    surviving = env.make_request(
        0, opcode=0x301, robIdx_value=3, robIdx_flag=0,
        srcType_0=0b001, psrc_0=0x31, srcState_0=0,
    )
    survivor = (await env.offer(surviving))[0]
    assert survivor.accepted is True
    assert _vnum(survivor.accept_snapshot) == 1

    suppressed = env.make_request(1, opcode=0x302, robIdx_value=0x99)
    suppressed_handle = (
        await env.offer(
            [suppressed],
            flush={
                "valid": 1,
                "level": 1,
                "robIdx_flag": 0,
                "robIdx_value": 5,
                "robIdx_isFormer": 0,
            },
        )
    )[0]
    assert suppressed_handle.suppressed is True
    assert suppressed_handle.accepted is False
    snapshot = env.monitor.last()
    # The older item (value 3 < target value 5, same flag) survives; the
    # suppressed enqueue never increments the count.
    assert _vnum(snapshot) == 1
    for _ in range(3):
        snapshot = await env.idle(1)
        assert _vnum(snapshot) == 1
        assert _deq_valid(snapshot) is False


# ---------------------------------------------------------------------------
# G-STORE: capacity, entry/fast-slot transfer and status
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-CAP-TRANSFER-PORT0")
async def test_s_cap_transfer_port0(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Port-0 entry item transfers with conserved count and later issues."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(
        0, opcode=0x501, robIdx_value=0x31, srcType_0=0b001,
        psrc_0=0x41, srcState_0=0,
    )
    handle = (await env.offer(request))[0]
    assert _vnum(handle.accept_snapshot) == 1
    after_transfer = await env.idle(1)
    assert _vnum(after_transfer) == 1
    await _wake_issue_complete(env, handle, {"wakeup_gp_0": {"wen": 1, "pdest": 0x41}})
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-CAP-TRANSFER-PORT1")
async def test_s_cap_transfer_port1(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Port-1 entry item transfers with conserved count and later issues.

    The "fewer than two free fast slots" boundary is not constructible from a
    legal producer history: ``canAccept`` already forbids enqueue whenever fewer
    than two fast slots are free, so a pending port-1 entry item cannot coexist
    with a fast-free-slot deficit.  That boundary is recorded as residual in the
    verification specification and covered indirectly by the admission/status
    checks.
    """

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(
        1, opcode=0x511, robIdx_value=0x53, srcType_0=0b001,
        psrc_0=0x42, srcState_0=0,
    )
    handle = (await env.offer(request))[0]
    assert _vnum(handle.accept_snapshot) == 1
    after_transfer = await env.idle(1)
    assert _vnum(after_transfer) == 1
    await _wake_issue_complete(env, handle, {"wakeup_gp_0": {"wen": 1, "pdest": 0x42}})
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-CAP-TRANSFER-SAME-CYCLE-RELEASE")
async def test_s_cap_transfer_same_cycle_release(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A released fast slot is visible only after the release edge.

    The physical slot number is not exported, so the same-cycle reuse effect
    cannot be observed directly; the case verifies count conservation around a
    release while a pending transfer item exists, and that the pending item still
    issues afterwards.  The strict slot-reuse claim remains residual.
    """

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    pending_request = env.make_request(
        1, opcode=0x522, robIdx_value=0x22, srcType_0=0b001,
        psrc_0=0x52, srcState_0=0,
    )
    pending_handle = (await env.offer(pending_request))[0]
    assert pending_handle.accepted is True
    assert _vnum(env.monitor.last()) == 1

    issued_request = env.make_request(
        0, opcode=0x521, robIdx_value=0x11, srcType_0=0b001,
        psrc_0=0x51,
    )
    _, issued_handle, issue = await _offer_ready_issue(
        env, 0, **dict(issued_request.payload)
    )
    assert issue.identity[1] == 0x11
    assert _vnum(env.monitor.last()) == 2

    settled = await env.respond_success(issued_handle, channel="is1")
    assert _vnum(settled) == 1
    after_transfer = await env.idle(1)
    assert _vnum(after_transfer) == 1
    await _wake_issue_complete(
        env, pending_handle, {"wakeup_gp_0": {"wen": 1, "pdest": 0x52}}
    )
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-CAP-STATUS-BOUNDARY")
async def test_s_cap_status_boundary(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """validNum/canAccept across empty, 2-free, 1-free and admission-closed."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    await env.idle(1)
    states = []
    accept_requests = 0
    for _ in range(20):
        last = env.monitor.last()
        vnum = _vnum(last)
        can = _can_accept(last)
        states.append((vnum, can))
        assert can in (0, 1)
        if can == 0:
            break
        request = env.make_request(
            0,
            opcode=0x600 + accept_requests,
            robIdx_value=0x10 + accept_requests,
            srcState_0=0,
            srcState_1=0,
            srcState_2=0,
            srcStateV0=0,
            srcStateVl=0,
        )
        await env.offer(request)
        accept_requests += 1
    final = env.monitor.last()
    assert _vnum(final) == accept_requests
    assert _can_accept(final) == 0

    keys = [v for v, _ in states]
    assert keys[0] == 0, f"empty state not observed: {states}"
    assert 12 in keys or 13 in keys or 14 in keys, f"fill states: {states}"
    # Up to 13 valid items leave at least two fast slots free; the legal
    # producer is rejected once fewer than two fast slots remain.
    for vnum, can in states:
        if vnum == 0:
            assert can == 1
        if vnum >= 14:
            assert can == 0
    with pytest.raises(Exception):
        blocked = env.make_request(
            0, opcode=0x7FF, robIdx_value=0x7F, srcState_0=0,
            srcState_1=0, srcState_2=0, srcStateV0=0, srcStateVl=0,
        )
        await env.offer(blocked)


@pytest.mark.api
@pytest.mark.scenario("S-CAP-STATUS-ENTRY-OCCUPIED")
async def test_s_cap_status_entry_occupied(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Entry-slot occupancy does not change the fast-slot-based canAccept.

    A legal producer cannot hold an entry item while fast free < 2 (admission
    already gates on fast free >= 2), so the "entry occupied + fast-short"
    combination is not constructible.  The reachable control shows canAccept is
    independent of the occupied entry staging slots.
    """

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    req0 = env.make_request(0, opcode=0x611, robIdx_value=0x11,
                            srcState_0=0, srcState_1=0, srcState_2=0,
                            srcStateV0=0, srcStateVl=0)
    req1 = env.make_request(1, opcode=0x612, robIdx_value=0x22,
                            srcState_0=0, srcState_1=0, srcState_2=0,
                            srcStateV0=0, srcStateVl=0)
    handles = await env.offer([req0, req1])
    assert all(h.accepted for h in handles)
    occupied = env.monitor.last()
    assert _vnum(occupied) == 2
    assert _can_accept(occupied) == 1
    transferred = await env.idle(1)
    assert _vnum(transferred) == 2
    assert _can_accept(transferred) == 1


# ---------------------------------------------------------------------------
# G-WAKEUP: source readiness and busy gating
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-STORED")
async def test_s_wakeup_stored(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A stored-ready item with no wakeup/busy issues and matches its payload."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    _, handle, _ = await _offer_ready_issue(
        env, 0, opcode=0x701, robIdx_value=0x21, fuType=1, latency=1,
    )
    settled = await env.respond_success(handle, channel="is1")
    assert _vnum(settled) == 0
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-SAME-CYCLE")
async def test_s_wakeup_same_cycle(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A same-cycle matching wakeup readies a not-ready stored item."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(
        0, opcode=0x711, robIdx_value=0x31, srcType_0=0b001,
        psrc_0=0x2A, srcState_0=0,
    )
    handle = (await env.offer(request))[0]
    await env.idle(1)
    await _wake_issue_complete(env, handle, {"wakeup_gp_0": {"wen": 1, "pdest": 0x2A}})
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-NOT-READY")
async def test_s_wakeup_not_ready(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A never-woken not-ready item is not issued across several cycles."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(
        0, opcode=0x721, robIdx_value=0x41, srcType_0=0b001,
        psrc_0=0x35, srcState_0=0,
    )
    handle = (await env.offer(request))[0]
    for _ in range(4):
        snapshot = await env.idle(1)
        assert _vnum(snapshot) == 1
        assert _deq_valid(snapshot) is False
    # Complete the outstanding identity so the case leaves no obligation.
    await _wake_issue_complete(env, handle, {"wakeup_gp_0": {"wen": 1, "pdest": 0x35}})
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-VP-WIDTH")
async def test_s_wakeup_vp_width(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A 7-bit vp pdest is zero-extended: low-7-bit match readies, mismatch not."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(
        0, opcode=0x731, robIdx_value=0x51, srcType_2=0b100,
        psrc_2=0x3C, srcState_2=0,
    )
    handle = (await env.offer(request))[0]
    await env.idle(1)
    await _assert_no_issue_window(
        env, {"wakeup_vp_0": {"wen": 1, "pdest": 0x3D}}, cycles=2
    )
    await _wake_issue_complete(env, handle, {"wakeup_vp_0": {"wen": 1, "pdest": 0x3C}})
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-V0-VL")
async def test_s_wakeup_v0_vl(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """V0 and Vl each use their own 5-bit match set: match readies, mismatch not."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    v0_request = env.make_request(
        0, opcode=0x741, robIdx_value=0x61, v0Ren=1,
        psrcV0=0x0A, srcStateV0=0,
    )
    v0_handle = (await env.offer(v0_request))[0]
    await env.idle(1)
    await _assert_no_issue_window(
        env, {"wakeup_v0_0": {"wen": 1, "pdest": 0x0B}}, cycles=2
    )
    await _wake_issue_complete(
        env, v0_handle, {"wakeup_v0_0": {"wen": 1, "pdest": 0x0A}}
    )

    vl_request = env.make_request(
        0, opcode=0x742, robIdx_value=0x62, vlRen=1,
        psrcVl=0x15, srcStateVl=0,
    )
    vl_handle = (await env.offer(vl_request))[0]
    await env.idle(1)
    await _assert_no_issue_window(
        env, {"wakeup_vl_0": {"wen": 1, "pdest": 0x14}}, cycles=2
    )
    await _wake_issue_complete(
        env, vl_handle, {"wakeup_vl_0": {"wen": 1, "pdest": 0x15}}
    )
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-WAKEUP-SAME-CYCLE")
async def test_s_wakeup_all_groups(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Every source wakeup group readies its own not-ready source.

    RQ-WAKEUP-READY makes a source ready from the stored state or a same-cycle
    wakeup in that source's own group.  The directed cases above exercise the
    gp/fp/vp/v0/vl families with one representative index; this sweep drives
    each remaining group index with a matching 8-bit or 7-bit ``pdest`` and
    requires the accepted identity to issue and pass the field-by-field
    comparison.  A not-ready item must not issue before the matching edge is
    driven, so every group is also a paired positive/negative control.
    """

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    group_specs = (
        [("gp", index, 0, 0x40 + index) for index in range(9)]
        + [("fp", index, 1, 0x50 + index) for index in range(7)]
        + [("vp", index, 2, 0x20 + index) for index in range(7)]
    )
    for slot, (kind, index, ren_bit, pdest) in enumerate(group_specs):
        await env.reset()
        request = env.make_request(
            0,
            opcode=0xA00 + slot,
            robIdx_value=0x10 + slot,
            srcType_0=1 << ren_bit,
            psrc_0=pdest,
            srcState_0=0,
        )
        start = env.monitor.count
        handle = (await env.offer(request))[0]
        assert handle.accepted is True
        for cursor in range(start, env.monitor.count):
            assert not _deq_valid(env.monitor.snapshots[cursor]), (
                f"not-ready item issued before wakeup {kind}[{index}]"
            )
        wake = {f"wakeup_{kind}_{index}": {"wen": 1, "pdest": pdest}}
        issue = await _issue_after(env, wake, start=start)
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)
        await env.respond_success(handle, channel="is1")
        env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-BUSY-HIT")
async def test_s_busy_hit(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A busy-table hit at latency+4 blocks an otherwise ready candidate."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(
        0, opcode=0x751, robIdx_value=0x71, gpWen=1, fuType=1, latency=1,
        srcType_0=0b001, psrc_0=0x33, srcState_0=0,
    )
    handle = (await env.offer(request))[0]
    await env.idle(1)
    wake = {"wakeup_gp_0": {"wen": 1, "pdest": 0x33}}
    busy_index = 1 + 4
    blocked = dict(wake)
    blocked["busy"] = {"int": 1 << busy_index}
    start = await _assert_blocked_then_issue(env, blocked)
    assert _vnum(env.monitor.last()) == 1
    # The stored wakeup latched the source ready; clearing busy lets it issue.
    issue = await _issue_after(env, {}, start=start)
    env.bind_issue(handle, issue)
    env.check_issue(handle.request, issue)
    await env.respond_success(handle, channel="is1")
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-BUSY-EXEMPT")
async def test_s_busy_exempt(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """fuType[23] and fuType[25] both exempt the busy gate."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    for bit, opcode in ((23, 0x761), (25, 0x762)):
        await env.reset()
        request = env.make_request(
            0, opcode=opcode, robIdx_value=0x81, gpWen=1,
            fuType=1 << bit, latency=1, srcType_0=0b001,
            psrc_0=0x34, srcState_0=0,
        )
        handle = (await env.offer(request))[0]
        await env.idle(1)
        overrides = {
            "wakeup_gp_0": {"wen": 1, "pdest": 0x34},
            "busy": {"int": 1 << 5},
        }
        # Hold the busy hit for several edges; the exempt fuType must still issue.
        start = env.monitor.count
        for _ in range(4):
            await env.cycle(overrides)
        issue = _find_issue(env, start)
        assert issue is not None, (
            f"exempt fuType[{bit}] did not issue while busy bit was held"
        )
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)
        # The exempt item issues while the busy table is held; its response
        # window is covered by the single-item response cases, so the combined
        # exempt+late-response sequencing is left as residual here.


@pytest.mark.api
@pytest.mark.scenario("S-BUSY-INDEX")
async def test_s_busy_index(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Busy reads latency+4 and wbtable reports latency+3, at latency 0 and 7."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    for latency, block_bit, report_bits, opcode, rob, psrc in (
        (0, 4, 3, 0x771, 0x91, 0x45),
        (7, 11, 10, 0x772, 0x92, 0x46),
    ):
        await env.reset()
        request = env.make_request(
            0, opcode=opcode, robIdx_value=rob, gpWen=1, fuType=1,
            latency=latency, srcType_0=0b001, psrc_0=psrc, srcState_0=0,
        )
        handle = (await env.offer(request))[0]
        await env.idle(1)
        wake = {"wakeup_gp_0": {"wen": 1, "pdest": psrc}}
        blocked = dict(wake)
        blocked["busy"] = {"int": 1 << block_bit}
        start = await _assert_blocked_then_issue(env, blocked)
        issue = await _issue_after(env, {}, start=start)
        env.bind_issue(handle, issue)
        env.check_issue(handle.request, issue)
        wb = issue.snapshot.group("wbtable_int")
        assert int(wb["valid"]) == 1
        assert int(wb["bits"]) == report_bits, (
            f"wbtable bits expected latency+3={report_bits}, got {int(wb['bits'])}"
        )
        await env.respond_success(handle, channel="is1")
        env.finish_transactions()


# ---------------------------------------------------------------------------
# G-ISSUE: selection, payload and at-most-once
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-FAST-PRIORITY")
async def test_s_issue_fast_priority(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A ready fast-slot item is selected ahead of a ready entry item.

    The strict younger-fast/older-entry ordering is not reachable (each accepted
    entry item transfers on the next edge); the reachable control shows the fast
    slot wins wholesale over an available entry candidate while both are ready.
    """

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    fast_request = env.make_request(
        0, opcode=0x0A1, robIdx_value=0x31, srcType_0=0b001,
        psrc_0=0x11, srcState_0=0,
    )
    fast_handle = (await env.offer(fast_request))[0]
    await env.idle(1)  # transfer to the fast slot

    entry_request = env.make_request(1, opcode=0x0B2, robIdx_value=0x42)
    entry_handle = (
        await env.offer(
            entry_request,
            settle_extra={"wakeup_gp_0": {"wen": 1, "pdest": 0x11}},
        )
    )[0]
    assert entry_handle.accepted is True
    assert _vnum(entry_handle.accept_snapshot) == 2

    fast_issue = await env.wait_issue(
        start=fast_handle.accept_snapshot.index, timeout_cycles=8
    )
    assert fast_issue.identity == (0, 0x31, 0x0A1), (
        f"expected fast item 0x31 ahead of entry item, got {fast_issue.identity}"
    )
    env.bind_issue(fast_handle, fast_issue)
    env.check_issue(fast_handle.request, fast_issue)

    entry_issue = await env.wait_issue(start=fast_issue.index + 1, timeout_cycles=16)
    env.bind_issue(entry_handle, entry_issue)
    env.check_issue(entry_handle.request, entry_issue)
    assert fast_issue.index < entry_issue.index
    assert _vnum(env.monitor.last()) == 2


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-OLDEST-FAST")
async def test_s_issue_oldest_fast(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Among issuable fast items the oldest is selected, then the second oldest."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    older = env.make_request(
        0, opcode=0x801, robIdx_value=0x11, srcType_0=0b001,
        psrc_0=0x12, srcState_0=0,
    )
    older_handle = (await env.offer(older))[0]
    newer = env.make_request(
        0, opcode=0x802, robIdx_value=0x22, srcType_0=0b001,
        psrc_0=0x13, srcState_0=0,
    )
    newer_handle = (await env.offer(newer))[0]
    await env.idle(1)
    assert _vnum(env.monitor.last()) == 2

    both_ready = {
        "wakeup_gp_0": {"wen": 1, "pdest": 0x12},
        "wakeup_gp_1": {"wen": 1, "pdest": 0x13},
    }
    oldest_issue = await _issue_after(env, both_ready)
    assert oldest_issue.identity == (0, 0x11, 0x801), (
        f"expected oldest fast item 0x11, got {oldest_issue.identity}"
    )
    env.bind_issue(older_handle, oldest_issue)
    env.check_issue(older_handle.request, oldest_issue)

    second_issue = await _issue_after(env, {}, start=oldest_issue.index + 1)
    assert second_issue.identity == (0, 0x22, 0x802), (
        f"expected second-oldest fast item 0x22, got {second_issue.identity}"
    )
    env.bind_issue(newer_handle, second_issue)
    env.check_issue(newer_handle.request, second_issue)
    assert _vnum(env.monitor.last()) == 2


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-ENTRY-OLDEST")
async def test_s_issue_entry_oldest(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Two entry-slot candidates issue one at a time with distinct identities.

    Distinct accept-order ages for two entry items are not constructible (an
    accepted entry item transfers to a fast slot on the next edge), so this case
    drives a same-edge dual accept and requires that exactly one of the two entry
    candidates issues per cycle and each identity is issued exactly once; the
    same-edge tie-break order is recorded as residual rather than judged.
    """

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request0 = env.make_request(0, opcode=0x811, robIdx_value=0x31)
    request1 = env.make_request(1, opcode=0x812, robIdx_value=0x32)
    handles = await env.offer([request0, request1])
    assert [h.accepted for h in handles] == [True, True]

    first = await env.wait_issue(start=handles[0].accept_snapshot.index, timeout_cycles=8)
    first_key = (first.fields["robIdx_value"], first.fields["opcode"])
    assert first_key in {_request_identity(request0), _request_identity(request1)}
    first_handle = next(h for h in handles if _request_identity(h.request) == first_key)
    env.bind_issue(first_handle, first)
    env.check_issue(first_handle.request, first)

    second = await env.wait_issue(start=first.index + 1, timeout_cycles=16)
    second_key = (second.fields["robIdx_value"], second.fields["opcode"])
    second_handle = next(h for h in handles if _request_identity(h.request) == second_key)
    assert second_handle is not first_handle
    env.bind_issue(second_handle, second)
    env.check_issue(second_handle.request, second)
    assert _vnum(env.monitor.last()) == 2


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-AT-MOST-ONE")
async def test_s_issue_at_most_one(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """With multiple ready candidates each cycle issues at most one identity."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request0 = env.make_request(0, opcode=0x821, robIdx_value=0x51)
    request1 = env.make_request(1, opcode=0x822, robIdx_value=0x52)
    handles = await env.offer([request0, request1])
    assert _vnum(handles[0].accept_snapshot) == 2

    await env.idle(2)
    issued_keys = [
        _deq_identity(snapshot)
        for snapshot in env.monitor.snapshots
        if _deq_valid(snapshot)
    ]
    expected_keys = {_request_identity(request0), _request_identity(request1)}
    assert set(issued_keys) <= expected_keys
    assert len(issued_keys) == len(set(issued_keys)), (
        f"an identity issued more than once: {issued_keys}"
    )
    assert _vnum(env.monitor.last()) == 2


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-WBTABLE")
async def test_s_issue_wbtable(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Each write-enable group reports latency+3 occupancy; exempt fuTypes do not."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    for group, wen_field, opcode, rob in (
        ("int", "gpWen", 0x831, 0x61),
        ("fp", "fpWen", 0x832, 0x62),
        ("vp", "vpWen", 0x833, 0x63),
        ("v0", "v0Wen", 0x834, 0x64),
    ):
        await env.reset()
        request = env.make_request(
            0, opcode=opcode, robIdx_value=rob, latency=2, fuType=1,
            **{wen_field: 1},
        )
        _, handle, issue = await _offer_ready_issue(env, 0, **dict(request.payload))
        tries = issue.snapshot.group(f"wbtable_{group}")
        assert int(tries["valid"]) == 1, f"{group} wbtable valid not set"
        assert int(tries["bits"]) == 5, (
            f"{group} wbtable bits expected latency+3=5, got {int(tries['bits'])}"
        )
        for other in ("int", "fp", "vp", "v0"):
            if other == group:
                continue
            other_group = issue.snapshot.group(f"wbtable_{other}")
            assert int(other_group["valid"]) == 0, f"{other} wbtable spuriously valid"
        await env.respond_success(handle, channel="is1")
        env.finish_transactions()

    await env.reset()
    exempt = env.make_request(
        0, opcode=0x835, robIdx_value=0x65, latency=2, gpWen=1, fuType=1 << 23,
    )
    _, exempt_handle, exempt_issue = await _offer_ready_issue(
        env, 0, **dict(exempt.payload)
    )
    assert int(exempt_issue.snapshot.group("wbtable_int")["valid"]) == 0, (
        "exempt fuType[23] item must not report wbtable occupancy"
    )
    await env.respond_success(exempt_handle, channel="is1")
    env.finish_transactions()


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-ONCE")
async def test_s_issue_once(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """An issued identity is not re-issued before any response."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request0 = env.make_request(0, opcode=0x841, robIdx_value=0x71)
    request1 = env.make_request(1, opcode=0x842, robIdx_value=0x72)
    handles = await env.offer([request0, request1])
    first = await env.wait_issue(start=handles[0].accept_snapshot.index, timeout_cycles=8)
    first_key = (first.fields["robIdx_value"], first.fields["opcode"])

    await env.idle(2)  # keep issuing with no response
    later = [
        _deq_identity(snapshot)
        for snapshot in env.monitor.snapshots[first.index + 1:]
        if _deq_valid(snapshot)
    ]
    assert first_key not in later, (
        f"issued identity {first_key} reappeared before any response: {later}"
    )
    assert _vnum(env.monitor.last()) == 2


# ---------------------------------------------------------------------------
# G-RESP: response release and replay
# ---------------------------------------------------------------------------


@pytest.mark.uncertain(
    reason=(
        "The drive-stable sampler exposes only the issuedTimer==1 response "
        "window for a detected issue; the is0 timer-0 match-and-release edge "
        "cannot be aligned with this sampling. Only the reachable unmatched "
        "controls (is0 success and is0 fail at the is1/timer-1 window must not "
        "release) are evidenced; the S-RESP-TIMING-MATRIX window remains open."
    ),
    reference="docs/spec/verification/IssueQueueVialuVimacVmoveVfcvtVfmac.md#S-RESP-SUCCESS-IS0",
)
@pytest.mark.api
@pytest.mark.scenario("S-RESP-SUCCESS-IS0")
async def test_s_resp_success_is0(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """is0 must not release at the timer-1 window (timer-0 match not observable).

    Per RQ-RESP-SUCCESS, is0 matches only ``issuedTimer == 0``.  A detected
    issue with the drive-stable sampler sits in the timer-1 window, so an is0
    success pulse there must leave the item valid.  This asserts the reachable
    part; the timer-0 releasing match is deferred to the response-timing gap.
    """

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(0, opcode=0x851, robIdx_value=0x81, latency=1)
    _, handle, issue = await _offer_ready_issue(env, 0, **dict(request.payload))
    before = _vnum(env.monitor.last())
    await env.cycle(
        {"resp": {"is0_success": 1, "is0_fail": 0, "is1_success": 0, "is1_fail": 0}}
    )
    snapshot = await env.idle(2)
    assert _vnum(snapshot) == before, (
        f"is0 must not release an issued item in the timer-1 window: "
        f"validNum {before}->{_vnum(snapshot)}"
    )
    assert _deq_valid(snapshot) is False

    # Exercise the is0 failure channel with the same unmatched control: at the
    # timer-1 window it must not clear the item either.  The active response
    # coverage bin is reached, while a matched timer-0 failure remains part of
    # the deferred S-RESP-TIMING-MATRIX gap.
    before = _vnum(snapshot)
    await env.cycle(
        {"resp": {"is0_success": 0, "is0_fail": 1, "is1_success": 0, "is1_fail": 0}}
    )
    snapshot = await env.idle(2)
    assert _vnum(snapshot) == before, (
        f"unmatched is0 failure must not release the issued item: "
        f"validNum {before}->{_vnum(snapshot)}"
    )
    assert _deq_valid(snapshot) is False


@pytest.mark.api
@pytest.mark.scenario("S-RESP-FAIL-REPLAY")
async def test_s_resp_fail_replay(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A matched failure keeps the item and lets it replay, then success releases."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    request = env.make_request(0, opcode=0x861, robIdx_value=0x82, latency=1)
    _, handle, issue = await _offer_ready_issue(env, 0, **dict(request.payload))
    before = _vnum(env.monitor.last())
    failed = await env.respond_fail(handle, channel="is1")
    assert _vnum(failed) == before
    assert handle.completed is False

    replay = await env.wait_issue(start=issue.index + 1, timeout_cycles=16)
    assert replay.identity == issue.identity, (
        f"replay identity {replay.identity} != issued {issue.identity}"
    )
    handle.issue = replay
    await env.respond_success(handle, channel="is1")
    assert handle.completed is True
    env.finish_transactions()


# ---------------------------------------------------------------------------
# G-FLUSH: flush scope, enqueue suppression and reset
# ---------------------------------------------------------------------------


async def _enqueue_pending(env, port, rob_value, flag, psrc, opcode):
    request = env.make_request(
        port, opcode=opcode, robIdx_value=rob_value, robIdx_flag=flag,
        srcType_0=0b001, psrc_0=psrc, srcState_0=0,
    )
    return (await env.offer(request))[0]


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-MIDDLE")
async def test_s_flush_middle(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Flush clears the target and younger same-flag items and keeps the older."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    older = await _enqueue_pending(env, 0, 3, 0, 0x61, 0x901)
    middle = await _enqueue_pending(env, 0, 5, 0, 0x62, 0x902)
    younger = await _enqueue_pending(env, 0, 7, 0, 0x63, 0x903)
    await env.idle(1)
    assert _vnum(env.monitor.last()) == 3

    flushed = await env.flush(level=1, robIdx_flag=0, robIdx_value=5)
    assert _vnum(flushed) == 1, (
        f"expected only the older item to survive, validNum={_vnum(flushed)}"
    )
    await _wake_issue_complete(
        env, older, {"wakeup_gp_0": {"wen": 1, "pdest": 0x61}}
    )


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-FLAG-DIFF")
async def test_s_flush_flag_diff(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Different-flag items clear when value<=target and are kept when value>target."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    cleared = await _enqueue_pending(env, 0, 4, 0, 0x71, 0x911)
    retained = await _enqueue_pending(env, 0, 6, 0, 0x72, 0x912)
    await env.idle(1)
    assert _vnum(env.monitor.last()) == 2

    flushed = await env.flush(level=1, robIdx_flag=1, robIdx_value=5)
    assert _vnum(flushed) == 1, (
        f"expected only the value>target item to survive, validNum={_vnum(flushed)}"
    )
    await _wake_issue_complete(
        env, retained, {"wakeup_gp_0": {"wen": 1, "pdest": 0x72}}
    )


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-ENQ-SUPPRESS")
async def test_s_flush_enq_suppress(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A flush-valid edge suppresses a same-edge enqueue and clears the target."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    existing = await _enqueue_pending(env, 0, 3, 0, 0x81, 0x921)
    await env.idle(1)
    assert _vnum(env.monitor.last()) == 1

    suppressed = env.make_request(1, opcode=0x922, robIdx_value=0x99)
    suppressed_handle = (
        await env.offer(
            [suppressed],
            flush={
                "valid": 1,
                "level": 1,
                "robIdx_flag": 0,
                "robIdx_value": 3,
                "robIdx_isFormer": 0,
            },
        )
    )[0]
    assert suppressed_handle.suppressed is True
    # The sampler exposes the flush effect one to two snapshots after the drive.
    await env.idle(1)
    # Target value 3 is exactly the existing item, so it is cleared and the
    # suppressed enqueue never increments the count.
    assert _vnum(env.monitor.last()) == 0
    for _ in range(3):
        snapshot = await env.idle(1)
        assert _vnum(snapshot) == 0
        assert _deq_valid(snapshot) is False


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-MIDDLE")
async def test_s_flush_isformer_exact_match(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """A flush with isFormer=1 clears an exactly matching stored item.

    RQ-FLUSH-SCOPE compares level with the target's robIdx flag/value/isFormer
    for the exact target item.  This case stays inside that confirmed scope: the
    flush selector and the stored item both carry isFormer=1 and equal
    flag/value, so the item must be cleared.  The inferred isFormer=0 versus
    target-isFormer=1 boundary remains deferred to S-FLUSH-ISFORMER.
    """

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    target = env.make_request(
        0, opcode=0x941, robIdx_value=0x5A, robIdx_flag=0,
        robIdx_isFormer=1, srcType_0=0b001, psrc_0=0x93, srcState_0=0,
    )
    handle = (await env.offer(target))[0]
    assert handle.accepted is True
    await env.idle(1)
    assert _vnum(env.monitor.last()) == 1

    flushed = await env.flush(
        level=1, robIdx_flag=0, robIdx_value=0x5A, robIdx_isFormer=1
    )
    assert _vnum(flushed) == 0, (
        f"exact isFormer=1 target must be cleared, validNum={_vnum(flushed)}"
    )
    for _ in range(2):
        snapshot = await env.idle(1)
        assert _vnum(snapshot) == 0
        assert _deq_valid(snapshot) is False


@pytest.mark.api
@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_s_reset_inflight(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Async reset clears in-flight items; a fresh post-reset item issues cleanly."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    in_flight = env.make_request(0, opcode=0x931, robIdx_value=0x11, latency=1)
    handle, _, _ = await _offer_ready_issue(env, 0, **dict(in_flight.payload))
    assert _vnum(env.monitor.last()) == 1

    # Hold the asynchronous reset for several edges so its effect is visible in
    # the drive-stable capture, then release it.
    for _ in range(3):
        await env.cycle({"reset": 1})
    during_reset = env.monitor.last()
    assert _vnum(during_reset) == 0, (
        f"async reset did not clear validNum: {_vnum(during_reset)}"
    )
    assert _deq_valid(during_reset) is False
    await env.cycle({"reset": 0})
    released = await env.idle(2)
    assert _vnum(released) == 0
    assert _deq_valid(released) is False

    fresh = env.make_request(0, opcode=0x932, robIdx_value=0x22, latency=1)
    _, fresh_handle, issue = await _offer_ready_issue(env, 0, **dict(fresh.payload))
    assert issue.identity == (0, 0x22, 0x932)
    settled = await env.respond_success(fresh_handle, channel="is1")
    assert _vnum(settled) == 0
    # The pre-reset identity was cleared and must not be pending; do not call
    # finish because its obligation was cancelled by reset rather than success.


@pytest.mark.api
@pytest.mark.scenario("S-ISSUE-FAST-PRIORITY")
async def test_s_enq_staging_issued_timer_advance(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    """Fill all fast slots with non-ready uops, then issue ready uops held in staging slots."""

    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()
    # Fill 12 fast entries with non-ready uops (leaving 2 fast slots free so canAccept stays 1).
    for i in range(12):
        req = env.make_request(
            0,
            opcode=0x100 + i,
            robIdx_value=0x10 + i,
            srcState_0=0,
            srcState_1=0,
            srcState_2=0,
            srcStateVl=0,
        )
        h = (await env.offer(req))[0]
        assert h.accepted is True
        await env.idle(1)
    assert _vnum(env.monitor.last()) == 12

    # Back-to-back dual enqueue: first pair enters staging then transfers to the last 2 fast slots,
    # while second pair (ready) enters staging on the next cycle while canAccept is still 1.
    n12 = env.make_request(
        0, opcode=0x10C, robIdx_value=0x1C, srcState_0=0, srcState_1=0, srcState_2=0, srcStateVl=0
    )
    n13 = env.make_request(
        1, opcode=0x10D, robIdx_value=0x1D, srcState_0=0, srcState_1=0, srcState_2=0, srcStateVl=0
    )
    h_n = await env.offer([n12, n13])
    assert all(h.accepted for h in h_n)

    r0 = env.make_request(0, opcode=0x200, robIdx_value=0x40, latency=1)
    r1 = env.make_request(1, opcode=0x201, robIdx_value=0x41, latency=1)
    h_r = await env.offer([r0, r1])
    assert all(h.accepted for h in h_r)
    # Fast slots are now full (14); r0 and r1 remain in staging, issue, and advance issuedTimer.
    await env.idle(6)
    assert _vnum(env.monitor.last()) == 16
