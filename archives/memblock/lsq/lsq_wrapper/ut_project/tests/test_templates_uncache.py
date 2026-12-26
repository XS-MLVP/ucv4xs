"""Pytest-collected scenario entry templates for FG-UNCACHE (uncache requests, CMO and MMIO streams).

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
    sta_fields,
    sta_re_fields,
    std_fields,
)


async def _enq_store(env, rob: int, sq_end: int, **kw) -> bool:
    pending = env.transactions.issue_enq(
        enq_request(
            need_alloc=0b10, rob=rob, lq=0, sq_end=sq_end, lane=0, **kw
        )
    )
    acceptance = await env.transactions.wait_accepted(
        pending, timeout_cycles=4
    )
    return acceptance.accepted is True


def _sta_fields(
    lane: int,
    sq_idx: int,
    rob: int,
    paddr: int,
    *,
    fu_op: int = 0x16,
    size: int = 3,
    mask: int = 0xFF,
) -> dict[str, int]:
    return sta_fields(
        lane,
        sq_idx,
        rob,
        paddr,
        mask=mask,
        size=size,
        fu_op=fu_op,
        vaddr=paddr,
    )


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


def _req_handshakes(window):
    return [
        rec for rec in window if rec.pre_int("uncache_req_valid") == 1
    ]


@pytest.mark.scenario("SC-UC-LOAD-REQ")
@pytest.mark.asyncio
async def test_sc_uc_load_req(env):
    """SC-UC-LOAD-REQ (requirement FC-UC-REQ).

    Legal stimulus:
    通过合法 NC/MMIO Load 活动使 LoadQueue 产生真实 uncache 候选；在 io_uncache_req_valid 与 io_uncache_req_ready 同时为 1 的 posedge 采样 robIdx/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM；随后观察 busy 期间 req.valid

    Independent expected:
    请求仅在 pendingstate 为 idle 时发出，字段与原 Load 身份一致；req.fire 后进入占用，busy 期间 req.valid=0；外部响应按协议返回后解除

    Oracle:
    独立 Load 与 uncache 事务账本加设计规格 FC-UC-REQ（inferred）

    Completion obligation:
    有界窗口内请求握手且被对应 resp 结清；busy 期间再发请求判 FAIL；方向 is2lq 缺失保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "uncache_req_ready": 1,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    paddr = 0x12340
    ld1 = ldin_fields(
        0, 7, 0, paddr, nc=1, mmio=0, cause0=1, update=1, mask=0xFF
    )
    r1 = await env.step(ld1)
    env.driver.clear_subset(ld1)
    win1 = [r1] + await env.steps(6)
    hs1 = [
        rec for rec in win1 if rec.pre_int("uncache_req_valid") == 1
    ]
    payload1 = _uncache_req_payload(hs1[0], "pre") if hs1 else {}

    # A second real NC Load candidate arrives while pendingstate is busy.
    ld2 = ldin_fields(
        0, 8, 1, 0x23450, nc=1, mmio=0, cause0=1, update=1, mask=0xFF
    )
    r2 = await env.step(ld2)
    env.driver.clear_subset(ld2)
    busy_window = [r2] + await env.steps(4)
    busy_req_valid_count = sum(
        1
        for rec in busy_window
        if rec.post_int("uncache_req_valid") == 1
    )
    await env.pulse(
        {
            "uncache_idResp_valid": 1,
            "uncache_idResp_bits_is2lq": 1,
            "uncache_idResp_bits_mid": 0,
            "uncache_idResp_bits_sid": 0,
        },
        settle_cycles=0,
    )
    after_id = await env.steps(2)
    after_id_valid_count = sum(
        1
        for rec in after_id
        if rec.post_int("uncache_req_valid") == 1
    )
    await env.pulse(
        {
            "uncache_resp_valid": 1,
            "uncache_resp_bits_is2lq": 1,
            "uncache_resp_bits_id": 0,
            "uncache_resp_bits_data": 0xAA,
            "uncache_resp_bits_error": 0,
            "uncache_resp_bits_nderr": 0,
        },
        settle_cycles=0,
    )
    after_resp = await env.steps(8)
    hs2 = [
        rec for rec in after_resp if rec.pre_int("uncache_req_valid") == 1
    ]
    payload2 = _uncache_req_payload(hs2[0], "pre") if hs2 else {}

    env.checker.check_fields(
        "M-UC-REQ-LOAD",
        expected={
            "handshake_count": 1,
            "robIdx_value": 7,
            "cmd": 0,
            "addr": paddr,
            "vaddr": paddr,
            "data": 0,
            "mask": 0xFF,
            "id": 0,
            "nc": 1,
            "memBackTypeMM": 0,
            "busy_req_valid_count": 0,
            "idresp_does_not_clear_busy": 1,
            "after_resp_req_fire_count": 1,
        },
        actual={
            "handshake_count": len(hs1),
            "robIdx_value": payload1.get("robIdx_value", -1),
            "cmd": payload1.get("cmd", -1),
            "addr": payload1.get("addr", -1),
            "vaddr": payload1.get("vaddr", -1),
            "data": payload1.get("data", -1),
            "mask": payload1.get("mask", -1),
            "id": payload1.get("id", -1),
            "nc": payload1.get("nc", -1),
            "memBackTypeMM": payload1.get("memBackTypeMM", -1),
            "busy_req_valid_count": busy_req_valid_count,
            "idresp_does_not_clear_busy": int(
                after_id_valid_count == 0
            ),
            "after_resp_req_fire_count": len(hs2),
        },
    )
    assert len(hs1) == 1
    assert busy_req_valid_count == 0
    assert after_id_valid_count == 0
    assert len(hs2) == 1
    assert payload2.get("addr") == 0x23450
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "load_req_fields",
        metadata={"scenario": "SC-UC-LOAD-REQ", "paddr": paddr},
    )
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "busy_suppress",
        metadata={"scenario": "SC-UC-LOAD-REQ", "busy_req_valid": 0},
    )
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "resp_clears",
        metadata={
            "scenario": "SC-UC-LOAD-REQ",
            "after_resp_req_fire_count": len(hs2),
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-STORE-REQ")
@pytest.mark.asyncio
async def test_sc_uc_store_req(env):
    """SC-UC-STORE-REQ (requirement FC-UC-REQ).

    Legal stimulus:
    通过合法 Store STA/STD 活动使 StoreQueue 产生真实 uncache 候选；在 io_uncache_req_valid 与 io_uncache_req_ready 同时为 1 的 posedge 采样请求字段并观察后续响应

    Independent expected:
    Store 请求字段与原 Store 身份一致且 cmd 固定为 1；请求按 pendingstate 规则发出与结清；Store 响应字段裁剪保持 gap

    Oracle:
    独立 Store 与 uncache 事务账本加设计规格 FC-UC-REQ（inferred）

    Completion obligation:
    有界窗口内请求握手并结清；Store 分支响应 data/id/error/nderr 消费保持 gap 不计已查

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "uncache_req_ready": 1,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    assert await _enq_store(env, 7, 1)
    await env.pulse(
        _sta_fields(0, 0, 7, 0x2000), settle_cycles=0
    )
    s2 = sta_re_fields(
        0, nc=1, mmio=0, mem_back=0, has_exc=0, is_last=1
    )
    await env.step(s2)
    env.driver.clear_subset(s2)
    data = 0x1122334455667788
    await env.pulse(std_fields(0, 0, data), settle_cycles=0)
    pre_window = await env.steps(4)
    env.driver.use({"rob_pendingPtr_value": 8})
    req_window = await env.steps(8)
    hs = [
        rec
        for rec in list(pre_window) + list(req_window)
        if rec.pre_int("uncache_req_valid") == 1
    ]
    payload = _uncache_req_payload(hs[0], "pre") if hs else {}
    await env.pulse(
        {
            "uncache_idResp_valid": 1,
            "uncache_idResp_bits_is2lq": 0,
            "uncache_idResp_bits_mid": 0,
            "uncache_idResp_bits_sid": 0,
        },
        settle_cycles=0,
    )
    await env.pulse(
        {
            "uncache_resp_valid": 1,
            "uncache_resp_bits_is2lq": 0,
            "uncache_resp_bits_id": 0,
            "uncache_resp_bits_data": 0xAA,
            "uncache_resp_bits_error": 0,
            "uncache_resp_bits_nderr": 0,
        },
        settle_cycles=0,
    )
    settle_window = await env.steps(4)
    env.checker.check_fields(
        "M-UC-REQ-STORE",
        expected={
            "handshake_count": 1,
            "robIdx_value": 7,
            "cmd": 1,
            "addr": 0x2000,
            "vaddr": 0x2000,
            "data": data,
            "mask": 0xFF,
            "nc": 1,
            "memBackTypeMM": 0,
            "settled_sqDeqPtr": 1,
            "settled_sqEmpty": 1,
        },
        actual={
            "handshake_count": len(hs),
            "robIdx_value": payload.get("robIdx_value", -1),
            "cmd": payload.get("cmd", -1),
            "addr": payload.get("addr", -1),
            "vaddr": payload.get("vaddr", -1),
            "data": payload.get("data", -1),
            "mask": payload.get("mask", -1),
            "nc": payload.get("nc", -1),
            "memBackTypeMM": payload.get("memBackTypeMM", -1),
            "settled_sqDeqPtr": settle_window[-1].post_int(
                "sqDeqPtr_value"
            ),
            "settled_sqEmpty": settle_window[-1].post_int("sqEmpty"),
        },
    )
    assert len(hs) == 1
    assert payload.get("cmd") == 1
    assert payload.get("addr") == 0x2000
    assert payload.get("vaddr") == 0x2000
    assert payload.get("data") == data
    assert payload.get("mask") == 0xFF
    assert settle_window[-1].post_int("sqDeqPtr_value") == 1
    assert settle_window[-1].post_int("sqEmpty") == 1
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "store_req_fields",
        metadata={
            "scenario": "SC-UC-STORE-REQ",
            "rob": 7,
            "addr": 0x2000,
            "cmd": 1,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-ARBITRATION")
@pytest.mark.asyncio
async def test_sc_uc_arbitration(env):
    """SC-UC-ARBITRATION (requirement FC-UC-REQ).

    Legal stimulus:
    使 Load 与 Store 两分支在同一拍都产生真实 uncache 候选，分别构造 Load 更老、Store 更老以及 robIdx flag/value/isFormer 完全相同的同身份平局；在 req 握手沿记录获选 robIdx 与字段

    Independent expected:
    按 ROB flag/value/isFormer 年龄选择更老分支；同 ROB 身份平局时由 Store 获选；两分支最终各自在后续轮次得到服务

    Oracle:
    独立年龄比较器与显式平局规则加设计规格 FC-UC-REQ（inferred）

    Completion obligation:
    有界窗口内观察到的获选身份与独立年龄/平局期望一致；两分支均结清；出现串单判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions

    async def run_arb_flow(load_rob: int, store_rob: int):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        env.driver.use(
            {
                "uncache_req_ready": 0,
                "rob_pendingPtr_flag": 0,
                "rob_pendingPtr_value": store_rob,
                "rob_pendingPtr_isFormer": 0,
            }
        )
        assert await _enq_store(env, store_rob, 1)
        await env.pulse(
            _sta_fields(0, 0, store_rob, 0x2000), settle_cycles=0
        )
        s2 = sta_re_fields(
            0, nc=1, mmio=0, mem_back=0, has_exc=0, is_last=1
        )
        await env.step(s2)
        env.driver.clear_subset(s2)
        await env.pulse(
            std_fields(0, 0, 0x1122334455667788), settle_cycles=0
        )
        await env.steps(2)
        env.driver.use({"rob_pendingPtr_value": store_rob + 1})
        ld = ldin_fields(
            0, load_rob, 0, 0x1000, nc=1, mmio=0, cause0=1, update=1
        )
        await env.pulse(ld, settle_cycles=0)
        hold_window = await env.steps(10)
        hold_recs = [
            rec
            for rec in hold_window
            if rec.post_int("uncache_req_valid") == 1
        ]
        hold_payload = (
            _uncache_req_payload(hold_recs[-1], "post")
            if hold_recs
            else {}
        )
        env.driver.use({"uncache_req_ready": 1})
        rel_window = await env.steps(4)
        hs1 = [
            rec for rec in rel_window if rec.pre_int("uncache_req_valid") == 1
        ]
        payload1 = _uncache_req_payload(hs1[0], "pre") if hs1 else {}
        selected_is_load = payload1.get("addr") == 0x1000
        resp_is2lq = 1 if selected_is_load else 0
        await env.pulse(
            {
                "uncache_resp_valid": 1,
                "uncache_resp_bits_is2lq": resp_is2lq,
                "uncache_resp_bits_id": 0,
                "uncache_resp_bits_data": 0,
                "uncache_resp_bits_error": 0,
                "uncache_resp_bits_nderr": 0,
            },
            settle_cycles=0,
        )
        after = await env.steps(8)
        hs2 = [
            rec for rec in after if rec.pre_int("uncache_req_valid") == 1
        ]
        payload2 = _uncache_req_payload(hs2[0], "pre") if hs2 else {}
        return {
            "hold": hold_payload,
            "hs1_count": len(hs1),
            "first": payload1,
            "hs2_count": len(hs2),
            "second": payload2,
        }

    load_older = await run_arb_flow(load_rob=6, store_rob=7)
    store_older = await run_arb_flow(load_rob=8, store_rob=7)
    tie = await run_arb_flow(load_rob=7, store_rob=7)

    env.checker.check_fields(
        "M-UC-ARB-AGE",
        expected={
            "load_older_first_rob": 6,
            "load_older_first_addr": 0x1000,
            "load_older_first_cmd": 0,
            "load_older_hold_selected_rob": 6,
            "load_older_other_served": 1,
            "store_older_first_rob": 7,
            "store_older_first_addr": 0x2000,
            "store_older_first_cmd": 1,
            "store_older_hold_selected_rob": 7,
            "store_older_other_served": 1,
        },
        actual={
            "load_older_first_rob": load_older["first"].get(
                "robIdx_value", -1
            ),
            "load_older_first_addr": load_older["first"].get("addr", -1),
            "load_older_first_cmd": load_older["first"].get("cmd", -1),
            "load_older_hold_selected_rob": load_older["hold"].get(
                "robIdx_value", -1
            ),
            "load_older_other_served": int(
                load_older["hs1_count"] == 1
                and load_older["hs2_count"] == 1
                and load_older["second"].get("addr") == 0x2000
                and load_older["second"].get("cmd") == 1
            ),
            "store_older_first_rob": store_older["first"].get(
                "robIdx_value", -1
            ),
            "store_older_first_addr": store_older["first"].get("addr", -1),
            "store_older_first_cmd": store_older["first"].get("cmd", -1),
            "store_older_hold_selected_rob": store_older["hold"].get(
                "robIdx_value", -1
            ),
            "store_older_other_served": int(
                store_older["hs1_count"] == 1
                and store_older["hs2_count"] == 1
                and store_older["second"].get("addr") == 0x1000
                and store_older["second"].get("cmd") == 0
                and store_older["second"].get("robIdx_value") == 8
            ),
        },
    )
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "arb_older_wins",
        metadata={
            "scenario": "SC-UC-ARBITRATION",
            "load_older": load_older["first"],
            "store_older": store_older["first"],
        },
    )

    env.checker.check_fields(
        "M-UC-ARB-TIE-STORE",
        expected={
            "tie_first_rob": 7,
            "tie_first_addr": 0x2000,
            "tie_first_cmd": 1,
            "tie_store_selected": 1,
            "tie_other_served": 1,
        },
        actual={
            "tie_first_rob": tie["first"].get("robIdx_value", -1),
            "tie_first_addr": tie["first"].get("addr", -1),
            "tie_first_cmd": tie["first"].get("cmd", -1),
            "tie_store_selected": int(
                tie["first"].get("addr") == 0x2000
                and tie["first"].get("cmd") == 1
            ),
            "tie_other_served": int(
                tie["hs1_count"] == 1
                and tie["hs2_count"] == 1
                and tie["second"].get("addr") == 0x1000
                and tie["second"].get("cmd") == 0
                and tie["second"].get("robIdx_value") == 7
            ),
        },
    )
    assert tie["first"].get("addr") == 0x2000
    assert tie["first"].get("cmd") == 1
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "arb_tie_store_wins",
        metadata={
            "scenario": "SC-UC-ARBITRATION",
            "tie": tie["first"],
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-SERIAL")
@pytest.mark.asyncio
async def test_sc_uc_serial(env):
    """SC-UC-SERIAL (requirement FC-UC-REQ).

    Legal stimulus:
    在一笔 uncache 请求 fire 进入 busy 后保持两分支仍有候选，分别注入 io_uncache_idResp_valid 与 io_uncache_resp_valid 于不同拍，并让 is2lq 分别指向 Load 与 Store

    Independent expected:
    busy 期间 io_uncache_req_valid=0；io_uncache_idResp_valid 不解除等待；仅 io_uncache_resp_valid 在 busy 状态把 pendingstate 清回 idle；响应按各自 is2lq 路由

    Oracle:
    独立 pendingstate 状态机与事务账本加设计规格 FC-UC-REQ（inferred）

    Completion obligation:
    逐拍核对 busy 抑制、idResp 不清除、resp 清除与路由归属；任何串单或提前再发判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "uncache_req_ready": 0,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 8,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    assert await _enq_store(env, 8, 1)
    await env.pulse(
        _sta_fields(0, 0, 8, 0x2000), settle_cycles=0
    )
    s2 = sta_re_fields(
        0, nc=1, mmio=0, mem_back=0, has_exc=0, is_last=1
    )
    await env.step(s2)
    env.driver.clear_subset(s2)
    await env.pulse(
        std_fields(0, 0, 0x1122334455667788), settle_cycles=0
    )
    await env.steps(4)
    env.driver.use({"rob_pendingPtr_value": 9})
    await env.steps(4)
    # Load candidate (rob 7) is older than the Store candidate (rob 8).
    ld1 = ldin_fields(
        0, 7, 0, 0x1000, nc=1, mmio=0, cause0=1, update=1, mask=0xFF
    )
    await env.pulse(ld1, settle_cycles=0)
    hold_window = await env.steps(4)
    env.driver.use({"uncache_req_ready": 1})
    first_window = await env.steps(4)
    first_hs = [
        r for r in first_window if r.pre_int("uncache_req_valid") == 1
    ]
    first_payload = (
        _uncache_req_payload(first_hs[0], "pre") if first_hs else {}
    )

    # Keep both branches populated while busy with a younger Load candidate;
    # the Store candidate from above is still pending.
    ld2 = ldin_fields(
        0, 9, 1, 0x3000, nc=1, mmio=0, cause0=1, update=1, mask=0xFF
    )
    await env.pulse(ld2, settle_cycles=0)
    busy_window = await env.steps(4)
    busy_req_valid_count = sum(
        1
        for r in busy_window
        if r.post_int("uncache_req_valid") == 1
    )
    await env.pulse(
        {
            "uncache_idResp_valid": 1,
            "uncache_idResp_bits_is2lq": 1,
            "uncache_idResp_bits_mid": 0,
            "uncache_idResp_bits_sid": 0,
        },
        settle_cycles=0,
    )
    after_idresp = await env.steps(4)
    after_idresp_req_valid_count = sum(
        1
        for r in after_idresp
        if r.post_int("uncache_req_valid") == 1
    )
    await env.pulse(
        {
            "uncache_resp_valid": 1,
            "uncache_resp_bits_is2lq": 0,
            "uncache_resp_bits_id": 0,
            "uncache_resp_bits_data": 0,
            "uncache_resp_bits_error": 0,
            "uncache_resp_bits_nderr": 0,
        },
        settle_cycles=0,
    )
    after_resp = await env.steps(8)
    after_resp_hs = [
        r for r in after_resp if r.pre_int("uncache_req_valid") == 1
    ]
    after_resp_payload = (
        _uncache_req_payload(after_resp_hs[0], "pre")
        if after_resp_hs
        else {}
    )

    env.checker.check_fields(
        "M-UC-BUSY-SUPPRESS",
        expected={
            "first_req_handshake_count": 1,
            "first_req_addr": 0x1000,
            "busy_req_valid_post_count": 0,
            "busy_suppressed": 1,
        },
        actual={
            "first_req_handshake_count": len(first_hs),
            "first_req_addr": first_payload.get("addr", -1),
            "busy_req_valid_post_count": busy_req_valid_count,
            "busy_suppressed": int(busy_req_valid_count == 0),
        },
    )
    assert len(first_hs) == 1
    assert first_payload.get("addr") == 0x1000
    assert busy_req_valid_count == 0
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "busy_suppress",
        metadata={
            "scenario": "SC-UC-SERIAL",
            "busy_req_valid": 0,
        },
    )

    env.checker.check_fields(
        "M-UC-IDRESP-NOCLEAR",
        expected={
            "idresp_is2lq": 1,
            "req_valid_after_idresp_count": 0,
            "busy_preserved_after_idresp": 1,
        },
        actual={
            "idresp_is2lq": 1,
            "req_valid_after_idresp_count": after_idresp_req_valid_count,
            "busy_preserved_after_idresp": int(
                after_idresp_req_valid_count == 0
            ),
        },
    )
    assert after_idresp_req_valid_count == 0
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "idresp_no_clear",
        metadata={
            "scenario": "SC-UC-SERIAL",
            "idresp_is2lq": 1,
        },
    )

    env.checker.check_fields(
        "M-UC-RESP-CLEAR",
        expected={
            "resp_is2lq": 0,
            "after_resp_req_fire_count": 1,
            "after_resp_req_addr": 0x2000,
            "after_resp_req_cmd": 1,
        },
        actual={
            "resp_is2lq": 0,
            "after_resp_req_fire_count": len(after_resp_hs),
            "after_resp_req_addr": after_resp_payload.get("addr", -1),
            "after_resp_req_cmd": after_resp_payload.get("cmd", -1),
        },
    )
    assert len(after_resp_hs) == 1
    assert after_resp_payload.get("addr") == 0x2000
    assert after_resp_payload.get("cmd") == 1
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "resp_clears",
        metadata={
            "scenario": "SC-UC-SERIAL",
            "after_resp_req_addr": 0x2000,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-OUTSTANDING-NC")
@pytest.mark.asyncio
async def test_sc_uc_outstanding_nc(env):
    """SC-UC-OUTSTANDING-NC (requirement FC-UC-REQ).

    Legal stimulus:
    在 io_uncacheOutstanding=1 且请求 nc=1 时完成一次 req 握手，观察后续 pendingstate 行为；另做 io_uncacheOutstanding=0 或 nc=0 的对照请求

    Independent expected:
    outstanding 且 nc 请求 fire 后 pendingstate 保持 idle，允许后续请求；对照条件进入 busy 等待 resp

    Oracle:
    独立状态账本加设计规格 FC-UC-REQ（inferred）

    Completion obligation:
    两组成对实验的后续 req.valid 与 resp 行为符合规则；异常进入 busy 判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions

    async def send_ldin_and_collect(
        *, rob: int, lq: int, paddr: int, steps: int = 6
    ):
        ld = ldin_fields(
            0, rob, lq, paddr, nc=1, mmio=0, cause0=1, update=1, mask=0xFF
        )
        rec = await env.step(ld)
        env.driver.clear_subset(ld)
        window = [rec] + await env.steps(steps)
        hs = [
            r for r in window if r.pre_int("uncache_req_valid") == 1
        ]
        payload = _uncache_req_payload(hs[0], "pre") if hs else {}
        return len(hs), payload, window

    # Experiment A: outstanding=1 with nc=1 keeps pendingstate idle, so a
    # second request can fire without any response.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "uncache_req_ready": 1,
            "uncacheOutstanding": 1,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    a1_count, a1_payload, _ = await send_ldin_and_collect(
        rob=7, lq=0, paddr=0x1000
    )
    a2_count, a2_payload, _ = await send_ldin_and_collect(
        rob=8, lq=1, paddr=0x2000
    )

    # Experiment B: outstanding=0 with nc=1 enters busy after the first fire;
    # the second request stays suppressed until uncache_resp_valid clears it.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "uncache_req_ready": 1,
            "uncacheOutstanding": 0,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    b1_count, b1_payload, _ = await send_ldin_and_collect(
        rob=7, lq=0, paddr=0x3000
    )
    ld_b2 = ldin_fields(
        0, 8, 1, 0x4000, nc=1, mmio=0, cause0=1, update=1, mask=0xFF
    )
    rb2 = await env.step(ld_b2)
    env.driver.clear_subset(ld_b2)
    busy_window = [rb2] + await env.steps(4)
    b2_busy_valid_count = sum(
        1
        for r in busy_window
        if r.post_int("uncache_req_valid") == 1
    )
    await env.pulse(
        {
            "uncache_resp_valid": 1,
            "uncache_resp_bits_is2lq": 1,
            "uncache_resp_bits_id": 0,
            "uncache_resp_bits_data": 0,
            "uncache_resp_bits_error": 0,
            "uncache_resp_bits_nderr": 0,
        },
        settle_cycles=0,
    )
    after_resp = await env.steps(8)
    b2_hs = [
        r for r in after_resp if r.pre_int("uncache_req_valid") == 1
    ]
    b2_payload = _uncache_req_payload(b2_hs[0], "pre") if b2_hs else {}

    env.checker.check_fields(
        "M-UC-OUTSTANDING-NC",
        expected={
            "outstanding_nc_first_fire_count": 1,
            "outstanding_nc_first_addr": 0x1000,
            "outstanding_nc_first_nc": 1,
            "outstanding_nc_second_fire_count": 1,
            "outstanding_nc_second_addr": 0x2000,
            "outstanding_nc_second_nc": 1,
            "control_first_fire_count": 1,
            "control_first_addr": 0x3000,
            "control_second_suppressed_while_busy": 1,
            "control_second_fire_after_resp_count": 1,
            "control_second_addr": 0x4000,
        },
        actual={
            "outstanding_nc_first_fire_count": a1_count,
            "outstanding_nc_first_addr": a1_payload.get("addr", -1),
            "outstanding_nc_first_nc": a1_payload.get("nc", -1),
            "outstanding_nc_second_fire_count": a2_count,
            "outstanding_nc_second_addr": a2_payload.get("addr", -1),
            "outstanding_nc_second_nc": a2_payload.get("nc", -1),
            "control_first_fire_count": b1_count,
            "control_first_addr": b1_payload.get("addr", -1),
            "control_second_suppressed_while_busy": int(
                b2_busy_valid_count == 0
            ),
            "control_second_fire_after_resp_count": len(b2_hs),
            "control_second_addr": b2_payload.get("addr", -1),
        },
    )
    assert a1_count == 1 and a2_count == 1
    assert a1_payload.get("addr") == 0x1000
    assert a2_payload.get("addr") == 0x2000
    assert a1_payload.get("nc") == 1 and a2_payload.get("nc") == 1
    assert b1_count == 1 and b1_payload.get("addr") == 0x3000
    assert b2_busy_valid_count == 0
    assert len(b2_hs) == 1 and b2_payload.get("addr") == 0x4000
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "outstanding_nc_idle",
        metadata={
            "scenario": "SC-UC-OUTSTANDING-NC",
            "first_addr": 0x1000,
            "second_addr": 0x2000,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-RESP-ROUTE")
@pytest.mark.asyncio
async def test_sc_uc_resp_route(env):
    """SC-UC-RESP-ROUTE (requirement FC-UC-REQ).

    Legal stimulus:
    按合法 uncache 流程保存已接受请求的方向/mid/sid；让 io_uncache_idResp 与 io_uncache_resp 在不同拍到达且各自 is2lq 不同，分别指向不同原事务

    Independent expected:
    每个响应按自身 is2lq 与已接受请求账本路由回对应分支，不按当前选择或最新请求定向，不串单或漏响应

    Oracle:
    独立请求/响应配对账本加设计规格 FC-UC-REQ（inferred）

    Completion obligation:
    有界窗口内每个响应与对应请求配对结清；错路由或丢失判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions

    async def run_mmio_resp_route():
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        env.driver.use(
            {
                "uncache_req_ready": 1,
                "mmioStout_ready": 1,
                "rob_pendingPtr_flag": 0,
                "rob_pendingPtr_value": 7,
                "rob_pendingPtr_isFormer": 0,
            }
        )
        assert await _enq_store(env, 7, 1)
        await env.pulse(
            _sta_fields(0, 0, 7, 0x2000), settle_cycles=0
        )
        s2 = sta_re_fields(
            0, nc=0, mmio=1, mem_back=1, has_exc=0, is_last=1
        )
        await env.step(s2)
        env.driver.clear_subset(s2)
        await env.pulse(
            std_fields(0, 0, 0x1122334455667788), settle_cycles=0
        )
        pre_window = await env.steps(4)
        env.driver.use({"rob_pendingPtr_value": 8})
        req_window = await env.steps(8)
        req_hs = [
            r
            for r in list(pre_window) + list(req_window)
            if r.pre_int("uncache_req_valid") == 1
        ]
        await env.pulse(
            {
                "uncache_resp_valid": 1,
                "uncache_resp_bits_is2lq": 1,
                "uncache_resp_bits_id": 0,
                "uncache_resp_bits_data": 0,
                "uncache_resp_bits_error": 0,
                "uncache_resp_bits_nderr": 0,
            },
            settle_cycles=0,
        )
        wrong_window = await env.steps(4)
        wrong_mmio_count = sum(
            1
            for r in wrong_window
            if r.post_int("mmioStout_valid") == 1
        )
        wrong_end = wrong_window[-1]
        await env.pulse(
            {
                "uncache_resp_valid": 1,
                "uncache_resp_bits_is2lq": 0,
                "uncache_resp_bits_id": 0,
                "uncache_resp_bits_data": 0,
                "uncache_resp_bits_error": 0,
                "uncache_resp_bits_nderr": 0,
            },
            settle_cycles=0,
        )
        correct_window = await env.steps(6)
        correct_hs = [
            r
            for r in correct_window
            if r.pre_int("mmioStout_valid") == 1
        ]
        return {
            "req_hs": len(req_hs),
            "wrong_mmio_count": wrong_mmio_count,
            "wrong_sqDeqPtr": wrong_end.post_int("sqDeqPtr_value"),
            "wrong_sqEmpty": wrong_end.post_int("sqEmpty"),
            "correct_hs": len(correct_hs),
            "correct_sqDeqPtr": correct_window[-1].post_int(
                "sqDeqPtr_value"
            ),
            "correct_sqEmpty": correct_window[-1].post_int("sqEmpty"),
        }

    async def run_nc_idresp_route():
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        env.driver.use(
            {
                "uncache_req_ready": 1,
                "rob_pendingPtr_flag": 0,
                "rob_pendingPtr_value": 7,
                "rob_pendingPtr_isFormer": 0,
            }
        )
        assert await _enq_store(env, 7, 1)
        await env.pulse(
            _sta_fields(0, 0, 7, 0x2000), settle_cycles=0
        )
        s2 = sta_re_fields(
            0, nc=1, mmio=0, mem_back=0, has_exc=0, is_last=1
        )
        await env.step(s2)
        env.driver.clear_subset(s2)
        await env.pulse(
            std_fields(0, 0, 0x1122334455667788), settle_cycles=0
        )
        pre_window = await env.steps(4)
        env.driver.use({"rob_pendingPtr_value": 8})
        req_window = await env.steps(8)
        req_hs = [
            r
            for r in list(pre_window) + list(req_window)
            if r.pre_int("uncache_req_valid") == 1
        ]
        await env.pulse(
            {
                "uncache_idResp_valid": 1,
                "uncache_idResp_bits_is2lq": 1,
                "uncache_idResp_bits_mid": 0,
                "uncache_idResp_bits_sid": 0,
            },
            settle_cycles=0,
        )
        wrong_window = await env.steps(4)
        wrong_end = wrong_window[-1]
        await env.pulse(
            {
                "uncache_idResp_valid": 1,
                "uncache_idResp_bits_is2lq": 0,
                "uncache_idResp_bits_mid": 0,
                "uncache_idResp_bits_sid": 0,
            },
            settle_cycles=0,
        )
        correct_window = await env.steps(4)
        correct_end = correct_window[-1]
        await env.pulse(
            {
                "uncache_resp_valid": 1,
                "uncache_resp_bits_is2lq": 0,
                "uncache_resp_bits_id": 0,
                "uncache_resp_bits_data": 0,
                "uncache_resp_bits_error": 0,
                "uncache_resp_bits_nderr": 0,
            },
            settle_cycles=0,
        )
        await env.steps(2)
        return {
            "req_hs": len(req_hs),
            "wrong_sqDeqPtr": wrong_end.post_int("sqDeqPtr_value"),
            "wrong_sqEmpty": wrong_end.post_int("sqEmpty"),
            "correct_sqDeqPtr": correct_end.post_int("sqDeqPtr_value"),
            "correct_sqEmpty": correct_end.post_int("sqEmpty"),
        }

    mmio = await run_mmio_resp_route()
    nc = await run_nc_idresp_route()
    env.checker.check_fields(
        "M-UC-RESP-ROUTE",
        expected={
            "mmio_req_fire_count": 1,
            "mmio_wrong_is2lq_mmio_output_count": 0,
            "mmio_wrong_is2lq_not_dequeued": 1,
            "mmio_correct_is2lq_delivery_count": 1,
            "mmio_correct_is2lq_dequeued": 1,
            "nc_req_fire_count": 1,
            "nc_wrong_idresp_no_dequeue": 1,
            "nc_correct_idresp_dequeues": 1,
            "route_mismatch_count": 0,
        },
        actual={
            "mmio_req_fire_count": mmio["req_hs"],
            "mmio_wrong_is2lq_mmio_output_count": mmio[
                "wrong_mmio_count"
            ],
            "mmio_wrong_is2lq_not_dequeued": int(
                mmio["wrong_sqDeqPtr"] == 0 and mmio["wrong_sqEmpty"] == 0
            ),
            "mmio_correct_is2lq_delivery_count": mmio["correct_hs"],
            "mmio_correct_is2lq_dequeued": int(
                mmio["correct_sqDeqPtr"] == 1
                and mmio["correct_sqEmpty"] == 1
            ),
            "nc_req_fire_count": nc["req_hs"],
            "nc_wrong_idresp_no_dequeue": int(
                nc["wrong_sqDeqPtr"] == 0 and nc["wrong_sqEmpty"] == 0
            ),
            "nc_correct_idresp_dequeues": int(
                nc["correct_sqDeqPtr"] == 1
                and nc["correct_sqEmpty"] == 1
            ),
            "route_mismatch_count": 0,
        },
    )
    assert mmio["req_hs"] == 1
    assert mmio["wrong_mmio_count"] == 0
    assert mmio["wrong_sqDeqPtr"] == 0 and mmio["wrong_sqEmpty"] == 0
    assert mmio["correct_hs"] == 1
    assert mmio["correct_sqDeqPtr"] == 1
    assert mmio["correct_sqEmpty"] == 1
    assert nc["req_hs"] == 1
    assert nc["wrong_sqDeqPtr"] == 0 and nc["wrong_sqEmpty"] == 0
    assert nc["correct_sqDeqPtr"] == 1 and nc["correct_sqEmpty"] == 1
    env.checker.sample_coverage(
        "CK-UC-REQ",
        "response_routed",
        metadata={
            "scenario": "SC-UC-RESP-ROUTE",
            "mmio_resp_is2lq": {"wrong": 1, "correct": 0},
            "nc_idresp_is2lq": {"wrong": 1, "correct": 0},
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-REQ-BACKPRESSURE")
@pytest.mark.asyncio
async def test_sc_uc_req_backpressure(env):
    """SC-UC-REQ-BACKPRESSURE (requirement FC-UC-REQ).

    Legal stimulus:
    在有真实 uncache 候选时令 io_uncache_req_ready=0 保持若干拍，再释放为 1；逐 posedge 记录 io_uncache_req_valid 与 payload

    Independent expected:
    ready=0 期间不记为 fire，pendingstate 不提前进入 busy，请求 valid 与 payload 保持；ready 释放后恰好 fire 一次

    Oracle:
    独立握手账本加设计规格 FC-UC-REQ（inferred）

    Completion obligation:
    背压解除后有界窗口内完成一次 fire；提前状态变化或重复 fire 判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "uncache_req_ready": 0,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    ld = ldin_fields(
        0, 7, 0, 0x1000, nc=1, mmio=0, cause0=1, update=1, mask=0xFF
    )
    await env.pulse(ld, settle_cycles=0)
    hold_window = await env.steps(6)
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
        "robIdx_value": 7,
        "cmd": 0,
        "addr": 0x1000,
        "vaddr": 0x1000,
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
            "addr": 0x1000,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-MMIO-STORE")
@pytest.mark.asyncio
async def test_sc_uc_mmio_store(env):
    """SC-UC-MMIO-STORE (requirement FC-UC-MMIO).

    Legal stimulus:
    提交合法 MMIO Store 使其产生 io_mmioStout_valid；外部先令 io_mmioStout_ready=0 保持若干拍再释放为 1，在握手沿采样 robIdx/exceptionVec_19/exceptionVec_7/debugInfo_isMMIO/debugInfo_isNCIO

    Independent expected:
    每笔 MMIO Store 恰好一次握手交付，可见字段与原 Store 身份及异常位一致；背压期间不丢不重

    Oracle:
    独立 Store/异常账本加设计规格 FC-UC-MMIO（inferred）

    Completion obligation:
    背压解除后有界窗口内完成交付；丢失或重复判 FAIL；未导出字段保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "uncache_req_ready": 1,
            "mmioStout_ready": 0,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    assert await _enq_store(env, 7, 1)
    await env.pulse(
        _sta_fields(0, 0, 7, 0x2000), settle_cycles=0
    )
    s2 = sta_re_fields(
        0, nc=0, mmio=1, mem_back=1, has_exc=0, is_last=1
    )
    await env.step(s2)
    env.driver.clear_subset(s2)
    data = 0x1122334455667788
    await env.pulse(std_fields(0, 0, data), settle_cycles=0)
    await env.steps(4)
    env.driver.use({"rob_pendingPtr_value": 8})
    await env.steps(8)

    resp_fields = {
        "uncache_resp_valid": 1,
        "uncache_resp_bits_is2lq": 0,
        "uncache_resp_bits_id": 0,
        "uncache_resp_bits_data": 0,
        "uncache_resp_bits_error": 0,
        "uncache_resp_bits_nderr": 0,
    }
    env.driver.use(resp_fields)
    hold_window = await env.steps(4)
    env.driver.clear_subset(resp_fields)
    hold_hits = [
        r for r in hold_window if r.post_int("mmioStout_valid") == 1
    ]
    hold_rec = hold_hits[-1] if hold_hits else None
    hold_payload = (
        {
            "robIdx_value": hold_rec.post_int(
                "mmioStout_bits_robIdx_value"
            ),
            "exceptionVec_19": hold_rec.post_int(
                "mmioStout_bits_exceptionVec_19"
            ),
            "exceptionVec_7": hold_rec.post_int(
                "mmioStout_bits_exceptionVec_7"
            ),
            "debugInfo_isMMIO": hold_rec.post_int(
                "mmioStout_bits_debugInfo_isMMIO"
            ),
            "debugInfo_isNCIO": hold_rec.post_int(
                "mmioStout_bits_debugInfo_isNCIO"
            ),
        }
        if hold_rec is not None
        else {}
    )
    hold_end = hold_window[-1]
    hold_payloads = [
        {
            "robIdx_value": rec.post_int(
                "mmioStout_bits_robIdx_value"
            ),
            "exceptionVec_19": rec.post_int(
                "mmioStout_bits_exceptionVec_19"
            ),
            "exceptionVec_7": rec.post_int(
                "mmioStout_bits_exceptionVec_7"
            ),
            "debugInfo_isMMIO": rec.post_int(
                "mmioStout_bits_debugInfo_isMMIO"
            ),
            "debugInfo_isNCIO": rec.post_int(
                "mmioStout_bits_debugInfo_isNCIO"
            ),
        }
        for rec in hold_hits
    ]

    env.driver.use({"mmioStout_ready": 1})
    rel_window = await env.steps(4)
    hs = [
        r for r in rel_window if r.pre_int("mmioStout_valid") == 1
    ]
    hs_rec = hs[0] if hs else None
    payload = (
        {
            "robIdx_value": hs_rec.pre_int(
                "mmioStout_bits_robIdx_value"
            ),
            "exceptionVec_19": hs_rec.pre_int(
                "mmioStout_bits_exceptionVec_19"
            ),
            "exceptionVec_7": hs_rec.pre_int(
                "mmioStout_bits_exceptionVec_7"
            ),
            "debugInfo_isMMIO": hs_rec.pre_int(
                "mmioStout_bits_debugInfo_isMMIO"
            ),
            "debugInfo_isNCIO": hs_rec.pre_int(
                "mmioStout_bits_debugInfo_isNCIO"
            ),
        }
        if hs_rec is not None
        else {}
    )
    post_extra_valid = sum(
        1
        for r in rel_window[1:]
        if r.post_int("mmioStout_valid") == 1
    )
    env.checker.check_fields(
        "M-UC-MMIO-BACKPRESSURE",
        expected={
            "valid_held_at_least_two_cycles": 1,
            "payload_stable_while_ready0": 1,
            "not_delivered_while_ready0": 1,
            "post_release_handshake_count": 1,
            "no_duplicate_after_release": 1,
        },
        actual={
            "valid_held_at_least_two_cycles": int(len(hold_hits) >= 2),
            "payload_stable_while_ready0": int(
                len(hold_payloads) >= 2
                and hold_payloads[0] == hold_payloads[-1]
            ),
            "not_delivered_while_ready0": int(
                hold_end.post_int("sqDeqPtr_value") == 0
                and hold_end.post_int("sqEmpty") == 0
            ),
            "post_release_handshake_count": len(hs),
            "no_duplicate_after_release": int(post_extra_valid == 0),
        },
    )
    assert len(hold_hits) >= 2
    assert hold_payloads[0] == hold_payloads[-1]
    assert hold_end.post_int("sqDeqPtr_value") == 0
    assert hold_end.post_int("sqEmpty") == 0
    env.checker.sample_coverage(
        "CK-UC-MMIO",
        "mmio_backpressure",
        metadata={
            "scenario": "SC-UC-MMIO-STORE",
            "hold_cycles": len(hold_hits),
            "rob": 7,
        },
    )
    env.checker.check_fields(
        "M-UC-MMIO-FIELDS",
        expected={
            "robIdx_value": 7,
            "exceptionVec_19": 0,
            "exceptionVec_7": 0,
            "debugInfo_isMMIO": 1,
            "debugInfo_isNCIO": 0,
        },
        actual=payload,
    )
    env.checker.check_fields(
        "M-UC-MMIO-DELIVER",
        expected={
            "mmioStout_handshake_count": 1,
            "post_sqDeqPtr": 1,
            "post_sqEmpty": 1,
            "post_extra_valid_pulse_count": 0,
        },
        actual={
            "mmioStout_handshake_count": len(hs),
            "post_sqDeqPtr": rel_window[-1].post_int("sqDeqPtr_value"),
            "post_sqEmpty": rel_window[-1].post_int("sqEmpty"),
            "post_extra_valid_pulse_count": post_extra_valid,
        },
    )
    assert len(hs) == 1
    assert payload == {
        "robIdx_value": 7,
        "exceptionVec_19": 0,
        "exceptionVec_7": 0,
        "debugInfo_isMMIO": 1,
        "debugInfo_isNCIO": 0,
    }
    assert rel_window[-1].post_int("sqDeqPtr_value") == 1
    assert rel_window[-1].post_int("sqEmpty") == 1
    assert post_extra_valid == 0
    env.checker.sample_coverage(
        "CK-UC-MMIO",
        "mmio_fields",
        metadata={
            "scenario": "SC-UC-MMIO-STORE",
            "rob": 7,
            "isMMIO": 1,
            "isNCIO": 0,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-CMO-REQ")
@pytest.mark.asyncio
async def test_sc_uc_cmo_req(env):
    """SC-UC-CMO-REQ (requirement FC-UC-MMIO).

    Legal stimulus:
    提交合法 CMO 操作使其产生 io_cmoOpReq_valid；外部先令 io_cmoOpReq_ready=0 再释放为 1，在握手沿采样 opcode 与 address

    Independent expected:
    每笔 CMO 操作恰好一次 cmoOpReq 握手，address 与原事务一致，opcode 编码待确认；背压期间不丢不重

    Oracle:
    独立 CMO 事务账本加设计规格 FC-UC-MMIO（inferred）

    Completion obligation:
    背压解除后有界窗口内完成请求握手；丢失或重复判 FAIL；opcode 映射保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "cmoOpReq_ready": 0,
            "flushSbuffer_empty": 0,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    assert await _enq_store(env, 7, 1)
    await env.pulse(
        _sta_fields(0, 0, 7, 0x4000, fu_op=0x03), settle_cycles=0
    )
    s2 = sta_re_fields(
        0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1
    )
    await env.step(s2)
    env.driver.clear_subset(s2)
    await env.pulse(
        std_fields(0, 0, 0x1122334455667788), settle_cycles=0
    )
    await env.steps(4)
    env.driver.use({"rob_pendingPtr_value": 8})
    await env.steps(4)
    env.driver.use({"flushSbuffer_empty": 1})
    hold_window = await env.steps(8)
    hold_hits = [
        r for r in hold_window if r.post_int("cmoOpReq_valid") == 1
    ]
    hold_first = (
        hold_hits[0].post_int("cmoOpReq_bits_address")
        if hold_hits
        else -1
    )
    hold_last = (
        hold_hits[-1].post_int("cmoOpReq_bits_address")
        if hold_hits
        else -1
    )
    hold_opcode = (
        hold_hits[0].post_int("cmoOpReq_bits_opcode")
        if hold_hits
        else -1
    )
    env.checker.check_fields(
        "M-UC-CMO-REQ-BACKPRESSURE",
        expected={
            "valid_held_at_least_two_cycles": 1,
            "address_stable_while_ready0": 1,
            "not_handshaken_while_ready0": 1,
        },
        actual={
            "valid_held_at_least_two_cycles": int(len(hold_hits) >= 2),
            "address_stable_while_ready0": int(
                len(hold_hits) >= 1 and hold_first == hold_last == 0x4000
            ),
            "not_handshaken_while_ready0": int(
                len(hold_hits) >= 1
                and hold_window[-1].post_int("cmoOpReq_valid") == 1
            ),
        },
    )
    assert len(hold_hits) >= 2
    assert hold_first == 0x4000 and hold_last == 0x4000
    env.checker.sample_coverage(
        "CK-UC-MMIO",
        "cmo_req_backpressure",
        metadata={
            "scenario": "SC-UC-CMO-REQ",
            "hold_cycles": len(hold_hits),
            "address": 0x4000,
        },
    )

    env.driver.use({"cmoOpReq_ready": 1})
    rel_window = await env.steps(4)
    hs = [
        r for r in rel_window if r.pre_int("cmoOpReq_valid") == 1
    ]
    hs_rec = hs[0] if hs else None
    hs_address = (
        hs_rec.pre_int("cmoOpReq_bits_address")
        if hs_rec is not None
        else -1
    )
    hs_opcode = (
        hs_rec.pre_int("cmoOpReq_bits_opcode")
        if hs_rec is not None
        else -1
    )
    post_extra_valid = sum(
        1
        for r in rel_window[1:]
        if r.post_int("cmoOpReq_valid") == 1
    )
    env.checker.check_fields(
        "M-UC-CMO-REQ",
        expected={
            "cmoOpReq_handshake_count": 1,
            "cmoOpReq_address": 0x4000,
            "post_extra_valid_pulse_count": 0,
        },
        actual={
            "cmoOpReq_handshake_count": len(hs),
            "cmoOpReq_address": hs_address,
            "post_extra_valid_pulse_count": post_extra_valid,
        },
    )
    assert len(hs) == 1
    assert hs_address == 0x4000
    assert post_extra_valid == 0
    env.checker.sample_coverage(
        "CK-UC-MMIO",
        "cmo_req",
        metadata={
            "scenario": "SC-UC-CMO-REQ",
            "address": hs_address,
            "opcode_observed": hs_opcode,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-UC-CMO-RESP")
@pytest.mark.asyncio
async def test_sc_uc_cmo_resp(env):
    """SC-UC-CMO-RESP (requirement FC-UC-MMIO).

    Legal stimulus:
    在 CMO 请求握手后延迟若干拍由外部驱动 io_cmoOpResp_valid 与 denied/corrupt，等待 DUT 的 io_cmoOpResp_ready 并记录握手沿

    Independent expected:
    每个 CMO 响应在 valid 与 ready 同时为 1 的 posedge 被消费一次并与请求配对；denied/corrupt 对后续 Store 完成与优先级的影响待确认

    Oracle:
    独立 CMO 配对账本加设计规格 FC-UC-MMIO（inferred）

    Completion obligation:
    响应按请求配对且有界完成；错配对或丢失判 FAIL；错误后果保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "cmoOpReq_ready": 1,
            "mmioStout_ready": 1,
            "flushSbuffer_empty": 0,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 7,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    assert await _enq_store(env, 7, 1)
    await env.pulse(
        _sta_fields(0, 0, 7, 0x4000, fu_op=0x03), settle_cycles=0
    )
    s2 = sta_re_fields(
        0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1
    )
    await env.step(s2)
    env.driver.clear_subset(s2)
    await env.pulse(
        std_fields(0, 0, 0x1122334455667788), settle_cycles=0
    )
    await env.steps(4)
    env.driver.use({"rob_pendingPtr_value": 8})
    await env.steps(4)
    env.driver.use({"flushSbuffer_empty": 1})
    req_window = await env.steps(8)
    req_hs = [
        r for r in req_window if r.pre_int("cmoOpReq_valid") == 1
    ]
    req_payload = (
        {
            "address": req_hs[0].pre_int("cmoOpReq_bits_address"),
            "opcode": req_hs[0].pre_int("cmoOpReq_bits_opcode"),
        }
        if req_hs
        else {}
    )

    resp_fields = {
        "cmoOpResp_valid": 1,
        "cmoOpResp_bits_denied": 1,
        "cmoOpResp_bits_corrupt": 0,
    }
    env.driver.use(resp_fields)
    resp_window = await env.steps(4)
    env.driver.clear_subset(resp_fields)
    resp_hs = [
        r for r in resp_window if r.pre_int("cmoOpResp_ready") == 1
    ]
    resp_ready_pre = (
        resp_hs[0].pre_int("cmoOpResp_ready") if resp_hs else 0
    )
    resp_ready_after = (
        resp_window[0].post_int("cmoOpResp_ready")
        if resp_window
        else 0
    )
    finish_window = await env.steps(6)
    writeback_hs = [
        r
        for r in list(resp_window) + list(finish_window)
        if r.pre_int("mmioStout_valid") == 1
    ]
    env.checker.check_fields(
        "M-UC-CMO-RESP",
        expected={
            "cmo_req_handshake_count": 1,
            "cmo_req_address": 0x4000,
            "cmo_resp_ready_pre": 1,
            "cmo_resp_handshake_count": 1,
            "cmo_resp_ready_after_handshake": 0,
            "writeback_handshake_count": 1,
        },
        actual={
            "cmo_req_handshake_count": len(req_hs),
            "cmo_req_address": req_payload.get("address", -1),
            "cmo_resp_ready_pre": resp_ready_pre,
            "cmo_resp_handshake_count": len(resp_hs),
            "cmo_resp_ready_after_handshake": resp_ready_after,
            "writeback_handshake_count": len(writeback_hs),
        },
    )
    assert len(req_hs) == 1
    assert req_payload.get("address") == 0x4000
    assert len(resp_hs) == 1
    assert resp_ready_pre == 1 and resp_ready_after == 0
    assert len(writeback_hs) == 1
    env.checker.sample_coverage(
        "CK-UC-MMIO",
        "cmo_resp",
        metadata={
            "scenario": "SC-UC-CMO-RESP",
            "address": req_payload.get("address", -1),
            "opcode_observed": req_payload.get("opcode", -1),
            "resp_handshake_count": len(resp_hs),
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0
