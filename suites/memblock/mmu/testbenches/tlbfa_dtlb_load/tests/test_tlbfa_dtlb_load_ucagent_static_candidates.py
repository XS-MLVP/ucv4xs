"""Targeted dynamic experiments for static RTL candidates (TLBFA_1)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import leaf_entry_from_write
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.transactions import ReadRequest, WriteRequest

BASE_WRITE = WriteRequest(
    way_idx=5,
    s2xlate=0,
    s1_tag=0x12342 >> 3,
    s1_asid=0,
    s1_level=0,
    s1_n=0,
    s1_ppn=0x34560 >> 3,
    s1_ppn_low=(1, 2, 5, 4, 6, 7, 0, 3),
    s1_valididx=0xFF,
    s1_v=1,
    s1_perm_r=1,
    s1_perm_w=1,
    s1_perm_x=0,
    s1_perm_a=1,
    s1_perm_d=1,
    s1_perm_u=1,
    s1_perm_g=0,
    s1_pf=0,
    s1_af=1,
    s1_pbmt=1,
    s2_pbmt=2,
    s2_gpf=1,
    s2_gaf=0,
    s2_perm_d=1,
    s2_perm_a=1,
    s2_perm_x=0,
    s2_perm_w=0,
    s2_perm_r=1,
)


def _leaf(
    way_idx: int,
    vpn: int,
    *,
    ppn: int = 0x34560 >> 3,
    ppn_low: tuple[int, ...] = (1, 2, 5, 4, 6, 7, 0, 3),
    pbmt: int = 1,
    g_pbmt: int = 2,
) -> WriteRequest:
    return replace(
        BASE_WRITE,
        way_idx=way_idx,
        s1_tag=vpn >> 3,
        s1_ppn=ppn,
        s1_ppn_low=ppn_low,
        s1_pbmt=pbmt,
        s2_pbmt=g_pbmt,
    )


@pytest.mark.scenario("S-COLLISION-SAMEWAY")
@pytest.mark.scenario("S-WAY-DOUBLE")
@pytest.mark.asyncio
async def test_static_multihit_write_collision(uca_tlbfa_dtlb_load_env):
    """S-MULTIHIT-WRITE-1: write during a multi-hit feedback-clear beat.

    Stimulus: reset; write two duplicate mode-0 leaf items (same tag) to legal
    ways 5 and 40; query the duplicate VPN on lane 0 (double-hit response with
    hit=0 and io_multiHit=1).  On the response/feedback-clear beat, write a
    fresh legal item (new VPN) to way 5 while lane 0 reads the new VPN; on the
    next beat read the new VPN on lane 1.
    Expected (REQ-COLLISION, confirmed CK-COLLISION): the same-beat read of the
    new VPN misses (no same-edge bypass), and the next-beat read consumes the
    new value (hit=1 with the new entry's PPN/fields).  The multi-hit feedback
    clear must not invalidate the concurrently written new entry.
    Completion: the double-hit beat, same-beat miss and next-beat hit are
    compared, with no outstanding read obligation at finish.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    duplicate_vpn = 0x12342
    duplicate = _leaf(5, duplicate_vpn)
    await env.write_entry(duplicate)
    await env.write_entry(replace(duplicate, way_idx=40))

    double_obs = await env.read(ReadRequest(lane=0, vpn=duplicate_vpn))
    combined_actual = dict(double_obs.response(0).values())
    combined_actual["multi_hit"] = double_obs.multi_hit
    env.check_response(
        "M-WAY-DOUBLE-NO-VALID",
        0,
        combined_actual,
        {"hit": 0, "multi_hit": 1},
    )

    new_vpn = 0x23456
    new_write = _leaf(
        5,
        new_vpn,
        ppn=0x20008 >> 3,
        ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
        pbmt=2,
        g_pbmt=1,
    )
    read_tx = env.issue_read(ReadRequest(lane=0, vpn=new_vpn))
    write_tx = env.issue_write(new_write)
    batch = await env.accept()
    assert write_tx.accepted
    assert batch.read_lanes == (0,)
    same_beat_response = await env.receive(read_tx)
    env.check_response("M-COLLISION-NO-BYPASS", 0, same_beat_response, {"hit": 0})

    entries = [leaf_entry_from_write(new_write)]
    next_request = ReadRequest(lane=1, vpn=new_vpn)
    next_expected = env.expected_for(entries, next_request)
    assert next_expected["hit"] == 1
    next_obs = await env.read(next_request)
    env.check_observation("M-COLLISION-NEXT-NEW", next_obs, 1, next_expected)
    await env.finish(timeout_cycles=2, observe_cycles=1)
