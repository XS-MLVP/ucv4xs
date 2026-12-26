"""Scenario tests for TLBFA_2 active verification scenarios.

Each test carries its real scenario ID from
``ut_project/docs/spec/verification/TLBFA_2.md`` and drives legal port
transactions through the transaction environment.  Expected values are
computed from the confirmed rules in ``TLBFA_2/component_spec.md`` and the
accepted input history (never from DUT internal state).
"""

from dataclasses import replace

import pytest

from suites.memblock.mmu.testbenches.tlbfa_dtlb_store.coverage import (
    sample_clear,
    sample_collision,
    sample_id,
    sample_multihit,
    sample_page,
    sample_resp,
    sample_sector,
    sample_way_read,
    sample_way_write,
)
from suites.memblock.mmu.testbenches.tlbfa_dtlb_store.env.ucagent import (
    SfenceEvent,
    expected_ppn_for_entry,
    expected_read_from_history,
    minimal_read_request,
    minimal_sector_write_entry,
)


def _leaf_entry(way, vpn, *, entry_ppn, ppn_low_val, **overrides):
    sub = vpn & 7
    return replace(
        minimal_sector_write_entry(way=way),
        s1_tag=vpn >> 3,
        s1_ppn=entry_ppn,
        s1_ppn_low=tuple(ppn_low_val if i == sub else 0 for i in range(8)),
        s1_valididx=tuple(1 if i == sub else 0 for i in range(8)),
        **overrides,
    )


def _superpage_entry(way, level, base_vpn, entry_ppn, ppn_low):
    return replace(
        minimal_sector_write_entry(way=way),
        s1_tag=base_vpn >> 3,
        s1_level=level,
        s1_ppn=entry_ppn,
        s1_ppn_low=tuple(ppn_low),
        s1_valididx=(1,) * 8,
    )


def _n1_entry(way, base_vpn, entry_ppn):
    return replace(
        minimal_sector_write_entry(way=way),
        s1_tag=base_vpn >> 3,
        s1_level=0,
        s1_n=1,
        s1_ppn=entry_ppn,
        s1_ppn_low=(1, 2, 3, 4, 5, 6, 7, 0),
        s1_valididx=(1,) * 8,
    )


def _global_sfence():
    return SfenceEvent(rs1=1, rs2=1, addr=0, id=0, hv=0, hg=0, valid=1)


def _expected(env, entries, vpn, *, req_s2xlate=0, exclude_ways=()):
    return expected_read_from_history(
        entries,
        vpn,
        req_s2xlate=req_s2xlate,
        satp_asid=env.context.satp_asid,
        vsatp_asid=env.context.vsatp_asid,
        hgatp_vmid=env.context.hgatp_vmid,
        exclude_ways=exclude_ways,
    )


async def _write(env, entry):
    handle = env.issue_write(entry)
    await env.accept(handle, timeout_cycles=1)
    return handle


async def _read(env, port, vpn, *, s2xlate=0):
    handle = env.issue_read(port, minimal_read_request(vpn, s2xlate=s2xlate))
    await env.accept(handle, timeout_cycles=1)
    return await env.receive(handle, timeout_cycles=1)


def _full_response_expectation(entry, vpn):
    return {
        "hit": 1,
        "ppn": expected_ppn_for_entry(entry, vpn),
        "pbmt": entry.s1_pbmt,
        "g_pbmt": entry.s2_pbmt,
        "perm.pf": entry.s1_pf,
        "perm.af": entry.s1_af,
        "perm.v": entry.s1_v,
        "perm.d": entry.s1_perm_d,
        "perm.a": entry.s1_perm_a,
        "perm.u": entry.s1_perm_u,
        "perm.x": entry.s1_perm_x,
        "perm.w": entry.s1_perm_w,
        "perm.r": entry.s1_perm_r,
        "g_perm.pf": entry.s2_gpf,
        "g_perm.af": entry.s2_gaf,
        "g_perm.d": entry.s2_perm_d,
        "g_perm.a": entry.s2_perm_a,
        "g_perm.x": entry.s2_perm_x,
        "g_perm.w": entry.s2_perm_w,
        "g_perm.r": entry.s2_perm_r,
        "s2xlate": entry.s2xlate,
        "multi_hit": 0,
    }


@pytest.mark.asyncio
@pytest.mark.scenario("S-SECTOR-SAMEPAGE")
async def test_sector_same_page_concurrent_subpages(uca_tlbfa_dtlb_store_env):
    """S-SECTOR-SAMEPAGE (M-SECTOR-SAME).

    Stimulus: write the canonical 4 KiB leaf entry, then in one rising edge
    query VPN 0x12342 on port 0 and 0x12343 on port 1 (both valid, s2xlate=0).
    Expected: port 0 hits with ppn_0=0x34565; port 1 misses; neither port
    contaminates the other.
    Oracle: independent subpage-index/valididx comparison (CK-SECTOR).
    Completion: both same-edge responses sampled and compared per port.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = minimal_sector_write_entry(way=0)
    await _write(env, entry)
    entries = [entry]

    port0 = env.issue_read(0, minimal_read_request(0x12342))
    port1 = env.issue_read(1, minimal_read_request(0x12343))
    await env.accept(port0, timeout_cycles=1)
    assert port1.accepted
    response0 = await env.receive(port0, timeout_cycles=1)
    response1 = await env.receive(port1, timeout_cycles=1)

    expected0 = _expected(env, entries, 0x12342)
    expected1 = _expected(env, entries, 0x12343)
    assert expected0 == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert expected1 == {"hit": 0, "multi_hit": 0}
    sample_sector(
        0x12342 & 7,
        response0.hit,
        0,
        "same_page_dual",
        response0.ppn if response0.hit else 0,
    )
    sample_sector(
        0x12343 & 7,
        response1.hit,
        1,
        "same_page_dual",
        response1.ppn if response1.hit else 0,
    )
    env.check_response("M-SECTOR-SAME", expected=expected0, response=response0)
    env.check_response("M-SECTOR-SAME", expected=expected1, response=response1)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 3 and report.delivered == 2


@pytest.mark.asyncio
@pytest.mark.scenario("S-SECTOR-DIFFPAGE")
async def test_sector_different_page_concurrent(uca_tlbfa_dtlb_store_env):
    """S-SECTOR-DIFFPAGE (M-SECTOR-DIFF).

    Stimulus: write the canonical 4 KiB leaf entry, then in one rising edge
    query matching VPN 0x12342 on one port and another page VPN 0x12350 on the
    other port.
    Expected: matching port hits with ppn_0=0x34565; other-page port misses;
    no cross-page data leakage.
    Oracle: independent page-tag comparison (CK-SECTOR).
    Completion: both concurrent responses compared for hit and PPN isolation.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = minimal_sector_write_entry(way=0)
    await _write(env, entry)
    entries = [entry]

    match_handle = env.issue_read(0, minimal_read_request(0x12342))
    other_handle = env.issue_read(1, minimal_read_request(0x12350))
    await env.accept(match_handle, timeout_cycles=1)
    assert other_handle.accepted
    match_response = await env.receive(match_handle, timeout_cycles=1)
    other_response = await env.receive(other_handle, timeout_cycles=1)

    expected_match = _expected(env, entries, 0x12342)
    expected_other = _expected(env, entries, 0x12350)
    assert expected_match == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert expected_other == {"hit": 0, "multi_hit": 0}
    sample_sector(
        0x12342 & 7,
        match_response.hit,
        0,
        "diff_page_dual",
        match_response.ppn if match_response.hit else 0,
    )
    sample_sector(
        0x12350 & 7,
        other_response.hit,
        1,
        "diff_page_dual",
        other_response.ppn if other_response.hit else 0,
    )
    env.check_response("M-SECTOR-DIFF", expected=expected_match, response=match_response)
    env.check_response("M-SECTOR-DIFF", expected=expected_other, response=other_response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 3 and report.delivered == 2


@pytest.mark.asyncio
@pytest.mark.scenario("S-ID-ASID")
async def test_non_global_entry_asid_change_and_restore(uca_tlbfa_dtlb_store_env):
    """S-ID-ASID (M-ID-ASID-MISS, M-ID-ASID-RESTORE).

    Stimulus: write non-global entry (perm_g=0, asid=3, s2xlate=0); query and
    confirm hit; change only io_csr_satp_asid from 3 to 4 and query; restore
    satp_asid=3 and query again.
    Expected: hit, then miss on ASID=4, then hit after restore.
    Oracle: independent identifier-matching model (CK-ID).
    Completion: all three queries compared in order with no extra responses.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = _leaf_entry(0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5)
    await _write(env, entry)
    entries = [entry]

    response = await _read(env, 0, 0x12342)
    sample_id("asid", 0, 0, "initial_match", response.hit)
    expected = _expected(env, entries, 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert response.hit == 1 and response.ppn == 0x34565

    env.set_context(satp_asid=4)
    response = await _read(env, 0, 0x12342)
    sample_id("asid", 0, 0, "non_global_asid_miss", response.hit)
    expected = _expected(env, entries, 0x12342)
    assert expected == {"hit": 0, "multi_hit": 0}
    env.check_response("M-ID-ASID-MISS", expected=expected, response=response)

    env.set_context(satp_asid=3)
    response = await _read(env, 0, 0x12342)
    sample_id("asid", 0, 0, "non_global_asid_restore_hit", response.hit)
    expected = _expected(env, entries, 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    env.check_response("M-ID-ASID-RESTORE", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 4 and report.delivered == 3


@pytest.mark.asyncio
@pytest.mark.scenario("S-ID-VMID")
async def test_non_global_entry_vmid_change_and_restore(uca_tlbfa_dtlb_store_env):
    """S-ID-VMID (M-ID-VMID-MISS, M-ID-VMID-RESTORE).

    Stimulus: write non-global entry with non-zero s2xlate and VMID matching
    io_csr_hgatp_vmid; query and confirm hit; change only hgatp_vmid; restore
    and query again.
    Expected: hit, miss on changed VMID, hit after restore (non-zero mode
    still checks VMID).
    Oracle: independent mode/VMID matching model (CK-ID).
    Completion: non-zero-mode hit, VMID-change miss and restore hit compared.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3, vsatp_asid=3, hgatp_vmid=7)
    entry = _leaf_entry(
        0,
        0x12342,
        entry_ppn=0x34560 >> 3,
        ppn_low_val=5,
        s2xlate=1,
        s1_vmid=7,
    )
    await _write(env, entry)
    entries = [entry]

    response = await _read(env, 0, 0x12342, s2xlate=1)
    sample_id("vmid", 0, 1, "initial_match", response.hit)
    expected = _expected(env, entries, 0x12342, req_s2xlate=1)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert response.hit == 1 and response.ppn == 0x34565

    env.set_context(hgatp_vmid=9)
    response = await _read(env, 0, 0x12342, s2xlate=1)
    sample_id("vmid", 0, 1, "non_global_vmid_miss", response.hit)
    expected = _expected(env, entries, 0x12342, req_s2xlate=1)
    assert expected == {"hit": 0, "multi_hit": 0}
    env.check_response("M-ID-VMID-MISS", expected=expected, response=response)

    env.set_context(hgatp_vmid=7)
    response = await _read(env, 0, 0x12342, s2xlate=1)
    sample_id("vmid", 0, 1, "non_global_vmid_restore_hit", response.hit)
    expected = _expected(env, entries, 0x12342, req_s2xlate=1)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    env.check_response("M-ID-VMID-RESTORE", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 4 and report.delivered == 3


@pytest.mark.asyncio
@pytest.mark.scenario("S-ID-GLOBAL")
async def test_global_entry_asid_exempt_but_vmid_checked(uca_tlbfa_dtlb_store_env):
    """S-ID-GLOBAL (M-ID-GLOBAL-ASID, M-ID-GLOBAL-VMID).

    Stimulus: write global entry (perm_g=1) and confirm hit; change only
    satp_asid to a different value and query; then under non-zero s2xlate
    change only hgatp_vmid and query.
    Expected: ASID change still hits (global exempts ASID); VMID change under
    non-zero mode misses.
    Oracle: independent global/non-zero-mode matching model (CK-ID).
    Completion: both single-field controls compared separately.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3, vsatp_asid=3, hgatp_vmid=7)
    entry_mode0 = _leaf_entry(
        0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5, s1_perm_g=1
    )
    entry_mode1 = _leaf_entry(
        1,
        0x12342,
        entry_ppn=0x34560 >> 3,
        ppn_low_val=5,
        s2xlate=1,
        s1_vmid=7,
        s1_perm_g=1,
    )
    await _write(env, entry_mode0)
    await _write(env, entry_mode1)
    entries = [entry_mode0, entry_mode1]

    response = await _read(env, 0, 0x12342)
    sample_id("asid", 1, 0, "initial_match", response.hit)
    expected = _expected(env, entries, 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert response.hit == 1 and response.ppn == 0x34565

    env.set_context(satp_asid=4)
    response = await _read(env, 0, 0x12342)
    sample_id("asid", 1, 0, "global_asid_exempt_hit", response.hit)
    expected = _expected(env, entries, 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    env.check_response("M-ID-GLOBAL-ASID", expected=expected, response=response)

    env.set_context(satp_asid=3)
    response = await _read(env, 0, 0x12342, s2xlate=1)
    sample_id("vmid", 1, 1, "initial_match", response.hit)
    expected = _expected(env, entries, 0x12342, req_s2xlate=1)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert response.hit == 1 and response.ppn == 0x34565

    env.set_context(hgatp_vmid=9)
    response = await _read(env, 0, 0x12342, s2xlate=1)
    sample_id("vmid", 1, 1, "global_vmid_miss", response.hit)
    expected = _expected(env, entries, 0x12342, req_s2xlate=1)
    assert expected == {"hit": 0, "multi_hit": 0}
    env.check_response("M-ID-GLOBAL-VMID", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 6 and report.delivered == 4


@pytest.mark.asyncio
@pytest.mark.scenario("S-PAGE-L1-L2-L3")
async def test_superpage_levels_l1_l2_l3_alignment(uca_tlbfa_dtlb_store_env):
    """S-PAGE-L1-L2-L3 (M-PAGE-L1, M-PAGE-L2, M-PAGE-L3, M-PAGE-LAST, M-PAGE-OUT).

    Stimulus: independently reset for each level 1/2/3, write aligned large-page
    entry with all relevant valididx set; query distinct low VPN bits, last
    page in region and adjacent page outside boundary.
    Expected: hit replaces PPN low 9/18/27 bits from read VPN for levels 1/2/3;
    last page still hits; outside page misses.
    Oracle: independent alignment VPN-to-PPN concatenation model (CK-PAGE).
    Completion: per-level hit substitution, last-page hit and outside miss
    compared for all three levels.
    """

    env = uca_tlbfa_dtlb_store_env
    entry_ppn = 0x12345678
    ppn_low = (1, 2, 3, 4, 5, 6, 7, 0)
    levels = (
        (1, 0x12000, 0x12015, 0x91A2B215, 0x121FF, 0x91A2B3FF, 0x12200, "M-PAGE-L1"),
        (2, 0x40000, 0x45678, 0x91A05678, 0x7FFFF, 0x91A3FFFF, 0x80000, "M-PAGE-L2"),
        (3, 0x8000000, 0x8ABCDEF, 0x90ABCDEF, 0xFFFFFFF, 0x97FFFFFF, 0x10000000, "M-PAGE-L3"),
    )
    for level, base_vpn, inside_vpn, inside_ppn, last_vpn, last_ppn, outside_vpn, point_id in levels:
        await env.reset()
        env.set_context(satp_asid=3)
        entry = _superpage_entry(0, level, base_vpn, entry_ppn, ppn_low)
        await _write(env, entry)
        entries = [entry]

        response = await _read(env, 0, inside_vpn)
        sample_page(level, 0, "inside_nonlast", response.hit)
        expected = _expected(env, entries, inside_vpn)
        assert expected == {"hit": 1, "ppn": inside_ppn, "multi_hit": 0}
        env.check_response(point_id, expected=expected, response=response)

        response = await _read(env, 0, last_vpn)
        sample_page(level, 0, "inside_last", response.hit)
        expected = _expected(env, entries, last_vpn)
        assert expected == {"hit": 1, "ppn": last_ppn, "multi_hit": 0}
        env.check_response("M-PAGE-LAST", expected=expected, response=response)

        response = await _read(env, 0, outside_vpn)
        sample_page(level, 0, "outside_adjacent", response.hit)
        expected = _expected(env, entries, outside_vpn)
        assert expected == {"hit": 0, "multi_hit": 0}
        env.check_response("M-PAGE-OUT", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 12 and report.delivered == 9


@pytest.mark.asyncio
@pytest.mark.scenario("S-PAGE-N1")
async def test_n1_zero_level_low_four_bit_replacement(uca_tlbfa_dtlb_store_env):
    """S-PAGE-N1 (M-PAGE-N1).

    Stimulus: after independent reset write level=0, n=1 entry; query VPNs
    varying low bits and crossing the alignment boundary.
    Expected: hit replaces PPN low 4 bits from read VPN; out-of-boundary query
    misses.
    Oracle: independent CK-PAGE N=1 calculation.
    Completion: N=1 hit substitution value and boundary miss compared.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = _n1_entry(0, 0x12340, 0x12345678)
    await _write(env, entry)
    entries = [entry]

    for vpn, expected_ppn in (
        (0x12340, 0x91A2B3C0),
        (0x12345, 0x91A2B3C5),
        (0x1234A, 0x91A2B3CA),
        (0x1234F, 0x91A2B3CF),
    ):
        response = await _read(env, 0, vpn)
        region = "inside_last" if vpn == 0x1234F else "inside_nonlast"
        sample_page(0, 1, region, response.hit)
        expected = _expected(env, entries, vpn)
        assert expected == {"hit": 1, "ppn": expected_ppn, "multi_hit": 0}
        env.check_response("M-PAGE-N1", expected=expected, response=response)

    response = await _read(env, 0, 0x12350)
    sample_page(0, 1, "outside_adjacent", response.hit)
    expected = _expected(env, entries, 0x12350)
    assert expected == {"hit": 0, "multi_hit": 0}
    env.check_response("M-PAGE-N1", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 6 and report.delivered == 5


@pytest.mark.asyncio
@pytest.mark.scenario("S-RESP-HIT")
async def test_hit_response_timing_and_full_fields(uca_tlbfa_dtlb_store_env):
    """S-RESP-HIT (M-RESP-HITTIMING, M-RESP-DATA).

    Stimulus: write entry with known fields, wait one edge, then drive a
    matching read request; sample full response fields at exactly the next
    rising edge.
    Expected: response belongs to previous-cycle request, hit=1, and
    ppn/pbmt/g_pbmt/perm/g_perm/s2xlate match the independent expectation from
    the written entry; no early/late response and no ready/valid handshake.
    Oracle: written input history and CK-RESP.
    Completion: response timing and all fields compared, unique response count.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = replace(
        minimal_sector_write_entry(way=0),
        s1_pbmt=2,
        s1_pf=1,
        s1_af=1,
        s1_perm_d=1,
        s1_perm_u=1,
        s1_perm_x=1,
        s1_perm_w=1,
        s2_pbmt=1,
        s2_gpf=1,
        s2_gaf=1,
        s2_perm_d=1,
        s2_perm_a=1,
        s2_perm_x=1,
        s2_perm_w=1,
        s2_perm_r=1,
    )
    write_handle = env.issue_write(entry)
    write_cycle = await env.tick()
    assert write_handle.accepted
    assert write_cycle.req_valid == (False, False)
    assert all(not r.valid for r in write_cycle.responses)
    expected = _full_response_expectation(entry, 0x12342)
    assert expected["hit"] == 1 and expected["ppn"] == 0x34565

    for port in (0, 1):
        handle = env.issue_read(port, minimal_read_request(0x12342))
        read_cycle = await env.tick()
        assert handle.accepted and handle.responded
        response = await env.receive(handle, timeout_cycles=1)
        sample_resp(
            "hit_response",
            port,
            hit=response.hit,
            data_observed="all_hit_fields_observed",
        )
        bubble = await env.tick()
        assert bubble.req_valid == (False, False)
        assert all(not r.valid for r in bubble.responses)
        env.check(
            "M-RESP-HITTIMING",
            expected=(0, 1, 0),
            actual=(
                int(any(r.valid for r in write_cycle.responses)),
                int(any(r.valid for r in read_cycle.responses)),
                int(any(r.valid for r in bubble.responses)),
            ),
        )
        assert read_cycle.req_valid == (port == 0, port == 1)
        env.check_response("M-RESP-DATA", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 3 and report.delivered == 2


@pytest.mark.asyncio
@pytest.mark.scenario("S-RESP-BUBBLE")
async def test_hit_response_bubble_not_counted(uca_tlbfa_dtlb_store_env):
    """S-RESP-BUBBLE (M-RESP-BUBBLE).

    Stimulus: after a valid hit read edge, drive req_valid=0 for one edge as a
    bubble, then resume a new request on the following edge.
    Expected: retained bubble-cycle levels are not consumed or counted as a new
    response; the resumed request matches its independent expectation.
    Oracle: previous-cycle req_valid history rule and CK-RESP.
    Completion: bubble creates no extra response attribution and subsequent
    response compares one-to-one.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = minimal_sector_write_entry(way=0)
    await _write(env, entry)
    entries = [entry]

    for port in (0, 1):
        response = await _read(env, port, 0x12342)
        sample_resp("hit_response", port, hit=response.hit, data_observed="partial")
        expected = _expected(env, entries, 0x12342)
        assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
        env.check_response("M-RESP-BUBBLE", expected=expected, response=response)

        bubble = await env.tick()
        sample_resp("bubble", port)
        env.check(
            "M-RESP-BUBBLE",
            expected=(0, 0, 0),
            actual=(
                int(bubble.req_valid[0]),
                int(bubble.req_valid[1]),
                int(any(r.valid for r in bubble.responses)),
            ),
        )

        resumed = await _read(env, port, 0x12343)
        expected = _expected(env, entries, 0x12343)
        assert expected == {"hit": 0, "multi_hit": 0}
        env.check_response("M-RESP-BUBBLE", expected=expected, response=resumed)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 5 and report.delivered == 4


@pytest.mark.asyncio
@pytest.mark.scenario("S-RESP-CONFLICT")
async def test_duplicate_tag_conflict_response(uca_tlbfa_dtlb_store_env):
    """S-RESP-CONFLICT (M-RESP-CONFLICT).

    Stimulus: write identical matching tag/identity to two different valid ways
    with distinct PPNs, then issue a matching read.
    Expected: conflict read has hit=0, io_multiHit set, and response PPN is not
    either way's independent translation.
    Oracle: independent two-way match model (CK-RESP / CK-MULTIHIT).
    Completion: hit, multiHit and no-valid-translation results compared
    separately.
    """

    env = uca_tlbfa_dtlb_store_env
    entry_a = _leaf_entry(0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5)
    entry_b = _leaf_entry(1, 0x12342, entry_ppn=0x22222, ppn_low_val=1)
    ppn_a = expected_ppn_for_entry(entry_a, 0x12342)
    ppn_b = expected_ppn_for_entry(entry_b, 0x12342)
    assert (ppn_a, ppn_b) == (0x34565, 0x111111)

    for port in (0, 1):
        await env.reset()
        env.set_context(satp_asid=3)
        await _write(env, entry_a)
        await _write(env, entry_b)
        response = await _read(env, port, 0x12342)
        sample_resp(
            "conflict_response",
            port,
            hit=response.hit,
            data_observed="not_applicable",
        )
        expected = _expected(env, [entry_a, entry_b], 0x12342)
        assert expected == {"hit": 0, "multi_hit": 1}
        env.check(
            "M-RESP-CONFLICT",
            expected=(0, 1, 0),
            actual=(
                response.hit,
                response.multi_hit,
                int(response.ppn in (ppn_a, ppn_b)),
            ),
        )
        env.check_response("M-RESP-CONFLICT", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 6 and report.delivered == 2


@pytest.mark.asyncio
@pytest.mark.scenario("S-COLLISION-SAME")
async def test_same_way_same_edge_write_read_exclusion(uca_tlbfa_dtlb_store_env):
    """S-COLLISION-SAME (M-COLLISION-SAME, M-COLLISION-NEXT).

    Stimulus: write old label A to way x and confirm hit; in one edge write new
    label B to way x while querying old label A's VPN; then separately query
    label B's VPN.
    Expected: same-edge read excludes the written way's old target and does not
    bypass new label B; later read hits new value.
    Oracle: independent per-way history and CK-COLLISION exclusion/no-bypass/
    next-read-visible rules.
    Completion: same-edge exclusion and subsequent new-value hit compared.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    old_entry = _leaf_entry(0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5)
    new_entry = _leaf_entry(0, 0x20002, entry_ppn=0x8000, ppn_low_val=7)
    await _write(env, old_entry)

    response = await _read(env, 0, 0x12342)
    expected = _expected(env, [old_entry], 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert response.hit == 1 and response.ppn == 0x34565

    write_handle = env.issue_write(new_entry)
    same_edge_read = env.issue_read(0, minimal_read_request(0x12342))
    await env.accept(same_edge_read, timeout_cycles=1)
    assert write_handle.accepted
    response = await env.receive(same_edge_read, timeout_cycles=1)
    sample_collision(
        "same_way_same_cycle",
        response.hit,
        "same_way_cycle_excluded_miss" if response.hit == 0 else "unexpected_hit",
    )
    expected = _expected(env, [old_entry], 0x12342, exclude_ways=(0,))
    assert expected == {"hit": 0, "multi_hit": 0}
    env.check_response("M-COLLISION-SAME", expected=expected, response=response)
    assert response.ppn != 0x34565 and response.ppn != 0x40007

    response = await _read(env, 0, 0x20002)
    sample_collision(
        "same_way_next_cycle",
        response.hit,
        "next_cycle_new_hit" if response.hit == 1 else "unexpected_miss",
    )
    expected = _expected(env, [new_entry], 0x20002)
    assert expected == {"hit": 1, "ppn": 0x40007, "multi_hit": 0}
    env.check_response("M-COLLISION-NEXT", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 5 and report.delivered == 3


@pytest.mark.asyncio
@pytest.mark.scenario("S-COLLISION-CROSS")
async def test_cross_way_same_edge_write_read_isolation(uca_tlbfa_dtlb_store_env):
    """S-COLLISION-CROSS (M-COLLISION-CROSS).

    Stimulus: write label A to way x and label B to way y; in one edge write
    new label C to way y while reading label A on way x; then separately read
    label C.
    Expected: way x still hits with its data undisturbed; later read hits way
    y's new value; no cross-way interference.
    Oracle: independent per-way history model and CK-COLLISION.
    Completion: same-edge cross-way read and subsequent new-value read compared.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry_a = _leaf_entry(0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5)
    entry_b = _leaf_entry(1, 0x20002, entry_ppn=0x8000, ppn_low_val=7)
    entry_c = _leaf_entry(1, 0x30002, entry_ppn=0xC000, ppn_low_val=6)
    await _write(env, entry_a)
    await _write(env, entry_b)

    write_c = env.issue_write(entry_c)
    read_a = env.issue_read(0, minimal_read_request(0x12342))
    await env.accept(read_a, timeout_cycles=1)
    assert write_c.accepted
    response = await env.receive(read_a, timeout_cycles=1)
    sample_collision(
        "cross_way_same_cycle",
        response.hit,
        "cross_way_other_hit" if response.hit == 1 else "unexpected_miss",
    )
    expected = _expected(env, [entry_a, entry_b], 0x12342, exclude_ways=(1,))
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    env.check_response("M-COLLISION-CROSS", expected=expected, response=response)

    response = await _read(env, 0, 0x30002)
    sample_collision(
        "same_way_next_cycle",
        response.hit,
        "next_cycle_new_hit" if response.hit == 1 else "unexpected_miss",
    )
    expected = _expected(env, [entry_a, entry_c], 0x30002)
    assert expected == {"hit": 1, "ppn": 0x60006, "multi_hit": 0}
    env.check_response("M-COLLISION-CROSS", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 5 and report.delivered == 2


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-SEPARATE")
async def test_global_sfence_clear_then_reset_recover(uca_tlbfa_dtlb_store_env):
    """S-CLEAR-SEPARATE (M-CLEAR-MISS, M-CLEAR-RECOVER).

    Stimulus: write entry and confirm hit; on a separate edge drive ordinary
    global sfence (rs1=rs2=1, hv=hg=0, other fields zero); query same VPN;
    then asynchronously reset, rewrite same entry and query.
    Expected: post-fence new read misses; after reset and rewrite same VPN hits
    again.
    Oracle: independent CK-CLEAR global-sfence and reset-recovery rules.
    Completion: hit -> flush -> miss -> reset/rewrite -> hit sequence compared
    transaction by transaction.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = _leaf_entry(0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5)
    await _write(env, entry)

    response = await _read(env, 0, 0x12342)
    expected = _expected(env, [entry], 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert response.hit == 1 and response.ppn == 0x34565

    sfence_handle = env.issue_sfence(_global_sfence())
    await env.accept(sfence_handle, timeout_cycles=1)
    assert sfence_handle.accepted

    response = await _read(env, 0, 0x12342)
    sample_clear(
        "separate_after_miss" if response.hit == 0 else "unexpected_hit",
        "global_sfence",
        0,
    )
    expected = _expected(env, [], 0x12342)
    assert expected == {"hit": 0, "multi_hit": 0}
    env.check_response("M-CLEAR-MISS", expected=expected, response=response)

    await env.reset()
    env.set_context(satp_asid=3)
    await _write(env, entry)
    response = await _read(env, 1, 0x12342)
    sample_clear(
        "reset_rewrite_hit" if response.hit == 1 else "unexpected_miss",
        "reset_rewrite",
        1,
    )
    expected = _expected(env, [entry], 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    env.check_response("M-CLEAR-RECOVER", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 6 and report.delivered == 3


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-SAME")
async def test_same_edge_read_and_global_sfence(uca_tlbfa_dtlb_store_env):
    """S-CLEAR-SAME (M-CLEAR-SAME-HIST, M-CLEAR-SAME-AFTER).

    Stimulus: with a hit entry present, in one edge drive a same-VPN read and
    ordinary global sfence (rs1=rs2=1, hv=hg=0) together.
    Expected: same-edge read uses the sampled-edge history and returns the old
    hit; a new read issued after that fence edge misses.
    Oracle: sampled-history model and CK-CLEAR same-edge read rule.
    Completion: same-edge read result and post-fence new-read miss compared
    separately.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = _leaf_entry(0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5)
    await _write(env, entry)

    response = await _read(env, 0, 0x12342)
    expected = _expected(env, [entry], 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    assert response.hit == 1 and response.ppn == 0x34565

    sfence_handle = env.issue_sfence(_global_sfence())
    same_edge_read = env.issue_read(0, minimal_read_request(0x12342))
    await env.accept(same_edge_read, timeout_cycles=1)
    assert sfence_handle.accepted
    response = await env.receive(same_edge_read, timeout_cycles=1)
    sample_clear(
        "same_cycle_old_hit" if response.hit == 1 else "unexpected_miss",
        "global_sfence",
        0,
    )
    expected = _expected(env, [entry], 0x12342)
    assert expected == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    env.check_response("M-CLEAR-SAME-HIST", expected=expected, response=response)

    response = await _read(env, 1, 0x12342)
    sample_clear(
        "same_cycle_after_miss" if response.hit == 0 else "unexpected_hit",
        "global_sfence",
        1,
    )
    expected = _expected(env, [], 0x12342)
    assert expected == {"hit": 0, "multi_hit": 0}
    env.check_response("M-CLEAR-SAME-AFTER", expected=expected, response=response)

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 5 and report.delivered == 3


@pytest.mark.asyncio
@pytest.mark.scenario("S-WAY-BOUNDARY")
async def test_way_zero_and_way_47_boundary_touch(uca_tlbfa_dtlb_store_env):
    """S-WAY-BOUNDARY (M-WAY-0, M-WAY-47, M-WAY-TOUCH0, M-WAY-TOUCH47).

    Stimulus: write distinguishable entries to way 0 and way 47 (separate reset
    or non-conflicting labels), wait at least one edge, then read each; sample
    hit/ppn_0 and io_access_0/1_touch_ways_valid/bits on the hit response.
    Expected: both boundary ways read back correctly; single-hit touch valid=1
    with bits equal to 0 or 47 respectively; no out-of-range or wrong-way
    effect.
    Oracle: independent way-addressing model and CK-WAY.
    Completion: read hit and touch way number compared for both boundary ways.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry_way0 = _leaf_entry(0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5)
    entry_way47 = _leaf_entry(47, 0x20002, entry_ppn=0x8000, ppn_low_val=7)

    await _write(env, entry_way0)
    sample_way_write(0)
    response0 = await _read(env, 0, 0x12342)
    sample_way_read(0, response0.touch_valid, response0.touch_way, response0.hit)
    expected0 = _expected(env, [entry_way0], 0x12342)
    assert expected0 == {"hit": 1, "ppn": 0x34565, "multi_hit": 0}
    env.check_response("M-WAY-0", expected=expected0, response=response0)
    env.check_response(
        "M-WAY-TOUCH0",
        expected={"touch_valid": 1, "touch_way": 0},
        response=response0,
    )

    await _write(env, entry_way47)
    sample_way_write(47)
    response47 = await _read(env, 1, 0x20002)
    sample_way_read(1, response47.touch_valid, response47.touch_way, response47.hit)
    expected47 = _expected(env, [entry_way0, entry_way47], 0x20002)
    assert expected47 == {"hit": 1, "ppn": 0x40007, "multi_hit": 0}
    env.check_response("M-WAY-47", expected=expected47, response=response47)
    env.check_response(
        "M-WAY-TOUCH47",
        expected={"touch_valid": 1, "touch_way": 47},
        response=response47,
    )

    miss_response = await _read(env, 0, 0x12350)
    sample_way_read(
        0, miss_response.touch_valid, miss_response.touch_way, miss_response.hit
    )
    expected_miss = _expected(env, [entry_way0, entry_way47], 0x12350)
    assert expected_miss == {"hit": 0, "multi_hit": 0}
    assert miss_response.hit == 0 and miss_response.touch_valid == 0

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 5 and report.delivered == 3


@pytest.mark.asyncio
@pytest.mark.scenario("S-MULTIHIT-DUP")
async def test_duplicate_label_two_ways_multihit(uca_tlbfa_dtlb_store_env):
    """S-MULTIHIT-DUP (M-MULTIHIT-FLAG, M-MULTIHIT-HIT0, M-MULTIHIT-NOTRANSL).

    Stimulus: write two valid entries with identical matching tag/ASID/VMID/
    mode/permission but different PPNs into two different legal ways; issue a
    matching read.
    Expected: io_multiHit=1, conflict read hit=0, and response ppn_0 is not
    equal to either way's independent translation.
    Oracle: independent two-way match model and CK-MULTIHIT/CK-WAY.
    Completion: flag set, hit miss and neither-translation results compared
    separately.
    """

    env = uca_tlbfa_dtlb_store_env
    entry_a = _leaf_entry(0, 0x12342, entry_ppn=0x34560 >> 3, ppn_low_val=5)
    entry_b = _leaf_entry(1, 0x12342, entry_ppn=0x22222, ppn_low_val=1)
    entries = [entry_a, entry_b]
    ppn_a = expected_ppn_for_entry(entry_a, 0x12342)
    ppn_b = expected_ppn_for_entry(entry_b, 0x12342)
    assert (ppn_a, ppn_b) == (0x34565, 0x111111)

    for port in (0, 1):
        await env.reset()
        env.set_context(satp_asid=3)
        await _write(env, entry_a)
        await _write(env, entry_b)
        response = await _read(env, port, 0x12342)
        sample_multihit(
            response.multi_hit,
            response.hit,
            "neither_way"
            if response.ppn not in (ppn_a, ppn_b)
            else "matched_one_way",
            port,
        )
        expected = _expected(env, entries, 0x12342)
        assert expected == {"hit": 0, "multi_hit": 1}
        env.check_response(
            "M-MULTIHIT-FLAG", expected={"multi_hit": 1}, response=response
        )
        env.check_response("M-MULTIHIT-HIT0", expected={"hit": 0}, response=response)
        env.check(
            "M-MULTIHIT-NOTRANSL",
            expected=0,
            actual=int(response.ppn in (ppn_a, ppn_b)),
        )

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 6 and report.delivered == 2


@pytest.mark.asyncio
@pytest.mark.scenario("S-WAY-BOUNDARY")
async def test_way_middle_write_read_touch_coverage(uca_tlbfa_dtlb_store_env):
    """CK-WAY middle-way coverage supplement (way 24 write/read/touch).

    Stimulus: write a distinguishable entry to way 24 and read it back after
    at least one edge.
    Expected: hit with independent PPN and single-hit touch way 24.
    Oracle: independent way-addressing and PPN concatenation model.
    Completion: write, read and touch compared with bounded finish.
    """

    env = uca_tlbfa_dtlb_store_env
    await env.reset()
    env.set_context(satp_asid=3)
    entry = _leaf_entry(24, 0x40002, entry_ppn=0x5000, ppn_low_val=3)
    await _write(env, entry)
    sample_way_write(24)

    response = await _read(env, 0, 0x40002)
    sample_way_read(0, response.touch_valid, response.touch_way, response.hit)
    expected = _expected(env, [entry], 0x40002)
    assert expected == {"hit": 1, "ppn": 0x28003, "multi_hit": 0}
    env.local_check(
        "CK-WAY-MIDDLE",
        expected=(1, 0x28003, 1, 24),
        actual=(response.hit, response.ppn, response.touch_valid, response.touch_way),
    )

    report = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert report.ok and report.outstanding == 0 and report.quiet
    assert report.accepted == 2 and report.delivered == 1
