"""Functional coverage closure tests for ExceptionInfoGen.

These tests close the formal functional coverage model in ut_project/coverage.py
using legal stimulus on the real native DUT, independent expectations from the
inferred model in ut_project/model.py, real comparisons (ut_check/Scoreboard),
and sampling of the formal coverage groups at the actual observation/check
points.  They do not read DUT internal state and do not fabricate hits.

Basis: inferred/open (no independent ExceptionInfoGen behavior contract was
present at task start, documents={}).
"""

from __future__ import annotations

import pytest

from ut_project.model import (
    compute_exception_vaddr,
    effective_payload,
    need_flush,
    rob_is_older,
)
from ut_project.ports import EXPORTED_EXCEPTION_VEC_BITS
from ut_project.scenario_support import (
    concurrent_t3,
    expected_payload,
    expected_request,
    out,
    req,
    single_sample,
)
from ut_project.transactions import (
    Csr,
    CycleInput,
    MASK64,
    Redirect,
    Request,
    RobPtr,
)

NA = "not_applicable"


def model_expected(env, csr=None):
    """Return the independent model's current exported output as a dict."""
    exp = env.expected_output(csr)
    assert exp is not None, "model has no known current exception"
    return {
        "vaddr": int(exp.vaddr),
        "gpaddr": int(exp.gpaddr),
        "isForVSnonLeafPTE": int(exp.isForVSnonLeafPTE),
    }


def zero_out():
    return {"vaddr": 0, "gpaddr": 0, "isForVSnonLeafPTE": 0}


# ---------------------------------------------------------------------------
# FG-IN / CK-ADMIT helpers
# ---------------------------------------------------------------------------
def _admit_state(r):
    if not r.valid:
        return "invalid"
    if (r.exceptionVec & 0xFFFFFF) == 0:
        return "valid_no_exception"
    return "valid_with_exception"


def _exc_pattern(port, r):
    if port in (0, 1, 2, 6):
        prefix = "p0126"
    elif port in (3, 4):
        prefix = "p34"
    elif port == 5:
        prefix = "p5"
    else:
        prefix = "p7"
    exc = r.exceptionVec & 0xFFFFFF
    if exc == 0:
        return f"{prefix}_all0"
    if exc & (exc - 1) == 0:
        return f"{prefix}_bit{exc.bit_length() - 1}"
    return f"{prefix}_multi"


def _active_class(requests):
    n = sum(1 for r in requests if r.valid and (r.exceptionVec & 0xFFFFFF) != 0)
    if n == 0:
        return "zero"
    if n == 1:
        return "one"
    if n <= 4:
        return "two_to_four"
    return "five_to_eight"


def _sample_admit(env, requests, check=NA):
    by_port = {r.port: r for r in requests}
    active = _active_class(requests)
    for port in range(8):
        r = by_port.get(port)
        if r is None:
            r = Request(port=port, valid=0)
        env.sample_coverage(
            "FG-IN_EI-IN-ADMIT",
            {
                "req_port": f"req_{port}",
                "req_state": _admit_state(r),
                "port_exc_vector_pattern": _exc_pattern(port, r),
                "active_req_count": active,
                "admit_checks": check if port == 0 else NA,
            },
        )


def _sample_admit_check(env, *, port, state, pattern, active, check):
    env.sample_coverage(
        "FG-IN_EI-IN-ADMIT",
        {
            "req_port": f"req_{port}",
            "req_state": state,
            "port_exc_vector_pattern": pattern,
            "active_req_count": active,
            "admit_checks": check,
        },
    )


# ---------------------------------------------------------------------------
# FG-OBS / CK-OBS-PORT helpers
# ---------------------------------------------------------------------------
def _sample_obs_port(env, *, exposed=NA, const_effect=NA, check=NA):
    env.sample_coverage(
        "FG-OBS_EI-OBS-PORT",
        {
            "obs_port_exposed_accept": exposed,
            "obs_port_const_effect": const_effect,
            "obs_port_checks": check,
        },
    )


@pytest.mark.scenario("S-ADMIT-PORT-BASICS")
@pytest.mark.asyncio
async def test_cov_admit(env, ut_check):
    """Close all positive bins of FG-IN_EI-IN-ADMIT with real DUT checks."""
    await env.reset()
    csr = Csr(priv_dmode=3)  # non-virtual dmode==3 Bare zero-extend
    classes = ((0, 1, 2, 6), (3, 4), (5,), (7,))

    # Port x state cross and every exported exceptionVec single-bit pattern,
    # all-zero and multi-bit patterns for each port class.
    for ports in classes:
        bits = EXPORTED_EXCEPTION_VEC_BITS[ports[0]]
        for port in ports:
            r_invalid = req(
                port, robIdx=RobPtr(0, 250, 0), exceptionVec=0,
                vaddr=0x1000 + port, gpaddr=0x2000 + port, vaNeedExt=1,
                isHyper=0, isForVSnonLeafPTE=0, valid=0,
            )
            await env.drive_cycle(
                CycleInput(requests=(r_invalid,), redirect=Redirect(), csr=csr)
            )
            _sample_admit(env, (r_invalid,))

            r_noexc = req(
                port, robIdx=RobPtr(0, 250, 0), exceptionVec=0,
                vaddr=0x1000 + port, gpaddr=0x2000 + port, vaNeedExt=1,
                isHyper=0, isForVSnonLeafPTE=0, valid=1,
            )
            await env.drive_cycle(
                CycleInput(requests=(r_noexc,), redirect=Redirect(), csr=csr)
            )
            _sample_admit(env, (r_noexc,))

            for bit in bits:
                r_one = req(
                    port, robIdx=RobPtr(0, 250, 0), exceptionVec=1 << bit,
                    vaddr=0x1000 + port, gpaddr=0x2000 + port, vaNeedExt=1,
                    isHyper=0, isForVSnonLeafPTE=0, valid=1,
                )
                await env.drive_cycle(
                    CycleInput(requests=(r_one,), redirect=Redirect(), csr=csr)
                )
                _sample_admit(env, (r_one,))

            multi = 0
            selected = bits[::3]
            if len(selected) < 2:
                selected = bits[:2]
            for bit in selected:
                multi |= 1 << bit
            assert multi & (multi - 1) != 0
            r_multi = req(
                port, robIdx=RobPtr(0, 250, 0), exceptionVec=multi,
                vaddr=0x1000 + port, gpaddr=0x2000 + port, vaNeedExt=1,
                isHyper=0, isForVSnonLeafPTE=0, valid=1,
            )
            await env.drive_cycle(
                CycleInput(requests=(r_multi,), redirect=Redirect(), csr=csr)
            )
            _sample_admit(env, (r_multi,))

    # active_req_count two_to_four and five_to_eight (zero/one already sampled).
    r2 = (
        req(0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=0x11,
            gpaddr=0x21, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
        req(1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3, vaddr=0x12,
            gpaddr=0x22, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0),
    )
    await env.drive_cycle(CycleInput(requests=r2, redirect=Redirect(), csr=csr))
    _sample_admit(env, r2)

    r5 = tuple(
        req(
            p, robIdx=RobPtr(0, 30 + p, 0),
            exceptionVec=1 << EXPORTED_EXCEPTION_VEC_BITS[p][0],
            vaddr=0x30 + p, gpaddr=0x40 + p, vaNeedExt=1, isHyper=0,
            isForVSnonLeafPTE=0,
        )
        for p in (0, 1, 2, 3, 4)
    )
    await env.drive_cycle(CycleInput(requests=r5, redirect=Redirect(), csr=csr))
    _sample_admit(env, r5)

    # ---- admit_checks matrix cells (each tied to a real ut_check) ----
    await env.reset()
    r_accept = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=0x1111,
        gpaddr=0x2222, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1,
    )
    acc, snap = await single_sample(env, r_accept, csr=csr)
    assert acc.accepted is True
    exp = expected_request(r_accept, csr)
    ut_check("M-ADMIT-VALID-ACCEPT", expected=exp, actual=out(snap))
    _sample_admit_check(env, port=0, state="valid_with_exception",
                        pattern="p0126_bit3", active="one",
                        check="m_admit_valid_accept")

    await env.reset()
    r_reject = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=0, vaddr=0x1111,
        gpaddr=0x2222, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=0, valid=0,
    )
    acc, snap = await single_sample(env, r_reject, csr=csr)
    assert acc.accepted is False
    ut_check("M-ADMIT-INVALID-REJECT", expected=zero_out(), actual=out(snap))
    _sample_admit_check(env, port=0, state="invalid", pattern="p0126_all0",
                        active="zero", check="m_admit_invalid_reject")

    await env.reset()
    r_or = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=0x1234,
        gpaddr=0x5678, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=0,
    )
    acc, snap = await single_sample(env, r_or, csr=csr)
    assert acc.accepted is True
    exp = expected_request(r_or, csr)
    ut_check("M-ADMIT-OR-SINGLE-MULTI", expected=exp, actual=out(snap))
    _sample_admit_check(env, port=0, state="valid_with_exception",
                        pattern="p0126_bit3", active="one",
                        check="m_admit_or_single_multi")

    port_class_cases = (
        (0, "M-ADMIT-PORT-BITS-0126", "p0126_bit3", "m_admit_port_bits_0126"),
        (3, "M-ADMIT-PORT-BITS-34", "p34_bit23", "m_admit_port_bits_34"),
        (5, "M-ADMIT-PORT-BITS-5", "p5_bit19", "m_admit_port_bits_5"),
        (7, "M-ADMIT-PORT-BITS-7", "p7_bit23", "m_admit_port_bits_7"),
    )
    for port, mid, pat, chk in port_class_cases:
        await env.reset()
        bit = EXPORTED_EXCEPTION_VEC_BITS[port][0]
        r = req(
            port, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << bit,
            vaddr=0x1234, gpaddr=0x5678, vaNeedExt=0, isHyper=0,
            isForVSnonLeafPTE=1,
        )
        acc, snap = await single_sample(env, r, csr=csr)
        assert acc.accepted is True
        ut_check(mid, expected=expected_request(r, csr), actual=out(snap))
        _sample_admit_check(env, port=port, state="valid_with_exception",
                            pattern=pat, active="one", check=chk)

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-ADMIT-PAYLOAD")
@pytest.mark.asyncio
async def test_cov_admit_payload(env, ut_check):
    """Close FG-IN_EI-IN-ADMIT payload and latency cells."""
    csr = Csr(priv_dmode=3)
    await env.reset()
    r_pass = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
        vaddr=0x1122334455667788, gpaddr=0x8877665544332211,
        vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1,
    )
    acc, snap = await single_sample(env, r_pass, csr=csr)
    assert acc.accepted is True
    ut_check("M-ADMIT-PAYLOAD-PASS", expected=expected_request(r_pass, csr),
             actual=out(snap))
    _sample_admit_check(env, port=0, state="valid_with_exception",
                        pattern="p0126_bit3", active="one",
                        check="m_admit_payload_pass")

    await env.reset()
    r_ext = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
        vaddr=(1 << 49) | (1 << 38) | 0x1234, gpaddr=0x1122334455667788,
        vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
    )
    acc, snap = await single_sample(env, r_ext, csr=csr)
    assert acc.accepted is True
    exp_ext = expected_request(r_ext, csr)
    assert exp_ext["vaddr"] != r_ext.vaddr
    ut_check("M-ADMIT-PAYLOAD-EXT", expected=exp_ext, actual=out(snap))
    _sample_admit_check(env, port=0, state="valid_with_exception",
                        pattern="p0126_bit3", active="one",
                        check="m_admit_payload_ext")

    # Fixed latency + no side effect.
    await env.reset()
    r_lat = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=0x1234,
        gpaddr=0x5678, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1,
    )
    handle = env.issue_request(r_lat, csr=csr)
    acc = await env.wait_accepted(handle)
    assert acc.accepted is True
    t2 = await env.idle(1)
    exp_lat = expected_request(r_lat, csr)
    ut_check(
        "M-ADMIT-LATENCY-FIXED",
        expected={"early_response": False, "t2_output": (0, 0, 0)},
        actual={"early_response": out(t2) == exp_lat, "t2_output": tuple(out(t2).values())},
    )
    _sample_admit_check(env, port=0, state="valid_with_exception",
                        pattern="p0126_bit3", active="one",
                        check="m_admit_latency_fixed")
    response = await env.wait_response(handle, observe_cycles=2)
    assert response.observed_stable is True
    ut_check("M-ADMIT-NO-SIDE-EFFECT",
             expected=[exp_lat] * len(response.observed),
             actual=[out(s) for s in response.observed])
    _sample_admit_check(env, port=0, state="valid_with_exception",
                        pattern="p0126_bit3", active="one",
                        check="m_admit_no_side_effect")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-ADMIT-CONCURRENT")
@pytest.mark.asyncio
async def test_cov_admit_concurrent(env, ut_check):
    """Close FG-IN_EI-IN-ADMIT concurrent admission cells."""
    csr = Csr(priv_dmode=3)
    await env.reset()
    winner = req(
        2, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 5, vaddr=0x10,
        gpaddr=0xBB00000000000010, vaNeedExt=1, isHyper=0,
        isForVSnonLeafPTE=0,
    )
    conc = (
        winner,
        req(1, robIdx=RobPtr(0, 40, 0), exceptionVec=1 << 3, vaddr=0x40,
            gpaddr=0xCC00000000000040, vaNeedExt=1, isHyper=0,
            isForVSnonLeafPTE=1),
        req(4, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3, vaddr=0x20,
            gpaddr=0xDD00000000000020, vaNeedExt=1, isHyper=0,
            isForVSnonLeafPTE=0),
        req(7, robIdx=RobPtr(0, 1, 0), exceptionVec=1 << 3, vaddr=0x1,
            gpaddr=0xEE00000000000001, isForVSnonLeafPTE=1, valid=0),
    )
    t3, t4 = await concurrent_t3(env, conc, csr)
    win_exp = expected_request(winner, csr)
    for mid, chk in (
        ("M-ADMIT-CONCURRENT-ADMIT", "m_admit_concurrent_admit"),
        ("M-ADMIT-CONCURRENT-ONLY-OLDEST", "m_admit_concurrent_only_oldest"),
        ("M-ADMIT-LATENCY-CONCURRENT", "m_admit_latency_concurrent"),
    ):
        ut_check(mid, expected=[win_exp, win_exp], actual=[out(t3), out(t4)])
        _sample_admit_check(env, port=2, state="valid_with_exception",
                            pattern="p0126_bit5", active="two_to_four",
                            check=chk)

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-OBS-PORT-MAP")
@pytest.mark.asyncio
async def test_cov_obs_port(env, ut_check):
    """Close all positive bins of FG-OBS_EI-OBS-PORT with real DUT checks."""
    csr = Csr(priv_dmode=3)
    class_cases = (
        (0, "p0126_single_bit_accept"),
        (3, "p34_single_bit_accept"),
        (5, "p5_single_bit_accept"),
        (7, "p7_single_bit_accept"),
    )
    for port, cls in class_cases:
        await env.reset()
        bit = EXPORTED_EXCEPTION_VEC_BITS[port][0]
        r = req(
            port, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << bit,
            vaddr=0x1234, gpaddr=0x5678, vaNeedExt=1, isHyper=0,
            isForVSnonLeafPTE=1,
        )
        acc, snap = await single_sample(env, r, csr=csr)
        assert acc.accepted is True
        ut_check("M-PORT-EXPOSED-BITS", expected=expected_request(r, csr),
                 actual=out(snap))
        _sample_obs_port(env, exposed=cls, check="m_port_exposed_bits")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-OBS-CONST-OBSERVABLE")
@pytest.mark.asyncio
async def test_cov_obs_const(env, ut_check):
    """Close FG-OBS_EI-OBS-PORT constant-connection consequences."""
    const_cases = (
        (
            5, Csr(satp_mode=8, priv_dmode=0),
            req(5, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 19,
                vaddr=(1 << 50) | (1 << 38) | 0x1234),
            "req5_gpaddr0_pte0_vaext1", "M-PORT-REQ5-CONST",
            "m_port_req5_const",
        ),
        (
            6, Csr(satp_mode=9, priv_dmode=0),
            req(6, robIdx=RobPtr(0, 11, 0), exceptionVec=1 << 21,
                vaddr=(1 << 52) | (1 << 47) | 0x5678,
                gpaddr=0x1122334455667788, isForVSnonLeafPTE=1),
            "req6_vaext1", "M-PORT-REQ6-VAEXT", "m_port_req6_vaext",
        ),
        (
            7, Csr(priv_virt=1, vsatp_mode=9),
            req(7, robIdx=RobPtr(0, 12, 0), exceptionVec=1 << 23,
                vaddr=(1 << 52) | (1 << 47) | 0x5678,
                gpaddr=0x8877665544332211, isForVSnonLeafPTE=1),
            "req7_vaext0_isHyper0", "M-PORT-REQ7-CONST",
            "m_port_req7_const",
        ),
    )
    for port, pcsr, request, effect, mid, chk in const_cases:
        await env.reset()
        acc, snap = await single_sample(env, request, csr=pcsr)
        assert acc.accepted is True
        exp = expected_request(request, pcsr)
        if port == 5:
            assert exp["gpaddr"] == 0 and exp["isForVSnonLeafPTE"] == 0
            assert exp["vaddr"] != request.vaddr
        elif port == 6:
            assert exp["vaddr"] != request.vaddr
        else:
            assert exp["vaddr"] == request.vaddr
        ut_check(mid, expected=exp, actual=out(snap))
        _sample_obs_port(env, const_effect=effect, check=chk)

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-IN / CK-FLUSH helpers
# ---------------------------------------------------------------------------
def _redirect_mode(redirect):
    if not redirect.valid:
        return "redirect_off"
    return "redirect_on_level1" if redirect.level else "redirect_on_level0"


def _flush_relation(cand_rob, redirect):
    if not redirect.valid:
        return "valid0_bypass"
    r = redirect.robIdx
    same_slot = cand_rob.flag == r.flag and cand_rob.value == r.value
    if redirect.level and same_slot and cand_rob.isFormer == r.isFormer:
        return "level1_same_instance_same_former_hit"
    if same_slot and cand_rob.isFormer != r.isFormer:
        if (not cand_rob.isFormer) and r.isFormer:
            return "same_slot_former_0to1_hit"
        return "same_slot_former_1to0_miss"
    if same_slot and cand_rob.isFormer == r.isFormer:
        if redirect.level == 0:
            return "level0_same_instance_same_former_miss"
    if cand_rob.flag == r.flag:
        if need_flush(cand_rob, redirect):
            return "age_same_flag_value_gt_hit"
        return "age_same_flag_value_lt_miss"
    if need_flush(cand_rob, redirect):
        return "age_flag_flip_boundary_hit"
    return "age_flag_flip_boundary_miss"


def _sample_flush(env, *, redirect_mode=NA, relation=NA, stage=NA, check=NA):
    env.sample_coverage(
        "FG-IN_EI-FLUSH",
        {
            "redirect_mode": redirect_mode,
            "flush_relation": relation,
            "flush_stage": stage,
            "flush_checks": check,
        },
    )


@pytest.mark.scenario("S-FLUSH-RELATION")
@pytest.mark.asyncio
async def test_cov_flush(env, ut_check):
    """Close all positive bins of FG-IN_EI-FLUSH with real DUT checks."""
    csr = Csr(priv_dmode=3)
    cand_rob = RobPtr(0, 20, 0)
    zero = zero_out()

    async def run_relation(cand_r, redirect, mid, check_bin, stage):
        await env.reset()
        candidate = req(
            1, robIdx=cand_r, exceptionVec=1 << 3, vaddr=0xBBBB,
            gpaddr=0xCCCC, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
        )
        hit = need_flush(cand_r, redirect)
        acc, snap = await single_sample(env, candidate, csr=csr, redirect=redirect)
        assert acc.accepted is (not hit), (cand_r, redirect, acc, hit)
        expected = zero if hit else expected_request(candidate, csr)
        ut_check(mid, expected=expected, actual=out(snap))
        _sample_flush(
            env,
            redirect_mode=_redirect_mode(redirect),
            relation=_flush_relation(cand_r, redirect),
            stage=stage,
            check=check_bin,
        )

    # valid=0 bypass control; the same relation with valid=1 would hit.
    redir_off = Redirect(valid=0, level=1, robIdx=RobPtr(0, 20, 0))
    assert need_flush(RobPtr(0, 20, 0), Redirect(valid=1, level=1, robIdx=RobPtr(0, 20, 0)))
    await run_relation(RobPtr(0, 20, 0), redir_off, "M-FLUSH-VALID-OFF",
                       "m_flush_valid_off", "s0_miss")

    # level=1 same slot same isFormer hits; level=0 misses.
    await run_relation(RobPtr(0, 20, 0),
                       Redirect(valid=1, level=1, robIdx=RobPtr(0, 20, 0)),
                       "M-FLUSH-LEVEL-SAME-FORMER", "m_flush_level_same_former",
                       "s0_hit")
    await run_relation(RobPtr(0, 20, 0),
                       Redirect(valid=1, level=0, robIdx=RobPtr(0, 20, 0)),
                       "M-FLUSH-LEVEL-SAME-FORMER", "m_flush_level_same_former",
                       "s0_miss")

    # Age relation: candidate newer than redirect filtered; older kept.
    await run_relation(RobPtr(0, 20, 0),
                       Redirect(valid=1, level=0, robIdx=RobPtr(0, 10, 0)),
                       "M-FLUSH-AGE-RELATION", "m_flush_age_relation", "s0_hit")
    await run_relation(RobPtr(0, 5, 0),
                       Redirect(valid=1, level=0, robIdx=RobPtr(0, 10, 0)),
                       "M-FLUSH-AGE-RELATION", "m_flush_age_relation", "s0_miss")

    # Same-slot isFormer transitions: 0->1 hits, 1->0 misses.
    await run_relation(RobPtr(0, 20, 0),
                       Redirect(valid=1, level=0, robIdx=RobPtr(0, 20, 1)),
                       "M-FLUSH-ISFORMER-TRANSITION", "m_flush_isformer_transition",
                       "s0_hit")
    await run_relation(RobPtr(0, 20, 1),
                       Redirect(valid=1, level=0, robIdx=RobPtr(0, 20, 0)),
                       "M-FLUSH-ISFORMER-TRANSITION", "m_flush_isformer_transition",
                       "s0_miss")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-FLUSH-STAGES")
@pytest.mark.asyncio
async def test_cov_flush_stages(env, ut_check):
    """Close FG-IN_EI-FLUSH stage and current-hit cells."""
    csr = Csr(priv_dmode=3)
    zero = zero_out()

    # s0 hit via the canonical M-FLUSH-S0 cell.
    await env.reset()
    candidate = req(
        1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3, vaddr=0xBBBB,
        gpaddr=0xCCCC, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
    )
    redirect = Redirect(valid=1, level=1, robIdx=RobPtr(0, 20, 0))
    acc, snap = await single_sample(env, candidate, csr=csr, redirect=redirect)
    assert acc.accepted is False
    ut_check("M-FLUSH-S0", expected=zero, actual=out(snap))
    _sample_flush(env, redirect_mode=_redirect_mode(redirect),
                  relation=_flush_relation(candidate.robIdx, redirect),
                  stage="s0_hit", check="m_flush_s0")

    # ---- s1 stage: candidate accepted T1, redirect applied at T2 ----
    async def run_stage(stage, hit, mid, check_bin, stage_bin):
        await env.reset()
        candidate = req(
            1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3, vaddr=0xCCCC,
            gpaddr=0xDDDD, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
        )
        cand_exp = expected_request(candidate, csr)
        if hit:
            redirect = Redirect(valid=1, level=1, robIdx=RobPtr(0, 20, 0))
        else:
            redirect = Redirect(valid=1, level=0, robIdx=RobPtr(0, 20, 0))
        await env.drive_cycle(CycleInput(requests=(candidate,), redirect=Redirect(), csr=csr))
        if stage == "s1":
            t2 = await env.drive_cycle(CycleInput(requests=(), redirect=redirect, csr=csr))
            t3 = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
            t4 = await env.idle(1)
            expected = [zero, zero, zero] if hit else [zero, cand_exp, cand_exp]
            ut_check(mid, expected=expected, actual=[out(t2), out(t3), out(t4)])
        else:
            await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
            t3 = await env.drive_cycle(CycleInput(requests=(), redirect=redirect, csr=csr))
            t4 = await env.idle(1)
            expected = [zero, zero] if hit else [cand_exp, cand_exp]
            ut_check(mid, expected=expected, actual=[out(t3), out(t4)])
        _sample_flush(
            env,
            redirect_mode=_redirect_mode(redirect),
            relation=_flush_relation(candidate.robIdx, redirect),
            stage=stage_bin,
            check=check_bin,
        )

    await run_stage("s1", True, "M-FLUSH-S1", "m_flush_s1", "s1_hit")
    await run_stage("s1", False, "M-FLUSH-S1", "m_flush_s1", "s1_miss")
    await run_stage("s2", True, "M-FLUSH-S2", "m_flush_s2", "s2_hit")
    await run_stage("s2", False, "M-FLUSH-S2", "m_flush_s2", "s2_miss")

    # ---- current hit with outValid=0 ----
    await env.reset()
    base = req(
        0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3, vaddr=0xAAAA,
        gpaddr=0xBBBB, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0,
    )
    acc, _ = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    base_exp = expected_request(base, csr)
    hit_current = Redirect(valid=1, level=1, robIdx=RobPtr(0, 100, 0))
    t_conf = await env.drive_cycle(CycleInput(requests=(), redirect=hit_current, csr=csr))
    t_next = await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    ut_check("M-FLUSH-CURRENT-HOLD-NOOUT",
             expected=[base_exp, zero], actual=[out(t_conf), out(t_next)])
    _sample_flush(env, redirect_mode="redirect_on_level1",
                  relation="level1_same_instance_same_former_hit",
                  stage="current_hit_no_out",
                  check="m_flush_current_hold_noout")

    # ---- current hit with outValid=1 (older surviving candidate) ----
    await env.reset()
    acc, _ = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    candidate = req(
        1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3, vaddr=0xCCCC,
        gpaddr=0xDDDD, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
    )
    cand_exp = expected_request(candidate, csr)
    await env.drive_cycle(CycleInput(requests=(candidate,), redirect=Redirect(), csr=csr))
    await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    t3 = await env.drive_cycle(CycleInput(requests=(), redirect=hit_current, csr=csr))
    t4 = await env.idle(1)
    ut_check("M-FLUSH-CURRENT-WITH-OUT",
             expected=[cand_exp, cand_exp], actual=[out(t3), out(t4)])
    _sample_flush(env, redirect_mode="redirect_on_level1",
                  relation="level1_same_instance_same_former_hit",
                  stage="current_hit_with_out",
                  check="m_flush_current_with_out")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-FLUSH-WRAP")
@pytest.mark.asyncio
async def test_cov_flush_wrap(env, ut_check):
    """Close FG-IN_EI-FLUSH wrap boundary cells."""
    csr = Csr(priv_dmode=3)
    zero = zero_out()

    # ---- wrap boundary pairs ----
    async def run_wrap(mid, check_bin, cand_r, redir_r, *, level=0,
                       naive_differs=False):
        await env.reset()
        candidate = req(
            1, robIdx=cand_r, exceptionVec=1 << 3, vaddr=0xDDDD,
            gpaddr=0xEEEE, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
        )
        redirect = Redirect(valid=1, level=level, robIdx=redir_r)
        hit = need_flush(cand_r, redirect)
        if naive_differs:
            naive_hit = redir_r.value < cand_r.value
            assert naive_hit != hit, (cand_r, redir_r, hit, naive_hit)
        acc, snap = await single_sample(env, candidate, csr=csr, redirect=redirect)
        assert acc.accepted is (not hit), (acc, hit)
        expected = zero if hit else expected_request(candidate, csr)
        ut_check(mid, expected=expected, actual=out(snap))
        _sample_flush(
            env,
            redirect_mode=_redirect_mode(redirect),
            relation=_flush_relation(cand_r, redirect),
            stage="s0_hit" if hit else "s0_miss",
            check=check_bin,
        )

    await run_wrap("M-FLUSH-WRAP-FLAG", "m_flush_wrap_flag",
                   RobPtr(1, 10, 0), RobPtr(0, 20, 0), naive_differs=True)
    await run_wrap("M-FLUSH-WRAP-FLAG", "m_flush_wrap_flag",
                   RobPtr(0, 20, 0), RobPtr(1, 10, 0), naive_differs=True)
    await run_wrap("M-FLUSH-WRAP-FLAG", "m_flush_wrap_flag",
                   RobPtr(1, 0, 0), RobPtr(0, 255, 0), naive_differs=True)
    await run_wrap("M-FLUSH-WRAP-FLAG", "m_flush_wrap_flag",
                   RobPtr(0, 255, 0), RobPtr(1, 0, 0), naive_differs=True)
    await run_wrap("M-FLUSH-WRAP-FLAG", "m_flush_wrap_flag",
                   RobPtr(0, 255, 0), RobPtr(0, 10, 0))
    await run_wrap("M-FLUSH-WRAP-FLAG", "m_flush_wrap_flag",
                   RobPtr(0, 0, 0), RobPtr(0, 10, 0))
    await run_wrap("M-FLUSH-WRAP-FLAG", "m_flush_wrap_flag",
                   RobPtr(1, 1, 0), RobPtr(0, 254, 0), naive_differs=True)
    await run_wrap("M-FLUSH-WRAP-FLAG", "m_flush_wrap_flag",
                   RobPtr(0, 254, 0), RobPtr(1, 1, 0), naive_differs=True)
    await run_wrap("M-FLUSH-WRAP-EQUAL", "m_flush_wrap_equal",
                   RobPtr(0, 20, 0), RobPtr(0, 20, 1))
    await run_wrap("M-FLUSH-WRAP-EQUAL", "m_flush_wrap_equal",
                   RobPtr(0, 20, 1), RobPtr(0, 20, 0))

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-SELECT / CK-SEL-OLDEST helpers
# ---------------------------------------------------------------------------
def _sample_select(env, *, scope=NA, noise=NA, boundary=NA, check=NA):
    env.sample_coverage(
        "FG-SELECT_EI-SEL-OLDEST",
        {
            "select_scope": scope,
            "select_noise_filter": noise,
            "age_boundary_pair": boundary,
            "select_checks": check,
        },
    )


def _select_req(port, rob, tag, **kw):
    return req(
        port, robIdx=rob, exceptionVec=kw.pop("exceptionVec", 1 << 3),
        vaddr=0xA000 + tag, gpaddr=0xB000 + tag, vaNeedExt=1, isHyper=0,
        isForVSnonLeafPTE=tag & 1, **kw,
    )


@pytest.mark.scenario("S-SEL-GROUP")
@pytest.mark.asyncio
async def test_cov_select_group(env, ut_check):
    """Close FG-SELECT_EI-SEL-OLDEST group and noise-filter cells."""
    csr = Csr(priv_dmode=3)
    mk = _select_req

    await env.reset()
    g0 = (mk(0, RobPtr(0, 40, 0), 40), mk(1, RobPtr(0, 10, 0), 10))
    t3, t4 = await concurrent_t3(env, g0, csr)
    exp = expected_request(g0[1], csr)
    ut_check("M-SEL-GROUP0", expected=[exp, exp], actual=[out(t3), out(t4)])
    _sample_select(env, scope="group0_internal", check="m_sel_group0")

    await env.reset()
    g1 = (mk(4, RobPtr(0, 50, 0), 50), mk(7, RobPtr(0, 20, 0), 20))
    t3, t4 = await concurrent_t3(env, g1, csr)
    exp = expected_request(g1[1], csr)
    ut_check("M-SEL-GROUP1", expected=[exp, exp], actual=[out(t3), out(t4)])
    _sample_select(env, scope="group1_internal", check="m_sel_group1")

    # ---- noise filtering ----
    await env.reset()
    noisy = (
        mk(0, RobPtr(0, 10, 0), 12),
        mk(1, RobPtr(0, 1, 0), 13, valid=0),
    )
    t3, t4 = await concurrent_t3(env, noisy, csr)
    exp = expected_request(noisy[0], csr)
    ut_check("M-SEL-INVALID-IGNORE", expected=exp, actual=out(t3))
    _sample_select(env, noise="invalid_port_present_winner_valid",
                   check="m_sel_invalid_ignore")

    await env.reset()
    noisy2 = (
        mk(0, RobPtr(0, 10, 0), 14),
        mk(2, RobPtr(0, 1, 0), 15, exceptionVec=0, valid=1),
    )
    t3, t4 = await concurrent_t3(env, noisy2, csr)
    exp = expected_request(noisy2[0], csr)
    ut_check("M-SEL-INVALID-IGNORE", expected=exp, actual=out(t3))
    _sample_select(env, noise="no_exception_port_present_winner_valid",
                   check="m_sel_invalid_ignore")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-SEL-CROSS")
@pytest.mark.asyncio
async def test_cov_select_cross(env, ut_check):
    """Close FG-SELECT_EI-SEL-OLDEST cross-group cells."""
    csr = Csr(priv_dmode=3)
    mk = _select_req

    await env.reset()
    one0 = (mk(0, RobPtr(0, 30, 0), 30),)
    t3, t4 = await concurrent_t3(env, one0, csr)
    exp = expected_request(one0[0], csr)
    ut_check("M-SEL-ONE-GROUP", expected=[exp, exp], actual=[out(t3), out(t4)])
    _sample_select(env, scope="only_group0", check="m_sel_one_group")

    await env.reset()
    one1 = (mk(4, RobPtr(0, 30, 0), 31),)
    t3, t4 = await concurrent_t3(env, one1, csr)
    exp = expected_request(one1[0], csr)
    ut_check("M-SEL-ONE-GROUP", expected=[exp, exp], actual=[out(t3), out(t4)])
    _sample_select(env, scope="only_group1", check="m_sel_one_group")

    await env.reset()
    cg0 = (mk(0, RobPtr(0, 10, 0), 11), mk(4, RobPtr(0, 40, 0), 41))
    t3a, t4a = await concurrent_t3(env, cg0, csr)
    exp_a = expected_request(cg0[0], csr)
    ut_check("M-SEL-CROSS-G0WIN", expected=[exp_a, exp_a],
             actual=[out(t3a), out(t4a)])
    _sample_select(env, scope="cross_group0_wins", check="m_sel_cross_g0win")

    await env.reset()
    cg1 = (mk(0, RobPtr(0, 50, 0), 51), mk(4, RobPtr(0, 15, 0), 16))
    t3b, t4b = await concurrent_t3(env, cg1, csr)
    exp_b = expected_request(cg1[1], csr)
    ut_check("M-SEL-CROSS-G1WIN", expected=[exp_b, exp_b],
             actual=[out(t3b), out(t4b)])
    _sample_select(env, scope="cross_group1_wins", check="m_sel_cross_g1win")

    ut_check("M-SEL-PAYLOAD-INTEGRITY",
             expected=[exp_a, exp_b], actual=[out(t3a), out(t3b)])
    _sample_select(env, check="m_sel_payload_integrity")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-SEL-AGE-BOUNDARY")
@pytest.mark.asyncio
async def test_cov_select_age(env, ut_check):
    """Close FG-SELECT_EI-SEL-OLDEST age-boundary cells."""
    csr = Csr(priv_dmode=3)
    mk = _select_req

    async def run_pair(mid, check_bin, boundary, rob0, rob1, ports=(0, 1),
                       naive_differs=False):
        await env.reset()
        r0 = mk(ports[0], rob0, 21)
        r1 = mk(ports[1], rob1, 22)
        if naive_differs:
            naive0 = rob0.value < rob1.value
            model0 = rob_is_older(rob0, rob1)
            assert naive0 != model0, (rob0, rob1, naive0, model0)
        t3, t4 = await concurrent_t3(env, (r0, r1), csr)
        exp = model_expected(env, csr)
        ut_check(mid, expected=[exp, exp], actual=[out(t3), out(t4)])
        _sample_select(env, boundary=boundary, check=check_bin)

    await run_pair("M-SEL-AGE-WRAP-VALUE", "m_sel_age_wrap_value",
                   "same_flag_0_255", RobPtr(0, 0, 0), RobPtr(0, 255, 0))
    await run_pair("M-SEL-AGE-WRAP-VALUE", "m_sel_age_wrap_value",
                   "same_flag_1_254", RobPtr(0, 1, 0), RobPtr(0, 254, 0))
    await run_pair("M-SEL-AGE-FLAG-DIFF", "m_sel_age_flag_diff",
                   "flag_diff_254_1", RobPtr(0, 254, 0), RobPtr(1, 1, 0),
                   naive_differs=True)
    await run_pair("M-SEL-AGE-FLAG-DIFF", "m_sel_age_flag_diff",
                   "flag_diff_1_254", RobPtr(0, 1, 0), RobPtr(1, 254, 0),
                   naive_differs=True)
    await run_pair("M-SEL-AGE-FLAG-DIFF", "m_sel_age_flag_diff",
                   "flag_diff_0_255", RobPtr(0, 0, 0), RobPtr(1, 255, 0),
                   ports=(0, 4), naive_differs=True)
    await run_pair("M-SEL-AGE-FLAG-DIFF", "m_sel_age_flag_diff",
                   "flag_diff_255_0", RobPtr(0, 255, 0), RobPtr(1, 0, 0),
                   ports=(0, 4), naive_differs=True)
    await run_pair("M-SEL-AGE-ISFORMER", "m_sel_age_isformer",
                   "same_fv_isformer_1_0", RobPtr(0, 20, 1), RobPtr(0, 20, 0),
                   naive_differs=True)
    await run_pair("M-SEL-AGE-ISFORMER", "m_sel_age_isformer",
                   "same_fv_isformer_0_1", RobPtr(0, 20, 0), RobPtr(0, 20, 1))

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-SELECT / CK-SEL-TIE helpers
# ---------------------------------------------------------------------------
def _sample_tie(env, *, scope=NA, repeat=NA, check=NA, order=NA):
    env.sample_coverage(
        "FG-SELECT_EI-SEL-TIE",
        {
            "tie_scope": scope,
            "tie_repeat": repeat,
            "tie_checks": check,
            "tie_order_diag": order,
        },
    )


async def _run_tie_case(env, ut_check, ports, scope, repeat_bin, check_bin,
                        order_high, order_low, mid):
    csr = Csr(priv_dmode=3)
    rob = RobPtr(0, 30, 0)
    pair = (
        req(ports[0], robIdx=rob, exceptionVec=1 << 3, vaddr=0xA100 + ports[0],
            gpaddr=0xA100000000000300, vaNeedExt=1, isHyper=0,
            isForVSnonLeafPTE=1),
        req(ports[1], robIdx=rob, exceptionVec=1 << 3, vaddr=0xB200 + ports[1],
            gpaddr=0xB200000000000300, vaNeedExt=1, isHyper=0,
            isForVSnonLeafPTE=0),
    )
    exp_a = expected_request(pair[0], csr)
    exp_b = expected_request(pair[1], csr)
    assert exp_a != exp_b
    await env.reset()
    t3_1, t4_1 = await concurrent_t3(env, pair, csr)
    await env.reset()
    t3_2, t4_2 = await concurrent_t3(env, pair, csr)
    obs1, obs2 = out(t3_1), out(t3_2)
    owner = "A" if obs1 == exp_a else ("B" if obs1 == exp_b else "MIXED")
    repeat_stable = obs1 == obs2 and out(t4_1) == out(t4_2)
    ok_owner = owner in ("A", "B") and (
        obs2 == exp_a or obs2 == exp_b
    )
    ut_check(
        mid,
        expected={"complete_payload_from_one_candidate": True,
                  "repeat_stable": True},
        actual={"complete_payload_from_one_candidate": ok_owner,
                "repeat_stable": repeat_stable},
    )
    order = NA
    if owner == "B":
        order = order_high
    elif owner == "A":
        order = order_low
    _sample_tie(env, scope=scope,
                repeat=repeat_bin if (ok_owner and repeat_stable) else NA,
                check=check_bin, order=order)


@pytest.mark.scenario("S-TIE-SAME-GROUP")
@pytest.mark.asyncio
async def test_cov_tie_same_group(env, ut_check):
    """Close FG-SELECT_EI-SEL-TIE same-group payload cells."""
    await _run_tie_case(
        env, ut_check, (0, 1), "same_group_tie", "same_group_repeat_stable",
        "m_tie_group_payload", "same_group_high_port_selected",
        "same_group_low_port_selected", "M-TIE-GROUP-PAYLOAD")
    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-TIE-CROSS-GROUP")
@pytest.mark.asyncio
async def test_cov_tie_cross_group(env, ut_check):
    """Close FG-SELECT_EI-SEL-TIE cross-group payload cells."""
    await _run_tie_case(
        env, ut_check, (0, 4), "cross_group_tie", "cross_group_repeat_stable",
        "m_tie_cross_payload", "cross_group_high_group_selected",
        "cross_group_low_group_selected", "M-TIE-CROSS-PAYLOAD")
    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-HIST / CK-HIST-UPDATE helpers
# ---------------------------------------------------------------------------
def _sample_hist(env, *, event=NA, check=NA):
    env.sample_coverage(
        "FG-HIST_EI-HIST-UPDATE",
        {"hist_event": event, "hist_checks": check},
    )


@pytest.mark.scenario("S-HIST-REPLACE-HOLD")
@pytest.mark.asyncio
async def test_cov_hist_replace_hold(env, ut_check):
    """Close FG-HIST_EI-HIST-UPDATE replace/hold history cells."""
    await env.reset()
    csr = Csr(satp_mode=8, priv_dmode=0)

    # first_load
    cand_a = req(
        0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3, vaddr=0x12345678,
        gpaddr=0x1111, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=0,
    )
    acc, snap_a = await single_sample(env, cand_a, csr=csr)
    assert acc.accepted is True
    assert env.model.current_valid is True
    exp_a = expected_request(cand_a, csr)
    ut_check("M-HIST-FIRST-LOAD", expected=exp_a, actual=out(snap_a))
    _sample_hist(env, event="first_load", check="m_hist_first_load")

    # hold_idle
    pre_excp = env.model.current_excp
    t_idle = await env.idle(1)
    assert env.model.current_valid is True
    assert env.model.current_excp == pre_excp
    ut_check("M-HIST-IDLE-HOLD", expected=exp_a, actual=out(t_idle))
    _sample_hist(env, event="hold_idle", check="m_hist_idle_hold")

    # hold_newer
    cand_newer = req(
        1, robIdx=RobPtr(0, 150, 0), exceptionVec=1 << 3,
        vaddr=(1 << 47) | 0x2222, gpaddr=0x2222, vaNeedExt=1, isHyper=0,
        isForVSnonLeafPTE=1,
    )
    acc, snap_newer = await single_sample(env, cand_newer, csr=csr)
    assert acc.accepted is True
    assert env.model.current_valid is True and env.model.current_excp == pre_excp
    ut_check("M-HIST-HOLD-NEWER", expected=exp_a, actual=out(snap_newer))
    _sample_hist(env, event="hold_newer", check="m_hist_hold_newer")

    # hold_same_identity
    cand_same = req(
        2, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3,
        vaddr=(1 << 47) | 0x3333, gpaddr=0x3333, vaNeedExt=1, isHyper=0,
        isForVSnonLeafPTE=1,
    )
    acc, snap_same = await single_sample(env, cand_same, csr=csr)
    assert acc.accepted is True
    assert env.model.current_excp == pre_excp
    ut_check("M-HIST-HOLD-NEWER", expected=exp_a, actual=out(snap_same))
    _sample_hist(env, event="hold_same_identity")

    # replace_older + replace_payload
    cand_older = req(
        3, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
        vaddr=(1 << 47) | 0x4444, gpaddr=0x4444, vaNeedExt=1, isHyper=0,
        isForVSnonLeafPTE=1,
    )
    acc, snap_older = await single_sample(env, cand_older, csr=csr)
    assert acc.accepted is True
    exp_older = expected_request(cand_older, csr)
    assert exp_older["vaddr"] != cand_older.vaddr
    ut_check("M-HIST-REPLACE-OLDER", expected=exp_older, actual=out(snap_older))
    ut_check("M-HIST-REPLACE-PAYLOAD", expected=exp_older, actual=out(snap_older))
    _sample_hist(env, event="replace_older", check="m_hist_replace_older")
    _sample_hist(env, event="replace_older", check="m_hist_replace_payload")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-HIST-CLEAR-LOAD")
@pytest.mark.asyncio
async def test_cov_hist_clear_load(env, ut_check):
    """Close FG-HIST_EI-HIST-UPDATE clear-then-noout-load cell."""
    await env.reset()
    csr = Csr(satp_mode=8, priv_dmode=0)
    cand_older = req(
        3, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3,
        vaddr=(1 << 47) | 0x4444, gpaddr=0x4444, vaNeedExt=1, isHyper=0,
        isForVSnonLeafPTE=1,
    )
    acc, snap_older = await single_sample(env, cand_older, csr=csr)
    assert acc.accepted is True
    exp_older = expected_request(cand_older, csr)
    pre_excp = env.model.current_excp
    hit_current = Redirect(valid=1, level=1, robIdx=RobPtr(0, 20, 0))
    await env.drive_cycle(CycleInput(requests=(), redirect=hit_current, csr=csr))
    assert env.model.current_valid is False
    assert env.model.current_excp == pre_excp

    # load_after_clear_no_out: currentValid=0 loads s2 output even with outValid=0
    t_load = await env.drive_cycle(
        CycleInput(requests=(), redirect=Redirect(), csr=csr)
    )
    assert env.model.current_valid is False
    exp_load = model_expected(env, csr)
    assert exp_load != exp_older
    ut_check("M-HIST-CLEAR-THEN-NOOUT-LOAD", expected=exp_load, actual=out(t_load))
    _sample_hist(env, event="load_after_clear_no_out",
                 check="m_hist_clear_then_noout_load")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-HIST-REDIRECT-CONFLICT")
@pytest.mark.asyncio
async def test_cov_hist_redirect_conflict(env, ut_check):
    """Close FG-HIST_EI-HIST-UPDATE redirect-conflict cells."""
    csr = Csr(satp_mode=8, priv_dmode=0)
    base = req(
        0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3, vaddr=0x1111,
        gpaddr=0x2222, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0,
    )

    # clear_hit_no_out
    await env.reset()
    acc, snap_base = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    base_exp = expected_request(base, csr)
    pre_excp = env.model.current_excp
    hit_current = Redirect(valid=1, level=1, robIdx=RobPtr(0, 100, 0))
    t_clear = await env.drive_cycle(
        CycleInput(requests=(), redirect=hit_current, csr=csr)
    )
    assert env.model.current_valid is False
    assert env.model.current_excp == pre_excp
    ut_check("M-HIST-CLEAR-HIT-NOOUT", expected=base_exp, actual=out(t_clear))
    _sample_hist(env, event="clear_hit_no_out", check="m_hist_clear_hit_noout")

    # hit_with_out_replace
    await env.reset()
    acc, snap_base = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    older = req(
        1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3, vaddr=0x3333,
        gpaddr=0x4444, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
    )
    await env.drive_cycle(CycleInput(requests=(older,), redirect=Redirect(), csr=csr))
    await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    hit_base = Redirect(valid=1, level=1, robIdx=RobPtr(0, 100, 0))
    t3 = await env.drive_cycle(CycleInput(requests=(), redirect=hit_base, csr=csr))
    t4 = await env.idle(1)
    older_exp = expected_request(older, csr)
    ut_check("M-HIST-HIT-WITH-OUT",
             expected=[older_exp, older_exp], actual=[out(t3), out(t4)])
    _sample_hist(env, event="hit_with_out_replace", check="m_hist_hit_with_out")

    # hit_with_out_hold: redirect hits current by circular age, while the
    # in-flight s2 candidate is newer than current and not flushed, so
    # outValid=1 but the candidate does not replace currentExcp.
    await env.reset()
    acc, snap_base = await single_sample(env, base, csr=csr)
    assert acc.accepted is True
    younger = req(
        1, robIdx=RobPtr(1, 75, 0), exceptionVec=1 << 3, vaddr=0x5555,
        gpaddr=0x6666, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
    )
    assert need_flush(base.robIdx, Redirect(valid=1, level=0, robIdx=RobPtr(0, 50, 0))) is True
    assert need_flush(younger.robIdx, Redirect(valid=1, level=0, robIdx=RobPtr(0, 50, 0))) is False
    assert rob_is_older(younger.robIdx, base.robIdx) is False
    await env.drive_cycle(CycleInput(requests=(younger,), redirect=Redirect(), csr=csr))
    await env.drive_cycle(CycleInput(requests=(), redirect=Redirect(), csr=csr))
    hit_base_age = Redirect(valid=1, level=0, robIdx=RobPtr(0, 50, 0))
    t3 = await env.drive_cycle(CycleInput(requests=(), redirect=hit_base_age, csr=csr))
    t4 = await env.idle(1)
    assert env.model.current_valid is True and env.model.current_excp == effective_payload(base)
    ut_check("M-HIST-HIT-WITH-OUT",
             expected=[base_exp, base_exp], actual=[out(t3), out(t4)])
    _sample_hist(env, event="hit_with_out_hold", check="m_hist_hit_with_out")

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-HIST / CK-RESET helpers
# ---------------------------------------------------------------------------
def _sample_reset(env, *, stimulus=NA, control=NA, check=NA):
    env.sample_coverage(
        "FG-HIST_EI-RESET",
        {"reset_stimulus": stimulus, "reset_control": control,
         "reset_checks": check},
    )


@pytest.mark.scenario("S-RESET-PULSE")
@pytest.mark.asyncio
async def test_cov_reset(env, ut_check):
    """Close all positive bins of FG-HIST_EI-RESET with real DUT checks."""
    csr = Csr(priv_dmode=3)
    await env.reset()
    old = req(
        0, robIdx=RobPtr(0, 50, 0), exceptionVec=1 << 3, vaddr=0x5050,
        gpaddr=0x6060, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
    )
    acc, snap_old = await single_sample(env, old, csr=csr)
    assert acc.accepted is True
    old_exp = expected_request(old, csr)
    assert out(snap_old) == old_exp

    # reset asserted over known history
    await env.set_reset_async(1)
    _sample_reset(env, stimulus="reset_with_known_history")
    # reset held across a clock edge
    await env.drive_cycle(
        CycleInput(requests=(), redirect=Redirect(), csr=csr, reset=1), check=False
    )
    _sample_reset(env, stimulus="reset_held_across_edge")
    await env.set_reset_async(0)
    # idle cycles after release
    await env.idle(2, check=False)
    _sample_reset(env, stimulus="reset_released_idle")

    # first legal candidate after reset
    first = req(
        1, robIdx=RobPtr(0, 150, 0), exceptionVec=1 << 3, vaddr=0x1515,
        gpaddr=0x1616, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0,
    )
    first_exp = expected_request(first, csr)
    assert first_exp != old_exp
    await env.drive_cycle(
        CycleInput(requests=(first,), redirect=Redirect(), csr=csr), check=False
    )
    await env.drive_cycle(
        CycleInput(requests=(), redirect=Redirect(), csr=csr), check=False
    )
    t3 = await env.drive_cycle(
        CycleInput(requests=(), redirect=Redirect(), csr=csr), check=False
    )
    ut_check("M-RESET-FIRST-CANDIDATE", expected=first_exp, actual=out(t3))
    _sample_reset(env, stimulus="first_candidate_after_reset",
                  check="m_reset_first_candidate")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-RESET-ASYNC")
@pytest.mark.asyncio
async def test_cov_reset_async(env, ut_check):
    """Close FG-HIST_EI-RESET async-reset control cell."""
    csr = Csr(priv_dmode=3)
    old = req(
        0, robIdx=RobPtr(0, 50, 0), exceptionVec=1 << 3, vaddr=0x5050,
        gpaddr=0x6060, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=1,
    )
    old_exp = expected_request(old, csr)
    newer = req(
        1, robIdx=RobPtr(0, 150, 0), exceptionVec=1 << 3, vaddr=0x1515,
        gpaddr=0x1616, vaNeedExt=1, isHyper=0, isForVSnonLeafPTE=0,
    )
    new_exp = expected_request(newer, csr)

    async def run_case(do_reset):
        await env.reset()
        acc, _ = await single_sample(env, old, csr=csr)
        assert acc.accepted is True
        if do_reset:
            await env.set_reset_async(1)
            await env.set_reset_async(0)
            _sample_reset(env, stimulus="async_reset_between_edges")
        await env.drive_cycle(
            CycleInput(requests=(newer,), redirect=Redirect(), csr=csr), check=False
        )
        await env.drive_cycle(
            CycleInput(requests=(), redirect=Redirect(), csr=csr), check=False
        )
        t3 = await env.drive_cycle(
            CycleInput(requests=(), redirect=Redirect(), csr=csr), check=False
        )
        return out(t3)

    reset_t3 = await run_case(True)
    control_t3 = await run_case(False)
    assert reset_t3 != control_t3
    assert reset_t3 == new_exp and control_t3 == old_exp
    ut_check(
        "M-RESET-ASYNC-CONTROL",
        expected={"with_async_reset": new_exp, "no_reset_control": old_exp},
        actual={"with_async_reset": reset_t3, "no_reset_control": control_t3},
    )
    _sample_reset(env, stimulus="no_reset_control_later_candidate")
    _sample_reset(env, control="no_reset_control_holds_old")
    _sample_reset(env, check="m_reset_async_control")

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-OUT / CK-VA-EXT helpers
# ---------------------------------------------------------------------------
def _va_classes(payload, csr):
    vaddr = payload.vaddr & MASK64
    expected = compute_exception_vaddr(csr, payload)
    is_virt = bool(csr.priv_virt or payload.isHyper)
    dmode = csr.priv_dmode
    satp, vsatp, hgatp = csr.satp_mode, csr.vsatp_mode, csr.hgatp_mode
    sign = NA
    trunc = []
    width = None
    if not payload.vaNeedExt:
        outcome = "direct_pass"
        path = "needext0_direct"
        if (vaddr >> 48) != 0:
            trunc.append("direct_high_bits_preserved")
    else:
        if is_virt and vsatp == 0 and hgatp == 0:
            outcome, width = "bare_zero_ext", 48
            path = "virt_vsatp0_hgatp0_bare"
        elif (not is_virt) and dmode == 3:
            outcome, width = "bare_zero_ext", 48
            path = "nonvirt_dmode3_bare"
        elif (not is_virt) and dmode != 3 and satp == 0:
            outcome, width = "bare_zero_ext", 48
            path = "nonvirt_satp0_bare"
        elif is_virt and vsatp == 8:
            outcome, width = "sv39_sign_ext", 39
            path = "virt_vsatp8_sv39"
        elif (not is_virt) and dmode != 3 and satp == 8:
            outcome, width = "sv39_sign_ext", 39
            path = "nonvirt_satp8_sv39"
        elif is_virt and vsatp == 9:
            outcome, width = "sv48_sign_ext", 48
            path = "virt_vsatp9_sv48"
        elif (not is_virt) and dmode != 3 and satp == 9:
            outcome, width = "sv48_sign_ext", 48
            path = "nonvirt_satp9_sv48"
        elif is_virt and vsatp == 0 and hgatp == 8:
            outcome, width = "sv39x4_zero_ext", 41
            path = "virt_vsatp0_hgatp8_sv39x4"
        elif is_virt and vsatp == 0 and hgatp == 9:
            outcome, width = "sv48x4_zero_ext", 50
            path = "virt_vsatp0_hgatp9_sv48x4"
        else:
            outcome, width, path = NA, None, NA
        if path != NA and is_virt and payload.isHyper and not csr.priv_virt:
            path = "virt_isHyper_override"
        if outcome == "sv39_sign_ext":
            sign = "sv39_bit38_1" if (vaddr >> 38) & 1 else "sv39_bit38_0"
        elif outcome == "sv48_sign_ext":
            sign = "sv48_bit47_1" if (vaddr >> 47) & 1 else "sv48_bit47_0"
        if outcome == "bare_zero_ext":
            trunc.append("bare_bit47_1" if (vaddr >> 47) & 1 else "bare_bit47_0")
        elif outcome == "sv39x4_zero_ext":
            trunc.append("sv39x4_bit40_1" if (vaddr >> 40) & 1 else "sv39x4_bit40_0")
        elif outcome == "sv48x4_zero_ext":
            trunc.append("sv48x4_bit49_1" if (vaddr >> 49) & 1 else "sv48x4_bit49_0")
        if width is not None and (vaddr >> width) != 0 and expected != vaddr:
            trunc.append("ext_high_bits_overwritten")
    return {
        "outcome": outcome,
        "path": path,
        "virt_source": f"pv{csr.priv_virt}_ih{payload.isHyper}",
        "sign": sign,
        "trunc": trunc,
    }


def _sample_va(env, payload, csr, *, checks=(), diag="no_illegal_code"):
    info = _va_classes(payload, csr)
    truncs = info["trunc"] or [NA]
    check_list = list(checks) or [NA]
    for trunc in truncs:
        for check in check_list:
            env.sample_coverage(
                "FG-OUT_EI-VA-EXT",
                {
                    "va_mode_outcome": info["outcome"],
                    "va_selector_path": info["path"],
                    "va_virt_source": info["virt_source"],
                    "va_sign_extension": info["sign"],
                    "va_trunc_boundary": trunc,
                    "va_checks": check,
                    "va_invalid_mode_diag": diag,
                },
            )


@pytest.mark.scenario("S-VA-MODE-SWEEP")
@pytest.mark.asyncio
async def test_cov_va_mode_sweep(env, ut_check):
    """Close FG-OUT_EI-VA-EXT legal mode-selection and combinational cells."""
    # ---- direct pass candidate (vaNeedExt=0) ----
    await env.reset()
    vaddr_direct = (1 << 63) | (1 << 55) | (1 << 49) | (1 << 47) | (1 << 38) | 0x7788
    cand_direct = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=vaddr_direct,
        gpaddr=0x1020304050607080, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1,
    )
    acc, snap0 = await single_sample(env, cand_direct, csr=Csr())
    assert acc.accepted is True
    payload_direct = effective_payload(cand_direct)
    exp0 = expected_request(cand_direct, Csr())
    assert exp0["vaddr"] == vaddr_direct
    ut_check("M-VA-DIRECT-PASS", expected=exp0, actual=out(snap0))
    _sample_va(env, payload_direct, Csr(), checks=["m_va_direct_pass"])
    csr_pv1 = Csr(priv_virt=1, vsatp_mode=8)
    snap_v = await env.apply_csr(csr_pv1, check=True)
    exp_v = expected_payload(payload_direct, csr_pv1)
    ut_check("M-VA-DIRECT-PASS", expected=exp_v, actual=out(snap_v))
    _sample_va(env, payload_direct, csr_pv1, checks=["m_va_direct_pass"])

    # ---- vaNeedExt=1 non-hyper candidate across all legal CSR paths ----
    vaddr_v1 = ((1 << 63) | (1 << 52) | (1 << 49) | (1 << 48) | (1 << 47)
                | (1 << 40) | (1 << 39) | (1 << 38) | 0x1F2E)
    vaddr_v0 = 0x1F2E
    scans = [
        ("BARE_D3", Csr(priv_dmode=3), "m_va_bare", "M-VA-BARE"),
        ("BARE_S0", Csr(priv_dmode=0, satp_mode=0), "m_va_bare", "M-VA-BARE"),
        ("SV39", Csr(priv_dmode=0, satp_mode=8), "m_va_sv39", "M-VA-SV39"),
        ("SV48", Csr(priv_dmode=0, satp_mode=9), "m_va_sv48", "M-VA-SV48"),
        ("VSV39", Csr(priv_virt=1, vsatp_mode=8), "m_va_sv39", "M-VA-SV39"),
        ("VSV48", Csr(priv_virt=1, vsatp_mode=9), "m_va_sv48", "M-VA-SV48"),
        ("VBARE", Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=0), "m_va_bare", "M-VA-BARE"),
        ("SV39X4", Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=8), "m_va_sv39x4", "M-VA-SV39X4"),
        ("SV48X4", Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=9), "m_va_sv48x4", "M-VA-SV48X4"),
        ("PRIO_D3_S8", Csr(priv_dmode=3, satp_mode=8), "m_va_mode_priority", "M-VA-MODE-PRIORITY"),
        ("PRIO_V8_H9", Csr(priv_virt=1, vsatp_mode=8, hgatp_mode=9), "m_va_mode_priority", "M-VA-MODE-PRIORITY"),
        ("PRIO_V9_H8", Csr(priv_virt=1, vsatp_mode=9, hgatp_mode=8), "m_va_mode_priority", "M-VA-MODE-PRIORITY"),
    ]
    comb_exp, comb_act = [], []
    for v_idx, vaddr_val in enumerate((vaddr_v1, vaddr_v0)):
        await env.reset()
        cand = req(
            0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=vaddr_val,
            gpaddr=0x2233445566778899, vaNeedExt=1, isHyper=0,
            isForVSnonLeafPTE=1,
        )
        payload = effective_payload(cand)
        acc, snap0 = await single_sample(env, cand, csr=scans[0][1])
        assert acc.accepted is True
        cycles_before = env.model.cycle_count
        for idx, (name, scsr, check_bin, mid) in enumerate(scans):
            snap = snap0 if idx == 0 else await env.apply_csr(scsr, check=True)
            exp = expected_payload(payload, scsr)
            act = out(snap)
            ut_check(mid, expected=exp, actual=act)
            _sample_va(env, payload, scsr, checks=[check_bin])
            if v_idx == 0:
                comb_exp.append({"vaddr": exp["vaddr"]})
                comb_act.append({"vaddr": act["vaddr"]})
        assert env.model.cycle_count == cycles_before
        if v_idx == 0:
            _sample_va(env, payload, scans[0][1], checks=["m_va_combinational"])

    ut_check("M-VA-COMBINATIONAL", expected=comb_exp, actual=comb_act)
    assert len({e["vaddr"] for e in comb_exp}) >= 3

    # ---- isHyper=1 candidate: virtual path override and pv/ih cross ----
    await env.reset()
    vaddr_h = (1 << 53) | (1 << 48) | (1 << 41) | (1 << 37) | 0x2D3C
    cand_h = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=vaddr_h,
        gpaddr=0x33445566778899AA, vaNeedExt=1, isHyper=1,
        isForVSnonLeafPTE=0,
    )
    payload_h = effective_payload(cand_h)
    h_scans = [
        (Csr(priv_virt=0, vsatp_mode=0, hgatp_mode=0), "m_va_mode_priority", "M-VA-MODE-PRIORITY"),
        (Csr(priv_virt=0, vsatp_mode=8), "m_va_sv39", "M-VA-SV39"),
        (Csr(priv_virt=1, vsatp_mode=8), "m_va_sv39", "M-VA-SV39"),
        (Csr(priv_virt=0, vsatp_mode=0, hgatp_mode=9), "m_va_sv48x4", "M-VA-SV48X4"),
    ]
    acc, snap0 = await single_sample(env, cand_h, csr=h_scans[0][0])
    assert acc.accepted is True
    for idx, (scsr, check_bin, mid) in enumerate(h_scans):
        snap = snap0 if idx == 0 else await env.apply_csr(scsr, check=True)
        exp = expected_payload(payload_h, scsr)
        act = out(snap)
        ut_check(mid, expected=exp, actual=act)
        _sample_va(env, payload_h, scsr, checks=[check_bin])

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-VA-BOUNDARY")
@pytest.mark.asyncio
async def test_cov_va_boundary(env, ut_check):
    """Close FG-OUT_EI-VA-EXT truncation/sign/high-bit boundary cells."""
    # ---- direct pass candidate (vaNeedExt=0) keeps high bits ----
    await env.reset()
    vaddr_direct = (1 << 63) | (1 << 55) | (1 << 49) | (1 << 47) | (1 << 38) | 0x7788
    cand_direct = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=vaddr_direct,
        gpaddr=0x1020304050607080, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=1,
    )
    acc, snap0 = await single_sample(env, cand_direct, csr=Csr())
    assert acc.accepted is True
    payload_direct = effective_payload(cand_direct)
    exp0 = expected_request(cand_direct, Csr())
    assert exp0["vaddr"] == vaddr_direct
    ut_check("M-VA-HIGH-BITS", expected=exp0, actual=out(snap0))
    _sample_va(env, payload_direct, Csr(), checks=["m_va_high_bits"])

    # ---- boundary scans across legal CSR paths ----
    vaddr_v1 = ((1 << 63) | (1 << 52) | (1 << 49) | (1 << 48) | (1 << 47)
                | (1 << 40) | (1 << 39) | (1 << 38) | 0x1F2E)
    vaddr_v0 = 0x1F2E
    boundary_scans = [
        ("BARE_D3", Csr(priv_dmode=3)),
        ("SV39", Csr(priv_dmode=0, satp_mode=8)),
        ("SV48", Csr(priv_dmode=0, satp_mode=9)),
        ("VSV39", Csr(priv_virt=1, vsatp_mode=8)),
        ("VSV48", Csr(priv_virt=1, vsatp_mode=9)),
        ("SV39X4", Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=8)),
        ("SV48X4", Csr(priv_virt=1, vsatp_mode=0, hgatp_mode=9)),
    ]
    bw_exp, bw_act = [], []
    bs_exp, bs_act = [], []
    hb_exp, hb_act = [], []
    sample_payload = None
    for vaddr_val in (vaddr_v1, vaddr_v0):
        await env.reset()
        cand = req(
            0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=vaddr_val,
            gpaddr=0x2233445566778899, vaNeedExt=1, isHyper=0,
            isForVSnonLeafPTE=1,
        )
        payload = effective_payload(cand)
        if sample_payload is None:
            sample_payload = payload
        acc, snap0 = await single_sample(env, cand, csr=boundary_scans[0][1])
        assert acc.accepted is True
        for idx, (name, scsr) in enumerate(boundary_scans):
            snap = snap0 if idx == 0 else await env.apply_csr(scsr, check=True)
            exp = expected_payload(payload, scsr)
            act = out(snap)
            info = _va_classes(payload, scsr)
            if name in ("BARE_D3", "SV39", "SV48", "SV39X4", "SV48X4"):
                bw_exp.append(exp)
                bw_act.append(act)
            if name in ("SV39", "VSV39", "SV48", "VSV48"):
                bs_exp.append(exp)
                bs_act.append(act)
            if "ext_high_bits_overwritten" in info["trunc"]:
                hb_exp.append(exp)
                hb_act.append(act)

    ut_check("M-VA-BOUNDARY-WIDTH", expected=bw_exp, actual=bw_act)
    ut_check("M-VA-BOUNDARY-SIGN", expected=bs_exp, actual=bs_act)
    ut_check("M-VA-HIGH-BITS", expected=hb_exp, actual=hb_act)
    _sample_va(env, sample_payload, Csr(priv_dmode=0, satp_mode=8),
               checks=["m_va_boundary_width", "m_va_boundary_sign"])

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-VA-INVALID-CSR")
@pytest.mark.asyncio
async def test_cov_va_invalid_csr(env, ut_check):
    """Close FG-OUT_EI-VA-EXT illegal-CSR stability and diagnostic cells."""
    await env.reset()
    csr_legal = Csr(satp_mode=8, priv_dmode=0)
    request_inv = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
        vaddr=(1 << 49) | (1 << 47) | (1 << 40) | (1 << 38) | 0x2468,
        gpaddr=0x13579BDF2468ACE0, vaNeedExt=1, isHyper=0,
        isForVSnonLeafPTE=1,
    )
    acc, snap0 = await single_sample(env, request_inv, csr=csr_legal)
    assert acc.accepted is True
    payload_inv = effective_payload(request_inv)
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
    expected, actual, diags = [], [], []
    for icsr in illegal_csrs:
        s1 = await env.apply_csr(icsr, check=False)
        s2 = await env.apply_csr(icsr, check=False)
        expected.append({
            "gpaddr": payload_inv.gpaddr,
            "isForVSnonLeafPTE": int(payload_inv.isForVSnonLeafPTE),
            "vaddr_repeatable": True,
        })
        actual.append({
            "gpaddr": out(s1)["gpaddr"],
            "isForVSnonLeafPTE": out(s1)["isForVSnonLeafPTE"],
            "vaddr_repeatable": out(s1)["vaddr"] == out(s2)["vaddr"],
        })
        if icsr.satp_mode not in (0, 8, 9):
            diags.append("satp_illegal_code")
        elif icsr.vsatp_mode not in (0, 8, 9):
            diags.append("vsatp_illegal_code")
        else:
            diags.append("hgatp_illegal_code")
    ut_check("M-VA-INVALID-PASSTHRU-STABLE", expected=expected, actual=actual)
    for idx, (icsr, diag) in enumerate(zip(illegal_csrs, diags)):
        checks = ["m_va_invalid_passthru_stable"] if idx == 0 else []
        _sample_va(env, payload_inv, icsr, checks=checks, diag=diag)

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-OUT / CK-OUT-PASS helpers
# ---------------------------------------------------------------------------
def _sample_out(env, *, gpaddr_class=NA, pte_class=NA, invariance=NA, check=NA):
    env.sample_coverage(
        "FG-OUT_EI-OUT-PASS",
        {
            "out_gpaddr_class": gpaddr_class,
            "out_pte_class": pte_class,
            "out_invariance": invariance,
            "out_checks": check,
        },
    )


@pytest.mark.scenario("S-OUT-PASS-THRU")
@pytest.mark.asyncio
async def test_cov_out_pass(env, ut_check):
    """Close all positive bins of FG-OUT_EI-OUT-PASS with real DUT checks."""
    csr0 = Csr(satp_mode=8, priv_dmode=0)
    await env.reset()
    a = req(
        0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3, vaddr=0x1111,
        gpaddr=0, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=0,
    )
    acc, snap_a = await single_sample(env, a, csr=csr0)
    assert acc.accepted is True
    exp_a = expected_request(a, csr0)
    ut_check("M-OUT-GPADDR", expected={"gpaddr": exp_a["gpaddr"]},
             actual={"gpaddr": out(snap_a)["gpaddr"]})
    ut_check("M-OUT-PTE", expected={"isForVSnonLeafPTE": exp_a["isForVSnonLeafPTE"]},
             actual={"isForVSnonLeafPTE": out(snap_a)["isForVSnonLeafPTE"]})
    _sample_out(env, gpaddr_class="zero", pte_class="pte_0",
                check="m_out_gpaddr")
    _sample_out(env, check="m_out_pte")

    for scan_csr in (
        Csr(priv_dmode=3),
        Csr(satp_mode=9, priv_dmode=0),
        Csr(priv_virt=1, vsatp_mode=8),
    ):
        snap = await env.apply_csr(scan_csr, check=True)
        assert out(snap)["gpaddr"] == exp_a["gpaddr"]
        assert out(snap)["isForVSnonLeafPTE"] == exp_a["isForVSnonLeafPTE"]
        _sample_out(env, invariance="csr_change_gpaddr_hold")
        _sample_out(env, invariance="csr_change_pte_hold")

    t_idle = await env.idle(1)
    assert out(t_idle)["gpaddr"] == exp_a["gpaddr"]
    assert out(t_idle)["isForVSnonLeafPTE"] == exp_a["isForVSnonLeafPTE"]
    _sample_out(env, invariance="idle_gpaddr_hold")
    _sample_out(env, invariance="idle_pte_hold")

    # replace with low_nonzero gpaddr and pte_1
    b = req(
        1, robIdx=RobPtr(0, 20, 0), exceptionVec=1 << 3, vaddr=0x2222,
        gpaddr=0x1111222233334444, vaNeedExt=0, isHyper=0,
        isForVSnonLeafPTE=1,
    )
    acc2, snap_b = await single_sample(env, b, csr=Csr())
    assert acc2.accepted is True
    exp_b = expected_request(b, Csr())
    assert exp_b["gpaddr"] != exp_a["gpaddr"]
    ut_check("M-OUT-REPLACE-UPDATE",
             expected=[exp_a, exp_b], actual=[out(snap_a), out(snap_b)])
    _sample_out(env, gpaddr_class="low_nonzero", pte_class="pte_1",
                invariance="replace_gpaddr_update", check="m_out_replace_update")
    _sample_out(env, invariance="replace_pte_update")
    _sample_out(env, check="m_out_gpaddr")
    _sample_out(env, check="m_out_pte")

    # replace with high_bit_set gpaddr and pte_0
    c = req(
        1, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3, vaddr=0x3333,
        gpaddr=(1 << 63) | 0x55, vaNeedExt=0, isHyper=0,
        isForVSnonLeafPTE=0,
    )
    acc3, snap_c = await single_sample(env, c, csr=Csr())
    assert acc3.accepted is True
    exp_c = expected_request(c, Csr())
    ut_check("M-OUT-GPADDR", expected={"gpaddr": exp_c["gpaddr"]},
             actual={"gpaddr": out(snap_c)["gpaddr"]})
    ut_check("M-OUT-PTE", expected={"isForVSnonLeafPTE": exp_c["isForVSnonLeafPTE"]},
             actual={"isForVSnonLeafPTE": out(snap_c)["isForVSnonLeafPTE"]})
    _sample_out(env, gpaddr_class="high_bit_set", pte_class="pte_0")

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.scenario("S-OUT-CSR-ISOLATION")
@pytest.mark.asyncio
async def test_cov_out_csr_isolation(env, ut_check):
    """Close FG-OUT_EI-OUT-PASS CSR isolation cell."""
    csr0 = Csr(satp_mode=8, priv_dmode=0)
    await env.reset()
    a = req(
        0, robIdx=RobPtr(0, 100, 0), exceptionVec=1 << 3, vaddr=0x1111,
        gpaddr=0, vaNeedExt=0, isHyper=0, isForVSnonLeafPTE=0,
    )
    acc, snap_a = await single_sample(env, a, csr=csr0)
    assert acc.accepted is True
    exp_a = expected_request(a, csr0)
    exp_list = [exp_a]
    act_list = [out(snap_a)]
    for scan_csr in (
        Csr(priv_dmode=3),
        Csr(satp_mode=9, priv_dmode=0),
        Csr(priv_virt=1, vsatp_mode=8),
    ):
        snap = await env.apply_csr(scan_csr, check=True)
        exp = expected_payload(effective_payload(a), scan_csr)
        exp_list.append(exp)
        act_list.append(out(snap))
        assert out(snap)["gpaddr"] == exp_a["gpaddr"]
        assert out(snap)["isForVSnonLeafPTE"] == exp_a["isForVSnonLeafPTE"]
    ut_check("M-OUT-CSR-ISOLATION", expected=exp_list, actual=act_list)
    _sample_out(env, check="m_out_csr_isolation")

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-OBS / CK-OBS-VALID helpers
# ---------------------------------------------------------------------------
def _sample_obs_valid(env, *, vaddr_observed=NA, gpaddr_observed=NA,
                      pte_observed=NA, hidden_pair=NA, check=NA, diag=NA):
    env.sample_coverage(
        "FG-OBS_EI-OBS-VALID",
        {
            "obs_vaddr_observed": vaddr_observed,
            "obs_gpaddr_observed": gpaddr_observed,
            "obs_pte_observed": pte_observed,
            "obs_hidden_pair": hidden_pair,
            "obs_checks": check,
            "obs_missing_field_diag": diag,
        },
    )


@pytest.mark.scenario("S-OBS-MISSING-FIELDS")
@pytest.mark.asyncio
async def test_cov_obs_valid(env, ut_check):
    """Close all positive bins of FG-OBS_EI-OBS-VALID with real DUT checks."""
    csr = Csr(priv_dmode=3)
    r1 = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 3,
        vaddr=0xE10000000010, gpaddr=0xE100000000000010, vaNeedExt=1,
        isHyper=0, isForVSnonLeafPTE=1,
    )
    await env.reset()
    acc1, s1 = await single_sample(env, r1, csr=csr)
    assert acc1.accepted is True
    exp1 = expected_request(r1, csr)
    ut_check("M-OBS-PORT-INVARIANT", expected=exp1, actual=out(s1))
    _sample_obs_valid(env, vaddr_observed="vaddr_observed",
                      gpaddr_observed="gpaddr_observed",
                      pte_observed="pte_observed",
                      check="m_obs_port_invariant",
                      diag="no_missing_field_probe")

    r2 = req(
        0, robIdx=RobPtr(0, 10, 0), exceptionVec=1 << 7,
        vaddr=0xE10000000010, gpaddr=0xE100000000000010, vaNeedExt=1,
        isHyper=0, isForVSnonLeafPTE=1,
    )
    await env.reset()
    acc2, s2 = await single_sample(env, r2, csr=csr)
    assert acc2.accepted is True
    exp2 = expected_request(r2, csr)
    assert exp1 == exp2
    paired_equal = out(s1) == out(s2)
    matches = out(s1) == exp1 and out(s2) == exp1
    ut_check(
        "M-OBS-PORT-INVARIANT",
        expected={"first": exp1, "second": exp1, "paired_equal": True},
        actual={"first": out(s1), "second": out(s2),
                "paired_equal": paired_equal},
    )
    _sample_obs_valid(env, vaddr_observed="vaddr_observed",
                      gpaddr_observed="gpaddr_observed",
                      pte_observed="pte_observed",
                      hidden_pair="equal_observable_outputs",
                      check="m_obs_port_invariant",
                      diag="valid_not_exported_probe")
    _sample_obs_valid(env, hidden_pair="matches_observable_expected",
                      diag="vstart_vl_not_exported_probe")
    _sample_obs_valid(env, diag="identity_not_exported_probe")

    status = await env.finish()
    assert status["completed"] is True
