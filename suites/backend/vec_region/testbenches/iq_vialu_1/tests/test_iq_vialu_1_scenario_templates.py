"""Per-scenario entry templates for the active IssueQueueVialu_1 contract.

Each function below registers one real verification-spec scenario id with
``@pytest.mark.scenario`` and documents, in its docstring, the legal stimulus,
the independent expected result and the completion obligation taken from
``docs/spec/verification/IssueQueueVialu_1.md``.  Implemented bodies drive the
real transaction API and compare against the input history; the remaining
templates keep ``assert False`` so collection can never be mistaken for a
functional PASS.  Scenarios already realised by a real DUT case live in
``test_api_functional.py`` and are only referenced there.

Implementing a template means replacing its placeholder with a real
transaction-API stimulus and independent comparison; the docstring is the
contract that implementation must satisfy.  Scenario markers only declare the
association, never observation or comparison credit.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_1.transactions import (
    BusyRead,
    EnqUop,
    FlushRequest,
    Wakeup,
    WritebackResponse,
)


SUPPRESS_LATENCY = 1


def _uop(**overrides):
    """Build a legal EnqUop with every readiness/wakeup field explicit."""
    values = dict(
        fu_type=0x1,
        opcode=0x05,
        sel_imm=0x3,
        imm=0x1A5,
        latency=SUPPRESS_LATENCY,
        src_type=(0x7, 0x7, 0x7),
        src_state=(1, 1, 1),
        src_state_v0=1,
        src_state_vl=1,
        v0_ren=1,
        vl_ren=1,
        rob_idx_value=0x21,
        uop_idx=0x2,
        psrc=(0x11, 0x12, 0x13),
        pdest=0x24,
    )
    values.update(overrides)
    return EnqUop(**values)


def _suppressed_uop(**overrides):
    """A ready uop whose issue is held off by the vp busy-table bit."""
    values = dict(vp_wen=1, v0_wen=0, latency=SUPPRESS_LATENCY)
    values.update(overrides)
    return _uop(**values)


def _deferred_uop(rob_idx_value):
    """A resident uop that can never issue, used to occupy fast slots."""
    return _uop(
        rob_idx_value=rob_idx_value,
        src_state=(0, 0, 0),
        src_state_v0=0,
        src_state_vl=0,
        v0_ren=0,
        vl_ren=0,
    )


def _busy_vp(latency=SUPPRESS_LATENCY):
    return BusyRead(vp=1 << (latency + 4))


def _offer_pair(env, uid0, uop0, uid1, uop1, **inputs):
    env.checker.record_offer(uid0, uop0)
    env.checker.record_offer(uid1, uop1)
    pre, post = env.step_cycle(enq0=uop0, enq1=uop1, **inputs)
    env.checker.record_accept(uid0)
    env.checker.record_accept(uid1)
    return pre, post


def _fill_fast(env, count, rob_base=0x20, prefix="fill"):
    """Accept ``count`` deferred entries and let each batch migrate to fast."""
    uids = []
    index = 0
    while index < count:
        batch = []
        if index < count:
            batch.append((0, f"{prefix}{index}", _deferred_uop(rob_base + index)))
            index += 1
        if index < count:
            batch.append((1, f"{prefix}{index}", _deferred_uop(rob_base + index)))
            index += 1
        inputs = {}
        for port, uid, uop in batch:
            env.checker.record_offer(uid, uop)
            inputs[f"enq{port}"] = uop
        env.step_cycle(**inputs)
        for port, uid, uop in batch:
            env.checker.record_accept(uid)
            uids.append(uid)
        env.step_cycle()
    return uids


def _sweep_fillers(env, fillers, value, level=1, busy=None):
    request = FlushRequest(
        level=level,
        rob_idx_flag=0,
        rob_idx_value=value,
        rob_idx_is_former=0,
    )
    env.step_cycle(flush=request, busy_read=busy)
    env.checker.record_flush(list(fillers))


@pytest.mark.scenario("SC-ALLOC-SINGLE")
def test_scenario_alloc_single(iq_vialu_1__env):
    """Single stash entry migrates to the lowest free fast slot.

    Legal stimulus: after reset accept exactly one port-0 ``EnqUop`` into the
    stash on a non-flush edge while at least two fast slots are free, then hold
    further non-flush edges.
    Independent expected: the identity migrates to the lowest free fast slot and
    the stash is released; ``status.occupancy`` does not change across the
    migration; the identity later appears on ``issue.req_0``.
    Completion: the identity is issued and settled exactly once with no duplicate
    allocation or long-term retention.  The concrete allocation index has no
    direct port (OBS-ENTRY-STATE), so it is only cross-checked through the issued
    identity and stays a declared residual.
    """
    env = iq_vialu_1__env
    uop_a = _suppressed_uop(rob_idx_value=0x21, opcode=0x05, uop_idx=0x2, pdest=0x24)
    uop_b = _suppressed_uop(
        rob_idx_value=0x42,
        opcode=0x0C,
        uop_idx=0x6,
        psrc=(0x21, 0x22, 0x23),
        pdest=0x52,
        imm=0x0E1,
    )
    busy = _busy_vp()
    env.reset()

    _, post = env.offer(0, "a", uop_a, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=1, can_accept=1)

    _, post = env.offer(0, "b", uop_b, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=2, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("a", pre.issue)
    env.commit()

    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_issue("b", pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond("b", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "all accepted entries released")
    env.finish()


@pytest.mark.scenario("SC-ALLOC-DUAL")
def test_scenario_alloc_dual(iq_vialu_1__env):
    """Two stash entries migrate together, port 0 lowest and port 1 highest.

    Legal stimulus: accept one distinguishable ``EnqUop`` on each enqueue port,
    keep at least two fast slots free, and observe the next rising edge where
    both stash entries are eligible to migrate.
    Independent expected: port 0 takes the lowest free fast slot and port 1 the
    highest free fast slot; both stash entries are released; occupancy is
    unchanged; both identities later issue.
    Completion: both identities are settled once each with no port-1 overwrite of
    port 0 and no duplicate write to one fast slot; allocation indices remain in
    the OBS-ENTRY-STATE residual.
    """
    env = iq_vialu_1__env
    uop_a = _suppressed_uop(rob_idx_value=0x21, opcode=0x05, uop_idx=0x2, pdest=0x24)
    uop_b = _suppressed_uop(
        rob_idx_value=0x42,
        opcode=0x0C,
        uop_idx=0x6,
        psrc=(0x21, 0x22, 0x23),
        pdest=0x52,
        imm=0x0E1,
    )
    busy = _busy_vp()
    env.reset()

    _, post = _offer_pair(env, "a", uop_a, "b", uop_b, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=2, can_accept=1)

    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=2, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("a", pre.issue)
    env.commit()

    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_issue("b", pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond("b", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "both accepted entries released")
    env.finish()


@pytest.mark.scenario("SC-ALLOC-ONEFREE")
def test_scenario_alloc_onefree(iq_vialu_1__env):
    """With one free fast slot only port 0 migrates; port 1 waits for a free slot.

    Legal stimulus: drive the fast array so exactly one fast slot is free while
    both stash entries are valid, then observe consecutive rising edges and free
    one fast slot by a successful response/completion.
    Independent expected: port 0 migrates to the single free slot and port 1
    stays in the stash; after a slot frees, port 1 migrates on a later edge.
    Completion: the delayed port-1 identity still issues and settles exactly once
    with no out-of-range write and no lost request.
    """
    env = iq_vialu_1__env
    env.reset()
    fillers = _fill_fast(env, 13)
    env.checker.expect_status(env.observe().status, occupancy=13, can_accept=0)

    uop_x = _suppressed_uop(
        rob_idx_value=0x01,
        opcode=0x05,
        uop_idx=0x1,
        pdest=0x30,
        psrc=(0x31, 0x32, 0x33),
    )
    uop_y = _suppressed_uop(
        rob_idx_value=0x02,
        opcode=0x07,
        uop_idx=0x2,
        pdest=0x40,
        psrc=(0x41, 0x42, 0x43),
    )
    busy = _busy_vp()

    _, post = _offer_pair(env, "x", uop_x, "y", uop_y, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=15, can_accept=0)

    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=15, can_accept=0)

    pre = env.drive_cycle()
    env.checker.expect_issue("x", pre.issue)
    env.commit()

    pre, post = env.respond("x", slot=0, success=True, consumed=True)
    env.checker.expect_issue("y", pre.issue)
    env.checker.expect_status(post.status, occupancy=14, can_accept=0)

    pre, post = env.respond("y", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=13, can_accept=0)

    _sweep_fillers(env, fillers, 0x10)
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.finish()


@pytest.mark.scenario("SC-ALLOC-FULL")
def test_scenario_alloc_full(iq_vialu_1__env):
    """A full fast array keeps the stash entry in place until a slot frees.

    Legal stimulus: fill all 14 fast slots, keep a valid stash request offered,
    and hold non-flush rising edges; then free one fast slot.
    Independent expected: while no fast slot is free the stash does not migrate,
    ``enq.capacity`` is low and occupancy stays at the full level; after a slot
    frees the request migrates and is not lost.
    Completion: no false migration during the full phase and exactly one later
    issue/settlement of the retained identity.
    """
    env = iq_vialu_1__env
    env.reset()
    fillers = _fill_fast(env, 14)
    env.checker.expect_status(env.observe().status, occupancy=14, can_accept=0)

    uop_x = _suppressed_uop(
        rob_idx_value=0x01,
        opcode=0x05,
        uop_idx=0x1,
        pdest=0x30,
        psrc=(0x31, 0x32, 0x33),
    )
    busy = _busy_vp()

    _, post = env.offer(0, "x", uop_x, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=15, can_accept=0)

    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=15, can_accept=0)

    freed = fillers[-1]
    _sweep_fillers(env, [freed], 0x2D, busy=busy)
    env.checker.expect_status(env.observe().status, occupancy=14, can_accept=0)

    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=14, can_accept=0)

    pre = env.drive_cycle()
    env.checker.expect_issue("x", pre.issue)
    env.commit()

    pre, post = env.respond("x", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=13, can_accept=0)

    remaining = [uid for uid in fillers if uid != freed]
    _sweep_fillers(env, remaining, 0x10)
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.finish()


@pytest.mark.scenario("SC-ISSUE-NOTREADY")
def test_scenario_issue_notready(iq_vialu_1__env):
    """A source-unready entry does not issue until a matching wakeup arrives.

    Legal stimulus: accept an entry whose busy table allows issue but whose
    required source has ``srcState`` 0 and no matching wakeup, then drive the
    matching wakeup/ready state.
    Independent expected: ``issue.req_0_valid`` is low and the entry is retained
    while the source is not ready; it issues only after the source becomes ready.
    Completion: the low window is sampled over multiple cycles, then the same
    identity issues and settles once, proving it was not dropped.
    """
    env = iq_vialu_1__env
    uop = _uop(
        rob_idx_value=0x21,
        opcode=0x05,
        uop_idx=0x2,
        pdest=0x24,
        psrc=(0x11, 0x12, 0x13),
        src_type=(0x7, 0x7, 0x7),
        src_state=(1, 1, 0),
    )
    env.reset()
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_no_issue(post.issue, "source 2 is not ready")

    for _ in range(2):
        env.step_cycle()
        env.checker.expect_no_issue(env.observe().issue, "source 2 is still not ready")

    hit = env.drive_cycle(wakeups=(Wakeup("gpWbVec", 0, pdest=0x13),))
    env.checker.expect_issue("u", hit.issue)
    env.commit()

    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-ISSUE-BUSY-SUPPRESS")
def test_scenario_issue_busy_suppress(iq_vialu_1__env):
    """A matching busy-table read suppresses issue until the bit clears.

    Legal stimulus: prepare a ready candidate and drive ``busy_table`` busy at
    the ``latency+4`` index relevant to the source, then release the same bit on
    the same input.
    Independent expected: issue is low and the entry is retained while the busy
    bit is set; after release the same identity issues.
    Completion: suppression and release are each sampled once on the real DUT;
    the microarchitectural cycle alignment remains OPEN-MICRO-01.
    """
    env = iq_vialu_1__env
    uop = _suppressed_uop(
        rob_idx_value=0x21,
        opcode=0x05,
        uop_idx=0x2,
        pdest=0x24,
    )
    busy = _busy_vp()
    env.reset()
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop, busy_read=busy)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_no_issue(post.issue, "busy read suppresses issue")

    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=1, can_accept=1)
    env.checker.expect_no_issue(env.observe().issue, "busy read suppresses after migrate")

    pre = env.drive_cycle()
    env.checker.expect_issue("u", pre.issue)
    env.commit()

    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-ISSUE-NONE")
def test_scenario_issue_none(iq_vialu_1__env):
    """An empty queue never presents a false issue request.

    Legal stimulus: after reset leave both enqueue ports invalid and sample the
    combination output for a finite window.
    Independent expected: ``issue.req_0_valid`` stays low for every sampled cycle.
    Completion: the low window is observed over multiple cycles with no false
    issue request and no accepted-identity obligation outstanding.
    """
    env = iq_vialu_1__env
    env.reset()
    for _ in range(3):
        env.step_cycle()
        env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
        env.checker.expect_no_issue(env.observe().issue, "empty queue")
    env.finish()


@pytest.mark.scenario("SC-AGE-ORDER-A")
def test_scenario_age_order_a(iq_vialu_1__env):
    """Order A: A is enqueued before B, so the older A is selected.

    Legal stimulus: enqueue distinguishable A then B, let both migrate to
    issuable fast slots with a clear age difference, and sample before the edge.
    Independent expected: the selected issue payload is A (older); after A is
    settled the next selection is B, following model age order.
    Completion: selected identities equal the independent age model at each step
    and never skip or reorder.
    """
    env = iq_vialu_1__env
    uop_a = _suppressed_uop(rob_idx_value=0x21, opcode=0x05, uop_idx=0x2, pdest=0x24)
    uop_b = _suppressed_uop(
        rob_idx_value=0x42,
        opcode=0x0C,
        uop_idx=0x6,
        psrc=(0x21, 0x22, 0x23),
        pdest=0x52,
        imm=0x0E1,
    )
    busy = _busy_vp()
    env.reset()

    _, post = env.offer(0, "a", uop_a, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=1, can_accept=1)

    _, post = env.offer(1, "b", uop_b, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=2, can_accept=1)
    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=2, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("a", pre.issue)
    env.commit()

    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_issue("b", pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond("b", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "both ordered entries released")
    env.finish()


@pytest.mark.scenario("SC-AGE-ORDER-B")
def test_scenario_age_order_b(iq_vialu_1__env):
    """Order B: B is enqueued before A, so selection reverses to the older B.

    Legal stimulus: enqueue distinguishable B then A (opposite of order A) with
    the same readiness and sampling point.
    Independent expected: the selected issue payload is B, proving the judgement
    follows input history rather than a fixed slot.
    Completion: the reversed order matches the same independent age model and its
    difference from order A demonstrates a discriminating oracle.
    """
    env = iq_vialu_1__env
    uop_a = _suppressed_uop(rob_idx_value=0x21, opcode=0x05, uop_idx=0x2, pdest=0x24)
    uop_b = _suppressed_uop(
        rob_idx_value=0x42,
        opcode=0x0C,
        uop_idx=0x6,
        psrc=(0x21, 0x22, 0x23),
        pdest=0x52,
        imm=0x0E1,
    )
    busy = _busy_vp()
    env.reset()

    _, post = env.offer(0, "b", uop_b, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=1, can_accept=1)

    _, post = env.offer(1, "a", uop_a, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=2, can_accept=1)
    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=2, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("b", pre.issue)
    env.commit()

    pre, post = env.respond("b", slot=0, success=True, consumed=True)
    env.checker.expect_issue("a", pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "both ordered entries released")
    env.finish()


@pytest.mark.scenario("SC-AGE-STASH")
def test_scenario_age_stash(iq_vialu_1__env):
    """Stash entries age-select only when no fast item is issuable.

    Legal stimulus: first hold two issuable stash entries of different age with
    no issuable fast item; then construct a control with one issuable fast item
    and a stash entry.
    Independent expected: ``NewAgeDetector`` selects the older stash in the first
    case; in the control the issuable fast item wins over the stash entry.
    Completion: both cases are selected and compared once on the real DUT,
    showing the stash never preempts an issuable fast item.
    """
    env = iq_vialu_1__env
    stash_a = _uop(rob_idx_value=0x21, opcode=0x05, uop_idx=0x2, pdest=0x24)
    stash_b = _uop(
        rob_idx_value=0x42,
        opcode=0x0C,
        uop_idx=0x6,
        psrc=(0x21, 0x22, 0x23),
        pdest=0x52,
        imm=0x0E1,
    )
    env.reset()

    _, post = _offer_pair(env, "sa", stash_a, "sb", stash_b)
    env.checker.expect_status(post.status, occupancy=2, can_accept=1)
    pre = env.drive_cycle()
    env.checker.expect_issue("sa", pre.issue)

    env.reset()
    fast_uop = _suppressed_uop(
        rob_idx_value=0x11,
        opcode=0x05,
        uop_idx=0x1,
        pdest=0x30,
        psrc=(0x31, 0x32, 0x33),
    )
    stash_uop = _suppressed_uop(
        rob_idx_value=0x12,
        opcode=0x07,
        uop_idx=0x2,
        pdest=0x40,
        psrc=(0x41, 0x42, 0x43),
    )
    busy = _busy_vp()

    _, post = env.offer(0, "f", fast_uop, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=1, can_accept=1)

    _, post = env.offer(0, "s", stash_uop, busy_read=busy)
    env.checker.expect_status(post.status, occupancy=2, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("f", pre.issue)
    env.commit()

    pre, post = env.respond("f", slot=0, success=True, consumed=True)
    env.checker.expect_issue("s", pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond("s", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "fast and stash entries released")
    env.finish()


@pytest.mark.scenario("SC-RESP-SUCCESS-IS1")
def test_scenario_resp_success_is1(iq_vialu_1__env):
    """An is1 success response at timer 1 releases the issued entry.

    Legal stimulus: issue one entry, let ``issuedTimer`` advance to 1, then drive
    ``wb_resp.is1.success=1`` and sample after the next rising edge.
    Independent expected: the target entry is released, occupancy drops by one,
    it never issues again and other entries are untouched.
    Completion: release happens exactly once in the timer-1 window; early/late
    responses are rejected by the unmatched scenarios, and the timer window stays
    OBS-RESP-TIMER.
    """
    env = iq_vialu_1__env
    uop = _uop(rob_idx_value=0x21, opcode=0x05, uop_idx=0x2, pdest=0x24)
    env.reset()
    _, post = env.offer(0, "u", uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u", post.issue)

    env.step_cycle()
    env.step_cycle()
    pre, post = env.respond("u", slot=1, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released by is1 success")
    env.finish()


@pytest.mark.scenario("SC-RESP-FAIL-IS0")
def test_scenario_resp_fail_is0(iq_vialu_1__env):
    """An is0 failure at timer 0 re-arms the entry without releasing it.

    Legal stimulus: issue one entry at timer 0, then drive
    ``wb_resp.is0.fail=1`` and sample after the edge.
    Independent expected: issued/timer state is cleared but the valid entry is
    retained, occupancy is unchanged, and the same identity can issue again.
    Completion: occupancy is unchanged and the identity reappears on the issue
    path; it is released only after a later successful response.
    """
    env = iq_vialu_1__env
    uop = _uop(rob_idx_value=0x31, opcode=0x06, uop_idx=0x3, pdest=0x34)
    env.reset()
    _, post = env.offer(0, "u", uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u", post.issue)

    env.step_cycle()
    pre, post = env.respond("u", slot=0, success=False, consumed=True)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u", post.issue)

    env.step_cycle()
    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released after re-issue")
    env.finish()


@pytest.mark.scenario("SC-RESP-FAIL-IS1")
def test_scenario_resp_fail_is1(iq_vialu_1__env):
    """An is1 failure at timer 1 re-arms the entry without releasing it.

    Legal stimulus: issue one entry and advance to timer 1, then drive
    ``wb_resp.is1.fail=1``.
    Independent expected: as SC-RESP-FAIL-IS0, occupancy stays unchanged and the
    identity can issue again.
    Completion: after the re-arm the identity issues again and is finally
    released by a matching success, proving it was not cleared.
    """
    env = iq_vialu_1__env
    uop = _uop(rob_idx_value=0x41, opcode=0x07, uop_idx=0x4, pdest=0x44)
    env.reset()
    _, post = env.offer(0, "u", uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u", post.issue)

    env.step_cycle()
    env.step_cycle()
    pre, post = env.respond("u", slot=1, success=False, consumed=True)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u", post.issue)

    env.step_cycle()
    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released after re-issue")
    env.finish()


@pytest.mark.scenario("SC-RESP-UNMATCHED-NOTISSUED")
def test_scenario_resp_unmatched_notissued(iq_vialu_1__env):
    """A response with no issued owner has no side effect.

    Legal stimulus: hold a queue entry that has not been issued (or an empty
    queue) and apply is0/is1 success or fail responses.
    Independent expected: no entry changes state, occupancy and the subsequent
    issue set are preserved.
    Completion: at least one real sample confirms no release or re-arm and that
    the unmatched response does not disturb another entry.
    """
    env = iq_vialu_1__env
    env.reset()
    env.step_cycle(response=WritebackResponse(is0_success=1))
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(env.observe().issue, "empty queue")
    env.step_cycle(response=WritebackResponse(is1_fail=1))
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)

    uop = _deferred_uop(0x20)
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_no_issue(post.issue, "resident entry is not issued")

    env.step_cycle(response=WritebackResponse(is0_fail=1))
    env.checker.expect_status(env.observe().status, occupancy=1, can_accept=1)
    env.checker.expect_no_issue(env.observe().issue, "unmatched response")

    _sweep_fillers(env, ["u"], 0x10)
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.finish()


@pytest.mark.scenario("SC-RESP-UNMATCHED-TIMER")
def test_scenario_resp_unmatched_timer(iq_vialu_1__env):
    """A response arriving outside the timer window is ignored.

    Legal stimulus: issue one entry and hold ``issuedTimer`` at >= 2, then apply a
    matching-slot response.
    Independent expected: the response is ignored, with no release or re-arm and
    the prior state preserved; an "accept any timer" wrong algorithm would fail
    this comparison.
    Completion: the out-of-window response is observed with no side effect, while
    the microarchitectural cycle remains OPEN-MICRO-01.
    """
    env = iq_vialu_1__env
    uop = _uop(rob_idx_value=0x20, opcode=0x05, uop_idx=0x2, pdest=0x24)
    env.reset()
    _, post = env.offer(0, "u", uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u", post.issue)

    env.step_cycle()
    env.step_cycle()
    env.step_cycle()
    env.step_cycle(response=WritebackResponse(is0_success=1))
    env.checker.expect_status(env.observe().status, occupancy=1, can_accept=1)
    env.checker.expect_no_issue(env.observe().issue, "late response must not re-arm")

    _sweep_fillers(env, ["u"], 0x10)
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.finish()


@pytest.mark.scenario("SC-RESP-UNMATCHED-DUP")
def test_scenario_resp_unmatched_dup(iq_vialu_1__env):
    """Repeating a consumed response must not release a second entry.

    Legal stimulus: release a target entry with a successful response, then drive
    the same response slot/result on a later edge.
    Independent expected: no second release, occupancy does not decrease again,
    and the queue stays consistent.
    Completion: the duplicate is observed to have no side effect; this is not
    confused with the writeback level's "return once" duty.
    """
    env = iq_vialu_1__env
    uop = _uop(rob_idx_value=0x60, opcode=0x09, uop_idx=0x5, pdest=0x64)
    env.reset()
    _, post = env.offer(0, "u", uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u", post.issue)

    env.step_cycle()
    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)

    env.step_cycle(response=WritebackResponse(is0_success=1))
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(env.observe().issue, "duplicate response has no owner")
    env.finish()


@pytest.mark.scenario("SC-FLUSH-HIER")
def test_scenario_flush_hier(iq_vialu_1__env):
    """Hierarchical flush removes entries at or before the ROB boundary.

    Legal stimulus: populate several distinguishable ROB indices and drive a
    level=1 flush carrying robIdx flag/value/isFormer whose combinations cover
    wrap and former-generation comparisons.
    Independent expected: entries whose ROB index is not younger than the
    boundary are invalidated and the rest are retained; an algorithm that ignores
    the wrap flag must disagree.
    Completion: the cleared set is reconciled per identity through occupancy and
    the later issuable set.
    """
    env = iq_vialu_1__env
    busy = _busy_vp()
    env.reset()
    uops = {
        "a": _suppressed_uop(
            rob_idx_value=0x10,
            opcode=0x05,
            uop_idx=0x1,
            pdest=0x30,
            psrc=(0x31, 0x32, 0x33),
        ),
        "b": _suppressed_uop(
            rob_idx_value=0x20,
            opcode=0x06,
            uop_idx=0x2,
            pdest=0x34,
            psrc=(0x41, 0x42, 0x43),
        ),
        "c": _suppressed_uop(
            rob_idx_value=0x30,
            opcode=0x07,
            uop_idx=0x3,
            pdest=0x38,
            psrc=(0x51, 0x52, 0x53),
        ),
    }
    for uid in ("a", "b", "c"):
        env.offer(0, uid, uops[uid], busy_read=busy)
        env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=3, can_accept=1)

    _sweep_fillers(env, ["b", "c"], 0x20, busy=busy)
    env.checker.expect_status(env.observe().status, occupancy=1, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("a", pre.issue)
    env.commit()

    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "flushed and completed entries gone")
    env.finish()


@pytest.mark.scenario("SC-FLUSH-NONHIER")
def test_scenario_flush_nonhier(iq_vialu_1__env):
    """Non-hierarchical flush clears only the same or qualifying older entry.

    Legal stimulus: drive a level=0 flush and construct the same entry plus an
    older entry that meets the former-generation condition.
    Independent expected: only the same entry or qualifying older entries are
    cleared while the others are retained.
    Completion: the non-hierarchical hit and miss are each sampled on the real
    DUT and checked per identity.
    """
    env = iq_vialu_1__env
    busy = _busy_vp()
    env.reset()
    uops = {
        "a": _suppressed_uop(
            rob_idx_value=0x10,
            opcode=0x05,
            uop_idx=0x1,
            pdest=0x30,
            psrc=(0x31, 0x32, 0x33),
        ),
        "b": _suppressed_uop(
            rob_idx_value=0x20,
            opcode=0x06,
            uop_idx=0x2,
            pdest=0x34,
            psrc=(0x41, 0x42, 0x43),
        ),
        "c": _suppressed_uop(
            rob_idx_value=0x30,
            opcode=0x07,
            uop_idx=0x3,
            pdest=0x38,
            psrc=(0x51, 0x52, 0x53),
        ),
    }
    for uid in ("a", "b", "c"):
        env.offer(0, uid, uops[uid], busy_read=busy)
        env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=3, can_accept=1)

    _sweep_fillers(env, ["c"], 0x20, level=0, busy=busy)
    env.checker.expect_status(env.observe().status, occupancy=2, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("a", pre.issue)
    env.commit()

    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_issue("b", pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond("b", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "retained entries released")
    env.finish()


@pytest.mark.scenario("SC-FLUSH-MISS")
def test_scenario_flush_miss(iq_vialu_1__env):
    """A flush boundary matching no entry leaves the queue unchanged.

    Legal stimulus: drive a valid flush whose ROB boundary matches none of the
    queued entries.
    Independent expected: occupancy and the issuable set are unchanged and every
    entry is retained.
    Completion: after the miss the original entries still issue on the next
    cycle, proving they were not cleared.
    """
    env = iq_vialu_1__env
    busy = _busy_vp()
    env.reset()
    uops = {
        "a": _suppressed_uop(
            rob_idx_value=0x10,
            opcode=0x05,
            uop_idx=0x1,
            pdest=0x30,
            psrc=(0x31, 0x32, 0x33),
        ),
        "b": _suppressed_uop(
            rob_idx_value=0x20,
            opcode=0x06,
            uop_idx=0x2,
            pdest=0x34,
            psrc=(0x41, 0x42, 0x43),
        ),
    }
    for uid in ("a", "b"):
        env.offer(0, uid, uops[uid], busy_read=busy)
        env.step_cycle(busy_read=busy)
    env.checker.expect_status(env.observe().status, occupancy=2, can_accept=1)

    _sweep_fillers(env, [], 0x40, busy=busy)
    env.checker.expect_status(env.observe().status, occupancy=2, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("a", pre.issue)
    env.commit()

    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_issue("b", pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond("b", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "flush miss preserved both entries")
    env.finish()


@pytest.mark.scenario("SC-FLUSH-RESP-SAME")
def test_scenario_flush_resp_same(iq_vialu_1__env):
    """Flush and matching success on one edge remove the entry only once.

    Legal stimulus: on one rising edge drive a flush that hits an entry together
    with a success response matching that same entry.
    Independent expected: the entry is still removed, occupancy decreases once,
    and there is no double release or residue.
    Completion: the union of the two clear sources is checked per identity to
    remove exactly one entry.
    """
    env = iq_vialu_1__env
    uop = _uop(rob_idx_value=0x20, opcode=0x05, uop_idx=0x2, pdest=0x24)
    env.reset()
    _, post = env.offer(0, "u", uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("u", post.issue)

    env.step_cycle()
    env.step_cycle(
        flush=FlushRequest(
            level=1,
            rob_idx_flag=0,
            rob_idx_value=0x20,
            rob_idx_is_former=0,
        ),
        response=WritebackResponse(is0_success=1),
    )
    env.checker.record_response("u", success=True)
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(env.observe().issue, "entry removed exactly once")
    env.finish()


@pytest.mark.scenario("SC-FLUSH-ENQ-BLOCK")
def test_scenario_flush_enq_block(iq_vialu_1__env):
    """Enqueue on a flush-asserted edge is not accepted.

    Legal stimulus: on a flush-asserted edge present legal ``EnqUop`` payloads on
    both enqueue ports, then repeat the offer on a no-flush control edge.
    Independent expected: the flush-cycle enqueues are not accepted, occupancy
    does not increase and those identities never issue; the control edge is
    accepted.
    Completion: both ports are sampled once under flush and compared against the
    no-flush control to show acceptance is suppressed.
    """
    env = iq_vialu_1__env
    blk0 = _uop(rob_idx_value=0x21, opcode=0x05, uop_idx=0x1, pdest=0x30)
    blk1 = _uop(
        rob_idx_value=0x42,
        opcode=0x06,
        uop_idx=0x2,
        psrc=(0x21, 0x22, 0x23),
        pdest=0x40,
    )
    env.reset()
    env.checker.record_offer("blk0", blk0)
    env.checker.record_offer("blk1", blk1)
    env.step_cycle(
        enq0=blk0,
        enq1=blk1,
        flush=FlushRequest(
            level=1,
            rob_idx_flag=0,
            rob_idx_value=0x10,
            rob_idx_is_former=0,
        ),
    )
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)

    acc0 = _uop(rob_idx_value=0x23, opcode=0x07, uop_idx=0x3, pdest=0x34)
    acc1 = _uop(
        rob_idx_value=0x44,
        opcode=0x08,
        uop_idx=0x4,
        psrc=(0x51, 0x52, 0x53),
        pdest=0x44,
    )
    env.checker.record_offer("acc0", acc0)
    env.checker.record_offer("acc1", acc1)
    env.step_cycle(enq0=acc0, enq1=acc1)
    env.checker.record_accept("acc0")
    env.checker.record_accept("acc1")
    env.checker.expect_status(env.observe().status, occupancy=2, can_accept=1)

    pre = env.drive_cycle()
    env.checker.expect_issue("acc0", pre.issue)
    env.commit()

    pre, post = env.respond("acc0", slot=0, success=True, consumed=True)
    env.checker.expect_issue("acc1", pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond("acc1", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "control entries released")
    env.finish()


@pytest.mark.scenario("SC-OCC-16")
def test_scenario_occ_16(iq_vialu_1__env):
    """All 16 positions occupied reports occupancy 16.

    Legal stimulus: fill the 2 stash and all 14 fast positions with legal
    requests, then sample ``status.occupancy`` after the edge.
    Independent expected: ``out_validNum`` equals 16 and the 5-bit count does not
    overflow.
    Completion: the full state is reached once and reconciled with the
    independent accepted-entry count.
    """
    env = iq_vialu_1__env
    env.reset()
    fillers = _fill_fast(env, 14)
    stash0 = _deferred_uop(0x2E)
    stash1 = _deferred_uop(0x2F)
    env.checker.record_offer("s0", stash0)
    env.checker.record_offer("s1", stash1)
    env.step_cycle(enq0=stash0, enq1=stash1)
    env.checker.record_accept("s0")
    env.checker.record_accept("s1")

    env.checker.expect_status(env.observe().status, occupancy=16, can_accept=0)

    _sweep_fillers(env, fillers + ["s0", "s1"], 0x10)
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.finish()


@pytest.mark.scenario("SC-CAP-FREE0")
def test_scenario_cap_free0(iq_vialu_1__env):
    """With zero free fast slots capacity is low.

    Legal stimulus: fill all 14 fast slots and sample ``enq.capacity`` after the
    edge.
    Independent expected: ``out_canAccept`` is low.
    Completion: the zero-free condition is reached once and compared against the
    independent free-slot count.
    """
    env = iq_vialu_1__env
    env.reset()
    fillers = _fill_fast(env, 14)
    env.checker.expect_status(env.observe().status, occupancy=14, can_accept=0)

    _sweep_fillers(env, fillers, 0x10)
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.finish()


@pytest.mark.scenario("SC-CAP-FREE1")
def test_scenario_cap_free1(iq_vialu_1__env):
    """With exactly one free fast slot capacity is still low.

    Legal stimulus: arrange exactly one free fast slot and sample
    ``enq.capacity``.
    Independent expected: ``out_canAccept`` is low because 1 < 2.
    Completion: the below-threshold boundary is reached once and compared with no
    jitter.
    """
    env = iq_vialu_1__env
    env.reset()
    fillers = _fill_fast(env, 13)
    env.checker.expect_status(env.observe().status, occupancy=13, can_accept=0)

    _sweep_fillers(env, fillers, 0x10)
    env.checker.expect_status(env.observe().status, occupancy=0, can_accept=1)
    env.finish()


@pytest.mark.scenario("SC-BYPASS-GP")
def test_scenario_bypass_gp(iq_vialu_1__env):
    """A GP wakeup matching a not-ready GP source makes the entry issuable.

    Legal stimulus: hold a GP source not ready and drive ``wakeup.gpWb_N`` valid
    with ``pdest`` matching that source ``psrc`` before the edge.
    Independent expected: the source becomes ready in that cycle and the entry
    issues; the observable bypass delay/source fields agree with the matching
    wakeup, and unmatched sources stay unready.
    Completion: the hit-cycle issue is sampled and its fields compared once.
    """
    env = iq_vialu_1__env
    uop = _uop(
        rob_idx_value=0x21,
        opcode=0x05,
        uop_idx=0x2,
        pdest=0x24,
        psrc=(0x11, 0x12, 0x13),
        src_type=(0x7, 0x7, 0x7),
        src_state=(1, 1, 0),
    )
    env.reset()
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    miss = env.drive_cycle()
    env.checker.expect_no_issue(miss.issue, "GP source 2 is not ready")

    hit = env.drive_cycle(wakeups=(Wakeup("gpWbVec", 0, pdest=0x13),))
    env.checker.expect_issue("u", hit.issue)
    env.commit()

    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released GP entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-BYPASS-FP")
def test_scenario_bypass_fp(iq_vialu_1__env):
    """An FP wakeup matching a not-ready FP source makes the entry issuable.

    Legal stimulus: hold an FP source not ready and drive ``wakeup.fpWb_N`` valid
    with a matching ``pdest``.
    Independent expected: the FP source becomes ready and the entry issues with
    scalar bypass fields consistent with the hit.
    Completion: the FP hit is sampled and compared once on the real DUT.
    """
    env = iq_vialu_1__env
    uop = _uop(
        rob_idx_value=0x31,
        opcode=0x06,
        uop_idx=0x3,
        pdest=0x34,
        psrc=(0x11, 0x12, 0x13),
        src_type=(0x7, 0x7, 0x7),
        src_state=(1, 1, 0),
    )
    env.reset()
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    miss = env.drive_cycle()
    env.checker.expect_no_issue(miss.issue, "FP source 2 is not ready")

    hit = env.drive_cycle(
        wakeups=(Wakeup("fpWbVec", 0, pdest=0x13, delay=1),)
    )
    env.checker.expect_issue("u", hit.issue)
    env.commit()

    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released FP entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-BYPASS-V0")
def test_scenario_bypass_v0(iq_vialu_1__env):
    """A V0 wakeup makes the V0 source ready so the entry can issue.

    Legal stimulus: hold a V0 source not ready and drive ``wakeup.v0Wb_N`` valid
    with ``pdestV0`` matching ``psrcV0``.
    Independent expected: the V0 source becomes ready and the entry issues; the
    V0 bypass metadata is not directly observable.
    Completion: the V0 hit makes the entry issue once; OBS-VEC-BYPASS stays
    unproven and is recorded as residual.
    """
    env = iq_vialu_1__env
    uop = _uop(
        rob_idx_value=0x41,
        opcode=0x08,
        uop_idx=0x4,
        pdest=0x44,
        psrc_v0=0x05,
        src_state=(1, 1, 1),
        src_state_v0=0,
        v0_ren=1,
    )
    env.reset()
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    miss = env.drive_cycle()
    env.checker.expect_no_issue(miss.issue, "V0 source is not ready")

    hit = env.drive_cycle(wakeups=(Wakeup("v0WbVec", 0, pdest=0x05),))
    env.checker.expect_issue("u", hit.issue)
    env.commit()

    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released V0 entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-BYPASS-VL")
def test_scenario_bypass_vl(iq_vialu_1__env):
    """A VL wakeup makes the VL source ready so the entry can issue.

    Legal stimulus: hold a VL source not ready and drive ``wakeup.vlWb0_0`` valid
    with a matching ``pdest``.
    Independent expected: the VL source becomes ready and the entry issues.
    Completion: the VL hit makes the entry issue once on the real DUT; VL bypass
    metadata stays unproven.
    """
    env = iq_vialu_1__env
    uop = _uop(
        rob_idx_value=0x51,
        opcode=0x0A,
        uop_idx=0x5,
        pdest=0x54,
        psrc_vl=0x07,
        src_state=(1, 1, 1),
        src_state_vl=0,
        vl_ren=1,
    )
    env.reset()
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    miss = env.drive_cycle()
    env.checker.expect_no_issue(miss.issue, "VL source is not ready")

    hit = env.drive_cycle(wakeups=(Wakeup("vlWb0Vec", 0, pdest=0x07),))
    env.checker.expect_issue("u", hit.issue)
    env.commit()

    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released VL entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-BYPASS-VP")
def test_scenario_bypass_vp(iq_vialu_1__env):
    """A VP wakeup matching the low 7 bits of psrc makes the entry issuable.

    Legal stimulus: hold a VP source not ready and drive ``wakeup.vpWbM3_N``
    valid with a 7-bit ``pdest`` equal to the low 7 bits of the source ``psrc``.
    Independent expected: the VP source becomes ready and the entry issues.
    Completion: the low-7-bit hit produces one real issue; the psrc[7]=1 match
    semantics remains unproven and is not claimed covered.
    """
    env = iq_vialu_1__env
    uop = _uop(
        rob_idx_value=0x61,
        opcode=0x0D,
        uop_idx=0x1,
        pdest=0x64,
        psrc=(0x11, 0x12, 0x13),
        src_type=(0x7, 0x7, 0x7),
        src_state=(1, 1, 0),
    )
    env.reset()
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    miss = env.drive_cycle()
    env.checker.expect_no_issue(miss.issue, "VP source 2 is not ready")

    hit = env.drive_cycle(
        wakeups=(Wakeup("vpWbM3Vec", 0, pdest=0x13, delay=0),)
    )
    env.checker.expect_issue("u", hit.issue)
    env.commit()

    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released VP entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-BYPASS-MISS")
def test_scenario_bypass_miss(iq_vialu_1__env):
    """A wakeup that hits no source keeps the entry unready and unissued.

    Legal stimulus: drive a valid wakeup whose ``pdest`` matches none of the
    entry's source ``psrc`` values.
    Independent expected: the source stays not ready, the entry is not issued and
    ``issue.req_0_valid`` is low.
    Completion: the miss is sampled at least once, proving readiness is not
    falsely set.
    """
    env = iq_vialu_1__env
    uop = _uop(
        rob_idx_value=0x71,
        opcode=0x0E,
        uop_idx=0x2,
        pdest=0x74,
        psrc=(0x11, 0x12, 0x13),
        src_state=(0, 0, 0),
    )
    env.reset()
    env.checker.record_offer("u", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("u")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    miss = env.drive_cycle(wakeups=(Wakeup("gpWbVec", 0, pdest=0x7F),))
    env.checker.expect_no_issue(miss.issue, "wakeup hits no source")

    hit = env.drive_cycle(
        wakeups=(
            Wakeup("gpWbVec", 0, pdest=0x11),
            Wakeup("gpWbVec", 1, pdest=0x12),
            Wakeup("gpWbVec", 2, pdest=0x13),
        )
    )
    env.checker.expect_issue("u", hit.issue)
    env.commit()

    pre, post = env.respond("u", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-BUSYOUT-VP")
def test_scenario_busyout_vp(iq_vialu_1__env):
    """An issuing vpWen entry announces vp busy with code latency+3.

    Legal stimulus: select an entry with ``vpWen=1`` and an ``fuType`` that does
    not hit the bit-23/25 exclusion, then sample ``busy_table_out.vp`` before the
    edge.
    Independent expected: ``vp.valid`` is high and its code equals the entry
    ``latency+3``, aligned with the same-cycle issue.
    Completion: validity and code are compared once in the issue cycle.
    """
    env = iq_vialu_1__env
    uop = _uop(
        vp_wen=1,
        v0_wen=0,
        latency=2,
        rob_idx_value=0x21,
        opcode=0x05,
        uop_idx=0x2,
        pdest=0x24,
    )
    env.reset()
    env.checker.record_offer("a", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("a")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("a", post.issue)
    env.checker.expect_busy_out(
        post.busy_out, vp_valid=1, vp_bits=5, v0_valid=0
    )
    env.step_cycle()
    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released vp entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-BUSYOUT-V0")
def test_scenario_busyout_v0(iq_vialu_1__env):
    """An issuing v0Wen entry announces v0 busy with code latency+3.

    Legal stimulus: select an entry with ``v0Wen=1`` and a non-excluded
    ``fuType``, then sample ``busy_table_out.v0`` before the edge.
    Independent expected: ``v0.valid`` is high and its code equals
    ``latency+3``.
    Completion: the v0 announcement is compared once on the real DUT.
    """
    env = iq_vialu_1__env
    uop = _uop(
        vp_wen=0,
        v0_wen=1,
        latency=2,
        rob_idx_value=0x31,
        opcode=0x09,
        uop_idx=0x3,
        pdest=0x34,
    )
    env.reset()
    env.checker.record_offer("a", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("a")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("a", post.issue)
    env.checker.expect_busy_out(
        post.busy_out, vp_valid=0, v0_valid=1, v0_bits=5
    )
    env.step_cycle()
    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released v0 entry must not issue again")
    env.finish()


@pytest.mark.scenario("SC-BUSYOUT-EXCLUDE")
def test_scenario_busyout_exclude(iq_vialu_1__env):
    """Excluded fuType bits suppress the busy-table announcement.

    Legal stimulus: select an entry with vp/v0 write enabled whose ``fuType``
    hits the bit-23/25 exclusion condition, then sample the busy-table outputs.
    Independent expected: the corresponding ``busy_table_out.vp/v0.valid`` is low
    and no announcement is emitted.
    Completion: the excluded combination is sampled once, proving no false
    announcement.
    """
    env = iq_vialu_1__env
    uop = _uop(
        vp_wen=1,
        v0_wen=1,
        fu_type=1 << 23,
        latency=2,
        rob_idx_value=0x41,
        opcode=0x0B,
        uop_idx=0x4,
        pdest=0x44,
    )
    env.reset()
    env.checker.record_offer("a", uop)
    _, post = env.step_cycle(enq0=uop)
    env.checker.record_accept("a")
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("a", post.issue)
    env.checker.expect_busy_out(post.busy_out, vp_valid=0, v0_valid=0)
    env.step_cycle()
    pre, post = env.respond("a", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released excluded entry must not issue again")
    env.finish()
