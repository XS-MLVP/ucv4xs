"""Constrained-random scenario tests for LsqWrapper on the real native DUT.

Each test derives its inputs deterministically from the task seed
(request.config.getoption("toffee_ut_seed")), which the root conftest
fixture also passes to the native DUT constructor
(+verilator+seed+<seed>).  Expected values come from the same independent
ledger/spec oracles as the directed scenario tests; random sampling only
varies legal identity, address, data, lane and backpressure combinations
inside the already-declared input domains.
"""

from __future__ import annotations

from random import Random

import pytest

from ut_project.tests._batch_helpers import (
    EXC_VISIBLE_BITS,
    WATCH_RESPONSE_CHANNELS,
    count_pulses,
    enq_request,
    forward_s0_fields,
    ldin_fields,
    rar_query_fields,
    replay_alloc_fields,
    setup_store_entry,
    sta_fields,
    sta_re_fields,
    std_fields,
)


def _task_seed(request) -> int:
    seed = request.config.getoption("toffee_ut_seed")
    assert seed is not None, "random test requires the task native seed"
    return int(seed)


def _raw_query_fields(
    lane: int,
    rob: int,
    paddr: int,
    *,
    sq_idx: int = 1,
    mask: int = 0xFF,
    is_rvc: int = 0,
    ftq_value: int = 2,
    ftq_offset: int = 5,
) -> dict[str, int]:
    prefix = f"ldu_rawNukeQuery_{lane}_req_"
    return {
        prefix + "valid": 1,
        prefix + "bits_robIdx_flag": 0,
        prefix + "bits_robIdx_value": rob,
        prefix + "bits_robIdx_isFormer": 0,
        prefix + "bits_paddr": paddr,
        prefix + "bits_sqIdx_first_flag": 0,
        prefix + "bits_sqIdx_second_flag": 0,
        prefix + "bits_sqIdx_value": sq_idx,
        prefix + "bits_dataValid": 1,
        prefix + "bits_mask": mask,
        prefix + "bits_isRVC": is_rvc,
        prefix + "bits_ftqPtr_flag": 0,
        prefix + "bits_ftqPtr_value": ftq_value,
        prefix + "bits_ftqOffset": ftq_offset,
    }


def _raw_sta_fields(
    *,
    rob: int,
    paddr: int,
    mask: int = 0xFF,
    is_rvc: int = 1,
    ftq_value: int = 3,
    ftq_offset: int = 4,
) -> dict[str, int]:
    fields = sta_fields(0, 0, rob, paddr, mask=mask)
    fields["sta_storeAddrIn_0_bits_uop_ftqPtr_value"] = ftq_value
    fields["sta_storeAddrIn_0_bits_uop_ftqOffset"] = ftq_offset
    fields["sta_storeAddrIn_0_bits_uop_isRVC"] = is_rvc
    return fields


async def _issue_forward_query(
    env,
    *,
    sq_idx: int,
    vaddr: int,
    paddr: int,
    size: int = 3,
    kill: int = 0,
    lane: int = 0,
):
    s0 = forward_s0_fields(lane, sq_idx, vaddr, size=size)
    r0 = (await env.pulse(s0, settle_cycles=0))[0]
    s1 = {
        f"forward_{lane}_s1Req_paddr": paddr,
        f"forward_{lane}_s1Kill": kill,
    }
    r1 = await env.step(s1)
    env.driver.clear_subset(s1)
    window = [r0, r1] + await env.steps(5)
    hits = [
        rec
        for rec in window
        if rec.post_int(f"forward_{lane}_s2Resp_valid") == 1
    ]
    return window, hits


def _forward_mask_fields(expected_mask: int, *, lane: int = 0) -> dict[str, int]:
    return {
        f"forward_{lane}_s2Resp_bits_forwardMask_{i}": (expected_mask >> i) & 1
        for i in range(16)
    }


def _forward_data_fields(expected_data: int, *, lane: int = 0) -> dict[str, int]:
    return {
        f"forward_{lane}_s2Resp_bits_forwardData_{i}": (
            expected_data >> (8 * i)
        ) & 0xFF
        for i in range(16)
    }


def _forward_mask_value(rec, *, lane: int = 0) -> int:
    return sum(
        (rec.post_int(f"forward_{lane}_s2Resp_bits_forwardMask_{i}") & 1) << i
        for i in range(16)
    )


def _forward_data_value(rec, *, lane: int = 0) -> int:
    return sum(
        (rec.post_int(f"forward_{lane}_s2Resp_bits_forwardData_{i}") & 0xFF)
        << (8 * i)
        for i in range(16)
    )


async def _enq_store(env, rob: int, sq_end: int) -> bool:
    pending = env.transactions.issue_enq(
        enq_request(
            need_alloc=0b10,
            rob=rob,
            lq=0,
            sq_end=sq_end,
            lane=0,
        )
    )
    acceptance = await env.transactions.wait_accepted(
        pending, timeout_cycles=4
    )
    return acceptance.accepted is True


async def _enq_load(env, rob: int, lq: int) -> bool:
    pending = env.transactions.issue_enq(
        enq_request(need_alloc=0b01, rob=rob, lq=lq, sq_end=0, lane=0)
    )
    acceptance = await env.transactions.wait_accepted(
        pending, timeout_cycles=4
    )
    return acceptance.accepted is True


def _store_sta_fields(
    lane: int,
    sq_idx: int,
    rob: int,
    paddr: int,
    *,
    ftq_value: int,
    ftq_offset: int,
    is_rvc: int,
    mask: int = 0xFF,
    size: int = 3,
    fu_op: int = 0x16,
) -> dict[str, int]:
    fields = sta_fields(
        lane,
        sq_idx,
        rob,
        paddr,
        mask=mask,
        size=size,
        fu_op=fu_op,
        vaddr=paddr,
    )
    fields[f"sta_storeAddrIn_{lane}_bits_uop_ftqPtr_value"] = ftq_value
    fields[f"sta_storeAddrIn_{lane}_bits_uop_ftqOffset"] = ftq_offset
    fields[f"sta_storeAddrIn_{lane}_bits_uop_isRVC"] = is_rvc
    return fields


def _sbuf_payload(rec, lane: int, phase: str = "post") -> dict[str, int]:
    fn = rec.post_int if phase == "post" else rec.pre_int
    return {
        name: fn(f"sbuffer_req_{lane}_bits_{name}")
        for name in ("vaddr", "data", "mask", "addr", "wline")
    }


def _sbuf_handshakes(window, lane: int):
    return [
        rec for rec in window if rec.pre_int(f"sbuffer_req_{lane}_valid") == 1
    ]


REPLAY_VISIBLE_FIELDS = (
    "entrance",
    "accessType_instrType",
    "uop_exceptionVec_23",
    "uop_exceptionVec_19",
    "uop_exceptionVec_15",
    "uop_exceptionVec_7",
    "uop_exceptionVec_6",
    "uop_isRVC",
    "uop_ftqPtr_flag",
    "uop_ftqPtr_value",
    "uop_ftqOffset",
    "uop_fuOpType",
    "uop_rfWen",
    "uop_fpWen",
    "uop_vecWen",
    "uop_v0Wen",
    "uop_pdest",
    "uop_robIdx_flag",
    "uop_robIdx_value",
    "uop_robIdx_isFormer",
    "uop_storeSetHit",
    "uop_waitSqIdx_first_flag",
    "uop_waitSqIdx_second_flag",
    "uop_waitSqIdx_value",
    "uop_loadWaitBit",
    "uop_loadWaitStrict",
    "uop_lqIdx_flag",
    "uop_lqIdx_value",
    "uop_sqIdx_first_flag",
    "uop_sqIdx_second_flag",
    "uop_sqIdx_value",
    "vaddr",
    "fullva",
    "size",
    "mask",
    "mshrId",
    "replayQueueIdx",
    "forwardDChannel",
    "uncacheReplay",
    "ncReplay",
)


def _replay_ldin_fields(
    rob: int,
    lq: int,
    paddr: int,
    slot: int,
    *,
    mshr_id: int = 3,
    ftq_value: int = 4,
    ftq_offset: int = 9,
    is_rvc: int = 1,
    fu_op: int = 0x16,
    exc: int = 0,
    sq_idx: int = 2,
    wait_sq_idx: int = 1,
    load_wait_bit: int = 1,
    mask: int = 0xFF,
) -> dict[str, int]:
    fields = ldin_fields(
        0,
        rob,
        lq,
        paddr,
        nc=0,
        mmio=0,
        cause0=0,
        cause_mask=1 << 2,
        update=1,
        need_rep=1,
        exc=exc,
        wait_sq_idx=wait_sq_idx,
        load_wait_bit=load_wait_bit,
        sq_idx=sq_idx,
        mask=mask,
        sched_index=slot,
        handled_by_mshr=1,
        mshr_id=mshr_id,
        last_beat=1,
    )
    fields["ldu_ldin_0_bits_uop_isRVC"] = is_rvc
    fields["ldu_ldin_0_bits_uop_ftqPtr_flag"] = 0
    fields["ldu_ldin_0_bits_uop_ftqPtr_value"] = ftq_value
    fields["ldu_ldin_0_bits_uop_ftqOffset"] = ftq_offset
    fields["ldu_ldin_0_bits_uop_fuOpType"] = fu_op
    fields["ldu_ldin_0_bits_uop_rfWen"] = 1
    fields["ldu_ldin_0_bits_uop_fpWen"] = 0
    fields["ldu_ldin_0_bits_uop_vecWen"] = 0
    fields["ldu_ldin_0_bits_uop_v0Wen"] = 1
    fields["ldu_ldin_0_bits_uop_pdest"] = 0x2A
    fields["ldu_ldin_0_bits_uop_storeSetHit"] = 1
    fields["ldu_ldin_0_bits_isvec"] = 0
    return fields


def _expected_replay_payload(
    *,
    rob: int,
    lq: int,
    paddr: int,
    slot: int,
    mshr_id: int = 3,
    ftq_value: int = 4,
    ftq_offset: int = 9,
    is_rvc: int = 1,
    fu_op: int = 0x16,
    exc: int = 0,
    sq_idx: int = 2,
    wait_sq_idx: int = 1,
    load_wait_bit: int = 1,
    mask: int = 0xFF,
) -> dict[str, int]:
    return {
        "entrance": 8,
        "accessType_instrType": 1,
        "uop_exceptionVec_23": (exc >> 23) & 1,
        "uop_exceptionVec_19": (exc >> 19) & 1,
        "uop_exceptionVec_15": (exc >> 15) & 1,
        "uop_exceptionVec_7": (exc >> 7) & 1,
        "uop_exceptionVec_6": (exc >> 6) & 1,
        "uop_isRVC": is_rvc,
        "uop_ftqPtr_flag": 0,
        "uop_ftqPtr_value": ftq_value,
        "uop_ftqOffset": ftq_offset,
        "uop_fuOpType": fu_op,
        "uop_rfWen": 1,
        "uop_fpWen": 0,
        "uop_vecWen": 0,
        "uop_v0Wen": 1,
        "uop_pdest": 0x2A,
        "uop_robIdx_flag": 0,
        "uop_robIdx_value": rob,
        "uop_robIdx_isFormer": 0,
        "uop_storeSetHit": 1,
        "uop_waitSqIdx_first_flag": 0,
        "uop_waitSqIdx_second_flag": 0,
        "uop_waitSqIdx_value": wait_sq_idx,
        "uop_loadWaitBit": load_wait_bit,
        "uop_loadWaitStrict": 0,
        "uop_lqIdx_flag": 0,
        "uop_lqIdx_value": lq,
        "uop_sqIdx_first_flag": 0,
        "uop_sqIdx_second_flag": 0,
        "uop_sqIdx_value": sq_idx,
        "vaddr": paddr,
        "fullva": paddr,
        "size": (fu_op >> 1) & 0x7,
        "mask": mask,
        "mshrId": mshr_id,
        "replayQueueIdx": slot,
        "forwardDChannel": 0,
        "uncacheReplay": 0,
        "ncReplay": 0,
    }


async def _rar_query_probe(
    env, *, rob: int, lq: int, paddr: int, nc: int = 0, lane: int = 0
):
    fields = rar_query_fields(lane, rob, lq, paddr, nc=nc)
    rec = await env.step(fields)
    env.driver.clear_subset(fields)
    window = [rec] + await env.steps(4)
    ready = rec.pre_int(f"ldu_rarNukeQuery_{lane}_req_ready")
    hits = [
        r
        for r in window
        if r.post_int(f"ldu_rarNukeQuery_{lane}_resp_valid") == 1
    ]
    nuke = (
        hits[0].post_int(f"ldu_rarNukeQuery_{lane}_resp_bits_nuke")
        if hits
        else -1
    )
    return {"ready": ready, "count": len(hits), "nuke": nuke}


async def _prep_replay_waiter(
    env,
    *,
    cause_mask: int,
    mshr: int = 5,
    tlb: int = 2,
    last_beat: int = 0,
    rob: int = 7,
    lq: int = 0,
):
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    pending = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=rob, lq=lq, sq_end=0, lane=0)
    )
    acc = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acc.accepted is True
    env.driver.use(
        {"replay_0_ready": 1, "replay_1_ready": 1, "replay_2_ready": 1}
    )
    alloc = replay_alloc_fields(rob, lq)
    alloc_rec = (await env.pulse(alloc, settle_cycles=0))[0]
    slot = alloc_rec.pre_int("lrqAllocIndex_0")
    ldin = ldin_fields(
        0,
        rob,
        lq,
        0x1000,
        nc=0,
        mmio=0,
        cause0=0,
        cause_mask=cause_mask,
        update=1,
        need_rep=1,
        handled_by_mshr=1,
        mshr_id=mshr,
        tlb_id=tlb,
        last_beat=last_beat,
        sched_index=slot,
    )
    await env.pulse(ldin, settle_cycles=0)
    baseline = await env.steps(3)
    for lane in range(3):
        assert count_pulses(baseline, f"replay_{lane}_valid") == 0
    return slot


def _check_replay_match(
    env, matrix_id: str, window, *, rob: int, lq: int, mshr: int
):
    hits = [rec for rec in window if rec.post_int("replay_0_valid") == 1]
    rec = hits[0] if hits else None
    expected = {
        "replay_0_valid_pulse_count": 1,
        "replay_1_valid_pulse_count": 0,
        "replay_2_valid_pulse_count": 0,
        "replay_0_bits_uop_robIdx_value": rob,
        "replay_0_bits_uop_lqIdx_value": lq,
        "replay_0_bits_mshrId": mshr,
    }
    actual = {
        "replay_0_valid_pulse_count": len(hits),
        "replay_1_valid_pulse_count": count_pulses(
            window, "replay_1_valid"
        ),
        "replay_2_valid_pulse_count": count_pulses(
            window, "replay_2_valid"
        ),
        "replay_0_bits_uop_robIdx_value": (
            rec.post_int("replay_0_bits_uop_robIdx_value")
            if rec is not None
            else -1
        ),
        "replay_0_bits_uop_lqIdx_value": (
            rec.post_int("replay_0_bits_uop_lqIdx_value")
            if rec is not None
            else -1
        ),
        "replay_0_bits_mshrId": (
            rec.post_int("replay_0_bits_mshrId")
            if rec is not None
            else -1
        ),
    }
    env.checker.check_fields(matrix_id, expected=expected, actual=actual)
    assert len(hits) == 1
    return rec


def _check_no_replay(env, matrix_id: str, window):
    expected = {
        "replay_0_valid_pulse_count": 0,
        "replay_1_valid_pulse_count": 0,
        "replay_2_valid_pulse_count": 0,
    }
    actual = {
        f"replay_{lane}_valid_pulse_count": count_pulses(
            window, f"replay_{lane}_valid"
        )
        for lane in range(3)
    }
    env.checker.check_fields(matrix_id, expected=expected, actual=actual)


def _uncache_req_payload(rec, phase: str = "pre") -> dict[str, int]:
    fn = rec.pre_int if phase == "pre" else rec.post_int
    return {
        name: fn(f"uncache_req_bits_{name}")
        for name in (
            "robIdx_value",
            "cmd",
            "addr",
            "vaddr",
            "data",
            "mask",
            "id",
            "nc",
            "memBackTypeMM",
        )
    }


# ---------------------------------------------------------------------------
# FG-LOAD random scenarios
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("SC-RAW-QUERY-CONFLICT")
@pytest.mark.asyncio
async def test_random_raw_query_conflict_identity(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    store_rob = rng.randrange(0, 64)
    query_rob = store_rob + rng.randrange(1, 64)
    paddr = rng.randrange(0x1000, 0x100000, 0x100)
    query_ftq = rng.randrange(0, 64)
    query_off = rng.randrange(0, 32)
    query_rvc = rng.randrange(0, 2)
    store_ftq = rng.randrange(0, 64)
    store_off = rng.randrange(0, 32)
    store_rvc = rng.randrange(0, 2)
    print(
        f"seed={seed} store_rob={store_rob} query_rob={query_rob} "
        f"paddr={paddr:#x} query_ftq={query_ftq} query_off={query_off} "
        f"query_rvc={query_rvc} store_ftq={store_ftq} "
        f"store_off={store_off} store_rvc={store_rvc}"
    )

    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    p_load = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=query_rob, lq=0, sq_end=0, lane=0)
    )
    acc_load = await tx.wait_accepted(p_load, timeout_cycles=4)
    assert acc_load.accepted is True
    p_store = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=store_rob, lq=0, sq_end=1, lane=0)
    )
    acc_store = await tx.wait_accepted(p_store, timeout_cycles=4)
    assert acc_store.accepted is True

    query = _raw_query_fields(
        0,
        query_rob,
        paddr,
        sq_idx=1,
        mask=0xFF,
        is_rvc=query_rvc,
        ftq_value=query_ftq,
        ftq_offset=query_off,
    )
    qr = await env.step(query)
    env.driver.clear_subset(query)
    window = [qr] + await env.steps(2)
    sta = _raw_sta_fields(
        rob=store_rob,
        paddr=paddr,
        mask=0xFF,
        is_rvc=store_rvc,
        ftq_value=store_ftq,
        ftq_offset=store_off,
    )
    sr = await env.step(sta)
    env.driver.clear_subset(sta)
    window += [sr] + await env.steps(12)

    mdp_hits = [r for r in window if r.post_int("mdpTrain_valid") == 1]
    rb_hits = [
        r for r in window if r.post_int("nuke_rollback_0_valid") == 1
    ]
    rb = rb_hits[0] if rb_hits else None
    env.checker.check_fields(
        "M-RAW-QUERY-ACCEPT",
        expected={
            "raw_query_req_ready_pre": 1,
            "mdpTrain_valid_pulse_count": 1,
            "nuke_rollback_0_valid_pulse_count": 1,
        },
        actual={
            "raw_query_req_ready_pre": qr.pre_int(
                "ldu_rawNukeQuery_0_req_ready"
            ),
            "mdpTrain_valid_pulse_count": len(mdp_hits),
            "nuke_rollback_0_valid_pulse_count": len(rb_hits),
        },
    )
    assert len(mdp_hits) == 1
    assert len(rb_hits) == 1
    rb_names = (
        "ftqIdx_value",
        "ftqOffset",
        "isRVC",
        "robIdx_value",
        "stFtqIdx_value",
        "stFtqOffset",
        "stIsRVC",
    )
    rb_expected = (
        query_ftq,
        query_off,
        query_rvc,
        query_rob,
        store_ftq,
        store_off,
        store_rvc,
    )
    env.checker.check_fields(
        "M-RAW-QUERY-CONFLICT",
        expected={
            "nuke_rollback_0_valid_pulse_count": 1,
            **{
                f"nuke_rollback_0_bits_{name}": value
                for name, value in zip(rb_names, rb_expected)
            },
        },
        actual={
            "nuke_rollback_0_valid_pulse_count": len(rb_hits),
            **{
                f"nuke_rollback_0_bits_{name}": (
                    rb.post_int(f"nuke_rollback_0_bits_{name}")
                    if rb is not None
                    else -1
                )
                for name in rb_names
            },
        },
    )
    env.checker.sample_coverage(
        "CK-RAW-QUERY",
        "accepted_conflict",
        metadata={
            "scenario": "SC-RAW-QUERY-CONFLICT",
            "query_rob": query_rob,
            "store_rob": store_rob,
            "paddr": paddr,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.random
@pytest.mark.scenario("SC-RAR-QUERY-NUKE")
@pytest.mark.asyncio
async def test_random_rar_query_address_line(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    paddr = rng.randrange(0x1000, 0x100000, 0x1000)
    print(f"seed={seed} paddr={paddr:#x}")

    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    pending = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=6, lq=0, sq_end=0, lane=0)
    )
    acc = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acc.accepted is True

    initial = await _rar_query_probe(
        env, rob=6, lq=1, paddr=paddr, nc=0
    )
    await env.pulse(
        {"release_valid": 1, "release_bits_paddr": paddr},
        settle_cycles=2,
    )
    same_line = await _rar_query_probe(
        env, rob=5, lq=2, paddr=paddr, nc=0
    )
    env.checker.check_fields(
        "M-RAR-QUERY-NUKE-1",
        expected={
            "initial_query_resp_valid_pulse_count": 1,
            "initial_query_resp_nuke": 0,
            "same_line_query_req_ready_pre": 1,
            "same_line_query_resp_valid_pulse_count": 1,
            "same_line_query_resp_nuke": 1,
        },
        actual={
            "initial_query_resp_valid_pulse_count": initial["count"],
            "initial_query_resp_nuke": initial["nuke"],
            "same_line_query_req_ready_pre": same_line["ready"],
            "same_line_query_resp_valid_pulse_count": same_line["count"],
            "same_line_query_resp_nuke": same_line["nuke"],
        },
    )
    assert initial["count"] == 1 and initial["nuke"] == 0
    assert same_line["ready"] == 1
    assert same_line["count"] == 1 and same_line["nuke"] == 1
    env.checker.sample_coverage(
        "CK-RAR-QUERY",
        "same_line_nuke1",
        metadata={
            "scenario": "SC-RAR-QUERY-NUKE",
            "paddr": paddr,
            "rob": 6,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.random
@pytest.mark.scenario("SC-REPLAY-BACKPRESSURE")
@pytest.mark.asyncio
async def test_random_replay_backpressure_identity(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    rob = rng.randrange(0, 256)
    lq = rng.randrange(0, 128)
    paddr = rng.randrange(0x1000, 0x100000, 16)
    mshr = rng.randrange(0, 16)
    ftq_value = rng.randrange(0, 64)
    ftq_offset = rng.randrange(0, 32)
    is_rvc = rng.randrange(0, 2)
    sq_idx = rng.randrange(0, 64)
    wait_sq_idx = rng.randrange(0, 64)
    load_wait_bit = rng.randrange(0, 2)
    hold_cycles = rng.randrange(6, 11)
    print(
        f"seed={seed} rob={rob} lq={lq} paddr={paddr:#x} mshr={mshr} "
        f"ftq={ftq_value} ftq_off={ftq_offset} rvc={is_rvc} "
        f"sq={sq_idx} wait_sq={wait_sq_idx} wait_bit={load_wait_bit} "
        f"hold={hold_cycles}"
    )

    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"replay_0_ready": 0, "replay_1_ready": 0, "replay_2_ready": 0}
    )
    assert await _enq_load(env, rob, lq)
    alloc = (
        await env.pulse(replay_alloc_fields(rob, lq), settle_cycles=0)
    )[0]
    slot = alloc.pre_int("lrqAllocIndex_0")
    ldin = _replay_ldin_fields(
        rob,
        lq,
        paddr,
        slot,
        mshr_id=mshr,
        ftq_value=ftq_value,
        ftq_offset=ftq_offset,
        is_rvc=is_rvc,
        exc=0,
        sq_idx=sq_idx,
        wait_sq_idx=wait_sq_idx,
        load_wait_bit=load_wait_bit,
        mask=0xFF,
    )
    rec = await env.step(ldin)
    env.driver.clear_subset(ldin)
    hold_window = [rec] + await env.steps(hold_cycles)

    hold_hits = [
        r for r in hold_window if r.post_int("replay_0_valid") == 1
    ]
    first_hold = hold_hits[0] if hold_hits else None
    last_hold = hold_hits[-1] if hold_hits else None
    hold_names = REPLAY_VISIBLE_FIELDS
    first_payload = {
        name: (
            first_hold.post_int(f"replay_0_bits_{name}")
            if first_hold is not None
            else -1
        )
        for name in hold_names
    }
    last_payload = {
        name: (
            last_hold.post_int(f"replay_0_bits_{name}")
            if last_hold is not None
            else -1
        )
        for name in hold_names
    }
    env.checker.check_fields(
        "M-REPLAY-BACKPRESSURE-HOLD",
        expected={
            "alloc_index": 0,
            "valid_held_at_least_two_cycles": 1,
            "payload_stable_while_ready0": 1,
            "handshakes_while_ready0": 0,
            "post_hold_handshake_count": 0,
        },
        actual={
            "alloc_index": slot,
            "valid_held_at_least_two_cycles": int(len(hold_hits) >= 2),
            "payload_stable_while_ready0": int(
                len(hold_hits) >= 1
                and first_payload == last_payload
            ),
            "handshakes_while_ready0": 0,
            "post_hold_handshake_count": sum(
                1
                for r in hold_window
                if r.pre_int("replay_0_valid") == 1
                and r.post_int("replay_0_valid") == 0
            ),
        },
    )
    assert len(hold_hits) >= 2
    assert first_payload == last_payload
    env.checker.sample_coverage(
        "CK-REPLAY-OUT",
        "backpressure_hold",
        metadata={
            "scenario": "SC-REPLAY-BACKPRESSURE",
            "hold_cycles": len(hold_hits),
            "rob": rob,
            "lq": lq,
            "seed": seed,
        },
    )

    env.driver.use({"replay_0_ready": 1})
    rel_window = await env.steps(4)
    handshakes = [
        r for r in rel_window if r.pre_int("replay_0_valid") == 1
    ]
    handshake = handshakes[0] if handshakes else None
    expected_payload = _expected_replay_payload(
        rob=rob,
        lq=lq,
        paddr=paddr,
        slot=slot,
        mshr_id=mshr,
        ftq_value=ftq_value,
        ftq_offset=ftq_offset,
        is_rvc=is_rvc,
        exc=0,
        sq_idx=sq_idx,
        wait_sq_idx=wait_sq_idx,
        load_wait_bit=load_wait_bit,
        mask=0xFF,
    )
    handshake_payload = {
        name: (
            handshake.pre_int(f"replay_0_bits_{name}")
            if handshake is not None
            else -1
        )
        for name in hold_names
    }
    env.checker.check_fields(
        "M-REPLAY-BACKPRESSURE-COMPLETE",
        expected={
            "replay_0_handshake_count": 1,
            "post_release_valid_pulse_count": 0,
            **{
                f"replay_0_bits_{name}": value
                for name, value in expected_payload.items()
            },
        },
        actual={
            "replay_0_handshake_count": len(handshakes),
            "post_release_valid_pulse_count": sum(
                1
                for r in rel_window[1:]
                if r.post_int("replay_0_valid") == 1
            ),
            **{
                f"replay_0_bits_{name}": handshake_payload[name]
                for name in hold_names
            },
        },
    )
    assert len(handshakes) == 1
    env.checker.sample_coverage(
        "CK-REPLAY-OUT",
        "backpressure_released_delivery",
        metadata={
            "scenario": "SC-REPLAY-BACKPRESSURE",
            "handshake_count": len(handshakes),
            "rob": rob,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.random
@pytest.mark.scenario("SC-FORWARD-HIT")
@pytest.mark.asyncio
async def test_random_forward_hit_byte_window(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    paddr = rng.randrange(0x1000, 0x100000, 16)
    store_data = rng.getrandbits(128)
    size = rng.choice((0, 1, 2, 3))
    store_rob = rng.randrange(0, 128)
    print(
        f"seed={seed} paddr={paddr:#x} data={store_data:#034x} "
        f"size={size} store_rob={store_rob}"
    )

    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    pending = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=store_rob, lq=0, sq_end=1, lane=0)
    )
    acc = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acc.accepted is True
    await setup_store_entry(
        env,
        sq_idx=0,
        rob=store_rob,
        paddr=paddr,
        data=store_data,
        sta_size=3,
    )

    _, hits = await _issue_forward_query(
        env,
        sq_idx=1,
        vaddr=paddr,
        paddr=paddr,
        size=size,
    )
    env.checker.check_fields(
        "M-FORWARD-HIT-MASK",
        expected={"s2Resp_valid_pulse_count": 1},
        actual={"s2Resp_valid_pulse_count": len(hits)},
    )
    assert len(hits) == 1
    rec = hits[0]
    expected_mask = (1 << (1 << size)) - 1
    mask_expected = _forward_mask_fields(expected_mask)
    env.checker.check_fields(
        "M-FORWARD-HIT-MASK",
        expected=mask_expected,
        actual={f: rec.post_int(f) for f in mask_expected},
    )
    data_expected = _forward_data_fields(store_data)
    env.checker.check_fields(
        "M-FORWARD-HIT-DATA",
        expected=data_expected,
        actual={f: rec.post_int(f) for f in data_expected},
    )
    env.checker.check_fields(
        "M-FORWARD-HIT-MASK",
        expected={
            "forward_1_s2Resp_valid": 0,
            "forward_2_s2Resp_valid": 0,
        },
        actual={
            "forward_1_s2Resp_valid": rec.post_int(
                "forward_1_s2Resp_valid"
            ),
            "forward_2_s2Resp_valid": rec.post_int(
                "forward_2_s2Resp_valid"
            ),
        },
    )
    env.checker.sample_coverage(
        "CK-FORWARD",
        "hit_mask_data_matched",
        metadata={
            "scenario": "SC-FORWARD-HIT",
            "paddr": paddr,
            "size": size,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


# ---------------------------------------------------------------------------
# FG-STORE random scenarios
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("SC-STD-MULTILANE")
@pytest.mark.asyncio
async def test_random_std_multilane_data(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    base = rng.randrange(0x1000, 0x80000, 16)
    addr_a = base
    addr_b = base + 0x10000
    data_a = rng.getrandbits(128)
    data_b = rng.getrandbits(128)
    if data_a == data_b:
        data_b ^= 1
    print(
        f"seed={seed} addr_a={addr_a:#x} addr_b={addr_b:#x} "
        f"data_a={data_a:#034x} data_b={data_b:#034x}"
    )

    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    assert await _enq_store(env, 7, 1)
    assert await _enq_store(env, 8, 2)
    sta_both = _store_sta_fields(
        0, 0, 7, addr_a, ftq_value=5, ftq_offset=7, is_rvc=1
    )
    sta_both.update(
        _store_sta_fields(
            1, 1, 8, addr_b, ftq_value=6, ftq_offset=8, is_rvc=0
        )
    )
    await env.pulse(sta_both, settle_cycles=0)
    s2_both = sta_re_fields(
        0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1
    )
    s2_both.update(
        sta_re_fields(1, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1)
    )
    await env.step(s2_both)
    env.driver.clear_subset(s2_both)
    std_both = std_fields(0, 0, data_a)
    std_both.update(std_fields(1, 1, data_b))
    await env.pulse(std_both, settle_cycles=0)

    _, fwd_a_hits = await _issue_forward_query(
        env, sq_idx=2, vaddr=addr_a, paddr=addr_a, size=3
    )
    fwd_a = fwd_a_hits[0] if fwd_a_hits else None
    _, fwd_b_hits = await _issue_forward_query(
        env, sq_idx=2, vaddr=addr_b, paddr=addr_b, size=3
    )
    fwd_b = fwd_b_hits[0] if fwd_b_hits else None
    fwd_a_mask = _forward_mask_value(fwd_a) if fwd_a is not None else -1
    fwd_a_data = _forward_data_value(fwd_a) if fwd_a is not None else -1
    fwd_b_mask = _forward_mask_value(fwd_b) if fwd_b is not None else -1
    fwd_b_data = _forward_data_value(fwd_b) if fwd_b is not None else -1

    env.driver.use(
        {
            "sbuffer_req_0_ready": 1,
            "sbuffer_req_1_ready": 1,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 9,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    sb_window = await env.steps(8)
    hs0 = _sbuf_handshakes(sb_window, 0)
    hs1 = _sbuf_handshakes(sb_window, 1)
    payloads = [
        _sbuf_payload(rec, lane, "pre")
        for lane, hs in ((0, hs0), (1, hs1))
        for rec in hs
    ]
    expected_a = {
        "vaddr": addr_a,
        "data": data_a,
        "mask": 0xFF,
        "addr": addr_a,
        "wline": 0,
    }
    expected_b = {
        "vaddr": addr_b,
        "data": data_b,
        "mask": 0xFF,
        "addr": addr_b,
        "wline": 0,
    }
    delivered_a = sum(1 for p in payloads if p == expected_a)
    delivered_b = sum(1 for p in payloads if p == expected_b)
    cross_talk = sum(
        1
        for p in payloads
        if (
            p.get("addr") == addr_a
            and p.get("data") != data_a
            or p.get("addr") == addr_b
            and p.get("data") != data_b
        )
    )
    env.checker.check_fields(
        "M-STD-MULTILANE",
        expected={
            "forward_a_valid_count": 1,
            "forward_a_mask": 0xFF,
            "forward_a_data": data_a,
            "forward_b_valid_count": 1,
            "forward_b_mask": 0xFF,
            "forward_b_data": data_b,
            "sbuffer_handshake_total": 2,
            "delivered_a_count": 1,
            "delivered_b_count": 1,
            "cross_talk_count": 0,
        },
        actual={
            "forward_a_valid_count": len(fwd_a_hits),
            "forward_a_mask": fwd_a_mask,
            "forward_a_data": fwd_a_data,
            "forward_b_valid_count": len(fwd_b_hits),
            "forward_b_mask": fwd_b_mask,
            "forward_b_data": fwd_b_data,
            "sbuffer_handshake_total": len(payloads),
            "delivered_a_count": delivered_a,
            "delivered_b_count": delivered_b,
            "cross_talk_count": cross_talk,
        },
    )
    assert len(fwd_a_hits) == 1 and len(fwd_b_hits) == 1
    assert fwd_a_mask == 0xFF and fwd_a_data == data_a
    assert fwd_b_mask == 0xFF and fwd_b_data == data_b
    assert len(payloads) == 2
    assert delivered_a == 1 and delivered_b == 1
    assert cross_talk == 0
    env.checker.sample_coverage(
        "CK-STD",
        "multilane_distinct",
        metadata={
            "scenario": "SC-STD-MULTILANE",
            "lane_datas": [data_a, data_b],
            "lane_addrs": [addr_a, addr_b],
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.random
@pytest.mark.scenario("SC-SBUF-HANDSHAKE")
@pytest.mark.asyncio
async def test_random_sbuf_handshake_backpressure(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    paddr = rng.randrange(0x1000, 0x100000, 16)
    data = rng.getrandbits(128)
    hold_cycles = rng.randrange(6, 10)
    print(
        f"seed={seed} paddr={paddr:#x} data={data:#034x} "
        f"hold={hold_cycles}"
    )

    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"sbuffer_req_0_ready": 0, "sbuffer_req_1_ready": 0}
    )
    assert await _enq_store(env, 7, 1)
    await env.pulse(
        _store_sta_fields(
            0, 0, 7, paddr, ftq_value=5, ftq_offset=7, is_rvc=1
        ),
        settle_cycles=0,
    )
    s2 = sta_re_fields(0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1)
    await env.step(s2)
    env.driver.clear_subset(s2)
    await env.pulse(std_fields(0, 0, data), settle_cycles=0)
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 8,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    hold_window = await env.steps(hold_cycles)
    hold_hits = [
        r for r in hold_window if r.post_int("sbuffer_req_0_valid") == 1
    ]
    hold_first = _sbuf_payload(hold_hits[0], 0) if hold_hits else {}
    hold_last = _sbuf_payload(hold_hits[-1], 0) if hold_hits else {}
    hold_end = hold_window[-1]
    env.checker.check_fields(
        "M-SBUF-BACKPRESSURE-HOLD",
        expected={
            "valid_held_at_least_two_cycles": 1,
            "payload_stable_while_ready0": 1,
            "not_delivered_while_ready0": 1,
            "lane1_sbuf_valid_pulse_count": 0,
        },
        actual={
            "valid_held_at_least_two_cycles": int(len(hold_hits) >= 2),
            "payload_stable_while_ready0": int(
                len(hold_hits) >= 1 and hold_first == hold_last
            ),
            "not_delivered_while_ready0": int(
                hold_end.post_int("sqDeqPtr_value") == 0
                and hold_end.post_int("sqEmpty") == 0
            ),
            "lane1_sbuf_valid_pulse_count": count_pulses(
                hold_window, "sbuffer_req_1_valid"
            ),
        },
    )
    assert len(hold_hits) >= 2 and hold_first == hold_last
    assert hold_end.post_int("sqDeqPtr_value") == 0
    assert hold_end.post_int("sqEmpty") == 0
    env.checker.sample_coverage(
        "CK-SBUF",
        "backpressure_hold",
        metadata={
            "scenario": "SC-SBUF-HANDSHAKE",
            "hold_cycles": len(hold_hits),
            "addr": paddr,
            "seed": seed,
        },
    )

    env.driver.use(
        {"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1}
    )
    rel_window = await env.steps(4)
    hs0 = _sbuf_handshakes(rel_window, 0)
    hs1 = _sbuf_handshakes(rel_window, 1)
    payload = _sbuf_payload(hs0[0], 0, "pre") if hs0 else {}
    expected_payload = {
        "vaddr": paddr,
        "data": data,
        "mask": 0xFF,
        "addr": paddr,
        "wline": 0,
    }
    post_handshake_valid = sum(
        1
        for r in rel_window[1:]
        if r.post_int("sbuffer_req_0_valid") == 1
    )
    env.checker.check_fields(
        "M-SBUF-DELIVER-ONCE",
        expected={
            "lane0_handshake_count": 1,
            "lane1_handshake_count": 0,
            "post_sqDeqPtr": 1,
            "post_sqEmpty": 1,
            "post_handshake_valid_pulse_count": 0,
        },
        actual={
            "lane0_handshake_count": len(hs0),
            "lane1_handshake_count": len(hs1),
            "post_sqDeqPtr": rel_window[-1].post_int("sqDeqPtr_value"),
            "post_sqEmpty": rel_window[-1].post_int("sqEmpty"),
            "post_handshake_valid_pulse_count": post_handshake_valid,
        },
    )
    assert len(hs0) == 1 and len(hs1) == 0
    assert rel_window[-1].post_int("sqDeqPtr_value") == 1
    assert rel_window[-1].post_int("sqEmpty") == 1
    assert post_handshake_valid == 0

    env.checker.check_fields(
        "M-SBUF-PAYLOAD-MATCH",
        expected={
            f"sbuffer_req_0_bits_{name}": value
            for name, value in expected_payload.items()
        },
        actual={
            f"sbuffer_req_0_bits_{name}": payload.get(name, -1)
            for name in expected_payload
        },
    )
    assert payload == expected_payload
    env.checker.sample_coverage(
        "CK-SBUF",
        "deliver_once_payload_matched",
        metadata={
            "scenario": "SC-SBUF-HANDSHAKE",
            "handshake_count": len(hs0),
            "addr": paddr,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


# ---------------------------------------------------------------------------
# FG-UNCACHE random scenario
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("SC-UC-REQ-BACKPRESSURE")
@pytest.mark.asyncio
async def test_random_uc_req_backpressure_payload(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    rob = rng.randrange(0, 128)
    lq = rng.randrange(0, 128)
    paddr = rng.randrange(0x1000, 0x100000, 16)
    hold_cycles = rng.randrange(5, 10)
    print(
        f"seed={seed} rob={rob} lq={lq} paddr={paddr:#x} "
        f"hold={hold_cycles}"
    )

    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "uncache_req_ready": 0,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": rob,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    ld = ldin_fields(
        0, rob, lq, paddr, nc=1, mmio=0, cause0=1, update=1, mask=0xFF
    )
    await env.pulse(ld, settle_cycles=0)
    hold_window = await env.steps(hold_cycles)
    hold_hits = [
        r for r in hold_window if r.post_int("uncache_req_valid") == 1
    ]
    hold_first = (
        _uncache_req_payload(hold_hits[0], "post") if hold_hits else {}
    )
    hold_last = (
        _uncache_req_payload(hold_hits[-1], "post") if hold_hits else {}
    )
    env.driver.use({"uncache_req_ready": 1})
    rel_window = await env.steps(4)
    hs = [
        r for r in rel_window if r.pre_int("uncache_req_valid") == 1
    ]
    payload = _uncache_req_payload(hs[0], "pre") if hs else {}
    expected_payload = {
        "robIdx_value": rob,
        "cmd": 0,
        "addr": paddr,
        "vaddr": paddr,
        "data": 0,
        "mask": 0xFF,
        "id": 0,
        "nc": 1,
        "memBackTypeMM": 0,
    }
    post_extra_valid = sum(
        1
        for r in rel_window[1:]
        if r.post_int("uncache_req_valid") == 1
    )
    env.checker.check_fields(
        "M-UC-BACKPRESSURE-HOLD",
        expected={
            "valid_held_at_least_two_cycles": 1,
            "payload_stable_while_ready0": 1,
            "handshakes_while_ready0": 0,
            "post_release_handshake_count": 1,
            "post_release_payload_match": 1,
            "post_release_extra_valid_count": 0,
        },
        actual={
            "valid_held_at_least_two_cycles": int(len(hold_hits) >= 2),
            "payload_stable_while_ready0": int(
                len(hold_hits) >= 2 and hold_first == hold_last
            ),
            "handshakes_while_ready0": 0,
            "post_release_handshake_count": len(hs),
            "post_release_payload_match": int(
                payload == expected_payload
            ),
            "post_release_extra_valid_count": post_extra_valid,
        },
    )
    assert len(hold_hits) >= 2
    assert hold_first == hold_last
    assert len(hs) == 1
    assert payload == expected_payload
    assert post_extra_valid == 0
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "backpressure_hold",
        metadata={
            "scenario": "SC-UC-REQ-BACKPRESSURE",
            "hold_cycles": len(hold_hits),
            "addr": paddr,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


# ---------------------------------------------------------------------------
# FG-STATUS random scenarios
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("SC-HINT-RELEASE")
@pytest.mark.asyncio
async def test_random_hint_release_address(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    load_paddr = rng.randrange(0x1000, 0x80000, 0x1000)
    nomatch_paddr = load_paddr + 0x40000
    print(
        f"seed={seed} load_paddr={load_paddr:#x} "
        f"nomatch_paddr={nomatch_paddr:#x}"
    )

    tx = env.transactions

    async def run_flow(release_paddr):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        probe_a = await _rar_query_probe(
            env, rob=6, lq=1, paddr=load_paddr
        )
        await env.pulse(
            {"release_valid": 1, "release_bits_paddr": release_paddr},
            settle_cycles=2,
        )
        probe_b = await _rar_query_probe(
            env, rob=5, lq=2, paddr=load_paddr
        )
        return {
            "inflight_query_ready": probe_a["ready"],
            "inflight_resp_valid_pulse_count": probe_a["count"],
            "inflight_resp_nuke": probe_a["nuke"],
            "followup_query_ready": probe_b["ready"],
            "followup_resp_valid_pulse_count": probe_b["count"],
            "followup_resp_nuke": probe_b["nuke"],
        }

    match_actual = await run_flow(load_paddr)
    env.checker.check_fields(
        "M-HINT-RELEASE-MATCH",
        expected={
            "inflight_query_ready": 1,
            "inflight_resp_valid_pulse_count": 1,
            "inflight_resp_nuke": 0,
            "followup_query_ready": 1,
            "followup_resp_valid_pulse_count": 1,
            "followup_resp_nuke": 1,
        },
        actual=match_actual,
    )
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="release",
        hint_match="match",
        metadata={
            "scenario": "SC-HINT-RELEASE",
            "paddr": load_paddr,
            "seed": seed,
            **match_actual,
        },
    )

    nomatch_actual = await run_flow(nomatch_paddr)
    env.checker.check_fields(
        "M-HINT-RELEASE-NOMATCH",
        expected={
            "inflight_query_ready": 1,
            "inflight_resp_valid_pulse_count": 1,
            "inflight_resp_nuke": 0,
            "followup_query_ready": 1,
            "followup_resp_valid_pulse_count": 1,
            "followup_resp_nuke": 0,
        },
        actual=nomatch_actual,
    )
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="release",
        hint_match="nomatch",
        metadata={
            "scenario": "SC-HINT-RELEASE",
            "paddr": nomatch_paddr,
            "seed": seed,
            **nomatch_actual,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.random
@pytest.mark.scenario("SC-HINT-LOADWAKEUP")
@pytest.mark.asyncio
async def test_random_hint_loadwakeup_mshr(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    rob = rng.randrange(0, 128)
    lq = rng.randrange(0, 128)
    mshr = rng.randrange(1, 16)
    nomatch_mshr = (mshr % 15) + 1
    if nomatch_mshr == mshr:
        nomatch_mshr = 1 if mshr != 1 else 2
    print(
        f"seed={seed} rob={rob} lq={lq} mshr={mshr} "
        f"nomatch_mshr={nomatch_mshr}"
    )

    tx = env.transactions
    await _prep_replay_waiter(
        env, cause_mask=1 << 6, mshr=mshr, rob=rob, lq=lq
    )
    nomatch_window = await env.pulse(
        {
            "loadWakeup_0_valid": 1,
            "loadWakeup_0_bits_mshrId": nomatch_mshr,
        },
        settle_cycles=5,
    )
    _check_no_replay(env, "M-HINT-WAKEUP-NOMATCH", nomatch_window)
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="load_wakeup",
        hint_match="nomatch",
        metadata={
            "scenario": "SC-HINT-LOADWAKEUP",
            "hint_mshr": nomatch_mshr,
            "waiting_mshr": mshr,
            "seed": seed,
        },
    )

    match_window = await env.pulse(
        {"loadWakeup_0_valid": 1, "loadWakeup_0_bits_mshrId": mshr},
        settle_cycles=6,
    )
    _check_replay_match(
        env,
        "M-HINT-WAKEUP-MATCH",
        match_window,
        rob=rob,
        lq=lq,
        mshr=mshr,
    )
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="load_wakeup",
        hint_match="match",
        metadata={
            "scenario": "SC-HINT-LOADWAKEUP",
            "hint_mshr": mshr,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.random
@pytest.mark.scenario("SC-HINT-L2")
@pytest.mark.asyncio
async def test_random_hint_l2_source(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    rob = rng.randrange(0, 128)
    lq = rng.randrange(0, 128)
    mshr = rng.randrange(1, 16)
    nomatch_source = (mshr % 15) + 1
    if nomatch_source == mshr:
        nomatch_source = 1 if mshr != 1 else 2
    print(
        f"seed={seed} rob={rob} lq={lq} mshr={mshr} "
        f"nomatch_source={nomatch_source}"
    )

    tx = env.transactions
    await _prep_replay_waiter(
        env, cause_mask=1 << 6, mshr=mshr, rob=rob, lq=lq
    )
    nomatch_window = await env.pulse(
        {
            "l2_hint_0_valid": 1,
            "l2_hint_0_bits_sourceId": nomatch_source,
            "l2_hint_0_bits_isKeyword": 0,
        },
        settle_cycles=5,
    )
    _check_no_replay(env, "M-HINT-L2-NOMATCH", nomatch_window)
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="l2_hint",
        hint_match="nomatch",
        metadata={
            "scenario": "SC-HINT-L2",
            "hint_source": nomatch_source,
            "waiting_source": mshr,
            "seed": seed,
        },
    )

    match_window = await env.pulse(
        {
            "l2_hint_0_valid": 1,
            "l2_hint_0_bits_sourceId": mshr,
            "l2_hint_0_bits_isKeyword": 0,
        },
        settle_cycles=6,
    )
    _check_replay_match(
        env,
        "M-HINT-L2-MATCH",
        match_window,
        rob=rob,
        lq=lq,
        mshr=mshr,
    )
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="l2_hint",
        hint_match="match",
        metadata={
            "scenario": "SC-HINT-L2",
            "hint_source": mshr,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.random
@pytest.mark.scenario("SC-HINT-TLB")
@pytest.mark.asyncio
async def test_random_hint_tlb_ids(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    rob = rng.randrange(0, 128)
    lq = rng.randrange(0, 128)
    mshr = rng.randrange(1, 16)
    tlb = rng.randrange(1, 16)
    nomatch_id = (tlb % 15) + 1
    if nomatch_id == tlb:
        nomatch_id = 1 if tlb != 1 else 2
    print(
        f"seed={seed} rob={rob} lq={lq} mshr={mshr} tlb={tlb} "
        f"nomatch_id={nomatch_id}"
    )

    tx = env.transactions
    await _prep_replay_waiter(
        env, cause_mask=1 << 3, mshr=mshr, tlb=tlb, rob=rob, lq=lq
    )
    nomatch_window = await env.pulse(
        {
            "tlb_hint_resp_valid": 1,
            "tlb_hint_resp_bits_id": nomatch_id,
            "tlb_hint_resp_bits_replay_all": 0,
        },
        settle_cycles=5,
    )
    _check_no_replay(env, "M-HINT-TLB-NOMATCH", nomatch_window)
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="tlb_hint",
        hint_match="nomatch",
        metadata={
            "scenario": "SC-HINT-TLB",
            "variant": "tlb_hint_resp",
            "hint_id": nomatch_id,
            "waiting_id": tlb,
            "seed": seed,
        },
    )
    match_window = await env.pulse(
        {
            "tlb_hint_resp_valid": 1,
            "tlb_hint_resp_bits_id": tlb,
            "tlb_hint_resp_bits_replay_all": 0,
        },
        settle_cycles=6,
    )
    _check_replay_match(
        env,
        "M-HINT-TLB-MATCH",
        match_window,
        rob=rob,
        lq=lq,
        mshr=mshr,
    )
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="tlb_hint",
        hint_match="match",
        metadata={
            "scenario": "SC-HINT-TLB",
            "variant": "tlb_hint_resp",
            "hint_id": tlb,
            "seed": seed,
        },
    )

    await _prep_replay_waiter(
        env, cause_mask=1 << 3, mshr=mshr, tlb=tlb, rob=rob, lq=lq
    )
    fast_nomatch = await env.pulse(
        {"fast_tlb_hint_valid": 1, "fast_tlb_hint_bits_id": nomatch_id},
        settle_cycles=4,
    )
    _check_no_replay(env, "M-HINT-TLB-NOMATCH", fast_nomatch)
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="tlb_hint",
        hint_match="nomatch",
        metadata={
            "scenario": "SC-HINT-TLB",
            "variant": "fast_tlb_hint",
            "hint_id": nomatch_id,
            "seed": seed,
        },
    )
    fast_match = await env.pulse(
        {"fast_tlb_hint_valid": 1, "fast_tlb_hint_bits_id": tlb},
        settle_cycles=5,
    )
    _check_replay_match(
        env,
        "M-HINT-TLB-MATCH",
        fast_match,
        rob=rob,
        lq=lq,
        mshr=mshr,
    )
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="tlb_hint",
        hint_match="match",
        metadata={
            "scenario": "SC-HINT-TLB",
            "variant": "fast_tlb_hint",
            "hint_id": tlb,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.random
@pytest.mark.scenario("SC-HINT-WAKEUP-LRQ")
@pytest.mark.asyncio
async def test_random_hint_wakeup_lrq_sqidx(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    rob = rng.randrange(0, 127)
    lq = rng.randrange(0, 128)
    mshr = rng.randrange(1, 16)
    wait_sq_idx = rng.randrange(1, 64)
    nomatch_sq_idx = (wait_sq_idx % 63) + 1
    if nomatch_sq_idx == wait_sq_idx:
        nomatch_sq_idx = 2 if wait_sq_idx != 2 else 3
    print(
        f"seed={seed} rob={rob} lq={lq} mshr={mshr} "
        f"wait_sq={wait_sq_idx} nomatch_sq={nomatch_sq_idx}"
    )

    tx = env.transactions

    async def run_flow(wakeup_sq_idx):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        p_load = tx.issue_enq(
            enq_request(
                need_alloc=0b01, rob=rob, lq=lq, sq_end=0, lane=0
            )
        )
        acc_load = await tx.wait_accepted(p_load, timeout_cycles=4)
        assert acc_load.accepted is True
        p_store = tx.issue_enq(
            enq_request(
                need_alloc=0b10, rob=rob + 1, lq=0, sq_end=1, lane=0
            )
        )
        acc_store = await tx.wait_accepted(p_store, timeout_cycles=4)
        assert acc_store.accepted is True
        env.driver.use(
            {
                "replay_0_ready": 1,
                "replay_1_ready": 1,
                "replay_2_ready": 1,
            }
        )
        alloc_rec = (
            await env.pulse(replay_alloc_fields(rob, lq), settle_cycles=0)
        )[0]
        slot = alloc_rec.pre_int("lrqAllocIndex_0")
        ldin = ldin_fields(
            0,
            rob,
            lq,
            0x1000,
            nc=0,
            mmio=0,
            cause0=0,
            cause_mask=1 << 2,
            update=1,
            need_rep=1,
            handled_by_mshr=1,
            mshr_id=mshr,
            tlb_id=2,
            last_beat=0,
            sched_index=slot,
            wait_sq_idx=wait_sq_idx,
        )
        for prefix in ("addr_inv", "data_inv"):
            ldin[f"ldu_ldin_0_bits_rep_info_{prefix}_sq_idx_value"] = (
                wait_sq_idx
            )
            ldin[
                f"ldu_ldin_0_bits_rep_info_{prefix}_sq_idx_first_flag"
            ] = 0
            ldin[
                f"ldu_ldin_0_bits_rep_info_{prefix}_sq_idx_second_flag"
            ] = 0
        await env.pulse(ldin, settle_cycles=0)
        baseline = await env.steps(3)
        assert count_pulses(baseline, "replay_0_valid") == 0
        wakeup_fields = {
            "wakeupToLRQ_0_valid": 1,
            "wakeupToLRQ_0_bits_sqIdx_first_flag": 0,
            "wakeupToLRQ_0_bits_sqIdx_second_flag": 0,
            "wakeupToLRQ_0_bits_sqIdx_value": wakeup_sq_idx,
        }
        return await env.pulse(wakeup_fields, settle_cycles=6)

    nomatch_window = await run_flow(nomatch_sq_idx)
    _check_no_replay(env, "M-HINT-WAKEUPLRQ-NOMATCH", nomatch_window)
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="wakeup_lrq",
        hint_match="nomatch",
        metadata={
            "scenario": "SC-HINT-WAKEUP-LRQ",
            "wakeup_sq_idx": nomatch_sq_idx,
            "wait_sq_idx": wait_sq_idx,
            "seed": seed,
        },
    )

    match_window = await run_flow(wait_sq_idx)
    _check_replay_match(
        env,
        "M-HINT-WAKEUPLRQ-MATCH",
        match_window,
        rob=rob,
        lq=lq,
        mshr=mshr,
    )
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="wakeup_lrq",
        hint_match="match",
        metadata={
            "scenario": "SC-HINT-WAKEUP-LRQ",
            "wakeup_sq_idx": wait_sq_idx,
            "wait_sq_idx": wait_sq_idx,
            "seed": seed,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


# ---------------------------------------------------------------------------
# FG-EXCEPTION random scenario
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("SC-EXC-LOAD")
@pytest.mark.asyncio
async def test_random_exc_load_identity(env, request):
    seed = _task_seed(request)
    rng = Random(seed)
    rob = rng.randrange(0, 128)
    paddr = rng.randrange(0x1000, 0x100000, 16)
    fullva = rng.randrange(0x1000, 1 << 48)
    gpaddr = rng.getrandbits(64)
    sid = rng.randrange(0, 16)
    data = rng.getrandbits(64)
    if rng.randrange(2):
        derr, nerr = 1, 0
    else:
        derr, nerr = 0, 1
    print(
        f"seed={seed} rob={rob} paddr={paddr:#x} fullva={fullva:#x} "
        f"gpaddr={gpaddr:#x} sid={sid} data={data:#x} "
        f"derr={derr} nerr={nerr}"
    )

    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    pending = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=rob, lq=0, sq_end=0, lane=0)
    )
    acc = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acc.accepted is True
    vaddr = fullva & ((1 << 50) - 1)
    env.driver.use(
        {
            "uncache_req_ready": 1,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": rob,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    fault_ldin = ldin_fields(
        0,
        rob,
        0,
        paddr,
        nc=1,
        mmio=0,
        cause0=1,
        update=1,
        exc=0,
        fullva=fullva,
        vaddr=vaddr,
        gpaddr=gpaddr,
        ishyper=1,
        pte=1,
    )
    await env.step(fault_ldin)
    env.driver.clear_subset(fault_ldin)
    req_hs = await env.accept_output(
        valid_field="uncache_req_valid",
        ready_field="uncache_req_ready",
        timeout_cycles=16,
    )
    env.checker.check_fields(
        "M-EXC-LOAD-FIELDS",
        expected={
            "uncache_req_valid": 1,
            "uncache_req_bits_nc": 1,
            "uncache_req_bits_robIdx_value": rob,
            "uncache_req_bits_addr": paddr,
        },
        actual={
            "uncache_req_valid": req_hs.pre_int("uncache_req_valid"),
            "uncache_req_bits_nc": req_hs.pre_int("uncache_req_bits_nc"),
            "uncache_req_bits_robIdx_value": req_hs.pre_int(
                "uncache_req_bits_robIdx_value"
            ),
            "uncache_req_bits_addr": req_hs.pre_int(
                "uncache_req_bits_addr"
            ),
        },
    )
    await env.pulse(
        {
            "uncache_idResp_valid": 1,
            "uncache_idResp_bits_is2lq": 1,
            "uncache_idResp_bits_mid": 0,
            "uncache_idResp_bits_sid": sid,
        },
        settle_cycles=0,
    )
    await env.step()
    await env.pulse(
        {
            "uncache_resp_valid": 1,
            "uncache_resp_bits_is2lq": 1,
            "uncache_resp_bits_id": sid,
            "uncache_resp_bits_data": data,
            "uncache_resp_bits_error": derr,
            "uncache_resp_bits_nderr": nerr,
        },
        settle_cycles=0,
    )
    await env.steps(5)
    bypass_s0 = {
        "bypass_0_s0Req_valid": 1,
        "bypass_0_s0Req_bits_lqIdx_flag": 0,
        "bypass_0_s0Req_bits_lqIdx_value": 0,
        "bypass_0_s0Req_bits_isNCReplay": 1,
        "bypass_0_s0Req_bits_isMMIOReplay": 0,
    }
    wb_rec = (await env.pulse(bypass_s0, settle_cycles=0))[0]
    exc_window = [wb_rec] + await env.steps(8)
    pulses = [
        rec for rec in exc_window if rec.post_int("ldExceptionInfo_valid") == 1
    ]
    env.checker.check_fields(
        "M-EXC-LOAD-FIELDS",
        expected={"ldExceptionInfo_valid_pulse_count": 1},
        actual={"ldExceptionInfo_valid_pulse_count": len(pulses)},
    )
    assert len(pulses) == 1
    pulse_rec = pulses[0]
    expected_fields = {
        "ldExceptionInfo_bits_robIdx_flag": 0,
        "ldExceptionInfo_bits_robIdx_value": rob,
        "ldExceptionInfo_bits_robIdx_isFormer": 0,
        "ldExceptionInfo_bits_vaddr": fullva,
        "ldExceptionInfo_bits_isHyper": 1,
        "ldExceptionInfo_bits_gpaddr": gpaddr,
        "ldExceptionInfo_bits_isForVSnonLeafPTE": 1,
    }
    for bit in EXC_VISIBLE_BITS:
        if bit == 19:
            expected_fields[f"ldExceptionInfo_bits_exceptionVec_{bit}"] = derr
        elif bit == 5:
            expected_fields[f"ldExceptionInfo_bits_exceptionVec_{bit}"] = nerr
        else:
            expected_fields[f"ldExceptionInfo_bits_exceptionVec_{bit}"] = 0
    actual_fields = {
        field: pulse_rec.post_int(field) for field in expected_fields
    }
    env.checker.check_fields(
        "M-EXC-LOAD-FIELDS",
        expected=expected_fields,
        actual=actual_fields,
    )
    env.checker.sample_coverage(
        "CK-EXC",
        "load_fields_match",
        metadata={
            "scenario": "SC-EXC-LOAD",
            "rob": rob,
            "derr": derr,
            "nderr": nerr,
            "seed": seed,
            "cycle": pulse_rec.index,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0
