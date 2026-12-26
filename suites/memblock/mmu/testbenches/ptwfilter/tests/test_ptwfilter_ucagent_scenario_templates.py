"""Scenario implementations for active PTWFilter verification scenarios.

Each test maps one active scenario ID from docs/spec/verification/PTWFilter.md
to legal stimulus, an independent expected result computed by the reference
model, and a real comparison against the compiled DUT through PTWFilterEnv.
Every planned matrix cell is compared with ut_check at the real observation
point.  S-IN-LEGAL is implemented by test_api_functional.py.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.transactions import Ask, Ctx, CycleInput, FlushEvents, Payload

CTX = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x56)
VPN_A = 0x1_2345_6788
VPN_B = 0x2_3456_7890
VPN_C = 0x3_4567_8900
VPN_D = 0x0_9876_5438
TAG35_MASK = (1 << 35) - 1


def _walk_fields(result):
    w = result.expectation.walk
    return (
        w.valid,
        w.vpn if w.valid else None,
        w.s2xlate if w.valid else None,
    )


def _walk_fields_actual(snapshot):
    valid = snapshot.walk_valid
    return (
        valid,
        snapshot.walk_vpn if valid else None,
        snapshot.walk_s2xlate if valid else None,
    )


def _walk_pair(results):
    return (
        [_walk_fields(r) for r in results],
        [_walk_fields_actual(r.snapshot) for r in results],
    )


def _handshake_pair(results):
    expected = []
    actual = []
    for r in results:
        w = r.expectation.walk
        s = r.snapshot
        ready = r.cycle_input.walk_ready
        expected.append((int(bool(w.valid and ready)), w.vpn if w.valid else None))
        actual.append((int(bool(s.walk_valid and ready)), s.walk_vpn if s.walk_valid else None))
    return expected, actual


def _fill_pair(results, *, include_payload=False, include_from_hw=False):
    expected = []
    actual = []
    for r in results:
        f = r.expectation.fill
        s = r.snapshot
        e = [f.valid, f.get_gpa if f.valid else None]
        a = [s.fill_valid, s.fill_get_gpa if s.fill_valid else None]
        if include_payload:
            e.append(f.payload.as_dict() if f.valid else None)
            a.append(dict(s.fill_payload) if s.fill_valid else None)
        if include_from_hw:
            e.append(0)
            a.append(s.fill_from_hw_prefetch)
        expected.append(tuple(e))
        actual.append(tuple(a))
    return expected, actual


def _fill_valid_list(results):
    return [r.expectation.fill.valid for r in results], [
        r.snapshot.fill_valid for r in results
    ]


async def _finish_clean(env, *, outstanding=0):
    env.check_widths()
    assert env.width_issues() == {}
    summary = await env.finish()
    assert summary == {
        "cycles": summary["cycles"],
        "outstanding_slots": outstanding,
        "resp_valid": 0,
        "width_issues": 0,
    }
    return summary


def _mode0_fields(vpn, *, asid, level=3, n=0, g=0, tag=None, addr_low=None, **extra):
    fields = {
        "s2xlate": 0,
        "s1_entry_tag": ((vpn >> 3) & TAG35_MASK) if tag is None else tag,
        "s1_entry_asid": asid,
        "s1_entry_level": level,
        "s1_entry_n": n,
        "s1_entry_perm_g": g,
        "s1_entry_v": 1,
        "s1_addr_low": (vpn & 7) if addr_low is None else addr_low,
    }
    fields.update(extra)
    return fields


def _mode1_fields(vpn, *, vmid, asid, level=3, n=0, g=0, tag=None, addr_low=None, **extra):
    fields = {
        "s2xlate": 1,
        "s1_entry_tag": ((vpn >> 3) & TAG35_MASK) if tag is None else tag,
        "s1_entry_vmid": vmid,
        "s1_entry_asid": asid,
        "s1_entry_level": level,
        "s1_entry_n": n,
        "s1_entry_perm_g": g,
        "s1_entry_v": 1,
        "s1_addr_low": (vpn & 7) if addr_low is None else addr_low,
    }
    fields.update(extra)
    return fields


def _mode2_fields(vpn, *, vmid, level=3, n=0, tag=None, **extra):
    fields = {
        "s2xlate": 2,
        "s2_entry_tag": vpn if tag is None else tag,
        "s2_entry_vmid": vmid,
        "s2_entry_level": level,
        "s2_entry_n": n,
    }
    fields.update(extra)
    return fields


def _mode3_fields(
    vpn,
    *,
    vmid,
    asid,
    s1_level=3,
    s2_level=3,
    s1_n=0,
    s2_n=0,
    g=0,
    tag=None,
    addr_low=None,
    **extra,
):
    fields = {
        "s2xlate": 3,
        "s1_entry_tag": ((vpn >> 3) & TAG35_MASK) if tag is None else tag,
        "s1_entry_vmid": vmid,
        "s1_entry_asid": asid,
        "s1_entry_level": s1_level,
        "s2_entry_level": s2_level,
        "s1_entry_n": s1_n,
        "s2_entry_n": s2_n,
        "s1_entry_perm_g": g,
        "s1_entry_v": 1,
        "s1_addr_low": (vpn & 7) if addr_low is None else addr_low,
    }
    fields.update(extra)
    return fields


def _s1_addr_with_bit(vpn, bit):
    tag = (vpn >> 3) & TAG35_MASK
    low = vpn & 7
    if bit is None:
        return tag, low
    if bit < 3:
        low ^= 1 << bit
    else:
        tag ^= 1 << (bit - 3)
    return tag, low


async def _single_reply_case(env, ctx, ask, reply):
    await env.reset()
    await env.step(CycleInput(ctx=ctx, ask=ask))
    await env.step(CycleInput(ctx=ctx, reply_valid=1, reply=reply))
    r_cmp = await env.step(CycleInput(ctx=ctx))
    r_after = await env.step(CycleInput(ctx=ctx))
    return r_cmp, r_after


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-LEVEL0-N0")
async def test_hit_level0_n0(uca_ptwfilter_env, ut_check):
    """S-HIT-LEVEL0-N0 / M-HIT-M0-IDX, M-HIT-NON0-FULL.

    Stimulus: mode 0 with L=0,N=0 and vpn[37:3] tag matching but the selected
    valididx bit false, then the same slot with the selected valididx true;
    modes 1/2/3 with L=0,N=0 and matching high address bits but a low-bit
    difference across the full 38-bit address, then matching controls.
    Expected (ORACLE-MATCH L=0,N=0 branch): mode 0 misses when the selected
    valididx is false and hits when true; modes 1/2/3 compare all 38 bits so
    the low-bit difference misses and the exact address hits and releases.
    Completion: compare non-hit and hit fill validity, getGpa and release for
    every mode.
    """
    env = uca_ptwfilter_env
    vpn = VPN_A
    low_index = vpn & 7
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=vpn, s2xlate=0, get_gpa=1)))
    valididx_miss = {
        f"s1_valididx_{i}": (0 if i == low_index else 1) for i in range(8)
    }
    miss_fields = _mode0_fields(
        vpn, asid=CTX.satp_asid, level=0, n=0, **valididx_miss
    )
    hit_fields = dict(miss_fields)
    hit_fields[f"s1_valididx_{low_index}"] = 1

    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=Payload(**miss_fields)))
    r_miss = await env.step(CycleInput(ctx=CTX))
    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=Payload(**hit_fields)))
    r_hit = await env.step(CycleInput(ctx=CTX))
    r_after = await env.step(CycleInput(ctx=CTX))

    assert r_miss.expectation.fill.valid == 0
    assert r_miss.expectation.walk.valid == 1
    assert r_hit.expectation.fill.valid == 1
    assert r_hit.expectation.fill.get_gpa == 1
    assert r_after.expectation.walk.valid == 0

    expected = {
        "miss_fill_valid": r_miss.expectation.fill.valid,
        "miss_retained_walk_valid": r_miss.expectation.walk.valid,
        "hit_fill_valid": r_hit.expectation.fill.valid,
        "hit_get_gpa": r_hit.expectation.fill.get_gpa,
        "post_release_walk_valid": r_after.expectation.walk.valid,
    }
    actual = {
        "miss_fill_valid": r_miss.snapshot.fill_valid,
        "miss_retained_walk_valid": r_miss.snapshot.walk_valid,
        "hit_fill_valid": r_hit.snapshot.fill_valid,
        "hit_get_gpa": r_hit.snapshot.fill_get_gpa,
        "post_release_walk_valid": r_after.snapshot.walk_valid,
    }
    ut_check("M-HIT-M0-IDX", expected=expected, actual=actual)

    records = []
    for mode in (1, 2, 3):
        await env.reset()
        await env.step(
            CycleInput(ctx=CTX, ask=Ask(vpn=vpn, s2xlate=mode, get_gpa=1))
        )
        if mode == 1:
            base = _mode1_fields(
                vpn,
                vmid=CTX.hgatp_vmid & 0x3FFF,
                asid=CTX.vsatp_asid,
                level=0,
                n=0,
            )
            miss = dict(base)
            miss["s1_addr_low"] = (vpn & 7) ^ 1
            hit = dict(base)
        elif mode == 2:
            base = _mode2_fields(
                vpn, vmid=CTX.hgatp_vmid & 0x3FFF, level=0, n=0
            )
            miss = dict(base)
            miss["s2_entry_tag"] = vpn ^ 1
            hit = dict(base)
        else:
            base = _mode3_fields(
                vpn,
                vmid=CTX.hgatp_vmid & 0x3FFF,
                asid=CTX.vsatp_asid,
                s1_level=0,
                s2_level=0,
                s1_n=0,
                s2_n=0,
            )
            miss = dict(base)
            miss["s1_addr_low"] = (vpn & 7) ^ 1
            hit = dict(base)
        await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=Payload(**miss)))
        r_miss_m = await env.step(CycleInput(ctx=CTX))
        await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=Payload(**hit)))
        r_hit_m = await env.step(CycleInput(ctx=CTX))
        r_after_m = await env.step(CycleInput(ctx=CTX))
        assert r_miss_m.expectation.fill.valid == 0
        assert r_hit_m.expectation.fill.valid == 1
        assert r_after_m.expectation.walk.valid == 0
        records.append((mode, r_miss_m, r_hit_m, r_after_m))

    expected = [
        (
            mode,
            rm.expectation.fill.valid,
            rh.expectation.fill.valid,
            rh.expectation.fill.get_gpa,
            ra.expectation.walk.valid,
        )
        for mode, rm, rh, ra in records
    ]
    actual = [
        (
            mode,
            rm.snapshot.fill_valid,
            rh.snapshot.fill_valid,
            rh.snapshot.fill_get_gpa,
            ra.snapshot.walk_valid,
        )
        for mode, rm, rh, ra in records
    ]
    ut_check("M-HIT-NON0-FULL", expected=expected, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-CTX-REALTIME")
async def test_hit_ctx_realtime(uca_ptwfilter_env, ut_check):
    """S-HIT-CTX-REALTIME / M-HIT-CTX-REALTIME.

    Stimulus: deliver a legal reply at edge t under one ctx, then change
    satp_asid, vsatp_asid or hgatp_vmid before the compare cycle, plus an
    unchanged control for each identifier group.
    Expected (ORACLE-HIT live ctx): the compare uses the t+1 live ctx so the
    changed identifier yields no fill and retains the slot, while the control
    at capture ctx fills and releases.
    Completion: paired compare of fill validity, getGpa, release and retained
    walk validity for changed versus control groups.
    """
    env = uca_ptwfilter_env
    async def run_group(mode, cap_ctx, chg_ctx, vpn, fields, get_gpa):
        await env.reset()
        await env.step(
            CycleInput(
                ctx=cap_ctx, ask=Ask(vpn=vpn, s2xlate=mode, get_gpa=get_gpa)
            )
        )
        await env.step(
            CycleInput(ctx=cap_ctx, reply_valid=1, reply=Payload(**fields))
        )
        r_chg = await env.step(CycleInput(ctx=chg_ctx))
        r_rearm = await env.step(
            CycleInput(ctx=cap_ctx, reply_valid=1, reply=Payload(**fields))
        )
        r_ctrl = await env.step(CycleInput(ctx=cap_ctx))
        r_after = await env.step(CycleInput(ctx=cap_ctx))
        assert r_chg.expectation.fill.valid == 0
        assert r_rearm.expectation.walk.valid == 1
        assert r_ctrl.expectation.fill.valid == 1
        assert r_ctrl.expectation.fill.get_gpa == get_gpa
        assert r_after.expectation.walk.valid == 0
        return r_chg, r_rearm, r_ctrl, r_after

    ctx_cap0 = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x56)
    ctx_chg_satp = Ctx(satp_asid=0x13, vsatp_asid=0x34, hgatp_vmid=0x56)
    fields0 = _mode0_fields(VPN_A, asid=0x12, level=3, **{"s1_entry_ppn": 0x101})
    groups = []

    groups.append(
        (
            "mode0_satp_changed",
            await run_group(
                0, ctx_cap0, ctx_chg_satp, VPN_A, fields0, 1
            ),
        )
    )

    ctx_cap1 = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x56)
    ctx_chg_vsatp = Ctx(satp_asid=0x12, vsatp_asid=0x35, hgatp_vmid=0x56)
    fields1 = _mode1_fields(
        VPN_B, vmid=0x56, asid=0x34, level=3, **{"s1_entry_ppn": 0x102}
    )
    groups.append(
        (
            "mode1_vsatp_changed",
            await run_group(
                1, ctx_cap1, ctx_chg_vsatp, VPN_B, fields1, 1
            ),
        )
    )

    ctx_chg_hgatp = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x57)
    groups.append(
        (
            "mode1_hgatp_changed",
            await run_group(
                1, ctx_cap1, ctx_chg_hgatp, VPN_B, fields1, 1
            ),
        )
    )

    expected = []
    actual = []
    for name, (r_chg, r_rearm, r_ctrl, r_after) in groups:
        expected.append(
            {
                "group": name,
                "changed_fill_valid": r_chg.expectation.fill.valid,
                "changed_fill_get_gpa": None,
                "changed_retained_walk_valid": r_rearm.expectation.walk.valid,
                "control_fill_valid": r_ctrl.expectation.fill.valid,
                "control_fill_get_gpa": r_ctrl.expectation.fill.get_gpa,
                "control_released_walk_valid": r_after.expectation.walk.valid,
            }
        )
        actual.append(
            {
                "group": name,
                "changed_fill_valid": r_chg.snapshot.fill_valid,
                "changed_fill_get_gpa": None
                if not r_chg.snapshot.fill_valid
                else r_chg.snapshot.fill_get_gpa,
                "changed_retained_walk_valid": r_rearm.snapshot.walk_valid,
                "control_fill_valid": r_ctrl.snapshot.fill_valid,
                "control_fill_get_gpa": r_ctrl.snapshot.fill_get_gpa,
                "control_released_walk_valid": r_after.snapshot.walk_valid,
            }
        )
    ut_check("M-HIT-CTX-REALTIME", expected=expected, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-CONSEC")
async def test_hit_consec(uca_ptwfilter_env, ut_check):
    """S-HIT-CONSEC / M-HIT-CONSEC, M-HIT-INVALID-HOLD, M-HIT-NO-BYPASS.

    Stimulus: consecutive valid replies (matching slots then a non-matching
    reply), an invalid reply cycle before a later compare, and a new ask on
    the same edge as a reply covering that key.
    Expected (ORACLE-HIT per-cycle registered payload and live ctx): each
    reply is registered at its edge and compared on the next cycle, back-to-
    back hits fill consecutively with the matching payload, an invalid reply
    holds its payload but produces no fill, and a same-edge reply never
    bypasses combinationally to suppress or fill the new ask.
    Completion: per-cycle fill valid/data/release and the same-cycle
    no-bypass control are compared.
    """
    # Subcase 1: alternating consecutive replies, back-to-back hits.
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=0)))
    reply_a = Payload(
        **_mode0_fields(
            VPN_A, asid=CTX.satp_asid, level=3,
            **{"s1_entry_ppn": 0x111, "s2_entry_tag": 0x2AA},
        )
    )
    reply_b = Payload(
        **_mode0_fields(
            VPN_B, asid=CTX.satp_asid, level=3,
            **{"s1_entry_ppn": 0x222, "s2_entry_tag": 0x2BB},
        )
    )
    reply_c = Payload(
        **_mode0_fields(
            VPN_A, asid=0x99, level=3,
            **{"s1_entry_ppn": 0x333, "s2_entry_tag": 0x2CC},
        )
    )
    r_a = await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=reply_a))
    r_b = await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=reply_b))
    r_c = await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=reply_c))
    r_d = await env.step(CycleInput(ctx=CTX))
    assert r_a.expectation.fill.valid == 0
    assert r_b.expectation.fill.valid == 1
    assert r_b.expectation.fill.get_gpa == 1
    assert r_c.expectation.fill.valid == 1
    assert r_c.expectation.fill.get_gpa == 0
    assert r_d.expectation.fill.valid == 0
    expected, actual = _fill_pair(
        [r_b, r_c, r_d], include_payload=True, include_from_hw=True
    )
    ut_check("M-HIT-CONSEC", expected=expected, actual=actual)

    # Subcase 2: invalid reply cycle holds payload but yields no fill even when
    # a later valid slot would match the held payload under the live ctx.
    await env.reset()
    ctx_a = Ctx(satp_asid=0x99, vsatp_asid=0x34, hgatp_vmid=0x56)
    ctx_b = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x56)
    hold = Payload(
        **_mode0_fields(
            VPN_C, asid=0x12, level=3,
            **{"s1_entry_ppn": 0x444, "s2_entry_tag": 0x2DD},
        )
    )
    r_reg = await env.step(CycleInput(ctx=ctx_a, reply_valid=1, reply=hold))
    r_invalid = await env.step(
        CycleInput(
            ctx=ctx_a,
            reply_valid=0,
            ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1),
        )
    )
    r_compare = await env.step(CycleInput(ctx=ctx_b))
    r_fresh = await env.step(CycleInput(ctx=ctx_b, reply_valid=1, reply=hold))
    r_hit = await env.step(CycleInput(ctx=ctx_b))
    r_after = await env.step(CycleInput(ctx=ctx_b))
    assert r_invalid.expectation.fill.valid == 0
    assert r_compare.expectation.fill.valid == 0
    assert r_compare.expectation.walk.valid == 1
    assert r_hit.expectation.fill.valid == 1
    assert r_after.expectation.walk.valid == 0
    expected = {
        "invalid_cycle_fill_valid": r_invalid.expectation.fill.valid,
        "held_fill_valid": r_compare.expectation.fill.valid,
        "held_fill_payload": r_compare.expectation.fill.payload.as_dict(),
        "held_from_hw": 0,
        "fresh_reply_fill_valid": r_hit.expectation.fill.valid,
        "fresh_reply_payload": r_hit.expectation.fill.payload.as_dict(),
    }
    actual = {
        "invalid_cycle_fill_valid": r_invalid.snapshot.fill_valid,
        "held_fill_valid": r_compare.snapshot.fill_valid,
        "held_fill_payload": dict(r_compare.snapshot.fill_payload),
        "held_from_hw": r_compare.snapshot.fill_from_hw_prefetch,
        "fresh_reply_fill_valid": r_hit.snapshot.fill_valid,
        "fresh_reply_payload": dict(r_hit.snapshot.fill_payload),
    }
    ut_check("M-HIT-INVALID-HOLD", expected=expected, actual=actual)

    # Subcase 3: no combinational bypass from the same-cycle reply.
    await env.reset()
    bypass_reply = Payload(
        **_mode0_fields(
            VPN_A, asid=CTX.satp_asid, level=3,
            **{"s1_entry_ppn": 0x555, "s2_entry_tag": 0x2EE},
        )
    )
    r_same = await env.step(
        CycleInput(
            ctx=CTX,
            ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1),
            reply_valid=1,
            reply=bypass_reply,
        )
    )
    r_next = await env.step(CycleInput(ctx=CTX))
    r_after = await env.step(CycleInput(ctx=CTX))
    assert r_same.expectation.fill.valid == 0
    assert r_same.expectation.walk.valid == 0
    assert r_next.expectation.fill.valid == 1
    assert r_next.expectation.fill.get_gpa == 1
    assert r_after.expectation.walk.valid == 0
    expected = {
        "same_cycle_fill_valid": r_same.expectation.fill.valid,
        "same_cycle_walk_valid": r_same.expectation.walk.valid,
        "next_cycle_fill_valid": r_next.expectation.fill.valid,
        "next_cycle_get_gpa": r_next.expectation.fill.get_gpa,
        "next_cycle_payload": r_next.expectation.fill.payload.as_dict(),
        "after_walk_valid": r_after.expectation.walk.valid,
    }
    actual = {
        "same_cycle_fill_valid": r_same.snapshot.fill_valid,
        "same_cycle_walk_valid": r_same.snapshot.walk_valid,
        "next_cycle_fill_valid": r_next.snapshot.fill_valid,
        "next_cycle_get_gpa": r_next.snapshot.fill_get_gpa,
        "next_cycle_payload": dict(r_next.snapshot.fill_payload),
        "after_walk_valid": r_after.snapshot.walk_valid,
    }
    ut_check("M-HIT-NO-BYPASS", expected=expected, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-RESET")
async def test_clear_reset(uca_ptwfilter_env, ut_check):
    """S-CLEAR-RESET / M-CLEAR-RESET-VALID, M-CLEAR-RESET-KEEP.

    Stimulus: with a sent slot, an unsent slot and a registered valid reply
    response, raise asynchronous reset, hold events low for two sampling edges
    then release and submit a new key; also capture a flush event before reset
    to observe delay-chain retention after release.
    Expected (ORACLE-CLEAR reset rules and ORACLE-TABLE): walk and fill valid
    are low during reset; reset clears v, sent and ptwRespValid but not slot
    payloads, response payload or the delay chain; after release the table is
    empty and the new submission allocates from empty, while a residual flush
    event still clears the new submission.
    Completion: compare valid outputs during/after reset, retained data lines,
    new-submission allocation and the residual clear consequence.
    """
    env = uca_ptwfilter_env
    await env.reset()
    p_fields = _mode0_fields(
        VPN_B, asid=CTX.satp_asid, level=3,
        **{
            "s1_entry_ppn": 0x1234,
            "s2_entry_tag": 0x2AA,
            "s2_entry_vmid": 0x77,
            "s1_entry_perm_w": 1,
        },
    )
    reply_p = Payload(**p_fields)

    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=0)))
    r_send = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_reg = await env.step(
        CycleInput(ctx=CTX, reply_valid=1, reply=reply_p)
    )
    r_reset1 = await env.step(CycleInput(ctx=CTX, reset=1))
    r_reset2 = await env.step(CycleInput(ctx=CTX, reset=1))
    r_rel = await env.step(CycleInput(ctx=CTX))
    r_new = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_new_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))

    assert r_send.expectation.walk.valid == 1
    assert r_reset1.expectation.walk.valid == 0
    assert r_reset1.expectation.fill.valid == 0
    assert r_reset2.expectation.walk.valid == 0
    assert r_reset2.expectation.fill.valid == 0
    assert r_rel.expectation.walk.valid == 0
    assert r_rel.expectation.fill.valid == 0
    assert r_new_walk.expectation.walk.valid == 1
    assert r_new_walk.expectation.walk.vpn == VPN_C

    expected = {
        "pre_reset_walk_valid": r_send.expectation.walk.valid,
        "reset1_walk_valid": r_reset1.expectation.walk.valid,
        "reset1_fill_valid": r_reset1.expectation.fill.valid,
        "reset2_walk_valid": r_reset2.expectation.walk.valid,
        "reset2_fill_valid": r_reset2.expectation.fill.valid,
        "released_walk_valid": r_rel.expectation.walk.valid,
        "released_fill_valid": r_rel.expectation.fill.valid,
        "new_key_walk_valid": r_new_walk.expectation.walk.valid,
        "new_key_walk_vpn": r_new_walk.expectation.walk.vpn,
    }
    actual = {
        "pre_reset_walk_valid": r_send.snapshot.walk_valid,
        "reset1_walk_valid": r_reset1.snapshot.walk_valid,
        "reset1_fill_valid": r_reset1.snapshot.fill_valid,
        "reset2_walk_valid": r_reset2.snapshot.walk_valid,
        "reset2_fill_valid": r_reset2.snapshot.fill_valid,
        "released_walk_valid": r_rel.snapshot.walk_valid,
        "released_fill_valid": r_rel.snapshot.fill_valid,
        "new_key_walk_valid": r_new_walk.snapshot.walk_valid,
        "new_key_walk_vpn": r_new_walk.snapshot.walk_vpn,
    }
    ut_check("M-CLEAR-RESET-VALID", expected=expected, actual=actual)

    # Delay-chain retention: capture event before reset, then release and
    # immediately submit a new key on the residual clear edge.
    await env.reset()
    await env.step(CycleInput(ctx=CTX, events=FlushEvents(sfence=1)))
    r_chain_reset = await env.step(CycleInput(ctx=CTX, reset=1))
    r_res_submit = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_res_after = await env.step(CycleInput(ctx=CTX))
    assert r_res_submit.expectation.flush_active == 1
    assert r_res_after.expectation.walk.valid == 0

    expected = {
        "reset_walk_vpn_retained": r_reset1.expectation.walk.vpn,
        "reset_walk_s2xlate_retained": r_reset1.expectation.walk.s2xlate,
        "reset_fill_payload_retained": r_reset1.expectation.fill.payload.as_dict(),
        "released_fill_payload_retained": r_rel.expectation.fill.payload.as_dict(),
        "residual_new_key_walk_valid": r_res_after.expectation.walk.valid,
    }
    actual = {
        "reset_walk_vpn_retained": r_reset1.snapshot.walk_vpn,
        "reset_walk_s2xlate_retained": r_reset1.snapshot.walk_s2xlate,
        "reset_fill_payload_retained": dict(r_reset1.snapshot.fill_payload),
        "released_fill_payload_retained": dict(r_rel.snapshot.fill_payload),
        "residual_new_key_walk_valid": r_res_after.snapshot.walk_valid,
    }
    ut_check("M-CLEAR-RESET-KEEP", expected=expected, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-FIVE")
async def test_clear_five(uca_ptwfilter_env, ut_check):
    """S-CLEAR-FIVE / five M-CLEAR-SRC-* cells.

    Stimulus: for each of sfence_valid, satp_changed, vsatp_changed,
    hgatp_changed and priv_virtChanged, start from a drained delay chain with
    an outstanding unsent slot, apply a single-cycle event at edge t, keep
    observing and later resubmit the key.
    Expected (ORACLE-CLEAR two-cycle latency): before the clear edge the slot
    remains valid, clear occurs at edge t+2, no old slot emits or fills after,
    and resubmission after the chain drains allocates and emits again.
    Completion: per-source per-cycle walk/fill around the clear edge with no
    extra or early clear.
    """
    env = uca_ptwfilter_env
    sources = [
        ("M-CLEAR-SRC-SFENCE", "sfence"),
        ("M-CLEAR-SRC-SATP", "satp_changed"),
        ("M-CLEAR-SRC-VSATP", "vsatp_changed"),
        ("M-CLEAR-SRC-HGATP", "hgatp_changed"),
        ("M-CLEAR-SRC-VIRT", "priv_virt_changed"),
    ]
    for matrix_id, field in sources:
        await env.reset()
        await env.step(
            CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
        )
        r_before = await env.step(
            CycleInput(ctx=CTX, events=FlushEvents(**{field: 1}))
        )
        r_wait = await env.step(CycleInput(ctx=CTX))
        r_clear = await env.step(CycleInput(ctx=CTX))
        r_after = await env.step(CycleInput(ctx=CTX))
        r_after2 = await env.step(CycleInput(ctx=CTX))
        await env.step(
            CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
        )
        r_resubmit_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))

        assert r_before.expectation.flush_active == 0
        assert r_wait.expectation.flush_active == 0
        assert r_clear.expectation.flush_active == 1
        assert r_before.expectation.walk.valid == 1
        assert r_wait.expectation.walk.valid == 1
        assert r_clear.expectation.walk.valid == 1
        assert r_after.expectation.walk.valid == 0
        assert r_after2.expectation.walk.valid == 0
        assert r_resubmit_walk.expectation.walk.valid == 1
        assert r_resubmit_walk.expectation.walk.vpn == VPN_A

        window = [r_before, r_wait, r_clear, r_after, r_after2]
        expected = {
            "source": field,
            "walk_valid_pre_clear": [
                r_before.expectation.walk.valid,
                r_wait.expectation.walk.valid,
                r_clear.expectation.walk.valid,
            ],
            "walk_valid_post_clear": [
                r_after.expectation.walk.valid,
                r_after2.expectation.walk.valid,
            ],
            "walk_vpn_pre_clear": [
                r_before.expectation.walk.vpn,
                r_wait.expectation.walk.vpn,
                r_clear.expectation.walk.vpn,
            ],
            "fill_valid_window": [
                r.expectation.fill.valid for r in window
            ],
            "resubmitted_walk_valid": r_resubmit_walk.expectation.walk.valid,
            "resubmitted_walk_vpn": r_resubmit_walk.expectation.walk.vpn,
        }
        actual = {
            "source": field,
            "walk_valid_pre_clear": [
                r_before.snapshot.walk_valid,
                r_wait.snapshot.walk_valid,
                r_clear.snapshot.walk_valid,
            ],
            "walk_valid_post_clear": [
                r_after.snapshot.walk_valid,
                r_after2.snapshot.walk_valid,
            ],
            "walk_vpn_pre_clear": [
                r_before.snapshot.walk_vpn,
                r_wait.snapshot.walk_vpn,
                r_clear.snapshot.walk_vpn,
            ],
            "fill_valid_window": [
                r.snapshot.fill_valid for r in window
            ],
            "resubmitted_walk_valid": r_resubmit_walk.snapshot.walk_valid,
            "resubmitted_walk_vpn": r_resubmit_walk.snapshot.walk_vpn,
        }
        ut_check(matrix_id, expected=expected, actual=actual)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-CONSEC")
async def test_clear_consec(uca_ptwfilter_env, ut_check):
    """S-CLEAR-CONSEC / M-CLEAR-CONSEC.

    Stimulus: with outstanding slots, raise flush events on two consecutive
    edges, submit a new key on the second predicted clear edge, then resubmit
    after the chain drains.
    Expected (ORACLE-CLEAR per-edge shift history): consecutive events yield
    consecutive clear edges with the same two-cycle latency; the new key on
    the second clear edge is cleared, no extra clear appears after draining,
    and a later resubmission is allocated and emitted.
    Completion: per-cycle compare clear edges and post-resubmit first cycle,
    confirming no missed or extra clear.
    """
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=0)))
    r_ev1 = await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(sfence=1))
    )
    r_ev2 = await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(satp_changed=1))
    )
    r_clear1 = await env.step(CycleInput(ctx=CTX))
    r_clear2 = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_D, s2xlate=0, get_gpa=1))
    )
    r_gone = await env.step(CycleInput(ctx=CTX))
    r_resubmit = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_D, s2xlate=0, get_gpa=1))
    )
    r_resubmit_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_after = await env.step(CycleInput(ctx=CTX))

    assert [
        r_ev1.expectation.flush_active,
        r_ev2.expectation.flush_active,
        r_clear1.expectation.flush_active,
        r_clear2.expectation.flush_active,
        r_gone.expectation.flush_active,
    ] == [0, 0, 1, 1, 0]
    assert r_ev1.expectation.walk.valid == 1
    assert r_ev2.expectation.walk.valid == 1
    assert r_clear1.expectation.walk.valid == 1
    assert r_clear1.expectation.walk.vpn == VPN_A
    assert r_clear2.expectation.walk.valid == 0
    assert r_gone.expectation.walk.valid == 0
    assert r_resubmit_walk.expectation.walk.valid == 1
    assert r_resubmit_walk.expectation.walk.vpn == VPN_D
    assert r_after.expectation.walk.valid == 0

    seq = [
        r_ev1,
        r_ev2,
        r_clear1,
        r_clear2,
        r_gone,
        r_resubmit_walk,
        r_after,
    ]
    expected = {
        "walk_valid_sequence": [
            r.expectation.walk.valid for r in seq
        ],
        "walk_vpn_sequence": [
            r.expectation.walk.vpn if r.expectation.walk.valid else None
            for r in seq
        ],
        "fill_valid_sequence": [
            r.expectation.fill.valid for r in seq
        ],
    }
    actual = {
        "walk_valid_sequence": [r.snapshot.walk_valid for r in seq],
        "walk_vpn_sequence": [
            r.snapshot.walk_vpn if r.snapshot.walk_valid else None
            for r in seq
        ],
        "fill_valid_sequence": [r.snapshot.fill_valid for r in seq],
    }
    ut_check("M-CLEAR-CONSEC", expected=expected, actual=actual)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-RACE")
async def test_clear_race(uca_ptwfilter_env, ut_check):
    """S-CLEAR-RACE / M-CLEAR-PRIO-ALLOC, M-CLEAR-PRECLEAR-FILL.

    Stimulus: on the predicted clear edge t+2 arrange a same-edge new ask, a
    same-edge walk handshake and a pre-edge registered fill; include a
    race-free control.
    Expected (ORACLE-CLEAR and ORACLE-TABLE): the pre-clear cycle still
    handshakes and fills from the old table, clear wins over the same-edge
    allocation so the new key is not retained, and the first post-clear cycle
    emits/fills no cancelled slot; the control clears without races.
    Completion: compare pre/post outputs and resubmit for each race.
    """
    env = uca_ptwfilter_env
    await env.reset()
    fill_reply = Payload(
        **_mode0_fields(
            VPN_A, asid=CTX.satp_asid, level=3,
            **{"s1_entry_ppn": 0x444, "s2_entry_tag": 0x2AB},
        )
    )
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=0)))
    r_event = await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(sfence=1))
    )
    r_reply = await env.step(
        CycleInput(ctx=CTX, reply_valid=1, reply=fill_reply)
    )
    r_race = await env.step(
        CycleInput(
            ctx=CTX,
            ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1),
            walk_ready=1,
        )
    )
    r_post = await env.step(CycleInput(ctx=CTX))
    r_resub = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_resub_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_after = await env.step(CycleInput(ctx=CTX))

    assert r_race.expectation.flush_active == 1
    assert r_race.expectation.fill.valid == 1
    assert r_race.expectation.fill.get_gpa == 1
    assert r_race.expectation.walk.valid == 1
    assert r_race.expectation.walk.vpn == VPN_A
    assert r_post.expectation.walk.valid == 0
    assert r_post.expectation.fill.valid == 0
    assert r_resub_walk.expectation.walk.valid == 1
    assert r_resub_walk.expectation.walk.vpn == VPN_C
    assert r_after.expectation.walk.valid == 0

    expected = {
        "preclear_cycle_fill_valid": r_race.expectation.fill.valid,
        "preclear_cycle_fill_get_gpa": r_race.expectation.fill.get_gpa,
        "preclear_cycle_fill_payload": r_race.expectation.fill.payload.as_dict(),
        "preclear_cycle_walk_valid": r_race.expectation.walk.valid,
        "preclear_cycle_handshake": int(
            bool(r_race.expectation.walk.valid and r_race.cycle_input.walk_ready)
        ),
        "postclear_fill_valid": r_post.expectation.fill.valid,
        "postclear_walk_valid": r_post.expectation.walk.valid,
    }
    actual = {
        "preclear_cycle_fill_valid": r_race.snapshot.fill_valid,
        "preclear_cycle_fill_get_gpa": r_race.snapshot.fill_get_gpa,
        "preclear_cycle_fill_payload": dict(r_race.snapshot.fill_payload),
        "preclear_cycle_walk_valid": r_race.snapshot.walk_valid,
        "preclear_cycle_handshake": int(
            bool(
                r_race.snapshot.walk_valid
                and r_race.cycle_input.walk_ready
            )
        ),
        "postclear_fill_valid": r_post.snapshot.fill_valid,
        "postclear_walk_valid": r_post.snapshot.walk_valid,
    }
    ut_check("M-CLEAR-PRECLEAR-FILL", expected=expected, actual=actual)

    # Race-free control: clear still occurs on the predicted edge.
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(vsatp_changed=1))
    )
    r_c_wait = await env.step(CycleInput(ctx=CTX))
    r_c_clear = await env.step(CycleInput(ctx=CTX))
    r_c_after = await env.step(CycleInput(ctx=CTX))
    assert r_c_wait.expectation.flush_active == 0
    assert r_c_clear.expectation.flush_active == 1
    assert r_c_clear.expectation.walk.valid == 1
    assert r_c_after.expectation.walk.valid == 0

    expected = {
        "race_postclear_new_key_walk_valid": r_post.expectation.walk.valid,
        "race_resubmit_walk_valid": r_resub_walk.expectation.walk.valid,
        "race_resubmit_walk_vpn": r_resub_walk.expectation.walk.vpn,
        "control_preclear_walk_valid": r_c_clear.expectation.walk.valid,
        "control_postclear_walk_valid": r_c_after.expectation.walk.valid,
    }
    actual = {
        "race_postclear_new_key_walk_valid": r_post.snapshot.walk_valid,
        "race_resubmit_walk_valid": r_resub_walk.snapshot.walk_valid,
        "race_resubmit_walk_vpn": r_resub_walk.snapshot.walk_vpn,
        "control_preclear_walk_valid": r_c_clear.snapshot.walk_valid,
        "control_postclear_walk_valid": r_c_after.snapshot.walk_valid,
    }
    ut_check("M-CLEAR-PRIO-ALLOC", expected=expected, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-RESIDUAL")
async def test_clear_residual(uca_ptwfilter_env, ut_check):
    """S-CLEAR-RESIDUAL / M-CLEAR-RESIDUAL.

    Stimulus: capture a flush event on the edge before reset rises so the
    delay chain is non-empty during reset; release reset and immediately
    submit a new key.  Compare with a drained-control submission.
    Expected (ORACLE-CLEAR preserving chain across reset): reset does not
    drain the chain, the residual event still clears at two-cycle latency and
    clears the new submission, while the drained control submission is
    retained and emitted.
    Completion: compare residual vs drained control key fate and timing.
    """
    env = uca_ptwfilter_env
    await env.reset()
    r_alloc = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
    )
    r_event = await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(sfence=1))
    )
    r_reset = await env.step(CycleInput(ctx=CTX, reset=1))
    r_submit = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_after_submit = await env.step(CycleInput(ctx=CTX))

    assert r_reset.expectation.flush_active == 0
    assert r_reset.expectation.walk.valid == 0
    assert r_reset.expectation.fill.valid == 0
    assert r_submit.expectation.flush_active == 1
    assert r_submit.expectation.walk.valid == 0
    assert r_after_submit.expectation.walk.valid == 0

    await env.reset()
    r_ctrl_alloc = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_ctrl_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    assert r_ctrl_walk.expectation.walk.valid == 1
    assert r_ctrl_walk.expectation.walk.vpn == VPN_C

    expected = {
        "reset_cycle_walk_valid": r_reset.expectation.walk.valid,
        "reset_cycle_fill_valid": r_reset.expectation.fill.valid,
        "post_reset_submit_cycle_walk_valid": r_submit.expectation.walk.valid,
        "post_reset_after_walk_valid": r_after_submit.expectation.walk.valid,
        "drained_control_walk_valid": r_ctrl_walk.expectation.walk.valid,
        "drained_control_walk_vpn": r_ctrl_walk.expectation.walk.vpn,
    }
    actual = {
        "reset_cycle_walk_valid": r_reset.snapshot.walk_valid,
        "reset_cycle_fill_valid": r_reset.snapshot.fill_valid,
        "post_reset_submit_cycle_walk_valid": r_submit.snapshot.walk_valid,
        "post_reset_after_walk_valid": r_after_submit.snapshot.walk_valid,
        "drained_control_walk_valid": r_ctrl_walk.snapshot.walk_valid,
        "drained_control_walk_vpn": r_ctrl_walk.snapshot.walk_vpn,
    }
    ut_check("M-CLEAR-RESIDUAL", expected=expected, actual=actual)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-NOEXTRA")
async def test_clear_noextra(uca_ptwfilter_env, ut_check):
    """S-CLEAR-NOEXTRA / M-CLEAR-NO-EXTRA, M-CLEAR-ID-CHG-NOEVENT,
    M-CLEAR-SENT-KEEP.

    Stimulus: with a drained chain and all five events low, change only the
    ctx identifiers while keeping an outstanding slot; separately after a
    flush clear resubmit the same previously-sent key, then duplicate it with
    a flipped getGpa.
    Expected (ORACLE-CLEAR and ORACLE-TABLE): identifier change without an
    event generates no flush and no extra clear; slots stay valid and walk
    remains visible; flush does not clear sent and reuse clears it through a
    new allocation, re-enabling emission while the duplicate preserves the
    original getGpa.
    Completion: compare the no-event window and the post-clear resubmit,
    emission and duplicate sequence.
    """
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    ctx1 = Ctx(satp_asid=0x21, vsatp_asid=0x43, hgatp_vmid=0x65)
    ctx2 = Ctx(satp_asid=0x99, vsatp_asid=0x88, hgatp_vmid=0x77)
    r_id1 = await env.step(CycleInput(ctx=ctx1))
    r_id2 = await env.step(CycleInput(ctx=ctx2))
    r_id3 = await env.step(CycleInput(ctx=CTX))
    r_idle = await env.step(CycleInput(ctx=CTX))
    window = [r_id1, r_id2, r_id3, r_idle]
    for r in window:
        assert r.expectation.flush_active == 0
        assert r.expectation.walk.valid == 1
        assert r.expectation.walk.vpn == VPN_A
        assert r.expectation.fill.valid == 0
    exp_walk, act_walk = _walk_pair(window)
    exp_fill, act_fill = _fill_valid_list(window)
    expected = {
        "walk_sequence": exp_walk,
        "fill_valid_sequence": exp_fill,
        "stay_valid_after_identifier_changes": True,
        "stay_valid_with_no_events": True,
    }
    actual = {
        "walk_sequence": act_walk,
        "fill_valid_sequence": act_fill,
        "stay_valid_after_identifier_changes": (
            r_id1.snapshot.walk_valid == 1
            and r_id2.snapshot.walk_valid == 1
            and r_id3.snapshot.walk_valid == 1
        ),
        "stay_valid_with_no_events": r_idle.snapshot.walk_valid == 1,
    }
    ut_check("M-CLEAR-ID-CHG-NOEVENT", expected=expected, actual=actual)
    ut_check("M-CLEAR-NO-EXTRA", expected=expected, actual=actual)

    # Part B: sent-slot reference across flush and reuse.
    await env.reset()
    gpa_orig = 1
    await env.step(
        CycleInput(
            ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=gpa_orig)
        )
    )
    r_send1 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_sent_idle = await env.step(CycleInput(ctx=CTX))
    assert r_send1.expectation.walk.valid == 1
    assert r_sent_idle.expectation.walk.valid == 0
    r_event = await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(hgatp_changed=1))
    )
    r_wait = await env.step(CycleInput(ctx=CTX))
    r_clear = await env.step(CycleInput(ctx=CTX))
    r_cleared = await env.step(CycleInput(ctx=CTX))
    assert r_clear.expectation.flush_active == 1
    r_resubmit = await env.step(
        CycleInput(
            ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=gpa_orig)
        )
    )
    r_resubmit_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_dup = await env.step(
        CycleInput(
            ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=1 - gpa_orig)
        )
    )
    r_dup_after = await env.step(CycleInput(ctx=CTX))
    dup_reply = Payload(
        **_mode0_fields(
            VPN_B, asid=CTX.satp_asid, level=3, **{"s1_entry_ppn": 0x555}
        )
    )
    r_reply = await env.step(
        CycleInput(ctx=CTX, reply_valid=1, reply=dup_reply)
    )
    r_fill = await env.step(CycleInput(ctx=CTX))

    assert r_resubmit_walk.expectation.walk.valid == 1
    assert r_resubmit_walk.expectation.walk.vpn == VPN_B
    assert r_dup_after.expectation.walk.valid == 0
    assert r_fill.expectation.fill.valid == 1
    assert r_fill.expectation.fill.get_gpa == gpa_orig

    expected = {
        "pre_clear_sent_walk_valid": r_sent_idle.expectation.walk.valid,
        "clear_cycle_walk_valid": r_clear.expectation.walk.valid,
        "post_clear_walk_valid": r_cleared.expectation.walk.valid,
        "resubmit_walk_valid": r_resubmit_walk.expectation.walk.valid,
        "resubmit_walk_vpn": r_resubmit_walk.expectation.walk.vpn,
        "duplicate_walk_valid": r_dup_after.expectation.walk.valid,
        "fill_valid": r_fill.expectation.fill.valid,
        "fill_get_gpa": r_fill.expectation.fill.get_gpa,
        "fill_payload": r_fill.expectation.fill.payload.as_dict(),
    }
    actual = {
        "pre_clear_sent_walk_valid": r_sent_idle.snapshot.walk_valid,
        "clear_cycle_walk_valid": r_clear.snapshot.walk_valid,
        "post_clear_walk_valid": r_cleared.snapshot.walk_valid,
        "resubmit_walk_valid": r_resubmit_walk.snapshot.walk_valid,
        "resubmit_walk_vpn": r_resubmit_walk.snapshot.walk_vpn,
        "duplicate_walk_valid": r_dup_after.snapshot.walk_valid,
        "fill_valid": r_fill.snapshot.fill_valid,
        "fill_get_gpa": r_fill.snapshot.fill_get_gpa,
        "fill_payload": dict(r_fill.snapshot.fill_payload),
    }
    ut_check("M-CLEAR-SENT-KEEP", expected=expected, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-CANCEL-OUTCOME")
async def test_clear_cancel_outcome(uca_ptwfilter_env, ut_check):
    """S-CLEAR-CANCEL-OUTCOME / M-CLEAR-RESUBMIT.

    Stimulus: first let PTW handshake accept an allocated slot so it is sent,
    then trigger a flush clear, then have TLB resubmit that key with walk
    ready allowed.
    Expected (ORACLE-CLEAR and ORACLE-TABLE): the existing handshake has no
    withdraw signal; after clear the old record emits or fills nothing; the
    resubmitted same key is reallocated and handshakes again.
    Completion: compare the pre/post-clear walk and resubmit handshake
    sequence, confirming the cancelled record is gone and resubmission is
    visible.
    """
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    r_accept1 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_sent_idle = await env.step(CycleInput(ctx=CTX))
    r_event = await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(sfence=1))
    )
    r_wait = await env.step(CycleInput(ctx=CTX))
    r_clear = await env.step(CycleInput(ctx=CTX))
    r_cleared = await env.step(CycleInput(ctx=CTX))
    r_resubmit = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
    )
    r_accept2 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_after = await env.step(CycleInput(ctx=CTX))

    assert r_accept1.expectation.walk.valid == 1
    assert r_accept1.expectation.walk.vpn == VPN_A
    assert r_sent_idle.expectation.walk.valid == 0
    assert r_clear.expectation.flush_active == 1
    assert r_clear.expectation.walk.valid == 0
    assert r_cleared.expectation.walk.valid == 0
    assert r_accept2.expectation.walk.valid == 1
    assert r_accept2.expectation.walk.vpn == VPN_A
    assert r_after.expectation.walk.valid == 0

    expected = {
        "first_accept_walk_valid": r_accept1.expectation.walk.valid,
        "first_accept_walk_vpn": r_accept1.expectation.walk.vpn,
        "first_accept_handshake": int(
            bool(r_accept1.expectation.walk.valid and r_accept1.cycle_input.walk_ready)
        ),
        "sent_idle_walk_valid": r_sent_idle.expectation.walk.valid,
        "clear_cycle_walk_valid": r_clear.expectation.walk.valid,
        "post_clear_walk_valid": r_cleared.expectation.walk.valid,
        "resubmit_walk_valid": r_accept2.expectation.walk.valid,
        "resubmit_walk_vpn": r_accept2.expectation.walk.vpn,
        "resubmit_handshake": int(
            bool(r_accept2.expectation.walk.valid and r_accept2.cycle_input.walk_ready)
        ),
        "post_resubmit_walk_valid": r_after.expectation.walk.valid,
        "fill_valid_window": [
            r.expectation.fill.valid
            for r in [
                r_accept1,
                r_sent_idle,
                r_event,
                r_wait,
                r_clear,
                r_cleared,
                r_resubmit,
                r_accept2,
                r_after,
            ]
        ],
    }
    actual = {
        "first_accept_walk_valid": r_accept1.snapshot.walk_valid,
        "first_accept_walk_vpn": r_accept1.snapshot.walk_vpn,
        "first_accept_handshake": int(
            bool(r_accept1.snapshot.walk_valid and r_accept1.cycle_input.walk_ready)
        ),
        "sent_idle_walk_valid": r_sent_idle.snapshot.walk_valid,
        "clear_cycle_walk_valid": r_clear.snapshot.walk_valid,
        "post_clear_walk_valid": r_cleared.snapshot.walk_valid,
        "resubmit_walk_valid": r_accept2.snapshot.walk_valid,
        "resubmit_walk_vpn": r_accept2.snapshot.walk_vpn,
        "resubmit_handshake": int(
            bool(r_accept2.snapshot.walk_valid and r_accept2.cycle_input.walk_ready)
        ),
        "post_resubmit_walk_valid": r_after.snapshot.walk_valid,
        "fill_valid_window": [
            r.snapshot.fill_valid
            for r in [
                r_accept1,
                r_sent_idle,
                r_event,
                r_wait,
                r_clear,
                r_cleared,
                r_resubmit,
                r_accept2,
                r_after,
            ]
        ],
    }
    ut_check("M-CLEAR-RESUBMIT", expected=expected, actual=actual)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-IN-DUP")
async def test_in_dup(uca_ptwfilter_env, ut_check):
    """S-IN-DUP / M-IN-DUP-KEEP, M-IN-DUP-SENT.

    Stimulus: allocate key K, keep it unsent then sent, resubmit same full VPN
    and s2xlate with flipped getGpa while walk ready is free.
    Expected (ORACLE-TABLE): no new slot, original getGpa kept, no extra walk
    or fill, sent slot still deduplicates.
    Completion: finite observation window shows no duplicate walk/fill and
    later release/resubmit confirms the original getGpa was preserved.
    """
    env = uca_ptwfilter_env
    k = VPN_A
    gpa_orig = 1
    gpa_flip = 0
    reply = Payload(
        **_mode0_fields(
            k,
            asid=CTX.satp_asid,
            level=3,
            **{"s1_entry_ppn": 0x711, "s2_entry_tag": 0x411},
        )
    )
    await env.reset()
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=k, s2xlate=0, get_gpa=gpa_orig))
    )
    r_dup_unsent = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=k, s2xlate=0, get_gpa=gpa_flip))
    )
    r_send = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_dup_sent = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=k, s2xlate=0, get_gpa=gpa_flip))
    )
    r_idle = await env.step(CycleInput(ctx=CTX))
    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=reply))
    r_fill = await env.step(CycleInput(ctx=CTX))
    r_after_fill = await env.step(CycleInput(ctx=CTX))
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=k, s2xlate=0, get_gpa=gpa_orig))
    )
    r_resub_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_end = await env.step(CycleInput(ctx=CTX))

    assert r_dup_unsent.expectation.allocation_outcome == "duplicate"
    assert r_dup_unsent.expectation.walk.valid == 1
    assert r_dup_unsent.expectation.walk.vpn == k
    assert r_send.expectation.walk.valid == 1
    assert r_dup_sent.expectation.allocation_outcome == "duplicate"
    assert r_dup_sent.expectation.duplicate_sent == 1
    assert r_dup_sent.expectation.walk.valid == 0
    assert r_idle.expectation.walk.valid == 0
    assert r_idle.expectation.fill.valid == 0
    assert r_fill.expectation.fill.valid == 1
    assert r_fill.expectation.fill.get_gpa == gpa_orig
    assert r_after_fill.expectation.walk.valid == 0
    assert r_resub_walk.expectation.walk.valid == 1
    assert r_resub_walk.expectation.walk.vpn == k
    assert r_end.expectation.walk.valid == 0

    expected_keep = {
        "duplicate_unsent_walk_valid": r_dup_unsent.expectation.walk.valid,
        "duplicate_unsent_walk_vpn": r_dup_unsent.expectation.walk.vpn,
        "release_fill_valid": r_fill.expectation.fill.valid,
        "release_fill_get_gpa": r_fill.expectation.fill.get_gpa,
        "release_fill_payload": r_fill.expectation.fill.payload.as_dict(),
        "post_release_resubmit_walk_valid": r_resub_walk.expectation.walk.valid,
        "post_release_resubmit_walk_vpn": r_resub_walk.expectation.walk.vpn,
    }
    actual_keep = {
        "duplicate_unsent_walk_valid": r_dup_unsent.snapshot.walk_valid,
        "duplicate_unsent_walk_vpn": r_dup_unsent.snapshot.walk_vpn,
        "release_fill_valid": r_fill.snapshot.fill_valid,
        "release_fill_get_gpa": r_fill.snapshot.fill_get_gpa,
        "release_fill_payload": dict(r_fill.snapshot.fill_payload),
        "post_release_resubmit_walk_valid": r_resub_walk.snapshot.walk_valid,
        "post_release_resubmit_walk_vpn": r_resub_walk.snapshot.walk_vpn,
    }
    ut_check("M-IN-DUP-KEEP", expected=expected_keep, actual=actual_keep)

    expected_sent = {
        "duplicate_sent_walk_valid": r_dup_sent.expectation.walk.valid,
        "duplicate_sent_fill_valid": r_dup_sent.expectation.fill.valid,
        "idle_walk_valid": r_idle.expectation.walk.valid,
        "idle_fill_valid": r_idle.expectation.fill.valid,
        "release_fill_valid": r_fill.expectation.fill.valid,
        "post_release_walk_valid": r_after_fill.expectation.walk.valid,
    }
    actual_sent = {
        "duplicate_sent_walk_valid": r_dup_sent.snapshot.walk_valid,
        "duplicate_sent_fill_valid": r_dup_sent.snapshot.fill_valid,
        "idle_walk_valid": r_idle.snapshot.walk_valid,
        "idle_fill_valid": r_idle.snapshot.fill_valid,
        "release_fill_valid": r_fill.snapshot.fill_valid,
        "post_release_walk_valid": r_after_fill.snapshot.walk_valid,
    }
    ut_check("M-IN-DUP-SENT", expected=expected_sent, actual=actual_sent)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-IN-FULL")
async def test_in_full(uca_ptwfilter_env, ut_check):
    """S-IN-FULL / M-IN-FULL-REJECT, M-IN-FULL-SAME-EDGE, M-IN-REACCEPT.

    Stimulus: fill all 8 slots with distinct legal keys, submit a 9th key;
    then release one slot on edge t while submitting the 9th key on the same
    edge; after t resubmit the 9th key with walk ready allowed.
    Expected (ORACLE-TABLE): full table rejects the 9th key without a walk,
    same-edge release still does not allocate, and the post-release resubmit
    is allocated and emitted.
    Completion: full, same-edge and reaccept windows reconciled per key.
    """
    env = uca_ptwfilter_env
    keys = [VPN_A ^ (i << 27) for i in range(9)]
    assert len(set(keys)) == 9
    reply0 = Payload(
        **_mode0_fields(
            keys[0],
            asid=CTX.satp_asid,
            level=3,
            **{"s1_entry_ppn": 0x801, "s2_entry_tag": 0x501},
        )
    )
    await env.reset()
    for key in keys[:8]:
        await env.step(
            CycleInput(
                ctx=CTX,
                ask=Ask(
                    vpn=key,
                    s2xlate=0,
                    get_gpa=1 if key == keys[0] else 0,
                ),
            )
        )
    r_full_ask = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=keys[8], s2xlate=0, get_gpa=1))
    )
    r_full_idle = await env.step(CycleInput(ctx=CTX))
    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=reply0))
    r_same_edge = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=keys[8], s2xlate=0, get_gpa=1))
    )
    r_after_release = await env.step(CycleInput(ctx=CTX))
    r_resub = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=keys[8], s2xlate=0, get_gpa=1))
    )
    r_resub_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_next = await env.step(CycleInput(ctx=CTX))

    assert r_full_ask.expectation.allocation_outcome == "full"
    assert r_full_ask.expectation.walk.valid == 1
    assert r_full_ask.expectation.walk.vpn == keys[0]
    assert r_full_ask.expectation.fill.valid == 0
    assert r_full_idle.expectation.walk.valid == 1
    assert r_full_idle.expectation.walk.vpn == keys[0]
    assert r_same_edge.expectation.allocation_outcome == "full"
    assert r_same_edge.expectation.fill.valid == 1
    assert r_same_edge.expectation.fill.get_gpa == 1
    assert r_same_edge.expectation.walk.valid == 1
    assert r_same_edge.expectation.walk.vpn == keys[0]
    assert r_after_release.expectation.walk.valid == 1
    assert r_after_release.expectation.walk.vpn == keys[1]
    assert r_after_release.expectation.fill.valid == 0
    assert r_resub.expectation.walk.valid == 1
    assert r_resub.expectation.walk.vpn == keys[1]
    assert r_resub_walk.expectation.walk.valid == 1
    assert r_resub_walk.expectation.walk.vpn == keys[8]
    assert r_next.expectation.walk.valid == 1
    assert r_next.expectation.walk.vpn == keys[1]

    expected_reject = {
        "full_ask_walk_valid": r_full_ask.expectation.walk.valid,
        "full_ask_walk_vpn": r_full_ask.expectation.walk.vpn,
        "full_ask_fill_valid": r_full_ask.expectation.fill.valid,
        "idle_after_full_walk_valid": r_full_idle.expectation.walk.valid,
        "idle_after_full_walk_vpn": r_full_idle.expectation.walk.vpn,
        "idle_after_full_fill_valid": r_full_idle.expectation.fill.valid,
    }
    actual_reject = {
        "full_ask_walk_valid": r_full_ask.snapshot.walk_valid,
        "full_ask_walk_vpn": r_full_ask.snapshot.walk_vpn,
        "full_ask_fill_valid": r_full_ask.snapshot.fill_valid,
        "idle_after_full_walk_valid": r_full_idle.snapshot.walk_valid,
        "idle_after_full_walk_vpn": r_full_idle.snapshot.walk_vpn,
        "idle_after_full_fill_valid": r_full_idle.snapshot.fill_valid,
    }
    ut_check("M-IN-FULL-REJECT", expected=expected_reject, actual=actual_reject)

    expected_edge = {
        "release_cycle_fill_valid": r_same_edge.expectation.fill.valid,
        "release_cycle_walk_valid": r_same_edge.expectation.walk.valid,
        "release_cycle_walk_vpn": r_same_edge.expectation.walk.vpn,
        "post_release_walk_valid": r_after_release.expectation.walk.valid,
        "post_release_walk_vpn": r_after_release.expectation.walk.vpn,
        "post_release_fill_valid": r_after_release.expectation.fill.valid,
    }
    actual_edge = {
        "release_cycle_fill_valid": r_same_edge.snapshot.fill_valid,
        "release_cycle_walk_valid": r_same_edge.snapshot.walk_valid,
        "release_cycle_walk_vpn": r_same_edge.snapshot.walk_vpn,
        "post_release_walk_valid": r_after_release.snapshot.walk_valid,
        "post_release_walk_vpn": r_after_release.snapshot.walk_vpn,
        "post_release_fill_valid": r_after_release.snapshot.fill_valid,
    }
    ut_check("M-IN-FULL-SAME-EDGE", expected=expected_edge, actual=actual_edge)

    expected_resub = {
        "resubmit_cycle_walk_valid": r_resub.expectation.walk.valid,
        "resubmit_cycle_walk_vpn": r_resub.expectation.walk.vpn,
        "resubmit_allocated_walk_valid": r_resub_walk.expectation.walk.valid,
        "resubmit_allocated_walk_vpn": r_resub_walk.expectation.walk.vpn,
        "resubmit_handshake": int(
            bool(
                r_resub_walk.expectation.walk.valid
                and r_resub_walk.cycle_input.walk_ready
            )
        ),
        "post_resubmit_walk_valid": r_next.expectation.walk.valid,
        "post_resubmit_walk_vpn": r_next.expectation.walk.vpn,
    }
    actual_resub = {
        "resubmit_cycle_walk_valid": r_resub.snapshot.walk_valid,
        "resubmit_cycle_walk_vpn": r_resub.snapshot.walk_vpn,
        "resubmit_allocated_walk_valid": r_resub_walk.snapshot.walk_valid,
        "resubmit_allocated_walk_vpn": r_resub_walk.snapshot.walk_vpn,
        "resubmit_handshake": int(
            bool(
                r_resub_walk.snapshot.walk_valid
                and r_resub_walk.cycle_input.walk_ready
            )
        ),
        "post_resubmit_walk_valid": r_next.snapshot.walk_valid,
        "post_resubmit_walk_vpn": r_next.snapshot.walk_vpn,
    }
    ut_check("M-IN-REACCEPT", expected=expected_resub, actual=actual_resub)
    await _finish_clean(env, outstanding=8)


@pytest.mark.asyncio
@pytest.mark.scenario("S-IN-COVER")
async def test_in_cover(uca_ptwfilter_env, ut_check):
    """S-IN-COVER / M-IN-COVER-SUPPRESS, M-IN-COVER-NOBYPASS.

    Stimulus: register a legal reply covering key K at edge t-1 then submit K
    at t; separately submit K2 on the same edge as a reply covering K2.
    Expected (ORACLE-MATCH + ORACLE-TABLE): registered cover suppresses K
    without producing a fill; same-edge reply does not combinationally bypass
    and K2 is allocated normally.
    Completion: compare walk sets and same/next-edge fills for both groups.
    """
    env = uca_ptwfilter_env
    p_cover = Payload(
        **_mode0_fields(
            VPN_A,
            asid=CTX.satp_asid,
            level=3,
            **{"s1_entry_ppn": 0x701, "s2_entry_tag": 0x401},
        )
    )
    await env.reset()
    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=p_cover))
    r_submit = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
    )
    r_after = await env.step(CycleInput(ctx=CTX))
    r_later = await env.step(CycleInput(ctx=CTX))
    assert r_submit.expectation.fill.valid == 0
    assert r_submit.expectation.allocation_outcome == "covered"
    assert r_after.expectation.walk.valid == 0
    assert r_later.expectation.walk.valid == 0

    expected = {
        "cover_cycle_fill_valid": r_submit.expectation.fill.valid,
        "cover_cycle_walk_valid": r_submit.expectation.walk.valid,
        "post_cycle_walk_valid": r_after.expectation.walk.valid,
        "post_cycle_fill_valid": r_after.expectation.fill.valid,
        "later_walk_valid": r_later.expectation.walk.valid,
        "later_fill_valid": r_later.expectation.fill.valid,
    }
    actual = {
        "cover_cycle_fill_valid": r_submit.snapshot.fill_valid,
        "cover_cycle_walk_valid": r_submit.snapshot.walk_valid,
        "post_cycle_walk_valid": r_after.snapshot.walk_valid,
        "post_cycle_fill_valid": r_after.snapshot.fill_valid,
        "later_walk_valid": r_later.snapshot.walk_valid,
        "later_fill_valid": r_later.snapshot.fill_valid,
    }
    ut_check("M-IN-COVER-SUPPRESS", expected=expected, actual=actual)

    p_same = Payload(
        **_mode0_fields(
            VPN_B,
            asid=CTX.satp_asid,
            level=3,
            **{"s1_entry_ppn": 0x702, "s2_entry_tag": 0x402},
        )
    )
    await env.reset()
    r_same = await env.step(
        CycleInput(
            ctx=CTX,
            ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=1),
            reply_valid=1,
            reply=p_same,
        )
    )
    r_next = await env.step(CycleInput(ctx=CTX))
    r_after2 = await env.step(CycleInput(ctx=CTX))
    assert r_same.expectation.fill.valid == 0
    assert r_same.expectation.walk.valid == 0
    assert r_same.expectation.allocation_outcome == "empty"
    assert r_next.expectation.fill.valid == 1
    assert r_next.expectation.fill.get_gpa == 1
    assert r_after2.expectation.walk.valid == 0

    expected = {
        "same_cycle_fill_valid": r_same.expectation.fill.valid,
        "same_cycle_walk_valid": r_same.expectation.walk.valid,
        "next_cycle_fill_valid": r_next.expectation.fill.valid,
        "next_cycle_fill_get_gpa": r_next.expectation.fill.get_gpa,
        "next_cycle_payload": r_next.expectation.fill.payload.as_dict(),
        "after_walk_valid": r_after2.expectation.walk.valid,
    }
    actual = {
        "same_cycle_fill_valid": r_same.snapshot.fill_valid,
        "same_cycle_walk_valid": r_same.snapshot.walk_valid,
        "next_cycle_fill_valid": r_next.snapshot.fill_valid,
        "next_cycle_fill_get_gpa": r_next.snapshot.fill_get_gpa,
        "next_cycle_payload": dict(r_next.snapshot.fill_payload),
        "after_walk_valid": r_after2.snapshot.walk_valid,
    }
    ut_check("M-IN-COVER-NOBYPASS", expected=expected, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-IN-FLUSH-EDGE")
async def test_in_flush_edge(uca_ptwfilter_env, ut_check):
    """S-IN-FLUSH-EDGE / M-IN-FLUSH-EDGE.

    Stimulus: with drain chain empty and at least one outstanding slot, raise
    a flush event at edge t and submit a new ask key on predicted clear edge
    t+2.
    Expected (ORACLE-CLEAR + ORACLE-TABLE): clear edge wins over allocation;
    the new key leaves no valid record and produces no later walk or fill.
    Completion: observe first cycle after t+2 and finite window with no
    emission of cleared or submitted key.
    """
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
    )
    r_event = await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(sfence=1))
    )
    r_wait = await env.step(CycleInput(ctx=CTX))
    r_clear = await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_after = await env.step(CycleInput(ctx=CTX))
    r_window = await env.step(CycleInput(ctx=CTX))
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_resub_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_end = await env.step(CycleInput(ctx=CTX))

    assert [
        r_event.expectation.flush_active,
        r_wait.expectation.flush_active,
        r_clear.expectation.flush_active,
        r_after.expectation.flush_active,
        r_window.expectation.flush_active,
    ] == [0, 0, 1, 0, 0]
    assert r_event.expectation.walk.valid == 1
    assert r_wait.expectation.walk.valid == 1
    assert r_clear.expectation.walk.valid == 1
    assert r_clear.expectation.walk.vpn == VPN_A
    assert r_clear.expectation.fill.valid == 0
    assert r_after.expectation.walk.valid == 0
    assert r_window.expectation.walk.valid == 0
    assert r_after.expectation.fill.valid == 0
    assert r_window.expectation.fill.valid == 0
    assert r_resub_walk.expectation.walk.valid == 1
    assert r_resub_walk.expectation.walk.vpn == VPN_C
    assert r_end.expectation.walk.valid == 0

    expected = {
        "pre_clear_walk_valid": [
            r_event.expectation.walk.valid,
            r_wait.expectation.walk.valid,
            r_clear.expectation.walk.valid,
        ],
        "pre_clear_walk_vpn": [
            r_event.expectation.walk.vpn,
            r_wait.expectation.walk.vpn,
            r_clear.expectation.walk.vpn,
        ],
        "clear_cycle_fill_valid": r_clear.expectation.fill.valid,
        "post_clear_walk_valid": [
            r_after.expectation.walk.valid,
            r_window.expectation.walk.valid,
        ],
        "post_clear_fill_valid": [
            r_after.expectation.fill.valid,
            r_window.expectation.fill.valid,
        ],
        "resubmit_walk_valid": r_resub_walk.expectation.walk.valid,
        "resubmit_walk_vpn": r_resub_walk.expectation.walk.vpn,
    }
    actual = {
        "pre_clear_walk_valid": [
            r_event.snapshot.walk_valid,
            r_wait.snapshot.walk_valid,
            r_clear.snapshot.walk_valid,
        ],
        "pre_clear_walk_vpn": [
            r_event.snapshot.walk_vpn,
            r_wait.snapshot.walk_vpn,
            r_clear.snapshot.walk_vpn,
        ],
        "clear_cycle_fill_valid": r_clear.snapshot.fill_valid,
        "post_clear_walk_valid": [
            r_after.snapshot.walk_valid,
            r_window.snapshot.walk_valid,
        ],
        "post_clear_fill_valid": [
            r_after.snapshot.fill_valid,
            r_window.snapshot.fill_valid,
        ],
        "resubmit_walk_valid": r_resub_walk.snapshot.walk_valid,
        "resubmit_walk_vpn": r_resub_walk.snapshot.walk_vpn,
    }
    ut_check("M-IN-FLUSH-EDGE", expected=expected, actual=actual)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-IN-NOASK")
async def test_in_noask(uca_ptwfilter_env, ut_check):
    """S-IN-NOASK / M-IN-NOASK.

    Stimulus: hold io_tlb_req_0_valid=0 for several cycles from empty and
    non-empty table states while changing ask data lines.
    Expected (ORACLE-TABLE): no allocation, occupancy unchanged, no extra
    walk or fill.
    Completion: reference table and DUT outputs unchanged across window.
    """
    env = uca_ptwfilter_env
    await env.reset()
    empty_window = []
    for data, ready in [
        (Ask(vpn=VPN_A, s2xlate=0, get_gpa=1), 0),
        (Ask(vpn=VPN_A, s2xlate=1, get_gpa=0), 1),
        (Ask(vpn=VPN_C, s2xlate=2, get_gpa=1), 0),
    ]:
        r = await env.step(
            CycleInput(ctx=CTX, ask=None, ask_data=data, walk_ready=ready)
        )
        assert r.expectation.allocation_outcome == "none"
        assert r.expectation.walk.valid == 0
        assert r.expectation.fill.valid == 0
        empty_window.append(r)
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=1))
    )
    r_real_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    assert r_real_walk.expectation.walk.valid == 1
    assert r_real_walk.expectation.walk.vpn == VPN_B

    await env.reset()
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
    )
    nonempty_window = []
    for data in [
        Ask(vpn=VPN_C, s2xlate=0, get_gpa=1),
        Ask(vpn=VPN_A, s2xlate=0, get_gpa=0),
        Ask(vpn=VPN_D, s2xlate=2, get_gpa=1),
        Ask(vpn=VPN_B, s2xlate=1, get_gpa=1),
    ]:
        r = await env.step(
            CycleInput(ctx=CTX, ask=None, ask_data=data, walk_ready=0)
        )
        assert r.expectation.allocation_outcome == "none"
        assert r.expectation.walk.valid == 1
        assert r.expectation.walk.vpn == VPN_A
        assert r.expectation.fill.valid == 0
        nonempty_window.append(r)
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_walk_a = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_walk_b = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    assert r_walk_a.expectation.walk.valid == 1
    assert r_walk_a.expectation.walk.vpn == VPN_A
    assert r_walk_b.expectation.walk.valid == 1
    assert r_walk_b.expectation.walk.vpn == VPN_C

    expected = {
        "empty_window_walk_valid": [
            r.expectation.walk.valid for r in empty_window
        ],
        "empty_window_fill_valid": [
            r.expectation.fill.valid for r in empty_window
        ],
        "after_empty_real_walk_valid": r_real_walk.expectation.walk.valid,
        "after_empty_real_walk_vpn": r_real_walk.expectation.walk.vpn,
        "nonempty_window_walk_valid": [
            r.expectation.walk.valid for r in nonempty_window
        ],
        "nonempty_window_walk_vpn": [
            r.expectation.walk.vpn for r in nonempty_window
        ],
        "nonempty_window_fill_valid": [
            r.expectation.fill.valid for r in nonempty_window
        ],
        "after_nonempty_first_walk_valid": r_walk_a.expectation.walk.valid,
        "after_nonempty_first_walk_vpn": r_walk_a.expectation.walk.vpn,
        "after_nonempty_second_walk_valid": r_walk_b.expectation.walk.valid,
        "after_nonempty_second_walk_vpn": r_walk_b.expectation.walk.vpn,
    }
    actual = {
        "empty_window_walk_valid": [
            r.snapshot.walk_valid for r in empty_window
        ],
        "empty_window_fill_valid": [
            r.snapshot.fill_valid for r in empty_window
        ],
        "after_empty_real_walk_valid": r_real_walk.snapshot.walk_valid,
        "after_empty_real_walk_vpn": r_real_walk.snapshot.walk_vpn,
        "nonempty_window_walk_valid": [
            r.snapshot.walk_valid for r in nonempty_window
        ],
        "nonempty_window_walk_vpn": [
            r.snapshot.walk_vpn for r in nonempty_window
        ],
        "nonempty_window_fill_valid": [
            r.snapshot.fill_valid for r in nonempty_window
        ],
        "after_nonempty_first_walk_valid": r_walk_a.snapshot.walk_valid,
        "after_nonempty_first_walk_vpn": r_walk_a.snapshot.walk_vpn,
        "after_nonempty_second_walk_valid": r_walk_b.snapshot.walk_valid,
        "after_nonempty_second_walk_vpn": r_walk_b.snapshot.walk_vpn,
    }
    ut_check("M-IN-NOASK", expected=expected, actual=actual)
    await _finish_clean(env, outstanding=2)


@pytest.mark.asyncio
@pytest.mark.scenario("S-SEND-PRIO")
async def test_send_prio(uca_ptwfilter_env, ut_check):
    """S-SEND-PRIO / M-SEND-LOWEST, M-SEND-VALID-INDEP, M-SEND-HANDSHAKE-ONCE.

    Stimulus: allocate multiple distinct keys so several slots are valid and
    unsent, toggle ready=0/1 each cycle, and add candidates after some slots
    handshake.
    Expected (ORACLE-TABLE): lowest-numbered valid unsent slot presented;
    walk valid independent of ready; only valid&&ready records send and sent
    slots never re-emit.
    Completion: per-cycle compare walk valid/vpn/s2xlate and handshake set.
    """
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=0)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=0)))
    r1 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    r2 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r3 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    r4 = await env.step(
        CycleInput(
            ctx=CTX,
            ask=Ask(vpn=VPN_D, s2xlate=0, get_gpa=1),
            walk_ready=1,
        )
    )
    r5 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    r6 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r7 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r8 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r9 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    seq = [r1, r2, r3, r4, r5, r6, r7, r8, r9]

    expected_walk, actual_walk = _walk_pair(seq)
    exp_hs, act_hs = _handshake_pair(seq)

    expected_vpns = [
        VPN_A,
        VPN_A,
        VPN_B,
        VPN_B,
        VPN_C,
        VPN_C,
        VPN_D,
        None,
        None,
    ]
    for r, expected_vpn in zip(seq, expected_vpns):
        assert r.expectation.walk.vpn == expected_vpn if expected_vpn else True
        if expected_vpn is not None:
            assert r.expectation.walk.valid == 1
        else:
            assert r.expectation.walk.valid == 0
    assert [r.expectation.walk.valid for r in seq[:7]] == [1] * 7
    assert [r.expectation.walk.valid for r in seq[7:]] == [0, 0]

    ut_check(
        "M-SEND-LOWEST",
        expected=expected_walk,
        actual=actual_walk,
    )
    ut_check(
        "M-SEND-VALID-INDEP",
        expected=[(r.cycle_input.walk_ready, r.expectation.walk.valid) for r in seq],
        actual=[(r.cycle_input.walk_ready, r.snapshot.walk_valid) for r in seq],
    )
    ut_check(
        "M-SEND-HANDSHAKE-ONCE",
        expected={"handshakes": exp_hs, "walks": expected_walk},
        actual={"handshakes": act_hs, "walks": actual_walk},
    )
    await _finish_clean(env, outstanding=4)


@pytest.mark.asyncio
@pytest.mark.scenario("S-SEND-FIELDS")
async def test_send_fields(uca_ptwfilter_env, ut_check):
    """S-SEND-FIELDS / M-SEND-FIELDS.

    Stimulus: allocate distinct legal keys sharing the same vpn with different
    s2xlate (a duplicate vpn+s2xlate is rejected by FC-IN) and different
    getGpa in different slots, vary ctx identifiers while the candidate stays
    valid and handshake allowed.
    Expected (ORACLE-TABLE): walk carries only slot vpn and s2xlate,
    independent of getGpa and ctx identifiers.
    Completion: per-cycle compare walk vpn/s2xlate across getGpa/ctx changes.
    """
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
    )
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=1, get_gpa=0))
    )
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=2, get_gpa=1))
    )
    ctx1 = Ctx(satp_asid=0x21, vsatp_asid=0x43, hgatp_vmid=0x65)
    ctx2 = Ctx(satp_asid=0x99, vsatp_asid=0x88, hgatp_vmid=0x77)
    r_ctx1 = await env.step(CycleInput(ctx=ctx1, walk_ready=0))
    r_ctx2 = await env.step(CycleInput(ctx=ctx2, walk_ready=0))
    r_hs1 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_hs2 = await env.step(CycleInput(ctx=ctx1, walk_ready=1))
    r_hs3 = await env.step(CycleInput(ctx=ctx2, walk_ready=1))
    r_after = await env.step(CycleInput(ctx=CTX))
    seq = [r_ctx1, r_ctx2, r_hs1, r_hs2, r_hs3, r_after]

    expected_walk, actual_walk = _walk_pair(seq)
    exp_hs, act_hs = _handshake_pair(seq)
    assert [r.expectation.walk.vpn for r in seq] == [
        VPN_A,
        VPN_A,
        VPN_A,
        VPN_A,
        VPN_A,
        VPN_A,
    ]
    assert [r.expectation.walk.s2xlate for r in seq if r.expectation.walk.valid] == [
        0,
        0,
        0,
        1,
        2,
    ]
    assert [r.expectation.walk.valid for r in seq] == [1, 1, 1, 1, 1, 0]
    ut_check(
        "M-SEND-FIELDS",
        expected={"walks": expected_walk, "handshakes": exp_hs},
        actual={"walks": actual_walk, "handshakes": act_hs},
    )
    await _finish_clean(env, outstanding=3)


@pytest.mark.asyncio
@pytest.mark.scenario("S-SEND-BP")
async def test_send_bp(uca_ptwfilter_env, ut_check):
    """S-SEND-BP / M-SEND-BP-STABLE, M-SEND-CONSEC.

    Stimulus: establish multiple unsent candidates, hold ready=0 for several
    cycles then raise ready for consecutive handshakes.
    Expected (ORACLE-TABLE): payload stays stable while waiting with fixed
    candidates; each consecutive handshake advances to next lowest unsent.
    Completion: compare wait and handshake phases; every candidate handshakes
    exactly once.
    """
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=0)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=0)))
    w1 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    w2 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    w3 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    h1 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    h2 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    h3 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    h4 = await env.step(CycleInput(ctx=CTX, walk_ready=1))

    wait_expected, wait_actual = _walk_pair([w1, w2, w3])
    assert wait_expected == [(1, VPN_A, 0)] * 3
    ut_check("M-SEND-BP-STABLE", expected=wait_expected, actual=wait_actual)

    seq = [h1, h2, h3, h4]
    exp_walk, act_walk = _walk_pair(seq)
    exp_hs, act_hs = _handshake_pair(seq)
    assert exp_walk == [
        (1, VPN_A, 0),
        (1, VPN_B, 0),
        (1, VPN_C, 0),
        (0, None, None),
    ]
    assert [hs[1] for hs in exp_hs] == [VPN_A, VPN_B, VPN_C, None]
    assert [hs[0] for hs in exp_hs] == [1, 1, 1, 0]
    ut_check(
        "M-SEND-CONSEC",
        expected={"walks": exp_walk, "handshakes": exp_hs},
        actual={"walks": act_walk, "handshakes": act_hs},
    )
    await _finish_clean(env, outstanding=3)


@pytest.mark.asyncio
@pytest.mark.scenario("S-SEND-WAIT-SWITCH")
async def test_send_wait_switch(uca_ptwfilter_env, ut_check):
    """S-SEND-WAIT-SWITCH / M-WAIT-SWITCH.

    Stimulus: allocate a high-numbered slot (e.g. slot 1) with walk ready=0
    waiting, then allocate a new key into slot 0 while ready remains allowed.
    Expected (ORACLE-TABLE): next wait cycle switches walk payload to slot 0
    vpn/s2xlate with valid high; no handshake required in this segment.
    Completion: compare payload/valid around the switch and record trace;
    later legal handshakes still match reference table.
    """
    env = uca_ptwfilter_env
    p_release = Payload(
        **_mode0_fields(
            VPN_A,
            asid=CTX.satp_asid,
            level=3,
            **{"s1_entry_ppn": 0x901, "s2_entry_tag": 0x601},
        )
    )
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=0)))
    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=p_release))
    r_release = await env.step(CycleInput(ctx=CTX))
    assert r_release.expectation.fill.valid == 1
    r_wait1 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    r_wait2 = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    r_alloc = await env.step(
        CycleInput(
            ctx=CTX,
            ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1),
            walk_ready=0,
        )
    )
    r_switch = await env.step(CycleInput(ctx=CTX, walk_ready=0))
    r_hs1 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_hs2 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_after = await env.step(CycleInput(ctx=CTX, walk_ready=1))

    assert r_wait1.expectation.walk.valid == 1
    assert r_wait1.expectation.walk.vpn == VPN_B
    assert r_wait2.expectation.walk.valid == 1
    assert r_wait2.expectation.walk.vpn == VPN_B
    assert r_alloc.expectation.walk.valid == 1
    assert r_alloc.expectation.walk.vpn == VPN_B
    assert r_switch.expectation.walk.valid == 1
    assert r_switch.expectation.walk.vpn == VPN_C
    assert r_switch.observation.send_event == "switch"
    assert r_switch.observation.wait_candidate_context == "wait_lower_join"
    assert r_hs1.expectation.walk.vpn == VPN_C
    assert r_hs2.expectation.walk.vpn == VPN_B

    seq = [r_wait1, r_wait2, r_alloc, r_switch, r_hs1, r_hs2, r_after]
    exp_walk, act_walk = _walk_pair(seq)
    exp_hs, act_hs = _handshake_pair([r_hs1, r_hs2, r_after])
    assert exp_walk == [
        (1, VPN_B, 0),
        (1, VPN_B, 0),
        (1, VPN_B, 0),
        (1, VPN_C, 0),
        (1, VPN_C, 0),
        (1, VPN_B, 0),
        (0, None, None),
    ]
    assert exp_hs == [(1, VPN_C), (1, VPN_B), (0, None)]
    ut_check(
        "M-WAIT-SWITCH",
        expected={"walks": exp_walk, "handshakes": exp_hs},
        actual={"walks": act_walk, "handshakes": act_hs},
    )
    await _finish_clean(env, outstanding=2)


@pytest.mark.asyncio
@pytest.mark.scenario("S-SEND-EMPTY")
async def test_send_empty(uca_ptwfilter_env, ut_check):
    """S-SEND-EMPTY / M-SEND-EMPTY.

    Stimulus: from empty table vary ready arbitrarily; then observe again when
    all slots are sent but still occupied.
    Expected (ORACLE-TABLE): no candidate => walk valid=0, data not a valid
    request, no handshake side effects.
    Completion: walk valid stays low across window even when ready high.
    """
    env = uca_ptwfilter_env
    await env.reset()
    empty_cycles = []
    for ready in (0, 1, 1, 0):
        r = await env.step(CycleInput(ctx=CTX, walk_ready=ready))
        assert r.expectation.walk.valid == 0
        assert r.expectation.walk.candidate_index is None
        assert r.expectation.fill.valid == 0
        empty_cycles.append(r)
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
    )
    r_after_empty_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    assert r_after_empty_walk.expectation.walk.valid == 1
    assert r_after_empty_walk.expectation.walk.vpn == VPN_A

    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_B, s2xlate=0, get_gpa=0)))
    r_hs1 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_hs2 = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    assert r_hs1.expectation.walk.valid == 1
    assert r_hs1.expectation.walk.vpn == VPN_A
    assert r_hs2.expectation.walk.valid == 1
    assert r_hs2.expectation.walk.vpn == VPN_B
    sent_cycles = []
    for ready in (0, 1, 1, 0):
        r = await env.step(CycleInput(ctx=CTX, walk_ready=ready))
        assert r.expectation.walk.valid == 0
        assert r.expectation.walk.candidate_index is None
        assert r.expectation.fill.valid == 0
        sent_cycles.append(r)
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_C, s2xlate=0, get_gpa=1))
    )
    r_new_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    assert r_new_walk.expectation.walk.valid == 1
    assert r_new_walk.expectation.walk.vpn == VPN_C

    expected = {
        "empty_walk_valid": [r.expectation.walk.valid for r in empty_cycles],
        "empty_fill_valid": [r.expectation.fill.valid for r in empty_cycles],
        "after_empty_real_walk_valid": r_after_empty_walk.expectation.walk.valid,
        "after_empty_real_walk_vpn": r_after_empty_walk.expectation.walk.vpn,
        "sent_all_walk_valid": [r.expectation.walk.valid for r in sent_cycles],
        "sent_all_fill_valid": [r.expectation.fill.valid for r in sent_cycles],
        "after_sent_new_walk_valid": r_new_walk.expectation.walk.valid,
        "after_sent_new_walk_vpn": r_new_walk.expectation.walk.vpn,
    }
    actual = {
        "empty_walk_valid": [r.snapshot.walk_valid for r in empty_cycles],
        "empty_fill_valid": [r.snapshot.fill_valid for r in empty_cycles],
        "after_empty_real_walk_valid": r_after_empty_walk.snapshot.walk_valid,
        "after_empty_real_walk_vpn": r_after_empty_walk.snapshot.walk_vpn,
        "sent_all_walk_valid": [r.snapshot.walk_valid for r in sent_cycles],
        "sent_all_fill_valid": [r.snapshot.fill_valid for r in sent_cycles],
        "after_sent_new_walk_valid": r_new_walk.snapshot.walk_valid,
        "after_sent_new_walk_vpn": r_new_walk.snapshot.walk_vpn,
    }
    ut_check("M-SEND-EMPTY", expected=expected, actual=actual)
    await _finish_clean(env, outstanding=3)


@pytest.mark.asyncio
@pytest.mark.scenario("S-SEND-CLEAR-EDGE")
async def test_send_clear_edge(uca_ptwfilter_env, ut_check):
    """S-SEND-CLEAR-EDGE / M-SEND-PRECLEAR-HS, M-SEND-POSTCLEAR-NOEMIT.

    Stimulus: establish an unsent slot, raise ready on predicted clear edge
    t+2 while the slot is still valid before the edge; keep observing after.
    Expected (ORACLE-CLEAR + ORACLE-TABLE): pre-clear cycle still drives old
    table and may handshake/record send; after clear the slot is invalid and
    the cancelled record never emits on the next cycle.
    Completion: compare pre-clear walk/handshake and first post-clear walk.
    """
    env = uca_ptwfilter_env
    await env.reset()
    await env.step(
        CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
    )
    r_event = await env.step(
        CycleInput(ctx=CTX, events=FlushEvents(sfence=1))
    )
    r_wait = await env.step(CycleInput(ctx=CTX))
    r_clear = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_after = await env.step(CycleInput(ctx=CTX))
    r_after2 = await env.step(CycleInput(ctx=CTX, walk_ready=1))

    assert [
        r_event.expectation.flush_active,
        r_wait.expectation.flush_active,
        r_clear.expectation.flush_active,
        r_after.expectation.flush_active,
        r_after2.expectation.flush_active,
    ] == [0, 0, 1, 0, 0]
    assert r_clear.expectation.walk.valid == 1
    assert r_clear.expectation.walk.vpn == VPN_A
    assert r_after.expectation.walk.valid == 0
    assert r_after.expectation.fill.valid == 0
    assert r_after2.expectation.walk.valid == 0
    assert r_after2.expectation.fill.valid == 0

    expected_clear = {
        "preclear_cycle_walk_valid": r_clear.expectation.walk.valid,
        "preclear_cycle_walk_vpn": r_clear.expectation.walk.vpn,
        "preclear_cycle_walk_s2xlate": r_clear.expectation.walk.s2xlate,
        "preclear_cycle_handshake": int(
            bool(
                r_clear.expectation.walk.valid
                and r_clear.cycle_input.walk_ready
            )
        ),
    }
    actual_clear = {
        "preclear_cycle_walk_valid": r_clear.snapshot.walk_valid,
        "preclear_cycle_walk_vpn": r_clear.snapshot.walk_vpn,
        "preclear_cycle_walk_s2xlate": r_clear.snapshot.walk_s2xlate,
        "preclear_cycle_handshake": int(
            bool(
                r_clear.snapshot.walk_valid
                and r_clear.cycle_input.walk_ready
            )
        ),
    }
    ut_check("M-SEND-PRECLEAR-HS", expected=expected_clear, actual=actual_clear)

    expected_post = {
        "postclear_walk_valid": r_after.expectation.walk.valid,
        "postclear_fill_valid": r_after.expectation.fill.valid,
        "next_ready_cycle_walk_valid": r_after2.expectation.walk.valid,
        "next_ready_cycle_fill_valid": r_after2.expectation.fill.valid,
    }
    actual_post = {
        "postclear_walk_valid": r_after.snapshot.walk_valid,
        "postclear_fill_valid": r_after.snapshot.fill_valid,
        "next_ready_cycle_walk_valid": r_after2.snapshot.walk_valid,
        "next_ready_cycle_fill_valid": r_after2.snapshot.fill_valid,
    }
    ut_check("M-SEND-POSTCLEAR-NOEMIT", expected=expected_post, actual=actual_post)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MODE0")
async def test_hit_mode0(uca_ptwfilter_env, ut_check):
    """S-HIT-MODE0 / M-HIT-MODE0-IDENT, M-HIT-MODE0-RANGE.

    Stimulus: legal mode-0 reply over allocated slots varying S1/SATP ASID
    match, G true/false, levels L=3/2/1/0, N and valididx selection.
    Expected (ORACLE-HIT + ORACLE-MATCH): hit only when (S1 ASID == live SATP
    ASID or G) and address matches L/N rule (L=0,N=0 needs selected valididx).
    Completion: compare fill and release for each boundary pair including
    negative non-hit controls.
    """
    env = uca_ptwfilter_env
    ident_cases = [
        ("asid_match_g0", 0x12, 0),
        ("asid_mismatch_g0", 0x13, 0),
        ("asid_mismatch_g1", 0x13, 1),
        ("asid_match_g1", 0x12, 1),
    ]
    expected_ident = []
    actual_ident = []
    for name, asid, g in ident_cases:
        expect_hit = (asid == CTX.satp_asid) or bool(g)
        fields = _mode0_fields(VPN_A, asid=asid, g=g, level=3)
        r_cmp, r_after = await _single_reply_case(
            env,
            CTX,
            Ask(vpn=VPN_A, s2xlate=0, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_ident.append(
            (
                name,
                r_cmp.expectation.fill.valid,
                r_cmp.expectation.fill.get_gpa
                if r_cmp.expectation.fill.valid
                else None,
                r_after.expectation.walk.valid,
            )
        )
        actual_ident.append(
            (
                name,
                r_cmp.snapshot.fill_valid,
                r_cmp.snapshot.fill_get_gpa
                if r_cmp.snapshot.fill_valid
                else None,
                r_after.snapshot.walk_valid,
            )
        )
    ut_check("M-HIT-MODE0-IDENT", expected=expected_ident, actual=actual_ident)

    range_cases = [
        ("L3_exact", 3, 0, None, True, True),
        ("L3_bit27_miss", 3, 0, 27, True, False),
        ("L3_bit26_ignored", 3, 0, 26, True, True),
        ("L2_exact", 2, 0, None, True, True),
        ("L2_bit18_miss", 2, 0, 18, True, False),
        ("L2_bit17_ignored", 2, 0, 17, True, True),
        ("L1_exact", 1, 0, None, True, True),
        ("L1_bit9_miss", 1, 0, 9, True, False),
        ("L1_bit8_ignored", 1, 0, 8, True, True),
        ("L0N1_exact", 0, 1, None, True, True),
        ("L0N1_bit4_miss", 0, 1, 4, True, False),
        ("L0N1_bit3_ignored", 0, 1, 3, True, True),
        ("L0N0_exact_idx_true", 0, 0, None, True, True),
        ("L0N0_lowbit2_ignored", 0, 0, 2, True, True),
        ("L0N0_bit3_miss", 0, 0, 3, True, False),
        ("L0N0_bit17_miss", 0, 0, 17, True, False),
        ("L0N0_bit26_miss", 0, 0, 26, True, False),
        ("L0N0_bit37_miss", 0, 0, 37, True, False),
        ("L0N0_idx_false_miss", 0, 0, None, False, False),
    ]
    expected_range = []
    actual_range = []
    for name, level, n, bit, idx_selected, expect_hit in range_cases:
        tag, low = _s1_addr_with_bit(VPN_A, bit)
        valididx = {f"s1_valididx_{i}": 1 for i in range(8)}
        if not idx_selected:
            valididx[f"s1_valididx_{VPN_A & 7}"] = 0
        fields = _mode0_fields(
            VPN_A,
            asid=CTX.satp_asid,
            level=level,
            n=n,
            tag=tag,
            addr_low=low,
            **valididx,
        )
        r_cmp, r_after = await _single_reply_case(
            env,
            CTX,
            Ask(vpn=VPN_A, s2xlate=0, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_range.append(
            (
                name,
                r_cmp.expectation.fill.valid,
                r_cmp.expectation.fill.get_gpa
                if r_cmp.expectation.fill.valid
                else None,
                r_after.expectation.walk.valid,
            )
        )
        actual_range.append(
            (
                name,
                r_cmp.snapshot.fill_valid,
                r_cmp.snapshot.fill_get_gpa
                if r_cmp.snapshot.fill_valid
                else None,
                r_after.snapshot.walk_valid,
            )
        )
    ut_check("M-HIT-MODE0-RANGE", expected=expected_range, actual=actual_range)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MODE1")
async def test_hit_mode1(uca_ptwfilter_env, ut_check):
    """S-HIT-MODE1 / M-HIT-MODE1-IDENT, M-HIT-MODE1-RANGE.

    Stimulus: legal mode-1 reply varying S1 VMID vs HGATP VMID (low 14 equal
    but high 2 different), VSATP ASID match, G true/false and L/N boundaries.
    Expected (ORACLE-HIT + ORACLE-MATCH): hit only when zero-extended S1 VMID
    equals HGATP VMID and (ASID match or G), with S1 level/N address rule.
    Completion: compare fill and release for zero-extension counterexample and
    identifier/level boundaries.
    """
    env = uca_ptwfilter_env
    ctx_high = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x4056)
    ident_cases = [
        ("vmid_asid_match_g0", CTX, 0x56, 0x34, 0, True),
        ("asid_mismatch_g0", CTX, 0x56, 0x35, 0, False),
        ("asid_mismatch_g1", CTX, 0x56, 0x35, 1, True),
        ("vmid_low_mismatch_g1", CTX, 0x57, 0x34, 1, False),
        ("vmid_high2_zero_ext_g1", ctx_high, 0x56, 0x34, 1, False),
    ]
    expected_ident = []
    actual_ident = []
    for name, ctx, vmid, asid, g, expect_hit in ident_cases:
        fields = _mode1_fields(VPN_B, vmid=vmid, asid=asid, g=g, level=3)
        r_cmp, r_after = await _single_reply_case(
            env,
            ctx,
            Ask(vpn=VPN_B, s2xlate=1, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_ident.append(
            (
                name,
                r_cmp.expectation.fill.valid,
                r_after.expectation.walk.valid,
            )
        )
        actual_ident.append(
            (name, r_cmp.snapshot.fill_valid, r_after.snapshot.walk_valid)
        )
    ut_check("M-HIT-MODE1-IDENT", expected=expected_ident, actual=actual_ident)

    range_cases = [
        ("L3_exact", 3, 0, None, True),
        ("L3_bit27_miss", 3, 0, 27, False),
        ("L3_bit26_ignored", 3, 0, 26, True),
        ("L2_exact", 2, 0, None, True),
        ("L2_bit18_miss", 2, 0, 18, False),
        ("L2_bit17_ignored", 2, 0, 17, True),
        ("L1_exact", 1, 0, None, True),
        ("L1_bit9_miss", 1, 0, 9, False),
        ("L1_bit8_ignored", 1, 0, 8, True),
        ("L0N1_exact", 0, 1, None, True),
        ("L0N1_bit4_miss", 0, 1, 4, False),
        ("L0N1_bit3_ignored", 0, 1, 3, True),
        ("L0N0_exact", 0, 0, None, True),
        ("L0N0_bit0_miss", 0, 0, 0, False),
        ("L0N0_bit3_miss", 0, 0, 3, False),
        ("L0N0_bit8_miss", 0, 0, 8, False),
        ("L0N0_bit17_miss", 0, 0, 17, False),
        ("L0N0_bit26_miss", 0, 0, 26, False),
        ("L0N0_bit37_miss", 0, 0, 37, False),
    ]
    expected_range = []
    actual_range = []
    for name, level, n, bit, expect_hit in range_cases:
        tag, low = _s1_addr_with_bit(VPN_B, bit)
        fields = _mode1_fields(
            VPN_B,
            vmid=CTX.hgatp_vmid,
            asid=CTX.vsatp_asid,
            level=level,
            n=n,
            tag=tag,
            addr_low=low,
        )
        r_cmp, r_after = await _single_reply_case(
            env,
            CTX,
            Ask(vpn=VPN_B, s2xlate=1, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_range.append(
            (
                name,
                r_cmp.expectation.fill.valid,
                r_after.expectation.walk.valid,
            )
        )
        actual_range.append(
            (name, r_cmp.snapshot.fill_valid, r_after.snapshot.walk_valid)
        )
    ut_check("M-HIT-MODE1-RANGE", expected=expected_range, actual=actual_range)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MODE2")
async def test_hit_mode2(uca_ptwfilter_env, ut_check):
    """S-HIT-MODE2 / M-HIT-MODE2-IDENT, M-HIT-MODE2-RANGE.

    Stimulus: legal mode-2 reply varying S2 VMID vs HGATP VMID (low 14 equal,
    high 2 different), S2 entry N/level and low-bit differences in 38-bit
    address.
    Expected (ORACLE-HIT + ORACLE-MATCH): hit only when zero-extended S2 VMID
    equals HGATP VMID and S2 level/N address segment matches.
    Completion: compare fill and release across identifier/level/N/address
    boundaries.
    """
    env = uca_ptwfilter_env
    ctx_high = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x4056)
    ident_cases = [
        ("vmid_match", CTX, 0x56, True),
        ("vmid_low_mismatch", CTX, 0x57, False),
        ("vmid_high2_zero_ext", ctx_high, 0x56, False),
    ]
    expected_ident = []
    actual_ident = []
    for name, ctx, vmid, expect_hit in ident_cases:
        fields = _mode2_fields(VPN_C, vmid=vmid, level=3)
        r_cmp, r_after = await _single_reply_case(
            env,
            ctx,
            Ask(vpn=VPN_C, s2xlate=2, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_ident.append(
            (
                name,
                r_cmp.expectation.fill.valid,
                r_after.expectation.walk.valid,
            )
        )
        actual_ident.append(
            (name, r_cmp.snapshot.fill_valid, r_after.snapshot.walk_valid)
        )
    ut_check("M-HIT-MODE2-IDENT", expected=expected_ident, actual=actual_ident)

    range_cases = [
        ("L3_exact", 3, 0, None, True),
        ("L3_bit27_miss", 3, 0, 27, False),
        ("L3_bit26_ignored", 3, 0, 26, True),
        ("L2_exact", 2, 0, None, True),
        ("L2_bit18_miss", 2, 0, 18, False),
        ("L2_bit17_ignored", 2, 0, 17, True),
        ("L1_exact", 1, 0, None, True),
        ("L1_bit9_miss", 1, 0, 9, False),
        ("L1_bit8_ignored", 1, 0, 8, True),
        ("L0N1_exact", 0, 1, None, True),
        ("L0N1_bit4_miss", 0, 1, 4, False),
        ("L0N1_bit3_ignored", 0, 1, 3, True),
        ("L0N0_exact", 0, 0, None, True),
        ("L0N0_bit0_miss", 0, 0, 0, False),
        ("L0N0_bit3_miss", 0, 0, 3, False),
        ("L0N0_bit8_miss", 0, 0, 8, False),
        ("L0N0_bit17_miss", 0, 0, 17, False),
        ("L0N0_bit26_miss", 0, 0, 26, False),
        ("L0N0_bit37_miss", 0, 0, 37, False),
    ]
    expected_range = []
    actual_range = []
    for name, level, n, bit, expect_hit in range_cases:
        tag = VPN_C if bit is None else VPN_C ^ (1 << bit)
        fields = _mode2_fields(
            VPN_C, vmid=CTX.hgatp_vmid, level=level, n=n, tag=tag
        )
        r_cmp, r_after = await _single_reply_case(
            env,
            CTX,
            Ask(vpn=VPN_C, s2xlate=2, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_range.append(
            (
                name,
                r_cmp.expectation.fill.valid,
                r_after.expectation.walk.valid,
            )
        )
        actual_range.append(
            (name, r_cmp.snapshot.fill_valid, r_after.snapshot.walk_valid)
        )
    ut_check("M-HIT-MODE2-RANGE", expected=expected_range, actual=actual_range)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MODE3")
async def test_hit_mode3(uca_ptwfilter_env, ut_check):
    """S-HIT-MODE3 / M-HIT-MODE3-IDENT, M-HIT-MODE3-EFFLEVEL,
    M-HIT-MODE3-EFFN.

    Stimulus: legal mode-3 reply varying G with VMID mismatch/match, S1 and S2
    level combinations (including 0), and S1 N/S2 N with nonzero level cross.
    Expected (ORACLE-HIT + ORACLE-MATCH): identifier like mode 1 but G does not
    waive VMID; effective level is min(S1,S2); effective N follows the spec
    formula over S1N/S2 level and S2N/S1 level.
    Completion: compare hit, getGpa and release for each effective L/N boundary
    and G/VMID control.
    """
    env = uca_ptwfilter_env
    def expected_record(name, r_cmp, r_after):
        return (
            name,
            r_cmp.expectation.fill.valid,
            r_cmp.expectation.fill.get_gpa
            if r_cmp.expectation.fill.valid
            else None,
            r_after.expectation.walk.valid,
        )

    def actual_record(name, r_cmp, r_after):
        return (
            name,
            r_cmp.snapshot.fill_valid,
            r_cmp.snapshot.fill_get_gpa
            if r_cmp.snapshot.fill_valid
            else None,
            r_after.snapshot.walk_valid,
        )

    ctx_high = Ctx(satp_asid=0x12, vsatp_asid=0x34, hgatp_vmid=0x4056)
    ident_cases = [
        ("vmid_asid_match_g0", CTX, 0x56, 0x34, 0, True),
        ("asid_mismatch_g0", CTX, 0x56, 0x35, 0, False),
        ("asid_mismatch_g1", CTX, 0x56, 0x35, 1, True),
        ("vmid_low_mismatch_g1", CTX, 0x57, 0x34, 1, False),
        ("vmid_high2_zero_ext_g1", ctx_high, 0x56, 0x34, 1, False),
    ]
    expected_ident = []
    actual_ident = []
    for name, ctx, vmid, asid, g, expect_hit in ident_cases:
        fields = _mode3_fields(
            VPN_A,
            vmid=vmid,
            asid=asid,
            s1_level=3,
            s2_level=3,
            g=g,
        )
        r_cmp, r_after = await _single_reply_case(
            env,
            ctx,
            Ask(vpn=VPN_A, s2xlate=3, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_ident.append(expected_record(name, r_cmp, r_after))
        actual_ident.append(actual_record(name, r_cmp, r_after))
    ut_check("M-HIT-MODE3-IDENT", expected=expected_ident, actual=actual_ident)

    efflevel_cases = [
        ("s1_3_s2_1_exact", 3, 1, None, True),
        ("s1_3_s2_1_bit26_miss", 3, 1, 26, False),
        ("s1_3_s2_1_bit9_miss", 3, 1, 9, False),
        ("s1_3_s2_1_bit8_ignored", 3, 1, 8, True),
        ("s1_1_s2_3_bit26_miss", 1, 3, 26, False),
        ("s1_2_s2_3_bit18_miss", 2, 3, 18, False),
        ("s1_3_s2_2_bit18_miss", 3, 2, 18, False),
        ("s1_3_s2_2_bit17_ignored", 3, 2, 17, True),
        ("s1_0_s2_2_bit0_miss", 0, 2, 0, False),
        ("s1_2_s2_0_bit0_miss", 2, 0, 0, False),
        ("s1_3_s2_3_bit26_ignored", 3, 3, 26, True),
        ("s1_3_s2_3_bit27_miss", 3, 3, 27, False),
    ]
    expected_level = []
    actual_level = []
    for name, s1_level, s2_level, bit, expect_hit in efflevel_cases:
        tag, low = _s1_addr_with_bit(VPN_A, bit)
        fields = _mode3_fields(
            VPN_A,
            vmid=CTX.hgatp_vmid,
            asid=CTX.vsatp_asid,
            s1_level=s1_level,
            s2_level=s2_level,
            tag=tag,
            addr_low=low,
        )
        r_cmp, r_after = await _single_reply_case(
            env,
            CTX,
            Ask(vpn=VPN_A, s2xlate=3, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_level.append(expected_record(name, r_cmp, r_after))
        actual_level.append(actual_record(name, r_cmp, r_after))
    ut_check("M-HIT-MODE3-EFFLEVEL", expected=expected_level, actual=actual_level)

    effn_cases = [
        ("s1n_s2lvl2_bit3_ignored", 0, 2, 1, 0, 3, True),
        ("s1n_s2lvl2_bit4_miss", 0, 2, 1, 0, 4, False),
        ("s2n_s1lvl0_bit3_miss", 0, 2, 0, 1, 3, False),
        ("s2n_s1lvl2_bit3_ignored", 2, 0, 0, 1, 3, True),
        ("s1n_s2lvl0_bit3_miss", 2, 0, 1, 0, 3, False),
        ("both_lvl0_s1n_only_bit3_miss", 0, 0, 1, 0, 3, False),
        ("both_lvl0_s2n_only_bit3_miss", 0, 0, 0, 1, 3, False),
        ("both_lvl0_both_n_bit3_ignored", 0, 0, 1, 1, 3, True),
        ("both_lvl0_both_n_bit4_miss", 0, 0, 1, 1, 4, False),
    ]
    expected_n = []
    actual_n = []
    for name, s1_level, s2_level, s1_n, s2_n, bit, expect_hit in effn_cases:
        tag, low = _s1_addr_with_bit(VPN_A, bit)
        fields = _mode3_fields(
            VPN_A,
            vmid=CTX.hgatp_vmid,
            asid=CTX.vsatp_asid,
            s1_level=s1_level,
            s2_level=s2_level,
            s1_n=s1_n,
            s2_n=s2_n,
            tag=tag,
            addr_low=low,
        )
        r_cmp, r_after = await _single_reply_case(
            env,
            CTX,
            Ask(vpn=VPN_A, s2xlate=3, get_gpa=1),
            Payload(**fields),
        )
        assert r_cmp.expectation.fill.valid == int(expect_hit)
        assert r_after.expectation.walk.valid == int(not expect_hit)
        expected_n.append(expected_record(name, r_cmp, r_after))
        actual_n.append(actual_record(name, r_cmp, r_after))
    ut_check("M-HIT-MODE3-EFFN", expected=expected_n, actual=actual_n)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MULTI")
async def test_hit_multi(uca_ptwfilter_env, ut_check):
    """S-HIT-MULTI / M-HIT-MULTI-RELEASE, M-HIT-GETGPA, M-HIT-UNSENT.

    Stimulus: allocate several slots coverable by one reply (different getGpa,
    including one unsent) plus at least one uncoverable slot; send one legal
    reply covering the hit set.
    Expected (ORACLE-HIT): fill valid=1 with full registered payload, getGpa
    from lowest hit slot, all hit slots including unsent released next edge,
    non-matching slot retained and still emit-able.
    Completion: compare fill getGpa and post-release walk set/resubmit; unsent
    hit slot must never emit.
    """
    env = uca_ptwfilter_env
    k_hit0 = VPN_A
    k_hit1 = VPN_A ^ (1 << 8)
    k_hit2 = VPN_A ^ (1 << 6)
    k_un = VPN_A ^ (1 << 30)
    assert len({k_hit0, k_hit1, k_hit2, k_un}) == 4
    reply = Payload(
        **_mode0_fields(
            k_hit0,
            asid=CTX.satp_asid,
            level=2,
            **{"s1_entry_ppn": 0x7AB, "s2_entry_tag": 0x2F0},
        )
    )
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=k_hit0, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=k_hit1, s2xlate=0, get_gpa=0)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=k_hit2, s2xlate=0, get_gpa=0)))
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=k_un, s2xlate=0, get_gpa=0)))
    r_send = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_idle = await env.step(CycleInput(ctx=CTX))
    r_reg = await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=reply))
    r_cmp = await env.step(CycleInput(ctx=CTX))
    r_after = await env.step(CycleInput(ctx=CTX))
    r_nonmatch_walk = await env.step(CycleInput(ctx=CTX, walk_ready=1))
    r_after2 = await env.step(CycleInput(ctx=CTX))

    assert r_send.expectation.walk.valid == 1
    assert r_send.expectation.walk.vpn == k_hit0
    assert r_idle.expectation.walk.valid == 1
    assert r_idle.expectation.walk.vpn == k_hit1
    assert r_reg.expectation.fill.valid == 0
    assert r_cmp.expectation.fill.valid == 1
    assert r_cmp.expectation.fill.get_gpa == 1
    assert r_cmp.expectation.fill.payload == reply
    assert r_cmp.expectation.walk.valid == 1
    assert r_cmp.expectation.walk.vpn == k_hit1
    assert r_after.expectation.walk.valid == 1
    assert r_after.expectation.walk.vpn == k_un
    assert r_after2.expectation.walk.valid == 0

    expected_release = {
        "fill_valid": r_cmp.expectation.fill.valid,
        "fill_payload": r_cmp.expectation.fill.payload.as_dict(),
        "post_release_walk_valid": r_after.expectation.walk.valid,
        "post_release_walk_vpn": r_after.expectation.walk.vpn,
        "nonmatch_accept_walk_valid": r_nonmatch_walk.expectation.walk.valid,
        "nonmatch_accept_walk_vpn": r_nonmatch_walk.expectation.walk.vpn,
        "post_nonmatch_walk_valid": r_after2.expectation.walk.valid,
    }
    actual_release = {
        "fill_valid": r_cmp.snapshot.fill_valid,
        "fill_payload": dict(r_cmp.snapshot.fill_payload),
        "post_release_walk_valid": r_after.snapshot.walk_valid,
        "post_release_walk_vpn": r_after.snapshot.walk_vpn,
        "nonmatch_accept_walk_valid": r_nonmatch_walk.snapshot.walk_valid,
        "nonmatch_accept_walk_vpn": r_nonmatch_walk.snapshot.walk_vpn,
        "post_nonmatch_walk_valid": r_after2.snapshot.walk_valid,
    }
    ut_check(
        "M-HIT-MULTI-RELEASE", expected=expected_release, actual=actual_release
    )

    expected_gpa = {
        "fill_valid": r_cmp.expectation.fill.valid,
        "fill_get_gpa": r_cmp.expectation.fill.get_gpa,
    }
    actual_gpa = {
        "fill_valid": r_cmp.snapshot.fill_valid,
        "fill_get_gpa": r_cmp.snapshot.fill_get_gpa,
    }
    ut_check("M-HIT-GETGPA", expected=expected_gpa, actual=actual_gpa)

    expected_unsent = {
        "pre_release_walk_valid": r_cmp.expectation.walk.valid,
        "pre_release_walk_vpn": r_cmp.expectation.walk.vpn,
        "post_release_walk_valid": r_after.expectation.walk.valid,
        "post_release_walk_vpn": r_after.expectation.walk.vpn,
        "post_all_sent_walk_valid": r_after2.expectation.walk.valid,
    }
    actual_unsent = {
        "pre_release_walk_valid": r_cmp.snapshot.walk_valid,
        "pre_release_walk_vpn": r_cmp.snapshot.walk_vpn,
        "post_release_walk_valid": r_after.snapshot.walk_valid,
        "post_release_walk_vpn": r_after.snapshot.walk_vpn,
        "post_all_sent_walk_valid": r_after2.snapshot.walk_valid,
    }
    ut_check("M-HIT-UNSENT", expected=expected_unsent, actual=actual_unsent)
    await _finish_clean(env, outstanding=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-NONE")
async def test_hit_none(uca_ptwfilter_env, ut_check):
    """S-HIT-NONE / M-HIT-NOMATCH.

    Stimulus: with stored valid slots, submit a legal reply matching none of
    them; also hold a registered response valid with no slots after release.
    Expected (ORACLE-HIT empty set): fill valid=0, output data/getGpa not
    consumable even if held, no slot released.
    Completion: next cycle compare fill valid low and slots retained; no extra
    fill in finite window.
    """
    env = uca_ptwfilter_env
    p_nomatch = Payload(
        **_mode0_fields(
            VPN_B,
            asid=CTX.satp_asid,
            level=3,
            **{"s1_entry_ppn": 0x601, "s2_entry_tag": 0x301},
        )
    )
    p_match = Payload(
        **_mode0_fields(
            VPN_A,
            asid=CTX.satp_asid,
            level=3,
            **{"s1_entry_ppn": 0x602, "s2_entry_tag": 0x302},
        )
    )
    await env.reset()
    await env.step(CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1)))
    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=p_nomatch))
    r_none = await env.step(CycleInput(ctx=CTX))
    r_after_none = await env.step(CycleInput(ctx=CTX))

    assert r_none.expectation.fill.valid == 0
    assert r_none.expectation.walk.valid == 1
    assert r_none.expectation.walk.vpn == VPN_A
    assert r_after_none.expectation.fill.valid == 0
    assert r_after_none.expectation.walk.valid == 1

    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=p_match))
    r_release = await env.step(CycleInput(ctx=CTX))
    r_release_after = await env.step(CycleInput(ctx=CTX))
    assert r_release.expectation.fill.valid == 1
    assert r_release_after.expectation.walk.valid == 0

    await env.step(CycleInput(ctx=CTX, reply_valid=1, reply=p_nomatch))
    r_empty = await env.step(CycleInput(ctx=CTX))
    r_empty_after = await env.step(CycleInput(ctx=CTX))
    assert r_empty.expectation.fill.valid == 0
    assert r_empty.expectation.walk.valid == 0
    assert r_empty_after.expectation.fill.valid == 0

    expected = {
        "nomatch_fill_valid": r_none.expectation.fill.valid,
        "nomatch_slot_walk_valid": r_none.expectation.walk.valid,
        "nomatch_slot_walk_vpn": r_none.expectation.walk.vpn,
        "nomatch_held_payload": r_none.expectation.fill.payload.as_dict(),
        "nomatch_next_fill_valid": r_after_none.expectation.fill.valid,
        "nomatch_next_walk_valid": r_after_none.expectation.walk.valid,
        "empty_table_registered_fill_valid": r_empty.expectation.fill.valid,
        "empty_table_held_payload": r_empty.expectation.fill.payload.as_dict(),
        "empty_table_next_fill_valid": r_empty_after.expectation.fill.valid,
    }
    actual = {
        "nomatch_fill_valid": r_none.snapshot.fill_valid,
        "nomatch_slot_walk_valid": r_none.snapshot.walk_valid,
        "nomatch_slot_walk_vpn": r_none.snapshot.walk_vpn,
        "nomatch_held_payload": dict(r_none.snapshot.fill_payload),
        "nomatch_next_fill_valid": r_after_none.snapshot.fill_valid,
        "nomatch_next_walk_valid": r_after_none.snapshot.walk_valid,
        "empty_table_registered_fill_valid": r_empty.snapshot.fill_valid,
        "empty_table_held_payload": dict(r_empty.snapshot.fill_payload),
        "empty_table_next_fill_valid": r_empty_after.snapshot.fill_valid,
    }
    ut_check("M-HIT-NOMATCH", expected=expected, actual=actual)
    await _finish_clean(env)


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-XLATE-DATA")
async def test_hit_xlate_data(uca_ptwfilter_env, ut_check):
    """S-HIT-XLATE-DATA / M-HIT-PAYLOAD, M-HIT-NONMATCH-NOGATE, M-HIT-FROMHW.

    Stimulus: matching legal reply with pf/af/gpf/gaf=1, S1 entry_v=0, and
    varying pteidx/ppn_low/pbmt/perms/ppn non-matching fields.
    Expected (ORACLE-HIT): these fields do not gate hit; fill outputs full
    registered payload field-by-field and fromHwPrefetch always 0.
    Completion: compare fill data to previous reply payload plus hit validity
    and release.
    """
    env = uca_ptwfilter_env
    payloads = [
        (
            "faults_and_entry_v0",
            Payload(
                **_mode0_fields(
                    VPN_A,
                    asid=CTX.satp_asid,
                    level=3,
                    s1_pf=1,
                    s1_af=1,
                    s2_gpf=1,
                    s2_gaf=1,
                    s1_entry_v=0,
                    s1_entry_pbmt=2,
                    s2_entry_pbmt=3,
                    s1_entry_perm_d=1,
                    s1_entry_perm_a=1,
                    s1_entry_perm_u=1,
                    s1_entry_perm_x=1,
                    s1_entry_perm_w=1,
                    s1_entry_perm_r=1,
                    s1_entry_ppn=(1 << 39) | 0x1234567,
                    s2_entry_ppn=0x2_3456_789A,
                    s2_entry_tag=0x2AA55AA55,
                    s2_entry_vmid=0x123,
                    s2_entry_n=1,
                    s2_entry_level=2,
                    s2_entry_perm_d=1,
                    s2_entry_perm_a=1,
                    s2_entry_perm_x=1,
                    s2_entry_perm_w=1,
                    s2_entry_perm_r=1,
                    **{
                        **{f"s1_ppn_low_{i}": (i + 1) & 7 for i in range(8)},
                        **{f"s1_pteidx_{i}": i & 1 for i in range(8)},
                    },
                )
            ),
        ),
        (
            "varying_nonmatch_fields",
            Payload(
                **_mode0_fields(
                    VPN_A,
                    asid=CTX.satp_asid,
                    level=3,
                    s1_pf=0,
                    s1_af=1,
                    s2_gpf=0,
                    s2_gaf=1,
                    s1_entry_v=0,
                    s1_entry_pbmt=1,
                    s2_entry_pbmt=0,
                    s1_entry_perm_d=0,
                    s1_entry_perm_a=1,
                    s1_entry_perm_u=0,
                    s1_entry_perm_x=1,
                    s1_entry_perm_w=0,
                    s1_entry_perm_r=1,
                    s1_entry_ppn=(1 << 40) | 0xABCDE,
                    s2_entry_ppn=0x3_FEDCBA98 & ((1 << 38) - 1),
                    s2_entry_tag=0x1_2345_6789 & ((1 << 38) - 1),
                    s2_entry_vmid=0x2AAA,
                    s2_entry_n=0,
                    s2_entry_level=1,
                    s2_entry_perm_d=0,
                    s2_entry_perm_a=1,
                    s2_entry_perm_x=0,
                    s2_entry_perm_w=1,
                    s2_entry_perm_r=0,
                    **{
                        **{f"s1_ppn_low_{i}": (7 - i) & 7 for i in range(8)},
                        **{f"s1_pteidx_{i}": (i + 1) & 1 for i in range(8)},
                    },
                )
            ),
        ),
    ]
    records = []
    for label, payload in payloads:
        await env.reset()
        await env.step(
            CycleInput(ctx=CTX, ask=Ask(vpn=VPN_A, s2xlate=0, get_gpa=1))
        )
        r_reg = await env.step(
            CycleInput(ctx=CTX, reply_valid=1, reply=payload)
        )
        r_fill = await env.step(CycleInput(ctx=CTX))
        r_after = await env.step(CycleInput(ctx=CTX))
        assert r_fill.expectation.fill.valid == 1
        assert r_fill.expectation.fill.get_gpa == 1
        assert r_fill.expectation.fill.payload == payload
        assert r_after.expectation.walk.valid == 0
        records.append((label, r_reg, r_fill, r_after))

    expected_payloads = []
    actual_payloads = []
    expected_nogate = []
    actual_nogate = []
    expected_hw = []
    actual_hw = []
    for label, r_reg, r_fill, r_after in records:
        expected_payloads.append(
            {
                "case": label,
                "fill_valid": r_fill.expectation.fill.valid,
                "fill_get_gpa": r_fill.expectation.fill.get_gpa,
                "fill_payload": r_fill.expectation.fill.payload.as_dict(),
            }
        )
        actual_payloads.append(
            {
                "case": label,
                "fill_valid": r_fill.snapshot.fill_valid,
                "fill_get_gpa": r_fill.snapshot.fill_get_gpa,
                "fill_payload": dict(r_fill.snapshot.fill_payload),
            }
        )
        expected_nogate.append(
            (
                label,
                r_fill.expectation.fill.valid,
                r_after.expectation.walk.valid,
            )
        )
        actual_nogate.append(
            (label, r_fill.snapshot.fill_valid, r_after.snapshot.walk_valid)
        )
        expected_hw.append((label, 0, 0, 0))
        actual_hw.append(
            (
                label,
                r_reg.snapshot.fill_from_hw_prefetch,
                r_fill.snapshot.fill_from_hw_prefetch,
                r_after.snapshot.fill_from_hw_prefetch,
            )
        )
    ut_check("M-HIT-PAYLOAD", expected=expected_payloads, actual=actual_payloads)
    ut_check("M-HIT-NONMATCH-NOGATE", expected=expected_nogate, actual=actual_nogate)
    ut_check("M-HIT-FROMHW", expected=expected_hw, actual=actual_hw)
    await _finish_clean(env)
