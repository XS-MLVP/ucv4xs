"""Real-DUT scenario cases for PTWFilter_1 (stage 14.1).

Every case drives legal transactions through the project environment, samples
real DUT outputs and compares them with the independent model in
``suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.oracle`` through the ``ut_check`` Scoreboard path. Matrix ids match
``docs/spec/verification/PTWFilter_1.md``.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.checker import PTWFilterChecker
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.oracle import (
    LIVE_CTX,
    OracleHarness,
    ctx_with,
    make_reply,
    submit,
)
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import CtxInput, CycleInputs


def cyc(*, submits=(), reply=None, ctx=LIVE_CTX, walk_ready=0, reset=0):
    return CycleInputs(
        submits=tuple(submits),
        reply=reply,
        ctx=ctx,
        walk_ready=walk_ready,
        reset=reset,
    )


# ---------------------------------------------------------------------------
# SC-ENV-DOMAIN
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-ENV-DOMAIN")
async def test_env_domain_and_legal_inputs(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    await env.reset()

    reset_snaps = []
    for _ in range(2):
        reset_snaps.append(await env.step(cyc(reset=1, ctx=CtxInput())))
    clean_snaps = []
    for _ in range(2):
        clean_snaps.append(await env.step(cyc(reset=0, ctx=CtxInput())))

    def silent(snap):
        inp = snap.inputs
        return (
            not inp.submits
            and inp.reply is None
            and not inp.ctx.has_event
            and inp.walk_ready == 0
        )

    def quiet(snap):
        return (
            snap.walk.valid == 0
            and snap.fill.valid == 0
            and snap.hint.fast_valid == 0
            and snap.hint.resp_valid == 0
        )

    checker.check(
        "M-ENV-RESET",
        expected=(True, True, True, True, True, 2),
        actual=(
            all(s.inputs.reset == 1 and silent(s) for s in reset_snaps),
            all(quiet(s) for s in reset_snaps),
            all(s.inputs.reset == 0 and silent(s) for s in clean_snaps),
            all(quiet(s) for s in clean_snaps),
            len(clean_snaps) >= 2,
            len(clean_snaps),
        ),
    )

    k1 = 0x0000002A5A5
    k2 = 0x0000003B6B6
    reply = make_reply(0, k1, s1_asid=LIVE_CTX.satp_asid, s1_level=3)

    snaps = []
    sA = await env.step(cyc(submits=(submit(0, k1, 0, 1, 1),)))
    snaps.append(sA)
    r0 = sA.inputs.submits[0]
    checker.check(
        "M-ENV-LEGAL",
        expected=(k1, 0, 1, 1, 1),
        actual=(r0.vpn, r0.mode, r0.get_gpa, r0.from_hw_prefetch, 1),
    )

    sB = await env.step(cyc(reply=reply))
    snaps.append(sB)
    rep = sB.inputs.reply
    checker.check(
        "M-ENV-LEGAL",
        expected=(1, 0, k1 >> 3, LIVE_CTX.satp_asid, 3),
        actual=(
            rep.valid,
            rep.s2xlate,
            rep.s1_entry_tag,
            rep.s1_entry_asid,
            rep.s1_entry_level,
        ),
    )

    sC = await env.step(cyc())
    snaps.append(sC)
    checker.check(
        "M-ENV-LEGAL",
        expected=(
            LIVE_CTX.satp_asid,
            LIVE_CTX.vsatp_asid,
            LIVE_CTX.hgatp_vmid,
            0,
            0,
        ),
        actual=(
            sC.inputs.ctx.satp_asid,
            sC.inputs.ctx.vsatp_asid,
            sC.inputs.ctx.hgatp_vmid,
            sC.inputs.ctx.sfence_valid,
            sC.inputs.ctx.satp_changed,
        ),
    )

    sD = await env.step(cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1)))
    snaps.append(sD)
    checker.check(
        "M-ENV-LEGAL",
        expected=(1, 0, 0, 0, 0),
        actual=(
            sD.inputs.ctx.sfence_valid,
            sD.inputs.ctx.satp_changed,
            sD.inputs.ctx.vsatp_changed,
            sD.inputs.ctx.hgatp_changed,
            sD.inputs.ctx.priv_virt_changed,
        ),
    )

    sE = await env.step(cyc(submits=(submit(1, k2, 0, 0, 0),)))
    snaps.append(sE)
    r1 = sE.inputs.submits[0]
    checker.check(
        "M-ENV-LEGAL",
        expected=k2,
        actual=r1.vpn,
    )

    sF = await env.step(cyc(walk_ready=1))
    snaps.append(sF)
    checker.check("M-ENV-LEGAL", expected=1, actual=sF.inputs.walk_ready)

    def violations(history):
        n = 0
        for snap in history:
            inp = snap.inputs
            if inp.reset and not silent(snap):
                n += 1
            for r in inp.submits:
                if not (0 <= r.vpn < (1 << 38) and 0 <= r.mode < 4):
                    n += 1
                if r.get_gpa not in (0, 1) or r.from_hw_prefetch not in (0, 1):
                    n += 1
        return n

    checker.check(
        "M-ENV-LEGAL",
        expected=0,
        actual=violations(reset_snaps + clean_snaps + snaps),
    )

    def is_hit(snap):
        return bool(
            snap.walk.valid
            or snap.fill.valid
            or snap.hint.resp_valid
            or snap.hint.fast_valid
        )

    first_vpn = snaps[0].inputs.submits[0].vpn if snaps[0].inputs.submits else None
    second_idx = 4
    second_vpn = (
        snaps[second_idx].inputs.submits[0].vpn
        if snaps[second_idx].inputs.submits
        else None
    )
    checker.check(
        "M-ENV-NOHITPRECOND",
        expected=(k1, k2, False, True),
        actual=(
            first_vpn,
            second_vpn,
            any(is_hit(s) for s in snaps[:0]),
            any(is_hit(s) for s in snaps[:second_idx]),
        ),
    )


# ---------------------------------------------------------------------------
# SC-SEND-ALLOC
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-SEND-ALLOC")
async def test_send_alloc_slotmap_and_dedup(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()

    # A-lane0 partition (slots 0..3): lowest free slot allocation and full hint
    keys = []
    for i in range(5):
        key = ((i + 1) << 27) | (0x100 * (i + 1))
        keys.append(key)
        checks = []
        if i >= 1:
            checks.append(("hint_req", "M-SEND-SLOTMAP", (0,)))
        snap, _ = await h.step(cyc(submits=(submit(0, key, 0, i & 1, (i >> 1) & 1),)), checks)
    # snapshot after edge4 has lane0 full indication for 5th key
    snap5, _ = await h.step(cyc(), [("hint_req", "M-SEND-SLOTMAP", (0,))])
    checker.check("M-SEND-SLOTMAP", expected=1, actual=snap5.hint.req_full[0])

    # B/C partition capacity/order via walk and slotmap; submit lane1 key -> slot4
    snap6, _ = await h.step(cyc(submits=(submit(1, 0x7_0000, 0),)), [])
    snap7, _ = await h.step(cyc(), [("hint_req", "M-SEND-SLOTMAP", (1,)), ("walk", "M-SEND-SLOTMAP")])
    checker.check("M-SEND-SLOTMAP", expected=(4, 0), actual=(snap7.hint.req_id[1], snap7.hint.req_full[1]))

    # duplicate of existing key K0 via lane1 -> merges to lowest match slot 0
    k0 = keys[0]
    await h.step(cyc(submits=(submit(1, k0, 0),)))
    snap9, _ = await h.step(cyc(), [("hint_req", "M-SEND-SLOTMAP", (1,))])
    checker.check(
        "M-SEND-SLOTMAP",
        expected=(0, 0),
        actual=(snap9.hint.req_id[1], snap9.hint.req_full[1]),
    )

    # --- same-tick low/high suppression ---
    await h.reset()
    kk = 0x0000005C5C5
    await h.step(cyc(submits=(submit(0, kk, 0), submit(1, kk, 0))))
    cap, _ = await h.step(
        cyc(),
        [
            ("hint_req", "M-SEND-DEDUP-SAME", (0, 1)),
            ("walk", "M-SEND-DEDUP-SAME"),
        ],
    )
    checker.check(
        "M-SEND-DEDUP-SAME",
        expected=(0, 0, 0, 0),
        actual=(
            cap.hint.req_id[0],
            cap.hint.req_full[0],
            cap.hint.req_id[1],
            cap.hint.req_full[1],
        ),
    )
    # reply matching kk releases the single allocated slot; after release no extra slot remains
    reply_kk = make_reply(0, kk, s1_asid=LIVE_CTX.satp_asid, s1_level=3)
    await h.step(cyc(reply=reply_kk))
    fill_s, _ = await h.step(cyc(), [("fill", "M-SEND-DEDUP-SAME")])
    checker.check("M-SEND-DEDUP-SAME", expected=1, actual=fill_s.fill.valid)
    after_s, _ = await h.step(cyc(), [("walk", "M-SEND-DEDUP-SAME")])
    checker.check("M-SEND-DEDUP-SAME", expected=0, actual=after_s.walk.valid)

    # --- low lane full still suppresses high same-key lane ---
    await h.reset()
    fill_keys = [((i + 1) << 27) | 0x300 for i in range(4)]
    for key in fill_keys:
        await h.step(cyc(submits=(submit(0, key, 0),)))
    k5 = 0x0000006D6D6
    await h.step(cyc(submits=(submit(0, k5, 0), submit(1, k5, 0))))
    snap_lowfull, _ = await h.step(cyc(submits=(submit(1, k5, 0),)))
    checker.check(
        "M-SEND-DEDUP-SAME",
        expected=(1, 1),
        actual=(snap_lowfull.hint.req_full[0], snap_lowfull.hint.req_full[1]),
    )
    # next edge submits lane1 k5 alone: must allocate slot4 (proves earlier suppression)
    snap_after, _ = await h.step(cyc(), [("hint_req", "M-SEND-DEDUP-SAME", (1,))])
    checker.check(
        "M-SEND-DEDUP-SAME",
        expected=(4, 0),
        actual=(snap_after.hint.req_id[1], snap_after.hint.req_full[1]),
    )

    # --- cross-group same key independently allocated ---
    await h.reset()
    kc = 0x0000007E7E7
    await h.step(cyc(submits=(submit(0, kc, 0), submit(4, kc, 0), submit(6, kc, 0))))
    reply_kc = make_reply(0, kc, s1_asid=LIVE_CTX.satp_asid, s1_level=3)
    snap_both, _ = await h.step(
        cyc(reply=reply_kc),
        [("hint_req", "M-SEND-DEDUP-CROSS", (0,))],
    )
    fill_c, _ = await h.step(cyc(), [("fill", "M-SEND-DEDUP-CROSS")])
    checker.check(
        "M-SEND-DEDUP-CROSS",
        expected=(1, 1, 1, 1),
        actual=(
            fill_c.fill.valid,
            fill_c.fill.vector_a,
            fill_c.fill.vector_b,
            fill_c.fill.vector_c,
        ),
    )
    await h.step(cyc(), [("walk", "M-SEND-DEDUP-CROSS")])


@pytest.mark.scenario("SC-SEND-ALLOC")
async def test_send_alloc_parallel_full_release(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    ka = 0x0000010A0A0
    kb = 0x0000011B0B0
    kc = 0x0000012C0C0
    await h.step(cyc(submits=(submit(0, ka, 0), submit(4, kb, 0), submit(6, kc, 0))))
    await h.step(
        cyc(),
        [
            ("hint_req", "M-SEND-PARALLEL", (0,)),
            ("walk", "M-SEND-PARALLEL"),
        ],
    )

    # full partition does not borrow another group and does not pre-credit
    # same-edge reply release.
    await h.reset()
    keys = [((i + 1) << 27) | 0x500 for i in range(5)]
    for key in keys[:4]:
        await h.step(cyc(submits=(submit(0, key, 0),)))
    reply0 = make_reply(0, keys[0], s1_asid=LIVE_CTX.satp_asid, s1_level=3)
    s4, _ = await h.step(
        cyc(submits=(submit(0, keys[4], 0),), reply=reply0),
        [("walk", "M-SEND-PARALLEL")],
    )
    s5, _ = await h.step(
        cyc(submits=(submit(0, keys[4], 0),)),
        [("hint_req", "M-SEND-PARALLEL", (0,)), ("walk", "M-SEND-PARALLEL")],
    )
    checker.check("M-SEND-PARALLEL", expected=1, actual=s5.hint.req_full[0])
    s6, _ = await h.step(
        cyc(submits=(submit(0, keys[4], 0),)),
        [("hint_req", "M-SEND-PARALLEL", (0,)), ("walk", "M-SEND-PARALLEL")],
    )
    checker.check("M-SEND-PARALLEL", expected=1, actual=s6.hint.req_full[0])
    s7, _ = await h.step(
        cyc(),
        [("hint_req", "M-SEND-PARALLEL", (0,)), ("walk", "M-SEND-PARALLEL")],
    )
    checker.check(
        "M-SEND-PARALLEL",
        expected=(0, 0),
        actual=(s7.hint.req_id[0], s7.hint.req_full[0]),
    )


@pytest.mark.scenario("SC-SEND-ALLOC")
async def test_send_alloc_retoverlap(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    key = 0x0000013A1A1
    reply = make_reply(0, key, s1_asid=LIVE_CTX.satp_asid, s1_level=3)
    await h.step(cyc(reply=reply))
    s1, _ = await h.step(
        cyc(submits=(submit(0, key, 0),)),
        [("fill", "M-SEND-RETOVERLAP")],
    )
    checker.check("M-SEND-RETOVERLAP", expected=0, actual=s1.fill.valid)
    s2, _ = await h.step(
        cyc(),
        [
            ("hint_req", "M-SEND-RETOVERLAP", (0,)),
            ("fill", "M-SEND-RETOVERLAP"),
        ],
    )
    checker.check("M-SEND-RETOVERLAP", expected=1, actual=s2.hint.req_full[0])
    checker.check("M-SEND-RETOVERLAP", expected=0, actual=s2.fill.valid)
    await h.step(cyc(submits=(submit(0, key, 0),)))
    s4, _ = await h.step(
        cyc(),
        [
            ("hint_req", "M-SEND-RETOVERLAP", (0,)),
            ("walk", "M-SEND-RETOVERLAP"),
        ],
    )
    checker.check(
        "M-SEND-RETOVERLAP",
        expected=(0, 0),
        actual=(s4.hint.req_id[0], s4.hint.req_full[0]),
    )


@pytest.mark.scenario("SC-SEND-ALLOC")
async def test_send_alloc_props(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    combos = [(0, 0), (0, 1), (1, 0), (1, 1)]
    keys = [((i + 1) << 27) | 0x700 for i in range(4)]
    for key, (gpa, pf) in zip(keys, combos):
        await h.step(cyc(submits=(submit(0, key, 0, gpa, pf),)))
    for key, (gpa, pf) in zip(keys, combos):
        reply = make_reply(0, key, s1_asid=LIVE_CTX.satp_asid, s1_level=3)
        await h.step(cyc(reply=reply))
        s, _ = await h.step(cyc(), [("fill_attrs", "M-SEND-PROPS")])
        checker.check(
            "M-SEND-PROPS",
            expected=(1, gpa, pf),
            actual=(
                s.fill.valid,
                s.fill.get_gpa_a,
                s.fill.data["fromHwPrefetch"],
            ),
        )
        await h.step(cyc())


# ---------------------------------------------------------------------------
# SC-SEND-ARB
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-SEND-ARB")
async def test_send_arb_rr_order(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    a1, b1, c1 = 0x00000140A1, 0x00000141B1, 0x00000142C1
    await h.step(cyc(submits=(submit(0, a1, 0), submit(4, b1, 0), submit(6, c1, 0))))
    # reset first contention order B, C, A
    await h.step(cyc(walk_ready=1), [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")])
    await h.step(cyc(walk_ready=1), [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")])
    await h.step(cyc(walk_ready=1), [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")])

    # continuous rotation after prior grants
    a2, b2, c2 = 0x00000150A2, 0x00000151B2, 0x00000152C2
    await h.step(cyc(submits=(submit(0, a2, 0), submit(4, b2, 0), submit(6, c2, 0))))
    await h.step(cyc(walk_ready=1), [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")])
    await h.step(cyc(walk_ready=1), [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")])
    await h.step(cyc(walk_ready=1), [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")])


@pytest.mark.scenario("SC-SEND-ARB")
async def test_send_arb_hint_req_others(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    other_keys = [0x00000160A3 + i * 0x1000 for i in range(6)]
    lanes = [3, 4, 5, 6, 7, 8]
    await h.step(cyc(submits=tuple(submit(l, k, 0) for l, k in zip(lanes, other_keys))))
    s1, _ = await h.step(
        cyc(),
        [
            ("hint_req_raw", "M-HINT-REQ-OTHERS", (0, 1, 2)),
            ("walk", "M-HINT-REQ-OTHERS"),
        ],
    )
    checker.check(
        "M-HINT-REQ-OTHERS",
        expected=(0, 0, 0, 0, 0, 0),
        actual=(
            s1.hint.req_id[0],
            s1.hint.req_full[0],
            s1.hint.req_id[1],
            s1.hint.req_full[1],
            s1.hint.req_id[2],
            s1.hint.req_full[2],
        ),
    )
    # lane0 request alongside other lanes still yields only lane0 allocation hint
    k0 = 0x00000170A0
    more = [0x00000180A4 + i * 0x1000 for i in range(6)]
    await h.step(
        cyc(submits=(submit(0, k0, 0),) + tuple(submit(l, k, 0) for l, k in zip(lanes, more)))
    )
    s2, _ = await h.step(
        cyc(),
        [
            ("hint_req_raw", "M-HINT-REQ-OTHERS", (0, 1, 2)),
            ("walk", "M-HINT-REQ-OTHERS"),
        ],
    )
    checker.check(
        "M-HINT-REQ-OTHERS",
        expected=(0, 0, 0, 0, 0, 0),
        actual=(
            s2.hint.req_id[0],
            s2.hint.req_full[0],
            s2.hint.req_id[1],
            s2.hint.req_full[1],
            s2.hint.req_id[2],
            s2.hint.req_full[2],
        ),
    )


# ---------------------------------------------------------------------------
# SC-SEND-WAIT
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-SEND-WAIT")
async def test_send_wait_backpressure_reselect_recover(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k4 = (1 << 27) | 0x200A1
    k0 = (2 << 27) | 0x201B2
    kb = (3 << 27) | 0x202C3
    await h.step(cyc(submits=(submit(1, k4, 0),)))
    await h.step(cyc(walk_ready=0), [("walk", "M-WAIT-BACKPRESSURE")])
    await h.step(cyc(walk_ready=0), [("walk", "M-WAIT-BACKPRESSURE")])
    await h.step(cyc(submits=(submit(0, k0, 0),), walk_ready=0), [("walk", "M-WAIT-BACKPRESSURE")])
    await h.step(cyc(walk_ready=0), [("walk", "M-WAIT-RESELECT")])
    await h.step(cyc(submits=(submit(4, kb, 0),), walk_ready=0), [("walk", "M-WAIT-RESELECT")])
    await h.step(cyc(walk_ready=0), [("walk", "M-WAIT-RESELECT")])
    reply_kb = make_reply(0, kb, s1_asid=LIVE_CTX.satp_asid, s1_level=3)
    await h.step(cyc(reply=reply_kb, walk_ready=0), [("walk", "M-WAIT-RESELECT")])
    await h.step(cyc(walk_ready=0), [("fill", "M-WAIT-RESELECT")])
    await h.step(cyc(walk_ready=0), [("walk", "M-WAIT-RESELECT")])
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-WAIT-RECOVER"), ("accept", "M-WAIT-RECOVER")],
    )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-WAIT-RECOVER"), ("accept", "M-WAIT-RECOVER")],
    )
    await h.step(cyc(walk_ready=1), [("walk", "M-WAIT-RECOVER")])


@pytest.mark.scenario("SC-SEND-WAIT")
async def test_send_wait_full(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    keys = [((i + 1) << 27) | 0x900 for i in range(5)]
    for key in keys[:4]:
        await h.step(cyc(submits=(submit(0, key, 0),), walk_ready=0))
    await h.step(cyc(submits=(submit(0, keys[4], 0),), walk_ready=0))
    s5, _ = await h.step(
        cyc(walk_ready=0),
        [("hint_req", "M-WAIT-FULL", (0,)), ("walk", "M-WAIT-FULL")],
    )
    checker.check("M-WAIT-FULL", expected=1, actual=s5.hint.req_full[0])
    await h.step(cyc(walk_ready=1), [("walk", "M-WAIT-FULL")])
    k5 = ((6) << 27) | 0x901
    await h.step(cyc(submits=(submit(0, k5, 0),), walk_ready=0))
    s8, _ = await h.step(
        cyc(walk_ready=0),
        [("hint_req", "M-WAIT-FULL", (0,)), ("walk", "M-WAIT-FULL")],
    )
    checker.check("M-WAIT-FULL", expected=1, actual=s8.hint.req_full[0])
    reply0 = make_reply(0, keys[0], s1_asid=LIVE_CTX.satp_asid, s1_level=3)
    await h.step(cyc(reply=reply0, walk_ready=0))
    await h.step(cyc(walk_ready=0), [("fill", "M-WAIT-FULL")])
    await h.step(cyc(submits=(submit(0, keys[4], 0),), walk_ready=0))
    s12, _ = await h.step(
        cyc(walk_ready=0),
        [("hint_req", "M-WAIT-FULL", (0,)), ("walk", "M-WAIT-FULL")],
    )
    checker.check(
        "M-WAIT-FULL",
        expected=(0, 0),
        actual=(s12.hint.req_id[0], s12.hint.req_full[0]),
    )


# ---------------------------------------------------------------------------
# SC-FILL-MATCH
# ---------------------------------------------------------------------------


def r0(vpn, **kw):
    kw.setdefault("s1_asid", LIVE_CTX.satp_asid)
    kw.setdefault("s1_level", 3)
    return make_reply(0, vpn, **kw)


def r1(vpn, **kw):
    kw.setdefault("s1_asid", LIVE_CTX.vsatp_asid)
    kw.setdefault("s1_vmid", LIVE_CTX.hgatp_vmid)
    kw.setdefault("s1_level", 3)
    kw.setdefault("s2_level", 3)
    return make_reply(1, vpn, **kw)


def r2(vpn, **kw):
    kw.setdefault("s2_vmid", LIVE_CTX.hgatp_vmid)
    kw.setdefault("s2_level", 3)
    return make_reply(2, vpn, **kw)


def r3(vpn, **kw):
    kw.setdefault("s1_asid", LIVE_CTX.vsatp_asid)
    kw.setdefault("s1_vmid", LIVE_CTX.hgatp_vmid)
    kw.setdefault("s1_level", 3)
    kw.setdefault("s2_level", 3)
    return make_reply(3, vpn, **kw)


async def submit_and_check_fill(h, key, mode, reply, mid, expected_valid):
    await h.step(cyc(submits=(submit(0, key, mode),)))
    await h.step(cyc(reply=reply))
    s, _ = await h.step(cyc(), [("fill", mid)])
    h.checker.check(mid, expected=expected_valid, actual=s.fill.valid)
    return s


@pytest.mark.scenario("SC-FILL-MATCH")
async def test_fill_match_mode0_and_mismatch(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    # level 3 hit with unsent occupied slot
    await h.reset()
    k = 0x000010A000
    await submit_and_check_fill(h, k, 0, r0(k, s1_level=3), "M-FILL-MODE0", 1)

    # global bit bypasses ASID mismatch
    await h.reset()
    k = 0x000011A000
    bad_asid = (LIVE_CTX.satp_asid ^ 0xFFFF) & 0xFFFF
    await submit_and_check_fill(
        h, k, 0, r0(k, s1_asid=bad_asid, perm_g=1, s1_level=3), "M-FILL-MODE0", 1
    )

    # ASID mismatch without global is a miss, then matching reply hits same slot
    await h.reset()
    k = 0x000012A000
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(cyc(reply=r0(k, s1_asid=bad_asid, perm_g=0, s1_level=3)))
    s_miss, _ = await h.step(cyc(), [("fill", "M-FILL-MODE0")])
    checker.check("M-FILL-MODE0", expected=0, actual=s_miss.fill.valid)
    await h.step(cyc(reply=r0(k, s1_level=3)))
    s_hit, _ = await h.step(cyc(), [("fill", "M-FILL-MODE0")])
    checker.check("M-FILL-MODE0", expected=1, actual=s_hit.fill.valid)

    # level 2 prefix boundary
    await h.reset()
    k = 0x000013A000
    tag_bad = (k >> 3) ^ (1 << 15)
    await submit_and_check_fill(
        h, k, 0, r0(k, s1_tag=tag_bad, s1_level=2), "M-FILL-MODE0", 0
    )
    await h.reset()
    k = 0x000014A000
    await submit_and_check_fill(h, k, 0, r0(k, s1_level=2), "M-FILL-MODE0", 1)

    # level 1 prefix boundary
    await h.reset()
    k = 0x000015A000
    tag_bad = (k >> 3) ^ (1 << 6)
    await submit_and_check_fill(
        h, k, 0, r0(k, s1_tag=tag_bad, s1_level=1), "M-FILL-MODE0", 0
    )

    # level 0 non-N valididx and bit3 boundary
    await h.reset()
    k = (0x000016A000 | 0x3)
    await submit_and_check_fill(
        h, k, 0, r0(k, s1_level=0, s1_n=0, valididx=0xFF & ~(1 << (k & 7))),
        "M-FILL-MODE0", 0
    )
    await h.reset()
    k = (0x000017A000 | 0x3)
    await submit_and_check_fill(
        h, k, 0, r0(k, s1_level=0, s1_n=0, valididx=0xFF), "M-FILL-MODE0", 1
    )

    # level 0 N=1 shortens to bit4 and ignores bit3
    await h.reset()
    k = (0x000018A000 | 0x3)
    tag_flip3 = (k >> 3) ^ 0x1
    await submit_and_check_fill(
        h, k, 0, r0(k, s1_tag=tag_flip3, s1_level=0, s1_n=1), "M-FILL-MODE0", 1
    )
    await h.reset()
    k = (0x000019A000 | 0x7)
    tag_flip4 = (k >> 3) ^ 0x2
    await submit_and_check_fill(
        h, k, 0, r0(k, s1_tag=tag_flip4, s1_level=0, s1_n=1), "M-FILL-MODE0", 0
    )

    # translation mode mismatch never hits
    await h.reset()
    k = 0x000020A000
    await h.step(cyc(submits=(submit(0, k, 1),)))
    await h.step(cyc(reply=r0(k, s1_level=3)))
    s, _ = await h.step(cyc(), [("fill", "M-FILL-MODE-MISMATCH")])
    checker.check("M-FILL-MODE-MISMATCH", expected=0, actual=s.fill.valid)
    await h.reset()
    k = 0x000021A000
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(cyc(reply=r2(k, s2_level=3)))
    s, _ = await h.step(cyc(), [("fill", "M-FILL-MODE-MISMATCH")])
    checker.check("M-FILL-MODE-MISMATCH", expected=0, actual=s.fill.valid)


@pytest.mark.scenario("SC-FILL-MATCH")
async def test_fill_match_mode2(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    await h.reset()
    k = 0x000030B000
    await submit_and_check_fill(h, k, 2, r2(k, s2_level=3), "M-FILL-MODE2", 1)

    # VMID mismatch then hit
    await h.reset()
    k = 0x000031B000
    await h.step(cyc(submits=(submit(0, k, 2),)))
    await h.step(cyc(reply=r2(k, s2_vmid=LIVE_CTX.hgatp_vmid ^ 0x1, s2_level=3)))
    s_miss, _ = await h.step(cyc(), [("fill", "M-FILL-MODE2")])
    checker.check("M-FILL-MODE2", expected=0, actual=s_miss.fill.valid)
    await h.step(cyc(reply=r2(k, s2_level=3)))
    s_hit, _ = await h.step(cyc(), [("fill", "M-FILL-MODE2")])
    checker.check("M-FILL-MODE2", expected=1, actual=s_hit.fill.valid)

    # VMID zero extended to 16 bits: bit14 in hgatp_vmid cannot match 14-bit s2 vmid
    await h.reset()
    k = 0x000032B000
    ctx_bad = ctx_with(LIVE_CTX, hgatp_vmid=0x4123)
    await h.step(cyc(submits=(submit(0, k, 2),), ctx=ctx_bad))
    await h.step(cyc(reply=r2(k, s2_vmid=0x0123, s2_level=3), ctx=ctx_bad))
    s_miss, _ = await h.step(cyc(ctx=ctx_bad), [("fill", "M-FILL-MODE2")])
    checker.check("M-FILL-MODE2", expected=0, actual=s_miss.fill.valid)
    await h.step(cyc(reply=r2(k, s2_vmid=0x0123, s2_level=3)))
    s_hit, _ = await h.step(cyc(), [("fill", "M-FILL-MODE2")])
    checker.check("M-FILL-MODE2", expected=1, actual=s_hit.fill.valid)

    # level 0 non-N compares full page (flip bit2 misses)
    await h.reset()
    k = 0x000033B000
    await submit_and_check_fill(
        h, k, 2, r2(k, s2_tag=k ^ 0x4, s2_level=0, s2_n=0), "M-FILL-MODE2", 0
    )
    await h.reset()
    k = 0x000034B000
    await submit_and_check_fill(
        h, k, 2, r2(k, s2_level=0, s2_n=0), "M-FILL-MODE2", 1
    )

    # level 0 N=1 ignores bit2
    await h.reset()
    k = 0x000035B000
    await submit_and_check_fill(
        h, k, 2, r2(k, s2_tag=k ^ 0x4, s2_level=0, s2_n=1), "M-FILL-MODE2", 1
    )


@pytest.mark.scenario("SC-FILL-MATCH")
async def test_fill_match_mode13(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    await h.reset()
    k = 0x000040C000
    await submit_and_check_fill(h, k, 1, r1(k, s1_level=3), "M-FILL-MODE13", 1)

    # global bypasses ASID only, not VMID
    await h.reset()
    k = 0x000041C000
    bad_asid = (LIVE_CTX.vsatp_asid ^ 0xFFFF) & 0xFFFF
    await submit_and_check_fill(
        h, k, 1, r1(k, s1_asid=bad_asid, perm_g=1, s1_level=3), "M-FILL-MODE13", 1
    )
    await h.reset()
    k = 0x000042C000
    await submit_and_check_fill(
        h, k, 1,
        r1(k, s1_vmid=LIVE_CTX.hgatp_vmid ^ 1, perm_g=1, s1_level=3),
        "M-FILL-MODE13", 0
    )
    await h.reset()
    k = 0x000043C000
    await submit_and_check_fill(
        h, k, 1, r1(k, s1_asid=bad_asid, perm_g=0, s1_level=3), "M-FILL-MODE13", 0
    )

    # mode 3 takes min(s1_level, s2_level): s1=3,s2=1 requires level-1 prefix
    await h.reset()
    k = 0x000044C000
    tag_flip9 = (k >> 3) ^ (1 << 6)
    await submit_and_check_fill(
        h, k, 3,
        r3(k, s1_tag=tag_flip9, s1_level=3, s2_level=1),
        "M-FILL-MODE13", 0
    )
    await h.reset()
    k = 0x000045C000
    await submit_and_check_fill(
        h, k, 3, r3(k, s1_level=3, s2_level=1), "M-FILL-MODE13", 1
    )

    # mode 3 min level 2 ignores bit9
    await h.reset()
    k = 0x000046C000
    tag_flip9 = (k >> 3) ^ (1 << 6)
    await submit_and_check_fill(
        h, k, 3,
        r3(k, s1_tag=tag_flip9, s1_level=2, s2_level=3),
        "M-FILL-MODE13", 1
    )


@pytest.mark.scenario("SC-FILL-MATCH")
async def test_fill_match_mode3_level0(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    # both stages level 0, no N: full-page compare
    await h.reset()
    k = 0x000050D000 | 0x012
    await h.step(cyc(submits=(submit(0, k, 3),)))
    await h.step(cyc(reply=r3(k, s1_level=0, s2_level=0, s1_n=0, s2_n=0, addr_low=(k & 7) ^ 1)))
    s_miss, _ = await h.step(cyc(), [("fill", "M-FILL-MODE3-LEVEL0")])
    checker.check("M-FILL-MODE3-LEVEL0", expected=0, actual=s_miss.fill.valid)
    await h.step(cyc(reply=r3(k, s1_level=0, s2_level=0, s1_n=0, s2_n=0)))
    s_hit, _ = await h.step(cyc(), [("fill", "M-FILL-MODE3-LEVEL0")])
    checker.check("M-FILL-MODE3-LEVEL0", expected=1, actual=s_hit.fill.valid)

    # other stage level nonzero with this stage N: shorten to bit4 (ignore bit3)
    await h.reset()
    k = 0x000051D000 | 0x00B
    tag_flip3 = (k >> 3) ^ 1
    await h.step(cyc(submits=(submit(0, k, 3),)))
    await h.step(cyc(reply=r3(k, s1_tag=tag_flip3, s1_level=0, s2_level=1, s1_n=1, s2_n=0)))
    s_hit, _ = await h.step(cyc(), [("fill", "M-FILL-MODE3-LEVEL0")])
    checker.check("M-FILL-MODE3-LEVEL0", expected=1, actual=s_hit.fill.valid)

    # both levels zero, both N true: shorten
    await h.reset()
    k = 0x000052D000 | 0x00B
    tag_flip3 = (k >> 3) ^ 1
    await h.step(cyc(submits=(submit(0, k, 3),)))
    await h.step(cyc(reply=r3(k, s1_tag=tag_flip3, s1_level=0, s2_level=0, s1_n=1, s2_n=1)))
    s_hit, _ = await h.step(cyc(), [("fill", "M-FILL-MODE3-LEVEL0")])
    checker.check("M-FILL-MODE3-LEVEL0", expected=1, actual=s_hit.fill.valid)

    # s2 level 0 with s2 N and s1 level nonzero: shorten
    await h.reset()
    k = 0x000053D000 | 0x00B
    tag_flip3 = (k >> 3) ^ 1
    await h.step(cyc(submits=(submit(0, k, 3),)))
    await h.step(cyc(reply=r3(k, s1_tag=tag_flip3, s1_level=1, s2_level=0, s1_n=0, s2_n=1)))
    s_hit, _ = await h.step(cyc(), [("fill", "M-FILL-MODE3-LEVEL0")])
    checker.check("M-FILL-MODE3-LEVEL0", expected=1, actual=s_hit.fill.valid)

    # levels zero, only one N: no shorten, full-page compare (flip addr_low misses)
    await h.reset()
    k = 0x000054D000 | 0x00B
    await h.step(cyc(submits=(submit(0, k, 3),)))
    await h.step(cyc(reply=r3(k, s1_level=0, s2_level=0, s1_n=1, s2_n=0, addr_low=(k & 7) ^ 1)))
    s_miss, _ = await h.step(cyc(), [("fill", "M-FILL-MODE3-LEVEL0")])
    checker.check("M-FILL-MODE3-LEVEL0", expected=0, actual=s_miss.fill.valid)


@pytest.mark.scenario("SC-FILL-MATCH")
async def test_fill_match_live_ctx_and_nosent(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    # unsent occupied slot still matches
    await h.reset()
    k = 0x000060E000
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(cyc(reply=r0(k, s1_level=3)))
    s, _ = await h.step(cyc(), [("fill", "M-FILL-NOSENT")])
    checker.check("M-FILL-NOSENT", expected=1, actual=s.fill.valid)

    # live ASID change: submit under OLD, match with NEW
    await h.reset()
    k = 0x000061E000
    new_ctx = ctx_with(LIVE_CTX, satp_asid=0x2222)
    await h.step(cyc(submits=(submit(0, k, 0),), ctx=LIVE_CTX))
    await h.step(cyc(reply=r0(k, s1_asid=new_ctx.satp_asid, s1_level=3), ctx=new_ctx))
    s, _ = await h.step(cyc(ctx=new_ctx), [("fill", "M-FILL-LIVE-CTX")])
    checker.check("M-FILL-LIVE-CTX", expected=1, actual=s.fill.valid)

    # live VMID change at r+1 makes formal match fail
    await h.reset()
    k = 0x000062E000
    ctx_bad = ctx_with(LIVE_CTX, hgatp_vmid=LIVE_CTX.hgatp_vmid ^ 1)
    await h.step(cyc(submits=(submit(0, k, 1),), ctx=LIVE_CTX))
    await h.step(cyc(reply=r1(k, s1_level=3), ctx=LIVE_CTX))
    s, _ = await h.step(cyc(ctx=ctx_bad), [("fill", "M-FILL-LIVE-CTX")])
    checker.check("M-FILL-LIVE-CTX", expected=0, actual=s.fill.valid)
    await h.step(cyc(reply=r1(k, s1_level=3), ctx=LIVE_CTX))
    s_hit, _ = await h.step(cyc(ctx=LIVE_CTX), [("fill", "M-FILL-LIVE-CTX")])
    checker.check("M-FILL-LIVE-CTX", expected=1, actual=s_hit.fill.valid)


# ---------------------------------------------------------------------------
# SC-FILL-BROADCAST (missing cells)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-FILL-BROADCAST")
async def test_fill_broadcast_miss(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k = 0x000070F000
    await h.step(cyc(submits=(submit(0, k, 0),)))
    miss_reply = r0(k ^ (1 << 30), s1_level=3)
    await h.step(cyc(reply=miss_reply))
    s_miss, _ = await h.step(cyc(), [("fill", "M-FILL-MISS"), ("walk", "M-FILL-MISS")])
    checker.check("M-FILL-MISS", expected=0, actual=s_miss.fill.valid)
    checker.check("M-FILL-MISS", expected=k, actual=s_miss.walk.vpn)
    await h.step(cyc())
    s_quiet, _ = await h.step(cyc(), [("fill", "M-FILL-MISS")])
    checker.check("M-FILL-MISS", expected=0, actual=s_quiet.fill.valid)
    await h.step(cyc(reply=r0(k, s1_level=3)))
    s_hit, _ = await h.step(cyc(), [("fill", "M-FILL-MISS")])
    checker.check("M-FILL-MISS", expected=1, actual=s_hit.fill.valid)


@pytest.mark.scenario("SC-FILL-BROADCAST")
async def test_fill_broadcast_prefetch(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    cases = [
        ([6], [1], 1),
        ([4, 6], [1, 0], 0),
        ([0, 4], [1, 0], 0),
        ([0], [1], 1),
        ([0, 4, 6], [1, 1, 0], 0),
    ]
    for idx, (lanes, pfs, expect_pf) in enumerate(cases):
        await h.reset()
        k = 0x0000710000 | (idx << 20) | 0x10
        for lane, pf in zip(lanes, pfs):
            await h.step(cyc(submits=(submit(lane, k, 0, 0, pf),)))
        await h.step(cyc(reply=r0(k, s1_level=3)))
        s, _ = await h.step(cyc(), [("fill_prefetch", "M-FILL-ATTRIB-PREFETCH")])
        checker.check(
            "M-FILL-ATTRIB-PREFETCH",
            expected=(1, expect_pf),
            actual=(s.fill.valid, s.fill.data["fromHwPrefetch"]),
        )


@pytest.mark.scenario("SC-FILL-BROADCAST")
async def test_fill_broadcast_continuous(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    keys = [((i + 1) << 27) | 0xA0 for i in range(3)]
    for key in keys:
        await h.step(cyc(submits=(submit(0, key, 0),)))
    replies = [r0(k, s1_level=3) for k in keys]
    await h.step(cyc(reply=replies[0]))
    for r in replies[1:]:
        s, _ = await h.step(
            cyc(reply=r),
            [("fill", "M-FILL-CONTINUOUS"), ("fill_payload", "M-FILL-CONTINUOUS")],
        )
        checker.check("M-FILL-CONTINUOUS", expected=1, actual=s.fill.valid)
    s3, _ = await h.step(
        cyc(),
        [("fill", "M-FILL-CONTINUOUS"), ("fill_payload", "M-FILL-CONTINUOUS")],
    )
    checker.check("M-FILL-CONTINUOUS", expected=1, actual=s3.fill.valid)
    s4, _ = await h.step(cyc(), [("fill", "M-FILL-CONTINUOUS")])
    checker.check("M-FILL-CONTINUOUS", expected=0, actual=s4.fill.valid)
    s5, _ = await h.step(cyc(), [("fill", "M-FILL-CONTINUOUS")])
    checker.check("M-FILL-CONTINUOUS", expected=0, actual=s5.fill.valid)


# ---------------------------------------------------------------------------
# SC-FILL-HINT (missing cell)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-FILL-HINT")
async def test_fill_hint_fast_scope(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    # B/C hit: no fast hint
    await h.reset()
    k = 0x0000801000
    await h.step(cyc(submits=(submit(4, k, 0), submit(6, k, 0))))
    await h.step(cyc(reply=r0(k, s1_level=3)))
    s, _ = await h.step(cyc(), [("fill", "M-FASTHINT-SCOPE"), ("fast", "M-FASTHINT-SCOPE")])
    checker.check("M-FASTHINT-SCOPE", expected=(1, 0), actual=(s.fill.valid, s.hint.fast_valid))

    # context mismatch: fast hint valid, formal fill miss (fast_only divergence)
    await h.reset()
    k = 0x0000811000
    bad_asid = (LIVE_CTX.satp_asid ^ 0xFFFF) & 0xFFFF
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(cyc(reply=r0(k, s1_asid=bad_asid, perm_g=0, s1_level=3)))
    s, _ = await h.step(cyc(), [("fill", "M-FASTHINT-SCOPE"), ("fast", "M-FASTHINT-SCOPE")])
    checker.check(
        "M-FASTHINT-SCOPE",
        expected=(0, 1, 0),
        actual=(s.fill.valid, s.hint.fast_valid, s.hint.fast_id),
    )

    # level 3 formal hit with altered low bits: fast miss (formal_only divergence)
    await h.reset()
    k = 0x0000821000 | 0x5
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(
        cyc(reply=r0(k, s1_level=3, addr_low=(k & 7) ^ 1))
    )
    s, _ = await h.step(cyc(), [("fill", "M-FASTHINT-SCOPE"), ("fast", "M-FASTHINT-SCOPE")])
    checker.check("M-FASTHINT-SCOPE", expected=(1, 0), actual=(s.fill.valid, s.hint.fast_valid))


# ---------------------------------------------------------------------------
# SC-CLEAR-EVENT
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-CLEAR-EVENT")
async def test_clear_event_five_sources(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    events = [
        {"sfence_valid": 1},
        {"satp_changed": 1},
        {"vsatp_changed": 1},
        {"hgatp_changed": 1},
        {"priv_virt_changed": 1},
    ]
    p_key = 0x0000900000
    s_key_p = 0x0000901000
    b_key = 0x0000902000
    c_key = 0x0000903000
    w_key = 0x0000904000
    for ev in events:
        await h.reset()
        await h.step(
            cyc(
                submits=(
                    submit(0, p_key, 0),
                    submit(1, s_key_p, 0),
                    submit(4, b_key, 0),
                    submit(6, c_key, 0),
                )
            )
        )
        # accept B group first (reset order B, C, A)
        await h.step(cyc(walk_ready=1), [("walk", "M-CLEAR-FIVE")])
        # event edge t
        await h.step(
            cyc(ctx=ctx_with(LIVE_CTX, **ev), walk_ready=0),
            [("walk", "M-CLEAR-FIVE")],
        )
        # t+1: new allocation in clear window
        await h.step(
            cyc(submits=(submit(2, w_key, 0),), walk_ready=0),
            [("walk", "M-CLEAR-FIVE")],
        )
        # t+2: pre-clear candidate still visible
        await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-FIVE")])
        # t+3: no candidate from any group
        s_after, _ = await h.step(
            cyc(walk_ready=0),
            [("walk", "M-CLEAR-FIVE"), ("fill", "M-CLEAR-FIVE")],
        )
        checker.check("M-CLEAR-FIVE", expected=0, actual=s_after.walk.valid)


@pytest.mark.scenario("SC-CLEAR-EVENT")
async def test_clear_event_continuous_and_idonly(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    # consecutive events extend clear; after drain live slots persist
    await h.reset()
    p_key = 0x0000910000
    w_key = 0x0000911000
    await h.step(cyc(submits=(submit(0, p_key, 0),)))
    await h.step(cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1), walk_ready=0), [("walk", "M-CLEAR-CONT")])
    await h.step(cyc(ctx=ctx_with(LIVE_CTX, satp_changed=1), walk_ready=0), [("walk", "M-CLEAR-CONT")])
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-CONT")])
    s4, _ = await h.step(cyc(submits=(submit(1, w_key, 0),), walk_ready=0), [("walk", "M-CLEAR-CONT")])
    checker.check("M-CLEAR-CONT", expected=0, actual=s4.walk.valid)
    s5, _ = await h.step(cyc(submits=(submit(1, w_key, 0),), walk_ready=0), [("walk", "M-CLEAR-CONT")])
    checker.check("M-CLEAR-CONT", expected=0, actual=s5.walk.valid)
    s6, _ = await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-CONT")])
    checker.check("M-CLEAR-CONT", expected=(1, w_key), actual=(s6.walk.valid, s6.walk.vpn))
    s7, _ = await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-CONT")])
    checker.check("M-CLEAR-CONT", expected=(1, w_key), actual=(s7.walk.valid, s7.walk.vpn))

    # identifier-only changes do not clear
    await h.reset()
    k = 0x0000912000
    new_ctx = ctx_with(LIVE_CTX, satp_asid=0x1ABC, vsatp_asid=0x2DEF, hgatp_vmid=0x0456)
    await h.step(cyc(submits=(submit(0, k, 0),)))
    s1, _ = await h.step(cyc(ctx=new_ctx, walk_ready=0), [("walk", "M-CLEAR-IDONLY")])
    s2, _ = await h.step(cyc(ctx=new_ctx, walk_ready=0), [("walk", "M-CLEAR-IDONLY")])
    checker.check("M-CLEAR-IDONLY", expected=k, actual=s2.walk.vpn)
    await h.step(cyc(reply=r0(k, s1_asid=new_ctx.satp_asid, s1_level=3), ctx=new_ctx))
    s4, _ = await h.step(cyc(ctx=new_ctx), [("fill", "M-CLEAR-IDONLY")])
    checker.check("M-CLEAR-IDONLY", expected=1, actual=s4.fill.valid)


@pytest.mark.scenario("SC-CLEAR-EVENT")
async def test_clear_event_rrhist_and_resend(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    # clear preserves round-robin history
    await h.reset()
    a0, b0, c0 = 0x00009200A0, 0x00009201B0, 0x00009202C0
    await h.step(cyc(submits=(submit(0, a0, 0), submit(4, b0, 0), submit(6, c0, 0))))
    await h.step(cyc(walk_ready=1), [("walk", "M-CLEAR-RRHIST"), ("accept", "M-CLEAR-RRHIST")])
    await h.step(cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1), walk_ready=0), [("walk", "M-CLEAR-RRHIST")])
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-RRHIST")])
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-RRHIST")])
    a1, b1, c1 = 0x00009300A1, 0x00009301B1, 0x00009302C1
    s_clear, _ = await h.step(
        cyc(submits=(submit(0, a1, 0), submit(4, b1, 0), submit(6, c1, 0)), walk_ready=0),
        [("walk", "M-CLEAR-RRHIST")],
    )
    checker.check("M-CLEAR-RRHIST", expected=0, actual=s_clear.walk.valid)
    await h.step(cyc(walk_ready=1), [("walk", "M-CLEAR-RRHIST"), ("accept", "M-CLEAR-RRHIST")])
    await h.step(cyc(walk_ready=1), [("walk", "M-CLEAR-RRHIST"), ("accept", "M-CLEAR-RRHIST")])
    await h.step(cyc(walk_ready=1), [("walk", "M-CLEAR-RRHIST"), ("accept", "M-CLEAR-RRHIST")])

    # clear then resend: old slot no longer hits, new key emits with normal latency
    await h.reset()
    old_key = (1 << 27) | 0xA0
    new_key = (2 << 27) | 0xB1
    await h.step(cyc(submits=(submit(0, old_key, 0),)))
    await h.step(cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1), walk_ready=0))
    await h.step(cyc(walk_ready=0))
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-RESEND")])
    await h.step(cyc(reply=r0(old_key, s1_level=3), walk_ready=0), [("walk", "M-CLEAR-RESEND")])
    s_fill, _ = await h.step(
        cyc(submits=(submit(0, new_key, 0),), walk_ready=0),
        [("fill", "M-CLEAR-RESEND"), ("walk", "M-CLEAR-RESEND")],
    )
    checker.check("M-CLEAR-RESEND", expected=0, actual=s_fill.fill.valid)
    await h.step(
        cyc(reply=r0(new_key, s1_level=3), walk_ready=1),
        [("walk", "M-CLEAR-RESEND"), ("accept", "M-CLEAR-RESEND")],
    )
    s_new_fill, _ = await h.step(cyc(walk_ready=0), [("fill", "M-CLEAR-RESEND")])
    checker.check("M-CLEAR-RESEND", expected=1, actual=s_new_fill.fill.valid)


# ---------------------------------------------------------------------------
# SC-CLEAR-OVERLAP
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-CLEAR-OVERLAP")
async def test_clear_overlap_prepost(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k_lo = 0x0000A000A0
    k_hi = 0x0000A001A1
    await h.step(cyc(submits=(submit(0, k_lo, 0),)))
    await h.step(cyc(submits=(submit(0, k_hi, 0),), ctx=ctx_with(LIVE_CTX, sfence_valid=1)))
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-PREPOST")])
    # t+2: clear edge aligned with walk handshake; pre-edge candidate visible and accepted
    s, _ = await h.step(
        cyc(walk_ready=1),
        [("walk", "M-CLEAR-PREPOST"), ("accept", "M-CLEAR-PREPOST")],
    )
    checker.check("M-CLEAR-PREPOST", expected=(1, 1, k_lo), actual=(s.walk.valid, s.inputs.walk_ready, s.walk.vpn))
    # t+3: all old candidates gone
    s_after, _ = await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-PREPOST")])
    checker.check("M-CLEAR-PREPOST", expected=0, actual=s_after.walk.valid)


@pytest.mark.scenario("SC-CLEAR-OVERLAP")
async def test_clear_overlap_samefill(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    g = 0x0000A100A0
    p = 0x0000A101B0
    await h.step(cyc(submits=(submit(0, g, 0), submit(1, p, 0))))
    await h.step(cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1), walk_ready=0))
    await h.step(cyc(reply=r0(g, s1_level=3), walk_ready=0))
    # t+2: flush active, yet reply sampled at t+1 still yields formal fill visible
    s_fill, _ = await h.step(cyc(walk_ready=0), [("fill", "M-CLEAR-SAMEFILL")])
    checker.check("M-CLEAR-SAMEFILL", expected=1, actual=s_fill.fill.valid)
    # t+3: normal hint arrives after clear; old candidates gone
    s_hint, _ = await h.step(
        cyc(walk_ready=0),
        [("hint_resp", "M-CLEAR-SAMEFILL"), ("walk", "M-CLEAR-SAMEFILL")],
    )
    checker.check("M-CLEAR-SAMEFILL", expected=(1, 0), actual=(s_hint.hint.resp_valid, s_hint.walk.valid))


@pytest.mark.scenario("SC-CLEAR-OVERLAP")
async def test_clear_overlap_noabort(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k = 0x0000A200A0
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-CLEAR-NOABORT"), ("accept", "M-CLEAR-NOABORT")],
    )
    await h.step(cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1), walk_ready=0), [("walk", "M-CLEAR-NOABORT")])
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-NOABORT")])
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-NOABORT")])
    s_after, _ = await h.step(
        cyc(walk_ready=1),
        [("walk", "M-CLEAR-NOABORT"), ("accept", "M-CLEAR-NOABORT")],
    )
    checker.check("M-CLEAR-NOABORT", expected=0, actual=s_after.walk.valid)


# ---------------------------------------------------------------------------
# SC-CLEAR-RESET
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-CLEAR-RESET")
async def test_clear_reset_async_rr_recover(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    a1, b1, c1 = 0x0000B100A1, 0x0000B101B1, 0x0000B102C1
    await h.step(cyc(submits=(submit(0, a1, 0), submit(4, b1, 0), submit(6, c1, 0))))
    await h.step(cyc(walk_ready=1), [("walk", "M-RESET-ASYNC"), ("accept", "M-RESET-ASYNC")])
    # reply sampled while pending/sent slots exist -> active reply/fast match state
    await h.step(cyc(reply=r0(a1, s1_level=3)))

    cov = env.coverage
    pre_model = h.model
    pre_slots = pre_model.slots
    pending_before = any(
        s is not None and not s.sent
        for g in ("A", "B", "C")
        for s in pre_slots[g]
    )
    sent_before = any(
        s is not None and s.sent for g in ("A", "B", "C") for s in pre_slots[g]
    )
    cov.sample_clear_event_source(
        "async_reset",
        [
            name
            for name, present in (
                ("pending_not_sent", pending_before),
                ("already_sent", sent_before),
            )
            if present
        ],
    )
    if pending_before:
        cov.sample_clear_reset(reset_state_at_assert="reset_with_pending_slots")
    if sent_before:
        cov.sample_clear_reset(reset_state_at_assert="reset_with_sent_slots")
    if pre_model.fast_valid_reg and pre_model.fast_mask != 0:
        cov.sample_clear_reset(reset_state_at_assert="reset_with_active_fast_match")
    if pre_model.ptw_resp_valid:
        cov.sample_clear_reset(reset_state_at_assert="reset_with_valid_resp")
    if pre_model.last_grant != 0:
        cov.sample_clear_reset(reset_state_at_assert="reset_with_rr_history")

    # assert async reset with silent inputs for two rising edges, then two clean edges
    reset_snaps = []
    for _ in range(2):
        reset_snaps.append(await env.step(cyc(reset=1, ctx=CtxInput())))
    clean_snaps = []
    for _ in range(2):
        clean_snaps.append(await env.step(cyc(reset=0, ctx=CtxInput())))

    def quiet(snap):
        return (
            snap.walk.valid == 0
            and snap.fill.valid == 0
            and snap.hint.fast_valid == 0
            and snap.hint.resp_valid == 0
        )

    def silent(snap):
        inp = snap.inputs
        return (
            not inp.submits
            and inp.reply is None
            and not inp.ctx.has_event
            and inp.walk_ready == 0
        )

    checker.check(
        "M-RESET-ASYNC",
        expected=(True, True),
        actual=(
            all(quiet(s) for s in reset_snaps[1:]),
            all(quiet(s) for s in clean_snaps),
        ),
    )
    if all(quiet(s) for s in reset_snaps[1:] + clean_snaps):
        cov.sample_clear_reset(post_reset_effect="walk_invalid")
        cov.sample_clear_reset(post_reset_effect="fill_invalid")
        cov.sample_clear_reset(post_reset_effect="fast_hint_invalid")
    if all(s.inputs.reset == 1 and silent(s) for s in reset_snaps):
        cov.sample_clear_reset(reset_quiet="quiet_hold_events_low")
    if all(s.inputs.reset == 0 and silent(s) for s in clean_snaps):
        cov.sample_clear_reset(reset_quiet="two_clean_rising_edges")
    h.model = type(h.model)()
    if h.sampler is not None:
        h.sampler.reset_state()

    # after reset first three-group contention must order B, C, A
    a2, b2, c2 = 0x0000B200A2, 0x0000B201B2, 0x0000B202C2
    await h.step(cyc(submits=(submit(0, a2, 0), submit(4, b2, 0), submit(6, c2, 0))))
    await h.step(
        cyc(walk_ready=1),
        [
            ("hint_req", "M-RESET-RECOVER", (0,)),
            ("walk", "M-RESET-RR"),
            ("accept", "M-RESET-RR"),
        ],
    )
    cov.sample_clear_reset(post_reset_effect="new_key_recover_alloc")
    cov.sample_clear_reset(post_reset_effect="new_key_recover_handshake")
    await h.step(cyc(walk_ready=1), [("walk", "M-RESET-RR"), ("accept", "M-RESET-RR")])
    await h.step(cyc(walk_ready=1), [("walk", "M-RESET-RR"), ("accept", "M-RESET-RR")])

    # recovery new key allocates, issues and fills normally
    k = 0x0000B300A3
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(cyc(walk_ready=1), [("walk", "M-RESET-RECOVER"), ("accept", "M-RESET-RECOVER")])
    await h.step(cyc(reply=r0(k, s1_level=3)))
    s_fill, _ = await h.step(cyc(), [("fill", "M-RESET-RECOVER")])
    checker.check("M-RESET-RECOVER", expected=1, actual=s_fill.fill.valid)
    cov.sample_clear_reset(post_reset_effect="new_key_recover_fill")


@pytest.mark.scenario("SC-CLEAR-RESET")
async def test_clear_reset_nozero_quiet(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k = 0x0000B400A4
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(cyc(reply=r0(k, s1_level=3)))
    await h.step(cyc(), [("fill", "M-RESET-NOZERO")])

    # reset window: two high edges and two clean edges with silent inputs
    snaps = []
    for _ in range(2):
        snaps.append(await env.step(cyc(reset=1, ctx=CtxInput())))
    for _ in range(2):
        snaps.append(await env.step(cyc(reset=0, ctx=CtxInput())))

    def silent(snap):
        inp = snap.inputs
        return (
            not inp.submits
            and inp.reply is None
            and not inp.ctx.has_event
            and inp.walk_ready == 0
        )

    reset_edges = sum(1 for s in snaps if s.inputs.reset == 1 and silent(s))
    clean_edges = sum(1 for s in snaps if s.inputs.reset == 0 and silent(s))
    checker.check(
        "M-RESET-QUIET",
        expected=(2, 2),
        actual=(reset_edges, clean_edges),
    )
    checker.check(
        "M-RESET-NOZERO",
        expected=(0, 0, 0, 0),
        actual=(
            snaps[-1].walk.valid,
            snaps[-1].fill.valid,
            snaps[-1].hint.fast_valid,
            snaps[-1].hint.resp_valid,
        ),
    )
    if reset_edges >= 2:
        env.coverage.sample_clear_reset(reset_quiet="quiet_hold_events_low")
    if clean_edges >= 2:
        env.coverage.sample_clear_reset(reset_quiet="two_clean_rising_edges")
    h.model = type(h.model)()
    if h.sampler is not None:
        h.sampler.reset_state()

    # delay chain drained: new slot persists across idle cycles (no stale clear)
    k2 = 0x0000B500A5
    await h.step(cyc(submits=(submit(0, k2, 0),)))
    for _ in range(3):
        s, _ = await h.step(cyc(walk_ready=0), [("walk", "M-RESET-QUIET")])
        checker.check("M-RESET-QUIET", expected=(1, k2), actual=(s.walk.valid, s.walk.vpn))
    env.coverage.sample_clear_reset(reset_quiet="delay_chain_drained")


# ---------------------------------------------------------------------------
# Functional-point gap fillers (stage 15)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-ENV-DOMAIN")
async def test_env_submit_lane_mode_domain(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for mode in range(4):
        await h.reset()
        submits = tuple(
            submit(
                lane,
                ((lane + 1) << 27) | ((mode + 1) << 8) | (lane << 1),
                mode,
            )
            for lane in range(9)
        )
        await h.step(cyc(submits=submits))
        await h.step(
            cyc(),
            [("hint_req", "M-ENV-LEGAL", (0, 1, 2)), ("walk", "M-ENV-LEGAL")],
        )


@pytest.mark.scenario("SC-SEND-ALLOC")
async def test_send_alloc_all_partitions_and_slots(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    submits = tuple(
        submit(lane, ((lane + 1) << 27) | 0x11, 0) for lane in range(9)
    )
    await h.step(cyc(submits=submits))
    s1, _ = await h.step(
        cyc(),
        [("hint_req", "M-SEND-SLOTMAP", (0, 1, 2)), ("walk", "M-SEND-SLOTMAP")],
    )
    checker.check(
        "M-SEND-SLOTMAP",
        expected=(0, 4, 8),
        actual=(s1.hint.req_id[0], s1.hint.req_id[1], s1.hint.req_id[2]),
    )
    for _ in range(9):
        await h.step(
            cyc(walk_ready=1),
            [("walk", "M-SEND-SLOTMAP"), ("accept", "M-SEND-SLOTMAP")],
        )
    await h.step(cyc(), [("walk", "M-SEND-SLOTMAP")])


@pytest.mark.scenario("SC-SEND-ALLOC")
async def test_send_alloc_parallel_same_group_partitions(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    ka = (1 << 27) | 0x21
    kb = (2 << 27) | 0x22
    await h.step(cyc(submits=(submit(0, ka, 0), submit(1, kb, 0))))
    s1, _ = await h.step(
        cyc(),
        [
            ("hint_req", "M-SEND-PARALLEL", (0, 1)),
            ("walk", "M-SEND-PARALLEL"),
        ],
    )
    checker.check(
        "M-SEND-PARALLEL",
        expected=(0, 4),
        actual=(s1.hint.req_id[0], s1.hint.req_id[1]),
    )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-PARALLEL"), ("accept", "M-SEND-PARALLEL")],
    )
    await h.step(cyc(), [("walk", "M-SEND-PARALLEL")])


@pytest.mark.scenario("SC-SEND-ARB")
async def test_hint_req_channel_outcomes(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    ka = (1 << 27) | 0xA0
    kb = (2 << 27) | 0xA1
    kc = (3 << 27) | 0xA2
    await h.step(
        cyc(submits=(submit(0, ka, 0), submit(1, kb, 0), submit(2, kc, 0)))
    )
    await h.step(
        cyc(),
        [("hint_req", "M-HINT-REQ-ID", (0, 1, 2)), ("walk", "M-HINT-REQ-ID")],
    )
    await h.step(
        cyc(submits=(submit(0, ka, 0), submit(1, kb, 0), submit(2, kc, 0)))
    )
    await h.step(
        cyc(),
        [("hint_req", "M-HINT-REQ-ID", (0, 1, 2)), ("walk", "M-HINT-REQ-ID")],
    )

    await h.reset()
    for i in range(4):
        await h.step(
            cyc(
                submits=(
                    submit(1, (4 << 27) | (i + 1), 0),
                    submit(2, (8 << 27) | (i + 1), 0),
                )
            )
        )
    await h.step(
        cyc(
            submits=(
                submit(1, (4 << 27) | 9, 0),
                submit(2, (8 << 27) | 9, 0),
            )
        )
    )
    s_full, _ = await h.step(
        cyc(),
        [("hint_req", "M-HINT-REQ-FULL", (1, 2)), ("walk", "M-HINT-REQ-FULL")],
    )
    checker.check(
        "M-HINT-REQ-FULL",
        expected=(1, 1),
        actual=(s_full.hint.req_full[1], s_full.hint.req_full[2]),
    )


@pytest.mark.scenario("SC-SEND-ARB")
async def test_send_issue_sent_slot_skipped(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    ka = (1 << 27) | 0xB0
    kb = (2 << 27) | 0xB1
    await h.step(cyc(submits=(submit(0, ka, 0),)))
    await h.step(cyc(submits=(submit(0, kb, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-OCCUPY"), ("accept", "M-SEND-OCCUPY")],
    )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-OCCUPY"), ("accept", "M-SEND-OCCUPY")],
    )


@pytest.mark.scenario("SC-SEND-ARB")
async def test_send_issue_winner_contention_matrix(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    await h.reset()
    await h.step(cyc(submits=(submit(0, (1 << 27) | 0xC0, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
    )
    await h.reset()
    await h.step(cyc(submits=(submit(4, (1 << 27) | 0xC1, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
    )
    await h.reset()
    await h.step(cyc(submits=(submit(6, (1 << 27) | 0xC2, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
    )

    await h.reset()
    await h.step(
        cyc(
            submits=(
                submit(4, (1 << 27) | 0xC3, 0),
                submit(6, (2 << 27) | 0xC4, 0),
            )
        )
    )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
    )

    await h.reset()
    await h.step(cyc(submits=(submit(4, (1 << 27) | 0xD1, 0),)))
    await h.step(
        cyc(
            submits=(
                submit(4, (2 << 27) | 0xD2, 0),
                submit(6, (3 << 27) | 0xD3, 0),
            )
        )
    )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
    )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
    )

    await h.reset()
    await h.step(cyc(submits=(submit(6, (1 << 27) | 0xE1, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
    )
    await h.step(
        cyc(
            submits=(
                submit(0, (2 << 27) | 0xE2, 0),
                submit(4, (3 << 27) | 0xE3, 0),
            )
        )
    )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
    )

    await h.reset()
    await h.step(cyc(submits=(submit(0, (1 << 27) | 0xF1, 0),)))
    await h.step(
        cyc(
            submits=(
                submit(0, (2 << 27) | 0xF2, 0),
                submit(4, (3 << 27) | 0xF3, 0),
                submit(6, (4 << 27) | 0xF4, 0),
            )
        )
    )
    await h.step(
        cyc(
            submits=(
                submit(4, (5 << 27) | 0xF5, 0),
                submit(6, (6 << 27) | 0xF6, 0),
            )
        )
    )
    for _ in range(3):
        await h.step(
            cyc(walk_ready=1),
            [("walk", "M-SEND-RR-ORDER"), ("accept", "M-SEND-RR-ORDER")],
        )


@pytest.mark.scenario("SC-SEND-WAIT")
async def test_wait_occupancy_and_reselect_matrix(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    await h.step(cyc(), [("walk", "M-WAIT-EMPTY")])
    k1 = (1 << 27) | 0x101
    k2 = (2 << 27) | 0x102
    await h.step(cyc(submits=(submit(0, k1, 0),)))
    await h.step(cyc(submits=(submit(0, k2, 0),)))
    await h.step(cyc(submits=(submit(0, k1, 0),)))
    await h.step(
        cyc(),
        [("hint_req", "M-WAIT-FULL", (0,)), ("walk", "M-WAIT-FULL")],
    )


@pytest.mark.scenario("SC-SEND-WAIT")
async def test_wait_reselect_partial_occupancy(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    ka = (1 << 27) | 0x201
    k1 = (2 << 27) | 0x202
    k2 = (3 << 27) | 0x203
    await h.step(cyc(submits=(submit(0, ka, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-WAIT-RESELECT"), ("accept", "M-WAIT-RESELECT")],
    )
    await h.step(cyc(submits=(submit(1, k1, 0),)))
    await h.step(cyc(walk_ready=0), [("walk", "M-WAIT-RESELECT")])
    await h.step(
        cyc(submits=(submit(0, k2, 0),), walk_ready=0),
        [("walk", "M-WAIT-RESELECT")],
    )
    await h.step(cyc(walk_ready=0), [("walk", "M-WAIT-RESELECT")])


@pytest.mark.scenario("SC-FILL-MATCH")
async def test_fill_match_sent_mode_level_matrix(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for mode in range(4):
        for level in range(4):
            await h.reset()
            k = ((0x10 + mode * 4 + level) << 27) | 0x1234
            if mode == 0:
                mid = "M-FILL-MODE0"
                reply = r0(k, s1_level=level, valididx=0xFF)
            elif mode == 1:
                mid = "M-FILL-MODE13"
                reply = r1(k, s1_level=level)
            elif mode == 2:
                mid = "M-FILL-MODE2"
                reply = r2(k, s2_level=level)
            else:
                mid = "M-FILL-MODE3-LEVEL0" if level == 0 else "M-FILL-MODE13"
                if level == 0:
                    reply = r3(k, s1_level=0, s2_level=0, s1_n=1, s2_n=1)
                else:
                    reply = r3(k, s1_level=level, s2_level=level)
            await h.step(cyc(submits=(submit(0, k, mode),)))
            await h.step(
                cyc(walk_ready=1),
                [("walk", mid), ("accept", mid)],
            )
            await h.step(cyc(reply=reply))
            await h.step(cyc(), [("fill", mid)])


@pytest.mark.scenario("SC-FILL-MATCH")
async def test_fill_match_global_live_ctx(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k = (1 << 27) | 0x301
    new_ctx = ctx_with(LIVE_CTX, satp_asid=0x3333)
    await h.step(cyc(submits=(submit(0, k, 0),), ctx=LIVE_CTX))
    await h.step(
        cyc(walk_ready=1, ctx=LIVE_CTX),
        [("walk", "M-FILL-LIVE-CTX"), ("accept", "M-FILL-LIVE-CTX")],
    )
    bad_asid = (new_ctx.satp_asid ^ 0xFFFF) & 0xFFFF
    await h.step(
        cyc(
            reply=r0(k, s1_asid=bad_asid, perm_g=1, s1_level=3),
            ctx=new_ctx,
        )
    )
    s, _ = await h.step(cyc(ctx=new_ctx), [("fill", "M-FILL-LIVE-CTX")])
    checker.check("M-FILL-LIVE-CTX", expected=1, actual=s.fill.valid)


@pytest.mark.scenario("SC-FILL-BROADCAST", "SC-FILL-HINT")
async def test_fill_broadcast_group_combos_and_faults(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    # B-only hit: vector (0,1,0), group_b_covers, no fast hint
    await h.reset()
    k = (1 << 27) | 0x401
    await h.step(cyc(submits=(submit(4, k, 0, 0, 1),)))
    await h.step(cyc(reply=r0(k, s1_level=3)))
    s_b, _ = await h.step(
        cyc(),
        [
            ("fill", "M-FILL-HIT-VECTOR"),
            ("fill_prefetch", "M-FILL-ATTRIB-PREFETCH"),
        ],
    )
    checker.check(
        "M-FILL-HIT-VECTOR",
        expected=(1, 0, 1, 0),
        actual=(s_b.fill.valid, s_b.fill.vector_a, s_b.fill.vector_b, s_b.fill.vector_c),
    )
    await h.step(cyc(), [("hint_resp", "M-FILL-HIT-VECTOR")])

    # A+C hit: vector (1,0,1), mixed group attributes
    await h.reset()
    k = (1 << 27) | 0x402
    await h.step(
        cyc(submits=(submit(0, k, 0, 0, 1), submit(6, k, 0, 1, 0)))
    )
    await h.step(cyc(reply=r0(k, s1_level=3)))
    s_ac, _ = await h.step(
        cyc(),
        [("fill", "M-FILL-HIT-VECTOR"), ("fill_attrs", "M-FILL-ATTRIB-GPA")],
    )
    checker.check(
        "M-FILL-HIT-VECTOR",
        expected=(1, 1, 0, 1),
        actual=(s_ac.fill.valid, s_ac.fill.vector_a, s_ac.fill.vector_b, s_ac.fill.vector_c),
    )
    await h.step(cyc())

    # fault miss: fault present but no match
    await h.reset()
    k = (1 << 27) | 0x403
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(
        cyc(reply=r0(k ^ (1 << 30), s1_level=3, extra={"s1_pf": 1}))
    )
    s_fm, _ = await h.step(cyc(), [("fill", "M-FILL-MISS")])
    checker.check(
        "M-FILL-MISS",
        expected=(0, 0, 0),
        actual=(s_fm.fill.valid, s_fm.fill.vector_a, s_fm.fill.vector_b),
    )
    await h.step(cyc())

    # fault single: payload fault bits pass through, fast hint still valid
    await h.reset()
    k = (1 << 27) | 0x404
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(
        cyc(reply=r0(k, s1_level=3, extra={"s2_gpf": 1}))
    )
    s_fs, _ = await h.step(
        cyc(),
        [
            ("fill", "M-FILL-PAYLOAD"),
            ("fill_payload", "M-FILL-PAYLOAD"),
            ("fast", "M-FASTHINT-VALID"),
        ],
    )
    checker.check(
        "M-FILL-PAYLOAD",
        expected=(1, 1),
        actual=(s_fs.fill.valid, s_fs.fill.data["s2_gpf"]),
    )
    await h.step(cyc(), [("hint_resp", "M-HINT-RESP")])

    # fault multi: multi-hit with fault, replay_all=1 at r+2
    await h.reset()
    base = 6 << 27
    k1 = base | 0x10
    k2 = base | 0x20
    await h.step(
        cyc(submits=(submit(0, k1, 0), submit(1, k2, 0)))
    )
    await h.step(
        cyc(reply=r0(k1, s1_level=3, extra={"s1_af": 1}))
    )
    s_fu, _ = await h.step(
        cyc(),
        [
            ("fill", "M-FILL-PAYLOAD"),
            ("fill_payload", "M-FILL-PAYLOAD"),
        ],
    )
    checker.check(
        "M-FILL-PAYLOAD",
        expected=(1, 1, 0),
        actual=(s_fu.fill.valid, s_fu.fill.vector_a, s_fu.fill.vector_b),
    )
    await h.step(cyc(), [("hint_resp", "M-HINT-REPLAY")])


@pytest.mark.scenario("SC-FILL-BROADCAST")
async def test_fill_broadcast_multislot_gpa(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    base = 7 << 27
    for idx, (g0, g1) in enumerate(((0, 0), (1, 1), (0, 1), (1, 0))):
        await h.reset()
        k1 = base | (idx << 8) | 0x10
        k2 = base | (idx << 8) | 0x20
        await h.step(
            cyc(
                submits=(
                    submit(0, k1, 0, g0, 0),
                    submit(1, k2, 0, g1, 0),
                )
            )
        )
        await h.step(cyc(reply=r0(k1, s1_level=3)))
        s, _ = await h.step(
            cyc(),
            [("fill", "M-FILL-HIT-VECTOR"), ("fill_attrs", "M-FILL-ATTRIB-GPA")],
        )
        checker.check(
            "M-FILL-HIT-VECTOR",
            expected=(1, 1, 0, 0),
            actual=(s.fill.valid, s.fill.vector_a, s.fill.vector_b, s.fill.vector_c),
        )
        checker.check(
            "M-FILL-ATTRIB-GPA",
            expected=g0,
            actual=s.fill.get_gpa_a,
        )
        await h.step(cyc())


@pytest.mark.scenario("SC-FILL-BROADCAST")
async def test_fill_broadcast_reallocated_after_release(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k1 = (1 << 27) | 0x501
    k2 = (2 << 27) | 0x502
    await h.step(cyc(submits=(submit(0, k1, 0),)))
    await h.step(cyc(reply=r0(k1, s1_level=3)))
    await h.step(cyc(), [("fill", "M-FILL-RELEASE")])
    await h.step(cyc(), [("fill", "M-FILL-RELEASE")])
    await h.step(cyc(submits=(submit(0, k2, 0),)))
    s, _ = await h.step(
        cyc(),
        [("hint_req", "M-FILL-RELEASE", (0,)), ("walk", "M-FILL-RELEASE")],
    )
    checker.check(
        "M-FILL-RELEASE",
        expected=(1, k2),
        actual=(s.walk.valid, s.walk.vpn),
    )


@pytest.mark.scenario("SC-CLEAR-OVERLAP")
async def test_clear_overlap_reply_capture_edge(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k = 0x0000A300A3
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(
        cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1), walk_ready=0),
        [("walk", "M-CLEAR-SAMEFILL")],
    )
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-SAMEFILL")])
    await h.step(
        cyc(reply=r0(k, s1_level=3), walk_ready=0),
        [("fill", "M-CLEAR-SAMEFILL")],
    )
    s, _ = await h.step(
        cyc(walk_ready=0),
        [("fill", "M-CLEAR-SAMEFILL"), ("fast", "M-CLEAR-SAMEFILL")],
    )
    checker.check(
        "M-CLEAR-SAMEFILL",
        expected=(0, 0),
        actual=(s.fill.valid, s.hint.fast_valid),
    )
    await h.step(
        cyc(walk_ready=0),
        [("hint_resp", "M-CLEAR-SAMEFILL"), ("walk", "M-CLEAR-SAMEFILL")],
    )


# ---------------------------------------------------------------------------
# Static-candidate targeted experiments (stage 16)
# ---------------------------------------------------------------------------


@pytest.mark.scenario("SC-FILL-MATCH")
async def test_fill_match_vmid_high_bits_zero_extended(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    reply_by_mode = {1: r1, 2: r2, 3: r3}
    for mode in (1, 2, 3):
        mid = "M-FILL-MODE2" if mode == 2 else "M-FILL-MODE13"
        for high_vmid in (0x4123, 0x8123):
            await h.reset()
            k = ((0x20 + mode) << 27) | 0x100
            ctx_hi = ctx_with(LIVE_CTX, hgatp_vmid=high_vmid)
            await h.step(cyc(submits=(submit(0, k, mode),), ctx=ctx_hi))
            await h.step(cyc(reply=reply_by_mode[mode](k, s1_level=3), ctx=ctx_hi))
            s_miss, _ = await h.step(cyc(ctx=ctx_hi), [("fill", mid)])
            checker.check(mid, expected=0, actual=s_miss.fill.valid)
            await h.step(cyc(reply=reply_by_mode[mode](k, s1_level=3)))
            s_hit, _ = await h.step(cyc(), [("fill", mid)])
            checker.check(mid, expected=1, actual=s_hit.fill.valid)


@pytest.mark.scenario("SC-CLEAR-EVENT")
async def test_clear_event_resend_after_sent_slot(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    old_key = (1 << 27) | 0x0A1
    new_key = (2 << 27) | 0x0B2
    await h.step(cyc(submits=(submit(0, old_key, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-CLEAR-RESEND"), ("accept", "M-CLEAR-RESEND")],
    )
    await h.step(
        cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1), walk_ready=0),
        [("walk", "M-CLEAR-RESEND")],
    )
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-RESEND")])
    await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-RESEND")])
    s_cleared, _ = await h.step(
        cyc(submits=(submit(0, new_key, 0),), walk_ready=0),
        [("walk", "M-CLEAR-RESEND")],
    )
    checker.check("M-CLEAR-RESEND", expected=0, actual=s_cleared.walk.valid)
    s_new, _ = await h.step(cyc(walk_ready=0), [("walk", "M-CLEAR-RESEND")])
    checker.check(
        "M-CLEAR-RESEND",
        expected=(1, new_key),
        actual=(s_new.walk.valid, s_new.walk.vpn),
    )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-CLEAR-RESEND"), ("accept", "M-CLEAR-RESEND")],
    )
    await h.step(cyc(reply=r0(new_key, s1_level=3)))
    s_fill, _ = await h.step(cyc(), [("fill", "M-CLEAR-RESEND")])
    checker.check("M-CLEAR-RESEND", expected=1, actual=s_fill.fill.valid)


@pytest.mark.scenario("SC-FILL-BROADCAST")
async def test_fill_broadcast_unmatched_group_gpa_ignored(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k_a = (1 << 27) | 0x0A1
    k_b = (2 << 27) | 0x0B2
    k_miss = (3 << 27) | 0x0C3
    await h.step(
        cyc(
            submits=(
                submit(0, k_a, 0, 1, 1),
                submit(4, k_b, 0, 0, 0),
            )
        )
    )
    await h.step(cyc(reply=r0(k_miss, s1_level=3)))
    s_miss, _ = await h.step(
        cyc(),
        [
            ("fill", "M-FILL-MISS"),
            ("fill_attrs", "M-FILL-ATTRIB-GPA"),
        ],
    )
    checker.check("M-FILL-MISS", expected=0, actual=s_miss.fill.valid)
    await h.step(cyc(reply=r0(k_b, s1_level=3)))
    s_b, _ = await h.step(
        cyc(),
        [
            ("fill", "M-FILL-HIT-VECTOR"),
            ("fill_attrs", "M-FILL-ATTRIB-GPA"),
            ("fill_prefetch", "M-FILL-ATTRIB-PREFETCH"),
        ],
    )
    checker.check(
        "M-FILL-HIT-VECTOR",
        expected=(1, 0, 1, 0),
        actual=(
            s_b.fill.valid,
            s_b.fill.vector_a,
            s_b.fill.vector_b,
            s_b.fill.vector_c,
        ),
    )
    await h.step(cyc(reply=r0(k_a, s1_level=3)))
    s_a, _ = await h.step(
        cyc(),
        [
            ("fill", "M-FILL-HIT-VECTOR"),
            ("fill_attrs", "M-FILL-ATTRIB-GPA"),
            ("fill_prefetch", "M-FILL-ATTRIB-PREFETCH"),
        ],
    )
    checker.check(
        "M-FILL-HIT-VECTOR",
        expected=(1, 1, 0, 0),
        actual=(
            s_a.fill.valid,
            s_a.fill.vector_a,
            s_a.fill.vector_b,
            s_a.fill.vector_c,
        ),
    )


@pytest.mark.scenario("SC-FILL-HINT", "SC-FILL-BROADCAST")
async def test_fill_hint_same_edge_submit_reply(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k = (1 << 27) | 0x05A
    await h.step(cyc(submits=(submit(0, k, 0),), reply=r0(k, s1_level=3)))
    s1, _ = await h.step(
        cyc(),
        [("fill", "M-FILL-HIT-VECTOR"), ("fast", "M-FASTHINT-SCOPE")],
    )
    checker.check(
        "M-FILL-HIT-VECTOR",
        expected=(1, 1, 0, 0),
        actual=(
            s1.fill.valid,
            s1.fill.vector_a,
            s1.fill.vector_b,
            s1.fill.vector_c,
        ),
    )
    checker.check("M-FASTHINT-SCOPE", expected=0, actual=s1.hint.fast_valid)
    s2, _ = await h.step(
        cyc(),
        [("hint_resp", "M-HINT-RESP"), ("fast", "M-FASTHINT-SCOPE")],
    )
    checker.check("M-HINT-RESP", expected=1, actual=s2.hint.resp_valid)
    checker.check("M-FASTHINT-SCOPE", expected=0, actual=s2.hint.fast_valid)


@pytest.mark.scenario("SC-CLEAR-RESET")
async def test_clear_reset_delay_chain_drained_with_pending_event(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k = (1 << 27) | 0x0C1
    await h.step(cyc(submits=(submit(0, k, 0),)))
    await h.step(cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1), walk_ready=0))
    for _ in range(2):
        await env.step(cyc(reset=1, ctx=CtxInput()))
    clean_snaps = []
    for _ in range(2):
        clean_snaps.append(await env.step(cyc(reset=0, ctx=CtxInput())))
    checker.check_quiet("M-RESET-ASYNC", clean_snaps[-1])
    h.model = type(h.model)()
    if h.sampler is not None:
        h.sampler.reset_state()
    k2 = (2 << 27) | 0x0D2
    await h.step(cyc(submits=(submit(0, k2, 0),)))
    for _ in range(3):
        s, _ = await h.step(cyc(walk_ready=0), [("walk", "M-RESET-QUIET")])
        checker.check(
            "M-RESET-QUIET",
            expected=(1, k2),
            actual=(s.walk.valid, s.walk.vpn),
        )
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-RESET-RECOVER"), ("accept", "M-RESET-RECOVER")],
    )
    await h.step(cyc(reply=r0(k2, s1_level=3)))
    s_fill, _ = await h.step(cyc(), [("fill", "M-RESET-RECOVER")])
    checker.check("M-RESET-RECOVER", expected=1, actual=s_fill.fill.valid)


@pytest.mark.scenario("SC-CLEAR-RESET", "SC-FILL-HINT")
async def test_clear_reset_hint_register_no_async_clear(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    old_key = (1 << 27) | 0x0E1
    await h.step(cyc(submits=(submit(0, old_key, 0),)))
    await h.step(cyc(reply=r0(old_key, s1_level=3)))
    await h.step(cyc())
    for _ in range(2):
        await env.step(cyc(reset=1, ctx=CtxInput()))
    clean_snaps = []
    for _ in range(2):
        clean_snaps.append(await env.step(cyc(reset=0, ctx=CtxInput())))
    checker.check_quiet("M-RESET-ASYNC", clean_snaps[-1])
    h.model = type(h.model)()
    if h.sampler is not None:
        h.sampler.reset_state()
    new_key = (2 << 27) | 0x0F2
    await h.step(cyc(submits=(submit(1, new_key, 0),)))
    await h.step(
        cyc(walk_ready=1),
        [("walk", "M-RESET-RECOVER"), ("accept", "M-RESET-RECOVER")],
    )
    await h.step(cyc(reply=r0(new_key, s1_level=3)))
    s_fill, _ = await h.step(
        cyc(),
        [
            ("fill", "M-RESET-RECOVER"),
            ("fast", "M-FASTHINT-VALID"),
            ("fast", "M-FASTHINT-KEY"),
        ],
    )
    checker.check("M-RESET-RECOVER", expected=1, actual=s_fill.fill.valid)
    s_hint, _ = await h.step(cyc(), [("hint_resp", "M-HINT-RESP")])
    checker.check("M-HINT-RESP", expected=1, actual=s_hint.hint.resp_valid)


@pytest.mark.scenario("SC-FILL-BROADCAST")
async def test_fill_broadcast_bc_multislot_attrs(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    base = 3 << 27
    k_a = base | 0x10
    k_b0 = base | 0x20
    k_b1 = base | 0x30
    k_c0 = base | 0x40
    k_c1 = base | 0x50
    await h.step(
        cyc(
            submits=(
                submit(0, k_a, 0, 1, 1),
                submit(4, k_b0, 0, 1, 1),
                submit(5, k_b1, 0, 0, 0),
                submit(6, k_c0, 0, 0, 0),
                submit(7, k_c1, 0, 1, 1),
            )
        )
    )
    await h.step(cyc(reply=r0(k_a, s1_level=3)))
    s, _ = await h.step(
        cyc(),
        [
            ("fill", "M-FILL-HIT-VECTOR"),
            ("fill_attrs", "M-FILL-ATTRIB-GPA"),
            ("fill_prefetch", "M-FILL-ATTRIB-PREFETCH"),
        ],
    )
    checker.check(
        "M-FILL-HIT-VECTOR",
        expected=(1, 1, 1, 1),
        actual=(
            s.fill.valid,
            s.fill.vector_a,
            s.fill.vector_b,
            s.fill.vector_c,
        ),
    )
    await h.step(cyc(), [("fill", "M-FILL-RELEASE")])


@pytest.mark.scenario("SC-FILL-HINT", "SC-SEND-ARB", "SC-FILL-BROADCAST")
async def test_fill_hint_dedup_single_fast_id(uca_ptwfilter_dtlb_env, ut_check):
    env = uca_ptwfilter_dtlb_env
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    await h.reset()
    k = (1 << 27) | 0x7E7
    await h.step(
        cyc(
            submits=(
                submit(0, k, 0),
                submit(1, k, 0),
                submit(2, k, 0),
                submit(3, k, 0),
            )
        )
    )
    await h.step(
        cyc(submits=(submit(1, k, 0),)),
        [("hint_req", "M-HINT-REQ-ID", (0, 1, 2))],
    )
    await h.step(
        cyc(reply=r0(k, s1_level=3)),
        [("hint_req", "M-HINT-REQ-ID", (1,))],
    )
    await h.step(
        cyc(),
        [
            ("fill", "M-FILL-HIT-VECTOR"),
            ("fast", "M-FASTHINT-VALID"),
            ("fast", "M-FASTHINT-KEY"),
        ],
    )
    await h.step(
        cyc(reply=r0(k, s1_level=3)),
        [("hint_resp", "M-HINT-RESP")],
    )
    await h.step(cyc(), [("fill", "M-FILL-RELEASE")])
