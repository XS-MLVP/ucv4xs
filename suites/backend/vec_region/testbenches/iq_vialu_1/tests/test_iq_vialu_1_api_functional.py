"""Real-DUT basic transaction API functional scenarios for IssueQueueVialu_1.

Each case drives the implemented transaction API only (``offer``/``respond``/
``reset`` plus same-cycle ``step_cycle`` for the dual-port acceptance case), and
never touches physical pins or advances the clock by hand.  For every accepted
request the expected first issue request is derived from the input history
(``EnqUop.issue_expectation``), compared at the contract observation cycle, then
settled with a timed writeback response and closed with the bounded ``finish``
obligation check.

Scenario markers reference the verification specification contract ids in
``docs/spec/verification/IssueQueueVialu_1.md``.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_1.transactions import EnqUop


def make_uop(**overrides):
    values = dict(
        fu_type=0x1,
        opcode=0x05,
        sel_imm=0x3,
        imm=0x1A5,
        latency=1,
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


def issue_matches(snapshot, uop):
    """Return True when a sampled issue request matches the input-history payload."""
    if snapshot["valid"] != 1:
        return False
    expected = uop.issue_expectation()
    return all(snapshot[name] == value for name, value in expected.items())


def _offer_issue_latch(env, port, uid, uop):
    """Offer one legal request, check the first issue request, latch it."""
    pre, post = env.offer(port, uid, uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue(uid, post.issue)
    env.step_cycle()
    return post


@pytest.mark.api
@pytest.mark.scenario(
    "SC-ENQ-PORT0",
    "SC-ISSUE-IMMEDIATE",
    "SC-ISSUE-PAYLOAD",
    "SC-RESP-SUCCESS-IS0",
    "SC-OCC-0",
    "SC-OCC-PARTIAL",
    "SC-CAP-FREE2PLUS",
)
def test_api_port0_accept_issue_complete(iq_vialu_1__env):
    """Port 0: accept one entry, first issue payload from history, is0 success."""
    env = iq_vialu_1__env
    uop = make_uop()
    env.reset()

    pre = env.observe()
    env.checker.expect_status(pre.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(pre.issue, "empty queue after reset")

    _offer_issue_latch(env, 0, "u0", uop)

    pre, post = env.respond("u0", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released entry must not issue again")
    env.finish()


@pytest.mark.api
@pytest.mark.scenario(
    "SC-ENQ-PORT1",
    "SC-ISSUE-IMMEDIATE",
    "SC-ISSUE-PAYLOAD",
    "SC-RESP-SUCCESS-IS0",
    "SC-OCC-0",
    "SC-OCC-PARTIAL",
    "SC-CAP-FREE2PLUS",
)
def test_api_port1_accept_issue_complete(iq_vialu_1__env):
    """Port 1: accept one entry, first issue payload from history, is0 success."""
    env = iq_vialu_1__env
    uop = make_uop(
        opcode=0x0B,
        rob_idx_value=0x37,
        uop_idx=0x5,
        psrc=(0x05, 0x06, 0x07),
        pdest=0x41,
        imm=0x1E3,
    )
    env.reset()

    pre = env.observe()
    env.checker.expect_status(pre.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(pre.issue, "empty queue after reset")

    _offer_issue_latch(env, 1, "p1", uop)

    pre, post = env.respond("p1", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "released entry must not issue again")
    env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-ENQ-BOTH", "SC-OCC-PARTIAL", "SC-RESET")
def test_api_dual_port_same_cycle_accepts(iq_vialu_1__env):
    """Both ports same cycle: occupancy 2, each first issue payload is one of the two."""
    env = iq_vialu_1__env
    uop_a = make_uop(rob_idx_value=0x21, uop_idx=0x2, pdest=0x24)
    uop_b = make_uop(
        opcode=0x0C,
        rob_idx_value=0x42,
        uop_idx=0x6,
        psrc=(0x21, 0x22, 0x23),
        pdest=0x52,
        imm=0x0E1,
    )
    uops = {"a": uop_a, "b": uop_b}
    env.reset()

    env.checker.record_offer("a", uop_a)
    env.checker.record_offer("b", uop_b)
    pre, post = env.step_cycle(enq0=uop_a, enq1=uop_b)
    env.checker.record_accept("a")
    env.checker.record_accept("b")
    env.checker.expect_status(post.status, occupancy=2, can_accept=1)

    first_candidates = [uid for uid, uop in uops.items() if issue_matches(post.issue, uop)]
    assert len(first_candidates) == 1, (
        "first issue request must match exactly one accepted identity; "
        f"candidates={first_candidates}"
    )
    first = first_candidates[0]
    second = "b" if first == "a" else "a"
    env.checker.expect_issue(first, post.issue)

    env.step_cycle()
    pre, post = env.respond(first, slot=0, success=True, consumed=True)
    assert issue_matches(pre.issue, uops[second]), (
        "after the first entry latches issued, the remaining entry must present "
        "the next issue request"
    )
    env.checker.expect_issue(second, pre.issue)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)

    pre, post = env.respond(second, slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(post.issue, "both entries released")
    env.finish()


@pytest.mark.api
@pytest.mark.scenario("SC-RESET", "SC-OCC-0", "SC-CAP-FREE2PLUS")
def test_api_reset_clears_inflight_and_recovers(iq_vialu_1__env):
    """Reset clears an in-flight entry; after release the queue accepts again."""
    env = iq_vialu_1__env
    uop = make_uop()
    env.reset()

    pre, post = env.offer(0, "r0", uop)
    env.checker.expect_status(post.status, occupancy=1, can_accept=1)
    env.checker.expect_issue("r0", post.issue)

    env.reset()
    pre = env.observe()
    env.checker.expect_status(pre.status, occupancy=0, can_accept=1)
    env.checker.expect_no_issue(pre.issue, "reset must clear the in-flight entry")

    uop_recover = make_uop(
        opcode=0x07,
        rob_idx_value=0x55,
        uop_idx=0x1,
        psrc=(0x31, 0x32, 0x33),
        pdest=0x60,
        imm=0x0C7,
    )
    _offer_issue_latch(env, 0, "r1", uop_recover)
    pre, post = env.respond("r1", slot=0, success=True, consumed=True)
    env.checker.expect_status(post.status, occupancy=0, can_accept=1)
    env.finish()
