"""Routing and sideband coverage extension tests for VecRegionModule.

Covers the load-to-ROB vector writeback pipeline (vldS3RobWb inputs),
wakeup broadcast inputs with an idle queue, and v0 mask writeback from all
four issue channels. Expected values come from input history identity and
the independent ALU XOR software model.
"""

from __future__ import annotations

import pytest

from suites.backend.vec_region.testbenches.region.checker import wakeup_events
from suites.backend.vec_region.testbenches.region.model import alu_xor
from suites.backend.vec_region.testbenches.region.transactions import DispatchUop, FU_VALU


def _non_wakeup_activity(snap):
    values = []
    for i in range(7):
        values.append(snap[f"vpwb_{i}_wen"].as_int())
        values.append(snap[f"v0wb_{i}_wen"].as_int())
    values.append(snap["vlwb_wen"].as_int())
    values.append(snap["vlwakeup_wen"].as_int())
    for i in range(6):
        values.append(snap[f"rob_wb_{i}_valid"].as_int())
    for i in (6, 7, 8):
        values.append(snap[f"rob_vld_{i}_valid"].as_int())
    for q in (4, 5):
        values.append(snap[f"vstd_out_{q}_valid"].as_int())
    return values


@pytest.mark.scenario("S-ROB-COMPLETE")
@pytest.mark.asyncio
async def test_vld_rob_writeback_pipeline(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        driven = {}
        expected = []
        for port in (6, 7, 8):
            value = 0x40 + port
            flag = port & 1
            is_former = (port >> 1) & 1
            trigger = port & 0xF
            driven.update({
                f"vld_robwb_{port}_valid": 1,
                f"vld_robwb_{port}_bits_robIdx_flag": flag,
                f"vld_robwb_{port}_bits_robIdx_value": value,
                f"vld_robwb_{port}_bits_robIdx_isFormer": is_former,
                f"vld_robwb_{port}_bits_exceptionVec_23": port & 1,
                f"vld_robwb_{port}_bits_exceptionVec_13": (port >> 1) & 1,
                f"vld_robwb_{port}_bits_trigger": trigger,
            })
            expected.append((port, flag, value, is_former, trigger))
        env.drive(driven)
        observed = []
        await env.step()
        env.drive({f"vld_robwb_{port}_valid": 0 for port in (6, 7, 8)})
        for _ in range(8):
            snap = await env.step()
            for port in (6, 7, 8):
                if snap[f"rob_vld_{port}_valid"].as_int():
                    observed.append((
                        port,
                        snap[f"rob_vld_{port}_flag"].as_int(),
                        snap[f"rob_vld_{port}_value"].as_int(),
                        snap[f"rob_vld_{port}_isFormer"].as_int(),
                        snap[f"rob_vld_{port}_trigger"].as_int(),
                    ))
        ut_check("M-ROB-ONE", expected=expected, actual=observed)
        drain = [await env.step() for _ in range(3)]
        idle = []
        for snap in drain:
            for port in (6, 7, 8):
                idle.append(snap[f"rob_vld_{port}_valid"].as_int())
        ut_check("M-ROB-NO-SPOOL", expected=[0] * len(idle), actual=idle)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 0


@pytest.mark.scenario("S-ISSUE-WAKEUP")
@pytest.mark.asyncio
async def test_wakeup_broadcast_idle_no_spurious(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        await env.step()
        await env.step()
        values = {}
        for i in range(7):
            values[f"fp_wakeup_{i}_wen"] = 1
            values[f"fp_wakeup_{i}_pdest"] = 20 + i
            values[f"fp_wakeup_{i}_delay"] = 1
        for i in range(3):
            values[f"mem_wakeup_{i}_wen"] = 1
            values[f"mem_wakeup_{i}_pdest"] = 30 + i
            values[f"mem_wakeup_{i}_delay"] = 2
        env.drive(values)
        driven_snaps = [await env.step() for _ in range(4)]
        env.drive({name: 0 for name in values if name.endswith("_wen")})
        quiet_snaps = [await env.step() for _ in range(4)]
        snapshots = driven_snaps + quiet_snaps
        # mem wakeup inputs are forwarded to dispatch wakeup outputs 4..6.
        expected_wakeup = [(4, 30), (5, 31), (6, 32)] * len(driven_snaps)
        actual_wakeup = [
            (e["channel"], e["pdest"])
            for snap in driven_snaps for e in wakeup_events(snap)
        ]
        ut_check("M-ISSUE-WAKEUP", expected=expected_wakeup, actual=actual_wakeup)
        quiet_wakeup = [
            (e["channel"], e["pdest"])
            for snap in quiet_snaps for e in wakeup_events(snap)
        ]
        ut_check("M-ISSUE-NO-SPOOL", expected=[], actual=quiet_wakeup)
        activity = [
            value for snap in snapshots for value in _non_wakeup_activity(snap)
        ]
        iq_counts = [
            snap[f"iq_valid_num_{ch}"].as_int()
            for snap in snapshots for ch in range(4)
        ]
        ut_check("M-ISSUE-NO-SPOOL", expected=[0] * len(activity), actual=activity)
        ut_check("M-ISSUE-NO-SPOOL", expected=[0] * len(iq_counts), actual=iq_counts)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 0


@pytest.mark.scenario("S-WB-OUTPUT")
@pytest.mark.asyncio
async def test_v0_writeback_from_issue_channels(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        a = int("f0" * 16, 16)
        b = int("0f" * 16, 16)
        await env.preload_vreg(1, a, port=6)
        await env.preload_vreg(2, b, port=7)
        expected_vpwb = []
        actual_vpwb = []
        expected_v0 = []
        actual_v0 = []
        # Issue pipe to v0 writeback port mapping from the generated RTL.
        channel_to_v0_port = {0: 4, 1: 5, 2: 6, 3: 0}
        for channel in range(4):
            pdest = 40 + channel
            pdest_v0 = 10 + channel
            uop = DispatchUop(
                fuType=FU_VALU, opcode=0x340, robIdx_value=0xD0 + channel,
                pdest=pdest, pdestV0=pdest_v0,
                psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, v0Wen=1, latency=0,
            )
            accepted = await env.send_dispatch(channel, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=25)
            vpwb = [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]
            expected_vpwb.append((channel, pdest, alu_xor(a, b)))
            actual_vpwb.extend(vpwb)
            for snap in result.snapshots:
                for port in range(7):
                    if snap[f"v0wb_{port}_wen"].as_int():
                        actual_v0.append((
                            port,
                            snap[f"v0wb_{port}_pdest"].as_int(),
                            snap[f"v0wb_{port}_data"].as_int(),
                        ))
            expected_v0.append((channel_to_v0_port[channel], pdest_v0, 0))
        ut_check("M-WB-VALUE", expected=expected_vpwb, actual=actual_vpwb)
        ut_check("M-WB-VALUE", expected=expected_v0, actual=actual_v0)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 4
