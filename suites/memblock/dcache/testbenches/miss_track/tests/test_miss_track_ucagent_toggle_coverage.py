"""Directed native line/branch/toggle closure test for MissTrack.

Exercises the entry_11/entry_14 src_vline update paths and sweeps address,
index, way, and event payload bits through both 0->1 and 1->0 directions.
Every cycle is compared against the independent model via ut_check.
"""
from __future__ import annotations

import pytest

from suites.memblock.dcache.testbenches.miss_track.transactions.ucagent import CycleRequest, Install, Invalidate, LaneInput

_BASE_ONES = ((1 << 44) - 1) << 6


def _vaddr_all_ones_high_at(idx_low6: int) -> int:
    return (_BASE_ONES & ~(0x3F << 6)) | ((idx_low6 & 0x3F) << 6)


def _vaddr_phase_b(k: int) -> int:
    low6 = 0x30 | ((~k) & 0x0F)
    return (0x3 << 12) | (low6 << 6)


def _vaddr_phase_c(k: int) -> int:
    return (0x3 << 14) | ((k & 0x0F) << 6)


def _check(uca_miss_track_env, outcome):
    uca_miss_track_env.check(["M-INDEX-LOW", "M-INDEX-XOR"],
              expected=outcome.expected, actual=outcome.actual)


async def _fill_phase(uca_miss_track_env, kind: str):
    for k in range(16):
        if kind == "a":
            va = _vaddr_all_ones_high_at(k)
            way = 1 << (k & 3)
        elif kind == "b":
            va = _vaddr_phase_b(k)
            way = 1 << (((~k) & 3))
        elif kind == "c":
            va = _vaddr_phase_c(k)
            way = 1 << (k & 3)
        else:
            va = _vaddr_all_ones_high_at(k)
            way = 1 << (((~k) & 3))
        outcome = await uca_miss_track_env.cycle(
            CycleRequest(install=Install(valid=True, vaddr=va, way=way)),
            context=f"toggle phase {kind} insert {k}",
        )
        _check(uca_miss_track_env, outcome)


@pytest.mark.asyncio
@pytest.mark.scenario("S-INDEX")
async def test_slot_updates_and_toggle_sweep(uca_miss_track_env, ut_check):
    # Phase A: fill 16 slots, high vline bits=1, idx=k, way_index=k&3.
    await uca_miss_track_env.clear_event(context="toggle phaseA clear")
    await _fill_phase(uca_miss_track_env, "a")
    # Update existing entries in slots 11 and 14 (same idx/way, different src_vline).
    for slot in (11, 14):
        va = _vaddr_all_ones_high_at(slot)
        alt = va ^ (1 << 48)
        way = 1 << (slot & 3)
        outcome = await uca_miss_track_env.cycle(
            CycleRequest(install=Install(valid=True, vaddr=alt, way=way)),
            context=f"toggle update slot {slot}",
        )
        _check(uca_miss_track_env, outcome)

    # Phases B/C/D toggle every entry field bit in both directions and toggle
    # entry valid 1->0 via clear then 0->1 via inserts.
    for kind in ("b", "c", "d"):
        await uca_miss_track_env.clear_event(context=f"toggle phase{kind} clear")
        await _fill_phase(uca_miss_track_env, kind)

    # Phase E: all four event sources (install + 3 S2 lanes) match every entry
    # slot so every eventMatches/updates control wire toggles high and low.
    for source in range(4):
        for slot in range(16):
            va = _vaddr_all_ones_high_at(slot)
            way = 1 << ((~slot) & 3)
            if source == 0:
                outcome = await uca_miss_track_env.cycle(
                    CycleRequest(install=Install(valid=True, vaddr=va, way=way)),
                    context=f"toggle match install slot {slot}",
                )
                _check(uca_miss_track_env, outcome)
            else:
                lane = source - 1
                lanes = [LaneInput() for _ in range(3)]
                lanes[lane] = LaneInput(s0_valid=True, s0_vaddr=va)
                outcome = await uca_miss_track_env.cycle(
                    CycleRequest(lanes=tuple(lanes)),
                    context=f"toggle match s0 lane {lane} slot {slot}",
                )
                _check(uca_miss_track_env, outcome)
                lanes = [LaneInput() for _ in range(3)]
                lanes[lane] = LaneInput(s2_valid=True, s2_vaddr=va, s2_way=way)
                outcome = await uca_miss_track_env.cycle(
                    CycleRequest(lanes=tuple(lanes)),
                    context=f"toggle match s2 lane {lane} slot {slot}",
                )
                _check(uca_miss_track_env, outcome)
    outcome = await uca_miss_track_env.idle(context="toggle phaseE drop")
    _check(uca_miss_track_env, outcome)

    # Full pin toggle sweep for all 50-bit vaddr, 8-bit idx and 4-bit way buses.
    all_ones_va = (1 << 50) - 1
    all_ones_lanes = tuple(
        LaneInput(s0_valid=True, s0_vaddr=all_ones_va,
                  s2_valid=True, s2_vaddr=all_ones_va, s2_way=0xF)
        for _ in range(3)
    )
    outcome = await uca_miss_track_env.cycle(
        CycleRequest(
            lanes=all_ones_lanes,
            install=Install(valid=True, vaddr=all_ones_va, way=0xF),
            invalidate=Invalidate(valid=True, idx=0xFF, way=0xF),
            clear=False,
        ),
        context="toggle pins all ones",
    )
    _check(uca_miss_track_env, outcome)
    zero_lanes = tuple(LaneInput() for _ in range(3))
    outcome = await uca_miss_track_env.cycle(
        CycleRequest(
            lanes=zero_lanes,
            install=Install(valid=True, vaddr=0, way=0),
            invalidate=Invalidate(valid=True, idx=0, way=0),
            clear=False,
        ),
        context="toggle pins all zeros",
    )
    _check(uca_miss_track_env, outcome)
