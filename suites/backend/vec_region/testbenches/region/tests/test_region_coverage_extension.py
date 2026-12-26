"""Directed coverage extension tests for VecRegionModule.

These tests exercise additional legal DUT paths (all vector-register writeback
addresses, vector issue channels 2/3 and vstd queue 1) with independent checks.
"""

from __future__ import annotations

import random

import pytest

from suites.backend.vec_region.testbenches.region.model import alu_xor
from suites.backend.vec_region.testbenches.region.transactions import (
    DispatchUop,
    VstdUop,
    FU_VALU,
    FU_VSTD,
)

MASK128 = (1 << 128) - 1


@pytest.mark.scenario("S-WB-OUTPUT")
@pytest.mark.asyncio
async def test_regfile_writeback_sweep_all_registers(region__env, ut_check, request):
    env = region__env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed ^ 0x5EED)
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        expected = []
        actual = []
        for reg in range(128):
            first = rng.getrandbits(128)
            for value in (first, first ^ MASK128, first):
                observed = await env.preload_vreg(reg, value, port=6)
                channel, pdest, data = observed[0]
                actual.append((channel, pdest, data))
                expected.append((4, reg, value))
        ut_check("M-WB-VALUE", expected=expected, actual=actual)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 0


@pytest.mark.scenario("S-ALU-RESULT")
@pytest.mark.asyncio
async def test_alu_result_on_channels_2_and_3(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        a = int("f0" * 16, 16)
        b = int("0f" * 16, 16)
        await env.preload_vreg(1, a, port=6)
        await env.preload_vreg(2, b, port=7)
        expected_values = []
        expected_targets = []
        actual_values = []
        actual_targets = []
        for channel in (2, 3):
            pdest = 30 + channel
            rob_idx = 0x60 + channel
            uop = DispatchUop(
                fuType=FU_VALU, opcode=0x340, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, latency=0,
            )
            accepted = await env.send_dispatch(channel, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            vpwb = [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]
            expected_values.append((channel, pdest, alu_xor(a, b)))
            expected_targets.append((channel, pdest))
            actual_values.extend(vpwb)
            actual_targets.extend((ch, pd) for ch, pd, _data in vpwb)
        ut_check("M-ALU-VALUE", expected=expected_values, actual=actual_values)
        ut_check("M-ALU-TARGET", expected=expected_targets, actual=actual_targets)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 2


@pytest.mark.scenario("S-VSTD-ROUTE")
@pytest.mark.asyncio
async def test_vstd_route_queue1(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        data = 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0
        await env.preload_vreg(4, data, port=6)
        uop = VstdUop(
            opcode=0x0B, sqIdx_value=0x33, robIdx_value=0x36,
            psrc_0=4, srcType_0=4, srcState_0=1,
        )
        accepted = await env.send_vstd(1, 0, uop)
        result = await env.wait_completion(accepted, timeout_cycles=25)
        expected_event = (5, FU_VSTD, 0x0B, data, 1, 0, 0x33)
        actual_events = [
            (
                e["queue"], e["fuType"], e["fuOpType"], e["data"],
                e["sq_first"], e["sq_second"], e["sq_value"],
            )
            for _, e in result.summary["vstd"]
        ]
        rob = [(e["channel"], e["robIdx"]) for _, e in result.summary["rob"]]
        ut_check("M-VSTD-ACCEPT", expected=[(5, 0x36)], actual=rob)
        ut_check("M-VSTD-DATA", expected=[expected_event], actual=actual_events)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 1


@pytest.mark.scenario("S-ISSUE-WAKEUP")
@pytest.mark.asyncio
async def test_unready_queue_fill_no_spurious_wakeup(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        sent = 0
        for i in range(20):
            snap = env.snapshot()
            if not snap["can_accept_0_0"].as_int():
                break
            uop = DispatchUop(
                fuType=FU_VALU, opcode=0x140, robIdx_value=0x80 + i,
                pdest=40 + (i % 16), psrc_0=1, psrc_1=2,
                srcType_0=4, srcType_1=4, srcState_0=0, srcState_1=0,
                vpWen=1, latency=0,
            )
            env.drive(uop.to_bundle(0, 0))
            await env.step()
            env.drive({"uop_0_0_valid": 0})
            sent += 1
        snapshots = await env.collect(6)
        # Observe no writeback or wakeup while every accepted uop is source-not-ready.
        from suites.backend.vec_region.testbenches.region.checker import summarize_window
        summary = summarize_window(snapshots)
        wake_events = [(e["channel"], e["pdest"]) for _, e in summary["wakeup"]]
        ut_check("M-ISSUE-WAKEUP", expected=[], actual=wake_events)
        assert sent > 0
        await env.reset_dut()


@pytest.mark.scenario("S-WB-OUTPUT")
@pytest.mark.asyncio
async def test_vl_register_writeback_sweep(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        expected = []
        snapshots = []
        for addr in range(32):
            value = (addr * 13 + 7) & 0xFF
            expected.append((addr, value))
            env.drive({"int_vlwb_wen": 1, "int_vlwb_pdest": addr, "int_vlwb_data": value})
            snapshots.append(await env.step())
        env.drive({"int_vlwb_wen": 0})
        for _ in range(8):
            snapshots.append(await env.step())
        actual = [
            (snap["vlwb_pdest"].as_int(), snap["vlwb_data"].as_int())
            for snap in snapshots if snap["vlwb_wen"].as_int()
        ]
        ut_check("M-WB-VALUE", expected=expected, actual=actual)
        finish = await env.finish(observe_cycles=4)
        assert finish["accepted"] == finish["completed"] == 0


@pytest.mark.scenario("S-WB-OUTPUT")
@pytest.mark.asyncio
async def test_v0_writeback_from_memory_ports(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        patterns = [(MASK128, 31), (0, 1)]
        snapshots = []
        for data, pdest in patterns:
            values = {}
            for port in (6, 7, 8):
                values[f"vld_v0wb_{port}_wen"] = 1
                values[f"vld_v0wb_{port}_pdest"] = pdest
                values[f"vld_v0wb_{port}_data"] = data
            env.drive(values)
            snapshots.append(await env.step())
        env.drive({f"vld_v0wb_{port}_wen": 0 for port in (6, 7, 8)})
        for _ in range(6):
            snapshots.append(await env.step())
        actual = []
        for snap in snapshots:
            for i in range(7):
                if snap[f"v0wb_{i}_wen"].as_int():
                    actual.append((
                        i,
                        snap[f"v0wb_{i}_pdest"].as_int(),
                        snap[f"v0wb_{i}_data"].as_int(),
                    ))
        expected = []
        for data, pdest in patterns:
            expected.extend([(1, pdest, data), (2, pdest, data), (3, pdest, data)])
        ut_check("M-WB-VALUE", expected=expected, actual=actual)
        finish = await env.finish(observe_cycles=4)
        assert finish["accepted"] == finish["completed"] == 0


@pytest.mark.scenario("S-ALU-RESULT")
@pytest.mark.asyncio
async def test_alu_result_on_slot1_all_channels(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        a = int("f0" * 16, 16)
        b = int("0f" * 16, 16)
        await env.preload_vreg(1, a, port=6)
        await env.preload_vreg(2, b, port=7)
        expected_values = []
        expected_targets = []
        actual_values = []
        actual_targets = []
        for channel in range(4):
            pdest = 40 + channel
            rob_idx = 0x70 + channel
            uop = DispatchUop(
                fuType=FU_VALU, opcode=0x340, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, latency=0,
            )
            accepted = await env.send_dispatch(channel, 1, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            vpwb = [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]
            expected_values.append((channel, pdest, alu_xor(a, b)))
            expected_targets.append((channel, pdest))
            actual_values.extend(vpwb)
            actual_targets.extend((ch, pd) for ch, pd, _data in vpwb)
        ut_check("M-ALU-VALUE", expected=expected_values, actual=actual_values)
        ut_check("M-ALU-TARGET", expected=expected_targets, actual=actual_targets)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 4


@pytest.mark.scenario("S-VSTD-ROUTE")
@pytest.mark.asyncio
async def test_vstd_route_slot1(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        data = 0x112233445566778899AABBCCDDEEFF11
        await env.preload_vreg(5, data, port=6)
        uop = VstdUop(
            opcode=0x0C, sqIdx_value=0x34, robIdx_value=0x37,
            psrc_0=5, srcType_0=4, srcState_0=1,
        )
        accepted = await env.send_vstd(0, 1, uop)
        result = await env.wait_completion(accepted, timeout_cycles=25)
        expected_event = (4, FU_VSTD, 0x0C, data, 1, 0, 0x34)
        actual_events = [
            (
                e["queue"], e["fuType"], e["fuOpType"], e["data"],
                e["sq_first"], e["sq_second"], e["sq_value"],
            )
            for _, e in result.summary["vstd"]
        ]
        rob = [(e["channel"], e["robIdx"]) for _, e in result.summary["rob"]]
        ut_check("M-VSTD-ACCEPT", expected=[(4, 0x37)], actual=rob)
        ut_check("M-VSTD-DATA", expected=[expected_event], actual=actual_events)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 1
