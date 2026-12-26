"""Pytest entry templates for active scenarios in the verification spec.

Each template records the scenario ID, legal stimulus, independent expected
result and completion obligation from
``ut_project/docs/spec/verification/L2TlbPrefetch.md``.  History scenarios are
implemented against the real DUT; remaining scenarios keep an explicit
``assert False, "Not implemented"`` so collected placeholders can never be
mistaken for passing DUT evidence.  Scenarios already implemented in
``test_basic_api.py`` (S-SEND-EMPTY-LOAD, S-SEND-BOUNDARY-WRAP,
S-SEND-WAIT-IDLE, S-MODE-REALTIME-CHANGE) are intentionally not duplicated
here.
"""

from itertools import combinations

import pytest

from suites.memblock.mmu.testbenches.l2pf.checker import check_matrix_outputs
from suites.memblock.mmu.testbenches.l2pf.transactions import (
    independent_candidate_vpn,
    independent_s2xlate,
)

A_VPN, B_VPN, C_VPN, D_VPN, E_VPN, F_VPN = 0, 8, 16, 24, 32, 40
A_ADDR = independent_candidate_vpn(A_VPN)
B_ADDR = independent_candidate_vpn(B_VPN)
C_ADDR = independent_candidate_vpn(C_VPN)
D_ADDR = independent_candidate_vpn(D_VPN)
E_ADDR = independent_candidate_vpn(E_VPN)
F_ADDR = independent_candidate_vpn(F_VPN)

_FLUSH_PIN = {
    "sfence": "sfence_valid",
    "satp": "satp_changed",
    "vsatp": "vsatp_changed",
    "hgatp": "hgatp_changed",
    "privvirt": "priv_virt_changed",
}
FLUSH_PINS = tuple(_FLUSH_PIN.values())


async def _fill_history(env, vpns):
    """Reset, then record each vpn candidate through one handshake each."""
    await env.reset()
    await env.cycle(in_valid=1, in_vpn=vpns[0], out_ready=0)
    handshakes = []
    for nxt in vpns[1:]:
        res = await env.cycle(in_valid=1, in_vpn=nxt, out_ready=1)
        assert res.expectation.handshake is True
        handshakes.append(res)
    final = await env.cycle(out_ready=1)
    assert final.expectation.handshake is True
    handshakes.append(final)
    assert final.post.valid == 0
    return handshakes


@pytest.mark.scenario("S-SEND-WAIT-HIT")
async def test_template_wait_hit(uca_l2pf_env, ut_check):
    """M-SEND-WAIT-HIT-VALID / M-SEND-WAIT-HIT-ADDR.

    Stimulus: history contains 8 from a prior legal handshake; a request at
    address 16 is waiting (valid=1, ready=0); upstream presents vpn=0 whose
    candidate 8 hits the pre-edge history while ready stays 0.
    Expected: post-edge valid remains 1 and address updates to 8; after
    releasing ready, handshake delivers 8 exactly once with no extra request.
    Completion: compare valid/address on both edges, then accept once and
    sweep idle cycles for no additional request.
    """
    env = uca_l2pf_env
    await env.reset()
    await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    rec = await env.cycle(out_ready=1)
    assert rec.expectation.handshake is True and rec.pre.vpn == A_ADDR
    wait = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert wait.post.valid == 1 and wait.post.vpn == B_ADDR

    hit = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert hit.expectation.handshake is False
    assert hit.pre.valid == 1 and hit.pre.vpn == B_ADDR
    assert hit.post.valid == 1 and hit.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-HIT-VALID",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=hit.post,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-HIT-ADDR",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=hit.post,
    )

    accept = await env.cycle(out_ready=1, in_valid=0)
    assert accept.expectation.handshake is True
    assert accept.pre.valid == 1 and accept.pre.vpn == A_ADDR
    assert accept.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-HIT-ADDR",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=accept.pre,
    )
    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False


@pytest.mark.scenario("S-SEND-WAIT-MISS")
async def test_template_wait_miss(uca_l2pf_env, ut_check):
    """M-SEND-WAIT-MISS-VALID / M-SEND-WAIT-MISS-ADDR.

    Stimulus: waiting request at address X (valid=1, ready=0); upstream offers
    an unhit candidate Y while ready remains 0 for several cycles, then ready
    returns to 1.
    Expected: post-edge valid stays 1 and address becomes Y; old X is dropped
    rather than queued; first ready handshake delivers Y exactly once and
    neither X nor Y replays afterwards.
    Completion: compare overwrite edge, accept the single request, and verify
    no old-address replay in the traffic-free window.
    """
    env = uca_l2pf_env
    await env.reset()
    est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == A_ADDR

    overwrite = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert overwrite.expectation.handshake is False
    assert overwrite.pre.valid == 1 and overwrite.pre.vpn == A_ADDR
    assert overwrite.post.valid == 1 and overwrite.post.vpn == B_ADDR
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-MISS-VALID",
        expected_valid=1,
        expected_vpn=B_ADDR,
        expected_s2xlate=0,
        actual=overwrite.post,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-MISS-ADDR",
        expected_valid=1,
        expected_vpn=B_ADDR,
        expected_s2xlate=0,
        actual=overwrite.post,
    )

    for _ in range(3):
        held = await env.cycle(out_ready=0, in_valid=0)
        assert held.pre.valid == 1 and held.pre.vpn == B_ADDR
        assert held.post.valid == 1 and held.post.vpn == B_ADDR
        assert held.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-WAIT-MISS-ADDR",
            expected_valid=1,
            expected_vpn=B_ADDR,
            expected_s2xlate=0,
            actual=held.post,
        )

    accept = await env.cycle(out_ready=1, in_valid=0)
    assert accept.expectation.handshake is True
    assert accept.pre.valid == 1 and accept.pre.vpn == B_ADDR
    assert accept.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-MISS-ADDR",
        expected_valid=1,
        expected_vpn=B_ADDR,
        expected_s2xlate=0,
        actual=accept.pre,
    )

    for _ in range(3):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-WAIT-MISS-VALID",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=idle.post,
        )

    probe_y = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert probe_y.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-MISS-VALID",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=probe_y.post,
    )
    probe_x = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert probe_x.post.valid == 1 and probe_x.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-MISS-ADDR",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=probe_x.post,
    )
    settle = await env.cycle(out_ready=1)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == A_ADDR and settle.post.valid == 0
    idle = await env.cycle()
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.scenario("S-SEND-EMPTY-HIT")
async def test_template_empty_hit(uca_l2pf_env, ut_check):
    """M-SEND-EMPTY-HIT-NO-REQ.

    Stimulus: record address 8 through one legal handshake and settle to
    valid=0; upstream then offers vpn=0 whose candidate 8 hits history while
    valid is 0.
    Expected: post-edge valid stays 0, no request and no handshake occur;
    recorded history remains intact.
    Completion: check valid=0 and no handshake after the hit edge, then probe
    that history still filters candidate 8.
    """
    env = uca_l2pf_env
    await env.reset()
    await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    rec = await env.cycle(out_ready=1)
    assert rec.expectation.handshake is True and rec.pre.vpn == A_ADDR

    hit = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert hit.pre.valid == 0 and hit.post.valid == 0
    assert hit.expectation.handshake is False
    check_matrix_outputs(
        ut_check,
        "M-SEND-EMPTY-HIT-NO-REQ",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=hit.post,
    )

    idle = await env.cycle()
    assert idle.pre.valid == 0 and idle.post.valid == 0

    for probe_vpn in (A_VPN, A_VPN + 6):
        assert independent_candidate_vpn(probe_vpn) == A_ADDR
        probe = await env.cycle(in_valid=1, in_vpn=probe_vpn, out_ready=0)
        assert probe.post.valid == 0
        check_matrix_outputs(
            ut_check,
            "M-SEND-EMPTY-HIT-NO-REQ",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=probe.post,
        )
    idle = await env.cycle()
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.scenario("S-SEND-ACCEPT-REPLACE")
async def test_template_accept_replace(uca_l2pf_env, ut_check):
    """M-SEND-ACCEPT-OLD-PAYLOAD / M-SEND-ACCEPT-REPLACE-NEXT.

    Stimulus: valid=1 with pre-edge address A and ready=1; on the same edge
    upstream offers an unhit candidate K whose high 35 bits differ from A.
    Expected: handshake samples A from the pre-edge payload; post-edge valid
    stays 1 with address K, which is accepted on the next ready edge; both
    handshakes deliver once each.
    Completion: compare pre-edge handshake payload A, post-edge address K,
    accept K on the following edge, and confirm exactly two deliveries.
    """
    env = uca_l2pf_env
    k_vpn, k_addr = C_VPN, C_ADDR
    assert k_addr != A_ADDR and (k_addr >> 3) != (A_ADDR >> 3)
    await env.reset()
    est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == A_ADDR

    edge_n = await env.cycle(in_valid=1, in_vpn=k_vpn, out_ready=1)
    assert edge_n.expectation.handshake is True
    assert edge_n.pre.valid == 1 and edge_n.pre.vpn == A_ADDR
    assert edge_n.post.valid == 1 and edge_n.post.vpn == k_addr
    check_matrix_outputs(
        ut_check,
        "M-SEND-ACCEPT-OLD-PAYLOAD",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=edge_n.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-ACCEPT-REPLACE-NEXT",
        expected_valid=1,
        expected_vpn=k_addr,
        expected_s2xlate=0,
        actual=edge_n.post,
    )

    edge_n1 = await env.cycle(out_ready=1)
    assert edge_n1.expectation.handshake is True
    assert edge_n1.pre.valid == 1 and edge_n1.pre.vpn == k_addr
    assert edge_n1.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-ACCEPT-OLD-PAYLOAD",
        expected_valid=1,
        expected_vpn=k_addr,
        expected_s2xlate=0,
        actual=edge_n1.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-ACCEPT-REPLACE-NEXT",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=edge_n1.post,
    )

    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-ACCEPT-REPLACE-NEXT",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=idle.post,
        )


@pytest.mark.scenario("S-SEND-ACCEPT-NO-REPLACE")
async def test_template_accept_no_replace(uca_l2pf_env, ut_check):
    """M-SEND-ACCEPT-NO-REPLACE.

    Stimulus: valid=1 with address A and ready=1; on the handshake edge either
    in_valid=0 or in_valid=1 with a candidate that hits pre-edge history.
    Expected: A is accepted once; post-edge valid=0 with no retained
    eligibility or added request.
    Completion: confirm single pre-edge handshake of A, then check valid=0 and
    no additional handshakes in idle cycles.
    """
    env = uca_l2pf_env
    await env.reset()
    est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == A_ADDR
    edge = await env.cycle(out_ready=1, in_valid=0)
    assert edge.expectation.handshake is True
    assert edge.pre.valid == 1 and edge.pre.vpn == A_ADDR
    assert edge.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-ACCEPT-NO-REPLACE",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=edge.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-ACCEPT-NO-REPLACE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=edge.post,
    )
    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-ACCEPT-NO-REPLACE",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=idle.post,
        )

    await env.reset()
    await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    rec = await env.cycle(out_ready=1)
    assert rec.expectation.handshake is True and rec.pre.vpn == A_ADDR
    est_b = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert est_b.post.valid == 1 and est_b.post.vpn == B_ADDR
    hit_edge = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=1)
    assert hit_edge.expectation.handshake is True
    assert hit_edge.pre.valid == 1 and hit_edge.pre.vpn == B_ADDR
    assert hit_edge.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-ACCEPT-NO-REPLACE",
        expected_valid=1,
        expected_vpn=B_ADDR,
        expected_s2xlate=0,
        actual=hit_edge.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-ACCEPT-NO-REPLACE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=hit_edge.post,
    )
    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-ACCEPT-NO-REPLACE",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=idle.post,
        )


@pytest.mark.scenario("S-SEND-READY-ALONE")
async def test_template_ready_alone(uca_l2pf_env, ut_check):
    """M-SEND-READY-ALONE-NO-EFFECT.

    Stimulus: with valid=0, hold ready=1 for several cycles; then offer a
    legal input for address A and observe with ready=0/1.
    Expected: ready alone causes no handshake, no history write and no index
    advance; later input for A is not filtered and produces exactly one
    request.
    Completion: compare ready-only cycles with valid=0/no handshake, then
    establish and accept A once.
    """
    env = uca_l2pf_env
    await env.reset()
    for _ in range(3):
        ready_only = await env.cycle(out_ready=1)
        assert ready_only.pre.valid == 0 and ready_only.post.valid == 0
        assert ready_only.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-READY-ALONE-NO-EFFECT",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=ready_only.post,
        )

    est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-SEND-READY-ALONE-NO-EFFECT",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=est.post,
    )
    accept = await env.cycle(out_ready=1)
    assert accept.expectation.handshake is True
    assert accept.pre.valid == 1 and accept.pre.vpn == A_ADDR
    assert accept.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-READY-ALONE-NO-EFFECT",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=accept.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-READY-ALONE-NO-EFFECT",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=accept.post,
    )
    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-READY-ALONE-NO-EFFECT",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=idle.post,
        )


@pytest.mark.scenario("S-SEND-BACKPRESSURE")
async def test_template_backpressure(uca_l2pf_env, ut_check):
    """M-SEND-WAIT-UNBOUNDED.

    Stimulus: establish valid request A; keep ready=0 for more than 12 cycles
    without flush or reset; then assert ready=1 on rising edges.
    Expected: valid stays 1 (and address holds A when input is idle) through
    the long block; the first ready edge accepts A exactly once and following
    idle cycles show valid=0.
    Completion: verify held payload across the long wait, accept once on the
    first ready edge, then confirm no replay.
    """
    env = uca_l2pf_env
    await env.reset()
    est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == A_ADDR

    for _ in range(13):
        held = await env.cycle(out_ready=0, in_valid=0)
        assert held.pre.valid == 1 and held.pre.vpn == A_ADDR
        assert held.post.valid == 1 and held.post.vpn == A_ADDR
        assert held.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-WAIT-UNBOUNDED",
            expected_valid=1,
            expected_vpn=A_ADDR,
            expected_s2xlate=0,
            actual=held.post,
        )

    accept = await env.cycle(out_ready=1, in_valid=0)
    assert accept.expectation.handshake is True
    assert accept.pre.valid == 1 and accept.pre.vpn == A_ADDR
    assert accept.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-UNBOUNDED",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=accept.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-WAIT-UNBOUNDED",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=accept.post,
    )
    for _ in range(3):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-SEND-WAIT-UNBOUNDED",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=idle.post,
        )


@pytest.mark.scenario("S-SEND-CONTINUOUS")
async def test_template_continuous(uca_l2pf_env, ut_check):
    """M-SEND-CONTINUOUS-THROUGHPUT.

    Stimulus: after reset release keep ready=1 and feed distinct unhit
    candidate inputs on consecutive rising edges, including next inputs on
    handshake edges.
    Expected: at most one request is accepted per edge; each pre-edge payload
    matches the independent candidate arithmetic in input order, with no
    duplicate or lost delivery.
    Completion: complete multiple consecutive handshakes, compare each payload
    and per-edge acceptance count, then settle with no outstanding request.
    """
    env = uca_l2pf_env
    vpns = [A_VPN, B_VPN, C_VPN, D_VPN, E_VPN]
    addrs = [independent_candidate_vpn(vpn) for vpn in vpns]
    assert addrs == [A_ADDR, B_ADDR, C_ADDR, D_ADDR, E_ADDR]

    await env.reset()
    first = await env.cycle(in_valid=1, in_vpn=vpns[0], out_ready=1)
    assert first.expectation.handshake is False
    assert first.pre.valid == 0
    assert first.post.valid == 1 and first.post.vpn == addrs[0]
    check_matrix_outputs(
        ut_check,
        "M-SEND-CONTINUOUS-THROUGHPUT",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=first.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-CONTINUOUS-THROUGHPUT",
        expected_valid=1,
        expected_vpn=addrs[0],
        expected_s2xlate=0,
        actual=first.post,
    )

    accepted = 0
    for i in range(1, len(vpns)):
        res = await env.cycle(in_valid=1, in_vpn=vpns[i], out_ready=1)
        assert res.expectation.handshake is True
        accepted += 1
        assert res.pre.valid == 1 and res.pre.vpn == addrs[i - 1]
        assert res.post.valid == 1 and res.post.vpn == addrs[i]
        check_matrix_outputs(
            ut_check,
            "M-SEND-CONTINUOUS-THROUGHPUT",
            expected_valid=1,
            expected_vpn=addrs[i - 1],
            expected_s2xlate=0,
            actual=res.pre,
        )
        check_matrix_outputs(
            ut_check,
            "M-SEND-CONTINUOUS-THROUGHPUT",
            expected_valid=1,
            expected_vpn=addrs[i],
            expected_s2xlate=0,
            actual=res.post,
        )

    final = await env.cycle(out_ready=1, in_valid=0)
    assert final.expectation.handshake is True
    accepted += 1
    assert final.pre.valid == 1 and final.pre.vpn == addrs[-1]
    assert final.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-SEND-CONTINUOUS-THROUGHPUT",
        expected_valid=1,
        expected_vpn=addrs[-1],
        expected_s2xlate=0,
        actual=final.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-SEND-CONTINUOUS-THROUGHPUT",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=final.post,
    )
    assert accepted == len(vpns)

    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False


@pytest.mark.scenario("S-HIST-EMPTY-REPEAT")
async def test_template_empty_repeat(uca_l2pf_env, ut_check):
    """M-HIST-SAME-EDGE-REPEAT.

    Stimulus: empty history after reset; create pending request A, then at
    edge n assert ready=1 while upstream again presents the same input giving
    candidate A.
    Expected: pre-edge comparison sees empty history so A is not a hit; edge
    n accepts first A and leaves valid=1 with address A; edge n+1 accepts
    second A, with no third replay.
    Completion: handshake at n and n+1 comparing both payloads as A, then
    confirm no further automatic request.
    """
    env = uca_l2pf_env
    await env.reset()
    first = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert first.post.valid == 1 and first.post.vpn == A_ADDR
    assert first.expectation.handshake is False

    edge_n = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=1)
    assert edge_n.expectation.handshake is True
    assert edge_n.pre.valid == 1 and edge_n.pre.vpn == A_ADDR
    assert edge_n.post.valid == 1 and edge_n.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-SAME-EDGE-REPEAT",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=edge_n.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-HIST-SAME-EDGE-REPEAT",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=edge_n.post,
    )

    edge_n1 = await env.cycle(out_ready=1)
    assert edge_n1.expectation.handshake is True
    assert edge_n1.pre.valid == 1 and edge_n1.pre.vpn == A_ADDR
    assert edge_n1.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-SAME-EDGE-REPEAT",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=edge_n1.pre,
    )

    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False


@pytest.mark.scenario("S-HIST-ROTATION-FILTER")
async def test_template_rotation_filter(uca_l2pf_env, ut_check):
    """M-HIST-FILTER-LAST-FOUR / M-HIST-NEW-MISS-ISSUE / M-HIST-FIFTH-EVICT.

    Stimulus: with ready=1 write distinct candidates A,B,C,D,E through five
    handshakes; probe candidates matching A..E after the fourth and again
    after the fifth handshake.
    Expected: after four handshakes A,B,C,D are filtered and new E issues a
    request; fifth handshake E evicts oldest A, after which A issues while
    B,C,D,E are filtered.
    Completion: complete four writes, per-candidate filter probes, fifth
    replacement, and post-replacement probes, comparing each issue/filter
    decision and settling every issued request.
    """
    env = uca_l2pf_env
    handshakes = await _fill_history(env, [A_VPN, B_VPN, C_VPN, D_VPN])
    assert [res.pre.vpn for res in handshakes] == [A_ADDR, B_ADDR, C_ADDR, D_ADDR]

    for vpn in (A_VPN, B_VPN, C_VPN, D_VPN):
        probe = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0)
        assert probe.pre.valid == 0
        assert probe.post.valid == 0
        check_matrix_outputs(
            ut_check,
            "M-HIST-FILTER-LAST-FOUR",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=probe.post,
        )

    new_miss = await env.cycle(in_valid=1, in_vpn=E_VPN, out_ready=0)
    assert new_miss.post.valid == 1 and new_miss.post.vpn == E_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-NEW-MISS-ISSUE",
        expected_valid=1,
        expected_vpn=E_ADDR,
        expected_s2xlate=0,
        actual=new_miss.post,
    )

    fifth = await env.cycle(out_ready=1)
    assert fifth.expectation.handshake is True
    assert fifth.pre.valid == 1 and fifth.pre.vpn == E_ADDR
    assert fifth.post.valid == 0

    for vpn in (B_VPN, C_VPN, D_VPN, E_VPN):
        probe = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0)
        assert probe.post.valid == 0
        check_matrix_outputs(
            ut_check,
            "M-HIST-FIFTH-EVICT",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=probe.post,
        )
    evicted = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert evicted.post.valid == 1 and evicted.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-FIFTH-EVICT",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=evicted.post,
    )
    check_matrix_outputs(
        ut_check,
        "M-HIST-NEW-MISS-ISSUE",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=evicted.post,
    )

    settle = await env.cycle(out_ready=1)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == A_ADDR and settle.post.valid == 0
    idle = await env.cycle()
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.scenario("S-HIST-EVICT-SAME-EDGE")
async def test_template_evict_same_edge(uca_l2pf_env, ut_check):
    """M-HIST-EVICT-PRE-COMPARE.

    Stimulus: full rotation history A,B,C,D pointing at oldest A; on edge n
    handshake distinct E while upstream presents candidate A on the same
    pre-edge history.
    Expected: pre-edge comparison still treats A as a hit, so post-edge valid
    is 0; after A is replaced by E, presenting A on edge n+1 misses and issues
    a request.
    Completion: check no A request right after replacement, then probe A again
    and confirm issue while remaining new entries stay filtered.
    """
    env = uca_l2pf_env
    await _fill_history(env, [A_VPN, B_VPN, C_VPN, D_VPN])
    pending = await env.cycle(in_valid=1, in_vpn=E_VPN, out_ready=0)
    assert pending.post.valid == 1 and pending.post.vpn == E_ADDR

    edge_n = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=1)
    assert edge_n.expectation.handshake is True
    assert edge_n.pre.valid == 1 and edge_n.pre.vpn == E_ADDR
    assert edge_n.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-EVICT-PRE-COMPARE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=edge_n.post,
    )

    for vpn in (B_VPN, C_VPN, D_VPN, E_VPN):
        probe = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0)
        assert probe.post.valid == 0
        check_matrix_outputs(
            ut_check,
            "M-HIST-EVICT-PRE-COMPARE",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=probe.post,
        )
    probe_a = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert probe_a.post.valid == 1 and probe_a.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-EVICT-PRE-COMPARE",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=probe_a.post,
    )
    settle = await env.cycle(out_ready=1)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == A_ADDR and settle.post.valid == 0


@pytest.mark.scenario("S-HIST-HIT-NO-REFRESH")
async def test_template_hit_no_refresh(uca_l2pf_env, ut_check):
    """M-HIST-HIT-NO-REFRESH.

    Stimulus: full history A,B,C,D pointing at oldest A; probe candidate A as
    a hit without handshake, then handshake distinct E, then probe B,C,D,E,A.
    Expected: hit A neither writes history nor refreshes age; E still evicts
    oldest A, after which B,C,D,E are filtered and A issues.
    Completion: complete hit probe, E handshake, and post-eviction probes,
    comparing filter decisions and settling the new request.
    """
    env = uca_l2pf_env
    await _fill_history(env, [A_VPN, B_VPN, C_VPN, D_VPN])
    hit = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert hit.pre.valid == 0 and hit.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-HIT-NO-REFRESH",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=hit.post,
    )

    est = await env.cycle(in_valid=1, in_vpn=E_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == E_ADDR
    fifth = await env.cycle(out_ready=1)
    assert fifth.expectation.handshake is True
    assert fifth.pre.vpn == E_ADDR and fifth.post.valid == 0

    for vpn in (B_VPN, C_VPN, D_VPN, E_VPN):
        probe = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0)
        assert probe.post.valid == 0
        check_matrix_outputs(
            ut_check,
            "M-HIST-HIT-NO-REFRESH",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=probe.post,
        )
    probe_a = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert probe_a.post.valid == 1 and probe_a.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-HIT-NO-REFRESH",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=probe_a.post,
    )
    settle = await env.cycle(out_ready=1)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == A_ADDR and settle.post.valid == 0


FLUSH_SOURCES = [
    ("sfence", "M-HIST-FLUSH-WAIT-SFENCE", "M-HIST-FLUSH-HS-SFENCE"),
    ("satp", "M-HIST-FLUSH-WAIT-SATP", "M-HIST-FLUSH-HS-SATP"),
    ("vsatp", "M-HIST-FLUSH-WAIT-VSATP", "M-HIST-FLUSH-HS-VSATP"),
    ("hgatp", "M-HIST-FLUSH-WAIT-HGATP", "M-HIST-FLUSH-HS-HGATP"),
    ("privvirt", "M-HIST-FLUSH-WAIT-PRIVVIRT", "M-HIST-FLUSH-HS-PRIVVIRT"),
]


@pytest.mark.scenario("S-HIST-FLUSH-WAIT")
@pytest.mark.parametrize("flush_source, wait_matrix, hs_matrix", FLUSH_SOURCES)
async def test_template_flush_wait(uca_l2pf_env, ut_check, flush_source, wait_matrix, hs_matrix):
    """M-HIST-FLUSH-WAIT-* for each of the five single-source invalidates.

    Stimulus: record at least one history address and establish a waiting
    request with ready=0 and idle upstream; assert exactly one of the five
    flush inputs for a single edge, then deassert.
    Expected: no pre-edge handshake; post-edge valid=0 and no new eligibility;
    history valid bits clear synchronously; old request never replays; resending
    a formerly recorded address produces a new request.
    Completion: for each source check wait edge, post-edge clearing, idle
    residue window, and resend acceptance with zero mismatches.
    """
    env = uca_l2pf_env
    pin = _FLUSH_PIN[flush_source]
    await env.reset()
    await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    rec = await env.cycle(out_ready=1)
    assert rec.expectation.handshake is True and rec.pre.vpn == A_ADDR
    wait = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert wait.post.valid == 1 and wait.post.vpn == B_ADDR

    flushed = await env.cycle(out_ready=0, **{pin: 1})
    assert flushed.pre.valid == 1 and flushed.pre.vpn == B_ADDR
    assert flushed.expectation.handshake is False
    assert flushed.post.valid == 0
    check_matrix_outputs(
        ut_check,
        wait_matrix,
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=flushed.post,
    )

    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False

    resend = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert resend.post.valid == 1 and resend.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        wait_matrix,
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=resend.post,
    )
    settle = await env.cycle(out_ready=1)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == A_ADDR and settle.post.valid == 0
    idle = await env.cycle()
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.scenario("S-HIST-FLUSH-HANDSHAKE")
@pytest.mark.parametrize("flush_source, wait_matrix, hs_matrix", FLUSH_SOURCES)
async def test_template_flush_handshake(
    uca_l2pf_env, ut_check, flush_source, wait_matrix, hs_matrix
):
    """M-HIST-FLUSH-HS-* for each of the five single-source invalidates.

    Stimulus: establish waiting request A with ready=1 and recorded history;
    assert exactly one flush source on handshake edge n while pre-edge
    valid&&ready holds.
    Expected: pre-edge handshake still accepts A once; post-edge valid=0 with
    no residual eligibility; history clears; resending A or old history
    entries can issue newer requests.
    Completion: for each source confirm pre-edge A handshake, post-edge valid=0
    and no residue, then resend probe to confirm history cleared.
    """
    env = uca_l2pf_env
    pin = _FLUSH_PIN[flush_source]
    await env.reset()
    await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    rec = await env.cycle(out_ready=1)
    assert rec.expectation.handshake is True
    pending = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert pending.post.valid == 1 and pending.post.vpn == B_ADDR

    edge = await env.cycle(out_ready=1, **{pin: 1})
    assert edge.pre.valid == 1 and edge.pre.vpn == B_ADDR
    assert edge.expectation.handshake is True
    assert edge.post.valid == 0
    check_matrix_outputs(
        ut_check,
        hs_matrix,
        expected_valid=1,
        expected_vpn=B_ADDR,
        expected_s2xlate=0,
        actual=edge.pre,
    )
    check_matrix_outputs(
        ut_check,
        hs_matrix,
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=edge.post,
    )

    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0

    for vpn, addr in ((A_VPN, A_ADDR), (B_VPN, B_ADDR)):
        resend = await env.cycle(in_valid=1, in_vpn=vpn, out_ready=0)
        assert resend.post.valid == 1 and resend.post.vpn == addr
        check_matrix_outputs(
            ut_check,
            hs_matrix,
            expected_valid=1,
            expected_vpn=addr,
            expected_s2xlate=0,
            actual=resend.post,
        )
        settle = await env.cycle(out_ready=1)
        assert settle.expectation.handshake is True
        assert settle.pre.vpn == addr and settle.post.valid == 0
    idle = await env.cycle()
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.scenario("S-HIST-FLUSH-MULTI")
async def test_template_flush_multi(uca_l2pf_env, ut_check):
    """M-HIST-FLUSH-MULTI-WAIT / M-HIST-FLUSH-MULTI-HS.

    Stimulus: under waiting (ready=0) and handshake (ready=1) pre-states,
    assert multiple flush sources together, covering all five concurrent and
    pairwise combinations; then release flush and either stay idle or resend an
    old address.
    Expected: multi-source clear matches single-source OR semantics; post-edge
    valid=0 and all history cleared with no partial residue; in handshake
    pre-state the pre-edge handshake still completes once; no superposed side
    effects.
    Completion: complete both pre-states with multi-source combinations, check
    pre-edge handshake, post-edge eligibility, and cleared-history resend.
    """
    env = uca_l2pf_env
    combos = [FLUSH_PINS] + list(combinations(FLUSH_PINS, 2))
    for pins in combos:
        for out_ready, matrix_id in (
            (0, "M-HIST-FLUSH-MULTI-WAIT"),
            (1, "M-HIST-FLUSH-MULTI-HS"),
        ):
            await env.reset()
            await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
            rec = await env.cycle(out_ready=1)
            assert rec.expectation.handshake is True
            pending = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
            assert pending.post.valid == 1 and pending.post.vpn == B_ADDR

            flush_kwargs = {pin: 1 for pin in pins}
            edge = await env.cycle(out_ready=out_ready, **flush_kwargs)
            assert edge.pre.valid == 1 and edge.pre.vpn == B_ADDR
            assert edge.expectation.handshake is bool(out_ready)
            assert edge.post.valid == 0
            if out_ready:
                check_matrix_outputs(
                    ut_check,
                    matrix_id,
                    expected_valid=1,
                    expected_vpn=B_ADDR,
                    expected_s2xlate=0,
                    actual=edge.pre,
                )
            check_matrix_outputs(
                ut_check,
                matrix_id,
                expected_valid=0,
                expected_vpn=None,
                expected_s2xlate=0,
                actual=edge.post,
            )

            idle = await env.cycle()
            assert idle.pre.valid == 0 and idle.post.valid == 0
            resend = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
            assert resend.post.valid == 1 and resend.post.vpn == A_ADDR
            check_matrix_outputs(
                ut_check,
                matrix_id,
                expected_valid=1,
                expected_vpn=A_ADDR,
                expected_s2xlate=0,
                actual=resend.post,
            )
            settle = await env.cycle(out_ready=1)
            assert settle.expectation.handshake is True
            assert settle.pre.vpn == A_ADDR and settle.post.valid == 0


@pytest.mark.scenario("S-HIST-FLUSH-RECOVERY")
async def test_template_flush_recovery(uca_l2pf_env, ut_check):
    """M-HIST-FLUSH-NO-RESIDUE / M-HIST-FLUSH-RESEND-ACCEPT.

    Stimulus: with waiting request and history, apply one flush edge, keep
    in_valid=0 for several cycles, then offer a new legal input resending a
    previously recorded candidate address.
    Expected: valid stays 0 throughout the idle window with no automatic
    replay; resending the old address is no longer filtered and creates a
    request on the next edge with the new candidate.
    Completion: check every idle cycle has valid=0, then confirm first
    recovery request and accept it once with no extra request.
    """
    env = uca_l2pf_env
    await env.reset()
    await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    rec = await env.cycle(out_ready=1)
    assert rec.expectation.handshake is True
    pending = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert pending.post.valid == 1 and pending.post.vpn == B_ADDR

    flushed = await env.cycle(out_ready=0, sfence_valid=1)
    assert flushed.pre.valid == 1 and flushed.pre.vpn == B_ADDR
    assert flushed.expectation.handshake is False
    assert flushed.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-FLUSH-NO-RESIDUE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=flushed.post,
    )

    for _ in range(4):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        assert idle.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-HIST-FLUSH-NO-RESIDUE",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=idle.post,
        )

    resend_vpn = A_VPN + 5
    assert independent_candidate_vpn(resend_vpn) == A_ADDR
    resend = await env.cycle(in_valid=1, in_vpn=resend_vpn, out_ready=0)
    assert resend.post.valid == 1 and resend.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-FLUSH-RESEND-ACCEPT",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=resend.post,
    )
    settle = await env.cycle(out_ready=1)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == A_ADDR and settle.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-FLUSH-RESEND-ACCEPT",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=settle.pre,
    )
    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.scenario("S-HIST-RESET-ASYNC")
async def test_template_reset_async(uca_l2pf_env, ut_check):
    """M-HIST-RESET-ASYNC-VALID / M-HIST-RESET-NO-REPLAY /
    M-HIST-RESET-HISTORY-CLEAR / M-HIST-RESET-PRIORITY.

    Stimulus: with pending valid request and four recorded history entries,
    assert reset asynchronously between rising edges and at edge-coincident
    handshake/flush conditions; then release reset, stay idle, and resend an
    old address.
    Expected: io_out_valid clears immediately without waiting for an edge;
    reset wins over same-edge handshake/flush with no valid acceptance; history
    clears and release causes no auto replay; resending old address issues a
    new request; invalid-period address value is not asserted.
    Completion: complete immediate async clear, same-edge priority, release
    no-replay, and old-address resend checks without comparing invalid address
    values.
    """
    env = uca_l2pf_env
    await _fill_history(env, [A_VPN, B_VPN, C_VPN, D_VPN])
    pending = await env.cycle(in_valid=1, in_vpn=E_VPN, out_ready=0)
    assert pending.post.valid == 1 and pending.post.vpn == E_ADDR

    async_reset = await env.cycle(reset=1, out_ready=0)
    assert async_reset.pre.valid == 0 and async_reset.post.valid == 0
    assert async_reset.expectation.handshake is False
    check_matrix_outputs(
        ut_check,
        "M-HIST-RESET-ASYNC-VALID",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=async_reset.pre,
    )
    env.note_reset_observation("async_clear")

    release = await env.cycle(reset=0, in_valid=0, out_ready=0)
    assert release.pre.valid == 0 and release.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-RESET-NO-REPLAY",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=release.post,
    )
    env.note_reset_observation("no_replay")
    for _ in range(2):
        idle = await env.cycle()
        assert idle.pre.valid == 0 and idle.post.valid == 0
        check_matrix_outputs(
            ut_check,
            "M-HIST-RESET-NO-REPLAY",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=idle.post,
        )

    resend = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert resend.post.valid == 1 and resend.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-RESET-HISTORY-CLEAR",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=resend.post,
    )
    env.note_reset_observation("resend")
    settle = await env.cycle(out_ready=1)
    assert settle.expectation.handshake is True
    assert settle.pre.vpn == A_ADDR and settle.post.valid == 0

    pending = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert pending.post.valid == 1 and pending.post.vpn == B_ADDR
    prio_hs = await env.cycle(reset=1, out_ready=1)
    assert prio_hs.pre.valid == 0 and prio_hs.post.valid == 0
    assert prio_hs.expectation.handshake is False
    check_matrix_outputs(
        ut_check,
        "M-HIST-RESET-PRIORITY",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=prio_hs.pre,
    )
    env.note_reset_observation("priority")

    await env.cycle(reset=0, in_valid=0, out_ready=0)
    pending = await env.cycle(in_valid=1, in_vpn=C_VPN, out_ready=0)
    assert pending.post.valid == 1 and pending.post.vpn == C_ADDR
    prio_flush = await env.cycle(reset=1, sfence_valid=1, out_ready=1)
    assert prio_flush.pre.valid == 0 and prio_flush.post.valid == 0
    assert prio_flush.expectation.handshake is False
    check_matrix_outputs(
        ut_check,
        "M-HIST-RESET-PRIORITY",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=prio_flush.pre,
    )
    env.note_reset_observation("priority")

    release2 = await env.cycle(reset=0, in_valid=0, out_ready=0)
    assert release2.pre.valid == 0 and release2.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-RESET-NO-REPLAY",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=release2.post,
    )
    resend2 = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert resend2.post.valid == 1 and resend2.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-RESET-HISTORY-CLEAR",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=resend2.post,
    )
    settle2 = await env.cycle(out_ready=1)
    assert settle2.expectation.handshake is True
    assert settle2.pre.vpn == A_ADDR and settle2.post.valid == 0
    idle = await env.cycle()
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.scenario("S-HIST-NO-HANDSHAKE-NO-WRITE")
async def test_template_no_handshake_no_write(uca_l2pf_env, ut_check):
    """M-HIST-READY-ONLY-NO-WRITE / M-HIST-WAIT-NO-WRITE.

    Stimulus: case A holds ready=1 with valid=0 for several cycles before
    establishing and accepting A; case B holds valid request B with ready=0 for
    several idle cycles before one handshake; then resend each address to probe
    history.
    Expected: ready alone does not write history or advance rotation, so A is
    unfiltered before its first handshake; waiting without handshake does not
    write B, and only the actual handshake records B so resend is filtered;
    history writes follow actual handshake count.
    Completion: for both cases perform pre-probe, single handshake, and resend
    probe, comparing filtering and confirming one write per handshake.
    """
    env = uca_l2pf_env
    await env.reset()
    for _ in range(3):
        ready_only = await env.cycle(out_ready=1)
        assert ready_only.pre.valid == 0 and ready_only.post.valid == 0
        assert ready_only.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-HIST-READY-ONLY-NO-WRITE",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=0,
            actual=ready_only.post,
        )
    est_a = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est_a.post.valid == 1 and est_a.post.vpn == A_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-READY-ONLY-NO-WRITE",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=0,
        actual=est_a.post,
    )
    hs_a = await env.cycle(out_ready=1)
    assert hs_a.expectation.handshake is True
    assert hs_a.pre.vpn == A_ADDR and hs_a.post.valid == 0
    resend_a = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert resend_a.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-READY-ONLY-NO-WRITE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=resend_a.post,
    )

    await env.reset()
    est_b = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert est_b.post.valid == 1 and est_b.post.vpn == B_ADDR
    for _ in range(2):
        wait = await env.cycle(out_ready=0)
        assert wait.pre.valid == 1 and wait.pre.vpn == B_ADDR
        assert wait.post.valid == 1 and wait.post.vpn == B_ADDR
        assert wait.expectation.handshake is False
        check_matrix_outputs(
            ut_check,
            "M-HIST-WAIT-NO-WRITE",
            expected_valid=1,
            expected_vpn=B_ADDR,
            expected_s2xlate=0,
            actual=wait.post,
        )
    hs_b = await env.cycle(out_ready=1)
    assert hs_b.expectation.handshake is True
    assert hs_b.pre.vpn == B_ADDR and hs_b.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-WAIT-NO-WRITE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=hs_b.post,
    )
    resend_b = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert resend_b.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-HIST-WAIT-NO-WRITE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=0,
        actual=resend_b.post,
    )

    est_c = await env.cycle(in_valid=1, in_vpn=C_VPN, out_ready=0)
    assert est_c.post.valid == 1 and est_c.post.vpn == C_ADDR
    hs_c = await env.cycle(in_valid=1, in_vpn=D_VPN, out_ready=1)
    assert hs_c.expectation.handshake is True and hs_c.pre.vpn == C_ADDR
    hs_d = await env.cycle(in_valid=1, in_vpn=E_VPN, out_ready=1)
    assert hs_d.expectation.handshake is True and hs_d.pre.vpn == D_ADDR
    hs_e = await env.cycle(in_valid=1, in_vpn=F_VPN, out_ready=1)
    assert hs_e.expectation.handshake is True and hs_e.pre.vpn == E_ADDR
    hs_f = await env.cycle(out_ready=1)
    assert hs_f.expectation.handshake is True and hs_f.pre.vpn == F_ADDR
    assert hs_f.post.valid == 0
    probe_b = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert probe_b.post.valid == 1 and probe_b.post.vpn == B_ADDR
    check_matrix_outputs(
        ut_check,
        "M-HIST-WAIT-NO-WRITE",
        expected_valid=1,
        expected_vpn=B_ADDR,
        expected_s2xlate=0,
        actual=probe_b.post,
    )
    settle_b = await env.cycle(out_ready=1)
    assert settle_b.expectation.handshake is True
    assert settle_b.pre.vpn == B_ADDR and settle_b.post.valid == 0


MODE_COMBOS = [
    (0, 0, 0, 0),
    (0, 0, 1, 0),
    (0, 1, 0, 0),
    (0, 1, 1, 0),
    (1, 0, 0, 0),
    (1, 0, 1, 2),
    (1, 1, 0, 1),
    (1, 1, 1, 3),
]


@pytest.mark.scenario("S-MODE-COMB-MATRIX")
@pytest.mark.parametrize(
    "priv_virt, vsatp_nonzero, hgatp_nonzero, expected_code", MODE_COMBOS
)
@pytest.mark.parametrize("out_ready", [0, 1], ids=["WAIT", "ACCEPT"])
async def test_template_mode_comb_matrix(
    uca_l2pf_env, ut_check, priv_virt, vsatp_nonzero, hgatp_nonzero, expected_code, out_ready
):
    """M-MODE-P*-V*-H*-WAIT / -ACCEPT, all 8 mode combinations x 2 ready values.

    Stimulus: with a valid pending request and idle upstream, drive priv_virt,
    nonzero/zero vsatp_mode and hgatp_mode in the 8 combinations, sampling with
    ready=0 (wait) and ready=1 (accept).
    Expected: code = priv_virt ? {hgatp_nonzero, vsatp_nonzero} : 2'b00, same
    for wait and accept edges, with accept sampling the pre-edge current value.
    Completion: all 16 crosses compare io_out_bits_req_info_s2xlate bit-for-bit
    under valid=1 against the independent encoding function.
    """
    env = uca_l2pf_env
    vsatp = 1 if vsatp_nonzero else 0
    hgatp = 1 if hgatp_nonzero else 0
    expected = independent_s2xlate(
        priv_virt=priv_virt, vsatp_mode=vsatp, hgatp_mode=hgatp
    )
    assert expected == expected_code
    matrix_id = (
        f"M-MODE-P{priv_virt}-V{int(bool(vsatp_nonzero))}"
        f"-H{int(bool(hgatp_nonzero))}-{'ACCEPT' if out_ready else 'WAIT'}"
    )
    mode_pins = {
        "priv_virt": priv_virt,
        "vsatp_mode": vsatp,
        "hgatp_mode": hgatp,
    }

    await env.reset()
    est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == A_ADDR

    if out_ready == 0:
        res = await env.cycle(out_ready=0, **mode_pins)
        assert res.expectation.handshake is False
        assert res.pre.valid == 1 and res.pre.vpn == A_ADDR
        assert res.post.valid == 1 and res.post.vpn == A_ADDR
        check_matrix_outputs(
            ut_check,
            matrix_id,
            expected_valid=1,
            expected_vpn=A_ADDR,
            expected_s2xlate=expected,
            actual=res.pre,
        )
        check_matrix_outputs(
            ut_check,
            matrix_id,
            expected_valid=1,
            expected_vpn=A_ADDR,
            expected_s2xlate=expected,
            actual=res.post,
        )
        settle = await env.cycle(out_ready=1, **mode_pins)
        assert settle.expectation.handshake is True
        assert settle.pre.vpn == A_ADDR and settle.post.valid == 0
    else:
        res = await env.cycle(out_ready=1, **mode_pins)
        assert res.expectation.handshake is True
        assert res.pre.valid == 1 and res.pre.vpn == A_ADDR
        assert res.post.valid == 0
        check_matrix_outputs(
            ut_check,
            matrix_id,
            expected_valid=1,
            expected_vpn=A_ADDR,
            expected_s2xlate=expected,
            actual=res.pre,
        )
        check_matrix_outputs(
            ut_check,
            matrix_id,
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=expected,
            actual=res.post,
        )
    idle = await env.cycle(out_ready=0, **mode_pins)
    assert idle.pre.valid == 0 and idle.post.valid == 0


@pytest.mark.scenario("S-MODE-NONZERO-PATTERN")
async def test_template_mode_nonzero_pattern(uca_l2pf_env, ut_check):
    """M-MODE-NONZERO-PATTERN.

    Stimulus: hold a valid pending request with priv_virt=1; drive multiple
    nonzero 4-bit vsatp_mode patterns while hgatp_mode=0, and vice versa,
    covering wait and handshake sampling.
    Expected: any nonzero vsatp with zero hgatp yields code 01; any nonzero
    hgatp with zero vsatp yields code 10; encoding depends only on nonzero
    reduction, not on which bit is set or the raw 4-bit pattern.
    Completion: compare at least four nonzero patterns per field across wait
    and handshake edges bit-for-bit against the reduction oracle.
    """
    env = uca_l2pf_env
    patterns = (0x1, 0x2, 0x8, 0xF)
    for field, expected_code in (("vsatp_mode", 1), ("hgatp_mode", 2)):
        for pattern in patterns:
            await env.reset()
            est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
            assert est.post.valid == 1 and est.post.vpn == A_ADDR
            mode_pins = {
                "priv_virt": 1,
                "vsatp_mode": 0,
                "hgatp_mode": 0,
            }
            mode_pins[field] = pattern
            expected = independent_s2xlate(
                priv_virt=1,
                vsatp_mode=mode_pins["vsatp_mode"],
                hgatp_mode=mode_pins["hgatp_mode"],
            )
            assert expected == expected_code

            wait = await env.cycle(out_ready=0, **mode_pins)
            assert wait.pre.valid == 1 and wait.pre.vpn == A_ADDR
            assert wait.post.valid == 1 and wait.post.vpn == A_ADDR
            check_matrix_outputs(
                ut_check,
                "M-MODE-NONZERO-PATTERN",
                expected_valid=1,
                expected_vpn=A_ADDR,
                expected_s2xlate=expected,
                actual=wait.pre,
            )
            accept = await env.cycle(out_ready=1, **mode_pins)
            assert accept.expectation.handshake is True
            assert accept.pre.valid == 1 and accept.pre.vpn == A_ADDR
            assert accept.post.valid == 0
            check_matrix_outputs(
                ut_check,
                "M-MODE-NONZERO-PATTERN",
                expected_valid=1,
                expected_vpn=A_ADDR,
                expected_s2xlate=expected,
                actual=accept.pre,
            )


@pytest.mark.scenario("S-MODE-NO-GATE")
async def test_template_mode_no_gate(uca_l2pf_env, ut_check):
    """M-MODE-RESET-NOT-GATED / M-MODE-FLUSH-NOT-GATED.

    Stimulus: case A holds reset high while applying mode combinations
    including priv_virt=1 with both modes nonzero and observes the encoding;
    case B asserts one flush source under a valid request while changing mode
    and observes flush edge and same-edge handshake encoding.
    Expected: encoding equals the live combinational mode function during reset
    and on flush edges, never forced to 00; a same-edge flush handshake samples
    the current configuration encoding.
    Completion: compare reset-hold and flush/accept encodings bit-for-bit
    against the ungated independent combinational function.
    """
    env = uca_l2pf_env
    await env.reset()
    for priv, vsatp, hgatp, code in (
        (1, 1, 1, 3),
        (1, 0, 1, 2),
        (1, 1, 0, 1),
        (0, 1, 1, 0),
    ):
        expected = independent_s2xlate(
            priv_virt=priv, vsatp_mode=vsatp, hgatp_mode=hgatp
        )
        assert expected == code
        res = await env.cycle(
            reset=1, priv_virt=priv, vsatp_mode=vsatp, hgatp_mode=hgatp
        )
        assert res.pre.valid == 0 and res.post.valid == 0
        check_matrix_outputs(
            ut_check,
            "M-MODE-RESET-NOT-GATED",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=expected,
            actual=res.pre,
        )
        check_matrix_outputs(
            ut_check,
            "M-MODE-RESET-NOT-GATED",
            expected_valid=0,
            expected_vpn=None,
            expected_s2xlate=expected,
            actual=res.post,
        )
    await env.cycle(reset=0)

    await env.reset()
    est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == A_ADDR
    expected_wait = independent_s2xlate(
        priv_virt=1, vsatp_mode=1, hgatp_mode=1
    )
    assert expected_wait == 3
    flush_wait = await env.cycle(
        out_ready=0,
        sfence_valid=1,
        priv_virt=1,
        vsatp_mode=1,
        hgatp_mode=1,
    )
    assert flush_wait.expectation.handshake is False
    assert flush_wait.pre.valid == 1 and flush_wait.pre.vpn == A_ADDR
    assert flush_wait.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-MODE-FLUSH-NOT-GATED",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=expected_wait,
        actual=flush_wait.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-MODE-FLUSH-NOT-GATED",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=expected_wait,
        actual=flush_wait.post,
    )

    await env.reset()
    est = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    assert est.post.valid == 1 and est.post.vpn == A_ADDR
    expected_hs = independent_s2xlate(
        priv_virt=1, vsatp_mode=0, hgatp_mode=1
    )
    assert expected_hs == 2
    flush_hs = await env.cycle(
        out_ready=1,
        sfence_valid=1,
        priv_virt=1,
        vsatp_mode=0,
        hgatp_mode=1,
    )
    assert flush_hs.expectation.handshake is True
    assert flush_hs.pre.valid == 1 and flush_hs.pre.vpn == A_ADDR
    assert flush_hs.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-MODE-FLUSH-NOT-GATED",
        expected_valid=1,
        expected_vpn=A_ADDR,
        expected_s2xlate=expected_hs,
        actual=flush_hs.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-MODE-FLUSH-NOT-GATED",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=expected_hs,
        actual=flush_hs.post,
    )


@pytest.mark.scenario("S-MODE-NO-INVALIDATE-ON-CHANGE")
async def test_template_mode_no_invalidate_on_change(uca_l2pf_env, ut_check):
    """M-MODE-CHANGE-NO-INVALIDATE.

    Stimulus: establish a waiting valid request and recorded history entry,
    then change priv_virt/vsatp_mode/hgatp_mode values without asserting any
    *_changed flush source, and resume waiting or handshake.
    Expected: valid stays 1, recorded history remains effective (resending an
    old recorded candidate is still filtered), and the request is not
    cancelled; dequeue occurs only through a normal ready handshake.
    Completion: after the mode change verify valid retention, exactly one
    handshake when ready asserts, and continued filtering of old history.
    """
    env = uca_l2pf_env
    await env.reset()
    await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0)
    rec = await env.cycle(out_ready=1)
    assert rec.expectation.handshake is True and rec.pre.vpn == A_ADDR
    wait = await env.cycle(in_valid=1, in_vpn=B_VPN, out_ready=0)
    assert wait.post.valid == 1 and wait.post.vpn == B_ADDR

    changed_pins = {"priv_virt": 1, "vsatp_mode": 2, "hgatp_mode": 4}
    expected = independent_s2xlate(priv_virt=1, vsatp_mode=2, hgatp_mode=4)
    assert expected == 3
    changed = await env.cycle(out_ready=0, **changed_pins)
    assert changed.expectation.handshake is False
    assert changed.pre.valid == 1 and changed.pre.vpn == B_ADDR
    assert changed.post.valid == 1 and changed.post.vpn == B_ADDR
    check_matrix_outputs(
        ut_check,
        "M-MODE-CHANGE-NO-INVALIDATE",
        expected_valid=1,
        expected_vpn=B_ADDR,
        expected_s2xlate=expected,
        actual=changed.post,
    )

    accept = await env.cycle(out_ready=1, **changed_pins)
    assert accept.expectation.handshake is True
    assert accept.pre.valid == 1 and accept.pre.vpn == B_ADDR
    assert accept.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-MODE-CHANGE-NO-INVALIDATE",
        expected_valid=1,
        expected_vpn=B_ADDR,
        expected_s2xlate=expected,
        actual=accept.pre,
    )
    check_matrix_outputs(
        ut_check,
        "M-MODE-CHANGE-NO-INVALIDATE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=expected,
        actual=accept.post,
    )

    probe = await env.cycle(in_valid=1, in_vpn=A_VPN, out_ready=0, **changed_pins)
    assert probe.post.valid == 0
    check_matrix_outputs(
        ut_check,
        "M-MODE-CHANGE-NO-INVALIDATE",
        expected_valid=0,
        expected_vpn=None,
        expected_s2xlate=expected,
        actual=probe.post,
    )
    idle = await env.cycle(out_ready=0, **changed_pins)
    assert idle.pre.valid == 0 and idle.post.valid == 0
