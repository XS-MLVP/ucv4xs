"""Scenario tests for VecRegionModule active verification scenarios."""

from __future__ import annotations

import pytest

from suites.backend.vec_region.testbenches.region.checker import idle_signals, wakeup_events
from suites.backend.vec_region.testbenches.region.coverage import sample_comparison
from suites.backend.vec_region.testbenches.region.model import (
    alu_and,
    alu_xor,
    cvt_i32_to_f32,
    data_class,
    div_u32,
    imm_pattern,
    mac_u8,
    move_passthrough,
)
from suites.backend.vec_region.testbenches.region.transactions import (
    DispatchUop,
    VstdUop,
    FU_VALU,
    FU_VIMAC,
    FU_VFCVT,
    FU_VIDIV,
    FU_VMOVE,
    FU_VSTD,
)

MASK128 = (1 << 128) - 1


def _vpwb_events(result):
    return [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]


def _rob_events(result):
    return [(e["channel"], e["robIdx"]) for _, e in result.summary["rob"]]


@pytest.mark.scenario("S-RESET-IDLE")
@pytest.mark.asyncio
async def test_reset_idle_silence_and_recovery(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        env.drive({"reset": 1})
        snaps_reset = await env.collect(4)
        env.drive({"reset": 0})
        await env.step()
        snaps_after = await env.collect(3)
        all_snaps = snaps_reset + snaps_after
        quiet = [int(not any(idle_signals(snap))) for snap in all_snaps]
        sample_comparison(env.coverage, reset_idle_quiet=int(all(quiet)))
        ut_check("M-RESET-IDLE", expected=[1] * len(all_snaps), actual=quiet)

        await env.set_vl(16)
        uop = DispatchUop(
            fuType=FU_VMOVE, opcode=0x0C, robIdx_value=0x11,
            pdest=5, imm=0x15, selImm=9, vsew=0, latency=0,
        )
        can_accept = env.snapshot()["can_accept_0_0"].as_int()
        accepted = await env.send_dispatch(0, 0, uop)
        result = await env.wait_completion(accepted, timeout_cycles=20)
        expected_data = move_passthrough(imm_pattern(0x15, 9, 0))
        ut_check("M-RESET-RECOVER", expected=[1], actual=[can_accept])
        ut_check(
            "M-RESET-RECOVER",
            expected=[(0, 5, expected_data)],
            actual=_vpwb_events(result),
        )
        ut_check("M-RESET-RECOVER", expected=[(0, 0x11)], actual=_rob_events(result))
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 1


@pytest.mark.scenario("S-ENQ-ACCEPT")
@pytest.mark.asyncio
async def test_enq_accept_can_accept_and_progress(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        snap = env.snapshot()
        can_accept = [
            snap[f"can_accept_{ch}_{slot}"].as_int()
            for ch in range(4) for slot in range(2)
        ]
        sample_comparison(env.coverage, enq_can_accept=int(all(v == 1 for v in can_accept)))
        ut_check("M-ENQ-CANACCEPT", expected=[1] * len(can_accept), actual=can_accept)

        uop = DispatchUop(
            fuType=FU_VMOVE, opcode=0x0C, robIdx_value=0x12,
            pdest=6, imm=0x05, selImm=9, vsew=0, latency=0,
        )
        accepted = await env.send_dispatch(0, 0, uop)
        result = await env.wait_completion(accepted, timeout_cycles=20)
        expected_data = move_passthrough(imm_pattern(0x05, 9, 0))
        vpwb = _vpwb_events(result)
        rob = _rob_events(result)
        sample_comparison(
            env.coverage,
            enq_uop_progress=int(len(vpwb) == 1 and len(rob) == 1),
        )
        ut_check("M-ENQ-ACCOUNT", expected=[(0, 6, expected_data)], actual=vpwb)
        ut_check("M-ENQ-ACCOUNT", expected=[(0, 0x12)], actual=rob)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 1


@pytest.mark.scenario("S-ISSUE-WAKEUP")
@pytest.mark.asyncio
async def test_issue_wakeup_and_idle_quiet(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        a = int("f0" * 16, 16)
        b = int("0f" * 16, 16)
        await env.preload_vreg(1, a, port=6)
        await env.preload_vreg(2, b, port=7)
        uop = DispatchUop(
            fuType=FU_VALU, opcode=0x340, robIdx_value=0x13, pdest=7,
            psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
            srcState_0=1, srcState_1=1, vpWen=1, latency=0,
        )
        accepted = await env.send_dispatch(0, 0, uop)
        result = await env.wait_completion(accepted, timeout_cycles=20)
        wakeup = [(e["channel"], e["pdest"]) for _, e in result.summary["wakeup"]]
        sample_comparison(
            env.coverage,
            issue_wakeup_match=int(wakeup == [(0, 7)]),
        )
        ut_check("M-ISSUE-WAKEUP", expected=[(0, 7)], actual=wakeup)

        idle_snaps = await env.collect(4)
        iq_counts = [
            snap[f"iq_valid_num_{ch}"].as_int()
            for snap in idle_snaps for ch in range(4)
        ]
        wake_counts = [
            len(wakeup_events(snap)) for snap in idle_snaps
        ]
        quiet = int(not any(iq_counts) and not any(wake_counts))
        sample_comparison(env.coverage, issue_no_spurious=quiet)
        ut_check(
            "M-ISSUE-NO-SPOOL",
            expected=[0] * (len(iq_counts) + len(wake_counts)),
            actual=iq_counts + wake_counts,
        )
        finish = await env.finish(observe_cycles=2)
        assert finish["accepted"] == finish["completed"] == 1


@pytest.mark.scenario("S-ALU-RESULT")
@pytest.mark.asyncio
async def test_alu_result_values_and_targets(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        a = int("f0" * 16, 16)
        b = int("0f" * 16, 16)
        await env.preload_vreg(1, a, port=6)
        await env.preload_vreg(2, b, port=7)
        jobs = [
            (0x140, 10, 2, 0x14, alu_and(a, b)),
            (0x340, 11, 2, 0x15, alu_xor(a, b)),
            (0x140, 12, 1, 0x16, alu_and(a, a)),
        ]
        expected_values = []
        expected_targets = []
        actual_values = []
        actual_targets = []
        for opcode, pdest, psrc_1, rob_idx, expected in jobs:
            uop = DispatchUop(
                fuType=FU_VALU, opcode=opcode, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=1, psrc_1=psrc_1, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, latency=0,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            vpwb = _vpwb_events(result)
            sample_comparison(
                env.coverage,
                alu_data_class=data_class(vpwb[0][2]) if vpwb else -1,
                alu_target_match=int(len(vpwb) == 1 and vpwb[0][1] == pdest),
            )
            expected_values.append((0, pdest, expected))
            expected_targets.append((0, pdest))
            actual_values.extend(vpwb)
            actual_targets.extend((channel, actual_pdest) for channel, actual_pdest, _data in vpwb)

        ut_check("M-ALU-VALUE", expected=expected_values, actual=actual_values)
        ut_check("M-ALU-TARGET", expected=expected_targets, actual=actual_targets)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 3


@pytest.mark.scenario("S-FMA-RESULT")
@pytest.mark.asyncio
async def test_fma_multiply_result_and_flags(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        zero = 0
        ones8 = int("01" * 16, 16)
        full8 = int("ff" * 16, 16)
        three8 = int("03" * 16, 16)
        await env.preload_vreg(1, zero, port=6)
        await env.preload_vreg(2, ones8, port=7)
        await env.preload_vreg(3, full8, port=8)
        await env.preload_vreg(4, three8, port=6)
        jobs = [
            (1, 2, 13, 0x17, mac_u8(zero, ones8)),
            (2, 3, 14, 0x18, mac_u8(ones8, full8)),
            (4, 4, 15, 0x19, mac_u8(three8, three8)),
        ]
        expected_values = []
        actual_values = []
        for psrc_0, psrc_1, pdest, rob_idx, expected in jobs:
            uop = DispatchUop(
                fuType=FU_VIMAC, opcode=0x000, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=psrc_0, psrc_1=psrc_1, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, vxsatWen=1, fflagsWen=1,
                latency=2,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=25)
            vpwb = _vpwb_events(result)
            rob = result.summary["rob"]
            flags = 0
            if rob:
                flags = int(bool(rob[0][1].get("fflags", 0)) or bool(rob[0][1].get("vxsat", 0)))
            sample_comparison(
                env.coverage,
                fma_data_class=data_class(vpwb[0][2]) if vpwb else -1,
                fma_flags_observed=flags,
            )
            expected_values.append((0, pdest, expected))
            actual_values.extend(vpwb)

        ut_check("M-FMA-VALUE", expected=expected_values, actual=actual_values)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 3


@pytest.mark.scenario("S-MOVE-RESULT")
@pytest.mark.asyncio
async def test_move_result_zero_and_ones_classes(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        jobs = [
            (0x00, 9, 8, 0x22),
            (0x1F, 8, 9, 0x23),
        ]
        expected_values = []
        expected_targets = []
        actual_values = []
        actual_targets = []
        for imm, sel_imm, pdest, rob_idx in jobs:
            uop = DispatchUop(
                fuType=FU_VMOVE, opcode=0x0C, robIdx_value=rob_idx, pdest=pdest,
                imm=imm, selImm=sel_imm, vsew=0, latency=0,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            vpwb = _vpwb_events(result)
            sample_comparison(
                env.coverage,
                move_data_class=data_class(vpwb[0][2]) if vpwb else -1,
                move_target_match=int(len(vpwb) == 1 and vpwb[0][1] == pdest),
            )
            expected = move_passthrough(imm_pattern(imm, sel_imm, 0))
            expected_values.append((0, pdest, expected))
            expected_targets.append((0, pdest))
            actual_values.extend(vpwb)
            actual_targets.extend((channel, actual_pdest) for channel, actual_pdest, _data in vpwb)

        ut_check("M-MOVE-VALUE", expected=expected_values, actual=actual_values)
        ut_check("M-MOVE-TARGET", expected=expected_targets, actual=actual_targets)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 2


@pytest.mark.scenario("S-CVT-RESULT")
@pytest.mark.asyncio
async def test_cvt_result_int32_to_fp32(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        zero_vec = 0
        mixed = (5 << 96) | (16 << 64) | ((-1 & 0xFFFFFFFF) << 32) | 0
        await env.preload_vreg(1, zero_vec, port=6)
        await env.preload_vreg(2, mixed, port=7)
        jobs = [
            (1, 16, 0x1A),
            (2, 17, 0x1B),
        ]
        expected_values = []
        actual_values = []
        for psrc, pdest, rob_idx in jobs:
            uop = DispatchUop(
                fuType=FU_VFCVT, opcode=0x144, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=psrc, psrc_1=psrc, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, fflagsWen=1,
                latency=1,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            vpwb = _vpwb_events(result)
            rob = result.summary["rob"]
            flags = 0
            if rob:
                flags = int(bool(rob[0][1].get("fflags", 0)) or bool(rob[0][1].get("vxsat", 0)))
            sample_comparison(
                env.coverage,
                cvt_data_class=data_class(vpwb[0][2]) if vpwb else -1,
                cvt_flags_observed=flags,
            )
            expected = cvt_i32_to_f32(zero_vec if psrc == 1 else mixed)
            expected_values.append((0, pdest, expected))
            actual_values.extend(vpwb)

        ut_check("M-CVT-VALUE", expected=expected_values, actual=actual_values)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 2


@pytest.mark.scenario("S-DIV-RESULT")
@pytest.mark.asyncio
async def test_div_result_quotient_and_bounded_completion(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        dividend = (0xFFFFFFFF << 96) | (100 << 64) | (5 << 32) | 0
        divisor = (2 << 96) | (7 << 64) | (5 << 32) | 1
        ones32 = 0x00000001000000010000000100000001
        await env.preload_vreg(1, dividend, port=6)
        await env.preload_vreg(2, divisor, port=7)
        await env.preload_vreg(3, 0, port=8)
        await env.preload_vreg(4, ones32, port=6)
        await env.preload_vreg(5, MASK128, port=7)
        jobs = [
            (2, 1, 18, 0x1C, div_u32(dividend, divisor)),
            (4, 3, 19, 0x1D, div_u32(0, ones32)),
            (4, 5, 20, 0x1E, div_u32(MASK128, ones32)),
        ]
        expected_values = []
        actual_values = []
        for psrc_0, psrc_1, pdest, rob_idx, expected in jobs:
            uop = DispatchUop(
                fuType=FU_VIDIV, opcode=0x002, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=psrc_0, psrc_1=psrc_1, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, latency=0,
            )
            accepted = await env.send_dispatch(1, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=50)
            vpwb = _vpwb_events(result)
            rob = _rob_events(result)
            sample_comparison(
                env.coverage,
                div_data_class=data_class(vpwb[0][2]) if vpwb else -1,
                div_bounded_complete=int(len(vpwb) == 1 and len(rob) == 1),
            )
            ut_check(
                "M-DIV-COMPLETE",
                expected=[(1, 1)],
                actual=[(len(vpwb), len(rob))],
            )
            expected_values.append((1, pdest, expected))
            actual_values.extend(vpwb)

        ut_check("M-DIV-VALUE", expected=expected_values, actual=actual_values)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 3


@pytest.mark.scenario("S-VSTD-ROUTE")
@pytest.mark.asyncio
async def test_vstd_route_accept_and_identity(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        data = 0x112233445566778899AABBCCDDEEFF00
        await env.preload_vreg(3, data, port=6)
        snap = env.snapshot()
        can_accept = [
            snap[f"vstd_can_accept_{q}_{slot}"].as_int()
            for q in range(2) for slot in range(2)
        ]
        uop = VstdUop(
            opcode=0x0A, sqIdx_value=0x2A, robIdx_value=0x35,
            psrc_0=3, srcType_0=4, srcState_0=1,
        )
        accepted = await env.send_vstd(0, 0, uop)
        result = await env.wait_completion(accepted, timeout_cycles=25)
        vstd = result.summary["vstd"]
        rob = _rob_events(result)
        expected_event = (4, FU_VSTD, 0x0A, data, 1, 0, 0x2A)
        actual_events = [
            (
                e["queue"], e["fuType"], e["fuOpType"], e["data"],
                e["sq_first"], e["sq_second"], e["sq_value"],
            )
            for _, e in vstd
        ]
        sample_comparison(
            env.coverage,
            vstd_can_accept=int(all(v == 1 for v in can_accept)),
            vstd_identity_match=int(actual_events == [expected_event]),
        )
        ut_check("M-VSTD-ACCEPT", expected=[1] * 4, actual=can_accept)
        ut_check("M-VSTD-ACCEPT", expected=[(4, 0x35)], actual=rob)
        ut_check("M-VSTD-DATA", expected=[expected_event], actual=actual_events)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 1


@pytest.mark.scenario("S-WB-OUTPUT")
@pytest.mark.asyncio
async def test_wb_output_value_and_idle_quiet(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        uop = DispatchUop(
            fuType=FU_VMOVE, opcode=0x0C, robIdx_value=0x1F,
            pdest=21, imm=0x0A, selImm=9, vsew=0, latency=0,
        )
        accepted = await env.send_dispatch(0, 0, uop)
        result = await env.wait_completion(accepted, timeout_cycles=20)
        expected_data = move_passthrough(imm_pattern(0x0A, 9, 0))
        vpwb = _vpwb_events(result)
        sample_comparison(
            env.coverage,
            wb_target_match=int(vpwb == [(0, 21, expected_data)]),
        )
        ut_check("M-WB-VALUE", expected=[(0, 21, expected_data)], actual=vpwb)

        idle_snaps = await env.collect(4)
        wen_values = []
        for snap in idle_snaps:
            for i in range(7):
                wen_values.append(snap[f"vpwb_{i}_wen"].as_int())
            for i in range(7):
                wen_values.append(snap[f"v0wb_{i}_wen"].as_int())
            wen_values.append(snap["vlwb_wen"].as_int())
        sample_comparison(env.coverage, wb_idle_quiet=int(not any(wen_values)))
        ut_check("M-WB-IDLE", expected=[0] * len(wen_values), actual=wen_values)
        finish = await env.finish(observe_cycles=2)
        assert finish["accepted"] == finish["completed"] == 1


@pytest.mark.scenario("S-ROB-COMPLETE")
@pytest.mark.asyncio
async def test_rob_complete_identity_and_no_spurious(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        jobs = [
            (0x41, 22, 1),
            (0x42, 23, 2),
            (0x43, 24, 3),
        ]
        all_rob = []
        for rob_idx, pdest, imm in jobs:
            uop = DispatchUop(
                fuType=FU_VMOVE, opcode=0x0C, robIdx_value=rob_idx,
                pdest=pdest, imm=imm, selImm=9, vsew=0, latency=0,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            all_rob.extend(_rob_events(result))

        expected_rob = [(0, rob_idx) for rob_idx, _pdest, _imm in jobs]
        seen = all((channel, rob_idx) in all_rob for channel, rob_idx in expected_rob)
        unique = (
            len(all_rob) == len(set(all_rob)) == len(expected_rob)
            and set(all_rob) == set(expected_rob)
        )
        sample_comparison(
            env.coverage,
            rob_identity_seen=int(seen),
            rob_no_duplicate=int(unique),
        )
        ut_check("M-ROB-ONE", expected=expected_rob, actual=all_rob)

        idle_snaps = await env.collect(4)
        rob_activity = []
        for snap in idle_snaps:
            for i in range(6):
                rob_activity.append(snap[f"rob_wb_{i}_valid"].as_int())
            for i in (6, 7, 8):
                rob_activity.append(snap[f"rob_vld_{i}_valid"].as_int())
        ut_check(
            "M-ROB-NO-SPOOL",
            expected=[0] * len(rob_activity),
            actual=rob_activity,
        )
        finish = await env.finish(observe_cycles=2)
        assert finish["accepted"] == finish["completed"] == 3
