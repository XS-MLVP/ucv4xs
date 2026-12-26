"""Pytest-collected scenario entry templates for FG-STATUS (hint/wakeup matching and performance counters).

Each test node is statically marked with @pytest.mark.scenario(<scenario id>)
and records its requirement, legal stimulus, independent expected result,
oracle and bounded completion obligation from
ut_project/docs/spec/verification/LsqWrapper.md.

These are TEMPLATES ONLY for this stage. Every body keeps the explicit
placeholder `assert False, "Not implemented"` so an unimplemented scenario
can never accidentally PASS; these failures are not DUT evidence. The
implemented SC-ENQ-GATE-STORE case lives in test_basic_api.py.
"""

from __future__ import annotations

import pytest

from ut_project.tests._batch_helpers import (
    WATCH_RESPONSE_CHANNELS,
    count_pulses,
    enq_request,
    ldin_fields,
    rar_query_fields,
    replay_alloc_fields,
    sta_fields,
    std_fields,
)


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


def _replay_counts(window):
    return {
        f"replay_{lane}_valid_pulse_count": count_pulses(
            window, f"replay_{lane}_valid"
        )
        for lane in range(3)
    }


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
    env.checker.check_fields(
        matrix_id, expected=expected, actual=_replay_counts(window)
    )


async def _rar_query(env, *, rob: int, lq: int, paddr: int, lane: int = 0):
    fields = rar_query_fields(lane, rob, lq, paddr)
    rec = await env.step(fields)
    env.driver.clear_subset(fields)
    window = [rec] + await env.steps(3)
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
    return ready, len(hits), nuke

@pytest.mark.scenario("SC-HINT-RELEASE")
@pytest.mark.asyncio
async def test_sc_hint_release(env):
    """SC-HINT-RELEASE (requirement FC-HINT-WAKE).

    Legal stimulus:
    使一笔在途 Load 等待在 io_release_bits_paddr 对应地址上；外部在 io_release_valid=1 时送匹配地址，另做不匹配地址对照；观察后续 replay/uncache/完成状态

    Independent expected:
    匹配地址使对应 Load 获得允许进展；不匹配地址不解锁无关 Load

    Oracle:
    独立地址匹配账本加设计规格 FC-HINT-WAKE（inferred）

    Completion obligation:
    匹配输入有界产生允许进展且不匹配无效果；精确延迟保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    inflight_rob = 6
    followup_rob = 5
    inflight_lq = 1
    followup_lq = 2
    load_paddr = 0x1000

    async def run_flow(release_paddr):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        ready_a, count_a, nuke_a = await _rar_query(
            env, rob=inflight_rob, lq=inflight_lq, paddr=load_paddr
        )
        await env.pulse(
            {"release_valid": 1, "release_bits_paddr": release_paddr},
            settle_cycles=2,
        )
        ready_b, count_b, nuke_b = await _rar_query(
            env, rob=followup_rob, lq=followup_lq, paddr=load_paddr
        )
        return {
            "inflight_query_ready": ready_a,
            "inflight_resp_valid_pulse_count": count_a,
            "inflight_resp_nuke": nuke_a,
            "followup_query_ready": ready_b,
            "followup_resp_valid_pulse_count": count_b,
            "followup_resp_nuke": nuke_b,
        }

    # Matching release address sets the released state of the in-flight Load,
    # so the same-line follow-up query observes nuke=1.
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
        metadata={"scenario": "SC-HINT-RELEASE", **match_actual},
    )

    # Non-matching release address must not mark the unrelated Load released.
    nomatch_actual = await run_flow(0x2000)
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
        metadata={"scenario": "SC-HINT-RELEASE", **nomatch_actual},
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-HINT-LOADWAKEUP")
@pytest.mark.asyncio
async def test_sc_hint_loadwakeup(env):
    """SC-HINT-LOADWAKEUP (requirement FC-HINT-WAKE).

    Legal stimulus:
    使在途 Load 等待某 mshrId；外部在 io_loadWakeup_l_valid=1 时送匹配 mshrId，另送不匹配 mshrId 对照

    Independent expected:
    匹配 mshrId 使对应 Load 获得允许进展；不匹配不解锁无关 Load

    Oracle:
    独立 mshr 匹配账本加设计规格 FC-HINT-WAKE（inferred）

    Completion obligation:
    匹配有界进展且不匹配无效果；规则与延迟保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    rob = 7
    lq = 0
    mshr = 5
    await _prep_replay_waiter(env, cause_mask=1 << 6, mshr=mshr)

    nomatch_window = await env.pulse(
        {"loadWakeup_0_valid": 1, "loadWakeup_0_bits_mshrId": 6},
        settle_cycles=5,
    )
    _check_no_replay(env, "M-HINT-WAKEUP-NOMATCH", nomatch_window)
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="load_wakeup",
        hint_match="nomatch",
        metadata={
            "scenario": "SC-HINT-LOADWAKEUP",
            "hint_mshr": 6,
            "waiting_mshr": mshr,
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
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-HINT-L2")
@pytest.mark.asyncio
async def test_sc_hint_l2(env):
    """SC-HINT-L2 (requirement FC-HINT-WAKE).

    Legal stimulus:
    对在途 Load 注入 io_l2_hint_l_valid=1 且 sourceId/isKeyword 匹配或故意不匹配的 hint，观察后续 replay/uncache/完成状态

    Independent expected:
    匹配 hint 产生允许的进展或取消；不匹配 sourceId 不影响无关 Load

    Oracle:
    独立 hint 匹配账本加设计规格 FC-HINT-WAKE（inferred）

    Completion obligation:
    匹配有界效果且不匹配无效果；精确规则与优先级保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    rob = 7
    lq = 0
    mshr = 5
    await _prep_replay_waiter(
        env, cause_mask=1 << 6, mshr=mshr, last_beat=0
    )

    nomatch_window = await env.pulse(
        {
            "l2_hint_0_valid": 1,
            "l2_hint_0_bits_sourceId": 6,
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
            "hint_source": 6,
            "waiting_source": mshr,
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
        metadata={"scenario": "SC-HINT-L2", "hint_source": mshr},
    )

    # Exercise the isKeyword variation with a fresh in-flight Load: sourceId
    # matches, while keyword differs from the recorded last-beat state.
    await _prep_replay_waiter(
        env, cause_mask=1 << 6, mshr=mshr, last_beat=0
    )
    keyword_window = await env.pulse(
        {
            "l2_hint_0_valid": 1,
            "l2_hint_0_bits_sourceId": mshr,
            "l2_hint_0_bits_isKeyword": 1,
        },
        settle_cycles=6,
    )
    _check_replay_match(
        env,
        "M-HINT-L2-MATCH",
        keyword_window,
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
            "isKeyword": 1,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-HINT-TLB")
@pytest.mark.asyncio
async def test_sc_hint_tlb(env):
    """SC-HINT-TLB (requirement FC-HINT-WAKE).

    Legal stimulus:
    对在途 Load 注入 io_tlb_hint_resp_valid 与 id/replay_all 匹配或不匹配，以及 io_fast_tlb_hint_valid 与 id 匹配或不匹配，观察后续行为

    Independent expected:
    匹配 id 的 tlb hint 产生允许的 replay 或 refill 进展；不匹配 id 不影响无关 Load

    Oracle:
    独立 tlb 匹配账本加设计规格 FC-HINT-WAKE（inferred）

    Completion obligation:
    匹配有界进展且不匹配无效果；精确规则保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    rob = 7
    lq = 0
    mshr = 5
    tlb = 2

    # Slow tlb_hint_resp path: non-matching id must not unlock the Load;
    # matching id must produce the waiting replay.
    await _prep_replay_waiter(env, cause_mask=1 << 3, mshr=mshr, tlb=tlb)
    nomatch_window = await env.pulse(
        {
            "tlb_hint_resp_valid": 1,
            "tlb_hint_resp_bits_id": 3,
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
            "hint_id": 3,
            "waiting_id": tlb,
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
        },
    )

    # Fast tlb hint path: mismatch ignored, match delivers replay.
    await _prep_replay_waiter(env, cause_mask=1 << 3, mshr=mshr, tlb=tlb)
    fast_nomatch = await env.pulse(
        {"fast_tlb_hint_valid": 1, "fast_tlb_hint_bits_id": 3},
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
            "hint_id": 3,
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
        },
    )

    # replay_all=1 on tlb_hint_resp must also release the waiting Load even
    # when the explicit id differs.
    await _prep_replay_waiter(env, cause_mask=1 << 3, mshr=mshr, tlb=tlb)
    replay_all_window = await env.pulse(
        {
            "tlb_hint_resp_valid": 1,
            "tlb_hint_resp_bits_id": 7,
            "tlb_hint_resp_bits_replay_all": 1,
        },
        settle_cycles=6,
    )
    _check_replay_match(
        env,
        "M-HINT-TLB-MATCH",
        replay_all_window,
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
            "variant": "tlb_hint_replay_all",
            "hint_id": 7,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-HINT-WAKEUP-LRQ")
@pytest.mark.asyncio
async def test_sc_hint_wakeup_lrq(env):
    """SC-HINT-WAKEUP-LRQ (requirement FC-HINT-WAKE).

    Legal stimulus:
    使在途 Load 等待某 waitSqIdx；外部在 io_wakeupToLRQ_l_valid=1 时送匹配 sqIdx 双 flag/value，另送不匹配 sqIdx 对照

    Independent expected:
    匹配 sqIdx 使对应 Load 获得允许进展；不匹配不解锁无关 Load；wakeupToLRQCancel 无端口不驱动

    Oracle:
    独立 sqIdx 匹配账本加设计规格 FC-HINT-WAKE（inferred）

    Completion obligation:
    匹配有界进展且不匹配无效果；wakeupToLRQCancel 保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    rob = 7
    lq = 0
    mshr = 5

    async def run_flow(wakeup_sq_idx):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        p_load = tx.issue_enq(
            enq_request(need_alloc=0b01, rob=rob, lq=lq, sq_end=0, lane=0)
        )
        acc_load = await tx.wait_accepted(p_load, timeout_cycles=4)
        assert acc_load.accepted is True
        p_store = tx.issue_enq(
            enq_request(need_alloc=0b10, rob=rob + 1, lq=0, sq_end=1, lane=0)
        )
        acc_store = await tx.wait_accepted(p_store, timeout_cycles=4)
        assert acc_store.accepted is True
        env.driver.use(
            {"replay_0_ready": 1, "replay_1_ready": 1, "replay_2_ready": 1}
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
            wait_sq_idx=1,
        )
        # Cause-2/4 waiters carry the pending Store's sqIdx in rep_info;
        # both address and data invalidate sqIdx fields track waitSqIdx=1.
        for prefix in ("addr_inv", "data_inv"):
            ldin[f"ldu_ldin_0_bits_rep_info_{prefix}_sq_idx_value"] = 1
            ldin[f"ldu_ldin_0_bits_rep_info_{prefix}_sq_idx_first_flag"] = 0
            ldin[f"ldu_ldin_0_bits_rep_info_{prefix}_sq_idx_second_flag"] = 0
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

    nomatch_window = await run_flow(2)
    _check_no_replay(env, "M-HINT-WAKEUPLRQ-NOMATCH", nomatch_window)
    env.checker.sample_coverage(
        "CK-HINT-WAKE",
        hint_kind="wakeup_lrq",
        hint_match="nomatch",
        metadata={
            "scenario": "SC-HINT-WAKEUP-LRQ",
            "wakeup_sq_idx": 2,
            "wait_sq_idx": 1,
        },
    )

    match_window = await run_flow(1)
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
            "wakeup_sq_idx": 1,
            "wait_sq_idx": 1,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-PERF-PIPELINE")
@pytest.mark.asyncio
async def test_sc_perf_pipeline(env):
    """SC-PERF-PIPELINE (requirement FC-PERF).

    Legal stimulus:
    先以合法活动填充 perf 流水，再在拍间施加 io_reset=1 并在一个周期内改变输入引脚，观察 io_perf_0..38_value 是否被异步清零或组合跟随

    Independent expected:
    io_perf_0..38_value 只在时钟沿寄存更新，不被 reset 异步清零，也不随 mid-cycle 输入组合跳变；精确事件计数与 reset 后保持值待确认

    Oracle:
    设计规格 FC-PERF 与 LsqWrapper.sv 1427-1504 寄存属性（inferred/open）

    Completion obligation:
    寄存与无异步清零属性在成对观察中成立；事件定义与保持值保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    p_load = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=7, lq=0, sq_end=0, lane=0)
    )
    acc_load = await tx.wait_accepted(p_load, timeout_cycles=4)
    assert acc_load.accepted is True
    p_store = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=8, lq=0, sq_end=1, lane=0)
    )
    acc_store = await tx.wait_accepted(p_store, timeout_cycles=4)
    assert acc_store.accepted is True
    await env.pulse(sta_fields(0, 0, 8, 0x1000), settle_cycles=0)
    await env.pulse(std_fields(0, 0, 0x1122334455667788), settle_cycles=0)
    await env.pulse(
        ldin_fields(0, 7, 0, 0x1000, nc=0, mmio=0, cause0=0, update=1),
        settle_cycles=0,
    )
    await env.steps(4)

    def perf_snapshot():
        snap = env.ports.sample_output_ints()
        return {f"perf_{i}_value": snap[f"perf_{i}_value"] for i in range(39)}

    base = perf_snapshot()
    # Legal activity must have populated at least one perf register for the
    # paired interval observations below to be meaningful.
    assert any(value != 0 for value in base.values())

    mid_inputs = {
        "enq_req_0_valid": 1,
        "enq_req_0_bits_uop_robIdx_flag": 0,
        "enq_req_0_bits_uop_robIdx_value": 9,
        "enq_req_0_bits_uop_robIdx_isFormer": 0,
        "enq_req_0_bits_uop_numLsElem": 1,
        "enq_req_0_bits_reqEndPtr_sqIdx_first_flag": 0,
        "enq_req_0_bits_reqEndPtr_sqIdx_second_flag": 0,
        "enq_req_0_bits_reqEndPtr_sqIdx_value": 0,
        "enq_req_0_bits_reqStartPtr_lqIdx_flag": 0,
        "enq_req_0_bits_reqStartPtr_lqIdx_value": 1,
        "enq_needAlloc_0": 0b01,
    }
    env.driver.use(mid_inputs)
    mid = perf_snapshot()
    env.checker.check_fields(
        "M-PERF-REG-NO-COMB", expected=base, actual=mid
    )
    env.driver.clear()
    env.driver.use({"reset": 1})
    async_snap = perf_snapshot()
    env.checker.check_fields(
        "M-PERF-REG-NO-ASYNC-CLEAR", expected=base, actual=async_snap
    )

    edge = await env.step()
    retained = {k: base[k] for k in base if base[k] != 0}
    env.checker.check_fields(
        "M-PERF-REG-NO-ASYNC-CLEAR",
        expected=retained,
        actual={k: edge.post_int(k) for k in retained},
    )
    env.checker.sample_coverage(
        "CK-PERF",
        "no_comb_change",
        metadata={"scenario": "SC-PERF-PIPELINE", "changed_fields": 0},
    )
    env.checker.sample_coverage(
        "CK-PERF",
        "no_async_clear",
        metadata={
            "scenario": "SC-PERF-PIPELINE",
            "nonzero_before_reset": len(retained),
        },
    )

    env.driver.clear()
    await env.steps(2)
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0
