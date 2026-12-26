"""Constrained-random scenario tests for ExceptionInfoGen.

These nodes add replayable random coverage of legal input, history and
combination spaces that the directed scenario tests only sample at selected
boundaries.  Every expectation comes from the independent inferred model in
ut_project/model.py (never from DUT state); the Python RNG is seeded from the
same task seed that the native fixture passes as +verilator+seed, so targeted
and full runs are replayable and reconcile.
"""

from __future__ import annotations

import random

import pytest

from ut_project.model import effective_payload, need_flush, rob_is_older
from ut_project.ports import EXPORTED_EXCEPTION_VEC_BITS
from ut_project.scenario_support import (
    concurrent_t3,
    expected_payload,
    expected_request,
    out,
    req,
    single_sample,
)
from ut_project.transactions import Csr, CycleInput, Redirect, RobPtr

LEGAL_MODES = (0, 8, 9)
BOUNDARY_VALUES = (0, 1, 2, 127, 128, 253, 254, 255)


def _seed_and_rng(request):
    """Read the task seed that the native fixture also wires into Verilator."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    return seed, random.Random(seed)


def _model_expected(env, csr=None):
    exp = env.expected_output(csr)
    assert exp is not None, "model has no known current exception"
    return {
        "vaddr": int(exp.vaddr),
        "gpaddr": int(exp.gpaddr),
        "isForVSnonLeafPTE": int(exp.isForVSnonLeafPTE),
    }


def _rob(rng, *, boundary=False):
    flag = rng.randint(0, 1)
    if boundary and rng.random() < 0.7:
        value = rng.choice(BOUNDARY_VALUES)
    else:
        value = rng.randint(0, 255)
    return RobPtr(flag, value, rng.randint(0, 1))


def _rand_legal_csr(rng):
    return Csr(
        satp_mode=rng.choice(LEGAL_MODES),
        vsatp_mode=rng.choice(LEGAL_MODES),
        hgatp_mode=rng.choice(LEGAL_MODES),
        priv_virt=rng.randint(0, 1),
        priv_dmode=rng.randint(0, 3),
    )


def _rand_illegal_csr(rng):
    bad = rng.choice([v for v in range(16) if v not in LEGAL_MODES])
    which = rng.choice(("satp", "vsatp", "hgatp"))
    if which == "satp":
        return Csr(
            satp_mode=bad,
            vsatp_mode=rng.choice(LEGAL_MODES),
            hgatp_mode=rng.choice(LEGAL_MODES),
            priv_virt=0,
            priv_dmode=rng.choice((0, 1, 2)),
        )
    if which == "vsatp":
        return Csr(
            satp_mode=rng.choice(LEGAL_MODES),
            vsatp_mode=bad,
            hgatp_mode=rng.choice(LEGAL_MODES),
            priv_virt=1,
            priv_dmode=rng.randint(0, 3),
        )
    return Csr(
        satp_mode=rng.choice(LEGAL_MODES),
        vsatp_mode=0,
        hgatp_mode=bad,
        priv_virt=1,
        priv_dmode=rng.randint(0, 3),
    )


def _exc_mask(rng, port, *, force_nonzero=False, force_zero=False):
    if force_zero:
        return 0
    bits = EXPORTED_EXCEPTION_VEC_BITS[port]
    mask = 0
    for bit in bits:
        if rng.random() < 0.25:
            mask |= 1 << bit
    if force_nonzero and mask == 0:
        mask = 1 << rng.choice(bits)
    return mask


def _request(
    rng,
    port,
    *,
    valid=1,
    force_nonzero=False,
    force_zero=False,
    boundary_rob=False,
    robIdx=None,
    exceptionVec=None,
    vaddr=None,
    gpaddr=None,
    vaNeedExt=None,
    isHyper=None,
    isForVSnonLeafPTE=None,
):
    if exceptionVec is None:
        exceptionVec = _exc_mask(
            rng, port, force_nonzero=force_nonzero, force_zero=force_zero
        )
    if robIdx is None:
        robIdx = _rob(rng, boundary=boundary_rob)
    if vaddr is None:
        vaddr = rng.getrandbits(64)
    if gpaddr is None:
        gpaddr = rng.getrandbits(64)
    if vaNeedExt is None:
        vaNeedExt = rng.randint(0, 1)
    if isHyper is None:
        isHyper = rng.randint(0, 1)
    if isForVSnonLeafPTE is None:
        isForVSnonLeafPTE = rng.randint(0, 1)
    return req(
        port,
        robIdx=robIdx,
        exceptionVec=exceptionVec,
        vaddr=vaddr,
        gpaddr=gpaddr,
        vaNeedExt=vaNeedExt,
        isHyper=isHyper,
        isForVSnonLeafPTE=isForVSnonLeafPTE,
        valid=valid,
    )


def _random_older(rng, base):
    for _ in range(200):
        cand = _rob(rng, boundary=True)
        if rob_is_older(cand, base):
            return cand
    if base.value > 0:
        return RobPtr(base.flag, base.value - 1, 0)
    return RobPtr(1 - base.flag, 255, 0)


def _random_older_not_flushed(rng, base, redirect):
    for _ in range(400):
        cand = _rob(rng, boundary=True)
        if rob_is_older(cand, base) and not need_flush(cand, redirect):
            return cand
    if base.value > 0:
        return RobPtr(base.flag, base.value - 1, base.isFormer)
    return RobPtr(1 - base.flag, 255, base.isFormer)


def _va_mid(payload, csr):
    if not payload.vaNeedExt:
        return "M-VA-DIRECT-PASS"
    is_virt = bool(csr.priv_virt or payload.isHyper)
    dmode, satp = csr.priv_dmode, csr.satp_mode
    vsatp, hgatp = csr.vsatp_mode, csr.hgatp_mode
    if is_virt:
        if vsatp == 0:
            if hgatp == 0:
                return "M-VA-BARE"
            if hgatp == 8:
                return "M-VA-SV39X4"
            if hgatp == 9:
                return "M-VA-SV48X4"
        elif vsatp == 8:
            return "M-VA-MODE-PRIORITY" if hgatp in (8, 9) else "M-VA-SV39"
        elif vsatp == 9:
            return "M-VA-MODE-PRIORITY" if hgatp in (8, 9) else "M-VA-SV48"
    else:
        if dmode == 3:
            return "M-VA-MODE-PRIORITY" if satp in (8, 9) else "M-VA-BARE"
        if satp == 0:
            return "M-VA-BARE"
        if satp == 8:
            return "M-VA-SV39"
        if satp == 9:
            return "M-VA-SV48"
    return "M-VA-MODE-PRIORITY"


def _flush_mid(cand_rob, redirect):
    if not redirect.valid:
        return "M-FLUSH-VALID-OFF"
    r = redirect.robIdx
    same_slot = cand_rob.flag == r.flag and cand_rob.value == r.value
    if same_slot and cand_rob.isFormer == r.isFormer:
        return "M-FLUSH-LEVEL-SAME-FORMER"
    if same_slot and cand_rob.isFormer != r.isFormer:
        return "M-FLUSH-ISFORMER-TRANSITION"
    return "M-FLUSH-AGE-RELATION"


# ---------------------------------------------------------------------------
# FG-IN / CK-ADMIT
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-ADMIT-PORT-BASICS")
@pytest.mark.asyncio
async def test_random_admit_port_basics(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for idx in range(12):
        port = rng.randrange(8)
        csr = _rand_legal_csr(rng)
        await env.reset()
        if idx < 4:
            r = _request(
                rng,
                port,
                valid=0 if idx % 2 == 0 else 1,
                force_zero=True,
            )
        else:
            r = _request(rng, port, valid=1, force_nonzero=True)
        acc, snap = await single_sample(env, r, csr=csr)
        expected = _model_expected(env, csr)
        if acc.accepted:
            assert expected == expected_request(r, csr)
            ut_check("M-ADMIT-OR-SINGLE-MULTI", expected=expected,
                     actual=out(snap))
        else:
            ut_check("M-ADMIT-INVALID-REJECT", expected=expected,
                     actual=out(snap))

    for port in (0, 3, 5, 7):
        csr = _rand_legal_csr(rng)
        await env.reset()
        bit = rng.choice(EXPORTED_EXCEPTION_VEC_BITS[port])
        r = _request(rng, port, valid=1, exceptionVec=1 << bit)
        acc, snap = await single_sample(env, r, csr=csr)
        assert acc.accepted is True
        mid = {
            0: "M-ADMIT-PORT-BITS-0126",
            3: "M-ADMIT-PORT-BITS-34",
            5: "M-ADMIT-PORT-BITS-5",
            7: "M-ADMIT-PORT-BITS-7",
        }[port]
        ut_check(mid, expected=expected_request(r, csr), actual=out(snap))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-ADMIT-PAYLOAD")
@pytest.mark.asyncio
async def test_random_admit_payload(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for idx in range(10):
        port = rng.randrange(8)
        csr = _rand_legal_csr(rng)
        r = _request(rng, port, valid=1, force_nonzero=True)
        await env.reset()
        if idx % 4 == 3:
            noise_port = rng.choice([p for p in range(8) if p != port])
            noise = _request(rng, noise_port, valid=0)
            t3, t4 = await concurrent_t3(env, (r, noise), csr)
            exp = expected_request(r, csr)
            ut_check("M-ADMIT-NO-SIDE-EFFECT", expected=[exp, exp],
                     actual=[out(t3), out(t4)])
        else:
            acc, snap = await single_sample(env, r, csr=csr)
            assert acc.accepted is True
            exp = expected_request(r, csr)
            mid = (
                "M-ADMIT-PAYLOAD-EXT"
                if effective_payload(r).vaNeedExt
                else "M-ADMIT-PAYLOAD-PASS"
            )
            ut_check(mid, expected=exp, actual=out(snap))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-ADMIT-CONCURRENT")
@pytest.mark.asyncio
async def test_random_admit_concurrent(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(10):
        csr = _rand_legal_csr(rng)
        n = rng.randint(2, 8)
        ports = rng.sample(range(8), n)
        reqs = []
        for j, port in enumerate(ports):
            if j == 0:
                r = _request(rng, port, valid=1, force_nonzero=True,
                             boundary_rob=True)
            else:
                mode = rng.random()
                if mode < 0.25:
                    r = _request(rng, port, valid=0, boundary_rob=True)
                elif mode < 0.5:
                    r = _request(rng, port, valid=1, force_zero=True,
                                 boundary_rob=True)
                else:
                    r = _request(rng, port, valid=1, force_nonzero=True,
                                 boundary_rob=True)
            reqs.append(r)
        await env.reset()
        t3, t4 = await concurrent_t3(env, reqs, csr)
        exp = _model_expected(env, csr)
        ut_check("M-ADMIT-CONCURRENT-ONLY-OLDEST",
                 expected=[exp, exp], actual=[out(t3), out(t4)])
        ut_check("M-ADMIT-LATENCY-CONCURRENT",
                 expected=[exp, exp], actual=[out(t3), out(t4)])

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-IN / CK-FLUSH
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-RELATION")
@pytest.mark.asyncio
async def test_random_flush_relation(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(12):
        csr = _rand_legal_csr(rng)
        port = rng.randrange(8)
        cand_rob = _rob(rng, boundary=True)
        cand = _request(rng, port, valid=1, force_nonzero=True,
                        robIdx=cand_rob)
        if rng.random() < 0.15:
            redirect = Redirect(
                valid=0,
                level=rng.randint(0, 1),
                robIdx=_rob(rng, boundary=True),
            )
        else:
            mode = rng.random()
            if mode < 0.4:
                redir_rob = RobPtr(
                    cand_rob.flag, cand_rob.value, cand_rob.isFormer
                )
            elif mode < 0.7:
                redir_rob = RobPtr(
                    cand_rob.flag, cand_rob.value, 1 - cand_rob.isFormer
                )
            else:
                redir_rob = _rob(rng, boundary=True)
            redirect = Redirect(
                valid=1, level=rng.randint(0, 1), robIdx=redir_rob
            )
        hit = need_flush(cand_rob, redirect)
        await env.reset()
        acc, snap = await single_sample(env, cand, csr=csr, redirect=redirect)
        assert acc.accepted is (not hit), (acc, hit)
        expected = (
            _model_expected(env, csr) if hit else expected_request(cand, csr)
        )
        ut_check(_flush_mid(cand_rob, redirect), expected=expected,
                 actual=out(snap))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-STAGES")
@pytest.mark.asyncio
async def test_random_flush_stages(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for idx in range(10):
        csr = _rand_legal_csr(rng)
        port = rng.randrange(8)
        cand_rob = _rob(rng, boundary=True)
        cand = _request(rng, port, valid=1, force_nonzero=True,
                        robIdx=cand_rob)
        hit = idx % 2 == 0
        redirect = Redirect(
            valid=1 if hit else 0, level=1, robIdx=cand_rob
        )
        stage = (
            ("s0", "s1", "s2")[idx % 3]
            if idx < 6
            else ("current_noout", "current_without")[idx % 2]
        )
        await env.reset()
        if stage == "s0":
            await env.drive_cycle(
                CycleInput(requests=(cand,), redirect=redirect, csr=csr)
            )
            await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            t3 = await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            ut_check("M-FLUSH-S0", expected=_model_expected(env, csr),
                     actual=out(t3))
        elif stage == "s1":
            await env.drive_cycle(
                CycleInput(requests=(cand,), redirect=Redirect(), csr=csr)
            )
            await env.drive_cycle(
                CycleInput(requests=(), redirect=redirect, csr=csr)
            )
            t3 = await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            ut_check("M-FLUSH-S1", expected=_model_expected(env, csr),
                     actual=out(t3))
        elif stage == "s2":
            await env.drive_cycle(
                CycleInput(requests=(cand,), redirect=Redirect(), csr=csr)
            )
            await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            t3 = await env.drive_cycle(
                CycleInput(requests=(), redirect=redirect, csr=csr)
            )
            ut_check("M-FLUSH-S2", expected=_model_expected(env, csr),
                     actual=out(t3))
        elif stage == "current_noout":
            acc, _ = await single_sample(env, cand, csr=csr)
            assert acc.accepted is True
            base_exp = expected_request(cand, csr)
            hit_redir = Redirect(valid=1, level=1, robIdx=cand_rob)
            t_conf = await env.drive_cycle(
                CycleInput(requests=(), redirect=hit_redir, csr=csr)
            )
            t_next = await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            exp_next = _model_expected(env, csr)
            ut_check("M-FLUSH-CURRENT-HOLD-NOOUT",
                     expected=[base_exp, exp_next],
                     actual=[out(t_conf), out(t_next)])
        else:
            acc, _ = await single_sample(env, cand, csr=csr)
            assert acc.accepted is True
            cand_rob2 = _random_older(rng, cand_rob)
            port2 = rng.choice([p for p in range(8) if p != port])
            cand2 = _request(rng, port2, valid=1, force_nonzero=True,
                             robIdx=cand_rob2)
            hit_redir = Redirect(valid=1, level=1, robIdx=cand_rob)
            assert need_flush(cand_rob2, hit_redir) is False
            cand2_exp = expected_request(cand2, csr)
            await env.drive_cycle(
                CycleInput(requests=(cand2,), redirect=Redirect(), csr=csr)
            )
            await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            t3 = await env.drive_cycle(
                CycleInput(requests=(), redirect=hit_redir, csr=csr)
            )
            t4 = await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            ut_check("M-FLUSH-CURRENT-WITH-OUT",
                     expected=[cand2_exp, cand2_exp],
                     actual=[out(t3), out(t4)])

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-WRAP")
@pytest.mark.asyncio
async def test_random_flush_wrap(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(12):
        csr = _rand_legal_csr(rng)
        port = rng.randrange(8)
        cand_rob = _rob(rng, boundary=True)
        cand = _request(rng, port, valid=1, force_nonzero=True,
                        robIdx=cand_rob)
        if rng.random() < 0.5:
            redir_rob = RobPtr(
                cand_rob.flag, cand_rob.value, 1 - cand_rob.isFormer
            )
        else:
            redir_rob = _rob(rng, boundary=True)
        redirect = Redirect(
            valid=1, level=rng.randint(0, 1), robIdx=redir_rob
        )
        hit = need_flush(cand_rob, redirect)
        await env.reset()
        acc, snap = await single_sample(env, cand, csr=csr, redirect=redirect)
        assert acc.accepted is (not hit), (acc, hit)
        expected = (
            _model_expected(env, csr) if hit else expected_request(cand, csr)
        )
        same_slot = (
            cand_rob.flag == redir_rob.flag
            and cand_rob.value == redir_rob.value
        )
        mid = (
            "M-FLUSH-WRAP-EQUAL" if same_slot else "M-FLUSH-WRAP-FLAG"
        )
        ut_check(mid, expected=expected, actual=out(snap))

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-SELECT / CK-SEL-OLDEST
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-SEL-GROUP")
@pytest.mark.asyncio
async def test_random_select_group(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for idx in range(10):
        csr = _rand_legal_csr(rng)
        group = idx % 2
        ports = list(range(group * 4, group * 4 + 4))
        reqs = []
        for j, port in enumerate(ports):
            if j == 0 or rng.random() < 0.65:
                r = _request(rng, port, valid=1, force_nonzero=True,
                             boundary_rob=True)
            elif rng.random() < 0.5:
                r = _request(rng, port, valid=0, boundary_rob=True)
            else:
                r = _request(rng, port, valid=1, force_zero=True,
                             boundary_rob=True)
            reqs.append(r)
        await env.reset()
        t3, t4 = await concurrent_t3(env, reqs, csr)
        exp = _model_expected(env, csr)
        mid = "M-SEL-GROUP0" if group == 0 else "M-SEL-GROUP1"
        ut_check(mid, expected=[exp, exp], actual=[out(t3), out(t4)])

    # Noise-filtering samples: an older but invalid/no-exception port must
    # not beat a valid winner.
    for _ in range(3):
        csr = _rand_legal_csr(rng)
        winner_port = rng.choice((0, 1, 4, 5))
        noise_port = rng.choice(
            [p for p in range(8) if p != winner_port]
        )
        winner = _request(rng, winner_port, valid=1, force_nonzero=True)
        noise_rob = _random_older(rng, winner.robIdx)
        noise = _request(
            rng, noise_port, valid=0, robIdx=noise_rob
        )
        await env.reset()
        t3, t4 = await concurrent_t3(env, (winner, noise), csr)
        exp = expected_request(winner, csr)
        ut_check("M-SEL-INVALID-IGNORE", expected=exp, actual=out(t3))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-SEL-CROSS")
@pytest.mark.asyncio
async def test_random_select_cross(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for idx in range(10):
        csr = _rand_legal_csr(rng)
        mode = idx % 3
        if mode == 0:
            ports = rng.sample(range(0, 4), rng.randint(1, 4))
        elif mode == 1:
            ports = rng.sample(range(4, 8), rng.randint(1, 4))
        else:
            ports = (
                rng.sample(range(0, 4), rng.randint(1, 2))
                + rng.sample(range(4, 8), rng.randint(1, 2))
            )
        reqs = [
            _request(rng, p, valid=1, force_nonzero=True, boundary_rob=True)
            for p in ports
        ]
        await env.reset()
        t3, t4 = await concurrent_t3(env, reqs, csr)
        exp = _model_expected(env, csr)
        groups = {0 if r.port < 4 else 1 for r in reqs}
        mid = (
            "M-SEL-ONE-GROUP"
            if len(groups) == 1
            else "M-SEL-PAYLOAD-INTEGRITY"
        )
        ut_check(mid, expected=[exp, exp], actual=[out(t3), out(t4)])

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-SEL-AGE-BOUNDARY")
@pytest.mark.asyncio
async def test_random_select_age_boundary(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for idx in range(12):
        csr = _rand_legal_csr(rng)
        if idx % 2 == 0:
            group = rng.randrange(2)
            ports = rng.sample(range(group * 4, group * 4 + 4), 2)
        else:
            ports = [rng.randrange(0, 4), rng.randrange(4, 8)]
        rob0 = _rob(rng, boundary=True)
        if idx % 3 == 0:
            rob1 = RobPtr(rob0.flag, rob0.value, 1 - rob0.isFormer)
        else:
            rob1 = _rob(rng, boundary=True)
        r0 = _request(rng, ports[0], valid=1, force_nonzero=True, robIdx=rob0)
        r1 = _request(rng, ports[1], valid=1, force_nonzero=True, robIdx=rob1)
        await env.reset()
        t3, t4 = await concurrent_t3(env, (r0, r1), csr)
        exp = _model_expected(env, csr)
        if rob0.flag == rob1.flag and rob0.value == rob1.value:
            mid = "M-SEL-AGE-ISFORMER"
        elif rob0.flag != rob1.flag:
            mid = "M-SEL-AGE-FLAG-DIFF"
        else:
            mid = "M-SEL-AGE-WRAP-VALUE"
        ut_check(mid, expected=[exp, exp], actual=[out(t3), out(t4)])

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-HIST / CK-HIST-UPDATE
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-HIST-REPLACE-HOLD")
@pytest.mark.asyncio
async def test_random_hist_replace_hold(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    csr = _rand_legal_csr(rng)
    await env.reset()
    first = _request(rng, rng.randrange(8), valid=1, force_nonzero=True,
                     boundary_rob=True)
    acc, snap0 = await single_sample(env, first, csr=csr)
    assert acc.accepted is True
    ut_check("M-HIST-FIRST-LOAD", expected=expected_request(first, csr),
             actual=out(snap0))

    for _ in range(6):
        if rng.random() < 0.25:
            reqs = ()
        else:
            ports = rng.sample(range(8), rng.randint(1, 2))
            items = []
            for port in ports:
                mode = rng.random()
                if mode < 0.15:
                    r = _request(rng, port, valid=0, boundary_rob=True)
                elif mode < 0.3:
                    r = _request(rng, port, valid=1, force_zero=True,
                                 boundary_rob=True)
                else:
                    r = _request(rng, port, valid=1, force_nonzero=True,
                                 boundary_rob=True)
                items.append(r)
            reqs = tuple(items)
        before_excp = env.model.current_excp
        snap = await env.drive_cycle(
            CycleInput(requests=reqs, redirect=Redirect(), csr=csr)
        )
        exp = _model_expected(env, csr)
        if env.model.current_excp != before_excp:
            ut_check("M-HIST-REPLACE-OLDER", expected=exp, actual=out(snap))
            ut_check("M-HIST-REPLACE-PAYLOAD", expected=exp, actual=out(snap))
        elif not reqs:
            ut_check("M-HIST-IDLE-HOLD", expected=exp, actual=out(snap))
        else:
            ut_check("M-HIST-HOLD-NEWER", expected=exp, actual=out(snap))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-HIST-CLEAR-LOAD")
@pytest.mark.asyncio
async def test_random_hist_clear_load(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(6):
        csr = _rand_legal_csr(rng)
        await env.reset()
        base = _request(rng, rng.randrange(8), valid=1, force_nonzero=True,
                        boundary_rob=True)
        acc, _ = await single_sample(env, base, csr=csr)
        assert acc.accepted is True
        base_exp = expected_request(base, csr)
        hit_redir = Redirect(valid=1, level=1, robIdx=base.robIdx)
        t_clear = await env.drive_cycle(
            CycleInput(requests=(), redirect=hit_redir, csr=csr)
        )
        # Output hold after the clear-triggering redirect is a prerequisite
        # check for this clear-load scenario; M-HIST-CLEAR-HIT-NOOUT is owned
        # by S-HIST-REDIRECT-CONFLICT and compared by its own nodes.
        assert out(t_clear) == base_exp
        t_load = await env.drive_cycle(
            CycleInput(requests=(), redirect=Redirect(), csr=csr)
        )
        ut_check("M-HIST-CLEAR-THEN-NOOUT-LOAD",
                 expected=_model_expected(env, csr), actual=out(t_load))
        for _ in range(rng.randint(1, 2)):
            t = await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            ut_check("M-HIST-CLEAR-THEN-NOOUT-LOAD",
                     expected=_model_expected(env, csr), actual=out(t))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-HIST-REDIRECT-CONFLICT")
@pytest.mark.asyncio
async def test_random_hist_redirect_conflict(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for idx in range(6):
        csr = _rand_legal_csr(rng)
        case = idx % 3
        await env.reset()
        base = _request(rng, rng.randrange(8), valid=1, force_nonzero=True,
                        boundary_rob=True)
        acc, _ = await single_sample(env, base, csr=csr)
        assert acc.accepted is True
        base_exp = expected_request(base, csr)
        hit_base = Redirect(valid=1, level=1, robIdx=base.robIdx)
        if case == 0:
            t_clear = await env.drive_cycle(
                CycleInput(requests=(), redirect=hit_base, csr=csr)
            )
            ut_check("M-HIST-CLEAR-HIT-NOOUT", expected=base_exp,
                     actual=out(t_clear))
        elif case == 1:
            older_rob = _random_older_not_flushed(
                rng, base.robIdx, hit_base
            )
            assert need_flush(older_rob, hit_base) is False
            older = _request(
                rng, rng.choice([p for p in range(8) if p != base.port]),
                valid=1, force_nonzero=True, robIdx=older_rob,
            )
            older_exp = expected_request(older, csr)
            await env.drive_cycle(
                CycleInput(requests=(older,), redirect=Redirect(), csr=csr)
            )
            await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            t3 = await env.drive_cycle(
                CycleInput(requests=(), redirect=hit_base, csr=csr)
            )
            t4 = await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            ut_check("M-HIST-HIT-WITH-OUT",
                     expected=[older_exp, older_exp],
                     actual=[out(t3), out(t4)])
        else:
            b = rng.randint(10, 250)
            r = rng.randint(0, b - 2)
            v = rng.randint(r + 1, b - 1)
            base2 = _request(
                rng, rng.randrange(8), valid=1, force_nonzero=True,
                robIdx=RobPtr(0, b, 0),
            )
            await env.reset()
            acc2, _ = await single_sample(env, base2, csr=csr)
            assert acc2.accepted is True
            base2_exp = expected_request(base2, csr)
            younger = _request(
                rng, rng.choice([p for p in range(8) if p != base2.port]),
                valid=1, force_nonzero=True, robIdx=RobPtr(1, v, 0),
            )
            redir = Redirect(valid=1, level=0, robIdx=RobPtr(0, r, 0))
            assert need_flush(base2.robIdx, redir) is True
            assert need_flush(younger.robIdx, redir) is False
            assert rob_is_older(younger.robIdx, base2.robIdx) is False
            await env.drive_cycle(
                CycleInput(requests=(younger,), redirect=Redirect(), csr=csr)
            )
            await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            t3 = await env.drive_cycle(
                CycleInput(requests=(), redirect=redir, csr=csr)
            )
            t4 = await env.drive_cycle(
                CycleInput(requests=(), redirect=Redirect(), csr=csr)
            )
            ut_check("M-HIST-HIT-WITH-OUT",
                     expected=[base2_exp, base2_exp],
                     actual=[out(t3), out(t4)])

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-OUT / CK-VA-EXT
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-VA-MODE-SWEEP")
@pytest.mark.asyncio
async def test_random_va_mode_sweep(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(6):
        port = rng.randrange(8)
        csr0 = _rand_legal_csr(rng)
        r = _request(rng, port, valid=1, force_nonzero=True,
                     vaNeedExt=rng.randint(0, 1))
        await env.reset()
        acc, snap0 = await single_sample(env, r, csr=csr0)
        assert acc.accepted is True
        payload = effective_payload(r)
        ut_check(_va_mid(payload, csr0),
                 expected=expected_payload(payload, csr0), actual=out(snap0))
        for _ in range(rng.randint(2, 4)):
            scsr = _rand_legal_csr(rng)
            snap = await env.apply_csr(scsr, check=True)
            ut_check(_va_mid(payload, scsr),
                     expected=expected_payload(payload, scsr),
                     actual=out(snap))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-VA-BOUNDARY")
@pytest.mark.asyncio
async def test_random_va_boundary(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(6):
        port = rng.choice([0, 1, 2, 3, 4, 5, 6])
        csr0 = _rand_legal_csr(rng)
        vaddr = rng.getrandbits(64)
        if rng.random() < 0.5:
            vaddr = rng.getrandbits(50)
        r = _request(rng, port, valid=1, force_nonzero=True,
                     vaddr=vaddr, vaNeedExt=1)
        await env.reset()
        acc, snap0 = await single_sample(env, r, csr=csr0)
        assert acc.accepted is True
        payload = effective_payload(r)
        scans = [csr0] + [_rand_legal_csr(rng) for _ in range(rng.randint(2, 3))]
        for i, scsr in enumerate(scans):
            snap = snap0 if i == 0 else await env.apply_csr(scsr, check=True)
            exp = expected_payload(payload, scsr)
            ut_check("M-VA-BOUNDARY-WIDTH", expected=exp, actual=out(snap))
            is_virt = bool(scsr.priv_virt or payload.isHyper)
            sign_active = (
                (is_virt and scsr.vsatp_mode in (8, 9))
                or (
                    (not is_virt)
                    and scsr.priv_dmode != 3
                    and scsr.satp_mode in (8, 9)
                )
            )
            if sign_active:
                ut_check("M-VA-BOUNDARY-SIGN", expected=exp, actual=out(snap))
            if (payload.vaddr >> 50) != 0:
                ut_check("M-VA-HIGH-BITS", expected=exp, actual=out(snap))

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-VA-INVALID-CSR")
@pytest.mark.asyncio
async def test_random_va_invalid_csr(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(8):
        port = rng.randrange(8)
        legal_csr = _rand_legal_csr(rng)
        r = _request(rng, port, valid=1, force_nonzero=True, vaNeedExt=1)
        await env.reset()
        acc, _ = await single_sample(env, r, csr=legal_csr)
        assert acc.accepted is True
        payload = effective_payload(r)
        icsr = _rand_illegal_csr(rng)
        s1 = await env.apply_csr(icsr, check=False)
        s2 = await env.apply_csr(icsr, check=False)
        expected = {
            "gpaddr": payload.gpaddr,
            "isForVSnonLeafPTE": int(payload.isForVSnonLeafPTE),
            "vaddr_repeatable": True,
        }
        actual = {
            "gpaddr": out(s1)["gpaddr"],
            "isForVSnonLeafPTE": out(s1)["isForVSnonLeafPTE"],
            "vaddr_repeatable": out(s1)["vaddr"] == out(s2)["vaddr"],
        }
        ut_check("M-VA-INVALID-PASSTHRU-STABLE",
                 expected=expected, actual=actual)

    status = await env.finish()
    assert status["completed"] is True


# ---------------------------------------------------------------------------
# FG-OUT / CK-OUT-PASS
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-OUT-PASS-THRU")
@pytest.mark.asyncio
async def test_random_out_pass_thru(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(6):
        csr = _rand_legal_csr(rng)
        await env.reset()
        a = _request(rng, rng.randrange(8), valid=1, force_nonzero=True)
        acc, snap_a = await single_sample(env, a, csr=csr)
        assert acc.accepted is True
        exp_a = expected_request(a, csr)
        current_csr = csr
        for _ in range(rng.randint(1, 3)):
            scsr = _rand_legal_csr(rng)
            snap = await env.apply_csr(scsr, check=True)
            current_csr = scsr
            exp = expected_payload(effective_payload(a), scsr)
            assert out(snap)["gpaddr"] == exp_a["gpaddr"]
            assert out(snap)["isForVSnonLeafPTE"] == exp_a["isForVSnonLeafPTE"]
            ut_check("M-OUT-GPADDR",
                     expected={"gpaddr": exp["gpaddr"]},
                     actual={"gpaddr": out(snap)["gpaddr"]})
            ut_check("M-OUT-PTE",
                     expected={"isForVSnonLeafPTE": exp["isForVSnonLeafPTE"]},
                     actual={"isForVSnonLeafPTE": out(snap)["isForVSnonLeafPTE"]})
        t_idle = await env.idle(1)
        assert out(t_idle)["gpaddr"] == exp_a["gpaddr"]
        assert out(t_idle)["isForVSnonLeafPTE"] == exp_a["isForVSnonLeafPTE"]
        ut_check("M-OUT-GPADDR",
                 expected={"gpaddr": exp_a["gpaddr"]},
                 actual={"gpaddr": out(t_idle)["gpaddr"]})
        ut_check("M-OUT-PTE",
                 expected={"isForVSnonLeafPTE": exp_a["isForVSnonLeafPTE"]},
                 actual={"isForVSnonLeafPTE": out(t_idle)["isForVSnonLeafPTE"]})

        new_rob = _random_older(rng, a.robIdx)
        b = _request(rng, rng.choice([p for p in range(8) if p != a.port]),
                     valid=1, force_nonzero=True, robIdx=new_rob)
        acc2, snap_b = await single_sample(env, b, csr=current_csr)
        assert acc2.accepted is True
        exp_b = expected_request(b, current_csr)
        ut_check("M-OUT-REPLACE-UPDATE",
                 expected=[exp_a, exp_b],
                 actual=[out(snap_a), out(snap_b)])

    status = await env.finish()
    assert status["completed"] is True


@pytest.mark.random
@pytest.mark.scenario("S-OUT-CSR-ISOLATION")
@pytest.mark.asyncio
async def test_random_out_csr_isolation(env, ut_check, request):
    _seed, rng = _seed_and_rng(request)
    for _ in range(6):
        await env.reset()
        a = _request(rng, rng.randrange(8), valid=1, force_nonzero=True)
        csr0 = _rand_legal_csr(rng)
        acc, snap_a = await single_sample(env, a, csr=csr0)
        assert acc.accepted is True
        payload = effective_payload(a)
        exp_list = [expected_payload(payload, csr0)]
        act_list = [out(snap_a)]
        for _ in range(rng.randint(2, 4)):
            scsr = _rand_legal_csr(rng)
            snap = await env.apply_csr(scsr, check=True)
            exp = expected_payload(payload, scsr)
            exp_list.append(exp)
            act_list.append(out(snap))
            assert out(snap)["gpaddr"] == exp_list[0]["gpaddr"]
            assert (
                out(snap)["isForVSnonLeafPTE"]
                == exp_list[0]["isForVSnonLeafPTE"]
            )
        ut_check("M-OUT-CSR-ISOLATION",
                 expected=exp_list, actual=act_list)

    status = await env.finish()
    assert status["completed"] is True
