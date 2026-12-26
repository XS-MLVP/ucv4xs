"""Pytest-collectable entry templates for active ExceptionInfoGen scenarios.

Stage 13-create_test_case_templates deliverable only.  Each test below is a
placeholder entry that associates a real scenario ID from
docs/spec/verification/ExceptionInfoGen.md with its planned stimulus, expected
oracle and completion condition.  The placeholder bodies intentionally end with an assert-False failure carrying
the message Not implemented so an empty template can never be counted as
PASS.  Template collection and placeholder failure are not DUT functional
evidence.

The already-implemented S-ADMIT-PAYLOAD entry lives in
tests/test_basic_api.py::test_basic_api and is intentionally not rewritten here.

Basis status for every scenario below: inferred/open (no independent
ExceptionInfoGen behavior contract was available at task start; documents={}).
"""

from __future__ import annotations

import pytest

from ut_project.model import compute_exception_vaddr, effective_payload
from ut_project.ports import (
    EXPORTED_EXCEPTION_VEC_BITS,
    OPTIONAL_REQUEST_FIELDS,
    PORT_CONSTANT_FIELDS,
)
from ut_project.scenario_support import (
    concurrent_t3,
    expected_payload,
    expected_request,
    flushed,
    older,
    out,
    req,
    single_sample,
)
from ut_project.transactions import Csr, CycleInput, Redirect, RobPtr


@pytest.mark.scenario("S-ADMIT-PORT-BASICS")
@pytest.mark.asyncio
async def test_scenario_admit_port_basics(env, ut_check):
    """S-ADMIT-PORT-BASICS (EI-IN-ADMIT, CK-ADMIT).

    Matrix cells: M-ADMIT-VALID-ACCEPT, M-ADMIT-INVALID-REJECT,
    M-ADMIT-OR-SINGLE-MULTI, M-ADMIT-PORT-BITS-0126, M-ADMIT-PORT-BITS-34,
    M-ADMIT-PORT-BITS-5, M-ADMIT-PORT-BITS-7.

    Legal stimulus: after reset, drive io_req_i_valid and only the actually
    exported io_req_i_bits_exceptionVec_* bits in independent cycles with no
    redirect; cover valid=0, valid=1 with exported bits all-zero, every exported
    bit single-1, and representative multi-bit combinations per port class
    (req_0/1/2/6, req_3/4, req_5, req_7).  Sample at the rising clock edge.

    Independent expected (ORA-ADMIT + design section 1.3 port bit sets, inferred):
    only valid=1 with exported exceptionVec OR == 1 becomes a candidate; valid=0
    or all-zero ports produce no candidate and do not change outputs; single or
    multi-bit exceptionVec forms exactly one candidate; drivable bit sets match
    the documented per-port port table.

    Completion condition: for every injected sample check
    io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE after the T3 rising edge;
    rejected samples show no output change across the bounded observation window;
    all injected samples are settled by port and cycle with no extra change.
    """
    await env.reset()
    csr = Csr(priv_dmode=3)  # non-virtual dmode==3 -> Bare zero-extend

    seq = 0
    last_expected = None

    async def accepted_sample(port, exc, ids, *, extra_id=None):
        nonlocal seq, last_expected
        seq += 1
        rob = RobPtr(flag=0, value=250 - seq, isFormer=0)
        request = req(
            port,
            robIdx=rob,
            exceptionVec=exc,
            vaddr=0x1234ABCD00000000 | (seq * 0x101),
            gpaddr=0x5500000000000000 | seq,
            vaNeedExt=1,
            isHyper=0,
            isForVSnonLeafPTE=seq & 1,
        )
        acc, snap = await single_sample(env, request, csr=csr)
        assert acc.accepted is True, (port, hex(exc), acc)
        exp = expected_request(request, csr)
        last_expected = exp
        for mid in ids:
            ut_check(mid, expected=exp, actual=out(snap))
        if extra_id is not None:
            ut_check(extra_id, expected=exp, actual=out(snap))

    classes = (
        ([0, 1, 2, 6], (23, 21, 19, 15, 13, 7, 6, 5, 4, 3), "M-ADMIT-PORT-BITS-0126"),
        ([3, 4], (23, 19, 15, 7, 6, 3), "M-ADMIT-PORT-BITS-34"),
        ([5], (19, 7), "M-ADMIT-PORT-BITS-5"),
        ([7], (23, 21, 19, 15, 13, 7, 6, 5, 4, 3), "M-ADMIT-PORT-BITS-7"),
    )
    first_accept = True
    for ports, bits, bits_id in classes:
        for port in ports:
            for idx, bit in enumerate(bits):
                ids = [bits_id]
                if first_accept:
                    ids.append("M-ADMIT-VALID-ACCEPT")
                    first_accept = False
                extra = "M-ADMIT-OR-SINGLE-MULTI" if idx == 0 else None
                await accepted_sample(port, 1 << bit, ids, extra_id=extra)
            multi = 0
            for bit in bits[::3]:
                multi |= 1 << bit
            await accepted_sample(port, multi, [bits_id], extra_id="M-ADMIT-OR-SINGLE-MULTI")

    # Invalid / all-zero rejection must not change the held output.
    for port in range(8):
        first_bit = (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)[0]
        if port in (3, 4):
            first_bit = 23
        elif port == 5:
            first_bit = 19
        for all_zero in (False, True):
            request = req(
                port,
                robIdx=RobPtr(flag=0, value=7, isFormer=0),
                exceptionVec=0 if all_zero else (1 << first_bit),
                vaddr=0xDEAD000000000000 | port,
                gpaddr=0x9000000000000000 | port,
                vaNeedExt=1,
                isHyper=0,
                isForVSnonLeafPTE=1,
                valid=1 if all_zero else 0,
            )
            acc, snap = await single_sample(env, request, csr=csr)
            assert acc.accepted is False, (port, all_zero, acc)
            ut_check("M-ADMIT-INVALID-REJECT", expected=last_expected, actual=out(snap))

    status = await env.finish()
    assert status["completed"] is True
    assert status["rejected"] == 16


@pytest.mark.scenario("S-ADMIT-CONCURRENT")
@pytest.mark.asyncio
async def test_scenario_admit_concurrent(env, ut_check):
    """S-ADMIT-CONCURRENT (EI-IN-ADMIT, CK-ADMIT).

    Matrix cells: M-ADMIT-CONCURRENT-ADMIT, M-ADMIT-CONCURRENT-ONLY-OLDEST,
    M-ADMIT-LATENCY-CONCURRENT; gap: M-ADMIT-CONCURRENT-UNCONFIRMED.

    Legal stimulus: from an empty pipeline and no redirect, drive valid
    candidates with distinguishable payload on multiple io_req_i ports in the
    same cycle, mixing in valid=0 or exceptionVec all-zero ports; all ports are
    sampled on the same rising clock edge.

    Independent expected (ORA-ADMIT + ORA-OLDEST, inferred): every same-cycle
    valid candidate enters the pipeline with no loss or duplication; only the
    oldest candidate payload appears at the output after T3; invalid or all-zero
    ports do not participate; all candidates settle with the same fixed 3-cycle
    latency.  Upstream same-cycle multi-exception legal domain remains gap.

    Completion condition: after the T3 edge compare output against the oldest
    candidate payload and confirm no extra output change in the bounded window;
    settle every concurrent candidate by port identity.
    """
    await env.reset()
    csr = Csr(priv_dmode=3)

    base = req(0, robIdx=RobPtr(0, 200, 0), exceptionVec=1 << 3,
               vaddr=0x00001234000000A0, gpaddr=0xAA000000000000A0,
               vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    base_acc, _ = await single_sample(env, base, csr=csr)
    assert base_acc.accepted is True
    base_exp = expected_request(base, csr)

    winner = req(2, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 5,
                 vaddr=0x0000567800000010, gpaddr=0xBB00000000000010,
                 vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0)
    win_exp = expected_request(winner, csr)
    requests = (
        winner,
        req(1, robIdx=RobPtr(0, 40, 0), exceptionVec=1 << 3,
            vaddr=0x0000123400000040, gpaddr=0xCC00000000000040,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
        req(4, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
            vaddr=0x0000123400000020, gpaddr=0xDD00000000000020,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        req(5, robIdx=RobPtr(0, 30, 0), exceptionVec=1 << 19,
            vaddr=0x0000123400000030),
        req(7, robIdx=RobPtr(0, 1, 0), exceptionVec=1 << 3,
            vaddr=0x0000123400000001, gpaddr=0xEE00000000000001,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1, valid=0),
        req(3, robIdx=RobPtr(0, 2, 0), exceptionVec=0,
            vaddr=0x0000123400000002, gpaddr=0xEF00000000000002,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1, valid=1),
    )
    t1 = await env.drive_cycle(CycleInput(requests=requests, redirect=Redirect(), csr=csr))
    idle = CycleInput(requests=(), redirect=Redirect(), csr=csr)
    t2 = await env.drive_cycle(idle)
    t3 = await env.drive_cycle(idle)
    t4 = await env.drive_cycle(idle)
    t5 = await env.drive_cycle(idle)

    ut_check(
        "M-ADMIT-LATENCY-CONCURRENT",
        expected=[base_exp, base_exp, win_exp, win_exp, win_exp],
        actual=[out(t1), out(t2), out(t3), out(t4), out(t5)],
    )
    ut_check(
        "M-ADMIT-CONCURRENT-ONLY-OLDEST",
        expected=[win_exp, win_exp, win_exp],
        actual=[out(t3), out(t4), out(t5)],
    )
    ut_check(
        "M-ADMIT-CONCURRENT-ADMIT",
        expected=[win_exp, win_exp, win_exp],
        actual=[out(t3), out(t4), out(t5)],
    )
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-FLUSH-RELATION")
@pytest.mark.asyncio
async def test_scenario_flush_relation(env, ut_check):
    """S-FLUSH-RELATION (EI-FLUSH, CK-FLUSH).

    Matrix cells: M-FLUSH-VALID-OFF, M-FLUSH-LEVEL-SAME-FORMER,
    M-FLUSH-AGE-RELATION, M-FLUSH-ISFORMER-TRANSITION;
    gap: M-FLUSH-FORMULA-OPEN.

    Legal stimulus: drive io_redirect_valid with io_redirect_bits_level/robIdx_*
    while the request producer drives io_req_i_valid/robIdx_*; cover valid=0
    control, level 0/1, same-slot same isFormer, same-slot isFormer 0->1 and
    1->0, and older/newer flag/value age relations.

    Independent expected (ORA-FLUSH, inferred/open): redirect valid=0 never
    filters; valid=1 filters by the independent needFlush relation (level=1 same
    slot same isFormer hit; level=0 same slot same isFormer not hit; same-slot
    isFormer 0->1 hit; candidate newer than redirect hit); non-hit candidates
    hold and continue; flushed candidates never affect later output.

    Completion condition: for each relation sample check hold/update across the
    sampling edge and following pipeline window; settle all candidates by cycle
    and port; keep formula-level contract gap explicit.
    """
    csr = Csr(priv_dmode=3)
    zero_exp = {"vaddr": 0, "gpaddr": 0, "isForVSnonLeafPTE": 0}

    async def run_case(mid, candidate_rob, redirect):
        await env.reset()
        candidate = req(1, robIdx=candidate_rob, exceptionVec=1 << 3,
                        vaddr=0x0000BBBB00000020, gpaddr=0xBBBBBBBB00000020,
                        vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
        expect_admit = not flushed(candidate.robIdx, redirect)
        acc, snap = await single_sample(
            env, candidate, csr=csr, redirect=redirect
        )
        assert acc.accepted is expect_admit, (mid, acc, expect_admit)
        expected = expected_request(candidate, csr) if expect_admit else zero_exp
        ut_check(mid, expected=expected, actual=out(snap))

    # valid=0 bypass control: identical robIdx relation would flush if valid=1.
    redir_off = Redirect(valid=0, level=1, robIdx=RobPtr(0, 20, 0))
    assert flushed(RobPtr(0, 20, 0), Redirect(valid=1, level=1, robIdx=RobPtr(0, 20, 0)))
    await run_case("M-FLUSH-VALID-OFF", RobPtr(0, 20, 0), redir_off)

    # level=1 same slot same isFormer hits; level=0 same slot same isFormer misses.
    await run_case(
        "M-FLUSH-LEVEL-SAME-FORMER",
        RobPtr(0, 20, 0),
        Redirect(valid=1, level=1, robIdx=RobPtr(0, 20, 0)),
    )
    await run_case(
        "M-FLUSH-LEVEL-SAME-FORMER",
        RobPtr(0, 20, 0),
        Redirect(valid=1, level=0, robIdx=RobPtr(0, 20, 0)),
    )

    # Age relation: candidate newer than redirect is filtered; older is kept.
    await run_case(
        "M-FLUSH-AGE-RELATION",
        RobPtr(0, 20, 0),
        Redirect(valid=1, level=0, robIdx=RobPtr(0, 10, 0)),
    )
    await run_case(
        "M-FLUSH-AGE-RELATION",
        RobPtr(0, 5, 0),
        Redirect(valid=1, level=0, robIdx=RobPtr(0, 10, 0)),
    )

    # Same-slot isFormer transitions: 0->1 hits, 1->0 misses.
    await run_case(
        "M-FLUSH-ISFORMER-TRANSITION",
        RobPtr(0, 20, 0),
        Redirect(valid=1, level=0, robIdx=RobPtr(0, 20, 1)),
    )
    await run_case(
        "M-FLUSH-ISFORMER-TRANSITION",
        RobPtr(0, 20, 1),
        Redirect(valid=1, level=0, robIdx=RobPtr(0, 20, 0)),
    )

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-FLUSH-STAGES")
@pytest.mark.asyncio
async def test_scenario_flush_stages(env, ut_check):
    """S-FLUSH-STAGES (EI-FLUSH, CK-FLUSH).

    Matrix cells: M-FLUSH-S0, M-FLUSH-S1, M-FLUSH-S2,
    M-FLUSH-CURRENT-HOLD-NOOUT, M-FLUSH-CURRENT-WITH-OUT;
    gaps: M-FLUSH-CURRENT-VALID-OBS, M-FLUSH-CONFLICT-OPEN.

    Legal stimulus: establish prior candidates, then assert io_redirect_valid=1
    in separate runs when the candidate is at s0 input edge, s1 register cycle,
    s2 register cycle, and after currentExcp is loaded; use the current-cycle
    io_redirect each cycle and construct with/without a same-cycle outValid
    candidate.

    Independent expected (ORA-FLUSH + ORA-HIST, inferred): each stage filters by
    current-cycle redirect (s0 hit not into s1; s1 hit not in group select; s2
    hit not in cross-group select); current hit with outValid=0 holds
    currentExcp and clears currentValid; current hit with outValid=1 applies the
    oldest rule to the new candidate; flushed candidates never become output.

    Completion condition: for each stage and with/without-outValid combination,
    check output hold/update at the stage and next 3-cycle window; confirm
    flushed candidates have no side effect; currentValid clearing and conflict
    priority remain gap until independently defined.
    """
    csr = Csr(priv_dmode=3)
    zero_exp = {"vaddr": 0, "gpaddr": 0, "isForVSnonLeafPTE": 0}

    async def run_stage(mid, stage):
        await env.reset()
        candidate = req(1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
                        vaddr=0x0000CCCC00000020, gpaddr=0xCCCCCCCC00000020,
                        vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
        hit = Redirect(valid=1, level=1, robIdx=RobPtr(0, 20, 0))
        cand_exp = expected_request(candidate, csr)
        if stage == "s0":
            acc, snap = await single_sample(env, candidate, csr=csr, redirect=hit)
            assert acc.accepted is False
            t4 = await env.idle(1)
            ut_check(mid, expected=[zero_exp, zero_exp], actual=[out(snap), out(t4)])
            return
        handle = env.issue_request(candidate, csr=csr, redirect=Redirect())
        acc = await env.wait_accepted(handle)
        assert acc.accepted is True
        if stage == "s1":
            await env.drive_cycle(CycleInput(requests=(), redirect=hit, csr=csr))
            t3 = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
        else:
            await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
            t3 = await env.drive_cycle(CycleInput(requests=(), redirect=hit, csr=csr))
        await env.wait_response(handle)
        t4 = await env.idle(1)
        ut_check(mid, expected=[zero_exp, zero_exp], actual=[out(t3), out(t4)])
        assert out(t3) != cand_exp

    await run_stage("M-FLUSH-S0", "s0")
    await run_stage("M-FLUSH-S1", "s1")
    await run_stage("M-FLUSH-S2", "s2")

    # current hit with outValid=0: output holds at conflict edge, then clear
    # consequence loads the zero s2 history payload on the next edge.
    await env.reset()
    base = req(0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3,
               vaddr=0x0000AAAA00000100, gpaddr=0xAAAAAAAA00000100,
               vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0)
    acc, _ = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    base_exp = expected_request(base, csr)
    hit_current = Redirect(valid=1, level=1, robIdx=RobPtr(0, 100, 0))
    t_conf = await env.drive_cycle(CycleInput(requests=(), redirect=hit_current, csr=csr))
    t_next = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    ut_check("M-FLUSH-CURRENT-HOLD-NOOUT",
             expected=[base_exp, zero_exp], actual=[out(t_conf), out(t_next)])

    # current hit with outValid=1: older surviving candidate replaces current.
    await env.reset()
    acc, _ = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    candidate = req(1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
                    vaddr=0x0000CCCC00000020, gpaddr=0xCCCCCCCC00000020,
                    vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    handle = env.issue_request(candidate, csr=csr, redirect=Redirect())
    acc2 = await env.wait_accepted(handle)
    assert acc2.accepted is True
    await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    t3 = await env.drive_cycle(CycleInput(requests=(), redirect=hit_current, csr=csr))
    await env.wait_response(handle)
    t4 = await env.idle(1)
    cand_exp = expected_request(candidate, csr)
    ut_check("M-FLUSH-CURRENT-WITH-OUT",
             expected=[cand_exp, cand_exp], actual=[out(t3), out(t4)])

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-FLUSH-WRAP")
@pytest.mark.asyncio
async def test_scenario_flush_wrap(env, ut_check):
    """S-FLUSH-WRAP (EI-FLUSH, CK-FLUSH).

    Matrix cells: M-FLUSH-WRAP-FLAG, M-FLUSH-WRAP-EQUAL;
    gap: M-FLUSH-WRAP-PROTOCOL-OPEN.

    Legal stimulus: drive paired redirect/request robIdx boundary samples: same
    flag value 0/255, flag flip with value 0/1/254/255, and same flag/value with
    different isFormer; place candidates at different pipeline stages and use
    the current-cycle redirect.

    Independent expected (ORA-FLUSH circular RobPtr age/isFormer model,
    inferred/open): boundary filter results match the circular age model and
    distinguish naive unsigned comparison; non-hit boundary candidates hold,
    hit boundary candidates are filtered; same-cycle redirect changes selection.

    Completion condition: for each boundary pair check filter/hold at the stage
    and following window, and record the naive-comparison counterexample
    difference; keep missing independent RobPtr contract as gap.
    """
    csr = Csr(priv_dmode=3)
    zero_exp = {"vaddr": 0, "gpaddr": 0, "isForVSnonLeafPTE": 0}

    async def run_case(mid, cand_rob, redir_rob, *, level=0, naive_differs=False):
        await env.reset()
        candidate = req(1, robIdx=cand_rob, exceptionVec=1 << 3,
                        vaddr=0x0000DDDD00000020, gpaddr=0xDDDDDDDD00000020,
                        vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
        redirect = Redirect(valid=1, level=level, robIdx=redir_rob)
        hit = flushed(cand_rob, redirect)
        if naive_differs:
            naive_hit = redir_rob.value < cand_rob.value
            assert naive_hit != hit, (cand_rob, redir_rob, hit, naive_hit)
        acc, snap = await single_sample(env, candidate, csr=csr, redirect=redirect)
        assert acc.accepted is (not hit), (acc, hit)
        expected = zero_exp if hit else expected_request(candidate, csr)
        ut_check(mid, expected=expected, actual=out(snap))

    await run_case("M-FLUSH-WRAP-FLAG", RobPtr(1, 10, 0), RobPtr(0, 20, 0),
                   naive_differs=True)
    await run_case("M-FLUSH-WRAP-FLAG", RobPtr(0, 20, 0), RobPtr(1, 10, 0),
                   naive_differs=True)
    await run_case("M-FLUSH-WRAP-FLAG", RobPtr(1, 0, 0), RobPtr(0, 255, 0),
                   naive_differs=True)
    await run_case("M-FLUSH-WRAP-FLAG", RobPtr(0, 255, 0), RobPtr(1, 0, 0),
                   naive_differs=True)
    await run_case("M-FLUSH-WRAP-FLAG", RobPtr(0, 255, 0), RobPtr(0, 10, 0))
    await run_case("M-FLUSH-WRAP-FLAG", RobPtr(0, 0, 0), RobPtr(0, 10, 0))
    await run_case("M-FLUSH-WRAP-FLAG", RobPtr(1, 1, 0), RobPtr(0, 254, 0),
                   naive_differs=True)
    await run_case("M-FLUSH-WRAP-FLAG", RobPtr(0, 254, 0), RobPtr(1, 1, 0),
                   naive_differs=True)

    # Same flag/value, differing isFormer under level=0.
    await run_case("M-FLUSH-WRAP-EQUAL", RobPtr(0, 20, 0), RobPtr(0, 20, 1))
    await run_case("M-FLUSH-WRAP-EQUAL", RobPtr(0, 20, 1), RobPtr(0, 20, 0))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-SEL-GROUP")
@pytest.mark.asyncio
async def test_scenario_sel_group(env, ut_check):
    """S-SEL-GROUP (EI-SEL-OLDEST, CK-SEL-OLDEST).

    Matrix cells: M-SEL-GROUP0, M-SEL-GROUP1, M-SEL-INVALID-IGNORE.

    Legal stimulus: from an empty prior state, drive multiple valid candidates,
    invalid candidates and exceptionVec all-zero candidates in one group
    (group 0 io_req_0..3 or group 1 io_req_4..7) in the same cycle with
    distinguishable robIdx ages and payload fields; sample on the rising edge.

    Independent expected (ORA-OLDEST, inferred): within each group the oldest
    valid candidate wins under circular ROB age and same-slot isFormer rules,
    and its vaddr/gpaddr/isForVSnonLeafPTE payload appears at the output after
    T3; invalid, all-zero and unselected candidates do not affect the result.

    Completion condition: for each group sample compare output payload with the
    group winner after T3; confirm unselected candidates have no side effect;
    settle group 0 and group 1 separately with no extra output change in the
    window.
    """
    csr = Csr(priv_dmode=3)

    await env.reset()
    g0 = [
        req(0, robIdx=RobPtr(0, 40, 0), exceptionVec=1 << 3,
            vaddr=0x0000400000000040, gpaddr=0x4000000000000040,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        req(1, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
            vaddr=0x0000100000000010, gpaddr=0x1000000000000010,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
        req(2, robIdx=RobPtr(0, 30, 0), exceptionVec=1 << 3,
            vaddr=0x0000300000000030, gpaddr=0x3000000000000030,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        req(3, robIdx=RobPtr(0, 1, 0), exceptionVec=0,
            vaddr=0x0000010000000001, gpaddr=0x0100000000000001,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1, valid=1),
    ]
    t3, t4 = await concurrent_t3(env, g0, csr)
    win0 = expected_request(g0[1], csr)
    ut_check("M-SEL-GROUP0", expected=[win0, win0], actual=[out(t3), out(t4)])
    ut_check("M-SEL-INVALID-IGNORE", expected=win0, actual=out(t3))

    await env.reset()
    g1 = [
        req(4, robIdx=RobPtr(0, 50, 0), exceptionVec=1 << 3,
            vaddr=0x0000500000000050, gpaddr=0x5000000000000050,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        req(5, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 19,
            vaddr=0x0000200000000020, vaNeedExt=1, isHyper=0),
        req(6, robIdx=RobPtr(0, 2, 0), exceptionVec=1 << 3,
            vaddr=0x0000020000000002, gpaddr=0x0200000000000002,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1, valid=0),
        req(7, robIdx=RobPtr(0, 60, 0), exceptionVec=1 << 23,
            vaddr=0x0000600000000060, gpaddr=0x6000000000000060,
            vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1),
    ]
    t3, t4 = await concurrent_t3(env, g1, csr)
    win1 = expected_request(g1[1], csr)
    ut_check("M-SEL-GROUP1", expected=[win1, win1], actual=[out(t3), out(t4)])
    ut_check("M-SEL-INVALID-IGNORE", expected=win1, actual=out(t3))
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-SEL-CROSS")
@pytest.mark.asyncio
async def test_scenario_sel_cross(env, ut_check):
    """S-SEL-CROSS (EI-SEL-OLDEST, CK-SEL-OLDEST).

    Matrix cells: M-SEL-CROSS-G0WIN, M-SEL-CROSS-G1WIN, M-SEL-ONE-GROUP,
    M-SEL-PAYLOAD-INTEGRITY.

    Legal stimulus: from an empty prior state, drive at least one valid
    candidate in each group (or only one group) in the same cycle with
    distinguishable robIdx and payload values; sample on the rising edge.

    Independent expected (ORA-OLDEST, inferred): s2 selects the older of the two
    group winners and passes its full payload to the output; with only one valid
    group the single group winner is selected and the empty group contributes no
    candidate; output fields come from the same candidate without mixing and
    appear after T3.

    Completion condition: compare both cross-group directions and one-group
    samples after T3; confirm empty group and unselected candidates have no side
    effect; no extra output change in the window.
    """
    csr = Csr(priv_dmode=3)

    await env.reset()
    c1 = [
        req(1, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
            vaddr=0x0000100000000011, gpaddr=0x1111000000000011,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
        req(2, robIdx=RobPtr(0, 40, 0), exceptionVec=1 << 3,
            vaddr=0x0000400000000022, gpaddr=0x2222000000000022,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        req(4, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
            vaddr=0x0000200000000033, gpaddr=0x3333000000000033,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
        req(5, robIdx=RobPtr(0, 30, 0), exceptionVec=1 << 19,
            vaddr=0x0000300000000044),
    ]
    t3a, t4a = await concurrent_t3(env, c1, csr)
    win_a = expected_request(c1[0], csr)
    ut_check("M-SEL-CROSS-G0WIN", expected=[win_a, win_a], actual=[out(t3a), out(t4a)])

    await env.reset()
    c2 = [
        req(0, robIdx=RobPtr(0, 50, 0), exceptionVec=1 << 3,
            vaddr=0x0000500000000055, gpaddr=0x5555000000000055,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        req(3, robIdx=RobPtr(0, 60, 0), exceptionVec=1 << 3,
            vaddr=0x0000600000000066, gpaddr=0x6666000000000066,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
        req(4, robIdx=RobPtr(0, 15, 0), exceptionVec=1 << 3,
            vaddr=0x0000150000000077, gpaddr=0x7777000000000077,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
        req(7, robIdx=RobPtr(0, 25, 0), exceptionVec=1 << 23,
            vaddr=0x0000250000000088, gpaddr=0x8888000000000088,
            isForVSnonLeafPTE=0),
    ]
    t3b, t4b = await concurrent_t3(env, c2, csr)
    win_b = expected_request(c2[2], csr)
    ut_check("M-SEL-CROSS-G1WIN", expected=[win_b, win_b], actual=[out(t3b), out(t4b)])
    ut_check(
        "M-SEL-PAYLOAD-INTEGRITY",
        expected=[win_a, win_b],
        actual=[out(t3a), out(t3b)],
    )

    await env.reset()
    c3 = [
        req(2, robIdx=RobPtr(0, 30, 0), exceptionVec=1 << 3,
            vaddr=0x0000300000000099, gpaddr=0x9999000000000099,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
        req(4, robIdx=RobPtr(0, 1, 0), exceptionVec=1 << 3,
            vaddr=0x0000010000000001, gpaddr=0x0101000000000001,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0, valid=0),
        req(5, robIdx=RobPtr(0, 2, 0), exceptionVec=0,
            vaddr=0x0000020000000002, vaNeedExt=1, isHyper=0),
    ]
    t3c, t4c = await concurrent_t3(env, c3, csr)
    win_c = expected_request(c3[0], csr)
    ut_check("M-SEL-ONE-GROUP", expected=[win_c, win_c], actual=[out(t3c), out(t4c)])

    await env.reset()
    c4 = [
        req(6, robIdx=RobPtr(0, 12, 0), exceptionVec=1 << 21,
            vaddr=0x0000120000000012, gpaddr=0x1212000000000012,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        req(1, robIdx=RobPtr(0, 1, 0), exceptionVec=1 << 3,
            vaddr=0x0000010000000001, gpaddr=0x1010000000000001,
            vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1, valid=0),
    ]
    t3d, t4d = await concurrent_t3(env, c4, csr)
    win_d = expected_request(c4[0], csr)
    ut_check("M-SEL-ONE-GROUP", expected=[win_d, win_d], actual=[out(t3d), out(t4d)])
    ut_check(
        "M-SEL-PAYLOAD-INTEGRITY",
        expected=[win_c, win_d],
        actual=[out(t3c), out(t3d)],
    )
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-SEL-AGE-BOUNDARY")
@pytest.mark.asyncio
async def test_scenario_sel_age_boundary(env, ut_check):
    """S-SEL-AGE-BOUNDARY (EI-SEL-OLDEST, CK-SEL-OLDEST).

    Matrix cells: M-SEL-AGE-WRAP-VALUE, M-SEL-AGE-FLAG-DIFF, M-SEL-AGE-ISFORMER;
    gap: M-SEL-AGE-ORACLE-OPEN.

    Legal stimulus: drive same-group and cross-group paired candidates: same
    flag value 0 vs 255, different flag value 254 vs 1, same flag/value with
    different isFormer, and same-slot same flag/value in different port order;
    payloads are distinguishable; sample on the rising edge.

    Independent expected (ORA-OLDEST circular age/isFormer model plus naive
    comparison counterexample, inferred/open): the winner matches the circular
    ROB age and isFormer model; boundary pairs give the opposite winner under a
    naive unsigned comparison, proving discrimination; selected payload appears
    intact after T3.

    Completion condition: compare each boundary pair winner payload after T3 and
    record the naive-algorithm counterexample difference; keep missing
    independent RobPtr ordering contract as gap.
    """
    csr = Csr(priv_dmode=3)

    async def run_pair(mid, rob0, rob1, *, naive_differs=False):
        await env.reset()
        r0 = req(0, robIdx=rob0, exceptionVec=1 << 3,
                 vaddr=0x0000A00000000001, gpaddr=0xA000000000000001,
                 vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
        r1 = req(1, robIdx=rob1, exceptionVec=1 << 3,
                 vaddr=0x0000B00000000002, gpaddr=0xB000000000000002,
                 vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0)
        win0 = older(rob0, rob1)
        win1 = older(rob1, rob0)
        assert win0 != win1 or (not win0 and not win1)
        if naive_differs:
            naive0 = rob0.value < rob1.value
            assert naive0 != win0, (rob0, rob1, win0, naive0)
        winner_req = r0 if win0 else r1
        win_exp = expected_request(winner_req, csr)
        lose_exp = expected_request(r1 if win0 else r0, csr)
        assert win_exp != lose_exp
        t3, t4 = await concurrent_t3(env, [r0, r1], csr)
        ut_check(mid, expected=[win_exp, win_exp], actual=[out(t3), out(t4)])

    await run_pair("M-SEL-AGE-WRAP-VALUE", RobPtr(0, 0, 0), RobPtr(0, 255, 0))
    await run_pair("M-SEL-AGE-WRAP-VALUE", RobPtr(0, 255, 0), RobPtr(0, 0, 0))
    await run_pair("M-SEL-AGE-WRAP-VALUE", RobPtr(0, 1, 0), RobPtr(0, 254, 0))
    await run_pair("M-SEL-AGE-FLAG-DIFF", RobPtr(0, 20, 0), RobPtr(1, 10, 0),
                   naive_differs=True)
    await run_pair("M-SEL-AGE-FLAG-DIFF", RobPtr(1, 10, 0), RobPtr(0, 20, 0),
                   naive_differs=True)
    await run_pair("M-SEL-AGE-FLAG-DIFF", RobPtr(0, 254, 0), RobPtr(1, 1, 0),
                   naive_differs=True)
    await run_pair("M-SEL-AGE-FLAG-DIFF", RobPtr(1, 1, 0), RobPtr(0, 254, 0),
                   naive_differs=True)
    await run_pair("M-SEL-AGE-ISFORMER", RobPtr(0, 20, 1), RobPtr(0, 20, 0))
    await run_pair("M-SEL-AGE-ISFORMER", RobPtr(0, 20, 0), RobPtr(0, 20, 1))
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-TIE-SAME-GROUP")
@pytest.mark.asyncio
async def test_scenario_tie_same_group(env, ut_check):
    """S-TIE-SAME-GROUP (EI-SEL-TIE, CK-SEL-TIE).

    Matrix cells: M-TIE-GROUP-PAYLOAD; gap: M-TIE-GROUP-ORDER-OPEN.

    Legal stimulus: from an empty prior state, drive two same-group ports in the
    same cycle with identical robIdx_flag/value/isFormer but distinguishable
    vaddr/gpaddr/isForVSnonLeafPTE; do not drive the nonexistent uopIdx; sample
    on the rising edge and repeat the identical sample.

    Independent expected (ORA-TIE payload integrity/repeat invariants, open):
    the three output fields come entirely from one selected candidate without
    mixing; repeated samples choose stably; which port wins a tie is recorded as
    RTL-observed behavior and is not a correctness criterion.

    Completion condition: after T3 check output equals one candidate's complete
    payload and is repeat-stable; keep tie winner order and uopIdx observation
    gaps explicit.
    """
    csr = Csr(priv_dmode=3)
    rob = RobPtr(0, 30, 0)

    async def run_once():
        await env.reset()
        pair = [
            req(0, robIdx=rob, exceptionVec=1 << 3,
                vaddr=0x0000A10000000300, gpaddr=0xA100000000000300,
                vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
            req(1, robIdx=rob, exceptionVec=1 << 3,
                vaddr=0x0000B20000000300, gpaddr=0xB200000000000300,
                vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        ]
        t3, t4 = await concurrent_t3(env, pair, csr)
        return out(t3), out(t4), expected_request(pair[0], csr), expected_request(pair[1], csr)

    first = await run_once()
    second = await run_once()
    exp_a, exp_b = first[2], first[3]
    assert exp_a != exp_b

    def owner(snap):
        if snap == exp_a:
            return "A"
        if snap == exp_b:
            return "B"
        return "MIXED"

    ok_owner = owner(first[0]) in ("A", "B") and owner(second[0]) in ("A", "B")
    ut_check(
        "M-TIE-GROUP-PAYLOAD",
        expected={"complete_payload_from_one_candidate": True, "repeat_stable": True},
        actual={
            "complete_payload_from_one_candidate": ok_owner,
            "repeat_stable": first[0] == second[0] and first[1] == second[1],
        },
    )
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-TIE-CROSS-GROUP")
@pytest.mark.asyncio
async def test_scenario_tie_cross_group(env, ut_check):
    """S-TIE-CROSS-GROUP (EI-SEL-TIE, CK-SEL-TIE).

    Matrix cells: M-TIE-CROSS-PAYLOAD; gaps: M-TIE-CROSS-ORDER-OPEN,
    M-TIE-UOPIDX-OPEN.

    Legal stimulus: from an empty prior state, drive one candidate in group 0
    and one in group 1 in the same cycle with identical
    robIdx_flag/value/isFormer but distinguishable payload; sample on the rising
    edge and repeat the identical sample.

    Independent expected (ORA-TIE payload integrity invariant, open): output
    fields come entirely from one selected candidate without mixing and repeated
    samples are stable; cross-group tie priority and uopIdx order are not
    correctness criteria.

    Completion condition: after T3 check payload integrity and repeat stability
    for each cross-group tie sample; keep group priority and uopIdx gaps.
    """
    csr = Csr(priv_dmode=3)
    rob = RobPtr(0, 30, 0)

    async def run_once():
        await env.reset()
        pair = [
            req(0, robIdx=rob, exceptionVec=1 << 3,
                vaddr=0x0000A10000000300, gpaddr=0xA100000000000300,
                vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1),
            req(4, robIdx=rob, exceptionVec=1 << 3,
                vaddr=0x0000B20000000300, gpaddr=0xB200000000000300,
                vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        ]
        t3, t4 = await concurrent_t3(env, pair, csr)
        return out(t3), out(t4), expected_request(pair[0], csr), expected_request(pair[1], csr)

    first = await run_once()
    second = await run_once()
    exp_a, exp_b = first[2], first[3]
    assert exp_a != exp_b

    def owner(snap):
        if snap == exp_a:
            return "A"
        if snap == exp_b:
            return "B"
        return "MIXED"

    ok_owner = owner(first[0]) in ("A", "B") and owner(second[0]) in ("A", "B")
    ut_check(
        "M-TIE-CROSS-PAYLOAD",
        expected={"complete_payload_from_one_candidate": True, "repeat_stable": True},
        actual={
            "complete_payload_from_one_candidate": ok_owner,
            "repeat_stable": first[0] == second[0] and first[1] == second[1],
        },
    )
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-HIST-REPLACE-HOLD")
@pytest.mark.asyncio
async def test_scenario_hist_replace_hold(env, ut_check):
    """S-HIST-REPLACE-HOLD (EI-HIST-UPDATE, CK-HIST-UPDATE).

    Matrix cells: M-HIST-FIRST-LOAD, M-HIST-REPLACE-OLDER, M-HIST-HOLD-NEWER,
    M-HIST-IDLE-HOLD, M-HIST-REPLACE-PAYLOAD.

    Legal stimulus: drive a per-cycle sequence of idle cycle, first valid
    candidate, older candidate after currentValid=1, newer candidate, and a
    candidate with the same robIdx and isFormer; give each candidate a
    distinguishable payload; sample each rising edge with legal levels.

    Independent expected (ORA-HIST, inferred): currentValid=0 loads the first
    outValid=1 candidate into currentExcp and sets currentValid=1; with
    currentValid=1 only a strictly older outValid=1 candidate replaces while
    newer/same-identity candidates hold; idle cycles hold; replacement updates
    all payload fields and is visible after the update edge.

    Completion condition: check replace/hold after every rising edge and confirm
    no extra output change; settle each history event by cycle; keep
    currentValid internal state and same-identity priority gaps explicit.
    """
    await env.reset()
    csr = Csr(satp_mode=8, priv_dmode=0)  # Sv39 sign-extend

    cand_a = req(0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3,
                 vaddr=0x0000000012345678, gpaddr=0x1111111111111111,
                 vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=0)
    acc, snap_a = await single_sample(env, cand_a, csr=csr)
    assert acc.accepted is True
    exp_a = expected_request(cand_a, csr)
    ut_check("M-HIST-FIRST-LOAD", expected=exp_a, actual=out(snap_a))

    t_idle = await env.idle(1)
    ut_check("M-HIST-IDLE-HOLD", expected=exp_a, actual=out(t_idle))

    cand_newer = req(1, robIdx=RobPtr(0, 150, 0), exceptionVec=1 << 3,
                     vaddr=(1 << 47) | 0x2222, gpaddr=0x2222222222222222,
                     vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    acc, snap_newer = await single_sample(env, cand_newer, csr=csr)
    assert acc.accepted is True
    ut_check("M-HIST-HOLD-NEWER", expected=exp_a, actual=out(snap_newer))

    cand_same = req(2, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3,
                    vaddr=(1 << 47) | 0x3333, gpaddr=0x3333333333333333,
                    vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    acc, snap_same = await single_sample(env, cand_same, csr=csr)
    assert acc.accepted is True
    ut_check("M-HIST-HOLD-NEWER", expected=exp_a, actual=out(snap_same))

    cand_older = req(3, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
                     vaddr=(1 << 47) | 0x4444, gpaddr=0x4444444444444444,
                     vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    acc, snap_older = await single_sample(env, cand_older, csr=csr)
    assert acc.accepted is True
    exp_older = expected_request(cand_older, csr)
    assert exp_older["vaddr"] != cand_older.vaddr
    ut_check("M-HIST-REPLACE-OLDER", expected=exp_older, actual=out(snap_older))
    ut_check("M-HIST-REPLACE-PAYLOAD", expected=exp_older, actual=out(snap_older))

    t_hold = await env.idle(1)
    ut_check("M-HIST-REPLACE-OLDER", expected=exp_older, actual=out(t_hold))
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-HIST-CLEAR-LOAD")
@pytest.mark.asyncio
async def test_scenario_hist_clear_load(env, ut_check):
    """S-HIST-CLEAR-LOAD (EI-HIST-UPDATE, CK-HIST-UPDATE).

    Matrix cells: M-HIST-CLEAR-THEN-NOOUT-LOAD; gaps:
    M-HIST-CLEAR-STATUS-OBS, M-HIST-NOOUT-LOAD-OPEN.

    Legal stimulus: first load a known candidate to establish currentExcp, then
    have the redirect producer hit current while driving no new valid candidate,
    followed by several idle cycles; sample on each rising edge.

    Independent expected (ORA-HIST + ORA-FLUSH including s2 history pipeline,
    inferred/open): current hit by redirect with outValid=0 holds currentExcp
    and clears currentValid; after clearing, even with outValid=0, subsequent
    rising edges load the s2 selection output into currentExcp so the output
    changes according to the predictable s2 history; record this load semantics
    only as model behavior until an independent contract confirms it.

    Completion condition: check hold or predictable s2-history load at the clear
    edge and following idle cycles; keep currentValid internal-state and
    no-outValid load contract gaps explicit.
    """
    await env.reset()
    csr = Csr(priv_dmode=3)

    base = req(0, robIdx=RobPtr(0, 50, 0), exceptionVec=1 << 3,
               vaddr=0x0000123400000050, gpaddr=0x5555555555550050,
               vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    acc, snap_base = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    base_exp = expected_request(base, csr)
    assert out(snap_base) == base_exp

    # Drive an invalid request carrying a distinctive payload; its bits travel
    # into s1/s2 without becoming a valid candidate.
    p_req = req(7, robIdx=RobPtr(0, 150, 0), exceptionVec=1 << 3,
                vaddr=0x0000666600000077, gpaddr=0x7777777777770077,
                isForVSnonLeafPTE=1, valid=0)
    c0 = await env.drive_cycle(CycleInput(requests=(p_req,), redirect=Redirect(), csr=csr))
    hit_current = Redirect(valid=1, level=1, robIdx=RobPtr(0, 50, 0))
    c1 = await env.drive_cycle(CycleInput(requests=(), redirect=hit_current, csr=csr))
    c2 = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    c3 = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))

    p_exp = expected_request(p_req, csr)
    zero_exp = {"vaddr": 0, "gpaddr": 0, "isForVSnonLeafPTE": 0}
    assert p_exp != base_exp and p_exp != zero_exp
    ut_check(
        "M-HIST-CLEAR-THEN-NOOUT-LOAD",
        expected=[base_exp, base_exp, p_exp, zero_exp],
        actual=[out(c0), out(c1), out(c2), out(c3)],
    )
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-HIST-REDIRECT-CONFLICT")
@pytest.mark.asyncio
async def test_scenario_hist_redirect_conflict(env, ut_check):
    """S-HIST-REDIRECT-CONFLICT (EI-HIST-UPDATE, CK-HIST-UPDATE).

    Matrix cells: M-HIST-CLEAR-HIT-NOOUT, M-HIST-HIT-WITH-OUT;
    gap: M-HIST-CONFLICT-OPEN.

    Legal stimulus: establish currentValid=1 history, then have the redirect
    producer hit currentExcp in the same cycle under three cases: no new valid
    candidate, a new older candidate, and a new newer candidate; sample on the
    rising edge.

    Independent expected (ORA-HIST + ORA-FLUSH, inferred): redirect hits current
    with outValid=0 holds output and clears currentValid; redirect hits current
    with outValid=1 keeps currentValid and the oldest rule decides replacement
    or hold; flushed candidates never become the selected result.

    Completion condition: for each conflict combination check output hold/update
    at the conflict edge and next 2 cycles; keep same-cycle priority and
    currentValid observation gaps explicit.
    """
    csr = Csr(priv_dmode=3)
    zero_exp = {"vaddr": 0, "gpaddr": 0, "isForVSnonLeafPTE": 0}
    base = req(0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3,
               vaddr=0x0000123400000064, gpaddr=0x6666666666660064,
               vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0)

    await env.reset()
    acc, _ = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    base_exp = expected_request(base, csr)
    hit_current = Redirect(valid=1, level=1, robIdx=RobPtr(0, 100, 0))
    c1 = await env.drive_cycle(CycleInput(requests=(), redirect=hit_current, csr=csr))
    c2 = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    c3 = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    ut_check(
        "M-HIST-CLEAR-HIT-NOOUT",
        expected=[base_exp, zero_exp, zero_exp],
        actual=[out(c1), out(c2), out(c3)],
    )

    await env.reset()
    acc, _ = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    candidate = req(1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
                    vaddr=0x0000123400000014, gpaddr=0x7777777777770014,
                    vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    handle = env.issue_request(candidate, csr=csr, redirect=Redirect())
    acc2 = await env.wait_accepted(handle)
    assert acc2.accepted is True
    await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    t3 = await env.drive_cycle(CycleInput(requests=(), redirect=hit_current, csr=csr))
    await env.wait_response(handle)
    t4 = await env.idle(1)
    cand_exp = expected_request(candidate, csr)
    ut_check(
        "M-HIST-HIT-WITH-OUT",
        expected=[cand_exp, cand_exp],
        actual=[out(t3), out(t4)],
    )
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-RESET-PULSE")
@pytest.mark.asyncio
async def test_scenario_reset_pulse(env, ut_check):
    """S-RESET-PULSE (EI-RESET, CK-RESET).

    Matrix cells: M-RESET-FIRST-CANDIDATE; gaps: M-RESET-CURRENT-VALID-OBS,
    M-RESET-UNINIT-OUTPUT, M-RESET-CANCEL-BOUNDARY.

    Legal stimulus: assert high-active reset over known history covering clock-
    edge hold and short pulse; after release keep idle cycles then inject the
    first legal request candidate; drive io_req_i_* with legal levels.

    Independent expected (ORA-RESET structure fact + ORA-ADMIT/ORA-HIST, open):
    reset asynchronously clears only currentValid; currentExcp/s1/s2 have no
    reset branch so output during reset and before the first legal candidate
    depends on uninitialized/held registers and has no fixed expectation; after
    the first legal candidate the 3-cycle pipeline load is observed on outputs.

    Completion condition: during reset and before the first candidate record
    outputs and build macro without judging false expectations; after the first
    candidate check admission/history model after T3; keep reset cancellation
    boundary and uninitialized expectation gaps explicit.
    """
    csr = Csr(priv_dmode=3)
    await env.reset()
    old = req(0, robIdx=RobPtr(0, 50, 0), exceptionVec=1 << 3,
              vaddr=0x0000500000000050, gpaddr=0x5050000000000050,
              vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    acc, snap_old = await single_sample(env, old, csr=csr)
    assert acc.accepted is True
    old_exp = expected_request(old, csr)
    assert out(snap_old) == old_exp

    await env.set_reset_async(1)
    await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr, reset=1), check=False)
    await env.set_reset_async(0)
    await env.idle(2, check=False)

    first = req(1, robIdx=RobPtr(0, 150, 0), exceptionVec=1 << 3,
                vaddr=0x0000150000000150, gpaddr=0x1515000000000150,
                vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0)
    first_exp = expected_request(first, csr)
    assert first_exp != old_exp
    await env.drive_cycle(CycleInput(requests=(first,), redirect=Redirect(), csr=csr), check=False)
    await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr), check=False)
    t3 = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr), check=False)
    ut_check("M-RESET-FIRST-CANDIDATE", expected=first_exp, actual=out(t3))
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-RESET-ASYNC")
@pytest.mark.asyncio
async def test_scenario_reset_async(env, ut_check):
    """S-RESET-ASYNC (EI-RESET, CK-RESET).

    Matrix cells: M-RESET-ASYNC-CONTROL; gaps: M-RESET-ASYNC-OBS,
    M-RESET-MACRO-CONF.

    Legal stimulus: load an old currentExcp; between two clock rising edges
    asynchronously assert and release reset; then inject a newer robIdx
    candidate; run a separate no-reset control sequence injecting the same newer
    candidate; sample inputs on following rising edges.

    Independent expected (ORA-RESET + ORA-HIST, inferred/open): asynchronous
    reset between edges clears currentValid so the later newer candidate can
    overwrite the old currentExcp and appear at output; in the no-reset control
    the newer candidate keeps the old currentExcp; the two results distinguish
    the async reset effect.

    Completion condition: compare output after T3 with the control sequence;
    keep async assertion edge unobservability and reset/init macro configuration
    gaps explicit.
    """
    csr = Csr(priv_dmode=3)
    old = req(0, robIdx=RobPtr(0, 50, 0), exceptionVec=1 << 3,
              vaddr=0x0000500000000050, gpaddr=0x6060000000000050,
              vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    newer = req(1, robIdx=RobPtr(0, 150, 0), exceptionVec=1 << 3,
                vaddr=0x0000150000000150, gpaddr=0x7070000000000150,
                vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0)
    old_exp = expected_request(old, csr)
    new_exp = expected_request(newer, csr)
    assert old_exp != new_exp

    async def run_case(do_reset):
        await env.reset()
        acc, _ = await single_sample(env, old, csr=csr)
        assert acc.accepted is True
        if do_reset:
            await env.set_reset_async(1)
            await env.set_reset_async(0)
        await env.drive_cycle(CycleInput(requests=(newer,), redirect=Redirect(), csr=csr), check=False)
        await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr), check=False)
        t3 = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr), check=False)
        return out(t3)

    reset_t3 = await run_case(True)
    control_t3 = await run_case(False)
    assert reset_t3 != control_t3
    ut_check(
        "M-RESET-ASYNC-CONTROL",
        expected={"with_async_reset": new_exp, "no_reset_control": old_exp},
        actual={"with_async_reset": reset_t3, "no_reset_control": control_t3},
    )
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-VA-MODE-SWEEP")
@pytest.mark.asyncio
async def test_scenario_va_mode_sweep(env, ut_check):
    """S-VA-MODE-SWEEP (EI-VA-EXT, CK-VA-EXT).

    Matrix cells: M-VA-DIRECT-PASS, M-VA-BARE, M-VA-SV39, M-VA-SV48,
    M-VA-SV39X4, M-VA-SV48X4, M-VA-MODE-PRIORITY, M-VA-COMBINATIONAL;
    gap: M-VA-ORACLE-OPEN.

    Legal stimulus: first load a candidate with fixed vaddr/vaNeedExt; drive
    io_fromCsr_* with legal satp_mode/vsatp_mode/hgatp_mode 0/8/9, priv_virt,
    priv_dmode and isHyper covering non-virtual dmode==3 Bare, non-virtual satp
    0/8/9, virtual vsatp 8/9, virtual vsatp=0 with hgatp 0/8/9, and
    vaNeedExt=0 pass-through; read after combinational settle without waiting
    for a clock edge.

    Independent expected (ORA-VA independent expansion formula, inferred/open):
    vaNeedExt=0 passes all 64 vaddr bits through; vaNeedExt=1 uses
    isVirt=(priv_virt|isHyper) and the selected mode for Bare zero-extend
    vaddr[47:0], Sv39 sign-extend vaddr[38:0], Sv48 sign-extend vaddr[47:0],
    Sv39x4 zero-extend vaddr[40:0], Sv48x4 zero-extend vaddr[49:0]; modes are
    mutually exclusive; CSR or currentExcp changes change vaddr in the same
    combinational evaluation.

    Completion condition: for every legal mode/path sample compare all 64 bits
    of io_exceptionInfo_vaddr after combinational settle; confirm
    gpaddr/isForVSnonLeafPTE do not change with CSR; keep illegal-mode gap.
    """
    ids = (
        "M-VA-DIRECT-PASS", "M-VA-BARE", "M-VA-SV39", "M-VA-SV48",
        "M-VA-SV39X4", "M-VA-SV48X4", "M-VA-MODE-PRIORITY",
        "M-VA-COMBINATIONAL",
    )
    exp_lists = {mid: [] for mid in ids}
    act_lists = {mid: [] for mid in ids}

    def record(mid, exp, act):
        exp_lists[mid].append(exp)
        act_lists[mid].append(act)

    # Direct-pass candidate: vaNeedExt=0 keeps all 64 bits regardless of CSR.
    direct_vaddr = (1 << 63) | (1 << 55) | (1 << 49) | (1 << 47) | (1 << 38) | 0x7788
    await env.reset()
    direct = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
                 vaddr=direct_vaddr, gpaddr=0x1020304050607080,
                 vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1)
    acc, snap0 = await single_sample(env, direct, csr=Csr())
    assert acc.accepted is True
    direct_payload = effective_payload(direct)
    for idx, csr in enumerate((Csr(), Csr(satp_mode=8), Csr(satp_mode=9),
                               Csr(priv_virt=1, vsatp_mode=9))):
        snap = snap0 if idx == 0 else await env.apply_csr(csr, check=True)
        exp = expected_payload(direct_payload, csr)
        assert exp["vaddr"] == direct_vaddr
        record("M-VA-DIRECT-PASS", exp, out(snap))

    # vaNeedExt=1 non-hyper candidate across all legal CSR paths.
    vaddr_v = ((1 << 63) | (1 << 52) | (1 << 49) | (1 << 48) | (1 << 47)
               | (1 << 40) | (1 << 39) | (1 << 38) | 0x1F2E)
    await env.reset()
    cand_v = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
                 vaddr=vaddr_v, gpaddr=0x2233445566778899,
                 vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    v_payload = effective_payload(cand_v)
    v_scans = [
        (Csr(priv_dmode=3), ["M-VA-BARE", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_dmode=3, satp_mode=8), ["M-VA-BARE", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_dmode=0, satp_mode=0), ["M-VA-BARE", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_dmode=0, satp_mode=8), ["M-VA-SV39"]),
        (Csr(priv_dmode=0, satp_mode=9), ["M-VA-SV48"]),
        (Csr(priv_virt=1, vsatp_mode=8), ["M-VA-SV39", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_virt=1, vsatp_mode=9), ["M-VA-SV48", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=0), ["M-VA-BARE", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=8), ["M-VA-SV39X4", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=9), ["M-VA-SV48X4", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_virt=1, vsatp_mode=8, hgatp_mode=9), ["M-VA-SV39", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_virt=1, vsatp_mode=9, hgatp_mode=8), ["M-VA-SV48", "M-VA-MODE-PRIORITY"]),
    ]
    acc, snap0 = await single_sample(env, cand_v, csr=v_scans[0][0])
    assert acc.accepted is True
    cycles_before = env.model.cycle_count
    comb_exp = []
    comb_act = []
    for idx, (csr, mids) in enumerate(v_scans):
        snap = snap0 if idx == 0 else await env.apply_csr(csr, check=True)
        exp = expected_payload(v_payload, csr)
        act = out(snap)
        for mid in mids:
            record(mid, exp, act)
        comb_exp.append({"vaddr": exp["vaddr"]})
        comb_act.append({"vaddr": act["vaddr"]})
    assert env.model.cycle_count == cycles_before

    # isHyper=1 candidate selects the virtual CSR path even with priv_virt=0.
    vaddr_h = (1 << 53) | (1 << 48) | (1 << 41) | (1 << 37) | 0x2D3C
    await env.reset()
    cand_h = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
                 vaddr=vaddr_h, gpaddr=0x33445566778899AA,
                 vaNeedExt=1, isHyper=1, isForVSnonLeafPTE=0)
    h_payload = effective_payload(cand_h)
    h_scans = [
        (Csr(priv_dmode=3, priv_virt=0, vsatp_mode=0, hgatp_mode=0),
         ["M-VA-BARE", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_dmode=3, priv_virt=0, vsatp_mode=8),
         ["M-VA-SV39", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_dmode=3, priv_virt=0, vsatp_mode=9),
         ["M-VA-SV48", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_virt=0, vsatp_mode=0, hgatp_mode=8),
         ["M-VA-SV39X4", "M-VA-MODE-PRIORITY"]),
        (Csr(priv_virt=0, vsatp_mode=0, hgatp_mode=9),
         ["M-VA-SV48X4", "M-VA-MODE-PRIORITY"]),
    ]
    acc, snap0 = await single_sample(env, cand_h, csr=h_scans[0][0])
    assert acc.accepted is True
    cycles_before = env.model.cycle_count
    for idx, (csr, mids) in enumerate(h_scans):
        snap = snap0 if idx == 0 else await env.apply_csr(csr, check=True)
        exp = expected_payload(h_payload, csr)
        act = out(snap)
        for mid in mids:
            record(mid, exp, act)
    assert env.model.cycle_count == cycles_before

    assert len({e["vaddr"] for e in exp_lists["M-VA-SV39"]}) >= 1
    exp_lists["M-VA-COMBINATIONAL"] = comb_exp
    act_lists["M-VA-COMBINATIONAL"] = comb_act
    assert len({e["vaddr"] for e in comb_exp}) >= 3
    for mid in ids:
        assert exp_lists[mid], mid
        ut_check(mid, expected=exp_lists[mid], actual=act_lists[mid])
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-VA-BOUNDARY")
@pytest.mark.asyncio
async def test_scenario_va_boundary(env, ut_check):
    """S-VA-BOUNDARY (EI-VA-EXT, CK-VA-EXT).

    Matrix cells: M-VA-BOUNDARY-WIDTH, M-VA-BOUNDARY-SIGN, M-VA-HIGH-BITS.

    Legal stimulus: load vaddr candidates containing bit38/40/47/49/63 boundary
    values and high nonzero bits; fix CSR at each corresponding legal mode
    (Bare/Sv39/Sv48/Sv39x4/Sv48x4); read after combinational settle without
    waiting for a clock edge.

    Independent expected (ORA-VA formula, inferred/open): each mode correctly
    preserves/extends at its truncation boundary (Bare low 48 zero-extended;
    Sv39 low 39 sign-extended; Sv48 low 48 sign-extended; Sv39x4 low 41
    zero-extended; Sv48x4 low 50 zero-extended); sign bit 0/1 fills the upper
    bits in the correct direction; pass-through mode preserves all 64 bits.

    Completion condition: for each mode and boundary sample compare the full
    64-bit output covering sign bit 0/1 and high nonzero bits; do not confuse
    zero and sign extension; keep independent contract gap explicit.
    """
    v_high = (1 << 63) | (1 << 62) | (1 << 50) | (1 << 49) | (1 << 41) | (1 << 33) | 0x55AA
    modes = [
        ("Bare", Csr(priv_dmode=3)),
        ("Sv39", Csr(satp_mode=8, priv_dmode=0)),
        ("Sv48", Csr(satp_mode=9, priv_dmode=0)),
        ("Sv39x4", Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=8)),
        ("Sv48x4", Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=9)),
    ]
    vectors = [
        ((1 << 63) | (1 << 49) | (1 << 47) | (1 << 40) | (1 << 38) | (1 << 36) | 0x1234, True),
        ((1 << 63) | (1 << 49) | (1 << 40) | (1 << 36) | 0x4321, True),
        (v_high, False),
    ]
    ids = ("M-VA-BOUNDARY-WIDTH", "M-VA-BOUNDARY-SIGN", "M-VA-HIGH-BITS")
    exp_lists = {mid: [] for mid in ids}
    act_lists = {mid: [] for mid in ids}

    def record(mid, exp, act):
        exp_lists[mid].append(exp)
        act_lists[mid].append(act)

    for vaddr_val, sign_cell in vectors:
        await env.reset()
        cand = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
                   vaddr=vaddr_val, gpaddr=0x147258369ABCDEF0,
                   vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
        payload = effective_payload(cand)
        acc, snap0 = await single_sample(env, cand, csr=modes[0][1])
        assert acc.accepted is True
        for idx, (mname, mcsr) in enumerate(modes):
            snap = snap0 if idx == 0 else await env.apply_csr(mcsr, check=True)
            exp = expected_payload(payload, mcsr)
            act = out(snap)
            record("M-VA-BOUNDARY-WIDTH", exp, act)
            if sign_cell and mname in ("Sv39", "Sv48"):
                record("M-VA-BOUNDARY-SIGN", exp, act)
            if vaddr_val == v_high:
                record("M-VA-HIGH-BITS", exp, act)

    # Direct pass-through preserves all 64 bits including high nonzero bits.
    await env.reset()
    direct = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
                 vaddr=v_high, gpaddr=0x147258369ABCDEF0,
                 vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1)
    payload = effective_payload(direct)
    acc, snap0 = await single_sample(env, direct, csr=Csr())
    assert acc.accepted is True
    for idx, mcsr in enumerate((Csr(), Csr(satp_mode=8, priv_dmode=0),
                                Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=9))):
        snap = snap0 if idx == 0 else await env.apply_csr(mcsr, check=True)
        exp = expected_payload(payload, mcsr)
        assert exp["vaddr"] == v_high
        record("M-VA-HIGH-BITS", exp, out(snap))

    assert len({e["vaddr"] for e in exp_lists["M-VA-BOUNDARY-WIDTH"]}) >= 4
    assert len({e["vaddr"] for e in exp_lists["M-VA-BOUNDARY-SIGN"]}) >= 2
    assert len({e["vaddr"] for e in exp_lists["M-VA-HIGH-BITS"]}) >= 3
    for mid in ids:
        ut_check(mid, expected=exp_lists[mid], actual=act_lists[mid])
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-VA-INVALID-CSR")
@pytest.mark.asyncio
async def test_scenario_va_invalid_csr(env, ut_check):
    """S-VA-INVALID-CSR (EI-VA-EXT, CK-VA-EXT).

    Matrix cells: M-VA-INVALID-PASSTHRU-STABLE; gaps: M-VA-INVALID-MODE,
    M-VA-INVALID-COMBINATION.

    Legal stimulus: drive satp/vsatp/hgatp with illegal encodings outside 0/8/9
    together with legal priv_virt/priv_dmode/isHyper; keep currentExcp fixed;
    read after combinational settle without waiting for a clock edge.

    Independent expected (ORA-PASS isolation invariant plus no illegal-encoding
    contract, open): illegal-mode semantics are unconfirmed so vaddr correctness
    is not judged; require gpaddr/isForVSnonLeafPTE to remain pass-through
    stable and vaddr observations repeatable for the same input.

    Completion condition: record vaddr observations and pass-through stability
    under illegal encodings; keep illegal-mode semantics/priority gap explicit;
    never treat RTL output 0 as a confirmed oracle.
    """
    await env.reset()
    csr_legal = Csr(satp_mode=8, priv_dmode=0)
    request = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
                  vaddr=(1 << 49) | (1 << 47) | (1 << 40) | (1 << 38) | 0x2468,
                  gpaddr=0x13579BDF2468ACE0, vaNeedExt=1, isHyper=0,
                  isForVSnonLeafPTE=1)
    acc, snap0 = await single_sample(env, request, csr=csr_legal)
    assert acc.accepted is True
    payload = effective_payload(request)
    exp_passthru = {
        "gpaddr": payload.gpaddr,
        "isForVSnonLeafPTE": int(payload.isForVSnonLeafPTE),
    }
    assert out(snap0)["gpaddr"] == exp_passthru["gpaddr"]
    illegal_csrs = [
        Csr(satp_mode=1, priv_dmode=0),
        Csr(satp_mode=7, priv_dmode=2),
        Csr(satp_mode=10, priv_dmode=0),
        Csr(satp_mode=15, priv_dmode=1),
        Csr(priv_virt=1, vsatp_mode=1),
        Csr(priv_virt=1, vsatp_mode=7),
        Csr(priv_virt=1, vsatp_mode=15),
        Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=1),
        Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=7),
        Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=15),
    ]
    expected = []
    actual = []
    for csr in illegal_csrs:
        s1 = await env.apply_csr(csr, check=False)
        s2 = await env.apply_csr(csr, check=False)
        expected.append({
            "gpaddr": exp_passthru["gpaddr"],
            "isForVSnonLeafPTE": exp_passthru["isForVSnonLeafPTE"],
            "vaddr_repeatable": True,
        })
        actual.append({
            "gpaddr": out(s1)["gpaddr"],
            "isForVSnonLeafPTE": out(s1)["isForVSnonLeafPTE"],
            "vaddr_repeatable": out(s1)["vaddr"] == out(s2)["vaddr"],
        })
    ut_check("M-VA-INVALID-PASSTHRU-STABLE", expected=expected, actual=actual)
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-OUT-PASS-THRU")
@pytest.mark.asyncio
async def test_scenario_out_pass_thru(env, ut_check):
    """S-OUT-PASS-THRU (EI-OUT-PASS, CK-OUT-PASS).

    Matrix cells: M-OUT-GPADDR, M-OUT-PTE, M-OUT-REPLACE-UPDATE; gaps:
    M-OUT-NO-HANDSHAKE, M-OUT-VSTART-VL.

    Legal stimulus: select a candidate with distinguishable gpaddr[63:0] and
    isForVSnonLeafPTE; while current is held, scan io_fromCsr_* and advance idle
    cycles; then inject another candidate with different
    gpaddr/isForVSnonLeafPTE to replace currentExcp; sample on rising edges.

    Independent expected (ORA-PASS pass-through/isolation invariant, inferred):
    io_exceptionInfo_gpaddr and isForVSnonLeafPTE directly equal the currentExcp
    fields; CSR scan and idle cycles do not change them; only currentExcp
    replacement updates them visibly after the update edge; output has no
    valid/ready handshake.

    Completion condition: check gpaddr/isForVSnonLeafPTE at CSR scan, idle and
    replacement edges; compare fields before/after replacement and confirm no
    extra change; keep no-handshake and vstart/vl gaps explicit.
    """
    csr = Csr(satp_mode=8, priv_dmode=0)
    await env.reset()
    cand_a = req(0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3,
                 vaddr=0x0000000011110001, gpaddr=0x1111222233334444,
                 vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1)
    acc, snap_a = await single_sample(env, cand_a, csr=csr)
    assert acc.accepted is True
    exp_a = expected_request(cand_a, csr)
    gp_exp = [{"gpaddr": exp_a["gpaddr"]}]
    gp_act = [{"gpaddr": out(snap_a)["gpaddr"]}]
    pte_exp = [{"isForVSnonLeafPTE": exp_a["isForVSnonLeafPTE"]}]
    pte_act = [{"isForVSnonLeafPTE": out(snap_a)["isForVSnonLeafPTE"]}]

    for scan_csr in (
        Csr(satp_mode=8, priv_dmode=0),
        Csr(satp_mode=9, priv_dmode=0),
        Csr(priv_virt=1, vsatp_mode=9),
        Csr(priv_dmode=3),
        Csr(),
    ):
        snap = await env.apply_csr(scan_csr, check=True)
        gp_exp.append({"gpaddr": exp_a["gpaddr"]})
        gp_act.append({"gpaddr": out(snap)["gpaddr"]})
        pte_exp.append({"isForVSnonLeafPTE": exp_a["isForVSnonLeafPTE"]})
        pte_act.append({"isForVSnonLeafPTE": out(snap)["isForVSnonLeafPTE"]})
    snap_idle = await env.idle(2)
    gp_exp.append({"gpaddr": exp_a["gpaddr"]})
    gp_act.append({"gpaddr": out(snap_idle)["gpaddr"]})
    pte_exp.append({"isForVSnonLeafPTE": exp_a["isForVSnonLeafPTE"]})
    pte_act.append({"isForVSnonLeafPTE": out(snap_idle)["isForVSnonLeafPTE"]})
    ut_check("M-OUT-GPADDR", expected=gp_exp, actual=gp_act)
    ut_check("M-OUT-PTE", expected=pte_exp, actual=pte_act)

    cand_b = req(1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
                 vaddr=0x0000000022220002, gpaddr=0xAAAABBBBCCCCDDDD,
                 vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=0)
    acc2, snap_b = await single_sample(env, cand_b, csr=Csr())
    assert acc2.accepted is True
    exp_b = expected_request(cand_b, Csr())
    assert exp_b["gpaddr"] != exp_a["gpaddr"]
    ut_check("M-OUT-REPLACE-UPDATE",
             expected=[exp_a, exp_b], actual=[out(snap_a), out(snap_b)])
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-OUT-CSR-ISOLATION")
@pytest.mark.asyncio
async def test_scenario_out_csr_isolation(env, ut_check):
    """S-OUT-CSR-ISOLATION (EI-OUT-PASS, CK-OUT-PASS).

    Matrix cells: M-OUT-CSR-ISOLATION.

    Legal stimulus: do not inject a new candidate and keep currentExcp fixed;
    scan CSR across multiple legal modes and priv_virt/priv_dmode/isHyper
    combinations; read output after combinational settle.

    Independent expected (ORA-PASS + ORA-VA, inferred): io_exceptionInfo_vaddr
    may change with the CSR combination while io_exceptionInfo_gpaddr and
    isForVSnonLeafPTE keep the currentExcp original values; the two fields are
    isolated from the vaddr path.

    Completion condition: at each CSR scan point compare the vaddr response and
    confirm gpaddr/isForVSnonLeafPTE stay unchanged; confirm no cross-field
    coupling; keep protocol gap explicit.
    """
    await env.reset()
    request = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
                  vaddr=(1 << 49) | (1 << 47) | (1 << 38) | 0x1234,
                  gpaddr=0x123456789ABCDEF0, vaNeedExt=1, isHyper=0,
                  isForVSnonLeafPTE=1)
    acc, snap = await single_sample(env, request, csr=Csr())
    assert acc.accepted is True
    payload = effective_payload(request)
    scans = [
        Csr(priv_dmode=3, satp_mode=8),
        Csr(satp_mode=8, priv_dmode=0),
        Csr(satp_mode=9, priv_dmode=0),
        Csr(satp_mode=0, priv_dmode=0),
        Csr(priv_virt=1, vsatp_mode=8),
        Csr(priv_virt=1, vsatp_mode=9),
        Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=8),
        Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=9),
        Csr(priv_virt=1),
    ]
    exp_list = [expected_payload(payload, Csr())]
    act_list = [out(snap)]
    for scan_csr in scans:
        snap = await env.apply_csr(scan_csr, check=True)
        exp_list.append(expected_payload(payload, scan_csr))
        act_list.append(out(snap))
    assert len({e["vaddr"] for e in exp_list}) > 1
    assert len({e["gpaddr"] for e in exp_list}) == 1
    assert len({e["isForVSnonLeafPTE"] for e in exp_list}) == 1
    ut_check("M-OUT-CSR-ISOLATION", expected=exp_list, actual=act_list)
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-OBS-MISSING-FIELDS")
@pytest.mark.asyncio
async def test_scenario_obs_missing_fields(env, ut_check):
    """S-OBS-MISSING-FIELDS (EI-OBS-VALID, CK-OBS-VALID).

    Matrix cells: M-OBS-PORT-INVARIANT; gaps: M-OBS-VALID-MISSING,
    M-OBS-VSTART-VL-MISSING, M-OBS-IDENTITY-MISSING, M-OBS-INDISTINGUISHABLE.

    Legal stimulus: construct paired input samples with identical
    robIdx/vaddr/gpaddr/isForVSnonLeafPTE/vaNeedExt/isHyper where only the
    drivable exceptionVec reason bits differ while still indicating an
    exception; also compare source types and generated top-level ports field by
    field; sample on the rising edge and observe after T3.

    Independent expected (ORA-OBS port-list/source three-way check plus
    observable-field history invariant, open): generated SV exports only
    io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE; paired samples differing
    only in hidden reason bits produce the same observable result on the three
    exported ports; valid/vstart/vl/robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper
    have no port observation and must not be zero-filled to impersonate a result.

    Completion condition: after T3 compare the three exported ports across the
    paired samples for equality and observable-field expectation; record each
    missing field's consumer impact, closing condition and owner; keep all
    missing-field items as gap.
    """
    csr = Csr(priv_dmode=3)
    r1 = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
             vaddr=0x0000E10000000010, gpaddr=0xE100000000000010,
             vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    r2 = req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 7,
             vaddr=0x0000E10000000010, gpaddr=0xE100000000000010,
             vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1)
    e1 = expected_request(r1, csr)
    e2 = expected_request(r2, csr)
    assert e1 == e2
    await env.reset()
    acc1, s1 = await single_sample(env, r1, csr=csr)
    await env.reset()
    acc2, s2 = await single_sample(env, r2, csr=csr)
    assert acc1.accepted is True and acc2.accepted is True
    binding = env.bind_info()
    assert tuple(binding["output_pins"]) == (
        "io_exceptionInfo_vaddr",
        "io_exceptionInfo_gpaddr",
        "io_exceptionInfo_isForVSnonLeafPTE",
    )
    ut_check(
        "M-OBS-PORT-INVARIANT",
        expected={"first": e1, "second": e1, "paired_equal": True},
        actual={
            "first": out(s1),
            "second": out(s2),
            "paired_equal": out(s1) == out(s2),
        },
    )
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-OBS-PORT-MAP")
@pytest.mark.asyncio
async def test_scenario_obs_port_map(env, ut_check):
    """S-OBS-PORT-MAP (EI-OBS-PORT, CK-OBS-PORT).

    Matrix cells: M-PORT-EXPOSED-BITS; gaps: M-PORT-CROP-OPEN,
    M-PORT-NO-UOPIDX.

    Legal stimulus: drive exported exceptionVec bits and drivable payload per
    actual port across the four port classes req_0/1/2/6, req_3/4, req_5 and
    req_7; record unexported bits and constant-connection fields only as
    structural facts without fabricating drives; sample on the rising edge.

    Independent expected (ORA-PORT per-port bit-set/constant-connection table,
    inferred/open): each port's drivable exceptionVec bit set matches the actual
    port declaration and single-bit drives are accepted via OR; unexported bits
    are constant 0 internally and cannot be independently driven; constant-
    connection fields cannot be independently changed; crop/constant intent is
    unconfirmed.

    Completion condition: reconcile each port's bit set and constant list and
    check observable admission impact; keep unexported-bit and constant-intent
    gaps explicit and uncounted as covered.
    """
    csr = Csr(priv_dmode=3)
    meta = env.bind_info()["request_meta"]
    expected_list = []
    actual_list = []
    for port in range(8):
        bits = tuple(sorted(meta[port]["exceptionVec_bits"]))
        assert bits == tuple(sorted(EXPORTED_EXCEPTION_VEC_BITS[port])), (port, bits)
        for fname in OPTIONAL_REQUEST_FIELDS:
            if fname in PORT_CONSTANT_FIELDS[port]:
                assert fname not in meta[port]["exported_optional_fields"], (port, fname)
            else:
                assert fname in meta[port]["exported_optional_fields"], (port, fname)
        bit = bits[0]
        await env.reset()
        request = req(
            port,
            robIdx=RobPtr(0, 10, 0),
            exceptionVec=1 << bit,
            vaddr=0x0000C00000000000 | (port * 0x101),
            gpaddr=0xD000000000000000 | port,
            vaNeedExt=1,
            isHyper=0,
            isForVSnonLeafPTE=port & 1,
        )
        acc, snap = await single_sample(env, request, csr=csr)
        assert acc.accepted is True, (port, acc)
        expected_list.append(expected_request(request, csr))
        actual_list.append(out(snap))
    ut_check("M-PORT-EXPOSED-BITS", expected=expected_list, actual=actual_list)
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-OBS-CONST-OBSERVABLE")
@pytest.mark.asyncio
async def test_scenario_obs_const_observable(env, ut_check):
    """S-OBS-CONST-OBSERVABLE (EI-OBS-PORT, CK-OBS-PORT).

    Matrix cells: M-PORT-REQ5-CONST, M-PORT-REQ6-VAEXT, M-PORT-REQ7-CONST.

    Legal stimulus: from an empty prior state, select req_5, req_6 and req_7
    candidates separately, driving distinguishable vaddr and drivable fields so
    the constant-connection field consequences are observable at the output;
    sample on the rising edge.

    Independent expected (ORA-PORT + ORA-VA port-constant table, inferred/open):
    with req_5 selected gpaddr outputs 0, isForVSnonLeafPTE outputs 0 and
    vaNeedExt constant 1 extension applies; with req_6 selected vaNeedExt
    constant 1 extension applies; with req_7 selected vaNeedExt constant 0
    pass-through and isHyper constant 0 apply; results match the port list.

    Completion condition: select each of the three ports and check the three
    exported ports after T3; confirm constant-field consequences match the port
    list; keep non-independently-drivable constants and crop intent as gap.
    """
    cases = (
        (
            "M-PORT-REQ5-CONST",
            5,
            Csr(satp_mode=8, priv_dmode=0),
            req(5, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 19,
                vaddr=(1 << 50) | (1 << 38) | 0x1234),
        ),
        (
            "M-PORT-REQ6-VAEXT",
            6,
            Csr(satp_mode=9, priv_dmode=0),
            req(6, robIdx=RobPtr(0, 11, 0), exceptionVec=1 << 21,
                vaddr=(1 << 52) | (1 << 47) | 0x5678,
                gpaddr=0x1122334455667788, isForVSnonLeafPTE=1),
        ),
        (
            "M-PORT-REQ7-CONST",
            7,
            Csr(priv_virt=1, vsatp_mode=9),
            req(7, robIdx=RobPtr(0, 12, 0), exceptionVec=1 << 23,
                vaddr=(1 << 52) | (1 << 47) | 0x5678,
                gpaddr=0x8877665544332211, isForVSnonLeafPTE=1),
        ),
    )
    for mid, port, csr, request in cases:
        await env.reset()
        acc, snap = await single_sample(env, request, csr=csr)
        assert acc.accepted is True
        exp = expected_request(request, csr)
        if port == 5:
            assert exp["gpaddr"] == 0 and exp["isForVSnonLeafPTE"] == 0
            assert exp["vaddr"] != request.vaddr
        if port == 6:
            assert exp["vaddr"] != request.vaddr
            assert exp["gpaddr"] == 0x1122334455667788
        if port == 7:
            assert exp["vaddr"] == request.vaddr
            assert exp["gpaddr"] == 0x8877665544332211
        ut_check(mid, expected=exp, actual=out(snap))
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-ADMIT-PAYLOAD")
@pytest.mark.asyncio
async def test_scenario_admit_payload_extension(env, ut_check):
    """S-ADMIT-PAYLOAD extension cell M-ADMIT-PAYLOAD-EXT on the real DUT.

    Drives one legal vaNeedExt=1 candidate under non-virtual Sv39 CSR and
    compares all 64 output vaddr bits plus gpaddr/isForVSnonLeafPTE at T3.
    """
    await env.reset()
    csr = Csr(satp_mode=8, priv_dmode=0)
    request = req(
        0,
        robIdx=RobPtr(0, 10, 0),
        exceptionVec=1 << 3,
        vaddr=0x0000004080001234,
        gpaddr=0x1122334455667788,
        vaNeedExt=1,
        isHyper=0,
        isForVSnonLeafPTE=1,
    )
    acc, snap = await single_sample(env, request, csr=csr)
    assert acc.accepted is True
    exp = expected_request(request, csr)
    assert exp["vaddr"] != request.vaddr
    ut_check("M-ADMIT-PAYLOAD-EXT", expected=exp, actual=out(snap))
    status = await env.finish()
    assert status["completed"] is True
