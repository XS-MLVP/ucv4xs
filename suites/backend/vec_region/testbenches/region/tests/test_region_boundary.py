"""Backpressure and flush-cancel boundary tests for VecRegionModule."""

from __future__ import annotations

import pytest

from suites.backend.vec_region.testbenches.region.checker import rob_events, summarize_window, vpwb_events, vstd_events, wakeup_events
from suites.backend.vec_region.testbenches.region.model import imm_pattern, move_passthrough
from suites.backend.vec_region.testbenches.region.transactions import DispatchUop, FU_VALU, FU_VMOVE


def _snapshot_events(snap):
    return (
        len(vpwb_events(snap)) + len(rob_events(snap))
        + len(wakeup_events(snap)) + len(vstd_events(snap))
    )


@pytest.mark.scenario("S-ENQ-ACCEPT")
@pytest.mark.asyncio
async def test_enq_backpressure_full_queue_quiet(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        sent = 0
        for i in range(40):
            snap = env.snapshot()
            if not snap["can_accept_0_0"].as_int():
                break
            uop = DispatchUop(
                fuType=FU_VALU, opcode=0x140, robIdx_value=0x10 + i,
                pdest=40 + (i % 16), psrc_0=1, psrc_1=2,
                srcType_0=4, srcType_1=4, srcState_0=0, srcState_1=0,
                vpWen=1, latency=0,
            )
            env.drive(uop.to_bundle(0, 0))
            await env.step()
            env.drive({"uop_0_0_valid": 0})
            sent += 1
        assert sent > 0
        settle = [await env.step() for _ in range(3)]
        assert settle[-1]["can_accept_0_0"].as_int() == 0
        full_count = settle[-1]["iq_valid_num_0"].as_int()
        assert full_count > 0
        # Legal producer holds valid low while canAccept is low.
        snaps = [await env.step() for _ in range(4)]
        actual = [
            (
                snap["can_accept_0_0"].as_int(),
                snap["iq_valid_num_0"].as_int(),
                _snapshot_events(snap),
            )
            for snap in snaps
        ]
        ut_check(
            "M-ENQ-BACKPRESSURE",
            expected=[(0, full_count, 0)] * len(snaps),
            actual=actual,
        )
        await env.reset_dut()
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 0


@pytest.mark.scenario("S-ISSUE-WAKEUP")
@pytest.mark.asyncio
async def test_flush_cancels_queued_uop_no_stale_output(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        canceled = DispatchUop(
            fuType=FU_VALU, opcode=0x340, robIdx_value=0x55, pdest=55,
            psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
            srcState_0=0, srcState_1=0, vpWen=1, latency=0,
        )
        kept = DispatchUop(
            fuType=FU_VALU, opcode=0x340, robIdx_value=0x44, pdest=44,
            psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
            srcState_0=0, srcState_1=0, vpWen=1, latency=0,
        )
        env.drive(canceled.to_bundle(0, 0))
        await env.step()
        env.drive({"uop_0_0_valid": 0})
        env.drive(kept.to_bundle(0, 1))
        await env.step()
        env.drive({"uop_0_1_valid": 0})
        settle = [await env.step() for _ in range(3)]
        pre_count = settle[-1]["iq_valid_num_0"].as_int()
        env.drive({
            "flush_valid": 1, "flush_bits_level": 1,
            "flush_bits_robIdx_flag": 0, "flush_bits_robIdx_value": 0x55,
            "flush_bits_robIdx_isFormer": 0,
        })
        await env.step()
        env.drive({"flush_valid": 0})
        snaps = [await env.step() for _ in range(4)]
        summary = summarize_window(snaps)
        stale_count = (
            len(summary["rob"]) + len(summary["vpwb"])
            + len(summary["wakeup"]) + len(summary["vstd"])
        )
        actual = [
            (snap["iq_valid_num_0"].as_int(), _snapshot_events(snap))
            for snap in snaps
        ]
        ut_check(
            "M-ISSUE-CANCEL",
            expected=[(pre_count - 1, 0)] * len(snaps),
            actual=actual,
        )
        ut_check("M-ISSUE-CANCEL", expected=[2, 0], actual=[pre_count, stale_count])

        # A subsequent legal uop still executes normally.
        later = DispatchUop(
            fuType=FU_VMOVE, opcode=0x0C, robIdx_value=0x66, pdest=66,
            imm=7, selImm=9, vsew=0, srcState_0=1, srcState_1=1,
            vpWen=1, latency=0,
        )
        accepted = await env.send_dispatch(0, 0, later)
        result = await env.wait_completion(accepted, timeout_cycles=20)
        vpwb = [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]
        rob = [(e["channel"], e["robIdx"]) for _, e in result.summary["rob"]]
        expected_data = move_passthrough(imm_pattern(7, 9, 0))
        wakeup = [(e["channel"], e["pdest"]) for _, e in result.summary["wakeup"]]
        ut_check("M-ISSUE-WAKEUP", expected=[(0, 66)], actual=wakeup)
        assert vpwb == [(0, 66, expected_data)]
        assert rob == [(0, 0x66)]
        await env.reset_dut()
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 1
