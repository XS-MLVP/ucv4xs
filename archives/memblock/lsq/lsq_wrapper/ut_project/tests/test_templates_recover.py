"""Pytest-collected scenario entry templates for FG-RECOVER (redirect recovery and reset).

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
    replay_alloc_fields,
    sta_fields,
    std_fields,
    uncache_ldin,
)


SPUR_FIELDS = (
    "uncache_req_valid",
    "mmioStout_valid",
    "cmoOpReq_valid",
    "sbuffer_req_0_valid",
    "sbuffer_req_1_valid",
    "ldExceptionInfo_valid",
    "stExceptionInfo_valid",
    "mdpTrain_valid",
    "nuke_rollback_0_valid",
    "nuke_rollback_1_valid",
    "nack_rollback_0_valid",
    "replay_0_valid",
    "replay_1_valid",
    "replay_2_valid",
    "toLsqEnqCtrl_lqDeq_valid",
    "toLsqEnqCtrl_sqDeq_valid",
)


def _spur_counts(records) -> dict[str, int]:
    return {
        field: sum(1 for rec in records if rec.post_int(field) == 1)
        for field in SPUR_FIELDS
    }


def _spur_total(records) -> int:
    return sum(_spur_counts(records).values())


def _redir_fields(rob_value: int, *, level: int = 0) -> dict[str, int]:
    return {
        "brqRedirect_valid": 1,
        "brqRedirect_bits_level": level,
        "brqRedirect_bits_robIdx_flag": 0,
        "brqRedirect_bits_robIdx_value": rob_value,
        "brqRedirect_bits_robIdx_isFormer": 0,
    }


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


async def _enq_load(env, rob: int, lq: int) -> bool:
    pending = env.transactions.issue_enq(
        enq_request(need_alloc=0b01, rob=rob, lq=lq, sq_end=0, lane=0)
    )
    acceptance = await env.transactions.wait_accepted(
        pending, timeout_cycles=4
    )
    return acceptance.accepted is True


async def _enq_store(env, rob: int, sq_end: int) -> bool:
    pending = env.transactions.issue_enq(
        enq_request(need_alloc=0b10, rob=rob, lq=0, sq_end=sq_end, lane=0)
    )
    acceptance = await env.transactions.wait_accepted(
        pending, timeout_cycles=4
    )
    return acceptance.accepted is True


@pytest.mark.scenario("SC-REDIR-PARTIAL")
@pytest.mark.asyncio
async def test_sc_redir_partial(env):
    """SC-REDIR-PARTIAL (requirement FC-REDIR).

    Legal stimulus:
    建立多笔在途 Load/Store，其中部分较老事务已完成、部分年轻后缀可取消；ROB 在 io_brqRedirect_valid=1 的 posedge 送 level 与 robIdx(flag,value,isFormer)；随后每拍观察 io_nuke_rollback_0/1_*、io_nack_rollback_0_*、io_toLsqEnqCtrl_* 与后续完成

    Independent expected:
    受影响年轻后缀被取消且不产生幽灵完成或写回；未受影响老事务继续正确完成；nuke/nack rollback 可见字段与独立账本匹配；redirect 指针与 recoverStall 指向一致恢复位置

    Oracle:
    独立 ROB/队列账本与取消规则加设计规格 FC-REDIR（inferred）

    Completion obligation:
    redirect 后有限窗口内受影响事务结清、恢复指针稳定、无幽灵完成；裁剪字段保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions

    # Flow 1: partial redirect cancels the younger Load/Store suffix and
    # exposes consistent redirect/recovery pointers.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    enq = {
        "load7": await _enq_load(env, 7, 0),
        "load8": await _enq_load(env, 8, 1),
        "store9": await _enq_store(env, 9, 1),
        "store10": await _enq_store(env, 10, 2),
    }
    assert all(enq.values())
    cancel_window = await env.pulse(_redir_fields(7, level=0), settle_cycles=8)
    lq_redir_hits = [
        r
        for r in cancel_window
        if r.post_int("toLsqEnqCtrl_lqRedirectPtr_valid") == 1
    ]
    sq_redir_hits = [
        r
        for r in cancel_window
        if r.post_int("toLsqEnqCtrl_sqRedirectPtr_valid") == 1
    ]
    lq_redir = lq_redir_hits[0] if lq_redir_hits else None
    sq_redir = sq_redir_hits[0] if sq_redir_hits else None
    cancel_ghost = sum(
        count_pulses(cancel_window, field)
        for field in (
            "nuke_rollback_0_valid",
            "nuke_rollback_1_valid",
            "nack_rollback_0_valid",
            "mdpTrain_valid",
            "sbuffer_req_0_valid",
            "sbuffer_req_1_valid",
            "toLsqEnqCtrl_lqDeq_valid",
            "toLsqEnqCtrl_sqDeq_valid",
        )
    )
    cancel_end = cancel_window[-1]
    env.checker.check_fields(
        "M-REDIR-PARTIAL-CANCEL",
        expected={
            "lq_redirectPtr_valid_pulse_count": 1,
            "lq_redirectPtr_value": 1,
            "sq_redirectPtr_valid_pulse_count": 1,
            "sq_redirectPtr_value": 0,
            "post_redirect_sqEmpty": 1,
            "post_redirect_lqDeqPtr": 0,
            "post_redirect_sqDeqPtr": 0,
            "ghost_completion_write_rollback_pulse_count": 0,
        },
        actual={
            "lq_redirectPtr_valid_pulse_count": len(lq_redir_hits),
            "lq_redirectPtr_value": (
                lq_redir.post_int("toLsqEnqCtrl_lqRedirectPtr_bits_value")
                if lq_redir is not None
                else -1
            ),
            "sq_redirectPtr_valid_pulse_count": len(sq_redir_hits),
            "sq_redirectPtr_value": (
                sq_redir.post_int("toLsqEnqCtrl_sqRedirectPtr_bits_value")
                if sq_redir is not None
                else -1
            ),
            "post_redirect_sqEmpty": cancel_end.post_int("sqEmpty"),
            "post_redirect_lqDeqPtr": cancel_end.post_int("lqDeqPtr_value"),
            "post_redirect_sqDeqPtr": cancel_end.post_int("sqDeqPtr_value"),
            "ghost_completion_write_rollback_pulse_count": cancel_ghost,
        },
    )
    assert len(lq_redir_hits) == 1 and len(sq_redir_hits) == 1
    assert cancel_ghost == 0
    env.checker.sample_coverage(
        "CK-REDIR",
        "partial_cancel_no_ghost",
        metadata={
            "scenario": "SC-REDIR-PARTIAL",
            "lq_redirectPtr": 1,
            "sq_redirectPtr": 0,
        },
    )

    lq_recover_pulses = count_pulses(
        cancel_window, "toLsqEnqCtrl_lqRecoverStall"
    )
    sq_recover_pulses = count_pulses(
        cancel_window, "toLsqEnqCtrl_sqRecoverStall"
    )
    env.checker.check_fields(
        "M-REDIR-RECOVER-PTR",
        expected={
            "lq_redirectPtr_valid_pulse_count": 1,
            "lq_redirectPtr_bits_flag": 0,
            "lq_redirectPtr_value": 1,
            "sq_redirectPtr_valid_pulse_count": 1,
            "sq_redirectPtr_bits_first_flag": 0,
            "sq_redirectPtr_bits_second_flag": 0,
            "sq_redirectPtr_value": 0,
            "lqRecoverStall_seen": 1,
            "sqRecoverStall_seen": 1,
            "recoverStall_deasserted_at_window_end": 1,
        },
        actual={
            "lq_redirectPtr_valid_pulse_count": len(lq_redir_hits),
            "lq_redirectPtr_bits_flag": (
                lq_redir.post_int("toLsqEnqCtrl_lqRedirectPtr_bits_flag")
                if lq_redir is not None
                else -1
            ),
            "lq_redirectPtr_value": (
                lq_redir.post_int("toLsqEnqCtrl_lqRedirectPtr_bits_value")
                if lq_redir is not None
                else -1
            ),
            "sq_redirectPtr_valid_pulse_count": len(sq_redir_hits),
            "sq_redirectPtr_bits_first_flag": (
                sq_redir.post_int(
                    "toLsqEnqCtrl_sqRedirectPtr_bits_first_flag"
                )
                if sq_redir is not None
                else -1
            ),
            "sq_redirectPtr_bits_second_flag": (
                sq_redir.post_int(
                    "toLsqEnqCtrl_sqRedirectPtr_bits_second_flag"
                )
                if sq_redir is not None
                else -1
            ),
            "sq_redirectPtr_value": (
                sq_redir.post_int("toLsqEnqCtrl_sqRedirectPtr_bits_value")
                if sq_redir is not None
                else -1
            ),
            "lqRecoverStall_seen": int(lq_recover_pulses > 0),
            "sqRecoverStall_seen": int(sq_recover_pulses > 0),
            "recoverStall_deasserted_at_window_end": int(
                cancel_end.post_int("toLsqEnqCtrl_lqRecoverStall") == 0
                and cancel_end.post_int("toLsqEnqCtrl_sqRecoverStall") == 0
            ),
        },
    )
    assert lq_recover_pulses > 0 and sq_recover_pulses > 0
    assert cancel_end.post_int("toLsqEnqCtrl_lqRecoverStall") == 0
    assert cancel_end.post_int("toLsqEnqCtrl_sqRecoverStall") == 0
    env.checker.sample_coverage(
        "CK-REDIR",
        "recover_ptr_consistent",
        metadata={
            "scenario": "SC-REDIR-PARTIAL",
            "recover_lq_pulses": lq_recover_pulses,
            "recover_sq_pulses": sq_recover_pulses,
        },
    )

    # Flow 2: an older Load completes before redirect; a preserved Load still
    # completes after redirect while younger Stores are cancelled.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    assert await _enq_load(env, 7, 0)
    assert await _enq_load(env, 8, 1)
    assert await _enq_store(env, 9, 1)
    assert await _enq_store(env, 10, 2)
    alloc0 = (
        await env.pulse(replay_alloc_fields(7, 0), settle_cycles=0)
    )[0]
    slot0 = alloc0.pre_int("lrqAllocIndex_0")
    alloc1 = (
        await env.pulse(replay_alloc_fields(8, 1), settle_cycles=0)
    )[0]
    slot1 = alloc1.pre_int("lrqAllocIndex_0")
    ld0 = ldin_fields(
        0, 7, 0, 0x1000, nc=0, mmio=0, cause0=0, update=1,
        need_rep=0, sched_index=slot0,
    )
    lr0 = await env.step(ld0)
    env.driver.clear_subset(ld0)
    complete0 = [lr0] + await env.steps(8)
    ptr_before_redirect = complete0[-1].post_int("lqDeqPtr_value")
    deq_before_redirect = count_pulses(
        complete0, "toLsqEnqCtrl_lqDeq_valid"
    )

    retain_window = await env.pulse(_redir_fields(8, level=0), settle_cycles=8)
    lq_redir2_hits = [
        r
        for r in retain_window
        if r.post_int("toLsqEnqCtrl_lqRedirectPtr_valid") == 1
    ]
    sq_redir2_hits = [
        r
        for r in retain_window
        if r.post_int("toLsqEnqCtrl_sqRedirectPtr_valid") == 1
    ]
    lq_redir2 = lq_redir2_hits[0] if lq_redir2_hits else None
    sq_redir2 = sq_redir2_hits[0] if sq_redir2_hits else None
    ptr_after_redirect = retain_window[-1].post_int("lqDeqPtr_value")
    retain_ghost = sum(
        count_pulses(retain_window, field)
        for field in (
            "nuke_rollback_0_valid",
            "nuke_rollback_1_valid",
            "nack_rollback_0_valid",
            "mdpTrain_valid",
            "sbuffer_req_0_valid",
            "sbuffer_req_1_valid",
            "toLsqEnqCtrl_lqDeq_valid",
            "toLsqEnqCtrl_sqDeq_valid",
        )
    )

    ld1 = ldin_fields(
        0, 8, 1, 0x2000, nc=0, mmio=0, cause0=0, update=1,
        need_rep=0, sched_index=slot1,
    )
    lr1 = await env.step(ld1)
    env.driver.clear_subset(ld1)
    complete1 = [lr1] + await env.steps(8)
    ptr_after_completion = complete1[-1].post_int("lqDeqPtr_value")
    deq_after_completion = count_pulses(
        complete1, "toLsqEnqCtrl_lqDeq_valid"
    )
    returned_hits = [
        r
        for r in complete1
        if r.post_int("lrqCreditUpdate_returned") != 0
    ]
    returned_value = (
        returned_hits[0].post_int("lrqCreditUpdate_returned")
        if returned_hits
        else -1
    )
    env.checker.check_fields(
        "M-REDIR-PARTIAL-RETAIN",
        expected={
            "older_load_completed_lqDeqPtr": 1,
            "older_load_lqDeq_valid_pulse_count": 1,
            "after_redirect_lqDeqPtr": 1,
            "after_redirect_lqRedirectPtr_value": 2,
            "after_redirect_sqRedirectPtr_value": 0,
            "preserved_younger_load_completion_lqDeqPtr": 2,
            "preserved_younger_load_lqDeq_valid_pulse_count": 1,
            "preserved_younger_load_returned_credit": 1,
            "redirect_ghost_pulse_count": 0,
        },
        actual={
            "older_load_completed_lqDeqPtr": ptr_before_redirect,
            "older_load_lqDeq_valid_pulse_count": deq_before_redirect,
            "after_redirect_lqDeqPtr": ptr_after_redirect,
            "after_redirect_lqRedirectPtr_value": (
                lq_redir2.post_int("toLsqEnqCtrl_lqRedirectPtr_bits_value")
                if lq_redir2 is not None
                else -1
            ),
            "after_redirect_sqRedirectPtr_value": (
                sq_redir2.post_int("toLsqEnqCtrl_sqRedirectPtr_bits_value")
                if sq_redir2 is not None
                else -1
            ),
            "preserved_younger_load_completion_lqDeqPtr": ptr_after_completion,
            "preserved_younger_load_lqDeq_valid_pulse_count": deq_after_completion,
            "preserved_younger_load_returned_credit": returned_value,
            "redirect_ghost_pulse_count": retain_ghost,
        },
    )
    assert ptr_before_redirect == 1 and deq_before_redirect == 1
    assert len(lq_redir2_hits) == 1 and len(sq_redir2_hits) == 1
    assert ptr_after_redirect == 1
    assert ptr_after_completion == 2 and deq_after_completion == 1
    assert returned_value == 1 and retain_ghost == 0
    env.checker.sample_coverage(
        "CK-REDIR",
        "partial_retain_complete",
        metadata={
            "scenario": "SC-REDIR-PARTIAL",
            "preserved_load_lq": 1,
            "post_completion_ptr": ptr_after_completion,
        },
    )

    # Flow 3: visible nuke_rollback fields for a preserved RAW query conflict.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    raw_query = _raw_query_fields(
        0, 8, 0x1000, sq_idx=1, mask=0xFF, is_rvc=0,
        ftq_value=2, ftq_offset=5,
    )
    await env.pulse(raw_query, settle_cycles=0)
    await env.pulse(_redir_fields(9, level=0), settle_cycles=4)
    sta = _raw_sta_fields(
        rob=7, paddr=0x1000, mask=0xFF, is_rvc=1,
        ftq_value=3, ftq_offset=4,
    )
    sr = await env.step(sta)
    env.driver.clear_subset(sta)
    nuke_window = [sr] + await env.steps(12)
    nuke_hits = [
        r for r in nuke_window if r.post_int("nuke_rollback_0_valid") == 1
    ]
    nuke = nuke_hits[0] if nuke_hits else None
    nuke_names = (
        "ftqIdx_value",
        "ftqOffset",
        "isRVC",
        "robIdx_value",
        "stFtqIdx_value",
        "stFtqOffset",
        "stIsRVC",
    )
    nuke_expected = (2, 5, 0, 8, 3, 4, 1)
    env.checker.check_fields(
        "M-REDIR-ROLLBACK-FIELDS",
        expected={
            "nuke_rollback_0_valid_pulse_count": 1,
            "mdpTrain_valid_pulse_count": 1,
            **{
                f"nuke_rollback_0_bits_{name}": value
                for name, value in zip(nuke_names, nuke_expected)
            },
        },
        actual={
            "nuke_rollback_0_valid_pulse_count": len(nuke_hits),
            "mdpTrain_valid_pulse_count": count_pulses(
                nuke_window, "mdpTrain_valid"
            ),
            **{
                f"nuke_rollback_0_bits_{name}": (
                    nuke.post_int(f"nuke_rollback_0_bits_{name}")
                    if nuke is not None
                    else -1
                )
                for name in nuke_names
            },
        },
    )
    assert len(nuke_hits) == 1
    assert nuke is not None

    # Flow 4: visible nack_rollback fields for the blocked uncache Load at
    # uncache-buffer capacity, with the oldest pending request preserved.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    for i in range(16):
        assert await _enq_load(env, 7 + i, i)
    for i in range(16):
        ldin = ldin_fields(
            0, 7 + i, i, 0x1000 + i * 0x40, nc=1, mmio=0,
            cause0=1, cause_mask=0, update=1, need_rep=0,
        )
        ldin["ldu_ldin_0_bits_uop_ftqPtr_value"] = i % 8
        ldin["ldu_ldin_0_bits_uop_ftqOffset"] = i % 16
        ldin["ldu_ldin_0_bits_uop_isRVC"] = 0
        await env.pulse(ldin, settle_cycles=0)
    await env.steps(8)
    assert await _enq_load(env, 23, 16)
    ld17 = ldin_fields(
        0, 23, 16, 0x5000, nc=1, mmio=0, cause0=1,
        cause_mask=0, update=1, need_rep=0,
    )
    ld17["ldu_ldin_0_bits_uop_ftqPtr_value"] = 5
    ld17["ldu_ldin_0_bits_uop_ftqOffset"] = 6
    ld17["ldu_ldin_0_bits_uop_isRVC"] = 1
    await env.pulse(ld17, settle_cycles=0)
    nack_window = await env.pulse(_redir_fields(24, level=0), settle_cycles=8)
    nack_hits = [
        r for r in nack_window if r.post_int("nack_rollback_0_valid") == 1
    ]
    nack = nack_hits[0] if nack_hits else None
    nack_names = (
        "ftqIdx_value",
        "ftqOffset",
        "isRVC",
        "level",
        "robIdx_value",
        "robIdx_flag",
        "robIdx_isFormer",
    )
    nack_expected = (5, 6, 1, 1, 23, 0, 0)
    env.checker.check_fields(
        "M-REDIR-ROLLBACK-FIELDS",
        expected={
            "nack_rollback_0_valid_pulse_count": 1,
            **{
                f"nack_rollback_0_bits_{name}": value
                for name, value in zip(nack_names, nack_expected)
            },
        },
        actual={
            "nack_rollback_0_valid_pulse_count": len(nack_hits),
            **{
                f"nack_rollback_0_bits_{name}": (
                    nack.post_int(f"nack_rollback_0_bits_{name}")
                    if nack is not None
                    else -1
                )
                for name in nack_names
            },
        },
    )
    assert len(nack_hits) == 1
    assert nack is not None
    env.checker.sample_coverage(
        "CK-REDIR",
        "rollback_fields_match",
        metadata={
            "scenario": "SC-REDIR-PARTIAL",
            "nuke_rob": 8,
            "nack_rob": 23,
        },
    )


@pytest.mark.scenario("SC-REDIR-RETIRED-STORE")
@pytest.mark.asyncio
async def test_sc_redir_retired_store(env):
    """SC-REDIR-RETIRED-STORE (requirement FC-REDIR).

    Legal stimulus:
    先让一笔较老 Store 合法退休并产生其应保留副作用，再建立年轻可取消后缀，施加 brqRedirect 取消后缀

    Independent expected:
    已退休 Store 的副作用保留，年轻后缀取消且无幽灵完成或额外写回

    Oracle:
    独立 ROB/队列账本加设计规格 FC-REDIR（inferred）

    Completion obligation:
    有限窗口内已退休副作用仍在且后缀无幽灵；误取消或幽灵判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    assert await _enq_store(env, 7, 1)
    await env.pulse(
        sta_fields(0, 0, 7, 0x1000, mask=0xFF), settle_cycles=0
    )
    sta_re = {
        "sta_storeAddrInRe_0_nc": 0,
        "sta_storeAddrInRe_0_mmio": 0,
        "sta_storeAddrInRe_0_memBackTypeMM": 1,
        "sta_storeAddrInRe_0_hasException": 0,
        "sta_storeAddrInRe_0_isLastRequest": 1,
    }
    await env.step(sta_re)
    env.driver.clear_subset(sta_re)
    await env.pulse(
        std_fields(0, 0, 0x1122334455667788), settle_cycles=0
    )
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 8,
            "rob_pendingPtr_isFormer": 0,
            "sbuffer_req_0_ready": 1,
        }
    )
    retire_window = await env.steps(8)
    sbuf_hits = [
        r
        for r in retire_window
        if r.post_int("sbuffer_req_0_valid") == 1
    ]
    sbuf_rec = sbuf_hits[0] if sbuf_hits else None
    sbuf_addr = (
        sbuf_rec.post_int("sbuffer_req_0_bits_addr")
        if sbuf_rec is not None
        else -1
    )
    sbuf_vaddr = (
        sbuf_rec.post_int("sbuffer_req_0_bits_vaddr")
        if sbuf_rec is not None
        else -1
    )
    sqdeq_pulses_retire = count_pulses(
        retire_window, "toLsqEnqCtrl_sqDeq_valid"
    )
    sqptr_after_retire = retire_window[-1].post_int("sqDeqPtr_value")

    assert await _enq_load(env, 8, 0)
    assert await _enq_store(env, 9, 2)
    redir_window = await env.pulse(_redir_fields(7, level=0), settle_cycles=8)
    lq_redir_hits = [
        r
        for r in redir_window
        if r.post_int("toLsqEnqCtrl_lqRedirectPtr_valid") == 1
    ]
    sq_redir_hits = [
        r
        for r in redir_window
        if r.post_int("toLsqEnqCtrl_sqRedirectPtr_valid") == 1
    ]
    lq_redir = lq_redir_hits[0] if lq_redir_hits else None
    sq_redir = sq_redir_hits[0] if sq_redir_hits else None
    redir_end = redir_window[-1]
    post_rollback_ghost = (
        count_pulses(redir_window, "nuke_rollback_0_valid")
        + count_pulses(redir_window, "nuke_rollback_1_valid")
        + count_pulses(redir_window, "nack_rollback_0_valid")
        + count_pulses(redir_window, "mdpTrain_valid")
    )
    env.checker.check_fields(
        "M-REDIR-RETIRED-STORE",
        expected={
            "retired_store_sbuffer_req_0_valid_pulse_count": 1,
            "retired_store_sbuffer_addr": 0x1000,
            "retired_store_sbuffer_vaddr": 0x1000,
            "retired_store_sqDeq_valid_pulse_count": 1,
            "retired_store_sqDeqPtr_after_retire": 1,
            "suffix_load_redirectPtr_valid_pulse_count": 1,
            "suffix_load_redirectPtr_value": 0,
            "suffix_store_redirectPtr_valid_pulse_count": 1,
            "suffix_store_redirectPtr_value": 1,
            "post_redirect_sqDeqPtr": 1,
            "post_redirect_sqEmpty": 1,
            "post_redirect_sbuffer_req_0_valid_pulse_count": 0,
            "post_redirect_sbuffer_req_1_valid_pulse_count": 0,
            "post_redirect_rollback_mdp_pulse_count": 0,
        },
        actual={
            "retired_store_sbuffer_req_0_valid_pulse_count": len(sbuf_hits),
            "retired_store_sbuffer_addr": sbuf_addr,
            "retired_store_sbuffer_vaddr": sbuf_vaddr,
            "retired_store_sqDeq_valid_pulse_count": sqdeq_pulses_retire,
            "retired_store_sqDeqPtr_after_retire": sqptr_after_retire,
            "suffix_load_redirectPtr_valid_pulse_count": len(lq_redir_hits),
            "suffix_load_redirectPtr_value": (
                lq_redir.post_int("toLsqEnqCtrl_lqRedirectPtr_bits_value")
                if lq_redir is not None
                else -1
            ),
            "suffix_store_redirectPtr_valid_pulse_count": len(sq_redir_hits),
            "suffix_store_redirectPtr_value": (
                sq_redir.post_int("toLsqEnqCtrl_sqRedirectPtr_bits_value")
                if sq_redir is not None
                else -1
            ),
            "post_redirect_sqDeqPtr": redir_end.post_int("sqDeqPtr_value"),
            "post_redirect_sqEmpty": redir_end.post_int("sqEmpty"),
            "post_redirect_sbuffer_req_0_valid_pulse_count": count_pulses(
                redir_window, "sbuffer_req_0_valid"
            ),
            "post_redirect_sbuffer_req_1_valid_pulse_count": count_pulses(
                redir_window, "sbuffer_req_1_valid"
            ),
            "post_redirect_rollback_mdp_pulse_count": post_rollback_ghost,
        },
    )
    assert len(sbuf_hits) == 1
    assert sbuf_addr == 0x1000 and sbuf_vaddr == 0x1000
    assert sqdeq_pulses_retire == 1 and sqptr_after_retire == 1
    assert len(lq_redir_hits) == 1 and len(sq_redir_hits) == 1
    assert redir_end.post_int("sqDeqPtr_value") == 1
    assert redir_end.post_int("sqEmpty") == 1
    assert count_pulses(redir_window, "sbuffer_req_0_valid") == 0
    assert count_pulses(redir_window, "sbuffer_req_1_valid") == 0
    assert post_rollback_ghost == 0
    env.checker.sample_coverage(
        "CK-REDIR",
        "retired_store_preserved",
        metadata={
            "scenario": "SC-REDIR-RETIRED-STORE",
            "sbuffer_addr": sbuf_addr,
            "post_retire_sqDeqPtr": sqptr_after_retire,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-REDIR-ALL")
@pytest.mark.asyncio
async def test_sc_redir_all(env):
    """SC-REDIR-ALL (requirement FC-REDIR).

    Legal stimulus:
    在存在多笔在途 Load/Store 时施加 level 使全部在途事务取消的 brqRedirect，随后提交新的合法 enq 与 Load/Store 活动

    Independent expected:
    全部在途事务取消且无幽灵完成；恢复指针回到取消后位置；后续新分配与查询可正常完成

    Oracle:
    独立 ROB/队列账本加设计规格 FC-REDIR（inferred）

    Completion obligation:
    取消后有限窗口内队列稳定且新事务完成；幽灵或新事务失败判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    assert await _enq_load(env, 7, 0)
    assert await _enq_load(env, 8, 1)
    assert await _enq_store(env, 9, 1)
    assert await _enq_store(env, 10, 2)
    cancel_window = await env.pulse(_redir_fields(7, level=1), settle_cycles=8)
    lq_redir_hits = [
        r
        for r in cancel_window
        if r.post_int("toLsqEnqCtrl_lqRedirectPtr_valid") == 1
    ]
    sq_redir_hits = [
        r
        for r in cancel_window
        if r.post_int("toLsqEnqCtrl_sqRedirectPtr_valid") == 1
    ]
    lq_redir = lq_redir_hits[0] if lq_redir_hits else None
    sq_redir = sq_redir_hits[0] if sq_redir_hits else None
    cancel_end = cancel_window[-1]
    ghost_count = sum(
        count_pulses(cancel_window, field)
        for field in (
            "nuke_rollback_0_valid",
            "nuke_rollback_1_valid",
            "nack_rollback_0_valid",
            "mdpTrain_valid",
            "sbuffer_req_0_valid",
            "sbuffer_req_1_valid",
            "toLsqEnqCtrl_lqDeq_valid",
            "toLsqEnqCtrl_sqDeq_valid",
        )
    )
    env.checker.check_fields(
        "M-REDIR-ALL-CANCEL",
        expected={
            "lq_redirectPtr_valid_pulse_count": 1,
            "lq_redirectPtr_value": 0,
            "sq_redirectPtr_valid_pulse_count": 1,
            "sq_redirectPtr_value": 0,
            "post_redirect_sqEmpty": 1,
            "post_redirect_lqDeqPtr": 0,
            "post_redirect_sqDeqPtr": 0,
            "ghost_completion_write_rollback_pulse_count": 0,
        },
        actual={
            "lq_redirectPtr_valid_pulse_count": len(lq_redir_hits),
            "lq_redirectPtr_value": (
                lq_redir.post_int("toLsqEnqCtrl_lqRedirectPtr_bits_value")
                if lq_redir is not None
                else -1
            ),
            "sq_redirectPtr_valid_pulse_count": len(sq_redir_hits),
            "sq_redirectPtr_value": (
                sq_redir.post_int("toLsqEnqCtrl_sqRedirectPtr_bits_value")
                if sq_redir is not None
                else -1
            ),
            "post_redirect_sqEmpty": cancel_end.post_int("sqEmpty"),
            "post_redirect_lqDeqPtr": cancel_end.post_int("lqDeqPtr_value"),
            "post_redirect_sqDeqPtr": cancel_end.post_int("sqDeqPtr_value"),
            "ghost_completion_write_rollback_pulse_count": ghost_count,
        },
    )
    assert len(lq_redir_hits) == 1 and len(sq_redir_hits) == 1
    assert ghost_count == 0
    env.checker.sample_coverage(
        "CK-REDIR",
        "all_cancel",
        metadata={"scenario": "SC-REDIR-ALL"},
    )

    new_load_ok = await _enq_load(env, 20, 0)
    new_store_ok = await _enq_store(env, 21, 1)
    after_alloc = await env.steps(2)
    alloc_rec = (
        await env.pulse(replay_alloc_fields(20, 0), settle_cycles=0)
    )[0]
    slot = alloc_rec.pre_int("lrqAllocIndex_0")
    ldin = ldin_fields(
        0, 20, 0, 0x4000, nc=0, mmio=0, cause0=0, update=1,
        need_rep=0, sched_index=slot,
    )
    lr = await env.step(ldin)
    env.driver.clear_subset(ldin)
    complete_window = [lr] + await env.steps(8)
    returned_hits = [
        r
        for r in complete_window
        if r.post_int("lrqCreditUpdate_returned") != 0
    ]
    returned_value = (
        returned_hits[0].post_int("lrqCreditUpdate_returned")
        if returned_hits
        else -1
    )
    env.checker.check_fields(
        "M-REDIR-ALL-CANCEL",
        expected={
            "new_load_enq_accepted": 1,
            "new_store_enq_accepted": 1,
            "queue_nonempty_after_new_alloc": 1,
            "new_load_completion_lqDeqPtr": 1,
            "new_load_completion_lqDeq_valid_pulse_count": 1,
            "new_load_completion_returned_credit": 1,
        },
        actual={
            "new_load_enq_accepted": int(new_load_ok),
            "new_store_enq_accepted": int(new_store_ok),
            "queue_nonempty_after_new_alloc": int(
                after_alloc[-1].post_int("sqEmpty") == 0
            ),
            "new_load_completion_lqDeqPtr": complete_window[-1].post_int(
                "lqDeqPtr_value"
            ),
            "new_load_completion_lqDeq_valid_pulse_count": count_pulses(
                complete_window, "toLsqEnqCtrl_lqDeq_valid"
            ),
            "new_load_completion_returned_credit": returned_value,
        },
    )
    assert new_load_ok and new_store_ok
    assert after_alloc[-1].post_int("sqEmpty") == 0
    assert complete_window[-1].post_int("lqDeqPtr_value") == 1
    assert count_pulses(
        complete_window, "toLsqEnqCtrl_lqDeq_valid"
    ) == 1
    assert returned_value == 1

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-REDIR-CONCURRENT")
@pytest.mark.asyncio
async def test_sc_redir_concurrent(env):
    """SC-REDIR-CONCURRENT (requirement FC-REDIR).

    Legal stimulus:
    在 brqRedirect 有效拍同时提交新的合法 enq、ldin 或 STA/STD 请求，构造重定向与新请求并发的合法序列

    Independent expected:
    不出现幽灵完成或非法完成顺序；并发请求按确定优先级与独立账本一致；精确优先级待确认

    Oracle:
    独立 ROB/队列账本加设计规格 FC-REDIR（inferred）

    Completion obligation:
    并发后有限窗口内无幽灵且合法请求结清；优先级精确规则保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    assert await _enq_load(env, 7, 0)
    assert await _enq_store(env, 8, 1)

    concurrent = _redir_fields(7, level=0)
    concurrent.update(
        {
            "enq_req_0_valid": 1,
            "enq_req_0_bits_uop_robIdx_flag": 0,
            "enq_req_0_bits_uop_robIdx_value": 20,
            "enq_req_0_bits_uop_robIdx_isFormer": 0,
            "enq_req_0_bits_uop_numLsElem": 1,
            "enq_req_0_bits_reqEndPtr_sqIdx_first_flag": 0,
            "enq_req_0_bits_reqEndPtr_sqIdx_second_flag": 0,
            "enq_req_0_bits_reqEndPtr_sqIdx_value": 0,
            "enq_req_0_bits_reqStartPtr_lqIdx_flag": 0,
            "enq_req_0_bits_reqStartPtr_lqIdx_value": 0,
            "enq_needAlloc_0": 0b01,
        }
    )
    concurrent_window = await env.pulse(concurrent, settle_cycles=6)
    lq_redir_hits = [
        r
        for r in concurrent_window
        if r.post_int("toLsqEnqCtrl_lqRedirectPtr_valid") == 1
    ]
    sq_redir_hits = [
        r
        for r in concurrent_window
        if r.post_int("toLsqEnqCtrl_sqRedirectPtr_valid") == 1
    ]
    lq_redir = lq_redir_hits[0] if lq_redir_hits else None
    sq_redir = sq_redir_hits[0] if sq_redir_hits else None
    conc_end = concurrent_window[-1]
    ghost_count = sum(
        count_pulses(concurrent_window, field)
        for field in (
            "nuke_rollback_0_valid",
            "nuke_rollback_1_valid",
            "nack_rollback_0_valid",
            "mdpTrain_valid",
            "sbuffer_req_0_valid",
            "sbuffer_req_1_valid",
            "toLsqEnqCtrl_lqDeq_valid",
            "toLsqEnqCtrl_sqDeq_valid",
        )
    )
    env.checker.check_fields(
        "M-REDIR-CONCURRENT-NO-GHOST",
        expected={
            "lq_redirectPtr_valid_pulse_count": 1,
            "lq_redirectPtr_value": 1,
            "sq_redirectPtr_valid_pulse_count": 1,
            "sq_redirectPtr_value": 0,
            "post_redirect_sqEmpty": 1,
            "post_redirect_lqDeqPtr": 0,
            "post_redirect_sqDeqPtr": 0,
            "ghost_completion_write_rollback_pulse_count": 0,
        },
        actual={
            "lq_redirectPtr_valid_pulse_count": len(lq_redir_hits),
            "lq_redirectPtr_value": (
                lq_redir.post_int("toLsqEnqCtrl_lqRedirectPtr_bits_value")
                if lq_redir is not None
                else -1
            ),
            "sq_redirectPtr_valid_pulse_count": len(sq_redir_hits),
            "sq_redirectPtr_value": (
                sq_redir.post_int("toLsqEnqCtrl_sqRedirectPtr_bits_value")
                if sq_redir is not None
                else -1
            ),
            "post_redirect_sqEmpty": conc_end.post_int("sqEmpty"),
            "post_redirect_lqDeqPtr": conc_end.post_int("lqDeqPtr_value"),
            "post_redirect_sqDeqPtr": conc_end.post_int("sqDeqPtr_value"),
            "ghost_completion_write_rollback_pulse_count": ghost_count,
        },
    )
    assert len(lq_redir_hits) == 1 and len(sq_redir_hits) == 1
    assert ghost_count == 0

    after_load = await _enq_load(env, 21, 0)
    after_store = await _enq_store(env, 22, 2)
    after_window = await env.steps(2)
    env.checker.check_fields(
        "M-REDIR-CONCURRENT-NO-GHOST",
        expected={
            "subsequent_load_enq_accepted": 1,
            "subsequent_store_enq_accepted": 1,
            "queue_nonempty_after_subsequent_enq": 1,
        },
        actual={
            "subsequent_load_enq_accepted": int(after_load),
            "subsequent_store_enq_accepted": int(after_store),
            "queue_nonempty_after_subsequent_enq": int(
                after_window[-1].post_int("sqEmpty") == 0
            ),
        },
    )
    assert after_load and after_store
    assert after_window[-1].post_int("sqEmpty") == 0
    env.checker.sample_coverage(
        "CK-REDIR",
        "concurrent_no_ghost",
        metadata={
            "scenario": "SC-REDIR-CONCURRENT",
            "subsequent_load_enq": True,
            "subsequent_store_enq": True,
        },
    )


@pytest.mark.scenario("SC-RESET-IDLE")
@pytest.mark.asyncio
async def test_sc_reset_idle(env):
    """SC-RESET-IDLE (requirement FC-RESET).

    Legal stimulus:
    在空闲状态（pendingstate idle、队列空）施加异步高有效 io_reset=1 若干拍后释放，随后提交合法 enq 与 Load 活动

    Independent expected:
    reset 期间无 spurious uncache_req_valid、rollback 或异常输出；释放后 pendingstate 为 idle，新的合法事务可正常发起并完成；无复位流水不被假设为 0

    Oracle:
    设计规格 FC-RESET 与 LsqWrapper.sv 1506-1518 复位属性（inferred）；完整 reset 合同 open

    Completion obligation:
    reset 前后逐拍无虚假输出且新事务有界完成；精确释放沿与无复位保持值保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    reset_result = await tx.reset(assert_cycles=3, release_cycles=1)
    reset_records = list(reset_result.records)
    reset_spur = _spur_counts(reset_records)
    env.checker.check_fields(
        "M-RESET-IDLE-NO-SPURIOUS",
        expected={
            "spurious_pulse_total": 0,
            "uncache_req_valid_pulse_count": 0,
            "rollback_valid_pulse_count": 0,
            "exception_valid_pulse_count": 0,
            "mdpTrain_valid_pulse_count": 0,
            "sbuffer_valid_pulse_count": 0,
        },
        actual={
            "spurious_pulse_total": sum(reset_spur.values()),
            "uncache_req_valid_pulse_count": reset_spur[
                "uncache_req_valid"
            ],
            "rollback_valid_pulse_count": (
                reset_spur["nuke_rollback_0_valid"]
                + reset_spur["nuke_rollback_1_valid"]
                + reset_spur["nack_rollback_0_valid"]
            ),
            "exception_valid_pulse_count": (
                reset_spur["ldExceptionInfo_valid"]
                + reset_spur["stExceptionInfo_valid"]
            ),
            "mdpTrain_valid_pulse_count": reset_spur["mdpTrain_valid"],
            "sbuffer_valid_pulse_count": (
                reset_spur["sbuffer_req_0_valid"]
                + reset_spur["sbuffer_req_1_valid"]
            ),
        },
    )
    assert sum(reset_spur.values()) == 0
    env.checker.sample_coverage(
        "CK-RESET",
        "idle_no_spurious",
        metadata={
            "scenario": "SC-RESET-IDLE",
            "reset_cycles": len(reset_records),
        },
    )

    paddr = 0x12340
    handshake = await uncache_ldin(
        env,
        rob=7,
        lq=0,
        paddr=paddr,
        nc=1,
        mmio=0,
        data=0x1122334455667788,
        sid=3,
        rob_head=7,
        slot=0,
        settle_cycles=3,
    )
    env.checker.check_fields(
        "M-RESET-IDLE-PENDINGSTATE",
        expected={
            "post_reset_uncache_req_valid": 1,
            "post_reset_uncache_req_fire": 1,
            "post_reset_uncache_req_nc": 1,
            "post_reset_uncache_req_robIdx_value": 7,
            "post_reset_uncache_req_addr": paddr,
            "post_reset_uncache_req_vaddr": paddr,
        },
        actual={
            "post_reset_uncache_req_valid": handshake.pre_int(
                "uncache_req_valid"
            ),
            "post_reset_uncache_req_fire": int(
                handshake.pre_int("uncache_req_valid") == 1
            ),
            "post_reset_uncache_req_nc": handshake.pre_int(
                "uncache_req_bits_nc"
            ),
            "post_reset_uncache_req_robIdx_value": handshake.pre_int(
                "uncache_req_bits_robIdx_value"
            ),
            "post_reset_uncache_req_addr": handshake.pre_int(
                "uncache_req_bits_addr"
            ),
            "post_reset_uncache_req_vaddr": handshake.pre_int(
                "uncache_req_bits_vaddr"
            ),
        },
    )
    assert handshake.pre_int("uncache_req_valid") == 1
    assert handshake.pre_int("uncache_req_bits_nc") == 1
    assert handshake.pre_int("uncache_req_bits_robIdx_value") == 7
    assert handshake.pre_int("uncache_req_bits_addr") == paddr
    env.checker.sample_coverage(
        "CK-RESET",
        "idle_pendingstate_idle",
        metadata={
            "scenario": "SC-RESET-IDLE",
            "post_reset_uncache_req_valid": 1,
            "rob": 7,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-RESET-PIPELINE")
@pytest.mark.asyncio
async def test_sc_reset_pipeline(env):
    """SC-RESET-PIPELINE (requirement FC-RESET).

    Legal stimulus:
    先以合法活动填充无复位流水（io_rob_mmioBusy 与 io_perf_0..38_value 及数据通路），在活动后施加 io_reset=1 并观察每个 posedge 与 reset 边沿的输出变化

    Independent expected:
    无复位流水寄存器不被 reset 异步清零，也不产生 spurious valid 脉冲；精确 reset 后保持值依赖内部子模块复位属性与事件定义，作为 gap

    Oracle:
    设计规格 FC-RESET 与 OP-06（open）

    Completion obligation:
    reset 边沿无虚假输出且无异步清零；精确保持值与 initial 块初值保持 gap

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
    await env.pulse(
        sta_fields(0, 0, 8, 0x1000, size=3, fu_op=0x16), settle_cycles=0
    )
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
    assert any(value != 0 for value in base.values())

    env.driver.clear()
    env.driver.use({"reset": 1})
    mid = perf_snapshot()
    comb_changes = sum(
        1 for key, value in base.items() if mid[key] != value
    )
    edge = await env.step()
    edge_spur = _spur_counts([edge])
    held_reset_records = await env.steps(2)
    held_spur = _spur_counts(held_reset_records)
    env.driver.use({"reset": 0})
    release_records = await env.steps(2)
    release_spur = _spur_counts(release_records)

    nonzero_base = {
        key: value for key, value in base.items() if value != 0
    }
    retained_edge = sum(
        1
        for key, value in nonzero_base.items()
        if edge.post_int(key) == value
    )
    retained_release = sum(
        1
        for key, value in nonzero_base.items()
        if release_records[-1].post_int(key) == value
    )
    env.checker.check_fields(
        "M-RESET-PIPELINE-NO-SPURIOUS",
        expected={
            "perf_comb_change_count": 0,
            "edge_spurious_pulse_count": 0,
            "held_reset_spurious_pulse_count": 0,
            "release_spurious_pulse_count": 0,
            "nonzero_perf_count": len(nonzero_base),
            "nonzero_perf_retained_after_edge": len(nonzero_base),
            "nonzero_perf_retained_after_release": len(nonzero_base),
        },
        actual={
            "perf_comb_change_count": comb_changes,
            "edge_spurious_pulse_count": sum(edge_spur.values()),
            "held_reset_spurious_pulse_count": sum(held_spur.values()),
            "release_spurious_pulse_count": sum(release_spur.values()),
            "nonzero_perf_count": len(nonzero_base),
            "nonzero_perf_retained_after_edge": retained_edge,
            "nonzero_perf_retained_after_release": retained_release,
        },
    )
    assert comb_changes == 0
    assert sum(edge_spur.values()) == 0
    assert sum(held_spur.values()) == 0
    assert sum(release_spur.values()) == 0
    assert retained_edge == len(nonzero_base)
    assert retained_release == len(nonzero_base)
    env.checker.sample_coverage(
        "CK-RESET",
        "pipeline_no_spurious",
        metadata={
            "scenario": "SC-RESET-PIPELINE",
            "nonzero_perf_fields": sorted(nonzero_base),
            "comb_changes": comb_changes,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0
