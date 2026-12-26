"""Pytest-collected scenario entry templates for FG-ALLOC (allocation gating and queue status).

Each test node is statically marked with @pytest.mark.scenario(<scenario id>)
and records its requirement, legal stimulus, independent expected result,
oracle and bounded completion obligation from
ut_project/docs/spec/verification/LsqWrapper.md.
"""

from __future__ import annotations

import pytest

from ut_project.tests._batch_helpers import (
    WATCH_RESPONSE_CHANNELS,
    check_status,
    count_pulses,
    enq_request,
    ldin_fields,
    post_fields,
    setup_store_entry,
    status_snapshot,
)


def _alloc_status_expected(**overrides):
    expected = {
        "sqEmpty": 1,
        "sqFull": 0,
        "lqDeqPtr_flag": 0,
        "lqDeqPtr_value": 0,
        "sqDeqPtr_first_flag": 0,
        "sqDeqPtr_second_flag": 0,
        "sqDeqPtr_value": 0,
        "issuePtrExt_first_flag": 0,
        "issuePtrExt_second_flag": 0,
        "issuePtrExt_value": 0,
        "toLsqEnqCtrl_lqDeq_valid": 0,
        "toLsqEnqCtrl_sqDeq_valid": 0,
        "toLsqEnqCtrl_lqRedirectPtr_valid": 0,
        "toLsqEnqCtrl_sqRedirectPtr_valid": 0,
        "toLsqEnqCtrl_lqRecoverStall": 0,
        "toLsqEnqCtrl_sqRecoverStall": 0,
    }
    expected.update(overrides)
    return expected


@pytest.mark.scenario("SC-ENQ-GATE-LOAD")
@pytest.mark.asyncio
async def test_sc_enq_gate_load(env):
    """SC-ENQ-GATE-LOAD (requirement FC-ENQ-GATE).

    Legal stimulus:
    复位释放后 dispatch/LsqEnqCtrl 角色在 io_enq_req_i_valid=1 且 io_enq_needAlloc_i=2b01 的 posedge 向 DUT enq 端口送一笔 Load 请求，携带 uop robIdx/numLsElem 与 reqStartPtr_lqIdx、reqEndPtr_sqIdx；其余 lane valid=0 或 needAlloc=0；单周期有效负载，无 ready 握手

    Independent expected:
    LoadQueue 对该请求恰好分配一次，StoreQueue 不产生分配；后续查询、ldin 或恢复行为中可归因到该 robIdx/lqIdx 身份，且无效 lane 不改变公开状态

    Oracle:
    独立 dispatch 分配账本加设计规格 FC-ENQ-GATE（inferred，无独立资料）

    Completion obligation:
    有界窗口内对应分支公开状态或后续可归因行为恰好变化一次；持续无变化判丢失并保留 FAIL；canAccept 等未导出信号不计已查
    """
    tx = env.transactions
    reset = await tx.reset(assert_cycles=2, release_cycles=1)
    reset_post = status_snapshot(reset.last_cycle, "post")
    check_status(
        env,
        "M-ENQ-GATE-LOAD-ALLOC",
        _alloc_status_expected(),
        snapshot=reset_post,
    )

    # One legal Load-only enq request (needAlloc=0b01) on lane 0.
    pending = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=7, lq=0, sq_end=0, lane=0)
    )
    acceptance = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acceptance.accepted is True
    assert acceptance.reason == "valid_and_need_alloc"
    assert tx.pending_count == 0
    assert tx.accepted_count == 1

    post_alloc = status_snapshot(acceptance.cycle, "post")
    check_status(
        env,
        "M-ENQ-GATE-LOAD-ALLOC",
        _alloc_status_expected(sqEmpty=1, sqFull=0, lqDeqPtr_value=0),
        snapshot=post_alloc,
    )
    env.checker.sample_coverage(
        "CK-ENQ-GATE",
        "load_only_alloc",
        metadata={"scenario": "SC-ENQ-GATE-LOAD", "cycle": acceptance.cycle_index},
    )

    # Matching ldin commit at the allocated robIdx/lqIdx identity.  The Load
    # completion must advance lqDeqPtr exactly once and pulse lqDeq_valid once
    # without touching the Store queue branch.
    ldin_rec = (
        await env.pulse(
            ldin_fields(0, 7, 0, 0x123456000, nc=0, mmio=0, cause0=0, update=1),
            settle_cycles=0,
        )
    )[0]
    window = [ldin_rec] + await env.steps(6)
    lq_pulses = [
        rec
        for rec in window
        if rec.post_int("toLsqEnqCtrl_lqDeq_valid") == 1
    ]
    assert len(lq_pulses) == 1, "Load allocation was not completed exactly once"
    pulse_rec = lq_pulses[0]
    actual = {
        "lqDeqPtr_flag": pulse_rec.post_int("lqDeqPtr_flag"),
        "lqDeqPtr_value": pulse_rec.post_int("lqDeqPtr_value"),
        "toLsqEnqCtrl_lqDeq_valid": pulse_rec.post_int(
            "toLsqEnqCtrl_lqDeq_valid"
        ),
        "toLsqEnqCtrl_lqDeq_bits": pulse_rec.post_int("toLsqEnqCtrl_lqDeq_bits"),
        "sqEmpty": pulse_rec.post_int("sqEmpty"),
        "sqFull": pulse_rec.post_int("sqFull"),
        "sqDeqPtr_value": pulse_rec.post_int("sqDeqPtr_value"),
        "toLsqEnqCtrl_sqDeq_valid": pulse_rec.post_int(
            "toLsqEnqCtrl_sqDeq_valid"
        ),
        "lqDeq_valid_pulses": count_pulses(
            window, "toLsqEnqCtrl_lqDeq_valid"
        ),
        "sqDeq_valid_pulses": count_pulses(
            window, "toLsqEnqCtrl_sqDeq_valid"
        ),
    }
    expected = {
        "lqDeqPtr_flag": 0,
        "lqDeqPtr_value": 1,
        "toLsqEnqCtrl_lqDeq_valid": 1,
        "toLsqEnqCtrl_lqDeq_bits": 1,
        "sqEmpty": 1,
        "sqFull": 0,
        "sqDeqPtr_value": 0,
        "toLsqEnqCtrl_sqDeq_valid": 0,
        "lqDeq_valid_pulses": 1,
        "sqDeq_valid_pulses": 0,
    }
    env.checker.check_fields(
        "M-ENQ-GATE-LOAD-ALLOC", expected=expected, actual=actual
    )

    # Bounded completion: pointer stays at 1 and no further pulses appear.
    final = window[-1]
    env.checker.check_fields(
        "M-ENQ-GATE-LOAD-ALLOC",
        expected={
            "lqDeqPtr_value": 1,
            "toLsqEnqCtrl_lqDeq_valid": 0,
            "sqDeqPtr_value": 0,
            "sqEmpty": 1,
            "sqFull": 0,
        },
        actual={
            "lqDeqPtr_value": final.post_int("lqDeqPtr_value"),
            "toLsqEnqCtrl_lqDeq_valid": final.post_int(
                "toLsqEnqCtrl_lqDeq_valid"
            ),
            "sqDeqPtr_value": final.post_int("sqDeqPtr_value"),
            "sqEmpty": final.post_int("sqEmpty"),
            "sqFull": final.post_int("sqFull"),
        },
    )
    assert all(rec.post_int("lqDeqPtr_value") in (0, 1) for rec in window)

    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.accepted_count == 1
    assert finish.response_count == 0


@pytest.mark.scenario("SC-ENQ-GATE-MASK")
@pytest.mark.asyncio
async def test_sc_enq_gate_mask(env):
    """SC-ENQ-GATE-MASK (requirement FC-ENQ-GATE).

    Legal stimulus:
    在 io_enq_req_i_valid=0 时驱动合法形状 payload 且 io_enq_needAlloc_i 非零；另一拍在 valid=1 时设 io_enq_needAlloc_i=2b00；两种无效负载均为单周期事件

    Independent expected:
    两拍均不对 LoadQueue 或 StoreQueue 产生分配，公开状态与后续行为不变

    Oracle:
    设计规格 FC-ENQ-GATE 门控条件（inferred）加独立分配账本

    Completion obligation:
    有界观察窗口内无分配归属变化且无后续幽灵完成；出现任一分支变化判 FAIL
    """
    tx = env.transactions

    async def _mask_case(*, valid, need_alloc, rob, matrix_id, bin_name, cycle_tag):
        reset = await tx.reset(assert_cycles=2, release_cycles=1)
        reset_post = status_snapshot(reset.last_cycle, "post")
        check_status(env, matrix_id, _alloc_status_expected(), snapshot=reset_post)

        pending = tx.issue_enq(
            enq_request(
                valid=valid,
                need_alloc=need_alloc,
                rob=rob,
                lq=0,
                sq_end=0,
                lane=0,
            )
        )
        acceptance = await tx.wait_accepted(pending, timeout_cycles=4)
        assert acceptance.accepted is False
        assert acceptance.reason == (
            "valid_0_no_request" if valid == 0 else "need_alloc_0_no_request"
        )
        post_mask = status_snapshot(acceptance.cycle, "post")
        check_status(
            env,
            matrix_id,
            _alloc_status_expected(),
            snapshot=post_mask,
        )
        env.checker.sample_coverage(
            "CK-ENQ-GATE",
            bin_name,
            metadata={
                "scenario": "SC-ENQ-GATE-MASK",
                "case": cycle_tag,
                "cycle": acceptance.cycle_index,
            },
        )

        # Negative proof: an ldin matching the payload's lqIdx/robIdx must not
        # find any allocated entry and must not advance lqDeqPtr or pulse.
        ldin_rec = (
            await env.pulse(
                ldin_fields(0, rob, 0, 0x1000, nc=0, mmio=0, cause0=0, update=1),
                settle_cycles=0,
            )
        )[0]
        window = [ldin_rec] + await env.steps(6)
        assert all(rec.post_int("lqDeqPtr_value") == 0 for rec in window)
        actual = {
            "lqDeqPtr_value": window[-1].post_int("lqDeqPtr_value"),
            "sqDeqPtr_value": window[-1].post_int("sqDeqPtr_value"),
            "sqEmpty": window[-1].post_int("sqEmpty"),
            "sqFull": window[-1].post_int("sqFull"),
            "lqDeq_valid_pulses": count_pulses(
                window, "toLsqEnqCtrl_lqDeq_valid"
            ),
            "sqDeq_valid_pulses": count_pulses(
                window, "toLsqEnqCtrl_sqDeq_valid"
            ),
            "lqRedirectPtr_valid_pulses": count_pulses(
                window, "toLsqEnqCtrl_lqRedirectPtr_valid"
            ),
            "sqRedirectPtr_valid_pulses": count_pulses(
                window, "toLsqEnqCtrl_sqRedirectPtr_valid"
            ),
        }
        env.checker.check_fields(
            matrix_id,
            expected={
                "lqDeqPtr_value": 0,
                "sqDeqPtr_value": 0,
                "sqEmpty": 1,
                "sqFull": 0,
                "lqDeq_valid_pulses": 0,
                "sqDeq_valid_pulses": 0,
                "lqRedirectPtr_valid_pulses": 0,
                "sqRedirectPtr_valid_pulses": 0,
            },
            actual=actual,
        )
        finish = await tx.finish(
            observe_cycles=1, watch=WATCH_RESPONSE_CHANNELS
        )
        assert finish.ok is True
        assert finish.response_count == 0

    await _mask_case(
        valid=0,
        need_alloc=0b01,
        rob=7,
        matrix_id="M-ENQ-GATE-MASK-VALID0",
        bin_name="mask_valid0_no_alloc",
        cycle_tag="valid0_needalloc1",
    )
    await _mask_case(
        valid=1,
        need_alloc=0b00,
        rob=8,
        matrix_id="M-ENQ-GATE-MASK-NEEDALLOC0",
        bin_name="mask_needalloc0_no_alloc",
        cycle_tag="valid1_needalloc0",
    )


@pytest.mark.scenario("SC-ENQ-GATE-MULTILANE")
@pytest.mark.asyncio
async def test_sc_enq_gate_multilane(env):
    """SC-ENQ-GATE-MULTILANE (requirement FC-ENQ-GATE).

    Legal stimulus:
    同一 posedge 在多个 io_enq_req_i_valid lane 同时提交请求，混合 needAlloc=2b01 与 2b10，并包含 valid=0 的干扰 lane；各 lane payload 使用可区分 robIdx/lqIdx/sqIdx

    Independent expected:
    每个有效 lane 只进入其 needAlloc 指定分支一次，无跨 lane 串扰、无漏分配、无额外分配

    Oracle:
    独立逐 lane 分配账本加设计规格 FC-ENQ-GATE（inferred）

    Completion obligation:
    有界窗口内所有有效 lane 均可归因结清且无效 lane 无变化；任一串扰或丢失判 FAIL
    """
    tx = env.transactions
    reset = await tx.reset(assert_cycles=2, release_cycles=1)
    check_status(
        env,
        "M-ENQ-GATE-MULTILANE",
        _alloc_status_expected(),
        snapshot=status_snapshot(reset.last_cycle, "post"),
    )

    # Four lanes on the same posedge: Load lane0, Store lane1, invalid lane2,
    # Store lane3.  The invalid lane carries a distinguishable Load payload at
    # lqIdx=1 which must never allocate.
    p0 = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=7, lq=0, sq_end=0, lane=0)
    )
    p1 = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=8, lq=0, sq_end=1, lane=1)
    )
    p2 = tx.issue_enq(
        enq_request(
            need_alloc=0b01, rob=9, lq=1, sq_end=1, lane=2, valid=0
        )
    )
    p3 = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=10, lq=0, sq_end=2, lane=3)
    )
    acc0 = await tx.wait_accepted(p0, timeout_cycles=4)
    assert acc0.accepted is True
    assert tx.pending_count == 0
    assert len(tx.acceptances) == 4
    by_lane = {acc.lane: acc for acc in tx.acceptances}
    assert set(by_lane) == {0, 1, 2, 3}
    for lane in (0, 1, 3):
        assert by_lane[lane].accepted is True
        assert by_lane[lane].reason == "valid_and_need_alloc"
    assert by_lane[2].accepted is False
    assert by_lane[2].reason == "valid_0_no_request"

    post_alloc = status_snapshot(by_lane[0].cycle, "post")
    check_status(
        env,
        "M-ENQ-GATE-MULTILANE",
        _alloc_status_expected(
            sqEmpty=0,
            sqFull=0,
            lqDeqPtr_value=0,
            sqDeqPtr_value=0,
        ),
        snapshot=post_alloc,
    )
    env.checker.sample_coverage(
        "CK-ENQ-GATE",
        "mixed_multilane_alloc",
        metadata={
            "scenario": "SC-ENQ-GATE-MULTILANE",
            "cycle": by_lane[0].cycle_index,
        },
    )

    # Load lane0 completion: exactly one Load completion at lqIdx 0.
    ldin_rec = (
        await env.pulse(
            ldin_fields(0, 7, 0, 0x1000, nc=0, mmio=0, cause0=0, update=1),
            settle_cycles=0,
        )
    )[0]
    ldin_window = [ldin_rec] + await env.steps(5)
    lq_pulses = [
        rec
        for rec in ldin_window
        if rec.post_int("toLsqEnqCtrl_lqDeq_valid") == 1
    ]
    assert len(lq_pulses) == 1
    pulse = lq_pulses[0]
    actual = {
        "lqDeqPtr_value": pulse.post_int("lqDeqPtr_value"),
        "toLsqEnqCtrl_lqDeq_valid": pulse.post_int(
            "toLsqEnqCtrl_lqDeq_valid"
        ),
        "toLsqEnqCtrl_lqDeq_bits": pulse.post_int("toLsqEnqCtrl_lqDeq_bits"),
        "sqDeqPtr_value": pulse.post_int("sqDeqPtr_value"),
        "sqEmpty": pulse.post_int("sqEmpty"),
        "sqFull": pulse.post_int("sqFull"),
        "lqDeq_valid_pulses": count_pulses(
            ldin_window, "toLsqEnqCtrl_lqDeq_valid"
        ),
        "sqDeq_valid_pulses": count_pulses(
            ldin_window, "toLsqEnqCtrl_sqDeq_valid"
        ),
    }
    env.checker.check_fields(
        "M-ENQ-GATE-MULTILANE",
        expected={
            "lqDeqPtr_value": 1,
            "toLsqEnqCtrl_lqDeq_valid": 1,
            "toLsqEnqCtrl_lqDeq_bits": 1,
            "sqDeqPtr_value": 0,
            "sqEmpty": 0,
            "sqFull": 0,
            "lqDeq_valid_pulses": 1,
            "sqDeq_valid_pulses": 0,
        },
        actual=actual,
    )

    # Invalid lane2 payload (lqIdx=1, robIdx=9) must not have allocated a Load.
    neg_ldin = (
        await env.pulse(
            ldin_fields(0, 9, 1, 0x2000, nc=0, mmio=0, cause0=0, update=1),
            settle_cycles=0,
        )
    )[0]
    neg_window = [neg_ldin] + await env.steps(5)
    assert all(rec.post_int("lqDeqPtr_value") == 1 for rec in neg_window)
    env.checker.check_fields(
        "M-ENQ-GATE-MULTILANE",
        expected={
            "lqDeqPtr_value": 1,
            "lqDeq_valid_pulses": 0,
            "sqDeqPtr_value": 0,
            "sqEmpty": 0,
            "sqFull": 0,
        },
        actual={
            "lqDeqPtr_value": neg_window[-1].post_int("lqDeqPtr_value"),
            "lqDeq_valid_pulses": count_pulses(
                neg_window, "toLsqEnqCtrl_lqDeq_valid"
            ),
            "sqDeqPtr_value": neg_window[-1].post_int("sqDeqPtr_value"),
            "sqEmpty": neg_window[-1].post_int("sqEmpty"),
            "sqFull": neg_window[-1].post_int("sqFull"),
        },
    )

    # Two Stores were allocated by lane1 (rob8, sq_idx0) and lane3 (rob10,
    # sq_idx1).  Drive legal STA/STA_RE/STD for both entries and retire both;
    # two distinct sbuffer addresses must appear, proving each Store lane was
    # allocated exactly once and no extra Store came from the invalid lane.
    await setup_store_entry(
        env, sq_idx=0, rob=8, paddr=0x3000, data=0x1111222233334444
    )
    await setup_store_entry(
        env, sq_idx=1, rob=10, paddr=0x4000, data=0x5555666677778888
    )
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 11,
            "rob_pendingPtr_isFormer": 0,
            "rob_headIsLoad": 0,
            "sbuffer_req_0_ready": 1,
            "sbuffer_req_1_ready": 1,
        }
    )
    drain = await env.steps(16)
    addrs = []
    for rec in drain:
        if rec.post_int("sbuffer_req_0_valid") == 1:
            addrs.append(rec.post_int("sbuffer_req_0_bits_addr"))
        if rec.post_int("sbuffer_req_1_valid") == 1:
            addrs.append(rec.post_int("sbuffer_req_1_bits_addr"))
    env.checker.check_fields(
        "M-ENQ-GATE-MULTILANE",
        expected={
            "sbuffer_addr_total": 2,
            "addr_0x3000_count": 1,
            "addr_0x4000_count": 1,
        },
        actual={
            "sbuffer_addr_total": len(addrs),
            "addr_0x3000_count": addrs.count(0x3000),
            "addr_0x4000_count": addrs.count(0x4000),
        },
    )
    final = drain[-1]
    env.checker.check_fields(
        "M-ENQ-GATE-MULTILANE",
        expected={
            "sqEmpty": 1,
            "sqFull": 0,
            "sqDeqPtr_value": 2,
            "lqDeqPtr_value": 1,
            "toLsqEnqCtrl_sqDeq_valid": 0,
            "toLsqEnqCtrl_lqDeq_valid": 0,
            "sqDeq_total_bits": 2,
        },
        actual={
            "sqEmpty": final.post_int("sqEmpty"),
            "sqFull": final.post_int("sqFull"),
            "sqDeqPtr_value": final.post_int("sqDeqPtr_value"),
            "lqDeqPtr_value": final.post_int("lqDeqPtr_value"),
            "toLsqEnqCtrl_sqDeq_valid": final.post_int(
                "toLsqEnqCtrl_sqDeq_valid"
            ),
            "toLsqEnqCtrl_lqDeq_valid": final.post_int(
                "toLsqEnqCtrl_lqDeq_valid"
            ),
            "sqDeq_total_bits": sum(
                rec.post_int("toLsqEnqCtrl_sqDeq_bits")
                for rec in drain
                if rec.post_int("toLsqEnqCtrl_sqDeq_valid") == 1
            ),
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.accepted_count == 4
    assert finish.response_count == 0


@pytest.mark.scenario("SC-ALLOC-STATUS-PTR")
@pytest.mark.asyncio
async def test_sc_alloc_status_ptr(env):
    """SC-ALLOC-STATUS-PTR (requirement FC-ALLOC-STATUS).

    Legal stimulus:
    复位释放后按合法流程提交 enq 分配、Load/Store 完成与 brqRedirect 恢复事件，并在每个 posedge 采样 io_sqEmpty、io_sqFull、io_lqDeqPtr_*、io_sqDeqPtr_*、io_issuePtrExt_*、io_toLsqEnqCtrl_*

    Independent expected:
    指针与 deq/redirect 状态按独立队列账本顺序推进，分配/完成/恢复后不出现非法回退或幽灵跳变；toLsqEnqCtrl 恢复信号与内部取消范围一致

    Oracle:
    独立队列占用与指针账本加设计规格 FC-ALLOC-STATUS（inferred）

    Completion obligation:
    每次分配/完成/恢复后有界窗口内公开状态稳定并与账本对齐；未导出 lqEmpty/lqFull 等保持 gap 不计已查
    """
    tx = env.transactions
    reset = await tx.reset(assert_cycles=2, release_cycles=1)
    check_status(
        env,
        "M-ALLOC-STATUS-PTR-ALLOC",
        _alloc_status_expected(),
        snapshot=status_snapshot(reset.last_cycle, "post"),
    )

    # Allocation ledger: one Load at lqIdx0 (rob7) and one Store at sqIdx0
    # (rob8, end pointer 1).
    p_load = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=7, lq=0, sq_end=0, lane=0)
    )
    acc_load = await tx.wait_accepted(p_load, timeout_cycles=4)
    assert acc_load.accepted is True
    check_status(
        env,
        "M-ALLOC-STATUS-PTR-ALLOC",
        _alloc_status_expected(
            sqEmpty=1,
            sqFull=0,
            lqDeqPtr_value=0,
            sqDeqPtr_value=0,
        ),
        snapshot=status_snapshot(acc_load.cycle, "post"),
    )
    p_store = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=8, lq=0, sq_end=1, lane=0)
    )
    acc_store = await tx.wait_accepted(p_store, timeout_cycles=4)
    assert acc_store.accepted is True
    check_status(
        env,
        "M-ALLOC-STATUS-PTR-ALLOC",
        _alloc_status_expected(
            sqEmpty=0,
            sqFull=0,
            lqDeqPtr_value=0,
            sqDeqPtr_value=0,
        ),
        snapshot=status_snapshot(acc_store.cycle, "post"),
    )
    env.checker.sample_coverage(
        "CK-ALLOC-STATUS",
        "ptr_alloc_consistent",
        metadata={
            "scenario": "SC-ALLOC-STATUS-PTR",
            "phase": "alloc",
            "cycle": acc_store.cycle_index,
        },
    )

    # Redirect recovery at robIdx=9: both entries (rob7, rob8) are older and
    # must be kept; redirect pointers must point to the next enqueue positions
    # (1/1) and recoverStall must assert then return low.
    redirect_edge = (
        await env.pulse(
            {
                "brqRedirect_valid": 1,
                "brqRedirect_bits_level": 0,
                "brqRedirect_bits_robIdx_flag": 0,
                "brqRedirect_bits_robIdx_value": 9,
                "brqRedirect_bits_robIdx_isFormer": 0,
            },
            settle_cycles=0,
        )
    )[0]
    redir_window = [redirect_edge] + await env.steps(5)
    lq_redir = [
        rec
        for rec in redir_window
        if rec.post_int("toLsqEnqCtrl_lqRedirectPtr_valid") == 1
    ]
    sq_redir = [
        rec
        for rec in redir_window
        if rec.post_int("toLsqEnqCtrl_sqRedirectPtr_valid") == 1
    ]
    assert len(lq_redir) == 1
    assert len(sq_redir) == 1
    env.checker.check_fields(
        "M-ALLOC-STATUS-PTR-ALLOC",
        expected={
            "toLsqEnqCtrl_lqRedirectPtr_valid": 1,
            "toLsqEnqCtrl_lqRedirectPtr_bits_flag": 0,
            "toLsqEnqCtrl_lqRedirectPtr_bits_value": 1,
        },
        actual=post_fields(
            lq_redir[0],
            (
                "toLsqEnqCtrl_lqRedirectPtr_valid",
                "toLsqEnqCtrl_lqRedirectPtr_bits_flag",
                "toLsqEnqCtrl_lqRedirectPtr_bits_value",
            ),
        ),
    )
    env.checker.check_fields(
        "M-ALLOC-STATUS-PTR-ALLOC",
        expected={
            "toLsqEnqCtrl_sqRedirectPtr_valid": 1,
            "toLsqEnqCtrl_sqRedirectPtr_bits_first_flag": 0,
            "toLsqEnqCtrl_sqRedirectPtr_bits_second_flag": 0,
            "toLsqEnqCtrl_sqRedirectPtr_bits_value": 1,
        },
        actual=post_fields(
            sq_redir[0],
            (
                "toLsqEnqCtrl_sqRedirectPtr_valid",
                "toLsqEnqCtrl_sqRedirectPtr_bits_first_flag",
                "toLsqEnqCtrl_sqRedirectPtr_bits_second_flag",
                "toLsqEnqCtrl_sqRedirectPtr_bits_value",
            ),
        ),
    )
    env.checker.check_fields(
        "M-ALLOC-STATUS-PTR-ALLOC",
        expected={
            "lqRedirectPtr_valid_pulses": 1,
            "sqRedirectPtr_valid_pulses": 1,
            "lqRecoverStall_max": 1,
            "sqRecoverStall_max": 1,
            "lqRecoverStall": 0,
            "sqRecoverStall": 0,
            "lqDeqPtr_value": 0,
            "sqDeqPtr_value": 0,
            "sqEmpty": 0,
            "sqFull": 0,
        },
        actual={
            "lqRedirectPtr_valid_pulses": len(lq_redir),
            "sqRedirectPtr_valid_pulses": len(sq_redir),
            "lqRecoverStall_max": max(
                rec.post_int("toLsqEnqCtrl_lqRecoverStall")
                for rec in redir_window
            ),
            "sqRecoverStall_max": max(
                rec.post_int("toLsqEnqCtrl_sqRecoverStall")
                for rec in redir_window
            ),
            "lqRecoverStall": redir_window[-1].post_int(
                "toLsqEnqCtrl_lqRecoverStall"
            ),
            "sqRecoverStall": redir_window[-1].post_int(
                "toLsqEnqCtrl_sqRecoverStall"
            ),
            "lqDeqPtr_value": redir_window[-1].post_int("lqDeqPtr_value"),
            "sqDeqPtr_value": redir_window[-1].post_int("sqDeqPtr_value"),
            "sqEmpty": redir_window[-1].post_int("sqEmpty"),
            "sqFull": redir_window[-1].post_int("sqFull"),
        },
    )

    # Load completion: lqDeqPtr advances 0->1 and lqDeq_valid pulses once.
    ldin_rec = (
        await env.pulse(
            ldin_fields(0, 7, 0, 0x1000, nc=0, mmio=0, cause0=0, update=1),
            settle_cycles=0,
        )
    )[0]
    load_window = [ldin_rec] + await env.steps(5)
    lq_pulses = [
        rec
        for rec in load_window
        if rec.post_int("toLsqEnqCtrl_lqDeq_valid") == 1
    ]
    assert len(lq_pulses) == 1
    env.checker.check_fields(
        "M-ALLOC-STATUS-PTR-COMPLETE",
        expected={
            "lqDeqPtr_flag": 0,
            "lqDeqPtr_value": 1,
            "toLsqEnqCtrl_lqDeq_valid": 1,
            "toLsqEnqCtrl_lqDeq_bits": 1,
            "sqDeqPtr_value": 0,
            "sqEmpty": 0,
            "sqFull": 0,
            "issuePtrExt_value": 0,
            "toLsqEnqCtrl_sqDeq_valid": 0,
            "toLsqEnqCtrl_lqRedirectPtr_valid": 0,
            "toLsqEnqCtrl_sqRedirectPtr_valid": 0,
            "toLsqEnqCtrl_lqRecoverStall": 0,
            "toLsqEnqCtrl_sqRecoverStall": 0,
        },
        actual=post_fields(
            lq_pulses[0],
            (
                "lqDeqPtr_flag",
                "lqDeqPtr_value",
                "toLsqEnqCtrl_lqDeq_valid",
                "toLsqEnqCtrl_lqDeq_bits",
                "sqDeqPtr_value",
                "sqEmpty",
                "sqFull",
                "issuePtrExt_value",
                "toLsqEnqCtrl_sqDeq_valid",
                "toLsqEnqCtrl_lqRedirectPtr_valid",
                "toLsqEnqCtrl_sqRedirectPtr_valid",
                "toLsqEnqCtrl_lqRecoverStall",
                "toLsqEnqCtrl_sqRecoverStall",
            ),
        ),
    )

    # Store address/data setup and completion: STA_RE advances issuePtrExt to
    # 1, then retiring the Store advances sqDeqPtr to 1, pulses sqDeq_valid,
    # and returns sqEmpty to 1.
    sta_re_rec = await setup_store_entry(
        env, sq_idx=0, rob=8, paddr=0x1000, data=0x1122334455667788
    )
    env.checker.check_fields(
        "M-ALLOC-STATUS-PTR-COMPLETE",
        expected={
            "issuePtrExt_value": 1,
            "sqDeqPtr_value": 0,
            "lqDeqPtr_value": 1,
            "sqEmpty": 0,
            "sqFull": 0,
        },
        actual=post_fields(
            sta_re_rec,
            (
                "issuePtrExt_value",
                "sqDeqPtr_value",
                "lqDeqPtr_value",
                "sqEmpty",
                "sqFull",
            ),
        ),
    )

    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 9,
            "rob_pendingPtr_isFormer": 0,
            "rob_headIsLoad": 0,
            "sbuffer_req_0_ready": 1,
            "sbuffer_req_1_ready": 1,
        }
    )
    store_window = await env.steps(14)
    sq_pulses = [
        rec
        for rec in store_window
        if rec.post_int("toLsqEnqCtrl_sqDeq_valid") == 1
    ]
    assert len(sq_pulses) == 1
    env.checker.check_fields(
        "M-ALLOC-STATUS-PTR-COMPLETE",
        expected={
            "sqDeqPtr_first_flag": 0,
            "sqDeqPtr_second_flag": 0,
            "sqDeqPtr_value": 1,
            "toLsqEnqCtrl_sqDeq_valid": 1,
            "toLsqEnqCtrl_sqDeq_bits": 1,
            "sqEmpty": 1,
            "sqFull": 0,
            "lqDeqPtr_value": 1,
            "issuePtrExt_value": 1,
            "toLsqEnqCtrl_lqDeq_valid": 0,
            "toLsqEnqCtrl_lqRedirectPtr_valid": 0,
            "toLsqEnqCtrl_sqRedirectPtr_valid": 0,
            "toLsqEnqCtrl_lqRecoverStall": 0,
            "toLsqEnqCtrl_sqRecoverStall": 0,
        },
        actual=post_fields(
            sq_pulses[0],
            (
                "sqDeqPtr_first_flag",
                "sqDeqPtr_second_flag",
                "sqDeqPtr_value",
                "toLsqEnqCtrl_sqDeq_valid",
                "toLsqEnqCtrl_sqDeq_bits",
                "sqEmpty",
                "sqFull",
                "lqDeqPtr_value",
                "issuePtrExt_value",
                "toLsqEnqCtrl_lqDeq_valid",
                "toLsqEnqCtrl_lqRedirectPtr_valid",
                "toLsqEnqCtrl_sqRedirectPtr_valid",
                "toLsqEnqCtrl_lqRecoverStall",
                "toLsqEnqCtrl_sqRecoverStall",
            ),
        ),
    )
    sbuf_addrs = []
    for rec in store_window:
        if rec.post_int("sbuffer_req_0_valid") == 1:
            sbuf_addrs.append(rec.post_int("sbuffer_req_0_bits_addr"))
        if rec.post_int("sbuffer_req_1_valid") == 1:
            sbuf_addrs.append(rec.post_int("sbuffer_req_1_bits_addr"))
    env.checker.check_fields(
        "M-ALLOC-STATUS-PTR-COMPLETE",
        expected={"addr_0x1000_count": 1, "sbuffer_addr_total": 1},
        actual={
            "addr_0x1000_count": sbuf_addrs.count(0x1000),
            "sbuffer_addr_total": len(sbuf_addrs),
        },
    )

    # Stable post-completion status.
    final = store_window[-1]
    check_status(
        env,
        "M-ALLOC-STATUS-PTR-COMPLETE",
        _alloc_status_expected(
            sqEmpty=1,
            sqFull=0,
            lqDeqPtr_value=1,
            sqDeqPtr_value=1,
            issuePtrExt_value=1,
        ),
        snapshot=status_snapshot(final, "post"),
    )
    env.checker.sample_coverage(
        "CK-ALLOC-STATUS",
        "ptr_complete_consistent",
        metadata={
            "scenario": "SC-ALLOC-STATUS-PTR",
            "phase": "complete",
            "cycle": final.index,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.accepted_count == 2
    assert finish.response_count == 0


@pytest.mark.scenario("SC-ALLOC-STATUS-SQFULL")
@pytest.mark.asyncio
async def test_sc_alloc_status_sqfull(env):
    """SC-ALLOC-STATUS-SQFULL (requirement FC-ALLOC-STATUS).

    Legal stimulus:
    通过合法 enq/STA/STD 逐步增加 Store 队列占用，覆盖 0、1、边界与排空，逐 posedge 观察 io_sqEmpty 与 io_sqFull 并记录已接受 Store 数

    Independent expected:
    io_sqEmpty 仅在无在途 Store 时为 1，io_sqFull 仅在占用达到真实容量时为 1，二者不出现矛盾；排空后恢复 empty；精确容量值作为单独 gap

    Oracle:
    独立占用账本加设计规格 FC-ALLOC-STATUS（inferred）；真实容量 LQ=120/SQ=64x2 未确认

    Completion obligation:
    每次占用变化逐拍对齐到 empty/full 稳定；排空后必须回到 empty；容量精确边界未确认前不宣称已查
    """
    tx = env.transactions
    reset = await tx.reset(assert_cycles=2, release_cycles=1)
    check_status(
        env,
        "M-ALLOC-STATUS-EMPTY-FULL",
        {
            "sqEmpty": 1,
            "sqFull": 0,
            "sqDeqPtr_value": 0,
        },
        snapshot=status_snapshot(reset.last_cycle, "post"),
    )

    # Occupancy 0 -> 1: one legal Store allocated, completed and drained.
    p1 = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=7, lq=0, sq_end=1, lane=0)
    )
    acc1 = await tx.wait_accepted(p1, timeout_cycles=4)
    assert acc1.accepted is True
    occ1_snapshot = status_snapshot(acc1.cycle, "post")
    check_status(
        env,
        "M-ALLOC-STATUS-EMPTY-FULL",
        {"sqEmpty": 0},
        snapshot=occ1_snapshot,
    )
    await setup_store_entry(
        env, sq_idx=0, rob=7, paddr=0x1000, data=0x1111222233334444
    )
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 8,
            "rob_pendingPtr_isFormer": 0,
            "rob_headIsLoad": 0,
            "sbuffer_req_0_ready": 1,
            "sbuffer_req_1_ready": 1,
        }
    )
    win1 = await env.steps(12)
    sq_pulses1 = [
        rec
        for rec in win1
        if rec.post_int("toLsqEnqCtrl_sqDeq_valid") == 1
    ]
    assert len(sq_pulses1) == 1
    env.checker.check_fields(
        "M-ALLOC-STATUS-EMPTY-FULL",
        expected={
            "sqEmpty": 1,
            "sqFull": 0,
            "sqDeqPtr_value": 1,
            "toLsqEnqCtrl_sqDeq_valid": 1,
            "toLsqEnqCtrl_sqDeq_bits": 1,
            "sqDeq_valid_pulses": 1,
        },
        actual={
            "sqEmpty": sq_pulses1[0].post_int("sqEmpty"),
            "sqFull": sq_pulses1[0].post_int("sqFull"),
            "sqDeqPtr_value": sq_pulses1[0].post_int("sqDeqPtr_value"),
            "toLsqEnqCtrl_sqDeq_valid": sq_pulses1[0].post_int(
                "toLsqEnqCtrl_sqDeq_valid"
            ),
            "toLsqEnqCtrl_sqDeq_bits": sq_pulses1[0].post_int(
                "toLsqEnqCtrl_sqDeq_bits"
            ),
            "sqDeq_valid_pulses": count_pulses(
                win1, "toLsqEnqCtrl_sqDeq_valid"
            ),
        },
    )
    env.driver.clear()
    await env.step()

    # Occupancy 0 -> 1 -> 2: two more Stores allocated together and drained.
    p2 = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=8, lq=0, sq_end=2, lane=0)
    )
    acc2 = await tx.wait_accepted(p2, timeout_cycles=4)
    assert acc2.accepted is True
    check_status(
        env,
        "M-ALLOC-STATUS-EMPTY-FULL",
        {"sqEmpty": 0},
        snapshot=status_snapshot(acc2.cycle, "post"),
    )
    p3 = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=9, lq=0, sq_end=3, lane=0)
    )
    acc3 = await tx.wait_accepted(p3, timeout_cycles=4)
    assert acc3.accepted is True
    occ2_snapshot = status_snapshot(acc3.cycle, "post")
    check_status(
        env,
        "M-ALLOC-STATUS-EMPTY-FULL",
        {"sqEmpty": 0},
        snapshot=occ2_snapshot,
    )
    await setup_store_entry(
        env, sq_idx=1, rob=8, paddr=0x2000, data=0x5555666677778888
    )
    await setup_store_entry(
        env, sq_idx=2, rob=9, paddr=0x3000, data=0x9999AAAABBBBCCCC
    )
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 10,
            "rob_pendingPtr_isFormer": 0,
            "rob_headIsLoad": 0,
            "sbuffer_req_0_ready": 1,
            "sbuffer_req_1_ready": 1,
        }
    )
    win2 = await env.steps(18)
    addrs = []
    for rec in win2:
        if rec.post_int("sbuffer_req_0_valid") == 1:
            addrs.append(rec.post_int("sbuffer_req_0_bits_addr"))
        if rec.post_int("sbuffer_req_1_valid") == 1:
            addrs.append(rec.post_int("sbuffer_req_1_bits_addr"))
    env.checker.check_fields(
        "M-ALLOC-STATUS-EMPTY-FULL",
        expected={
            "addr_0x2000_count": 1,
            "addr_0x3000_count": 1,
            "sbuffer_addr_total": 2,
            "sqDeq_total_bits": 2,
        },
        actual={
            "addr_0x2000_count": addrs.count(0x2000),
            "addr_0x3000_count": addrs.count(0x3000),
            "sbuffer_addr_total": len(addrs),
            "sqDeq_total_bits": sum(
                rec.post_int("toLsqEnqCtrl_sqDeq_bits")
                for rec in win2
                if rec.post_int("toLsqEnqCtrl_sqDeq_valid") == 1
            ),
        },
    )
    final = win2[-1]
    env.checker.check_fields(
        "M-ALLOC-STATUS-EMPTY-FULL",
        expected={
            "sqEmpty": 1,
            "sqFull": 0,
            "sqDeqPtr_value": 3,
            "toLsqEnqCtrl_sqDeq_valid": 0,
        },
        actual={
            "sqEmpty": final.post_int("sqEmpty"),
            "sqFull": final.post_int("sqFull"),
            "sqDeqPtr_value": final.post_int("sqDeqPtr_value"),
            "toLsqEnqCtrl_sqDeq_valid": final.post_int(
                "toLsqEnqCtrl_sqDeq_valid"
            ),
        },
    )

    # Two independent Stores were accepted and both drained, so the queue
    # capacity is at least two; therefore sqFull must not assert at occupancy
    # one.  Exact capacity is deliberately not asserted (gap M-ALLOC-STATUS-
    # CAPACITY).
    env.checker.check_fields(
        "M-ALLOC-STATUS-EMPTY-FULL",
        expected={"sqEmpty": 0, "sqFull": 0},
        actual={
            "sqEmpty": occ1_snapshot["sqEmpty"],
            "sqFull": occ1_snapshot["sqFull"],
        },
    )

    # Across every observed posedge, empty and full must never both be high.
    contradictions = sum(
        1
        for rec in env.history
        if rec.post_int("sqEmpty") == 1 and rec.post_int("sqFull") == 1
    )
    env.checker.check_fields(
        "M-ALLOC-STATUS-EMPTY-FULL",
        expected={"empty_full_contradiction_count": 0},
        actual={"empty_full_contradiction_count": contradictions},
    )
    env.checker.sample_coverage(
        "CK-ALLOC-STATUS",
        "empty_full_boundary",
        metadata={
            "scenario": "SC-ALLOC-STATUS-SQFULL",
            "cycle": final.index,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.accepted_count == 3
    assert finish.response_count == 0


@pytest.mark.scenario("SC-ALLOC-STATUS-MMIOBUSY")
@pytest.mark.asyncio
async def test_sc_alloc_status_mmiobusy(env):
    """SC-ALLOC-STATUS-MMIOBUSY (requirement FC-ALLOC-STATUS).

    Legal stimulus:
    先以合法 MMIO Load/Store 活动使分支 mmioBusy 进入活动状态，在每个 posedge 采样 io_rob_mmioBusy，并在活动前后及 reset 边界观察输出

    Independent expected:
    io_rob_mmioBusy 为时钟沿寄存输出，不在拍间组合跳变，也不被 reset 异步清零；精确等于上一拍内部分支 OR 需要内部可见性，作为单独 gap

    Oracle:
    设计规格 FC-ALLOC-STATUS 与 LsqWrapper.sv 1425-1426 的寄存属性（inferred）；分支 OR 输入未导出

    Completion obligation:
    寄存属性在事件与 reset 边界对照中成立；OR 对齐保持 gap；不把未导出内部分支当已观察
    """
    tx = env.transactions
    reset = await tx.reset(assert_cycles=2, release_cycles=1)
    env.checker.check_fields(
        "M-ALLOC-STATUS-MMIOBUSY-REG",
        expected={"rob_mmioBusy": 0},
        actual={"rob_mmioBusy": reset.last_cycle.post_int("rob_mmioBusy")},
    )

    # Legal MMIO Load activity: ldin with mmio=1 and rob_pendingPtr matching
    # the transaction robIdx.
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    ldin_rec = (
        await env.pulse(
            ldin_fields(0, 7, 0x11, 0x223456000, nc=0, mmio=1, cause0=1, update=1),
            settle_cycles=0,
        )
    )[0]
    seq = [reset.last_cycle, ldin_rec] + await env.steps(8)

    # Registered property: between any two consecutive edges the pre-edge
    # value must equal the previous post-edge value (no combinational jump).
    comb_violations = sum(
        1
        for prev, nxt in zip(seq, seq[1:])
        if nxt.pre_int("rob_mmioBusy") != prev.post_int("rob_mmioBusy")
    )
    transitions = [
        rec
        for rec in seq
        if rec.post_int("rob_mmioBusy") == 1
        and rec.pre_int("rob_mmioBusy") == 0
    ]
    assert len(transitions) >= 1
    transition = transitions[0]
    assert ldin_rec.post_int("rob_mmioBusy") == 0
    active_tail = seq[seq.index(transition) :]
    assert all(rec.post_int("rob_mmioBusy") == 1 for rec in active_tail)

    env.checker.check_fields(
        "M-ALLOC-STATUS-MMIOBUSY-REG",
        expected={
            "rob_mmioBusy_before": 0,
            "transition_pre": 0,
            "transition_post": 1,
            "comb_violation_count": 0,
            "active_tail_hold": 1,
            "active_value": 1,
        },
        actual={
            "rob_mmioBusy_before": reset.last_cycle.post_int("rob_mmioBusy"),
            "transition_pre": transition.pre_int("rob_mmioBusy"),
            "transition_post": transition.post_int("rob_mmioBusy"),
            "comb_violation_count": comb_violations,
            "active_tail_hold": int(
                all(rec.post_int("rob_mmioBusy") == 1 for rec in active_tail)
            ),
            "active_value": seq[-1].post_int("rob_mmioBusy"),
        },
    )

    # Reset boundary: assert reset asynchronously before the next rising edge.
    # The registered output must still hold 1 in the pre snapshot (not
    # asynchronously cleared) and update to 0 only at the clock edge because
    # the internal branch busy state was reset.
    reset_edge = await env.step({"reset": 1})
    env.checker.check_fields(
        "M-ALLOC-STATUS-MMIOBUSY-REG",
        expected={
            "reset_edge_pre": 1,
            "reset_edge_post": 0,
        },
        actual={
            "reset_edge_pre": reset_edge.pre_int("rob_mmioBusy"),
            "reset_edge_post": reset_edge.post_int("rob_mmioBusy"),
        },
    )
    env.driver.clear()
    after_reset = await env.step()
    env.checker.check_fields(
        "M-ALLOC-STATUS-MMIOBUSY-REG",
        expected={"after_reset_pre": 0, "after_reset_post": 0},
        actual={
            "after_reset_pre": after_reset.pre_int("rob_mmioBusy"),
            "after_reset_post": after_reset.post_int("rob_mmioBusy"),
        },
    )
    env.checker.sample_coverage(
        "CK-ALLOC-STATUS",
        "mmio_busy_registered",
        metadata={
            "scenario": "SC-ALLOC-STATUS-MMIOBUSY",
            "cycle": reset_edge.index,
        },
    )

    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0
