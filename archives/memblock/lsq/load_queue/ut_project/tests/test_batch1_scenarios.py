"""Implemented batch-1 LoadQueue scenarios (CR reset, RAR, RAW, RAR hit)."""

from __future__ import annotations

import pytest

from ut_project.env.scenario_support import (
    RarLedger,
    check_cr_new_completion,
    choose_paddrs,
    collect_lq_beats,
    decode,
    enq_req,
    expected_mdp_train,
    expected_rollback,
    ldin_commit,
    raw_observe_no_pulse,
    raw_query,
    raw_valid_fields,
    raw_wait_pulse,
    rar_cycle,
    rar_observe_no_extra,
    rar_req,
    rar_release_step,
    sq_state,
    store_addr,
    wait_lq_ptr,
)


@pytest.mark.scenario("S-CR-RESET-IDLE")
@pytest.mark.asyncio
async def test_s_cr_reset_idle(env, ut_check):
    """S-CR-RESET-IDLE: parameterized reset pulse/release then fresh completion.

    Legal stimulus: hold active-high reset for 3 cycles and settle for 2 cycles
    while idle, then accept one fresh enq on io_enq_req_0 (lqIdx=0, robIdx=5,
    numLsElem=1) and drive the matching io_ldin_0 commit (updateAddrValid=1,
    need_rep=0). Independent oracle: a fresh input ledger predicts exactly one
    contiguous completion beat (io_lqDeq_bits=1, io_lqDeq_valid=1) and
    io_lqDeqPtr=1 after the commit, with no extra completion in the 10-cycle
    bounded window. Completion settles at the single observed beat; the exact
    reset internal state remains a gap (OBS-RESET-STATE).
    """
    await env.reset(hold_cycles=3, settle_cycles=2)
    idle = decode(env, env.last_snapshot, "lqDeq")
    assert idle == {"bits": 0, "valid": 0}, f"unexpected lqDeq after reset: {idle}"
    ptr = decode(env, env.last_snapshot, "lqDeqPtr")
    assert ptr == {"flag": 0, "value": 0}, f"unexpected lqDeqPtr after reset: {ptr}"
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=5)})
    await env.step({"ldin_0": ldin_commit(env, 0)})
    await check_cr_new_completion(env, ut_check, "M-CR-RESET-IDLE-NEW", cycles=10)
    env.sample_coverage("clock_reset", {"reset_scenario": "idle_new"})


@pytest.mark.scenario("S-CR-RESET-INFLIGHT")
@pytest.mark.asyncio
async def test_s_cr_reset_inflight(env, ut_check):
    """S-CR-RESET-INFLIGHT: in-flight reset then fresh identity completion.

    Legal stimulus: two prior states with different reset pulse lengths/release
    phases (an accepted-uncommitted enq with hold 3; an advancing completion
    prefix plus an uncommitted enq with hold 1), followed after release by a
    fresh identity enq/commit pair. Independent oracle: each fresh identity
    completes exactly once (lqDeq valid=1 bits=1 and lqDeqPtr=1) within the
    bounded 10-cycle window, and no old/unexpected completion pulse appears
    after reset release. In-flight final-state cancellation/keep and async
    reset remain gaps and are not claimed as PASS.
    """
    await env.reset(hold_cycles=2, settle_cycles=1)
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=1)})
    for _ in range(2):
        snap = await env.step({})
        assert decode(env, snap, "lqDeq")["valid"] == 0
    await env.reset(hold_cycles=3, settle_cycles=1)
    assert decode(env, env.last_snapshot, "lqDeq")["valid"] == 0
    assert decode(env, env.last_snapshot, "lqDeqPtr") == {"flag": 0, "value": 0}
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=11)})
    await env.step({"ldin_0": ldin_commit(env, 0)})
    await check_cr_new_completion(env, ut_check, "M-CR-RESET-INFLIGHT-NEW", cycles=10)
    env.sample_coverage("clock_reset", {"reset_scenario": "inflight_new"})

    await env.reset(hold_cycles=2, settle_cycles=1)
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=2)})
    await env.step({"ldin_0": ldin_commit(env, 0)})
    beats, _ = await collect_lq_beats(env, cycles=8)
    assert len(beats) == 1, f"pre-reset completion beats={len(beats)}"
    assert decode(env, beats[0], "lqDeqPtr") == {"flag": 0, "value": 1}
    await env.step(
        {"enq_req_0": enq_req(env, 0, bits_lqIdx_value=1, bits_robIdx_value=3)}
    )
    await env.step({})
    await env.reset(hold_cycles=1, settle_cycles=2)
    assert decode(env, env.last_snapshot, "lqDeq")["valid"] == 0
    assert decode(env, env.last_snapshot, "lqDeqPtr") == {"flag": 0, "value": 0}
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=12)})
    await env.step({"ldin_0": ldin_commit(env, 0)})
    await check_cr_new_completion(env, ut_check, "M-CR-RESET-INFLIGHT-NEW", cycles=10)
    env.sample_coverage("clock_reset", {"reset_scenario": "inflight_new"})


@pytest.mark.scenario("S-RAR-MULTIQUERY")
@pytest.mark.asyncio
async def test_s_rar_multiquery(env, ut_check):
    """S-RAR-MULTIQUERY: same-cycle three-lane RAR query isolation.

    Legal stimulus: allocate one RAR record (lqIdx=1 > ldWbPtr=0, robIdx=10,
    paddr A) and release it via io_release_valid; then drive lane 0 (paddr A,
    older query robIdx=5), lane 1 (distinct paddr B, robIdx=5), and lane 2
    (paddr A, non-qualifying robIdx=20) in the same cycle with lqIdx=0. The
    independent ledger predicts ready=1 and nuke={lane0:1, lane1:0, lane2:0};
    full response views are compared on the single response edge and no extra
    response appears in the bounded window.
    """
    await env.reset()
    ledger = RarLedger()
    A, B = choose_paddrs(2)
    alloc = rar_req(
        env, 0, req_bits_lqIdx_value=1, req_bits_robIdx_value=10, req_bits_paddr=A
    )
    _, _, alloc_exp = await rar_cycle(env, ledger, {0: alloc})
    assert alloc_exp[0]["observed_ready"] == 1
    await rar_release_step(env, ledger, A)
    q0 = rar_req(env, 0, req_bits_robIdx_value=5, req_bits_paddr=A)
    q1 = rar_req(env, 1, req_bits_robIdx_value=5, req_bits_paddr=B)
    q2 = rar_req(env, 2, req_bits_robIdx_value=20, req_bits_paddr=A)
    _req_snap, resp_snap, exp = await rar_cycle(
        env,
        ledger,
        {0: q0, 1: q1, 2: q2},
        coverage_classes={0: "hit_nuke", 1: "miss_nonnuke", 2: "miss_nonnuke"},
    )
    expected_nukes = {0: 1, 1: 0, 2: 0}
    for lane in (0, 1, 2):
        assert exp[lane]["observed_ready"] == 1, f"lane {lane} not accepted"
        assert exp[lane]["resp_bits_nuke"] == expected_nukes[lane]
        env.check_output_view(
            ut_check,
            "M-RAR-3WAY-ISOLATION",
            f"rarNukeQuery_resp_{lane}",
            {
                "req_ready": 1,
                "resp_valid": 1,
                "resp_bits_nuke": expected_nukes[lane],
            },
            resp_snap,
        )
    await rar_observe_no_extra(env, [0, 1, 2], cycles=3)


@pytest.mark.scenario("S-RAR-RECORD-QUERY-HIT")
@pytest.mark.asyncio
async def test_rar_query_hit_nuke(env, ut_check):
    """S-RAR-RECORD-QUERY-HIT: released record queried by older identity hits.

    Legal stimulus: allocate record A at lqIdx=1 (robIdx=10, paddr A), assert
    io_release_valid with paddr A and settle, then query lane 0 with same paddr
    A and older query identity robIdx=5 (lqIdx=0, no reallocation). Independent
    ledger predicts ready=1, one response with valid=1 and nuke=1; full
    response view is compared under M-RAR-HIT-NUKE with no extra response.
    """
    await env.reset()
    env.check_widths(strict=True)
    ledger = RarLedger()
    A, _B = choose_paddrs(2)
    alloc = rar_req(
        env, 0,
        req_bits_lqIdx_value=1,
        req_bits_robIdx_value=10,
        req_bits_paddr=A,
        req_bits_dataValid=0,
    )
    _, _, alloc_exp = await rar_cycle(env, ledger, {0: alloc})
    assert alloc_exp[0]["observed_ready"] == 1
    await rar_release_step(env, ledger, A)
    q = rar_req(env, 0, req_bits_robIdx_value=5, req_bits_paddr=A)
    _req_snap, resp_snap, exp = await rar_cycle(
        env, ledger, {0: q}, coverage_classes={0: "hit_nuke"}
    )
    assert exp[0]["observed_ready"] == 1
    assert exp[0]["resp_bits_nuke"] == 1
    env.check_output_view(
        ut_check, "M-RAR-HIT-NUKE", "rarNukeQuery_resp_0",
        {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 1}, resp_snap,
    )
    await rar_observe_no_extra(env, [0], cycles=2)
    await env.finish(timeout_cycles=2, observe_cycles=2)


@pytest.mark.scenario("S-RAR-RELEASE-RECLAIM")
@pytest.mark.asyncio
async def test_s_rar_release_reclaim(env, ut_check):
    """S-RAR-RELEASE-RECLAIM: release plus ldWbPtr flush and record isolation.

    Legal stimulus: allocate records A(lqIdx=1), B(lqIdx=2), C(lqIdx=3) with
    robIdx=30; assert io_release_valid for A and B while C stays unreleased;
    advance io_lqDeqPtr (ldWbPtr) to 1 with a legal VLQ enq+ldin commit for
    lqIdx=0, which flushes the released record at lqIdx=1. Then query lanes
    0/1/2 with paddr A/B/C and older robIdx=5 in one cycle. Independent
    ledger predicts released/flushed A gives nuke=0, kept released B gives
    nuke=1, and unreleased C gives nuke=0; full response views are compared
    on the response beat with no extra response in W-BOUND.
    """
    await env.reset()
    ledger = RarLedger()
    A, B, C = choose_paddrs(3)
    for idx, addr in ((1, A), (2, B), (3, C)):
        p = rar_req(
            env, 0,
            req_bits_lqIdx_value=idx,
            req_bits_robIdx_value=30,
            req_bits_paddr=addr,
        )
        _, _, exp = await rar_cycle(env, ledger, {0: p})
        assert exp[0]["observed_ready"] == 1
    await rar_release_step(env, ledger, A)
    await rar_release_step(env, ledger, B)
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=7)})
    await env.step({"ldin_0": ldin_commit(env, 0)})
    await wait_lq_ptr(env, 0, 1, max_cycles=12)
    await env.step({})
    await env.step({})
    ledger.advance_wb(0, 1)
    q0 = rar_req(env, 0, req_bits_robIdx_value=5, req_bits_paddr=A)
    q1 = rar_req(env, 1, req_bits_robIdx_value=5, req_bits_paddr=B)
    q2 = rar_req(env, 2, req_bits_robIdx_value=5, req_bits_paddr=C)
    _req_snap, resp_snap, exp = await rar_cycle(
        env,
        ledger,
        {0: q0, 1: q1, 2: q2},
        coverage_classes={
            0: "released_nohit",
            1: "keep_unreleased",
            2: "miss_nonnuke",
        },
    )
    for lane in (0, 1, 2):
        assert exp[lane]["observed_ready"] == 1
    nukes = {
        0: exp[0]["resp_bits_nuke"],
        1: exp[1]["resp_bits_nuke"],
        2: exp[2]["resp_bits_nuke"],
    }
    assert nukes == {0: 0, 1: 1, 2: 0}, f"independent model nukes={nukes}"
    env.check_output_view(
        ut_check, "M-RAR-RELEASED-NOHIT", "rarNukeQuery_resp_0",
        {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 0}, resp_snap,
    )
    env.check_output_view(
        ut_check, "M-RAR-KEEP-UNRELEASED", "rarNukeQuery_resp_2",
        {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 0}, resp_snap,
    )
    env.check_output_view(
        ut_check, "M-RAR-KEEP-UNRELEASED", "rarNukeQuery_resp_1",
        {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 1}, resp_snap,
    )
    await rar_observe_no_extra(env, [0, 1, 2], cycles=3)


@pytest.mark.scenario("S-RAR-WRAP96")
@pytest.mark.asyncio
async def test_s_rar_wrap96(env, ut_check):
    """S-RAR-WRAP96: directed 96-entry RAR wrap and no stale hit.

    Legal stimulus: fill all 96 RAR entries with lqIdx=1..96 (A released at
    lqIdx=1, B released at lqIdx=96, rest unreleased), flush A by advancing
    ldWbPtr to 1 with a legal VLQ commit, then allocate lqIdx=97 to reuse the
    freed slot across the slot/flag wrap boundary. Query old A and active B
    with older robIdx=5 in one cycle. Independent ledger predicts A is gone
    (nuke=0) while B remains active and hits (nuke=1); both full response views
    are checked on the response beat with no extra output in W-BOUND. The
    exact slot/flag mapping remains an explicit gap.
    """
    await env.reset()
    ledger = RarLedger()
    A, B, C = choose_paddrs(3)
    for idx in range(1, 97):
        if idx == 1:
            paddr, rel, dv = A, A, 1
        elif idx == 96:
            paddr, rel, dv = B, B, 1
        else:
            paddr, rel, dv = 0x200000 + idx * 0x80, None, 0
        p = rar_req(
            env, 0,
            req_bits_lqIdx_value=idx,
            req_bits_robIdx_value=30,
            req_bits_paddr=paddr,
            req_bits_dataValid=dv,
        )
        _, _, exp = await rar_cycle(env, ledger, {0: p}, release_paddr=rel)
        assert exp[0]["observed_ready"] == 1, f"RAR allocation {idx} not accepted"
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=7)})
    await env.step({"ldin_0": ldin_commit(env, 0)})
    await wait_lq_ptr(env, 0, 1, max_cycles=12)
    await env.step({})
    await env.step({})
    ledger.advance_wb(0, 1)
    p_c = rar_req(
        env, 0,
        req_bits_lqIdx_value=97,
        req_bits_robIdx_value=30,
        req_bits_paddr=C,
    )
    _, _, exp_c = await rar_cycle(env, ledger, {0: p_c})
    assert exp_c[0]["observed_ready"] == 1, "post-wrap allocation 97 not accepted"
    qA = rar_req(env, 0, req_bits_robIdx_value=5, req_bits_paddr=A)
    qB = rar_req(env, 1, req_bits_robIdx_value=5, req_bits_paddr=B)
    _req_snap, resp_snap, exp = await rar_cycle(
        env,
        ledger,
        {0: qA, 1: qB},
        coverage_classes={0: "released_nohit", 1: "keep_unreleased"},
        wrap_state="wrap_boundary",
    )
    assert exp[0]["observed_ready"] == 1 and exp[1]["observed_ready"] == 1
    assert exp[0]["resp_bits_nuke"] == 0, f"stale A model mismatch: {exp[0]}"
    assert exp[1]["resp_bits_nuke"] == 1, f"active B model mismatch: {exp[1]}"
    env.check_output_view(
        ut_check, "M-RAR-WRAP-NO-STALE", "rarNukeQuery_resp_0",
        {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 0}, resp_snap,
    )
    env.check_output_view(
        ut_check, "M-RAR-WRAP-NO-STALE", "rarNukeQuery_resp_1",
        {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 1}, resp_snap,
    )
    await rar_observe_no_extra(env, [0, 1], cycles=3)


@pytest.mark.scenario("S-RAW-CONFLICT-ROLLBACK")
@pytest.mark.asyncio
async def test_s_raw_conflict_rollback(env, ut_check):
    """S-RAW-CONFLICT-ROLLBACK: matching store conflict emits rollback/mdpTrain.

    Legal stimulus: query lane 0 with sqIdx=1 > stAddrReadySqPtr=0 (allocates a
    RAW load record with robIdx=10, paddr P, mask 0x0F, dataValid=1, unique
    ftq fields), then drive storeAddrIn_0 valid with overlapping paddr/mask,
    store robIdx=5 (qualified age), tlbMiss=0 and unique store ftq fields.
    Independent address/mask/age model predicts the delayed rollback_0 and
    mdpTrain pulses with query identity + delayed store ftq fields; both full
    views are compared on the first valid beat and no duplicate pulse appears
    in the bounded follow-up window.
    """
    await env.reset()
    await env.step({})
    await env.step({})
    P = 0x100000
    record = {
        "ftq_flag": 0,
        "ftq_value": 17,
        "ftq_offset": 9,
        "isRVC": 1,
        "rob_flag": 0,
        "rob_value": 10,
        "rob_isFormer": 0,
    }
    q = raw_query(
        env, 0,
        req_bits_robIdx_value=record["rob_value"],
        req_bits_paddr=P,
        req_bits_sqIdx_value=1,
        req_bits_dataValid=1,
        req_bits_mask=0x000F,
        req_bits_isRVC=record["isRVC"],
        req_bits_ftqPtr_flag=record["ftq_flag"],
        req_bits_ftqPtr_value=record["ftq_value"],
        req_bits_ftqOffset=record["ftq_offset"],
    )
    snap_req = await env.step({"rawNukeQuery_req_0": q})
    ready = decode(env, snap_req, "rawNukeQuery_resp_0")["req_ready"]
    assert ready == 1, f"RAW query not accepted: req_ready={ready}"
    st = store_addr(
        env, 0,
        bits_paddr=P,
        bits_mask=0x0003,
        bits_tlbMiss=0,
        bits_wlineflag=0,
        bits_uop_robIdx_value=5,
        bits_uop_ftqPtr_flag=0,
        bits_uop_ftqPtr_value=23,
        bits_uop_ftqOffset=12,
        bits_uop_isRVC=0,
    )
    await env.step({"storeAddrIn_0": st})
    snap, found = await raw_wait_pulse(env, view="nuke_rollback_0", max_cycles=12)
    exp_rb = expected_rollback(record, st)
    exp_md = expected_mdp_train(record, st)
    if not found:
        errors = []
        for mid, view, expected in (
            ("M-RAW-CONFLICT-ROLLBACK", "nuke_rollback_0", exp_rb),
            ("M-RAW-CONFLICT-MDPTRAIN", "mdpTrain", exp_md),
        ):
            try:
                env.check_output_view(ut_check, mid, view, expected, snap)
            except Exception as exc:
                errors.append(exc)
        raise errors[0]
    env.check_output_view(
        ut_check, "M-RAW-CONFLICT-ROLLBACK", "nuke_rollback_0", exp_rb, snap
    )
    env.check_output_view(
        ut_check, "M-RAW-CONFLICT-MDPTRAIN", "mdpTrain", exp_md, snap
    )
    _pulse = raw_valid_fields(env, snap)
    env.sample_coverage(
        "raw_query",
        {
            "query_decision": "conflict",
            "rollback_observed": _pulse["rollback_0_valid"]
            + _pulse["rollback_1_valid"],
            "mdptrain_observed": _pulse["mdpTrain_valid"],
            "query_lane": 0,
        },
    )
    await raw_observe_no_pulse(env, cycles=5)


@pytest.mark.scenario("S-RAW-NONCONFLICT")
@pytest.mark.asyncio
async def test_s_raw_nonconflict(env, ut_check):
    """S-RAW-NONCONFLICT: legal control queries produce no false rollback.

    Legal stimulus: four controls with legal storeAddrIn_0/sq prior state:
    (A) different paddr line; (B) same paddr with disjoint byte mask;
    (C) same paddr/mask but non-qualifying age (store robIdx=20);
    (D) unrelated sqIdx (sqIdx=4 <= stAddrReadySqPtr=5, no record allocated).
    Independent address/mask/age/SQ-ready model predicts no rollback_0/1 or
    mdpTrain valid in each bounded window; the meaningful valid fields are
    compared under M-RAW-NOCONFLICT-NOROLLBACK and every observed window beat
    is asserted pulse-free.
    """
    await env.reset()
    await env.step({})
    await env.step({})
    pads = [0x300000 + i * 0x1000 for i in range(5)]
    A, B, C, D, E = pads
    zeros = {
        "rollback_0_valid": 0,
        "rollback_1_valid": 0,
        "mdpTrain_valid": 0,
    }
    bad_snapshot = None
    last = None

    async def run_control(query, st, sq_override=None):
        nonlocal bad_snapshot, last
        updates = {"rawNukeQuery_req_0": query}
        if sq_override is not None:
            updates["sq"] = sq_override
        snap_req = await env.step(updates)
        ready = decode(env, snap_req, "rawNukeQuery_resp_0")["req_ready"]
        assert ready == 1, f"control query not accepted: req_ready={ready}"
        await env.step({"storeAddrIn_0": st})
        for _ in range(6):
            snap = await env.step({})
            last = snap
            fields = raw_valid_fields(env, snap)
            if fields != zeros and bad_snapshot is None:
                bad_snapshot = snap

    await run_control(
        raw_query(env, 0, req_bits_robIdx_value=10, req_bits_paddr=A,
                  req_bits_sqIdx_value=1, req_bits_mask=0x000F),
        store_addr(env, 0, bits_paddr=B, bits_mask=0x000F,
                   bits_uop_robIdx_value=5),
    )
    await run_control(
        raw_query(env, 0, req_bits_robIdx_value=10, req_bits_paddr=C,
                  req_bits_sqIdx_value=2, req_bits_mask=0x000F),
        store_addr(env, 0, bits_paddr=C, bits_mask=0x00F0,
                   bits_uop_robIdx_value=5),
    )
    await run_control(
        raw_query(env, 0, req_bits_robIdx_value=10, req_bits_paddr=D,
                  req_bits_sqIdx_value=3, req_bits_mask=0x000F),
        store_addr(env, 0, bits_paddr=D, bits_mask=0x000F,
                   bits_uop_robIdx_value=20),
    )
    await run_control(
        raw_query(env, 0, req_bits_robIdx_value=10, req_bits_paddr=E,
                  req_bits_sqIdx_value=4, req_bits_mask=0x000F),
        store_addr(env, 0, bits_paddr=E, bits_mask=0x000F,
                   bits_uop_robIdx_value=5),
        sq_override=sq_state(env, st_ptr_value=5),
    )
    target = bad_snapshot if bad_snapshot is not None else last
    env.checker.check_value(
        ut_check,
        "M-RAW-NOCONFLICT-NOROLLBACK",
        expected=zeros,
        actual=raw_valid_fields(env, target),
    )
    assert bad_snapshot is None, (
        f"unexpected rollback/mdpTrain pulse in control window: "
        f"{raw_valid_fields(env, bad_snapshot)}"
    )
    _quiet = raw_valid_fields(env, target)
    env.sample_coverage(
        "raw_query",
        {
            "query_decision": "no_conflict",
            "rollback_observed": _quiet["rollback_0_valid"]
            + _quiet["rollback_1_valid"],
            "mdptrain_observed": _quiet["mdpTrain_valid"],
            "query_lane": 0,
        },
    )


@pytest.mark.scenario("S-RAW-UNREADY")
@pytest.mark.asyncio
async def test_s_raw_unready(env, ut_check):
    """S-RAW-UNREADY: unready target store address causes no false report.

    Legal stimulus: with io_sq_stAddrReadySqPtr_value=2, send related query
    sqIdx=5 and unrelated query sqIdx=6 on lanes 0/1 (both > ptr, so they
    allocate waiting RAW records), and supply only an unrelated legal
    storeAddrIn_0 with a different paddr line because the target store address
    is not ready yet. Independent SQ-ready model predicts no rollback/mdpTrain
    pulse; meaningful valid fields are compared under M-RAW-UNREADY-NOFALSE
    and every beat in the bounded window is asserted pulse-free.
    """
    await env.reset()
    await env.step({})
    await env.step({})
    U, V, W, X = 0x500000, 0x501000, 0x502000, 0x503000
    q0 = raw_query(
        env, 0,
        req_bits_sqIdx_value=5,
        req_bits_paddr=U,
        req_bits_mask=0x000F,
        req_bits_robIdx_value=10,
        req_bits_dataValid=1,
    )
    q1 = raw_query(
        env, 1,
        req_bits_sqIdx_value=6,
        req_bits_paddr=V,
        req_bits_mask=0x0003,
        req_bits_robIdx_value=10,
        req_bits_dataValid=1,
    )
    q2 = raw_query(
        env, 2,
        req_bits_sqIdx_value=7,
        req_bits_paddr=X,
        req_bits_mask=0x0001,
        req_bits_robIdx_value=10,
        req_bits_dataValid=1,
    )
    snap_req = await env.step(
        {
            "rawNukeQuery_req_0": q0,
            "rawNukeQuery_req_1": q1,
            "rawNukeQuery_req_2": q2,
            "sq": sq_state(env, st_ptr_value=2),
        }
    )
    assert decode(env, snap_req, "rawNukeQuery_resp_0")["req_ready"] == 1
    assert decode(env, snap_req, "rawNukeQuery_resp_1")["req_ready"] == 1
    assert decode(env, snap_req, "rawNukeQuery_resp_2")["req_ready"] == 1
    st = store_addr(
        env, 0,
        bits_paddr=W,
        bits_mask=0x000F,
        bits_uop_robIdx_value=5,
        bits_tlbMiss=0,
    )
    await env.step({"storeAddrIn_0": st})
    zeros = {
        "rollback_0_valid": 0,
        "rollback_1_valid": 0,
        "mdpTrain_valid": 0,
    }
    bad_snapshot = None
    last = None
    for _ in range(8):
        snap = await env.step({})
        last = snap
        fields = raw_valid_fields(env, snap)
        if fields != zeros and bad_snapshot is None:
            bad_snapshot = snap
    target = bad_snapshot if bad_snapshot is not None else last
    env.checker.check_value(
        ut_check,
        "M-RAW-UNREADY-NOFALSE",
        expected=zeros,
        actual=raw_valid_fields(env, target),
    )
    assert bad_snapshot is None, (
        f"unready address caused false report: {raw_valid_fields(env, bad_snapshot)}"
    )
    _quiet = raw_valid_fields(env, target)
    for lane in (0, 1, 2):
        env.sample_coverage(
            "raw_query",
            {
                "query_decision": "unready",
                "rollback_observed": _quiet["rollback_0_valid"]
                + _quiet["rollback_1_valid"],
                "mdptrain_observed": _quiet["mdpTrain_valid"],
                "query_lane": lane,
            },
        )


@pytest.mark.scenario("S-RAW-WRAP56")
@pytest.mark.asyncio
async def test_s_raw_wrap56(env, ut_check):
    """S-RAW-WRAP56: directed 56-entry RAW wrap identity and stale check.

    Legal stimulus: allocate 56 RAW records with distinct sqIdx=1..56, advance
    io_sq_stAddrReadySqPtr_value to 2 to flush the two oldest slots while
    preserving record sqIdx=10, then allocate sqIdx=57..58 to cross the free
    list wrap boundary. Drive storeAddrIn_0 matching the preserved sqIdx=10
    record and expect a consistent rollback identity; afterwards drive a store
    matching the flushed sqIdx=1 record and expect no stale rollback/pulse.
    The positive rollback/mdpTrain full views and the no-stale valid fields
    are compared under M-RAW-WRAP-CONSISTENT; exact wrap mapping is a gap.
    """
    await env.reset()
    await env.step({})
    await env.step({})
    base = 0x600000
    for idx in range(1, 57):
        p = raw_query(
            env, 0,
            req_bits_sqIdx_value=idx,
            req_bits_robIdx_value=10,
            req_bits_paddr=base + idx * 0x80,
            req_bits_mask=0x000F,
            req_bits_dataValid=1,
            req_bits_ftqPtr_flag=0,
            req_bits_ftqPtr_value=idx % 64,
            req_bits_ftqOffset=idx % 32,
            req_bits_isRVC=idx & 1,
        )
        snap = await env.step({"rawNukeQuery_req_0": p})
        assert decode(env, snap, "rawNukeQuery_resp_0")["req_ready"] == 1, (
            f"RAW allocation {idx} not accepted"
        )
    await env.step({"sq": sq_state(env, st_ptr_value=2)})
    await env.step({})
    for idx in (57, 58):
        p = raw_query(
            env, 0,
            req_bits_sqIdx_value=idx,
            req_bits_robIdx_value=10,
            req_bits_paddr=base + idx * 0x80,
            req_bits_mask=0x000F,
            req_bits_dataValid=1,
            req_bits_ftqPtr_flag=0,
            req_bits_ftqPtr_value=idx % 64,
            req_bits_ftqOffset=idx % 32,
            req_bits_isRVC=idx & 1,
        )
        snap = await env.step({"rawNukeQuery_req_0": p})
        assert decode(env, snap, "rawNukeQuery_resp_0")["req_ready"] == 1, (
            f"post-wrap RAW allocation {idx} not accepted"
        )
    active_idx = 10
    record = {
        "ftq_flag": 0,
        "ftq_value": active_idx % 64,
        "ftq_offset": active_idx % 32,
        "isRVC": active_idx & 1,
        "rob_flag": 0,
        "rob_value": 10,
        "rob_isFormer": 0,
    }
    st = store_addr(
        env, 0,
        bits_paddr=base + active_idx * 0x80,
        bits_mask=0x0003,
        bits_tlbMiss=0,
        bits_wlineflag=0,
        bits_uop_robIdx_value=5,
        bits_uop_ftqPtr_flag=0,
        bits_uop_ftqPtr_value=7,
        bits_uop_ftqOffset=3,
        bits_uop_isRVC=1,
    )
    await env.step({"storeAddrIn_0": st})
    snap, found = await raw_wait_pulse(env, view="nuke_rollback_0", max_cycles=12)
    exp_rb = expected_rollback(record, st)
    exp_md = expected_mdp_train(record, st)
    if not found:
        errors = []
        for mid, view, expected in (
            ("M-RAW-WRAP-CONSISTENT", "nuke_rollback_0", exp_rb),
            ("M-RAW-WRAP-CONSISTENT", "mdpTrain", exp_md),
        ):
            try:
                env.check_output_view(ut_check, mid, view, expected, snap)
            except Exception as exc:
                errors.append(exc)
        raise errors[0]
    env.check_output_view(
        ut_check, "M-RAW-WRAP-CONSISTENT", "nuke_rollback_0", exp_rb, snap
    )
    env.check_output_view(
        ut_check, "M-RAW-WRAP-CONSISTENT", "mdpTrain", exp_md, snap
    )
    _pulse = raw_valid_fields(env, snap)
    env.sample_coverage(
        "raw_query",
        {
            "query_decision": "wrap_conflict",
            "rollback_observed": _pulse["rollback_0_valid"]
            + _pulse["rollback_1_valid"],
            "mdptrain_observed": _pulse["mdpTrain_valid"],
            "query_lane": 0,
        },
    )
    await raw_observe_no_pulse(env, cycles=5)
    stale_st = store_addr(
        env, 0,
        bits_paddr=base + 1 * 0x80,
        bits_mask=0x0003,
        bits_tlbMiss=0,
        bits_wlineflag=0,
        bits_uop_robIdx_value=5,
    )
    await env.step({"storeAddrIn_0": stale_st})
    zeros = {
        "rollback_0_valid": 0,
        "rollback_1_valid": 0,
        "mdpTrain_valid": 0,
    }
    bad_snapshot = None
    last = None
    for _ in range(6):
        snap2 = await env.step({})
        last = snap2
        fields = raw_valid_fields(env, snap2)
        if fields != zeros and bad_snapshot is None:
            bad_snapshot = snap2
    target = bad_snapshot if bad_snapshot is not None else last
    env.checker.check_value(
        ut_check,
        "M-RAW-WRAP-CONSISTENT",
        expected=zeros,
        actual=raw_valid_fields(env, target),
    )
    assert bad_snapshot is None, (
        f"flushed RAW record produced stale rollback: {raw_valid_fields(env, bad_snapshot)}"
    )
    _quiet = raw_valid_fields(env, target)
    env.sample_coverage(
        "raw_query",
        {
            "query_decision": "no_conflict",
            "rollback_observed": _quiet["rollback_0_valid"]
            + _quiet["rollback_1_valid"],
            "mdptrain_observed": _quiet["mdpTrain_valid"],
            "query_lane": 0,
        },
    )
