"""Shared helpers for scenario tests (no DUT functionality hidden here)."""
from __future__ import annotations

from suites.backend.fp_region.testbenches.region.checker import expected_wb, normalize_writebacks
from suites.backend.fp_region.testbenches.region.transactions import FMT_F16, FMT_F32, FMT_F64


def f32(bits):
    return 0xFFFFFFFF00000000 | (bits & 0xFFFFFFFF)


def f16(bits):
    return 0xFFFFFFFFFFFF0000 | (bits & 0xFFFF)


async def preload(env, values, ports=(6, 7, 8, 2)):
    for i, (addr, value) in enumerate(values.items()):
        await env.write_fp_reg(addr, value, port=ports[i % len(ports)])


def idle_summary(env):
    wb_cycles = 0
    wake_cycles = 0
    for _, s in env.snapshots:
        if (any(s[f"out_fpWbNext_{i}_0_wen"] for i in range(4))
                or s["out_gpWbNext_0_0_wen"]
                or any(s[f"out_toRob_writeback_{i}_0_valid"] for i in range(4))
                or any(s[f"out_fpWb_{i}_wen"] for i in range(7))):
            wb_cycles += 1
        if (any(s[f"out_toDispatch_wakeUpFp_{i}_wen"] for i in range(7))
                or s["out_toIntRegion_wakeupF2I_wen"]
                or any(s[f"out_toVecRegion_wbWakeUp_{i}_wen"] for i in range(7))):
            wake_cycles += 1
    latest = env.latest_snapshot() or {}
    can_accept = [latest.get(f"out_toDispatch_canAccept_{g}_{s}", -1)
                  for g in range(4) for s in range(2)]
    return {"writeback_active_cycles": wb_cycles,
            "wakeup_active_cycles": wake_cycles,
            "can_accept": can_accept}


def wb_by_rob(env):
    return {e.rob_value: e for e in env.events if e.kind in ("fpWbNext", "gpWbNext")}


def wakeup_pulses(env, start_cycle, end_cycle):
    """Return [(cycle, channel, pdest)] for dispatch wakeup outputs."""
    rows = []
    for cyc, s in env.snapshots:
        if start_cycle <= cyc <= end_cycle:
            for i in range(7):
                if s[f"out_toDispatch_wakeUpFp_{i}_wen"]:
                    rows.append((cyc, i, s[f"out_toDispatch_wakeUpFp_{i}_pdest"]))
    return rows
