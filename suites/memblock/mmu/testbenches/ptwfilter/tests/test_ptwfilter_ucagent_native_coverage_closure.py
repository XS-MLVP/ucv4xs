"""Native coverage closure tests for PTWFilter slot issue and match paths."""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.transactions import Ask, Ctx, CycleInput, FlushEvents, Payload

ALL_ONES_38 = (1 << 38) - 1
ALL_ONES_35 = (1 << 35) - 1


@pytest.mark.asyncio
@pytest.mark.scenario("S-SEND-PRIO")
async def test_send_all_slots_and_reallocate(uca_ptwfilter_env):
    """Fill all eight slots, handshake slots 4..7, flush and reallocate."""
    env = uca_ptwfilter_env
    await env.reset()
    rounds = (
        ([i for i in range(8)], 0, 0),
        ([ALL_ONES_38 ^ i for i in range(8)], 3, 1),
        ([i for i in range(8)], 0, 0),
    )
    for keys, mode, get_gpa in rounds:
        for key in keys:
            await env.step(
                CycleInput(ask=Ask(vpn=key, s2xlate=mode, get_gpa=get_gpa))
            )
        for _ in range(8):
            await env.step(CycleInput(walk_ready=1))
        empty = await env.step(CycleInput(walk_ready=1))
        assert empty.expectation.walk.valid == 0
        await env.step(CycleInput(events=FlushEvents(sfence=1)))
        await env.step(CycleInput())
        clear = await env.step(CycleInput())
        assert clear.expectation.flush_active == 1
        await env.step(CycleInput())
    await env.reset()
    env.check_widths()
    assert env.width_issues() == {}
    summary = await env.finish()
    assert summary["outstanding_slots"] == 0
    assert summary["resp_valid"] == 0
    assert summary["width_issues"] == 0


@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MULTI")
async def test_match_compare_toggle_for_all_slots(uca_ptwfilter_env):
    """Drive matching and mismatching mode-3 replies across all eight slots."""
    env = uca_ptwfilter_env
    ctx = Ctx(satp_asid=0x1111, vsatp_asid=0x2222, hgatp_vmid=0x3333)
    keys = [ALL_ONES_38 ^ i for i in range(8)]
    base = {
        "s2xlate": 3,
        "s1_entry_vmid": 0x3333,
        "s1_entry_asid": 0x2222,
        "s1_entry_level": 3,
        "s2_entry_level": 3,
        "s1_entry_n": 0,
        "s2_entry_n": 0,
        "s1_entry_perm_g": 0,
        "s1_entry_v": 1,
    }
    mismatch = Payload(**base, s1_entry_tag=0, s2_entry_tag=0)
    match = Payload(
        **base, s1_entry_tag=ALL_ONES_35, s2_entry_tag=ALL_ONES_38
    )
    await env.reset()
    for key in keys:
        await env.step(
            CycleInput(ctx=ctx, ask=Ask(vpn=key, s2xlate=3, get_gpa=0))
        )
    await env.step(CycleInput(ctx=ctx, reply_valid=1, reply=mismatch))
    await env.step(CycleInput(ctx=ctx, reply_valid=1, reply=match))
    r_fill = await env.step(
        CycleInput(ctx=ctx, reply_valid=1, reply=mismatch)
    )
    r_after = await env.step(CycleInput(ctx=ctx))
    assert r_fill.expectation.fill.valid == 1
    assert r_fill.expectation.hit_count == 8
    assert r_after.expectation.walk.valid == 0
    env.check_widths()
    assert env.width_issues() == {}
    summary = await env.finish()
    assert summary["outstanding_slots"] == 0
    assert summary["resp_valid"] == 0
    assert summary["width_issues"] == 0
