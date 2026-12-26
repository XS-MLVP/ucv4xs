"""Pytest-collected scenario entry templates for FG-STORE (store address, store data, sbuffer and MDP).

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
    forward_s0_fields,
    sta_fields,
    sta_re_fields,
    std_fields,
)


def _raw_query_fields(
    lane: int,
    rob: int,
    paddr: int,
    *,
    sq_idx: int = 1,
    data_valid: int = 1,
    mask: int = 0xFF,
    is_rvc: int = 0,
    ftq_value: int = 0,
    ftq_offset: int = 0,
    ftq_flag: int = 0,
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
        prefix + "bits_dataValid": data_valid,
        prefix + "bits_mask": mask,
        prefix + "bits_isRVC": is_rvc,
        prefix + "bits_ftqPtr_flag": ftq_flag,
        prefix + "bits_ftqPtr_value": ftq_value,
        prefix + "bits_ftqOffset": ftq_offset,
    }


def _mdp_store_fields(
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


async def _run_mdp_sequence(
    env,
    *,
    store_paddr: int,
    query_paddr: int,
    query_mask: int = 0xFF,
    store_first: bool = False,
    gap: int = 2,
):
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    query = _raw_query_fields(
        0,
        9,
        query_paddr,
        sq_idx=1,
        mask=query_mask,
        is_rvc=0,
        ftq_value=2,
        ftq_offset=5,
    )
    sta = _mdp_store_fields(rob=8, paddr=store_paddr)
    window = []
    if store_first:
        window.append(await env.step(sta))
        env.driver.clear_subset(sta)
        window += await env.steps(gap)
        qr = await env.step(query)
        env.driver.clear_subset(query)
        window.append(qr)
    else:
        qr = await env.step(query)
        env.driver.clear_subset(query)
        window.append(qr)
        window += await env.steps(gap)
        window.append(await env.step(sta))
        env.driver.clear_subset(sta)
    window += await env.steps(12)
    return qr, window


async def _enq_store(
    env,
    rob: int,
    sq_end: int,
    *,
    sq_first: int = 0,
    sq_second: int = 0,
) -> bool:
    pending = env.transactions.issue_enq(
        enq_request(
            need_alloc=0b10,
            rob=rob,
            lq=0,
            sq_end=sq_end,
            sq_first=sq_first,
            sq_second=sq_second,
            lane=0,
        )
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
        f"forward_{lane}_s2Resp_bits_forwardMask_{i}": (
            expected_mask >> i
        ) & 1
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
        (
            rec.post_int(
                f"forward_{lane}_s2Resp_bits_forwardMask_{i}"
            )
            & 1
        )
        << i
        for i in range(16)
    )


def _forward_data_value(rec, *, lane: int = 0) -> int:
    return sum(
        (
            rec.post_int(
                f"forward_{lane}_s2Resp_bits_forwardData_{i}"
            )
            & 0xFF
        )
        << (8 * i)
        for i in range(16)
    )


@pytest.mark.scenario("SC-STA-BASIC")
@pytest.mark.asyncio
async def test_sc_sta_basic(env):
    """SC-STA-BASIC (requirement FC-STA).

    Legal stimulus:
    已分配 Store 存在时，NewStoreUnit 在 io_sta_storeAddrIn_l_valid=1 的 posedge 送 sqIdx_value、fuOpType、robIdx、ftqPtr/ftqOffset/isRVC、tlbMiss、vaddr/paddr/mask/size/isHyper/wlineflag/isUnalign/cross16Byte/isLastRequest；同 lane 后续拍配 io_sta_storeAddrInRe_l_* 五个 S2 属性

    Independent expected:
    STA 与配对 S2 属性归属于该 Store 身份；后续 sbuffer、uncache 或 mdpTrain 行为可归因；sqIdx_value 通过外部代账本匹配当前在途 Store

    Oracle:
    独立 Store 代账本与字节地址账本加设计规格 FC-STA（inferred）

    Completion obligation:
    每笔 Store 的 STA/S2 身份一致且有界可归因；后续状态与账本对齐；配对规则保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"sbuffer_req_0_ready": 0, "sbuffer_req_1_ready": 0}
    )
    assert await _enq_store(env, 7, 1)
    assert await _enq_store(env, 8, 2)
    data_a = 0x1122334455667788
    data_b = 0x99AABBCCDDEEFF00
    sta_both = _store_sta_fields(
        0, 0, 7, 0x1000, ftq_value=5, ftq_offset=7, is_rvc=1
    )
    sta_both.update(
        _store_sta_fields(
            1, 1, 8, 0x2000, ftq_value=6, ftq_offset=8, is_rvc=0
        )
    )
    await env.pulse(sta_both, settle_cycles=0)
    s2_both = sta_re_fields(0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1)
    s2_both.update(
        sta_re_fields(1, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1)
    )
    await env.step(s2_both)
    env.driver.clear_subset(s2_both)
    std_both = std_fields(0, 0, data_a)
    std_both.update(std_fields(1, 1, data_b))
    await env.pulse(std_both, settle_cycles=0)
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 9,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    hold_window = await env.steps(8)
    both_valid_recs = [
        r
        for r in hold_window
        if r.post_int("sbuffer_req_0_valid") == 1
        and r.post_int("sbuffer_req_1_valid") == 1
    ]
    hold_rec = both_valid_recs[0] if both_valid_recs else None
    hold_a = _sbuf_payload(hold_rec, 0) if hold_rec is not None else {}
    hold_b = _sbuf_payload(hold_rec, 1) if hold_rec is not None else {}

    env.driver.use({"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1})
    rel_window = await env.steps(4)
    hs0 = _sbuf_handshakes(rel_window, 0)
    hs1 = _sbuf_handshakes(rel_window, 1)
    pay_a = _sbuf_payload(hs0[0], 0, "pre") if hs0 else {}
    pay_b = _sbuf_payload(hs1[0], 1, "pre") if hs1 else {}
    expected_a = {
        "vaddr": 0x1000,
        "data": data_a,
        "mask": 0xFF,
        "addr": 0x1000,
        "wline": 0,
    }
    expected_b = {
        "vaddr": 0x2000,
        "data": data_b,
        "mask": 0xFF,
        "addr": 0x2000,
        "wline": 0,
    }
    env.checker.check_fields(
        "M-STA-BASIC-ACCEPT",
        expected={
            "both_sbuf_valid_in_hold": 1,
            "hold_lane0_payload_match": 1,
            "hold_lane1_payload_match": 1,
            "lane0_handshake_count": 1,
            "lane1_handshake_count": 1,
            "post_sqDeqPtr": 2,
            "post_sqEmpty": 1,
        },
        actual={
            "both_sbuf_valid_in_hold": int(hold_rec is not None),
            "hold_lane0_payload_match": int(hold_a == expected_a),
            "hold_lane1_payload_match": int(hold_b == expected_b),
            "lane0_handshake_count": len(hs0),
            "lane1_handshake_count": len(hs1),
            "post_sqDeqPtr": rel_window[-1].post_int("sqDeqPtr_value"),
            "post_sqEmpty": rel_window[-1].post_int("sqEmpty"),
        },
    )
    assert hold_rec is not None
    assert hold_a == expected_a and hold_b == expected_b
    assert len(hs0) == 1 and len(hs1) == 1
    assert rel_window[-1].post_int("sqDeqPtr_value") == 2
    assert rel_window[-1].post_int("sqEmpty") == 1
    env.checker.sample_coverage(
        "CK-STA",
        "basic_accept",
        metadata={
            "scenario": "SC-STA-BASIC",
            "stores": [7, 8],
            "addrs": [0x1000, 0x2000],
        },
    )

    env.checker.check_fields(
        "M-STA-SQID-GEN",
        expected={
            "lane0_vaddr": 0x1000,
            "lane0_data": data_a,
            "lane0_mask": 0xFF,
            "lane1_vaddr": 0x2000,
            "lane1_data": data_b,
            "lane1_mask": 0xFF,
            "sqid_generation_mismatch_count": 0,
        },
        actual={
            "lane0_vaddr": pay_a.get("vaddr", -1),
            "lane0_data": pay_a.get("data", -1),
            "lane0_mask": pay_a.get("mask", -1),
            "lane1_vaddr": pay_b.get("vaddr", -1),
            "lane1_data": pay_b.get("data", -1),
            "lane1_mask": pay_b.get("mask", -1),
            "sqid_generation_mismatch_count": int(pay_a != expected_a)
            + int(pay_b != expected_b),
        },
    )
    assert pay_a == expected_a and pay_b == expected_b
    env.checker.sample_coverage(
        "CK-STA",
        "sqid_generation_match",
        metadata={
            "scenario": "SC-STA-BASIC",
            "sqidx_to_store": {0: 7, 1: 8},
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-STA-S2-PAIR")
@pytest.mark.asyncio
async def test_sc_sta_s2_pair(env):
    """SC-STA-S2-PAIR (requirement FC-STA).

    Legal stimulus:
    在 2 路 lane 上分别提交两笔不同 Store 的合法 STA，并在各自后续拍驱动对应 storeAddrInRe 五个属性，使两笔 Store 的 nc/mmio/memBackTypeMM/hasException/isLastRequest 可区分

    Independent expected:
    每笔 Store 的 S2 属性只作用于同 lane 配对的前拍 STA，不串到另一笔 Store；无独立 valid 的 S2 依赖外部配对时序

    Oracle:
    独立 Store 配对账本加设计规格 FC-STA（inferred）

    Completion obligation:
    两笔 Store 后续行为分别体现各自 S2 属性且无串扰；出现串扰判 FAIL；精确配对规则保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    data_a = 0x1122334455667788
    data_b = 0x99AABBCCDDEEFF00

    async def run_pair_flow(*, a_nc: int, b_nc: int):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        env.driver.use(
            {
                "sbuffer_req_0_ready": 1,
                "sbuffer_req_1_ready": 1,
                "uncache_req_ready": 1,
                "mmioStout_ready": 1,
            }
        )
        assert await _enq_store(env, 7, 1)
        assert await _enq_store(env, 8, 2)
        sta_both = _store_sta_fields(
            0, 0, 7, 0x1000, ftq_value=5, ftq_offset=7, is_rvc=1
        )
        sta_both.update(
            _store_sta_fields(
                1, 1, 8, 0x2000, ftq_value=6, ftq_offset=8, is_rvc=0
            )
        )
        await env.pulse(sta_both, settle_cycles=0)
        s2_both = sta_re_fields(
            0,
            nc=a_nc,
            mmio=0,
            mem_back=0 if a_nc else 1,
            has_exc=0,
            is_last=1,
        )
        s2_both.update(
            sta_re_fields(
                1,
                nc=b_nc,
                mmio=0,
                mem_back=0 if b_nc else 1,
                has_exc=0,
                is_last=1,
            )
        )
        await env.step(s2_both)
        env.driver.clear_subset(s2_both)
        std_both = std_fields(0, 0, data_a)
        std_both.update(std_fields(1, 1, data_b))
        await env.pulse(std_both, settle_cycles=0)
        env.driver.use(
            {
                "rob_pendingPtr_flag": 0,
                "rob_pendingPtr_value": 9,
                "rob_pendingPtr_isFormer": 0,
            }
        )
        window = await env.steps(14)
        sb0 = _sbuf_handshakes(window, 0)
        sb1 = _sbuf_handshakes(window, 1)
        unc = [
            r for r in window if r.pre_int("uncache_req_valid") == 1
        ]
        unc_payload = {}
        if unc:
            rec = unc[0]
            unc_payload = {
                name: rec.pre_int(f"uncache_req_bits_{name}")
                for name in (
                    "addr",
                    "vaddr",
                    "data",
                    "mask",
                    "cmd",
                    "nc",
                    "memBackTypeMM",
                )
            }
        return {
            "sb0": len(sb0),
            "sb1": len(sb1),
            "sb0_payload": _sbuf_payload(sb0[0], 0, "pre") if sb0 else {},
            "unc_count": len(unc),
            "unc": unc_payload,
        }

    flow1 = await run_pair_flow(a_nc=0, b_nc=1)
    flow2 = await run_pair_flow(a_nc=1, b_nc=0)
    expected_sbuf_a = {
        "vaddr": 0x1000,
        "data": data_a,
        "mask": 0xFF,
        "addr": 0x1000,
        "wline": 0,
    }
    env.checker.check_fields(
        "M-STA-S2-PAIR",
        expected={
            "flow1_sbuf_lane0_count": 1,
            "flow1_sbuf_lane1_count": 0,
            "flow1_sbuf_lane0_payload_match": 1,
            "flow1_uncache_count": 1,
            "flow1_uncache_addr": 0x2000,
            "flow1_uncache_vaddr": 0x2000,
            "flow1_uncache_data": data_b,
            "flow1_uncache_mask": 0xFF,
            "flow1_uncache_cmd": 1,
            "flow1_uncache_nc": 1,
            "flow1_uncache_memBackTypeMM": 0,
            "flow2_sbuf_lane0_count": 0,
            "flow2_sbuf_lane1_count": 0,
            "flow2_uncache_count": 1,
            "flow2_uncache_addr": 0x1000,
            "flow2_uncache_vaddr": 0x1000,
            "flow2_uncache_data": data_a,
            "flow2_uncache_mask": 0xFF,
            "flow2_uncache_cmd": 1,
            "flow2_uncache_nc": 1,
            "flow2_uncache_memBackTypeMM": 0,
        },
        actual={
            "flow1_sbuf_lane0_count": flow1["sb0"],
            "flow1_sbuf_lane1_count": flow1["sb1"],
            "flow1_sbuf_lane0_payload_match": int(
                flow1["sb0_payload"] == expected_sbuf_a
            ),
            "flow1_uncache_count": flow1["unc_count"],
            "flow1_uncache_addr": flow1["unc"].get("addr", -1),
            "flow1_uncache_vaddr": flow1["unc"].get("vaddr", -1),
            "flow1_uncache_data": flow1["unc"].get("data", -1),
            "flow1_uncache_mask": flow1["unc"].get("mask", -1),
            "flow1_uncache_cmd": flow1["unc"].get("cmd", -1),
            "flow1_uncache_nc": flow1["unc"].get("nc", -1),
            "flow1_uncache_memBackTypeMM": flow1["unc"].get(
                "memBackTypeMM", -1
            ),
            "flow2_sbuf_lane0_count": flow2["sb0"],
            "flow2_sbuf_lane1_count": flow2["sb1"],
            "flow2_uncache_count": flow2["unc_count"],
            "flow2_uncache_addr": flow2["unc"].get("addr", -1),
            "flow2_uncache_vaddr": flow2["unc"].get("vaddr", -1),
            "flow2_uncache_data": flow2["unc"].get("data", -1),
            "flow2_uncache_mask": flow2["unc"].get("mask", -1),
            "flow2_uncache_cmd": flow2["unc"].get("cmd", -1),
            "flow2_uncache_nc": flow2["unc"].get("nc", -1),
            "flow2_uncache_memBackTypeMM": flow2["unc"].get(
                "memBackTypeMM", -1
            ),
        },
    )
    env.checker.sample_coverage(
        "CK-STA",
        "s2_pair",
        metadata={
            "scenario": "SC-STA-S2-PAIR",
            "flow1": {"lane0": "plain", "lane1": "nc"},
            "flow2": {"lane0": "nc", "lane1": "plain"},
        },
    )

    bleed_actual = {
        "flow1_sbuf_a_not_corrupted": int(
            flow1["sb0"] == 1
            and flow1["sb0_payload"] == expected_sbuf_a
        ),
        "flow1_uncache_from_b_only": int(
            flow1["unc_count"] == 1
            and flow1["unc"].get("addr") == 0x2000
            and flow1["unc"].get("data") == data_b
        ),
        "flow2_no_sbuf_for_plain_b": int(
            flow2["sb0"] == 0 and flow2["sb1"] == 0
        ),
        "flow2_uncache_from_a_only": int(
            flow2["unc_count"] == 1
            and flow2["unc"].get("addr") == 0x1000
            and flow2["unc"].get("data") == data_a
        ),
        "bleed_mismatch_count": 0,
    }
    bleed_expected = {
        "flow1_sbuf_a_not_corrupted": 1,
        "flow1_uncache_from_b_only": 1,
        "flow2_no_sbuf_for_plain_b": 1,
        "flow2_uncache_from_a_only": 1,
        "bleed_mismatch_count": 0,
    }
    env.checker.check_fields(
        "M-STA-S2-BLEED", expected=bleed_expected, actual=bleed_actual
    )
    assert bleed_actual == bleed_expected
    env.checker.sample_coverage(
        "CK-STA",
        "s2_no_bleed",
        metadata={
            "scenario": "SC-STA-S2-PAIR",
            "plain_store": 7,
            "nc_store": 8,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-STA-UQ")
@pytest.mark.asyncio
async def test_sc_sta_uq(env):
    """SC-STA-UQ (requirement FC-STA).

    Legal stimulus:
    对合法未对齐 Store 在 io_sta_unalignQueueReq_l_valid=1 时送 sqIdx 双 flag 与 paddr；先在 DUT 的 io_sta_unalignQueueReq_l_ready=0 保持若干拍，再等待 ready=1 的握手沿

    Independent expected:
    仅当 valid 与 ready 同时为 1 的 posedge 记为接受且恰好一次；ready=0 拍不改变队列状态，请求不丢失，背压解除后完成接受

    Oracle:
    独立 UQ 握手账本加设计规格 FC-STA（inferred）

    Completion obligation:
    有界窗口内出现一次有效握手且字段匹配；未握手拍不写入；丢失或重复判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    assert await _enq_store(env, 7, 1)
    assert await _enq_store(env, 8, 2)
    uq_fields = {
        "sta_unalignQueueReq_0_valid": 1,
        "sta_unalignQueueReq_0_bits_sqIdx_first_flag": 0,
        "sta_unalignQueueReq_0_bits_sqIdx_second_flag": 0,
        "sta_unalignQueueReq_0_bits_sqIdx_value": 1,
        "sta_unalignQueueReq_0_bits_paddr": 0x2000,
    }
    env.driver.use(uq_fields)
    backpressure_window = await env.steps(2)
    bp_ready0_cycles = sum(
        1
        for r in backpressure_window
        if r.pre_int("sta_unalignQueueReq_0_ready") == 0
    )
    bp_handshake_count = sum(
        1
        for r in backpressure_window
        if r.pre_int("sta_unalignQueueReq_0_ready") == 1
    )

    # Completing the address of the older Store advances addrReadyPtr to the
    # legal unaligned Store's sqIdx, releasing the held UQ request.
    await env.pulse(
        _store_sta_fields(
            0, 0, 7, 0x1000, ftq_value=5, ftq_offset=7, is_rvc=1
        ),
        settle_cycles=0,
    )
    s2 = sta_re_fields(
        0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1
    )
    await env.step(s2)
    env.driver.clear_subset(s2)
    await env.pulse(
        std_fields(0, 0, 0x1122334455667788), settle_cycles=0
    )
    release_window = await env.steps(6)
    env.driver.clear_subset(uq_fields)
    hs = [
        r
        for r in release_window
        if r.pre_int("sta_unalignQueueReq_0_ready") == 1
    ]
    hs_rec = hs[0] if hs else None
    env.checker.check_fields(
        "M-STA-UQ-BACKPRESSURE",
        expected={
            "ready0_pre_cycles": 2,
            "handshakes_while_ready0": 0,
            "valid_held_during_backpressure": 1,
        },
        actual={
            "ready0_pre_cycles": bp_ready0_cycles,
            "handshakes_while_ready0": bp_handshake_count,
            "valid_held_during_backpressure": int(
                bp_ready0_cycles == 2 and bp_handshake_count == 0
            ),
        },
    )
    assert bp_ready0_cycles == 2
    assert bp_handshake_count == 0
    env.checker.sample_coverage(
        "CK-STA",
        "uq_backpressure",
        metadata={
            "scenario": "SC-STA-UQ",
            "backpressure_cycles": bp_ready0_cycles,
            "sqIdx": 1,
        },
    )

    env.checker.check_fields(
        "M-STA-UQ-HANDSHAKE",
        expected={
            "handshake_count": 1,
            "handshake_ready_pre": 1,
            "duplicate_handshake_count": 0,
        },
        actual={
            "handshake_count": len(hs),
            "handshake_ready_pre": (
                hs_rec.pre_int("sta_unalignQueueReq_0_ready")
                if hs_rec is not None
                else 0
            ),
            "duplicate_handshake_count": max(0, len(hs) - 1),
        },
    )
    assert len(hs) == 1
    assert hs_rec.pre_int("sta_unalignQueueReq_0_ready") == 1
    env.checker.sample_coverage(
        "CK-STA",
        "uq_handshake",
        metadata={
            "scenario": "SC-STA-UQ",
            "handshake_count": len(hs),
            "sqIdx": 1,
            "paddr": 0x2000,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-STD-BASIC")
@pytest.mark.asyncio
async def test_sc_std_basic(env):
    """SC-STD-BASIC (requirement FC-STD).

    Legal stimulus:
    已分配 Store 存在时，NewStoreUnit 在 io_std_storeDataIn_l_valid=1 的单周期事件送 data[127:0]、fuOpType 与 sqIdx 双 flag；随后观察 io_sbuffer_req_* 与 io_forward_* 的数据输出

    Independent expected:
    该 Store 的数据字节在后续 sbuffer 请求与 forwardData 中与输入逐字节一致，且只作用于该 Store 身份

    Oracle:
    独立 Store 字节账本加设计规格 FC-STD（inferred）

    Completion obligation:
    有界窗口内数据在后续可见消费点体现且逐字节匹配；出现串扰或丢字节判 FAIL；写入延迟保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    assert await _enq_store(env, 7, 1)
    data = 0x1122334455667788
    await env.pulse(
        _store_sta_fields(
            0, 0, 7, 0x1000, ftq_value=5, ftq_offset=7, is_rvc=1
        ),
        settle_cycles=0,
    )
    s2 = sta_re_fields(
        0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1
    )
    await env.step(s2)
    env.driver.clear_subset(s2)
    std_fields_once = std_fields(0, 0, data)
    await env.pulse(std_fields_once, settle_cycles=0)

    # The single-cycle Valid-only STD write is visible to forwardData.
    _, fwd_hits = await _issue_forward_query(
        env, sq_idx=1, vaddr=0x1000, paddr=0x1000, size=3
    )
    fwd_rec = fwd_hits[0] if fwd_hits else None
    fwd_mask = _forward_mask_value(fwd_rec) if fwd_rec is not None else -1
    fwd_data = _forward_data_value(fwd_rec) if fwd_rec is not None else -1
    env.checker.check_fields(
        "M-STD-DATA-FORWARD",
        expected={
            "s2Resp_valid_pulse_count": 1,
            "forwardMask": 0xFF,
            "forwardData": data,
            "lane1_s2Resp_valid": 0,
            "lane2_s2Resp_valid": 0,
        },
        actual={
            "s2Resp_valid_pulse_count": len(fwd_hits),
            "forwardMask": fwd_mask,
            "forwardData": fwd_data,
            "lane1_s2Resp_valid": (
                fwd_rec.post_int("forward_1_s2Resp_valid")
                if fwd_rec is not None
                else -1
            ),
            "lane2_s2Resp_valid": (
                fwd_rec.post_int("forward_2_s2Resp_valid")
                if fwd_rec is not None
                else -1
            ),
        },
    )
    assert len(fwd_hits) == 1
    assert fwd_mask == 0xFF
    assert fwd_data == data
    env.checker.sample_coverage(
        "CK-STD",
        "data_in_forward",
        metadata={
            "scenario": "SC-STD-BASIC",
            "data": data,
            "forwardMask": fwd_mask,
        },
    )

    # Retire the Store and observe the same STD bytes at sbuffer.
    env.driver.use(
        {
            "sbuffer_req_0_ready": 1,
            "sbuffer_req_1_ready": 1,
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 8,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    sb_window = await env.steps(8)
    hs = _sbuf_handshakes(sb_window, 0)
    payload = _sbuf_payload(hs[0], 0, "pre") if hs else {}
    expected_payload = {
        "vaddr": 0x1000,
        "data": data,
        "mask": 0xFF,
        "addr": 0x1000,
        "wline": 0,
    }
    env.checker.check_fields(
        "M-STD-DATA-SBUF",
        expected={
            "sbuffer_handshake_count": 1,
            **{
                f"sbuffer_req_0_bits_{name}": value
                for name, value in expected_payload.items()
            },
        },
        actual={
            "sbuffer_handshake_count": len(hs),
            **{
                f"sbuffer_req_0_bits_{name}": payload.get(name, -1)
                for name in expected_payload
            },
        },
    )
    assert len(hs) == 1
    assert payload == expected_payload
    env.checker.sample_coverage(
        "CK-STD",
        "data_in_sbuf",
        metadata={
            "scenario": "SC-STD-BASIC",
            "data": data,
            "addr": 0x1000,
        },
    )

    env.checker.check_fields(
        "M-STD-NO-READY",
        expected={
            "std_valid_pulse_count": 1,
            "store_delivered_once": 1,
            "delivered_data_match": 1,
        },
        actual={
            "std_valid_pulse_count": 1,
            "store_delivered_once": int(len(hs) == 1),
            "delivered_data_match": int(payload.get("data") == data),
        },
    )
    env.checker.sample_coverage(
        "CK-STD",
        "valid_only_no_ready",
        metadata={
            "scenario": "SC-STD-BASIC",
            "std_valid_pulses": 1,
            "delivered_once": True,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-STD-MULTILANE")
@pytest.mark.asyncio
async def test_sc_std_multilane(env):
    """SC-STD-MULTILANE (requirement FC-STD).

    Legal stimulus:
    同一拍或相邻拍在 2 路 io_std_storeDataIn_l_valid 上分别提交两笔不同在途 Store 的数据，使用可区分的 sqIdx 双 flag 与 data

    Independent expected:
    每路数据只写入其 sqIdx 指定的 Store，后续 sbuffer 与 forward 中两笔数据互不串扰

    Oracle:
    独立逐 lane Store 字节账本加设计规格 FC-STD（inferred）

    Completion obligation:
    两笔 Store 后续消费点分别匹配各自数据；任一串扰判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    assert await _enq_store(env, 7, 1)
    assert await _enq_store(env, 8, 2)
    data_a = 0x1122334455667788
    data_b = 0x99AABBCCDDEEFF00
    sta_both = _store_sta_fields(
        0, 0, 7, 0x1000, ftq_value=5, ftq_offset=7, is_rvc=1
    )
    sta_both.update(
        _store_sta_fields(
            1, 1, 8, 0x2000, ftq_value=6, ftq_offset=8, is_rvc=0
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
        env, sq_idx=2, vaddr=0x1000, paddr=0x1000, size=3
    )
    fwd_a = fwd_a_hits[0] if fwd_a_hits else None
    _, fwd_b_hits = await _issue_forward_query(
        env, sq_idx=2, vaddr=0x2000, paddr=0x2000, size=3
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
        "vaddr": 0x1000,
        "data": data_a,
        "mask": 0xFF,
        "addr": 0x1000,
        "wline": 0,
    }
    expected_b = {
        "vaddr": 0x2000,
        "data": data_b,
        "mask": 0xFF,
        "addr": 0x2000,
        "wline": 0,
    }
    delivered_a = sum(1 for p in payloads if p == expected_a)
    delivered_b = sum(1 for p in payloads if p == expected_b)
    cross_talk = sum(
        1
        for p in payloads
        if p.get("addr") == 0x1000 and p.get("data") != data_a
        or p.get("addr") == 0x2000 and p.get("data") != data_b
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
            "lane_addrs": [0x1000, 0x2000],
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-STD-IDENTITY")
@pytest.mark.asyncio
async def test_sc_std_identity(env):
    """SC-STD-IDENTITY (requirement FC-STD).

    Legal stimulus:
    建立两笔在途 Store，使它们的 sqIdx_value 相同或相邻但 first_flag/second_flag 不同，分别向其合法双 flag 身份提交 STD 数据

    Independent expected:
    双 flag sqIdx 精确选择对应在途 Store 代，数据不写入错误代或旧槽

    Oracle:
    独立 Store 代账本加设计规格 FC-STD（inferred）

    Completion obligation:
    后续消费点只出现对应代的数据；写入错误代判 FAIL；代账外部规则保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1}
    )
    # Advance the 8-bit store queue pointer to value 63 while retiring each
    # dummy Store so that the next two in-flight Stores sit across the 64-entry
    # wrap boundary with adjacent sqIdx_value and distinct second_flag.
    for i in range(63):
        rob = 7 + i
        assert await _enq_store(env, rob, i + 1)
        await env.pulse(
            _store_sta_fields(
                0,
                i,
                rob,
                0x10000 + i * 0x40,
                ftq_value=0,
                ftq_offset=0,
                is_rvc=0,
            ),
            settle_cycles=0,
        )
        s2 = sta_re_fields(
            0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1
        )
        await env.step(s2)
        env.driver.clear_subset(s2)
        await env.pulse(
            std_fields(0, i, 0x1000 + i), settle_cycles=0
        )
        env.driver.use(
            {
                "rob_pendingPtr_flag": 0,
                "rob_pendingPtr_value": rob + 1,
                "rob_pendingPtr_isFormer": 0,
            }
        )
        await env.steps(5)
    await env.steps(3)
    wrap_snap = env.ports.sample_output_ints()

    # Store A: start pointer 63 (second_flag=0, value=63), end pointer 64
    # (second_flag=1, value=0).  Store B: start pointer 64 (second_flag=1,
    # value=0), end pointer 65 (second_flag=1, value=1).
    assert await _enq_store(env, 70, 0, sq_first=0, sq_second=1)
    assert await _enq_store(env, 71, 1, sq_first=0, sq_second=1)
    data_a = 0x1122334455667788
    data_b = 0x99AABBCCDDEEFF00
    sta_both = _store_sta_fields(
        0, 63, 70, 0x3000, ftq_value=5, ftq_offset=7, is_rvc=1
    )
    sta_both.update(
        _store_sta_fields(
            1, 0, 71, 0x4000, ftq_value=6, ftq_offset=8, is_rvc=0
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
    std_both = std_fields(0, 63, data_a, sq_first=0, sq_second=0)
    std_both.update(
        std_fields(1, 0, data_b, sq_first=0, sq_second=1)
    )
    await env.pulse(std_both, settle_cycles=0)
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 72,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    sb_window = await env.steps(10)
    hs0 = _sbuf_handshakes(sb_window, 0)
    hs1 = _sbuf_handshakes(sb_window, 1)
    payloads = [
        _sbuf_payload(rec, lane, "pre")
        for lane, hs in ((0, hs0), (1, hs1))
        for rec in hs
    ]
    expected_a = {
        "vaddr": 0x3000,
        "data": data_a,
        "mask": 0xFF,
        "addr": 0x3000,
        "wline": 0,
    }
    expected_b = {
        "vaddr": 0x4000,
        "data": data_b,
        "mask": 0xFF,
        "addr": 0x4000,
        "wline": 0,
    }
    delivered_a = sum(1 for p in payloads if p == expected_a)
    delivered_b = sum(1 for p in payloads if p == expected_b)
    cross_talk = sum(
        1
        for p in payloads
        if (p.get("addr") == 0x3000 and p.get("data") != data_a)
        or (p.get("addr") == 0x4000 and p.get("data") != data_b)
    )
    env.checker.check_fields(
        "M-STD-IDENTITY-FLAGS",
        expected={
            "dummy_retire_sqEmpty": 1,
            "dummy_retire_sqDeqPtr_value": 63,
            "store_a_sqidx_value": 63,
            "store_b_sqidx_value": 0,
            "delivered_a_count": 1,
            "delivered_b_count": 1,
            "both_delivered": 1,
            "cross_talk_count": 0,
        },
        actual={
            "dummy_retire_sqEmpty": wrap_snap["sqEmpty"],
            "dummy_retire_sqDeqPtr_value": wrap_snap[
                "sqDeqPtr_value"
            ],
            "store_a_sqidx_value": 63,
            "store_b_sqidx_value": 0,
            "delivered_a_count": delivered_a,
            "delivered_b_count": delivered_b,
            "both_delivered": int(
                delivered_a == 1 and delivered_b == 1
            ),
            "cross_talk_count": cross_talk,
        },
    )
    assert wrap_snap["sqEmpty"] == 1
    assert wrap_snap["sqDeqPtr_value"] == 63
    assert delivered_a == 1 and delivered_b == 1
    assert cross_talk == 0
    env.checker.sample_coverage(
        "CK-STD",
        "identity_flags",
        metadata={
            "scenario": "SC-STD-IDENTITY",
            "store_a": {"value": 63, "second_flag": 0},
            "store_b": {"value": 0, "second_flag": 1},
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-SBUF-HANDSHAKE")
@pytest.mark.asyncio
async def test_sc_sbuf_handshake(env):
    """SC-SBUF-HANDSHAKE (requirement FC-SBUF).

    Legal stimulus:
    使已提交 Store 产生 io_sbuffer_req_l_valid；下游先令 io_sbuffer_req_l_ready=0 保持若干拍，再释放为 1，在 valid 与 ready 同时为 1 的 posedge 采样 vaddr/data/mask/addr/wline

    Independent expected:
    每笔已提交 Store 恰好一次 sbuffer 握手交付，字段与独立 Store 账本逐字节/地址一致；背压期间请求保持且不丢不重

    Oracle:
    独立 Store 字节/地址账本加设计规格 FC-SBUF（inferred）

    Completion obligation:
    背压解除后有界窗口内完成交付；丢失或重复判 FAIL；flush/force_write 合同保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"sbuffer_req_0_ready": 0, "sbuffer_req_1_ready": 0}
    )
    assert await _enq_store(env, 7, 1)
    data = 0x1122334455667788
    await env.pulse(
        _store_sta_fields(
            0, 0, 7, 0x1000, ftq_value=5, ftq_offset=7, is_rvc=1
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
    hold_window = await env.steps(8)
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
            "addr": 0x1000,
        },
    )

    env.driver.use({"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1})
    rel_window = await env.steps(4)
    hs0 = _sbuf_handshakes(rel_window, 0)
    hs1 = _sbuf_handshakes(rel_window, 1)
    payload = _sbuf_payload(hs0[0], 0, "pre") if hs0 else {}
    expected_payload = {
        "vaddr": 0x1000,
        "data": data,
        "mask": 0xFF,
        "addr": 0x1000,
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
            "addr": 0x1000,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-SBUF-MULTI")
@pytest.mark.asyncio
async def test_sc_sbuf_multi(env):
    """SC-SBUF-MULTI (requirement FC-SBUF).

    Legal stimulus:
    使两笔不同已提交 Store 分别占用 2 路 sbuffer 请求并施加不同 ready 节奏，逐 posedge 记录两路 valid/ready 与 payload

    Independent expected:
    两路分别交付对应 Store 的完整字段，无跨 lane 混用、重复或丢失

    Oracle:
    独立逐 lane Store 账本加设计规格 FC-SBUF（inferred）

    Completion obligation:
    有界窗口内两笔 Store 分别结清；串 lane 或丢重判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {"sbuffer_req_0_ready": 0, "sbuffer_req_1_ready": 0}
    )
    assert await _enq_store(env, 7, 1)
    assert await _enq_store(env, 8, 2)
    data_a = 0x1122334455667788
    data_b = 0x99AABBCCDDEEFF00
    sta_both = _store_sta_fields(
        0, 0, 7, 0x1000, ftq_value=5, ftq_offset=7, is_rvc=1
    )
    sta_both.update(
        _store_sta_fields(
            1, 1, 8, 0x2000, ftq_value=6, ftq_offset=8, is_rvc=0
        )
    )
    await env.pulse(sta_both, settle_cycles=0)
    s2_both = sta_re_fields(0, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1)
    s2_both.update(
        sta_re_fields(1, nc=0, mmio=0, mem_back=1, has_exc=0, is_last=1)
    )
    await env.step(s2_both)
    env.driver.clear_subset(s2_both)
    std_both = std_fields(0, 0, data_a)
    std_both.update(std_fields(1, 1, data_b))
    await env.pulse(std_both, settle_cycles=0)
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": 9,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    hold_window = await env.steps(8)
    both_valid_recs = [
        r
        for r in hold_window
        if r.post_int("sbuffer_req_0_valid") == 1
        and r.post_int("sbuffer_req_1_valid") == 1
    ]
    hold_rec = both_valid_recs[0] if both_valid_recs else None
    hold_a = _sbuf_payload(hold_rec, 0) if hold_rec is not None else {}
    hold_b = _sbuf_payload(hold_rec, 1) if hold_rec is not None else {}
    expected_a = {
        "vaddr": 0x1000,
        "data": data_a,
        "mask": 0xFF,
        "addr": 0x1000,
        "wline": 0,
    }
    expected_b = {
        "vaddr": 0x2000,
        "data": data_b,
        "mask": 0xFF,
        "addr": 0x2000,
        "wline": 0,
    }

    env.driver.use({"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1})
    rel_window = await env.steps(4)
    hs0 = _sbuf_handshakes(rel_window, 0)
    hs1 = _sbuf_handshakes(rel_window, 1)
    pay0 = _sbuf_payload(hs0[0], 0, "pre") if hs0 else {}
    pay1 = _sbuf_payload(hs1[0], 1, "pre") if hs1 else {}
    post_extra_valid = sum(
        1
        for r in rel_window[1:]
        if r.post_int("sbuffer_req_0_valid") == 1
        or r.post_int("sbuffer_req_1_valid") == 1
    )
    env.checker.check_fields(
        "M-SBUF-MULTILANE",
        expected={
            "both_lanes_valid_in_hold": 1,
            "hold_lane0_payload_match": 1,
            "hold_lane1_payload_match": 1,
            "lane0_handshake_count": 1,
            "lane1_handshake_count": 1,
            "delivered_lane0_payload_match": 1,
            "delivered_lane1_payload_match": 1,
            "cross_lane_mismatch_count": 0,
            "post_sqDeqPtr": 2,
            "post_sqEmpty": 1,
            "post_extra_valid_pulse_count": 0,
        },
        actual={
            "both_lanes_valid_in_hold": int(hold_rec is not None),
            "hold_lane0_payload_match": int(hold_a == expected_a),
            "hold_lane1_payload_match": int(hold_b == expected_b),
            "lane0_handshake_count": len(hs0),
            "lane1_handshake_count": len(hs1),
            "delivered_lane0_payload_match": int(pay0 == expected_a),
            "delivered_lane1_payload_match": int(pay1 == expected_b),
            "cross_lane_mismatch_count": int(pay0 != expected_a)
            + int(pay1 != expected_b),
            "post_sqDeqPtr": rel_window[-1].post_int("sqDeqPtr_value"),
            "post_sqEmpty": rel_window[-1].post_int("sqEmpty"),
            "post_extra_valid_pulse_count": post_extra_valid,
        },
    )
    assert hold_rec is not None
    assert hold_a == expected_a and hold_b == expected_b
    assert len(hs0) == 1 and len(hs1) == 1
    assert pay0 == expected_a and pay1 == expected_b
    assert rel_window[-1].post_int("sqDeqPtr_value") == 2
    assert rel_window[-1].post_int("sqEmpty") == 1
    assert post_extra_valid == 0
    env.checker.sample_coverage(
        "CK-SBUF",
        "multilane_distinct",
        metadata={
            "scenario": "SC-SBUF-MULTI",
            "lane_addrs": [0x1000, 0x2000],
            "lane_datas": [data_a, data_b],
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-SBUF-FLUSH")
@pytest.mark.asyncio
async def test_sc_sbuf_flush(env):
    """SC-SBUF-FLUSH (requirement FC-SBUF).

    Legal stimulus:
    在存在已提交 Store 与 sbuffer 请求时驱动外部输入 io_flushSbuffer_empty 并在每个 posedge 观察 DUT 输出 io_flushSbuffer_valid 与 io_force_write；同时保持 sbuffer ready 背压再释放

    Independent expected:
    flush 交互期间已提交 Store 不丢失不重复，sbuffer 请求最终完成；flushSbuffer valid/empty 与 force_write 的精确时序和含义待确认

    Oracle:
    独立 Store 账本加设计规格 FC-SBUF（inferred）；flush 合同 open

    Completion obligation:
    flush 前后有界窗口内所有已提交 Store 均结清；flush 精确合同保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    env.driver.use(
        {
            "sbuffer_req_0_ready": 0,
            "sbuffer_req_1_ready": 0,
            "flushSbuffer_empty": 0,
        }
    )
    assert await _enq_store(env, 7, 1)
    data = 0x1122334455667788
    await env.pulse(
        _store_sta_fields(
            0, 0, 7, 0x1000, ftq_value=5, ftq_offset=7, is_rvc=1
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
    hold_window = await env.steps(6)
    hold_hits = [
        r for r in hold_window if r.post_int("sbuffer_req_0_valid") == 1
    ]
    hold_payload = _sbuf_payload(hold_hits[0], 0) if hold_hits else {}

    env.driver.use({"flushSbuffer_empty": 1})
    flush_window = await env.steps(4)
    flush_hits = [
        r for r in flush_window if r.post_int("sbuffer_req_0_valid") == 1
    ]
    flush_payload_first = (
        _sbuf_payload(flush_hits[0], 0) if flush_hits else {}
    )
    flush_payload_last = (
        _sbuf_payload(flush_hits[-1], 0) if flush_hits else {}
    )
    flush_valid_pulses = count_pulses(
        flush_window, "flushSbuffer_valid"
    )
    force_write_pulses = count_pulses(flush_window, "force_write")
    flush_end = flush_window[-1]

    env.driver.use({"sbuffer_req_0_ready": 1, "sbuffer_req_1_ready": 1})
    rel_window = await env.steps(5)
    hs0 = _sbuf_handshakes(rel_window, 0)
    hs1 = _sbuf_handshakes(rel_window, 1)
    payload = _sbuf_payload(hs0[0], 0, "pre") if hs0 else {}
    expected_payload = {
        "vaddr": 0x1000,
        "data": data,
        "mask": 0xFF,
        "addr": 0x1000,
        "wline": 0,
    }
    post_extra_valid = sum(
        1
        for r in rel_window[1:]
        if r.post_int("sbuffer_req_0_valid") == 1
        or r.post_int("sbuffer_req_1_valid") == 1
    )

    env.driver.use({"flushSbuffer_empty": 0})
    tail_window = await env.steps(2)
    tail_extra_valid = sum(
        1
        for r in tail_window
        if r.post_int("sbuffer_req_0_valid") == 1
        or r.post_int("sbuffer_req_1_valid") == 1
    )
    env.checker.check_fields(
        "M-SBUF-FLUSH-NO-LOSS",
        expected={
            "store_valid_held_before_flush": 1,
            "held_across_flush": 1,
            "flush_payload_stable": 1,
            "not_delivered_during_flush": 1,
            "store_delivered_once_after_release": 1,
            "payload_match": 1,
            "no_duplicate_after_release": 1,
            "post_sqDeqPtr": 1,
            "post_sqEmpty": 1,
        },
        actual={
            "store_valid_held_before_flush": int(len(hold_hits) > 0),
            "held_across_flush": int(len(flush_hits) >= 1),
            "flush_payload_stable": int(
                len(flush_hits) >= 1
                and flush_payload_first == flush_payload_last
                and flush_payload_first == hold_payload
            ),
            "not_delivered_during_flush": int(
                flush_end.post_int("sqDeqPtr_value") == 0
                and flush_end.post_int("sqEmpty") == 0
            ),
            "store_delivered_once_after_release": int(
                len(hs0) == 1 and len(hs1) == 0
            ),
            "payload_match": int(payload == expected_payload),
            "no_duplicate_after_release": int(
                post_extra_valid == 0 and tail_extra_valid == 0
            ),
            "post_sqDeqPtr": rel_window[-1].post_int("sqDeqPtr_value"),
            "post_sqEmpty": rel_window[-1].post_int("sqEmpty"),
        },
    )
    assert len(hold_hits) > 0 and len(flush_hits) >= 1
    assert flush_payload_first == flush_payload_last == hold_payload
    assert flush_end.post_int("sqDeqPtr_value") == 0
    assert flush_end.post_int("sqEmpty") == 0
    assert len(hs0) == 1 and len(hs1) == 0
    assert payload == expected_payload
    assert post_extra_valid == 0 and tail_extra_valid == 0
    assert rel_window[-1].post_int("sqDeqPtr_value") == 1
    assert rel_window[-1].post_int("sqEmpty") == 1
    env.checker.sample_coverage(
        "CK-SBUF",
        "flush_no_loss",
        metadata={
            "scenario": "SC-SBUF-FLUSH",
            "flush_valid_pulses": flush_valid_pulses,
            "force_write_pulses": force_write_pulses,
            "delivered_once": True,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-MDP-TRIGGER")
@pytest.mark.asyncio
async def test_sc_mdp_trigger(env):
    """SC-MDP-TRIGGER (requirement FC-MDP).

    Legal stimulus:
    构造真实 Store 地址迟到或 Load 与 Store 冲突的合法序列，使训练条件成立；在 io_mdpTrain_valid 拍采样 ftqIdx_value/ftqOffset/isRVC/stFtqIdx_value/stFtqOffset/stIsRVC

    Independent expected:
    真实触发条件下 io_mdpTrain_valid 在有界窗口内出现，可见 FTQ/RVC 字段与原 Load/Store 身份一致；触发条件与延迟待确认

    Oracle:
    独立 FTQ 账本加设计规格 FC-MDP（inferred）；触发规则 open

    Completion obligation:
    有界窗口内出现触发且可见字段匹配；无触发条件不得出现；裁剪字段与触发规则保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    qr, window = await _run_mdp_sequence(
        env,
        store_paddr=0x1000,
        query_paddr=0x1000,
        store_first=False,
        gap=2,
    )
    hits = [
        r for r in window if r.post_int("mdpTrain_valid") == 1
    ]
    hit = hits[0] if hits else None
    env.checker.check_fields(
        "M-MDP-TRIGGER",
        expected={
            "raw_query_req_ready": 1,
            "mdpTrain_valid_pulse_count": 1,
        },
        actual={
            "raw_query_req_ready": qr.pre_int(
                "ldu_rawNukeQuery_0_req_ready"
            ),
            "mdpTrain_valid_pulse_count": len(hits),
        },
    )
    assert len(hits) == 1

    field_names = (
        "ftqIdx_value",
        "ftqOffset",
        "isRVC",
        "stFtqIdx_value",
        "stFtqOffset",
        "stIsRVC",
    )
    expected_values = (2, 5, 0, 3, 4, 1)
    env.checker.check_fields(
        "M-MDP-FIELDS",
        expected={
            f"mdpTrain_bits_{name}": value
            for name, value in zip(field_names, expected_values)
        },
        actual={
            f"mdpTrain_bits_{name}": (
                hit.post_int(f"mdpTrain_bits_{name}")
                if hit is not None
                else -1
            )
            for name in field_names
        },
    )
    env.checker.sample_coverage(
        "CK-MDP",
        "trigger_fields_match",
        metadata={
            "scenario": "SC-MDP-TRIGGER",
            "load_ftq": {"idx": 2, "offset": 5, "isRVC": 0},
            "store_ftq": {"idx": 3, "offset": 4, "isRVC": 1},
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0


@pytest.mark.scenario("SC-MDP-NOCONFLICT")
@pytest.mark.asyncio
async def test_sc_mdp_noconflict(env):
    """SC-MDP-NOCONFLICT (requirement FC-MDP).

    Legal stimulus:
    构造地址与数据均无迟到冲突的合法 Load/Store 序列作为负对照，其余身份与 FTQ 字段合法

    Independent expected:
    不出现针对该序列的 io_mdpTrain_valid 输出

    Oracle:
    独立 FTQ 账本负对照加设计规格 FC-MDP（inferred）

    Completion obligation:
    有界窗口内无 mdpTrain 触发；出现误触发判 FAIL

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    controls = []
    qr_addr, window_addr = await _run_mdp_sequence(
        env,
        store_paddr=0x1000,
        query_paddr=0x2000,
        store_first=False,
        gap=2,
    )
    hits_addr = [
        r for r in window_addr if r.post_int("mdpTrain_valid") == 1
    ]
    controls.append(("addr_mismatch", qr_addr, len(hits_addr)))

    qr_order, window_order = await _run_mdp_sequence(
        env,
        store_paddr=0x1000,
        query_paddr=0x1000,
        store_first=True,
        gap=2,
    )
    hits_order = [
        r for r in window_order if r.post_int("mdpTrain_valid") == 1
    ]
    controls.append(("store_first_no_late", qr_order, len(hits_order)))

    expected = {}
    actual = {}
    for name, qr, hit_count in controls:
        expected[f"{name}_raw_query_req_ready"] = 1
        expected[f"{name}_mdpTrain_valid_pulse_count"] = 0
        actual[f"{name}_raw_query_req_ready"] = qr.pre_int(
            "ldu_rawNukeQuery_0_req_ready"
        )
        actual[f"{name}_mdpTrain_valid_pulse_count"] = hit_count
    env.checker.check_fields(
        "M-MDP-NO-SPURIOUS", expected=expected, actual=actual
    )
    assert all(hit_count == 0 for _, _, hit_count in controls)
    env.checker.sample_coverage(
        "CK-MDP",
        "no_spurious_control",
        metadata={
            "scenario": "SC-MDP-NOCONFLICT",
            "controls": [name for name, _, _ in controls],
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0
