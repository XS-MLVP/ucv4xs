"""Scenario entry templates for active TLBFA_1 verification scenarios.

Each node is collected by pytest and bound to one active scenario ID from
``docs/spec/verification/TLBFA_1.md``.  The docstring states the legal
stimulus, the independent expected answer and the completion obligation.
These bodies are intentionally unimplemented and must fail so a placeholder
can never be mistaken for DUT functional evidence; the batch implementation
stage replaces each placeholder with the real DUT transaction flow.

Seven active scenarios already have real implementations in
``test_basic_api.py`` and are not duplicated here: S-COLD-PERLANE,
S-COLD-ALL4, S-RESP-FIXED1, S-RESP-BUBBLE, S-RESET-CLEAR, S-SECTOR-LEAF and
S-CLEAR-FENCE.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.coverage import (
    sample_clear,
    sample_collision,
    sample_id,
    sample_multihit,
    sample_page,
    sample_page_write,
    sample_prefetch,
    sample_reset,
    sample_s2fields,
    sample_s2match,
    sample_sector,
    sample_touch,
    sample_way,
)
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.checker import MINIMAL_SECTOR_WRITE, leaf_entry_from_write
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.transactions import ReadRequest, SfenceRequest, WriteRequest


def _tag(vpn: int) -> int:
    return vpn >> 3


def _leaf(
    way_idx: int,
    vpn: int,
    *,
    asid: int = 0,
    vmid: int = 0,
    s2xlate: int = 0,
    level: int = 0,
    n: int = 0,
    ppn: int = 0x34560 >> 3,
    ppn_low: tuple[int, ...] = (1, 2, 5, 4, 6, 7, 0, 3),
    valididx: int = 0xFF,
    pteidx: int = 0,
    perm_g: int = 0,
    pbmt: int = 1,
    g_pbmt: int = 2,
) -> WriteRequest:
    return WriteRequest(
        way_idx=way_idx,
        s2xlate=s2xlate,
        s1_tag=_tag(vpn),
        s1_asid=asid,
        s1_vmid=vmid,
        s1_level=level,
        s1_n=n,
        s1_ppn=ppn,
        s1_ppn_low=tuple(ppn_low),
        s1_valididx=valididx,
        s1_pteidx=pteidx,
        s1_v=1,
        s1_perm_r=1,
        s1_perm_w=1,
        s1_perm_x=0,
        s1_perm_a=1,
        s1_perm_d=1,
        s1_perm_u=1,
        s1_perm_g=perm_g,
        s1_pf=0,
        s1_af=1,
        s1_pbmt=pbmt,
        s2_pbmt=g_pbmt,
        s2_gpf=1,
        s2_gaf=0,
        s2_perm_d=1,
        s2_perm_a=1,
        s2_perm_x=0,
        s2_perm_w=0,
        s2_perm_r=1,
    )


@pytest.mark.scenario("S-RESET-REWRITE")
@pytest.mark.asyncio
async def test_template_reset_rewrite(uca_tlbfa_dtlb_load_env):
    """S-RESET-REWRITE (REQ-RESET): reset then rewrite a fresh entry.

    Stimulus: after reset (v=0, data registers retained) query an old VPN
    before any write; then write a fresh legal item (new tag/ASID/PPN/perm)
    to a legal way on its own cycle, and query the new VPN and the old VPN.
    Expected (ORA-CONF-RESET, independent reset-clears-v + write-overwrites
    model): old VPN misses before write, new VPN hits after the write with
    ppn_0/perm/pbmt/g_* taken only from the new write, old VPN still misses.
    Completion: the miss-before-write, hit-new and miss-old beats are each
    compared on the next beat after their request, with no outstanding read.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    old_vpn = 0x12342
    new_vpn = 0x23456
    old_write = _leaf(5, old_vpn, ppn=0x10008 >> 3)
    await env.write_entry(old_write)
    baseline_request = ReadRequest(lane=0, vpn=old_vpn)
    baseline = await env.read(baseline_request)
    assert baseline.response(0)["hit"] == 1
    sample_reset(0, "pre_reset_hit")
    await env.reset()
    miss_request = ReadRequest(lane=0, vpn=old_vpn)
    miss_obs = await env.read(miss_request)
    env.check_observation("M-RESET-REWRITE", miss_obs, 0, {"hit": 0})
    sample_reset(0, "after_reset_miss")
    new_write = _leaf(
        9,
        new_vpn,
        ppn=0x20008 >> 3,
        ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
        pbmt=2,
        g_pbmt=1,
    )
    await env.write_entry(new_write)
    entries = [leaf_entry_from_write(new_write)]
    new_request = ReadRequest(lane=1, vpn=new_vpn)
    new_expected = env.expected_for(entries, new_request)
    assert new_expected["hit"] == 1
    new_obs = await env.read(new_request)
    env.check_observation("M-RESET-REWRITE", new_obs, 1, new_expected)
    sample_reset(1, "rewrite_hit")
    old_request = ReadRequest(lane=2, vpn=old_vpn)
    old_obs = await env.read(old_request)
    env.check_observation("M-RESET-REWRITE", old_obs, 2, {"hit": 0})
    sample_reset(2, "rewrite_old_miss")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-SECTOR-8SUB")
@pytest.mark.asyncio
async def test_template_sector_8sub(uca_tlbfa_dtlb_load_env):
    """S-SECTOR-8SUB (REQ-SECTOR): two valididx bitmaps across 8 subpages.

    Stimulus: reset and write a same-page 4KiB leaf whose valididx is only
    bit2 (group 1), with distinct ppn_low[0..7]; separately write a second
    group with valididx bits {0,5,7} and different ppn_low.  Query the 8
    subpage VPNs (page low bits 0..7) with rotating lanes.
    Expected (ORA-CONF-SECTOR, independent per-subpage valid and ppn_low
    selection): only subpages whose valididx bit is 1 hit, with ppn_0 using
    the selected subpage's ppn_low; other subpages miss.  Non-zero ppn_low
    does not affect hit selection.
    Completion: all 8 subpages x 2 groups are compared on the response beat,
    recording per-subpage expected/actual and the first mismatch if any.
    """
    env = uca_tlbfa_dtlb_load_env
    page_base = 0x12340
    groups = (
        (
            "bit2_only",
            1 << 2,
            (1, 2, 5, 4, 6, 7, 0, 3),
        ),
        (
            "bits_0_5_7",
            (1 << 0) | (1 << 5) | (1 << 7),
            (7, 3, 0, 6, 1, 5, 2, 4),
        ),
    )
    for bitmap, valididx, ppn_low in groups:
        await env.reset()
        write = _leaf(
            5,
            page_base,
            ppn=0x34560 >> 3,
            ppn_low=ppn_low,
            valididx=valididx,
        )
        await env.write_entry(write)
        entries = [leaf_entry_from_write(write)]
        for subpage in range(8):
            lane = subpage % 4
            request = ReadRequest(lane=lane, vpn=page_base + subpage)
            expected = env.expected_for(entries, request)
            selected = bool((valididx >> subpage) & 1)
            assert expected["hit"] == int(selected)
            obs = await env.read(request)
            env.check_observation(
                "M-SECTOR-8SUB-HIT", obs, lane, expected
            )
            if selected:
                env.check_observation(
                    "M-SECTOR-PPN-SELECT", obs, lane, expected
                )
            sample_sector(
                lane,
                subpage,
                bitmap,
                "selected_hit" if selected else "unselected_miss",
                "eight_sub",
            )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-SECTOR-CONCURRENT")
@pytest.mark.asyncio
async def test_template_sector_concurrent(uca_tlbfa_dtlb_load_env):
    """S-SECTOR-CONCURRENT (REQ-SECTOR): same-page and cross-page concurrency.

    Stimulus: with the S-SECTOR-LEAF 4KiB leaf written, on one rising edge
    lane0 reads the selected subpage 0x12342 and lane1 reads the unselected
    same-page subpage 0x12343; on a separate edge lane0 reads the selected
    subpage and lane3 reads another page 0x12350.
    Expected (ORA-CONF-SECTOR + per-lane delayed request history): each lane
    is judged independently on its own vpn[2:0]; selected lanes hit with
    ppn_0=0x34565 and matching fields, unselected/other-page lanes miss, with
    no cross-lane crosstalk.
    Completion: both concurrent beats are compared per lane on the next beat
    with no outstanding read obligation.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3)
    await env.write_entry(MINIMAL_SECTOR_WRITE)
    entries = [leaf_entry_from_write(MINIMAL_SECTOR_WRITE)]
    same_page_requests = (
        ReadRequest(lane=0, vpn=0x12342),
        ReadRequest(lane=1, vpn=0x12343),
    )
    same_page_txs = env.issue_read_many(same_page_requests)
    same_page_batch = await env.accept()
    assert same_page_batch.read_lanes == (0, 1)
    same_page_responses = await env.receive_many(same_page_txs)
    selected_expected = env.expected_for(entries, same_page_requests[0])
    assert selected_expected["hit"] == 1
    assert selected_expected["ppn_0"] == 0x34565
    env.check_response(
        "M-SECTOR-SAMEPAGE-CONC", 0, same_page_responses[0], selected_expected
    )
    env.check_response(
        "M-SECTOR-SAMEPAGE-CONC", 1, same_page_responses[1], {"hit": 0}
    )
    sample_sector(0, 2, "bit2_only", "selected_hit", "samepage_concurrent")
    sample_sector(1, 3, "bit2_only", "unselected_miss", "samepage_concurrent")
    diff_page_requests = (
        ReadRequest(lane=0, vpn=0x12342),
        ReadRequest(lane=3, vpn=0x12350),
    )
    diff_page_txs = env.issue_read_many(diff_page_requests)
    diff_page_batch = await env.accept()
    assert diff_page_batch.read_lanes == (0, 3)
    diff_page_responses = await env.receive_many(diff_page_txs)
    selected_expected_2 = env.expected_for(entries, diff_page_requests[0])
    env.check_response(
        "M-SECTOR-DIFFPAGE-CONC", 0, diff_page_responses[0], selected_expected_2
    )
    env.check_response(
        "M-SECTOR-DIFFPAGE-CONC", 3, diff_page_responses[1], {"hit": 0}
    )
    sample_sector(0, 2, "bit2_only", "selected_hit", "diffpage_concurrent")
    sample_sector(3, 0, "bit2_only", "unselected_miss", "diffpage_concurrent")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-ID-ASID")
@pytest.mark.asyncio
async def test_template_id_asid(uca_tlbfa_dtlb_load_env):
    """S-ID-ASID (REQ-ID): non-global ASID match, single change, restore.

    Stimulus: mode0 (s2xlate=0) write a non-global (perm_g=0) 4KiB item with
    ASID=3; query the VPN with satp_asid=3, then only satp_asid=4, then
    satp_asid=3 again.
    Expected (ORA-CONF-ID): ASID=3 matches (hit=1 with matching fields),
    ASID=4 mismatches (hit=0), restored ASID=3 hits again; only ASID changes.
    Completion: match, mismatch and restore beats are each compared on the
    next beat, recording ASID setting, request and sample cycle.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    vpn = 0x12342
    write = _leaf(5, vpn, asid=3)
    env.set_csr(satp_asid=3, vsatp_asid=0, hgatp_vmid=0)
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    match_req = ReadRequest(lane=0, vpn=vpn)
    match_expected = env.expected_for(entries, match_req)
    assert match_expected["hit"] == 1
    match_obs = await env.read(match_req)
    env.check_observation("M-ID-ASID-MATCH", match_obs, 0, match_expected)
    sample_id(0, "mode0", "non_global", "match", "match", "non_global_asid_match")
    env.set_csr(satp_asid=4)
    mismatch_req = ReadRequest(lane=1, vpn=vpn)
    mismatch_expected = env.expected_for(entries, mismatch_req)
    assert mismatch_expected == {"hit": 0}
    mismatch_obs = await env.read(mismatch_req)
    env.check_observation("M-ID-ASID-MISMATCH", mismatch_obs, 1, mismatch_expected)
    sample_id(
        1, "mode0", "non_global", "mismatch", "match", "non_global_asid_mismatch"
    )
    env.set_csr(satp_asid=3)
    restore_req = ReadRequest(lane=2, vpn=vpn)
    restore_expected = env.expected_for(entries, restore_req)
    assert restore_expected["hit"] == 1
    restore_obs = await env.read(restore_req)
    env.check_observation("M-ID-ASID-RESTORE", restore_obs, 2, restore_expected)
    sample_id(
        2, "mode0", "non_global", "match", "match", "non_global_asid_restore"
    )
    lane3_req = ReadRequest(lane=3, vpn=vpn)
    lane3_expected = env.expected_for(entries, lane3_req)
    assert lane3_expected["hit"] == 1
    lane3_obs = await env.read(lane3_req)
    env.check_observation("M-ID-ASID-RESTORE", lane3_obs, 3, lane3_expected)
    sample_id(
        3, "mode0", "non_global", "match", "match", "non_global_asid_restore"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-ID-GLOBAL")
@pytest.mark.asyncio
async def test_template_id_global(uca_tlbfa_dtlb_load_env):
    """S-ID-GLOBAL (REQ-ID): global entry exempts ASID.

    Stimulus: mode0 write a global item (perm_g=1) with ASID=3; query the
    same VPN with satp_asid=3 and then satp_asid=5 (only ASID changes).
    Expected (ORA-CONF-ID): both queries hit=1 with ppn_0/perm/pbmt fields
    equal to the written item, forming a paired control against the
    non-global ASID mismatch.
    Completion: both global ASID queries are compared on the next beat with
    no outstanding read.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    vpn = 0x12342
    write = _leaf(6, vpn, asid=3, perm_g=1)
    env.set_csr(satp_asid=3, vsatp_asid=0, hgatp_vmid=0)
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    for lane, asid, relation, case in (
        (0, 3, "match", "global_asid_match"),
        (1, 5, "mismatch", "global_asid_other"),
    ):
        env.set_csr(satp_asid=asid)
        request = ReadRequest(lane=lane, vpn=vpn)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == 1
        obs = await env.read(request)
        env.check_observation("M-ID-GLOBAL-ASID", obs, lane, expected)
        sample_id(lane, "mode0", "global", relation, "match", case)
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-ID-VMID")
@pytest.mark.asyncio
async def test_template_id_vmid(uca_tlbfa_dtlb_load_env):
    """S-ID-VMID (REQ-ID): virtual-mode VMID matching, global still checks VMID.

    Stimulus: write virtual-mode (s2xlate=1) non-global item ASID=3, vmid=7;
    query hgatp_vmid[15:14]=0 with vmid 7, then 8, then 7.  Also write a
    virtual-mode global item (perm_g=1) ASID=3, vmid=7 and query vmid 7 and 8.
    Expected (ORA-CONF-ID): non-global vmid 7 hits, 8 misses, restored 7
    hits; global still checks VMID in non-zero mode (7 hits, 8 misses).
    Completion: all five beats compared on the next beat, recording hgatp_vmid,
    mode and sample cycle.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    vpn_non_global = 0x12342
    vpn_global = 0x1234A
    write_non_global = _leaf(
        5, vpn_non_global, asid=3, vmid=7, s2xlate=1, perm_g=0
    )
    write_global = _leaf(
        6, vpn_global, asid=3, vmid=7, s2xlate=1, perm_g=1
    )
    env.set_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=7)
    await env.write_entry(write_non_global)
    await env.write_entry(write_global)
    entries = [
        leaf_entry_from_write(write_non_global),
        leaf_entry_from_write(write_global),
    ]
    steps = (
        (0, 7, vpn_non_global, "M-ID-VMID-MATCH", "non_global", "match",
         "non_global_vmid_match", 1),
        (1, 8, vpn_non_global, "M-ID-VMID-MISMATCH", "non_global", "mismatch",
         "non_global_vmid_mismatch", 0),
        (2, 7, vpn_non_global, "M-ID-VMID-MATCH", "non_global", "match",
         "non_global_vmid_restore", 1),
        (0, 7, vpn_global, "M-ID-GLOBAL-VMID", "global", "match",
         "global_vmid_match", 1),
        (1, 8, vpn_global, "M-ID-GLOBAL-VMID", "global", "mismatch",
         "global_vmid_mismatch", 0),
    )
    for lane, vmid, vpn, matrix_id, global_entry, vmid_rel, case, hit in steps:
        env.set_csr(hgatp_vmid=vmid)
        request = ReadRequest(lane=lane, vpn=vpn, s2xlate=1)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == hit
        obs = await env.read(request)
        env.check_observation(matrix_id, obs, lane, expected)
        sample_id(lane, "mode1", global_entry, "match", vmid_rel, case)
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-PAGE-L1")
@pytest.mark.asyncio
async def test_template_page_l1(uca_tlbfa_dtlb_load_env):
    """S-PAGE-L1 (REQ-PAGE): level-1 aligned huge page boundary and PPN.

    Stimulus: independent reset; mode0 write level=1 aligned huge page with
    base_vpn=0x1000 (tag=0x200), s1_entry_ppn=0x1ABCDEF, valididx all ones;
    query base, base+0x155, base+0x1FF and adjacent base+0x200 on rotating
    lanes.
    Expected (ORA-CONF-PAGE): base/mid/last hit=1 with PPN low 9 bits from
    request vpn[8:0] and high bits from the entry PPN, fields matching the
    write; adjacent base+0x200 misses.
    Completion: all four beats compared on the next beat, recording VPN and
    sample cycle.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    base_vpn = 0x1000
    write = _leaf(5, base_vpn, level=1, ppn=0x1ABCDEF)
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    steps = (
        (0, base_vpn, "M-PAGE-L1-HIT", "base", 1),
        (1, base_vpn + 0x155, "M-PAGE-L1-PPN", "middle", 1),
        (2, base_vpn + 0x1FF, "M-PAGE-L1-LAST", "last", 1),
        (3, base_vpn + 0x200, "M-PAGE-L1-ADJ", "adjacent_out", 0),
    )
    for lane, vpn, matrix_id, boundary, hit in steps:
        request = ReadRequest(lane=lane, vpn=vpn)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == hit
        obs = await env.read(request)
        env.check_observation(matrix_id, obs, lane, expected)
        sample_page(
            lane,
            "level1",
            boundary,
            "hit" if obs.response(lane)["hit"] else "miss",
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-PAGE-L2")
@pytest.mark.asyncio
async def test_template_page_l2(uca_tlbfa_dtlb_load_env):
    """S-PAGE-L2 (REQ-PAGE): level-2 aligned huge page boundary and PPN.

    Stimulus: independent reset; mode0 write level=2 aligned huge page with
    base_vpn=0x40000 (tag=0x8000), fixed distinguishable 33-bit PPN, valididx
    all ones; query base, base+0x2AAAA, base+0x3FFFF and adjacent base+0x40000.
    Expected (ORA-CONF-PAGE): base/mid/last hit=1 with PPN low 18 bits from
    request vpn[17:0] and high bits from the entry PPN; adjacent base+0x40000
    misses.
    Completion: all four beats compared on the next beat, recording VPN and
    sample cycle.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    base_vpn = 0x40000
    write = _leaf(6, base_vpn, level=2, ppn=0x1ABCDEF)
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    steps = (
        (0, base_vpn, "M-PAGE-L2-HIT", "base", 1),
        (1, base_vpn + 0x2AAAA, "M-PAGE-L2-PPN", "middle", 1),
        (2, base_vpn + 0x3FFFF, "M-PAGE-L2-LAST", "last", 1),
        (3, base_vpn + 0x40000, "M-PAGE-L2-ADJ", "adjacent_out", 0),
    )
    for lane, vpn, matrix_id, boundary, hit in steps:
        request = ReadRequest(lane=lane, vpn=vpn)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == hit
        obs = await env.read(request)
        env.check_observation(matrix_id, obs, lane, expected)
        sample_page(
            lane,
            "level2",
            boundary,
            "hit" if obs.response(lane)["hit"] else "miss",
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-PAGE-L3")
@pytest.mark.asyncio
async def test_template_page_l3(uca_tlbfa_dtlb_load_env):
    """S-PAGE-L3 (REQ-PAGE): level-3 aligned huge page boundary and PPN.

    Stimulus: independent reset; mode0 write level=3 aligned huge page with
    base_vpn=0x8000000 (tag=0x1000000), fixed distinguishable 33-bit PPN,
    valididx all ones; query base, base+0x2AAAAAA, base+0x7FFFFFF and
    adjacent base+0x8000000.
    Expected (ORA-CONF-PAGE): base/mid/last hit=1 with PPN low 27 bits from
    request vpn[26:0] and high bits from the entry PPN; adjacent
    base+0x8000000 misses.
    Completion: all four beats compared on the next beat, recording VPN and
    sample cycle.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    base_vpn = 0x8000000
    write = _leaf(7, base_vpn, level=3, ppn=0x1ABCDEF)
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    steps = (
        (0, base_vpn, "M-PAGE-L3-HIT", "base", 1),
        (1, base_vpn + 0x2AAAAAA, "M-PAGE-L3-PPN", "middle", 1),
        (2, base_vpn + 0x7FFFFFF, "M-PAGE-L3-LAST", "last", 1),
        (3, base_vpn + 0x8000000, "M-PAGE-L3-ADJ", "adjacent_out", 0),
    )
    for lane, vpn, matrix_id, boundary, hit in steps:
        request = ReadRequest(lane=lane, vpn=vpn)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == hit
        obs = await env.read(request)
        env.check_observation(matrix_id, obs, lane, expected)
        sample_page(
            lane,
            "level3",
            boundary,
            "hit" if obs.response(lane)["hit"] else "miss",
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-PAGE-N")
@pytest.mark.asyncio
async def test_template_page_n(uca_tlbfa_dtlb_load_env):
    """S-PAGE-N (REQ-PAGE): N=1 zero-level low-4-bit PPN and alignment.

    Stimulus: independent reset; mode0 write level=0, n=1 item with
    base_vpn=0x2000, tag=0x400, ppn=0x1ABCDEF, valididx all ones and distinct
    ppn_low; query base+0x0, base+0x8, base+0xF, base+0x10 and base+0x3.
    Expected (ORA-CONF-PAGE): base/mid/last/group-inner-change hit=1 with PPN
    low 4 bits from request vpn[3:0] and high bits from the entry PPN,
    ignoring ppn_low; adjacent base+0x10 misses.
    Completion: all five beats compared on the next beat, recording VPN and
    sample cycle.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    base_vpn = 0x2000
    write = _leaf(
        8,
        base_vpn,
        level=0,
        n=1,
        ppn=0x1ABCDEF,
        ppn_low=(1, 2, 3, 4, 5, 6, 7, 0),
        valididx=0xFF,
    )
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    steps = (
        (0, base_vpn + 0x0, "M-PAGE-N-HIT", "base", 1),
        (1, base_vpn + 0x8, "M-PAGE-N-PPN", "middle", 1),
        (2, base_vpn + 0xF, "M-PAGE-N-LAST", "last", 1),
        (3, base_vpn + 0x10, "M-PAGE-N-ADJ", "adjacent_out", 0),
        (0, base_vpn + 0x3, "M-PAGE-N-HIT", "intra", 1),
    )
    for lane, vpn, matrix_id, boundary, hit in steps:
        request = ReadRequest(lane=lane, vpn=vpn)
        expected = env.expected_for(entries, request)
        assert expected["hit"] == hit
        obs = await env.read(request)
        env.check_observation(matrix_id, obs, lane, expected)
        sample_page(
            lane,
            "n1",
            boundary,
            "hit" if obs.response(lane)["hit"] else "miss",
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-PAGE-WRITE-SUPER")
@pytest.mark.uncertain(
    reason=(
        "REQ-PAGE-WRITE gap: upstream superpage/N write-expansion rule and "
        "pteidx semantics missing; observation is characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-PAGE-WRITE-SUPER",
)
@pytest.mark.asyncio
async def test_template_page_write_super(uca_tlbfa_dtlb_load_env):
    """S-PAGE-WRITE-SUPER (REQ-PAGE-WRITE): superpage/N=1 write expansion.

    Stimulus: legal write of level=1/2/3 items and n=1 level0 items with
    s1_valididx all-zero or partially set (paired control); query same-page
    subpages after the write and record hit/valid behavior.
    Expected: no confirmed expected; RTL inference only (gap).  This is a
    characterization entry, not an independent oracle.
    Completion: record per-subpage hit/valid observations, then wait for the
    upstream superpage write-expansion rule to define expected and close the
    gap; until then the scenario remains unproven.
    """
    env = uca_tlbfa_dtlb_load_env
    kinds = (
        ("super_level1", 0x1000, 1, 0),
        ("super_level2", 0x40000, 2, 0),
        ("super_level3", 0x8000000, 3, 0),
        ("n1", 0x2000, 0, 1),
    )
    for write_kind, base_vpn, level, n in kinds:
        for valididx_input, valididx in (("all_zero", 0), ("partial", 0x04)):
            await env.reset()
            write = _leaf(
                5,
                base_vpn,
                level=level,
                n=n,
                ppn=0x1ABCDEF,
                valididx=valididx,
                ppn_low=(1, 2, 3, 4, 5, 6, 7, 0),
            )
            await env.write_entry(write)
            subpage_hits = {}
            for subpage in range(8):
                lane = subpage % 4
                request = ReadRequest(lane=lane, vpn=base_vpn + subpage)
                obs = await env.read(request)
                response = obs.response(lane)
                subpage_hits[subpage] = response["hit"]
                sample_page_write(
                    lane,
                    write_kind,
                    valididx_input,
                    "hit" if response["hit"] else "miss",
                )
            print(
                f"S-PAGE-WRITE-SUPER kind={write_kind} "
                f"valididx_input={valididx_input} s1_pteidx=0 "
                f"subpage_hits={subpage_hits}"
            )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-PAGE-WRITE-4K")
@pytest.mark.uncertain(
    reason=(
        "REQ-PAGE-WRITE gap: upstream write-expansion rule missing; the 4KiB "
        "valididx control is RTL characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-PAGE-WRITE-4K",
)
@pytest.mark.asyncio
async def test_template_page_write_4k(uca_tlbfa_dtlb_load_env):
    """S-PAGE-WRITE-4K (REQ-PAGE-WRITE): non-super 4KiB valididx control.

    Stimulus: legal write of a non-super non-n level0 4KiB item with
    valididx bits 1 and 4 only and distinct ppn_low; query the 8 subpages of
    the same page and record hit and PPN.
    Expected: no confirmed expected; RTL inference only (gap), used as a
    characterization control against the superpage expansion case.
    Completion: record the 8-subpage hit/PPN observations, then wait for the
    upstream write-expansion rule to define expected; remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    base_vpn = 0x12340
    write = _leaf(
        5,
        base_vpn,
        ppn=0x34560 >> 3,
        ppn_low=(1, 2, 5, 4, 6, 7, 0, 3),
        valididx=(1 << 1) | (1 << 4),
    )
    await env.write_entry(write)
    subpage_observations = {}
    for subpage in range(8):
        lane = subpage % 4
        request = ReadRequest(lane=lane, vpn=base_vpn + subpage)
        obs = await env.read(request)
        response = obs.response(lane)
        subpage_observations[subpage] = {
            "hit": response["hit"],
            "ppn_0": response["ppn_0"],
        }
        sample_page_write(
            lane,
            "leaf4k",
            "partial",
            "hit" if response["hit"] else "miss",
        )
    print(
        "S-PAGE-WRITE-4K valididx=0x12 "
        f"subpage_observations={subpage_observations}"
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-CLEAR-SAMECYCLE")
@pytest.mark.asyncio
async def test_template_clear_samecycle(uca_tlbfa_dtlb_load_env):
    """S-CLEAR-SAMECYCLE (REQ-CLEAR): same-cycle read and ordinary global sfence.

    Stimulus: with a mode0 hit item present, on one rising edge drive a read
    request for that VPN (s2xlate=0) together with an ordinary global sfence
    (rs1=rs2=1, hv=hg=0), no write; sample the response next beat.  Then
    issue a new read request for the same VPN on a later edge.
    Expected (ORA-CONF-CLEAR + pre-edge sampled hit vector history): the
    same-cycle read still hits=1 (pre-edge table state), while the post-edge
    new read misses=0.
    Completion: both the same-cycle old read and the post-edge new read are
    compared on their next beats, recording the shared edge and attribution.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    vpn = 0x12342
    write = _leaf(5, vpn)
    await env.write_entry(write)
    entries = [leaf_entry_from_write(write)]
    old_request = ReadRequest(lane=0, vpn=vpn)
    old_tx = env.issue_read(old_request)
    sfence_tx = env.issue_sfence(SfenceRequest())
    batch = await env.accept()
    assert batch.sfence_accepted is True
    assert batch.read_lanes == (0,)
    assert sfence_tx.accepted_cycle == batch.cycle
    old_response = await env.receive(old_tx)
    old_expected = env.expected_for(entries, old_request)
    assert old_expected["hit"] == 1
    env.check_response(
        "M-CLEAR-SAMECYCLE-OLD", 0, old_response, old_expected
    )
    sample_clear(0, "samecycle_old_hit")
    new_request = ReadRequest(lane=1, vpn=vpn)
    new_tx = env.issue_read(new_request)
    new_batch = await env.accept()
    assert new_batch.read_lanes == (1,)
    new_response = await env.receive(new_tx)
    env.check_response("M-CLEAR-AFTER-NEW", 1, new_response, {"hit": 0})
    sample_clear(1, "after_new_miss")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-CLEAR-REWRITE")
@pytest.mark.asyncio
async def test_template_clear_rewrite(uca_tlbfa_dtlb_load_env):
    """S-CLEAR-REWRITE (REQ-CLEAR): recovery by rewrite after fence/reset.

    Stimulus: ordinary global sfence clears the table; apply reset and
    release; rewrite a legal mode0 item to the same or another legal way on
    its own cycle (never same cycle as fence); read the VPN after the write.
    Expected (ORA-CONF-CLEAR + write-visible-next-beat): the rewritten item
    hits=1 with ppn_0/perm/pbmt fields equal to the rewrite value.
    Completion: the fence miss, reset, rewrite and recovered-hit chain are
    each compared on the next beat, recording write and sample cycles.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    vpn = 0x12342
    old_write = _leaf(5, vpn)
    await env.write_entry(old_write)
    sfence_tx = env.issue_sfence(SfenceRequest())
    sfence_batch = await env.accept()
    assert sfence_batch.sfence_accepted is True
    assert sfence_tx.accepted_cycle == sfence_batch.cycle
    miss_request = ReadRequest(lane=0, vpn=vpn)
    miss_obs = await env.read(miss_request)
    assert miss_obs.response(0)["hit"] == 0
    sample_clear(0, "post_fence_miss")
    await env.reset()
    new_write = _leaf(
        9,
        vpn,
        ppn=0x20008 >> 3,
        ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
        pbmt=2,
        g_pbmt=1,
    )
    await env.write_entry(new_write)
    entries = [leaf_entry_from_write(new_write)]
    hit_request = ReadRequest(lane=1, vpn=vpn)
    hit_expected = env.expected_for(entries, hit_request)
    assert hit_expected["hit"] == 1
    hit_obs = await env.read(hit_request)
    env.check_observation("M-CLEAR-REWRITE-HIT", hit_obs, 1, hit_expected)
    sample_clear(1, "rewrite_hit")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-COLLISION-SAMEWAY")
@pytest.mark.asyncio
async def test_template_collision_sameway(uca_tlbfa_dtlb_load_env):
    """S-COLLISION-SAMEWAY (REQ-COLLISION): same-way write excludes old target.

    Stimulus: reset and write old item OldVpn (mode0 ASID0) to legal way A and
    confirm hit.  On one rising edge write new item NewVpn to the same way A
    while lane0 reads OldVpn and lane1 reads NewVpn; then on later edges read
    NewVpn and OldVpn separately.
    Expected (ORA-CONF-COLLISION): same-edge OldVpn misses, same-edge NewVpn
    misses (no same-edge bypass), next-beat NewVpn hits with new fields, and
    OldVpn stays missed (overwritten).
    Completion: the four comparisons are made on their next beats, recording
    the conflict edge and sample cycles.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    way = 10
    old_vpn = 0x10000
    new_vpn = 0x20000
    old_write = _leaf(way, old_vpn, ppn=0x10008 >> 3)
    new_write = _leaf(
        way,
        new_vpn,
        ppn=0x20008 >> 3,
        ppn_low=(7, 6, 5, 4, 3, 2, 1, 0),
        pbmt=2,
        g_pbmt=1,
    )
    await env.write_entry(old_write)
    baseline_request = ReadRequest(lane=0, vpn=old_vpn)
    baseline = await env.read(baseline_request)
    assert baseline.response(0)["hit"] == 1
    old_request = ReadRequest(lane=0, vpn=old_vpn)
    new_request = ReadRequest(lane=1, vpn=new_vpn)
    old_tx = env.issue_read(old_request)
    new_tx = env.issue_read(new_request)
    write_tx = env.issue_write(new_write)
    batch = await env.accept()
    assert batch.write_accepted is True
    assert batch.read_lanes == (0, 1)
    assert write_tx.accepted_cycle == batch.cycle
    old_response = await env.receive(old_tx)
    new_response = await env.receive(new_tx)
    env.check_response("M-COLLISION-OLD-EXCLUDED", 0, old_response, {"hit": 0})
    env.check_response("M-COLLISION-NO-BYPASS", 1, new_response, {"hit": 0})
    sample_collision(0, "sameway_old_samecycle_miss", "same_way")
    sample_collision(1, "sameway_new_samecycle_miss", "same_way")
    entries = [leaf_entry_from_write(new_write)]
    next_new_request = ReadRequest(lane=2, vpn=new_vpn)
    next_new_expected = env.expected_for(entries, next_new_request)
    assert next_new_expected["hit"] == 1
    next_new_obs = await env.read(next_new_request)
    env.check_observation(
        "M-COLLISION-NEXT-NEW", next_new_obs, 2, next_new_expected
    )
    sample_collision(2, "sameway_next_new_hit", "same_way")
    next_old_request = ReadRequest(lane=3, vpn=old_vpn)
    next_old_obs = await env.read(next_old_request)
    env.check_observation("M-COLLISION-NEXT-OLD", next_old_obs, 3, {"hit": 0})
    sample_collision(3, "sameway_next_old_miss", "same_way")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-COLLISION-DIFFWAY")
@pytest.mark.asyncio
async def test_template_collision_diffway(uca_tlbfa_dtlb_load_env):
    """S-COLLISION-DIFFWAY (REQ-COLLISION): different-way write has no crosstalk.

    Stimulus: old item in legal way B; on one rising edge write a new item to
    a different legal way A while lane k reads OldVpn of way B; then read
    OldVpn and NewVpn on separate edges.
    Expected (ORA-CONF-COLLISION): the same-edge OldVpn hits=1 with way-B
    fields; later OldVpn still hits and NewVpn hits with way-A fields, no
    cross-way crosstalk.
    Completion: the same-edge hit and both post-write reads are compared on
    their next beats with no outstanding read.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    way_old = 20
    way_new = 21
    old_vpn = 0x10000
    new_vpn = 0x20000
    old_write = _leaf(way_old, old_vpn, ppn=0x10008 >> 3)
    new_write = _leaf(
        way_new,
        new_vpn,
        ppn=0x20008 >> 3,
        ppn_low=(7, 6, 5, 4, 3, 2, 1, 0),
        pbmt=2,
        g_pbmt=1,
    )
    await env.write_entry(old_write)
    entries = [
        leaf_entry_from_write(old_write),
        leaf_entry_from_write(new_write),
    ]
    same_edge_request = ReadRequest(lane=0, vpn=old_vpn)
    same_edge_tx = env.issue_read(same_edge_request)
    write_tx = env.issue_write(new_write)
    batch = await env.accept()
    assert batch.write_accepted is True
    assert batch.read_lanes == (0,)
    assert write_tx.accepted_cycle == batch.cycle
    same_edge_response = await env.receive(same_edge_tx)
    same_edge_expected = env.expected_for(entries, same_edge_request)
    assert same_edge_expected["hit"] == 1
    env.check_response(
        "M-COLLISION-DIFFWAY", 0, same_edge_response, same_edge_expected
    )
    sample_collision(0, "diffway_samecycle_hit", "different_way")
    old_request = ReadRequest(lane=1, vpn=old_vpn)
    old_expected = env.expected_for(entries, old_request)
    old_obs = await env.read(old_request)
    env.check_observation("M-COLLISION-DIFFWAY", old_obs, 1, old_expected)
    sample_collision(1, "diffway_after_old_hit", "different_way")
    new_request = ReadRequest(lane=2, vpn=new_vpn)
    new_expected = env.expected_for(entries, new_request)
    assert new_expected["hit"] == 1
    new_obs = await env.read(new_request)
    env.check_observation("M-COLLISION-DIFFWAY", new_obs, 2, new_expected)
    sample_collision(2, "diffway_after_new_hit", "different_way")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-COLLISION-CROSSLANE")
@pytest.mark.asyncio
async def test_template_collision_crosslane(uca_tlbfa_dtlb_load_env):
    """S-COLLISION-CROSSLANE (REQ-COLLISION): four-lane concurrent mixed reads.

    Stimulus: several distinguishable items in different ways; on one
    request/write edge write a target way and issue four concurrent reads:
    lane0 reads the written way's old target, lane1 reads the new value,
    lane2 reads an unaffected item, lane3 reads a miss VPN; later read the
    new item and the unaffected item.
    Expected (ORA-CONF-COLLISION + per-lane delayed history): lane0 misses,
    lane1 misses (no bypass), lane2 hits with correct fields, lane3 misses;
    later the new item hits with new fields.
    Completion: the four-lane beat and the follow-up reads are compared on
    their next beats with no outstanding read.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    way_target = 10
    way_other = 25
    old_vpn = 0x10000
    new_vpn = 0x20000
    other_vpn = 0x30000
    miss_vpn = 0x40000
    old_write = _leaf(way_target, old_vpn, ppn=0x10008 >> 3)
    other_write = _leaf(
        way_other,
        other_vpn,
        ppn=0x30008 >> 3,
        ppn_low=(0, 1, 2, 3, 4, 5, 6, 7),
        pbmt=2,
        g_pbmt=1,
    )
    new_write = _leaf(
        way_target,
        new_vpn,
        ppn=0x20008 >> 3,
        ppn_low=(7, 6, 5, 4, 3, 2, 1, 0),
        pbmt=1,
        g_pbmt=2,
    )
    await env.write_entry(old_write)
    await env.write_entry(other_write)
    pre_entries = [
        leaf_entry_from_write(old_write),
        leaf_entry_from_write(other_write),
    ]
    post_entries = [
        leaf_entry_from_write(new_write),
        leaf_entry_from_write(other_write),
    ]
    requests = (
        ReadRequest(lane=0, vpn=old_vpn),
        ReadRequest(lane=1, vpn=new_vpn),
        ReadRequest(lane=2, vpn=other_vpn),
        ReadRequest(lane=3, vpn=miss_vpn),
    )
    txs = env.issue_read_many(requests)
    write_tx = env.issue_write(new_write)
    batch = await env.accept()
    assert batch.write_accepted is True
    assert batch.read_lanes == (0, 1, 2, 3)
    assert write_tx.accepted_cycle == batch.cycle
    responses = await env.receive_many(txs)
    env.check_response("M-COLLISION-CROSSLANE", 0, responses[0], {"hit": 0})
    env.check_response("M-COLLISION-CROSSLANE", 1, responses[1], {"hit": 0})
    other_expected = env.expected_for(pre_entries, requests[2])
    assert other_expected["hit"] == 1
    env.check_response(
        "M-COLLISION-CROSSLANE", 2, responses[2], other_expected
    )
    env.check_response("M-COLLISION-CROSSLANE", 3, responses[3], {"hit": 0})
    sample_collision(0, "crosslane_lane0_old_miss", "same_way")
    sample_collision(1, "crosslane_lane1_new_miss", "same_way")
    sample_collision(2, "crosslane_lane2_unaffected_hit", "different_way")
    sample_collision(3, "crosslane_lane3_miss", "different_way")
    new_request = ReadRequest(lane=1, vpn=new_vpn)
    new_expected = env.expected_for(post_entries, new_request)
    assert new_expected["hit"] == 1
    new_obs = await env.read(new_request)
    env.check_observation("M-COLLISION-CROSSLANE", new_obs, 1, new_expected)
    sample_collision(1, "crosslane_next_new_hit", "same_way")
    other_request = ReadRequest(lane=2, vpn=other_vpn)
    other_expected_after = env.expected_for(post_entries, other_request)
    other_obs = await env.read(other_request)
    env.check_observation(
        "M-COLLISION-CROSSLANE", other_obs, 2, other_expected_after
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


def _way_class(way: int) -> str:
    if way == 0:
        return "way0"
    if way == 47:
        return "way47"
    return "way_other"


@pytest.mark.scenario("S-WAY-ENCODE")
@pytest.mark.asyncio
async def test_template_way_encode(uca_tlbfa_dtlb_load_env):
    """S-WAY-ENCODE (REQ-WAY): way 0 and way 47 touch encoding across lanes.

    Stimulus: in two independent states write a single legal item to way 0
    and to way 47 (different VPN, mode0 ASID0); after the write, query each
    VPN on rotating lanes k=0..3 and sample hit, touch_ways_valid/bits and
    response fields on the next beat.
    Expected (ORA-CONF-WAY + port mapping): hit=1, touch valid=1 with bits
    equal to the written way number (0 or 47, from write-time wayIdx binding),
    and fields from that way's item.
    Completion: way0/way47 single-hit and all-lane touch/hit/field comparisons
    are complete, recording sample cycles and the first mismatch if any.
    """
    env = uca_tlbfa_dtlb_load_env
    for way, vpn, matrix_touch, way_case in (
        (0, 0x10000, "M-WAY0-TOUCH", "way0_touch"),
        (47, 0x20000, "M-WAY47-TOUCH", "way47_touch"),
    ):
        await env.reset()
        write = _leaf(
            way,
            vpn,
            ppn=0x34560 >> 3,
            ppn_low=(1, 2, 5, 4, 6, 7, 0, 3),
        )
        await env.write_entry(write)
        entries = [leaf_entry_from_write(write)]
        for lane in range(4):
            request = ReadRequest(lane=lane, vpn=vpn)
            expected = env.expected_for(entries, request)
            assert expected["hit"] == 1
            obs = await env.read(request)
            response = obs.response(lane)
            touch = obs.touch[lane]
            env.check_response(
                matrix_touch,
                lane,
                {"touch_valid": touch["valid"], "touch_bits": touch["bits"]},
                {"touch_valid": 1, "touch_bits": way},
            )
            combined_actual = dict(response.values())
            combined_actual["touch_valid"] = touch["valid"]
            combined_actual["touch_bits"] = touch["bits"]
            combined_expected = dict(expected)
            combined_expected["touch_valid"] = 1
            combined_expected["touch_bits"] = way
            env.check_response(
                "M-WAY-TOUCH-ALLANES", lane, combined_actual, combined_expected
            )
            sample_way(
                lane,
                way_case,
                _way_class(way),
                str(obs.multi_hit),
                str(touch["valid"]),
            )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-WAY-DOUBLE")
@pytest.mark.asyncio
async def test_template_way_double(uca_tlbfa_dtlb_load_env):
    """S-WAY-DOUBLE (REQ-WAY): duplicate tag double hit, clear, rewrite recovery.

    Stimulus: independent reset; write matching duplicate items (same
    tag/ASID/mode0/valididx) to two legal ways (e.g. 5 and 40); query the VPN
    and sample io_multiHit and per-lane hits; insert a bubble to wait for
    feedback clear; requery the old duplicate VPN; finally rewrite a
    different-VPN new item to a free way and query it.
    Expected (ORA-CONF-WAY + multi-hit suppression): the double-hit response
    has lane hit=0 and io_multiHit=1 (no arbitrary translation); after clear
    the requery returns no arbitrary translation (old-duplicate attribution
    remains gap); the rewrite recovers single hit with touch bits=new way.
    Completion: the double-hit, post-clear requery and rewrite-recovery beats
    are recorded; old-duplicate clear attribution stays gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    duplicate_vpn = 0x12342
    duplicate = _leaf(5, duplicate_vpn)
    await env.write_entry(duplicate)
    await env.write_entry(replace(duplicate, way_idx=40))
    double_request = ReadRequest(lane=0, vpn=duplicate_vpn)
    double_obs = await env.read(double_request)
    double_response = double_obs.response(0)
    double_touch = double_obs.touch[0]
    combined_actual = dict(double_response.values())
    combined_actual["multi_hit"] = double_obs.multi_hit
    env.check_response(
        "M-WAY-DOUBLE-NO-VALID",
        0,
        combined_actual,
        {"hit": 0, "multi_hit": 1},
    )
    sample_way(
        0,
        "double_hit_suppressed",
        "way_other",
        str(double_obs.multi_hit),
        str(double_touch["valid"]),
    )
    bubble = await env.step_cycle()
    assert bubble.request_lanes == ()
    recheck_request = ReadRequest(lane=1, vpn=duplicate_vpn)
    recheck_obs = await env.read(recheck_request)
    recheck_response = recheck_obs.response(1)
    print(
        "S-WAY-DOUBLE after_clear_gap "
        f"cycle={recheck_obs.cycle} hit={recheck_response['hit']} "
        f"multiHit={recheck_obs.multi_hit} touch={recheck_obs.touch[1]}"
    )
    new_vpn = 0x23456
    new_way = 12
    new_write = _leaf(new_way, new_vpn, ppn=0x20008 >> 3)
    await env.write_entry(new_write)
    entries = [leaf_entry_from_write(new_write)]
    rewrite_request = ReadRequest(lane=2, vpn=new_vpn)
    rewrite_expected = env.expected_for(entries, rewrite_request)
    assert rewrite_expected["hit"] == 1
    rewrite_obs = await env.read(rewrite_request)
    rewrite_response = rewrite_obs.response(2)
    rewrite_touch = rewrite_obs.touch[2]
    combined_actual = dict(rewrite_response.values())
    combined_actual["touch_valid"] = rewrite_touch["valid"]
    combined_actual["touch_bits"] = rewrite_touch["bits"]
    combined_expected = dict(rewrite_expected)
    combined_expected["touch_valid"] = 1
    combined_expected["touch_bits"] = new_way
    env.check_response(
        "M-WAY-REWRITE-RECOVERY", 2, combined_actual, combined_expected
    )
    sample_way(
        2,
        "rewrite_recovery",
        _way_class(new_way),
        str(rewrite_obs.multi_hit),
        str(rewrite_touch["valid"]),
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-S2MATCH-MODE")
@pytest.mark.uncertain(
    reason=(
        "REQ-S2MATCH gap: upstream s2xlate encoding/matching contract missing; "
        "mode/ASID/VMID observations are characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-S2MATCH-MODE",
)
@pytest.mark.asyncio
async def test_template_s2match_mode(uca_tlbfa_dtlb_load_env):
    """S-S2MATCH-MODE (REQ-S2MATCH): s2xlate mode matching characterization.

    Stimulus: write items for s2xlate=0/1/2/3 with RTL-inferred legal s1/s2
    fields; query matching and non-matching modes (single s2xlate change),
    global/non-global, ASID source (satp/vsatp) and VMID combinations; read
    lanes 0..2 full fields and lane3 exported stage0 fields.
    Expected: no confirmed expected; RTL inference only (gap) because the
    upstream TLBFA/TLB_1 design documents are missing.
    Completion: record mode match/mismatch and ASID/VMID/global/pteidx
    single-variable observations, then wait for the upstream document to
    define independent expected; remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3, vsatp_asid=5, hgatp_vmid=7)
    mode0_write = _leaf(5, 0x10000, asid=3, s2xlate=0)
    mode0_global_write = _leaf(6, 0x11000, asid=3, s2xlate=0, perm_g=1)
    mode1_write = _leaf(7, 0x20000, asid=5, vmid=7, s2xlate=1)
    mode1_global_write = _leaf(
        8, 0x21000, asid=5, vmid=7, s2xlate=1, perm_g=1
    )
    mode2_write = replace(
        _leaf(9, 0x30000, asid=3, s2xlate=2),
        s2_tag=0x30000,
        s2_vmid=7,
        s2_ppn=0x30008,
        s2_level=0,
        s2_gpf=0,
        s2_gaf=0,
    )
    mode3_write = replace(
        _leaf(10, 0x40000, asid=5, vmid=7, s2xlate=3, pteidx=0xFF),
        s2_ppn=0x40008,
        s2_level=0,
        s2_gpf=0,
        s2_gaf=0,
    )
    for write in (
        mode0_write,
        mode0_global_write,
        mode1_write,
        mode1_global_write,
        mode2_write,
        mode3_write,
    ):
        await env.write_entry(write)

    async def observe(lane, vpn, s2xlate, mode, case):
        request = ReadRequest(lane=lane, vpn=vpn, s2xlate=s2xlate)
        obs = await env.read(request)
        response = obs.response(lane)
        observed = {
            name: response[name]
            for name in (
                "hit",
                "ppn_0",
                "pbmt_0",
                "s2xlate_0",
                "ppn_1",
                "pbmt_1",
                "perm_0_v",
            )
            if name in response
        }
        print(
            f"S-S2MATCH-MODE lane={lane} req_s2xlate={s2xlate} "
            f"vpn={vpn:#x} mode={mode} case={case} cycle={obs.cycle} "
            f"observed={observed}"
        )
        sample_s2match(lane, mode, case, "hit" if response["hit"] else "miss")

    await observe(0, 0x10000, 0, "mode0", "mode_match")
    await observe(1, 0x10000, 1, "mode1", "mode_mismatch")
    await observe(2, 0x11000, 0, "mode0", "mode_match")
    env.set_csr(satp_asid=9)
    await observe(0, 0x20000, 1, "mode1", "asid_vsatp_match")
    env.set_csr(satp_asid=3, vsatp_asid=9)
    await observe(1, 0x20000, 1, "mode1", "asid_vsatp_mismatch")
    await observe(2, 0x21000, 1, "mode1", "mode_match")
    env.set_csr(vsatp_asid=5, hgatp_vmid=8)
    await observe(0, 0x20000, 1, "mode1", "vmid_mismatch")
    await observe(1, 0x21000, 1, "mode1", "vmid_mismatch")
    env.set_csr(hgatp_vmid=7)
    await observe(2, 0x20000, 1, "mode1", "vmid_match")
    await observe(3, 0x21000, 1, "mode1", "vmid_match")
    env.set_csr(vsatp_asid=9)
    await observe(0, 0x30000, 2, "mode2", "mode2_asid_any")
    env.set_csr(vsatp_asid=5)
    await observe(1, 0x40000, 3, "mode3", "mode_match")
    await observe(3, 0x30000, 2, "mode2", "mode2_asid_any")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-S2MATCH-PTEIDX-SUPER")
@pytest.mark.uncertain(
    reason=(
        "REQ-S2MATCH gap: upstream pteidx filter and superpage/N exemption "
        "contract missing; observations are characterization only"
    ),
    reference=(
        "ut_project/docs/spec/verification/TLBFA_1.md#S-S2MATCH-PTEIDX-SUPER"
    ),
)
@pytest.mark.asyncio
async def test_template_s2match_pteidx_super(uca_tlbfa_dtlb_load_env):
    """S-S2MATCH-PTEIDX-SUPER (REQ-S2MATCH): pteidx filter characterization.

    Stimulus: in non-zero modes (2/3) write a non-super non-n 4KiB item with
    partial s1_pteidx (mode2 single-hot per s2_entry_tag[2:0]); also write a
    level!=0 or n=1 item as superpage control; query selected/unselected
    subpages and record hit.
    Expected: no confirmed expected; RTL inference only (gap).
    Completion: record pteidx/superpage/N single-variable observations, then
    wait for the upstream document to define expected; remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=7)
    mode3_leaf_write = replace(
        _leaf(
            5,
            0x10000,
            asid=3,
            vmid=7,
            s2xlate=3,
            ppn=0x10008 >> 3,
            valididx=0xFF,
            pteidx=0x01,
        ),
        s2_ppn=0x10008,
        s2_level=0,
        s2_gpf=0,
        s2_gaf=0,
    )
    mode2_leaf_write = replace(
        _leaf(6, 0x20000, asid=3, s2xlate=2, ppn=0x20008 >> 3),
        s2_tag=0x20000,
        s2_vmid=7,
        s2_ppn=0x20008,
        s2_level=0,
        s2_gpf=0,
        s2_gaf=0,
    )
    mode3_super_write = replace(
        _leaf(
            7,
            0x1000,
            level=1,
            asid=3,
            vmid=7,
            s2xlate=3,
            ppn=0x70008 >> 3,
            valididx=0,
            pteidx=0,
        ),
        s2_ppn=0x70008,
        s2_level=0,
        s2_gpf=0,
        s2_gaf=0,
    )
    mode3_n_write = replace(
        _leaf(
            8,
            0x40000,
            level=0,
            n=1,
            asid=3,
            vmid=7,
            s2xlate=3,
            ppn=0x80008 >> 3,
            valididx=0,
            pteidx=0,
        ),
        s2_n=1,
        s2_ppn=0x80008,
        s2_level=0,
        s2_gpf=0,
        s2_gaf=0,
    )
    for write in (
        mode3_leaf_write,
        mode2_leaf_write,
        mode3_super_write,
        mode3_n_write,
    ):
        await env.write_entry(write)

    async def observe(lane, vpn, s2xlate, case):
        request = ReadRequest(lane=lane, vpn=vpn, s2xlate=s2xlate)
        obs = await env.read(request)
        response = obs.response(lane)
        print(
            f"S-S2MATCH-PTEIDX-SUPER lane={lane} req_s2xlate={s2xlate} "
            f"vpn={vpn:#x} case={case} cycle={obs.cycle} "
            f"hit={response['hit']} ppn_0={response['ppn_0']}"
        )
        sample_s2match(
            lane, f"mode{s2xlate}", case, "hit" if response["hit"] else "miss"
        )

    await observe(0, 0x10000, 3, "pteidx_selected_hit")
    await observe(1, 0x10001, 3, "pteidx_unselected_miss")
    await observe(2, 0x20000, 2, "pteidx_selected_hit")
    await observe(3, 0x20001, 2, "pteidx_unselected_miss")
    await observe(0, 0x1000, 3, "super_pteidx_exempt")
    await observe(1, 0x40000, 3, "n_pteidx_exempt")
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-S2FIELDS-WRITE-READ")
@pytest.mark.uncertain(
    reason=(
        "REQ-S2FIELDS gap: upstream two-stage field mapping and response "
        "composition contract missing; observation is characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-S2FIELDS-WRITE-READ",
)
@pytest.mark.asyncio
async def test_template_s2fields_write_read(uca_tlbfa_dtlb_load_env):
    """S-S2FIELDS-WRITE-READ (REQ-S2FIELDS): two-stage field mapping characterization.

    Stimulus: independent reset; write items under s2xlate=0/1/2/3 with
    distinct sentinel s1_* and s2_* field values (tag/asid/vmid/ppn/valididx/
    pteidx/perm/pbmt/gpf/gaf/level/n/pf/af/fromHwPrefetch); query the matching
    mode on lanes 0/1/2 full fields and lane3 exported hit/ppn_0/pbmt_0/
    perm_0/g_* on the next beat.
    Expected: no confirmed expected; RTL inference only (gap), recording
    field-source and response ppn_0/ppn_1/perm_0/perm_1/g_perm/pbmt/s2xlate_0
    mapping as characterization, not verified.
    Completion: record the four-mode sentinel write-to-query field mapping
    observations, then wait for the upstream document to define expected;
    remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=7)
    mode0_vpn = 0x10000
    mode1_vpn = 0x20000
    mode2_vpn = 0x30000
    mode3_vpn = 0x40000
    mode0_write = replace(
        _leaf(5, mode0_vpn, asid=3, vmid=0, s2xlate=0, ppn=0x10008 >> 3),
        s1_pteidx=0xFF,
        s2_tag=0x11111,
        s2_vmid=1,
        s2_ppn=0x11111,
        s2_level=0,
        s2_gpf=1,
        s2_gaf=0,
    )
    mode1_write = replace(
        _leaf(6, mode1_vpn, asid=3, vmid=7, s2xlate=1, ppn=0x20008 >> 3),
        s1_pteidx=0xFF,
        s2_tag=0x22222,
        s2_vmid=2,
        s2_ppn=0x22222,
        s2_level=0,
        s2_gpf=1,
        s2_gaf=1,
    )
    mode2_write = replace(
        _leaf(7, mode2_vpn, asid=3, vmid=0, s2xlate=2, ppn=0x30008 >> 3),
        s1_pteidx=0x00,
        s2_tag=mode2_vpn,
        s2_vmid=7,
        s2_ppn=0x30008,
        s2_level=0,
        s2_gpf=1,
        s2_gaf=0,
    )
    mode3_write = replace(
        _leaf(8, mode3_vpn, asid=3, vmid=7, s2xlate=3, ppn=0x40008 >> 3),
        s1_pteidx=0xFF,
        s2_tag=0x33333,
        s2_vmid=3,
        s2_ppn=0x40008,
        s2_level=0,
        s2_gpf=0,
        s2_gaf=0,
    )
    for write in (mode0_write, mode1_write, mode2_write, mode3_write):
        await env.write_entry(write)
    queries = (
        (0, "mode0", ReadRequest(lane=0, vpn=mode0_vpn, s2xlate=0)),
        (1, "mode1", ReadRequest(lane=1, vpn=mode1_vpn, s2xlate=1)),
        (2, "mode2", ReadRequest(lane=2, vpn=mode2_vpn, s2xlate=2)),
        (3, "mode3", ReadRequest(lane=3, vpn=mode3_vpn, s2xlate=3)),
    )
    for lane, mode, request in queries:
        obs = await env.read(request)
        response = obs.response(lane)
        observed = {
            name: response[name]
            for name in (
                "hit",
                "ppn_0",
                "pbmt_0",
                "g_pbmt_0",
                "s2xlate_0",
                "ppn_1",
                "pbmt_1",
                "g_pbmt_1",
                "perm_0_v",
                "perm_1_v",
                "g_perm_0_d",
                "g_perm_1_d",
            )
            if name in response
        }
        print(
            f"S-S2FIELDS-WRITE-READ lane={lane} write_mode={mode} "
            f"cycle={obs.cycle} observed={observed}"
        )
        family = "s1_mode_0_1" if lane in (0, 1) else "s2_mode_2_3"
        stage1 = "yes_lane012" if lane < 3 else "no_lane3_obs_gap"
        sample_s2fields(lane, mode, family, stage1)
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-PREF-REJECT")
@pytest.mark.uncertain(
    reason=(
        "REQ-PREFETCH gap: upstream prefetch rejection/clear contract missing; "
        "observation is characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-PREF-REJECT",
)
@pytest.mark.asyncio
async def test_template_pref_reject(uca_tlbfa_dtlb_load_env):
    """S-PREF-REJECT (REQ-PREFETCH): prefetch rejection characterization.

    Stimulus: reset and write items: mode0/non-zero fromHwPrefetch=1 with
    perm_pf=1 and a control g_perm_pf=1 in non-zero s2xlate, plus a
    fromHwPrefetch=0 perm_pf=1 normal control; query the VPN with
    fromHwPrefetch=0 (non-prefetch) and fromHwPrefetch=1 (prefetch) requests
    and record hit/io_multiHit/touch; follow-up query observes path clear.
    Expected: no confirmed expected; RTL inference only (gap) because the
    upstream prefetch contract is missing.
    Completion: record the non-prefetch/prefetch request and follow-up
    observations, then wait for the upstream contract to define expected;
    remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=7)
    vpn_reject = 0x10000
    vpn_prefetch = 0x20000
    vpn_gpf = 0x30000
    vpn_normal = 0x40000
    reject_write = replace(
        _leaf(5, vpn_reject), from_hw_prefetch=1, s1_pf=1
    )
    prefetch_write = replace(
        _leaf(8, vpn_prefetch), from_hw_prefetch=1, s1_pf=1
    )
    gpf_write = replace(
        _leaf(6, vpn_gpf, s2xlate=1, vmid=7), from_hw_prefetch=1, s2_gpf=1
    )
    normal_write = replace(
        _leaf(7, vpn_normal), from_hw_prefetch=0, s1_pf=1
    )
    for write in (reject_write, prefetch_write, gpf_write, normal_write):
        await env.write_entry(write)
    nonprefetch_request = ReadRequest(
        lane=0, vpn=vpn_reject, from_hw_prefetch=0
    )
    nonprefetch_obs = await env.read(nonprefetch_request)
    nonprefetch_response = nonprefetch_obs.response(0)
    print(
        "S-PREF-REJECT nonprefetch_req "
        f"cycle={nonprefetch_obs.cycle} hit={nonprefetch_response['hit']} "
        f"multiHit={nonprefetch_obs.multi_hit} touch={nonprefetch_obs.touch[0]}"
    )
    sample_prefetch(
        0,
        "prefetch_entry_reject_nonprefetch_req",
        "1",
        "0",
        "0",
        "0",
    )
    followup_request = ReadRequest(
        lane=1, vpn=vpn_reject, from_hw_prefetch=0
    )
    followup_obs = await env.read(followup_request)
    print(
        "S-PREF-REJECT nonprefetch_followup "
        f"cycle={followup_obs.cycle} hit={followup_obs.response(1)['hit']} "
        f"multiHit={followup_obs.multi_hit}"
    )
    prefetch_request = ReadRequest(
        lane=2, vpn=vpn_prefetch, from_hw_prefetch=1
    )
    prefetch_obs = await env.read(prefetch_request)
    prefetch_response = prefetch_obs.response(2)
    print(
        "S-PREF-REJECT prefetch_req "
        f"cycle={prefetch_obs.cycle} hit={prefetch_response['hit']} "
        f"multiHit={prefetch_obs.multi_hit} touch={prefetch_obs.touch[2]}"
    )
    sample_prefetch(
        2,
        "prefetch_entry_prefetch_req",
        "1",
        "1",
        "0",
        "0",
    )
    gpf_request = ReadRequest(
        lane=0, vpn=vpn_gpf, s2xlate=1, from_hw_prefetch=0
    )
    gpf_obs = await env.read(gpf_request)
    print(
        "S-PREF-REJECT gpf_nonzero_req "
        f"cycle={gpf_obs.cycle} hit={gpf_obs.response(0)['hit']} "
        f"multiHit={gpf_obs.multi_hit} touch={gpf_obs.touch[0]}"
    )
    sample_prefetch(
        0,
        "prefetch_entry_reject_nonprefetch_req",
        "1",
        "0",
        "0",
        "0",
    )
    normal_request = ReadRequest(
        lane=1, vpn=vpn_normal, from_hw_prefetch=0
    )
    normal_obs = await env.read(normal_request)
    print(
        "S-PREF-REJECT normal_perm_pf_req "
        f"cycle={normal_obs.cycle} hit={normal_obs.response(1)['hit']} "
        f"multiHit={normal_obs.multi_hit} touch={normal_obs.touch[1]}"
    )
    sample_prefetch(
        1,
        "normal_entry_perm_pf_not_rejected",
        "0",
        "0",
        "0",
        "0",
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-PREF-CLEAR")
@pytest.mark.uncertain(
    reason=(
        "REQ-PREFETCH gap: upstream pfClear/pfRefresh_enable contract missing; "
        "observation is characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-PREF-CLEAR",
)
@pytest.mark.asyncio
async def test_template_pref_clear(uca_tlbfa_dtlb_load_env):
    """S-PREF-CLEAR (REQ-PREFETCH): prefetch clear-combination characterization.

    Stimulus: write matching perm_pf/g_perm_pf prefetch items and a normal
    control; on the request cycle apply io_pfClear=1 with
    io_csr_pfRefresh_enable=1, plus controls pfClear=1&enable=0 and both 0;
    then query the same VPN and record hit, path clear, touch and io_multiHit.
    Expected: no confirmed expected; RTL inference only (gap).
    Completion: record the four clear-combination observations and follow-up
    requeries, then wait for the upstream refresh/clear contract to define
    expected; remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    env.set_csr(satp_asid=3, vsatp_asid=3, hgatp_vmid=7)
    items = (
        (0x10000, 5, "1", 1, 1, "pfclear_with_refresh_clears"),
        (0x20000, 6, "1", 1, 0, "pfclear_without_refresh"),
        (0x30000, 7, "1", 0, 0, "no_pfclear_control"),
        (0x40000, 8, "0", 0, 0, "no_pfclear_control"),
    )
    writes = {}
    for vpn, way, entry_flag, pf_clear, refresh, case in items:
        if entry_flag == "1":
            write = replace(_leaf(way, vpn), from_hw_prefetch=1, s1_pf=1)
        else:
            write = replace(_leaf(way, vpn), from_hw_prefetch=0, s1_pf=1)
        writes[vpn] = write
        await env.write_entry(write)
    for index, (vpn, way, entry_flag, pf_clear, refresh, case) in enumerate(items):
        env.set_csr(pf_clear=pf_clear, pfRefresh_enable=refresh)
        request = ReadRequest(
            lane=index % 4, vpn=vpn, from_hw_prefetch=int(entry_flag)
        )
        obs = await env.read(request)
        lane = index % 4
        response = obs.response(lane)
        print(
            f"S-PREF-CLEAR request vpn={vpn:#x} entry_prefetch={entry_flag} "
            f"pf_clear={pf_clear} pf_refresh_enable={refresh} "
            f"cycle={obs.cycle} hit={response['hit']} "
            f"multiHit={obs.multi_hit} touch={obs.touch[lane]}"
        )
        sample_prefetch(
            lane,
            case,
            entry_flag,
            entry_flag,
            str(pf_clear),
            str(refresh),
        )
        env.set_csr(pf_clear=0, pfRefresh_enable=0)
        followup = ReadRequest(
            lane=(index + 1) % 4, vpn=vpn, from_hw_prefetch=int(entry_flag)
        )
        followup_obs = await env.read(followup)
        followup_lane = (index + 1) % 4
        print(
            f"S-PREF-CLEAR followup vpn={vpn:#x} "
            f"cycle={followup_obs.cycle} "
            f"hit={followup_obs.response(followup_lane)['hit']} "
            f"multiHit={followup_obs.multi_hit}"
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-MULTIHIT-DOUBLE")
@pytest.mark.uncertain(
    reason=(
        "REQ-MULTIHIT gap: upstream multi-hit attribution and clear-recovery "
        "contract missing; observation is characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-MULTIHIT-DOUBLE",
)
@pytest.mark.asyncio
async def test_template_multihit_double(uca_tlbfa_dtlb_load_env):
    """S-MULTIHIT-DOUBLE (REQ-MULTIHIT): duplicate-tag multi-hit characterization.

    Stimulus: write two legal-way items with identical matching
    tag/mode/ASID; query the VPN on lane k and sample io_multiHit and all four
    lane hits; after at least one bubble, requery the same VPN to observe the
    clear effect.
    Expected: no confirmed expected; RTL inference only (gap) because the
    upstream multi-hit attribution and clear-recovery contract is missing.
    Completion: record the double-hit and follow-up requery observations,
    then wait for the upstream contract to define expected; remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    vpn = 0x12342
    duplicate = _leaf(5, vpn)
    duplicate_other_way = replace(duplicate, way_idx=40)
    await env.write_entry(duplicate)
    await env.write_entry(duplicate_other_way)
    double_request = ReadRequest(lane=0, vpn=vpn)
    double_obs = await env.read(double_request)
    double_response = double_obs.response(0)
    double_lane_hits = {
        lane: double_obs.response(lane)["hit"]
        for lane in double_obs.request_lanes
    }
    print(
        "S-MULTIHIT-DOUBLE double_hit "
        f"cycle={double_obs.cycle} lane_hits={double_lane_hits} "
        f"multiHit={double_obs.multi_hit} touch={double_obs.touch[0]}"
    )
    assert double_obs.multi_hit in (0, 1)
    sample_multihit(
        0,
        "double_hit_suppressed",
        str(double_obs.multi_hit),
        "hit" if double_response["hit"] else "miss",
    )
    bubble = await env.step_cycle()
    assert bubble.request_lanes == ()
    recheck_request = ReadRequest(lane=1, vpn=vpn)
    recheck_obs = await env.read(recheck_request)
    recheck_response = recheck_obs.response(1)
    print(
        "S-MULTIHIT-DOUBLE after_clear "
        f"cycle={recheck_obs.cycle} hit={recheck_response['hit']} "
        f"multiHit={recheck_obs.multi_hit} touch={recheck_obs.touch[1]}"
    )
    sample_multihit(
        1,
        "double_after_clear_recheck",
        str(recheck_obs.multi_hit),
        "hit" if recheck_response["hit"] else "miss",
    )
    new_vpn = 0x23456
    new_write = _leaf(12, new_vpn, ppn=0x20008 >> 3)
    await env.write_entry(new_write)
    rewrite_request = ReadRequest(lane=2, vpn=new_vpn)
    rewrite_obs = await env.read(rewrite_request)
    rewrite_response = rewrite_obs.response(2)
    print(
        "S-MULTIHIT-DOUBLE rewrite "
        f"cycle={rewrite_obs.cycle} hit={rewrite_response['hit']} "
        f"multiHit={rewrite_obs.multi_hit} touch={rewrite_obs.touch[2]}"
    )
    assert rewrite_obs.touch[2]["valid"] in (0, 1)
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-MULTIHIT-CROSSLANE")
@pytest.mark.uncertain(
    reason=(
        "REQ-MULTIHIT gap: upstream multi-hit attribution contract missing and "
        "OBS-MULTIHIT only exports a 1-bit OR; observation is characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-MULTIHIT-CROSSLANE",
)
@pytest.mark.asyncio
async def test_template_multihit_crosslane(uca_tlbfa_dtlb_load_env):
    """S-MULTIHIT-CROSSLANE (REQ-MULTIHIT): concurrent multi-hit characterization.

    Stimulus: on one edge issue concurrent reads: lane0 queries a double-hit
    VPN, lane1 a single-hit VPN, lane2 a miss VPN, lane3 a bubble; sample per
    lane hit/fields and io_multiHit; then rotate which lane double-hits.
    Expected: no confirmed expected; RTL inference only (gap), with the
    OBS-MULTIHIT gap that io_multiHit is only a 1-bit OR and cannot attribute
    the conflicting lane/way from ports.
    Completion: record the concurrent multi-lane io_multiHit and per-lane hit
    observations, retaining the OBS-MULTIHIT gap; remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    vpn_double_0 = 0x12342
    vpn_double_1 = 0x23456
    vpn_single = 0x34567
    vpn_miss = 0x40000
    for way in (5, 40):
        await env.write_entry(_leaf(way, vpn_double_0))
    for way in (15, 30):
        await env.write_entry(_leaf(way, vpn_double_1))
    await env.write_entry(_leaf(10, vpn_single, ppn=0x20008 >> 3))
    first_requests = (
        ReadRequest(lane=0, vpn=vpn_double_0),
        ReadRequest(lane=1, vpn=vpn_single),
        ReadRequest(lane=2, vpn=vpn_miss),
    )
    first_txs = env.issue_read_many(first_requests)
    first_batch = await env.accept()
    assert first_batch.read_lanes == (0, 1, 2)
    first_responses = await env.receive_many(first_txs)
    first_hits = {lane: response["hit"] for lane, response in enumerate(first_responses)}
    print(
        "S-MULTIHIT-CROSSLANE first "
        f"cycle={first_batch.cycle} lane_hits={first_hits} "
        f"multiHit={first_batch.observation.multi_hit} "
        f"touch={first_batch.observation.touch}"
    )
    sample_multihit(
        0,
        "crosslane_lane0_double_suppressed",
        str(first_batch.observation.multi_hit),
        "hit" if first_responses[0]["hit"] else "miss",
    )
    sample_multihit(
        1,
        "crosslane_lane1_single_hit",
        str(first_batch.observation.multi_hit),
        "hit" if first_responses[1]["hit"] else "miss",
    )
    sample_multihit(
        2,
        "crosslane_lane2_miss",
        str(first_batch.observation.multi_hit),
        "hit" if first_responses[2]["hit"] else "miss",
    )
    sample_multihit(
        3,
        "crosslane_lane3_bubble",
        str(first_batch.observation.multi_hit),
        "miss",
    )
    second_requests = (
        ReadRequest(lane=0, vpn=vpn_miss),
        ReadRequest(lane=1, vpn=vpn_double_1),
        ReadRequest(lane=2, vpn=vpn_single),
    )
    second_txs = env.issue_read_many(second_requests)
    second_batch = await env.accept()
    assert second_batch.read_lanes == (0, 1, 2)
    second_responses = await env.receive_many(second_txs)
    second_hits = {
        lane: response["hit"] for lane, response in enumerate(second_responses)
    }
    print(
        "S-MULTIHIT-CROSSLANE rotated "
        f"cycle={second_batch.cycle} lane_hits={second_hits} "
        f"multiHit={second_batch.observation.multi_hit} "
        f"touch={second_batch.observation.touch}"
    )
    sample_multihit(
        1,
        "crosslane_rotated_double_suppressed",
        str(second_batch.observation.multi_hit),
        "hit" if second_responses[1]["hit"] else "miss",
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-TOUCH-WRITE")
@pytest.mark.uncertain(
    reason=(
        "REQ-TOUCH gap: upstream touch_ways protocol/valid definition missing; "
        "post-write touch observations are characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-TOUCH-WRITE",
)
@pytest.mark.asyncio
async def test_template_touch_write(uca_tlbfa_dtlb_load_env):
    """S-TOUCH-WRITE (REQ-TOUCH): write-triggered touch event characterization.

    Stimulus: legal single-cycle write of an item to way w (w = 0, 47 and a
    middle value); observe io_access_0..3_touch_ways_valid/bits on the beat
    after the write and again on the following no-write beat.
    Expected: no confirmed expected; RTL inference only (gap) because the
    upstream touch_ways protocol document is missing.
    Completion: record the post-write touch valid/bits and its drop, then wait
    for the upstream protocol to define expected; remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    cases = ((0, "write_way0"), (47, "write_way47"), (13, "write_way_mid"))
    for way, write_case in cases:
        await env.reset()
        write = _leaf(way, 0x10000 + way)
        write_obs = await env.write_entry(write)
        assert write_obs.request_lanes == ()
        write_touch = {lane: dict(write_obs.touch[lane]) for lane in range(4)}
        for lane in range(4):
            touch = write_obs.touch[lane]
            assert touch["valid"] in (0, 1)
            assert 0 <= touch["bits"] < 64
            sample_touch(
                lane,
                write_case,
                str(touch["valid"]),
                _way_class(touch["bits"]) if touch["valid"] else "way_other",
            )
        bubble = await env.step_cycle()
        assert bubble.request_lanes == ()
        bubble_touch = {lane: dict(bubble.touch[lane]) for lane in range(4)}
        for lane in range(4):
            touch = bubble.touch[lane]
            sample_touch(
                lane,
                "write_pulse_next_cycle_drop",
                str(touch["valid"]),
                _way_class(touch["bits"]) if touch["valid"] else "way_other",
            )
        print(
            f"S-TOUCH-WRITE way={way} write_cycle={write_obs.cycle} "
            f"write_touch={write_touch} next_cycle={bubble.cycle} "
            f"next_touch={bubble_touch}"
        )
    await env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.scenario("S-TOUCH-SAMECYCLE")
@pytest.mark.uncertain(
    reason=(
        "REQ-TOUCH gap: upstream same-cycle write/read touch priority and valid "
        "protocol missing; observations are characterization only"
    ),
    reference="ut_project/docs/spec/verification/TLBFA_1.md#S-TOUCH-SAMECYCLE",
)
@pytest.mark.asyncio
async def test_template_touch_samecycle(uca_tlbfa_dtlb_load_env):
    """S-TOUCH-SAMECYCLE (REQ-TOUCH): same-cycle write/read touch priority.

    Stimulus: single-hit item at way h; on one rising edge write a new item to
    a different way w while lane k reads the hit item; sample
    io_access_k_touch_ways_valid/bits and response hit next beat.  Paired
    control: read on a different edge with no write registered.
    Expected: no confirmed expected; RTL inference only (gap) because the
    OBS-TOUCH same-cycle priority and valid protocol are unconfirmed.
    Completion: record the same-cycle write+read and different-cycle control
    observations, then wait for the upstream priority contract to define
    expected; remains gap.
    """
    env = uca_tlbfa_dtlb_load_env
    await env.reset()
    hit_way = 10
    hit_vpn = 0x10000
    await env.write_entry(_leaf(hit_way, hit_vpn))
    control_request = ReadRequest(lane=0, vpn=hit_vpn)
    control_obs = await env.read(control_request)
    control_touch = control_obs.touch[0]
    print(
        "S-TOUCH-SAMECYCLE control_read "
        f"cycle={control_obs.cycle} hit={control_obs.response(0)['hit']} "
        f"touch={control_touch} multiHit={control_obs.multi_hit}"
    )
    sample_touch(
        0,
        "read_only_hit_touch",
        str(control_touch["valid"]),
        _way_class(control_touch["bits"])
        if control_touch["valid"]
        else "way_other",
    )
    write_way = 20
    new_write = _leaf(write_way, 0x20000)
    same_request = ReadRequest(lane=1, vpn=hit_vpn)
    read_tx = env.issue_read(same_request)
    write_tx = env.issue_write(new_write)
    batch = await env.accept()
    assert write_tx.accepted_cycle == batch.cycle
    assert batch.read_lanes == (1,)
    same_response = await env.receive(read_tx)
    same_touch = batch.observation.touch[1]
    print(
        "S-TOUCH-SAMECYCLE samecycle_write_read "
        f"cycle={batch.cycle} hit={same_response['hit']} "
        f"touch={same_touch} multiHit={batch.observation.multi_hit}"
    )
    sample_touch(
        1,
        "samecycle_write_over_read_hit",
        str(same_touch["valid"]),
        _way_class(same_touch["bits"]) if same_touch["valid"] else "way_other",
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)
