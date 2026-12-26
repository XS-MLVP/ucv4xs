"""Pytest-collected scenario entry templates for FG-EXCEPTION (load/store exception info).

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
    EXC_VISIBLE_BITS,
    EXC_VISIBLE_MASK,
    WATCH_RESPONSE_CHANNELS,
    count_pulses,
    enq_request,
    ldin_fields,
    setup_store_entry,
    sta_fields,
    sta_re_fields,
    std_fields,
)


@pytest.mark.scenario("SC-EXC-LOAD")
@pytest.mark.asyncio
async def test_sc_exc_load(env):
    """SC-EXC-LOAD (requirement FC-EXC).

    Legal stimulus:
    通过合法 NC Load（ldin nc=1、rep_info cause_0=1、exceptionVec=0）走共享 uncache 请求/idResp/resp 流程，resp 分别返回 error=1/nderr=0 与 error=0/nderr=1，并用 bypass s0Req 写回；另做无异常缓存 Load 对照；在 io_ldExceptionInfo_valid 拍采样字段

    Independent expected:
    uncache Load 写回在有界窗口内产生 io_ldExceptionInfo_valid，robIdx/vaddr(=fullva)/isHyper/gpaddr/isForVSnonLeafPTE 与原 Load 一致，exceptionVec_19=error、exceptionVec_5=nderr、其余可见异常位为 0；无异常缓存 Load 对照不产生输出

    Oracle:
    独立 uncache 响应错误账本加设计规格 FC-EXC（inferred）及 INT-EXCEPTION（MMIO/NC 错误透传）

    Completion obligation:
    异常输出有界出现且可见字段匹配；无异常对照无误输出；裁剪字段保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions

    # Control: a legal cached Load with no exception bits must not produce any
    # ldExceptionInfo valid pulse.
    await tx.reset(assert_cycles=2, release_cycles=1)
    pending = tx.issue_enq(
        enq_request(need_alloc=0b01, rob=7, lq=0, sq_end=0, lane=0)
    )
    acc = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acc.accepted is True
    control_ldin = (
        await env.pulse(
            ldin_fields(0, 7, 0, 0x1000, nc=0, mmio=0, cause0=0, update=1),
            settle_cycles=0,
        )
    )[0]
    control_window = [control_ldin] + await env.steps(8)
    control_ld_pulses = count_pulses(
        control_window, "ldExceptionInfo_valid"
    )
    control_st_pulses = count_pulses(
        control_window, "stExceptionInfo_valid"
    )
    env.checker.check_fields(
        "M-EXC-LOAD-NO-FALSE",
        expected={
            "ldExceptionInfo_valid_pulse_count": 0,
            "stExceptionInfo_valid_pulse_count": 0,
            "lqDeqPtr_value": 1,
        },
        actual={
            "ldExceptionInfo_valid_pulse_count": control_ld_pulses,
            "stExceptionInfo_valid_pulse_count": control_st_pulses,
            "lqDeqPtr_value": control_window[-1].post_int("lqDeqPtr_value"),
        },
    )
    env.checker.sample_coverage(
        "CK-EXC",
        "load_no_false",
        metadata={
            "scenario": "SC-EXC-LOAD",
            "control_ld_pulses": control_ld_pulses,
        },
    )
    finish_control = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish_control.ok is True
    assert finish_control.response_count == 0

    # Fault variants: a legal NC Load (exceptionVec=0, cause_0=1) completes
    # through the shared uncache channel; its response error/nderr must be
    # reported on ldExceptionInfo together with the original Load identity.
    fault_cases = (
        (8, 0x123456789ABC, 0xDEADBEEFCAFEBABE, 1, 0),
        (9, 0x0ABCDEF012345, 0x1122334455667788, 0, 1),
    )
    for case_idx, (rob, fullva, gpaddr, derr, nerr) in enumerate(fault_cases):
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        pending = tx.issue_enq(
            enq_request(need_alloc=0b01, rob=rob, lq=0, sq_end=0, lane=0)
        )
        acc = await tx.wait_accepted(pending, timeout_cycles=4)
        assert acc.accepted is True
        paddr = 0x123456000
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
                "uncache_idResp_bits_sid": 3,
            },
            settle_cycles=0,
        )
        await env.step()
        await env.pulse(
            {
                "uncache_resp_valid": 1,
                "uncache_resp_bits_is2lq": 1,
                "uncache_resp_bits_id": 3,
                "uncache_resp_bits_data": 0x1122334455667788,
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
        exc_pulse_count = len(pulses)
        env.checker.check_fields(
            "M-EXC-LOAD-FIELDS",
            expected={"ldExceptionInfo_valid_pulse_count": 1},
            actual={"ldExceptionInfo_valid_pulse_count": exc_pulse_count},
        )
        assert exc_pulse_count == 1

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
                "variant": case_idx,
                "rob": rob,
                "derr": derr,
                "nderr": nerr,
                "cycle": pulse_rec.index,
            },
        )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0



@pytest.mark.scenario("SC-EXC-STORE")
@pytest.mark.asyncio
async def test_sc_exc_store(env):
    """SC-EXC-STORE (requirement FC-EXC).

    Legal stimulus:
    在合法 Store 的 STA 属性 storeAddrInRe_hasException 置位或异常可见位（19,7）置位并携带 vaddr/isHyper；另做无异常对照 Store；在 io_stExceptionInfo_valid 拍采样字段

    Independent expected:
    异常 Store 在有限窗口内产生 io_stExceptionInfo_valid 且可见字段（robIdx/2 位 exceptionVec/vaddr/isHyper）与原事务一致；无异常对照不产生输出

    Oracle:
    独立 Store 异常账本加设计规格 FC-EXC（inferred）

    Completion obligation:
    异常输出有界出现且可见字段匹配；无异常对照无误输出；裁剪字段保持 gap

    Template only: replace the explicit placeholder with the real DUT
    stimulus, sampling and independent comparison during implementation.
    """
    tx = env.transactions
    store_data = 0x0123456789ABCDEF

    # A non-zero CMO Store (fuOpType=3) drains through cmoOpReq/cmoOpResp.
    # The independent exception ledger maps cmoOpResp.bits_denied to
    # exceptionVec_7 and cmoOpResp.bits_corrupt to exceptionVec_19, while the
    # Store identity (robIdx/vaddr/isHyper) is fixed by the enqueued uop/STA.
    variants = (
        (3, 1, 0),
        (3, 0, 1),
        (3, 1, 1),
    )
    for variant_index, (fu_op, denied, corrupt) in enumerate(variants):
        rob = 7
        paddr = 0x3000 + variant_index * 0x100
        env.driver.clear()
        await tx.reset(assert_cycles=2, release_cycles=1)
        pending = tx.issue_enq(
            enq_request(need_alloc=0b10, rob=rob, lq=0, sq_end=1, lane=0)
        )
        acc = await tx.wait_accepted(pending, timeout_cycles=4)
        assert acc.accepted is True

        await setup_store_entry(
            env,
            sq_idx=0,
            rob=rob,
            paddr=paddr,
            data=store_data,
            sta_size=3,
            fu_op=fu_op,
            ishyper=1,
        )
        env.driver.use(
            {
                "rob_pendingPtr_flag": 0,
                "rob_pendingPtr_value": rob,
                "rob_pendingPtr_isFormer": 0,
                "rob_headIsLoad": 0,
                "sbuffer_req_0_ready": 1,
                "sbuffer_req_1_ready": 1,
                "mmioStout_ready": 1,
                "uncache_req_ready": 1,
                "flushSbuffer_empty": 1,
                "cmoOpReq_ready": 1,
            }
        )
        # Real CMO request/response handshakes must complete before the Store
        # can produce its exception output.
        await env.accept_output(
            valid_field="cmoOpReq_valid",
            ready_field="cmoOpReq_ready",
            timeout_cycles=16,
        )
        resp_rec = await env.handshake_in(
            {
                "cmoOpResp_valid": 1,
                "cmoOpResp_bits_denied": denied,
                "cmoOpResp_bits_corrupt": corrupt,
            },
            ready_field="cmoOpResp_ready",
            timeout_cycles=16,
        )
        window = [resp_rec] + await env.steps(10)
        st_hits = [
            rec
            for rec in window
            if rec.post_int("stExceptionInfo_valid") == 1
        ]
        st_count = len(st_hits)

        env.checker.check_fields(
            "M-EXC-STORE-FIELDS",
            expected={"stExceptionInfo_valid_pulse_count": 1},
            actual={"stExceptionInfo_valid_pulse_count": st_count},
        )
        assert st_count == 1, (
            f"expected one stExceptionInfo pulse for denied={denied} "
            f"corrupt={corrupt}, observed {st_count}"
        )
        pulse_rec = st_hits[0]
        expected_fields = {
            "stExceptionInfo_bits_robIdx_flag": 0,
            "stExceptionInfo_bits_robIdx_value": rob,
            "stExceptionInfo_bits_robIdx_isFormer": 0,
            "stExceptionInfo_bits_exceptionVec_19": corrupt,
            "stExceptionInfo_bits_exceptionVec_7": denied,
            "stExceptionInfo_bits_vaddr": paddr,
            "stExceptionInfo_bits_isHyper": 1,
            "sqDeq_valid_pulse_count": 1,
            "sqEmpty": 1,
        }
        actual_fields = {
            field: pulse_rec.post_int(field)
            for field in expected_fields
            if field.startswith("stExceptionInfo_")
        }
        actual_fields["sqDeq_valid_pulse_count"] = count_pulses(
            window, "toLsqEnqCtrl_sqDeq_valid"
        )
        actual_fields["sqEmpty"] = window[-1].post_int("sqEmpty")
        env.checker.check_fields(
            "M-EXC-STORE-FIELDS",
            expected=expected_fields,
            actual=actual_fields,
        )
        env.checker.sample_coverage(
            "CK-EXC",
            "store_fields_match",
            metadata={
                "scenario": "SC-EXC-STORE",
                "variant": variant_index,
                "denied": denied,
                "corrupt": corrupt,
                "cycle": pulse_rec.index,
            },
        )

    # Negative control: a normal cached Store that completes through the
    # sbuffer without any exception responses must not emit stExceptionInfo.
    env.driver.clear()
    await tx.reset(assert_cycles=2, release_cycles=1)
    control_rob = 8
    control_paddr = 0x1000
    pending = tx.issue_enq(
        enq_request(need_alloc=0b10, rob=control_rob, lq=0, sq_end=1, lane=0)
    )
    acc = await tx.wait_accepted(pending, timeout_cycles=4)
    assert acc.accepted is True
    await setup_store_entry(
        env,
        sq_idx=0,
        rob=control_rob,
        paddr=control_paddr,
        data=store_data,
        sta_size=3,
    )
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": control_rob + 1,
            "rob_pendingPtr_isFormer": 0,
            "rob_headIsLoad": 0,
            "sbuffer_req_0_ready": 1,
            "sbuffer_req_1_ready": 1,
            "mmioStout_ready": 1,
            "uncache_req_ready": 1,
            "flushSbuffer_empty": 1,
            "cmoOpReq_ready": 1,
        }
    )
    control_window = await env.steps(14)
    st_pulses = count_pulses(control_window, "stExceptionInfo_valid")
    ld_pulses = count_pulses(control_window, "ldExceptionInfo_valid")
    sbuf_pulses = count_pulses(control_window, "sbuffer_req_0_valid")
    sqdeq_pulses = count_pulses(
        control_window, "toLsqEnqCtrl_sqDeq_valid"
    )
    env.checker.check_fields(
        "M-EXC-STORE-NO-FALSE",
        expected={
            "stExceptionInfo_valid_pulse_count": 0,
            "ldExceptionInfo_valid_pulse_count": 0,
            "sbuffer_delivery_pulse_count": 1,
            "sqDeq_valid_pulse_count": 1,
            "sqEmpty": 1,
        },
        actual={
            "stExceptionInfo_valid_pulse_count": st_pulses,
            "ldExceptionInfo_valid_pulse_count": ld_pulses,
            "sbuffer_delivery_pulse_count": sbuf_pulses,
            "sqDeq_valid_pulse_count": sqdeq_pulses,
            "sqEmpty": control_window[-1].post_int("sqEmpty"),
        },
    )
    env.checker.sample_coverage(
        "CK-EXC",
        "store_no_false",
        metadata={
            "scenario": "SC-EXC-STORE",
            "control_st_pulses": st_pulses,
            "sbuffer_pulses": sbuf_pulses,
        },
    )

    env.driver.clear()
    finish = await tx.finish(
        observe_cycles=2, watch=WATCH_RESPONSE_CHANNELS
    )
    assert finish.ok is True
    assert finish.response_count == 0
