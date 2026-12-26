"""Scenario tests for the remaining active verification scenarios.

Each test drives legal stimulus through the public four-event transaction API
(issue_request -> wait_accept -> wait_response -> finish), compares the
contract-specified response against independent expected values through
ut_check, and samples the functional coverage model on the same real DUT
snapshot.  Expected values come only from
TlbStorageWrapper_1/component_spec.md and
docs/spec/verification/TlbStorageWrapper_1.md; they are never derived from
observed DUT output.
"""

import pytest

from suites.memblock.mmu.testbenches.wrapper_dtlb_load import coverage
from suites.memblock.mmu.testbenches.wrapper_dtlb_load.env.ucagent import READ_PORTS


async def _one_beat(env, *, reads=None, write=None, sfence=None, reset=0):
    """Issue one input beat, accept it, consume its response and settle."""
    handle = await env.issue_request(
        reads=reads, write=write, sfence=sfence, reset=reset
    )
    assert handle.state == "issued"
    acceptance = await env.wait_accept(handle)
    assert acceptance.active_ports == handle.active_ports
    response = await env.wait_response(handle)
    report = await env.finish()
    assert report.outstanding_issued == 0
    assert report.outstanding_accepted == 0
    return handle, acceptance, response


def _read(vpn, *, s2xlate=0, from_hw_prefetch=0):
    return {"vpn": vpn, "s2xlate": s2xlate, "fromHwPrefetch": from_hw_prefetch}


def _leaf_entry(
    vpn,
    *,
    asid=3,
    vmid=0,
    ppn_base=0x34560,
    subpage=2,
    ppn_low=5,
    perm_g=0,
    s2xlate=0,
):
    """Build a legal 4 KiB leaf (level=0, n=0) s1 write entry."""
    entry = {
        "s2xlate": s2xlate,
        "s1_entry_tag": (vpn >> 3) & ((1 << 35) - 1),
        "s1_entry_asid": asid,
        "s1_entry_vmid": vmid,
        "s1_entry_level": 0,
        "s1_entry_n": 0,
        "s1_entry_v": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_perm_g": perm_g,
        "s1_entry_ppn": ppn_base >> 3,
    }
    entry[f"s1_valididx_{subpage}"] = 1
    entry[f"s1_ppn_low_{subpage}"] = ppn_low
    return entry


def _superpage_entry(*, tag, level, asid=3, ppn_base, n=0):
    """Build a legal aligned superpage (level 1/2/3) or N=1 s1 write entry."""
    entry = {
        "s2xlate": 0,
        "s1_entry_tag": tag,
        "s1_entry_asid": asid,
        "s1_entry_vmid": 0,
        "s1_entry_level": level,
        "s1_entry_n": n,
        "s1_entry_v": 1,
        "s1_entry_perm_r": 1,
        "s1_entry_perm_a": 1,
        "s1_entry_ppn": ppn_base >> 3,
    }
    for k in range(8):
        entry[f"s1_valididx_{k}"] = 1
    return entry


@pytest.mark.api
@pytest.mark.scenario("S-ID-ASID")
@pytest.mark.asyncio
async def test_scenario_id_asid_match_miss_restore(uca_wrapper_dtlb_load_env, ut_check):
    """Non-global s1 entry: ASID single change misses, restore hits."""
    env = uca_wrapper_dtlb_load_env
    vpn = 0x12342
    asid = 3
    ppn_base = 0x34560
    expected_ppn = ppn_base | 5
    entry = _leaf_entry(vpn, asid=asid, ppn_base=ppn_base, ppn_low=5, subpage=2)
    env.set_context(satp_asid=asid)
    await env.reset()
    await env.write(entry)

    _, _, r_hit = await _one_beat(env, reads={0: _read(vpn)})
    assert r_hit.hit(0) == 1
    assert r_hit.field(0, "ppn_0") == expected_ppn
    coverage.sample_id("non_global_asid_hit", r_hit.hit(0))

    env.set_context(satp_asid=4)
    _, _, r_miss = await _one_beat(env, reads={0: _read(vpn)})
    env.check_response("M-ID-ASID-MISS", r_miss, {0: {"hit": 0}})
    coverage.sample_id("non_global_asid_miss", r_miss.hit(0))

    env.set_context(satp_asid=asid)
    _, _, r_restore = await _one_beat(env, reads={0: _read(vpn)})
    env.check_response(
        "M-ID-ASID-RESTORE", r_restore, {0: {"hit": 1, "ppn_0": expected_ppn}}
    )
    coverage.sample_id("non_global_asid_restore", r_restore.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-ID-VMID")
@pytest.mark.asyncio
async def test_scenario_id_vmid_match_miss_restore(uca_wrapper_dtlb_load_env, ut_check):
    """Non-zero s2xlate entry: VMID single change misses, restore hits."""
    env = uca_wrapper_dtlb_load_env
    vpn = 0x12342
    vmid = 7
    vsatp_asid = 5
    ppn_base = 0x34560
    expected_ppn = ppn_base | 5
    entry = _leaf_entry(
        vpn,
        asid=vsatp_asid,
        vmid=vmid,
        s2xlate=1,
        ppn_base=ppn_base,
        ppn_low=5,
        subpage=2,
    )
    env.set_context(vsatp_asid=vsatp_asid, hgatp_vmid=vmid)
    await env.reset()
    await env.write(entry)

    _, _, r_hit = await _one_beat(env, reads={0: _read(vpn, s2xlate=1)})
    assert r_hit.hit(0) == 1
    assert r_hit.field(0, "ppn_0") == expected_ppn
    coverage.sample_id("non_global_vmid_hit", r_hit.hit(0))

    env.set_context(hgatp_vmid=8)
    _, _, r_miss = await _one_beat(env, reads={0: _read(vpn, s2xlate=1)})
    env.check_response("M-ID-VMID-MISS", r_miss, {0: {"hit": 0}})
    coverage.sample_id("non_global_vmid_miss", r_miss.hit(0))

    env.set_context(hgatp_vmid=vmid)
    _, _, r_restore = await _one_beat(env, reads={0: _read(vpn, s2xlate=1)})
    env.check_response(
        "M-ID-VMID-RESTORE", r_restore, {0: {"hit": 1, "ppn_0": expected_ppn}}
    )
    coverage.sample_id("non_global_vmid_restore", r_restore.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-ID-GLOBAL")
@pytest.mark.asyncio
async def test_scenario_id_global_asid_exempt_vmid_checked(uca_wrapper_dtlb_load_env, ut_check):
    """Global entry exempts ASID but non-zero s2xlate still checks VMID."""
    env = uca_wrapper_dtlb_load_env
    vpn = 0x12342
    ppn_base = 0x34560
    expected_ppn = ppn_base | 5

    entry_g = _leaf_entry(
        vpn, asid=3, perm_g=1, ppn_base=ppn_base, ppn_low=5, subpage=2
    )
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry_g)
    _, _, r_hit0 = await _one_beat(env, reads={0: _read(vpn)})
    assert r_hit0.hit(0) == 1
    assert r_hit0.field(0, "ppn_0") == expected_ppn

    env.set_context(satp_asid=4)
    _, _, r_exempt = await _one_beat(env, reads={0: _read(vpn)})
    env.check_response(
        "M-ID-GLOBAL-ASID-EXEMPT",
        r_exempt,
        {0: {"hit": 1, "ppn_0": expected_ppn}},
    )
    coverage.sample_id("global_asid_exempt_hit", r_exempt.hit(0))

    vmid = 7
    vsatp_asid = 5
    entry_g2 = _leaf_entry(
        vpn,
        asid=vsatp_asid,
        vmid=vmid,
        perm_g=1,
        s2xlate=1,
        ppn_base=ppn_base,
        ppn_low=5,
        subpage=2,
    )
    env.set_context(vsatp_asid=vsatp_asid, hgatp_vmid=vmid)
    await env.reset()
    await env.write(entry_g2)
    _, _, r_vhit = await _one_beat(env, reads={0: _read(vpn, s2xlate=1)})
    assert r_vhit.hit(0) == 1
    assert r_vhit.field(0, "ppn_0") == expected_ppn
    coverage.sample_id("global_vmid_hit", r_vhit.hit(0))

    env.set_context(hgatp_vmid=8)
    _, _, r_vmiss = await _one_beat(env, reads={0: _read(vpn, s2xlate=1)})
    env.check_response("M-ID-GLOBAL-VMID-CHECK", r_vmiss, {0: {"hit": 0}})
    coverage.sample_id("global_vmid_miss", r_vmiss.hit(0))

    env.set_context(hgatp_vmid=vmid)
    _, _, r_vrestore = await _one_beat(env, reads={0: _read(vpn, s2xlate=1)})
    assert r_vrestore.hit(0) == 1
    assert r_vrestore.field(0, "ppn_0") == expected_ppn
    coverage.sample_id("global_vmid_restore", r_vrestore.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-PAGE-L1")
@pytest.mark.asyncio
async def test_scenario_page_level1_boundary_and_last_page(uca_wrapper_dtlb_load_env, ut_check):
    """Level 1 superpage: low 9 PPN bits from read VPN; adjacent page misses."""
    env = uca_wrapper_dtlb_load_env
    base_vpn = 0x12000
    base_ppn = 0x34000
    entry = _superpage_entry(
        tag=base_vpn >> 3, level=1, asid=3, ppn_base=base_ppn
    )
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry)

    vpn_in = base_vpn | 0x0AB
    _, _, r_in = await _one_beat(env, reads={0: _read(vpn_in)})
    env.check_response(
        "M-PAGE-L1-HIT",
        r_in,
        {0: {"hit": 1, "ppn_0": base_ppn | (vpn_in & 0x1FF)}},
    )
    coverage.sample_page("l1_in", r_in.hit(0))

    vpn_last = base_vpn | 0x1FF
    _, _, r_last = await _one_beat(env, reads={0: _read(vpn_last)})
    env.check_response(
        "M-PAGE-L1-LAST", r_last, {0: {"hit": 1, "ppn_0": base_ppn | 0x1FF}}
    )
    coverage.sample_page("l1_last", r_last.hit(0))

    vpn_adj = base_vpn | 0x200
    _, _, r_adj = await _one_beat(env, reads={0: _read(vpn_adj)})
    env.check_response("M-PAGE-L1-ADJ", r_adj, {0: {"hit": 0}})
    coverage.sample_page("l1_adj", r_adj.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-PAGE-L2")
@pytest.mark.asyncio
async def test_scenario_page_level2_boundary_and_last_page(uca_wrapper_dtlb_load_env, ut_check):
    """Level 2 superpage: low 18 PPN bits from read VPN; adjacent page misses."""
    env = uca_wrapper_dtlb_load_env
    base_vpn = 0x400000
    base_ppn = 0x40000
    entry = _superpage_entry(
        tag=base_vpn >> 3, level=2, asid=3, ppn_base=base_ppn
    )
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry)

    vpn_in = base_vpn | 0x12345
    _, _, r_in = await _one_beat(env, reads={0: _read(vpn_in)})
    env.check_response(
        "M-PAGE-L2-HIT",
        r_in,
        {0: {"hit": 1, "ppn_0": base_ppn | (vpn_in & 0x3FFFF)}},
    )
    coverage.sample_page("l2_in", r_in.hit(0))

    vpn_last = base_vpn | 0x3FFFF
    _, _, r_last = await _one_beat(env, reads={0: _read(vpn_last)})
    env.check_response(
        "M-PAGE-L2-LAST", r_last, {0: {"hit": 1, "ppn_0": base_ppn | 0x3FFFF}}
    )
    coverage.sample_page("l2_last", r_last.hit(0))

    vpn_adj = base_vpn | 0x40000
    _, _, r_adj = await _one_beat(env, reads={0: _read(vpn_adj)})
    env.check_response("M-PAGE-L2-ADJ", r_adj, {0: {"hit": 0}})
    coverage.sample_page("l2_adj", r_adj.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-CLEAR-SEPARATE")
@pytest.mark.asyncio
async def test_scenario_clear_separate_sfence_old_hit_new_miss(uca_wrapper_dtlb_load_env, ut_check):
    """Normal global sfence clears entries; old read hit, post-fence read miss."""
    env = uca_wrapper_dtlb_load_env
    vpn = 0x12342
    ppn_base = 0x34560
    entry = _leaf_entry(vpn, asid=3, ppn_base=ppn_base, ppn_low=5, subpage=2)
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry)

    _, _, r_old = await _one_beat(env, reads={0: _read(vpn)})
    env.check_response(
        "M-CLEAR-OLD-HIT", r_old, {0: {"hit": 1, "ppn_0": ppn_base | 5}}
    )
    coverage.sample_clear("old_read_hit", r_old.hit(0))

    await env.sfence()

    _, _, r_new = await _one_beat(env, reads={0: _read(vpn)})
    env.check_response("M-CLEAR-NEW-MISS", r_new, {0: {"hit": 0}})
    coverage.sample_clear("post_fence_new_miss", r_new.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-CLEAR-RESET-RECOVER")
@pytest.mark.asyncio
async def test_scenario_clear_reset_clears_and_rewrite_recovers(uca_wrapper_dtlb_load_env, ut_check):
    """Reset clears the table; rewriting the entry restores a hit."""
    env = uca_wrapper_dtlb_load_env
    vpn = 0x12342
    ppn_base = 0x34560
    entry = _leaf_entry(vpn, asid=3, ppn_base=ppn_base, ppn_low=5, subpage=2)
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry)

    _, _, r_hit = await _one_beat(env, reads={0: _read(vpn)})
    assert r_hit.hit(0) == 1
    assert r_hit.field(0, "ppn_0") == ppn_base | 5

    await env.sfence()
    _, _, r_fmiss = await _one_beat(env, reads={0: _read(vpn)})
    assert r_fmiss.hit(0) == 0

    await env.reset()
    _, _, r_rmiss = await _one_beat(env, reads={0: _read(vpn)})
    env.check_response("M-CLEAR-RESET-CLEAR", r_rmiss, {0: {"hit": 0}})
    coverage.sample_clear("reset_clear_miss", r_rmiss.hit(0))

    await env.write(entry)
    _, _, r_rhit = await _one_beat(env, reads={0: _read(vpn)})
    env.check_response(
        "M-CLEAR-RESET-REWRITE",
        r_rhit,
        {0: {"hit": 1, "ppn_0": ppn_base | 5}},
    )
    coverage.sample_clear("reset_rewrite_hit", r_rhit.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-COLLISION-NOBYPASS")
@pytest.mark.asyncio
async def test_scenario_collision_same_edge_no_bypass_then_visible(uca_wrapper_dtlb_load_env, ut_check):
    """Same-edge write/read of a new key misses; next read sees the new key."""
    env = uca_wrapper_dtlb_load_env
    vpn_b = 0x12342
    ppn_base = 0x34560
    entry_b = _leaf_entry(vpn_b, asid=3, ppn_base=ppn_base, ppn_low=5, subpage=2)
    env.set_context(satp_asid=3)
    await env.reset()

    _, _, r_coll = await _one_beat(
        env, reads={0: _read(vpn_b)}, write=entry_b
    )
    env.check_response("M-COLLISION-NOBYPASS", r_coll, {0: {"hit": 0}})
    coverage.sample_collision("nobypass_new_miss", r_coll.hit(0))

    _, _, r_next = await _one_beat(env, reads={0: _read(vpn_b)})
    env.check_response(
        "M-COLLISION-NEXT-NEW",
        r_next,
        {0: {"hit": 1, "ppn_0": ppn_base | 5}},
    )
    coverage.sample_collision("next_new_visible", r_next.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-COLLISION-SAME")
@pytest.mark.asyncio
async def test_scenario_collision_same_way_old_target_excluded(uca_wrapper_dtlb_load_env, ut_check):
    """Same-way collision excludes the old target that beat; next read hits B."""
    env = uca_wrapper_dtlb_load_env
    vpn_a = 0x12342
    ppn_a_base = 0x34560
    vpn_b = 0x12442
    ppn_b_base = 0x45670
    entry_a = _leaf_entry(
        vpn_a, asid=3, ppn_base=ppn_a_base, ppn_low=5, subpage=2
    )
    entry_b = _leaf_entry(
        vpn_b, asid=3, ppn_base=ppn_b_base, ppn_low=3, subpage=2
    )
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry_a)

    _, _, r_coll = await _one_beat(
        env, reads={0: _read(vpn_a)}, write=entry_b
    )
    env.check_response("M-COLLISION-OLDMASK", r_coll, {0: {"hit": 0}})
    coverage.sample_collision("sameway_old_excluded", r_coll.hit(0))

    _, _, r_next = await _one_beat(env, reads={0: _read(vpn_b)})
    env.check_response(
        "M-COLLISION-SAME-NEXT-NEW",
        r_next,
        {0: {"hit": 1, "ppn_0": ppn_b_base | 3}},
    )
    coverage.sample_collision("next_new_visible", r_next.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-COLLISION-CROSS")
@pytest.mark.asyncio
async def test_scenario_collision_different_way_and_cross_port(uca_wrapper_dtlb_load_env, ut_check):
    """Different-way collision keeps A/C hits; next read sees B."""
    env = uca_wrapper_dtlb_load_env
    vpn_a = 0x12342
    ppn_a_base = 0x34560
    vpn_c = 0x12442
    ppn_c_base = 0x45670
    vpn_b = 0x12542
    ppn_b_base = 0x56780
    entry_a = _leaf_entry(
        vpn_a, asid=3, ppn_base=ppn_a_base, ppn_low=5, subpage=2
    )
    entry_c = _leaf_entry(
        vpn_c, asid=3, ppn_base=ppn_c_base, ppn_low=3, subpage=2
    )
    entry_b = _leaf_entry(
        vpn_b, asid=3, ppn_base=ppn_b_base, ppn_low=1, subpage=2
    )
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry_a)
    await _one_beat(env, reads=None)
    await env.write(entry_c)
    await _one_beat(env, reads=None)

    reads = {0: _read(vpn_a), 1: _read(vpn_c)}
    _, _, r_coll = await _one_beat(env, reads=reads, write=entry_b)
    env.check_response(
        "M-COLLISION-DIFFWAY",
        r_coll,
        {0: {"hit": 1, "ppn_0": ppn_a_base | 5}},
    )
    env.check_response(
        "M-COLLISION-CROSSPORT",
        r_coll,
        {1: {"hit": 1, "ppn_0": ppn_c_base | 3}},
    )
    coverage.sample_collision("diffway_old_hit", r_coll.hit(0))
    coverage.sample_collision("crossport_other_hit", r_coll.hit(1))

    _, _, r_next = await _one_beat(env, reads={0: _read(vpn_b)})
    env.check_response(
        "M-COLLISION-DIFFWAY",
        r_next,
        {0: {"hit": 1, "ppn_0": ppn_b_base | 1}},
    )
    coverage.sample_collision("next_new_visible", r_next.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-PAGE-L3")
@pytest.mark.asyncio
async def test_scenario_page_level3_boundary_and_last_page(uca_wrapper_dtlb_load_env, ut_check):
    """Level 3 superpage: low 27 PPN bits from read VPN; adjacent page misses."""
    env = uca_wrapper_dtlb_load_env
    base_vpn = 0x8000000
    base_ppn = 0x8000000
    entry = _superpage_entry(
        tag=base_vpn >> 3, level=3, asid=3, ppn_base=base_ppn
    )
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry)

    vpn_in = base_vpn | 0x01234567
    _, _, r_in = await _one_beat(env, reads={0: _read(vpn_in)})
    env.check_response(
        "M-PAGE-L3-HIT",
        r_in,
        {0: {"hit": 1, "ppn_0": base_ppn | (vpn_in & 0x7FFFFFF)}},
    )
    coverage.sample_page("l3_in", r_in.hit(0))

    vpn_last = base_vpn | 0x7FFFFFF
    _, _, r_last = await _one_beat(env, reads={0: _read(vpn_last)})
    env.check_response(
        "M-PAGE-L3-LAST",
        r_last,
        {0: {"hit": 1, "ppn_0": base_ppn | 0x7FFFFFF}},
    )
    coverage.sample_page("l3_last", r_last.hit(0))

    vpn_adj = base_vpn + (1 << 27)
    _, _, r_adj = await _one_beat(env, reads={0: _read(vpn_adj)})
    env.check_response("M-PAGE-L3-ADJ", r_adj, {0: {"hit": 0}})
    coverage.sample_page("l3_adj", r_adj.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-PAGE-N1")
@pytest.mark.asyncio
async def test_scenario_page_n1_low_four_bits_and_boundary(uca_wrapper_dtlb_load_env, ut_check):
    """N=1 zero-level: low 4 PPN bits from read VPN; bit 4 change misses."""
    env = uca_wrapper_dtlb_load_env
    base_vpn = 0x12340
    base_ppn = 0x34560
    entry = _superpage_entry(
        tag=base_vpn >> 3, level=0, asid=3, ppn_base=base_ppn, n=1
    )
    env.set_context(satp_asid=3)
    await env.reset()
    await env.write(entry)

    vpn_in = base_vpn | 0xC
    _, _, r_in = await _one_beat(env, reads={0: _read(vpn_in)})
    env.check_response(
        "M-PAGE-N1-HIT",
        r_in,
        {0: {"hit": 1, "ppn_0": base_ppn | (vpn_in & 0xF)}},
    )
    coverage.sample_page("n1_in", r_in.hit(0))

    vpn_adj = base_vpn | 0x10
    _, _, r_adj = await _one_beat(env, reads={0: _read(vpn_adj)})
    env.check_response("M-PAGE-N1-ADJ", r_adj, {0: {"hit": 0}})
    coverage.sample_page("n1_adj", r_adj.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-REPLACE-INTERVAL")
@pytest.mark.asyncio
async def test_scenario_replace_interval_writes_reread(uca_wrapper_dtlb_load_env, ut_check):
    """Interval writes A then B: both reread hit; A-after-B only recorded."""
    env = uca_wrapper_dtlb_load_env
    vpn_a = 0x12342
    ppn_a_base = 0x34560
    vpn_b = 0x12442
    ppn_b_base = 0x45670
    entry_a = _leaf_entry(
        vpn_a, asid=3, ppn_base=ppn_a_base, ppn_low=5, subpage=2
    )
    entry_b = _leaf_entry(
        vpn_b, asid=3, ppn_base=ppn_b_base, ppn_low=3, subpage=2
    )
    env.set_context(satp_asid=3)
    await env.reset()

    await env.write(entry_a)
    await _one_beat(env, reads=None)
    _, _, r_a = await _one_beat(env, reads={0: _read(vpn_a)})
    env.check_response(
        "M-REPLACE-INTERVAL-A",
        r_a,
        {0: {"hit": 1, "ppn_0": ppn_a_base | 5}},
    )
    coverage.sample_replace("interval_a_hit", "spaced", r_a.hit(0))

    await env.write(entry_b)
    await _one_beat(env, reads=None)
    _, _, r_b = await _one_beat(env, reads={0: _read(vpn_b)})
    env.check_response(
        "M-REPLACE-INTERVAL-B",
        r_b,
        {0: {"hit": 1, "ppn_0": ppn_b_base | 3}},
    )
    coverage.sample_replace("interval_b_hit", "spaced", r_b.hit(0))

    _, _, r_coex = await _one_beat(env, reads={0: _read(vpn_a)})
    coexist_hit = r_coex.hit(0)


@pytest.mark.api
@pytest.mark.scenario("S-REPLACE-CONSEC")
@pytest.mark.asyncio
async def test_scenario_replace_consecutive_writes_last_key_queryable(uca_wrapper_dtlb_load_env, ut_check):
    """Consecutive writes C then D: last written D is queryable; C recorded."""
    env = uca_wrapper_dtlb_load_env
    vpn_c = 0x12342
    ppn_c_base = 0x34560
    vpn_d = 0x12442
    ppn_d_base = 0x45670
    entry_c = _leaf_entry(
        vpn_c, asid=3, ppn_base=ppn_c_base, ppn_low=5, subpage=2
    )
    entry_d = _leaf_entry(
        vpn_d, asid=3, ppn_base=ppn_d_base, ppn_low=3, subpage=2
    )
    env.set_context(satp_asid=3)
    await env.reset()

    await env.write(entry_c)
    await env.write(entry_d)
    await _one_beat(env, reads=None)

    _, _, r_c = await _one_beat(env, reads={0: _read(vpn_c)})
    c_hit = r_c.hit(0)

    _, _, r_d = await _one_beat(env, reads={0: _read(vpn_d)})
    env.check_response(
        "M-REPLACE-CONSEC-LAST",
        r_d,
        {0: {"hit": 1, "ppn_0": ppn_d_base | 3}},
    )
    coverage.sample_replace("consec_last_hit", "consecutive", r_d.hit(0))


@pytest.mark.api
@pytest.mark.scenario("S-REPLACE-FULL")
@pytest.mark.asyncio
async def test_scenario_replace_full_table_last_key_queryable(uca_wrapper_dtlb_load_env, ut_check):
    """Fill 48 interval writes then replacement writes; last key always queryable."""
    env = uca_wrapper_dtlb_load_env
    env.set_context(satp_asid=3)
    await env.reset()

    def key(index):
        vpn = 0x10000 + (index << 3) + 2
        ppn_base = 0x40000 + (index << 3)
        return vpn, ppn_base, _leaf_entry(
            vpn, asid=3, ppn_base=ppn_base, ppn_low=5, subpage=2
        )

    for i in range(48):
        _, _, entry = key(i)
        await env.write(entry)
        await _one_beat(env, reads=None)

    vpn_47, ppn_47_base, _ = key(47)
    _, _, r_fill = await _one_beat(env, reads={0: _read(vpn_47)})
    env.check_response(
        "M-REPLACE-FULL-LAST",
        r_fill,
        {0: {"hit": 1, "ppn_0": ppn_47_base | 5}},
    )
    coverage.sample_replace("full_fill_48", "spaced", r_fill.hit(0))

    for i in range(48, 52):
        vpn_i, ppn_i_base, entry_i = key(i)
        await env.write(entry_i)
        await _one_beat(env, reads=None)
        _, _, r_i = await _one_beat(env, reads={0: _read(vpn_i)})
        env.check_response(
            "M-REPLACE-FULL-LAST",
            r_i,
            {0: {"hit": 1, "ppn_0": ppn_i_base | 5}},
        )
        coverage.sample_replace("full_last_hit", "spaced", r_i.hit(0))
