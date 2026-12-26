"""P-LOOKUP address scenarios (FC-MAP-ADDR) on the real TLB_1 DUT.

Each test drives legal requests / same-cycle PTW returns or pre-loaded table
entries through ``TLB1Env`` and compares the response-cycle fields against
the independent oracle in ``suites.memblock.mmu.testbenches.dtlb_load.model``.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h

LANE0 = 0

ADDR_FIELDS = {
    "resp_bits_paddr_0": "paddr_0",
    "resp_bits_pbmt_0": "pbmt_0",
}
HIT_FIELDS = {
    "resp_bits_paddr_0": "paddr_0",
    "resp_bits_pbmt_0": "pbmt_0",
    "resp_bits_miss": "miss",
    "resp_bits_fastMiss": "fastMiss",
}
MISS_FIELDS = {
    "resp_bits_miss": "miss",
    "resp_bits_fastMiss": "fastMiss",
}
GPADDR_FIELDS = {
    "resp_bits_gpaddr_0": "gpaddr_0",
    "resp_bits_miss": "miss",
}


def exp_fields(ev, field_map):
    return {resp_key: ev[ev_key] for resp_key, ev_key in field_map.items()}


def actual_fields(env, record, lane, field_map):
    return h.response_map(env, record, lane, tuple(field_map))


@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-TABLE")
async def test_addr_table(uca_dtlb_load_env, ut_check):
    """Table hit splices the entry PPN with request vaddr[11:0]; tag/ASID
    mismatches miss without reusing stale data."""
    env = uca_dtlb_load_env
    ctx = model.make_context(
        satp_mode=8, satp_asid=0x12, priv_dmode=0,
    )
    await h.configure(env, ctx)
    entries = []

    vaddr = 0x0000_1234_5678
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0ABC_DE00 | (vpn & 0x7)
    entry = h.make_entry(
        vaddr, ppn, s2xlate=0, s1_pbmt=1, asid=0x12, g=0, s1_u=1,
    )
    await h.write_entry(env, ctx, entries, entry)

    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    record, ev = await h.query_cycle_tracked(env, ctx, entries, req, ret=None)
    assert ev["table_hit"] is True, "oracle setup: table entry should match"
    ut_check(
        "M-ADDR-TABLE-HIT",
        expected=exp_fields(ev, HIT_FIELDS),
        actual=actual_fields(env, record, LANE0, HIT_FIELDS),
    )

    # Tag mismatch: a different page must not reuse the stored entry.
    vaddr2 = vaddr ^ 0x0000_0002_0000
    req2 = model.make_request(lane=LANE0, vaddr=vaddr2, fullva=vaddr2, cmd=0)
    rec2, ev2 = await h.query_cycle_tracked(env, ctx, entries, req2, ret=None)
    assert ev2["table_hit"] is False

    # Context (ASID) mismatch: same page with another ASID must miss.
    ctx_asid = dict(ctx)
    ctx_asid["satp_asid"] = 0x13
    await h.switch_context(env, ctx_asid)
    req3 = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    rec3, ev3 = await h.query_cycle_tracked(
        env, ctx_asid, entries, req3, ret=None)
    assert ev3["table_hit"] is False

    observed = {
        "tag_mismatch": actual_fields(env, rec2, LANE0, MISS_FIELDS),
        "asid_mismatch": actual_fields(env, rec3, LANE0, MISS_FIELDS),
    }
    expected = {
        "tag_mismatch": exp_fields(ev2, MISS_FIELDS),
        "asid_mismatch": exp_fields(ev3, MISS_FIELDS),
    }
    ut_check("M-ADDR-TAG-MISMATCH", expected=expected, actual=observed)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-BYPASS")
async def test_addr_bypass(uca_dtlb_load_env, ut_check):
    """Same-cycle Return bypass on an empty table, priority over a table hit,
    mismatch rejection and reset clearing of bypass qualification."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)

    # --- M-ADDR-BYPASS-EMPTY ---
    await h.configure(env, ctx)
    entries = []
    vaddr = 0x0000_2468_ACE0 | 0x123
    vpn = (vaddr >> 12) & model.mask(38)
    ppn_b = 0x0000_0001_2340 | (vpn & 0x7)
    ret_b = h.make_entry(vaddr, ppn_b, s2xlate=0, s1_pbmt=2, asid=0x12)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    rec, ev = await h.query_cycle_tracked(env, ctx, entries, req, ret=ret_b)
    assert ev["bypass_hit"] is True
    ut_check(
        "M-ADDR-BYPASS-EMPTY",
        expected=exp_fields(ev, HIT_FIELDS),
        actual=actual_fields(env, rec, LANE0, HIT_FIELDS),
    )

    # --- M-ADDR-BYPASS-PRIORITY ---
    await h.configure(env, ctx)
    entries = []
    vaddr = 0x0000_3000_1000 | 0x045
    vpn = (vaddr >> 12) & model.mask(38)
    ppn_a = 0x0000_000A_0000 | (vpn & 0x7)
    ppn_b = 0x0000_000B_0000 | (vpn & 0x7)
    entry_a = h.make_entry(vaddr, ppn_a, s2xlate=0, s1_pbmt=0, asid=0x12)
    await h.write_entry(env, ctx, entries, entry_a)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    rec_a, ev_a = await h.query_cycle_tracked(env, ctx, entries, req, ret=None)
    assert ev_a["table_hit"] is True and ev_a["bypass_hit"] is False
    ret_b = h.make_entry(vaddr, ppn_b, s2xlate=0, s1_pbmt=1, asid=0x12)
    rec_b, ev_b = await h.query_cycle_tracked(env, ctx, entries, req, ret=ret_b)
    assert ev_b["bypass_hit"] is True
    ut_check(
        "M-ADDR-BYPASS-PRIORITY",
        expected={
            "table_only": exp_fields(ev_a, HIT_FIELDS),
            "bypass_wins": exp_fields(ev_b, HIT_FIELDS),
        },
        actual={
            "table_only": actual_fields(env, rec_a, LANE0, HIT_FIELDS),
            "bypass_wins": actual_fields(env, rec_b, LANE0, HIT_FIELDS),
        },
    )

    # --- M-ADDR-BYPASS-MISMATCH ---
    mismatch_expected = {}
    mismatch_actual = {}
    vaddr = 0x0000_4000_2000 | 0x0AB
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_000C_0000 | (vpn & 0x7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)

    # type mismatch
    await h.configure(env, ctx)
    entries = []
    ret = h.make_entry(vaddr, ppn, s2xlate=1, asid=0x12)
    rec_t, ev_t = await h.query_cycle_tracked(env, ctx, entries, req, ret=ret)
    assert ev_t["bypass_hit"] is False
    mismatch_expected["type"] = exp_fields(ev_t, MISS_FIELDS)
    mismatch_actual["type"] = actual_fields(env, rec_t, LANE0, MISS_FIELDS)

    # ASID mismatch
    await h.configure(env, ctx)
    entries = []
    ret = h.make_entry(vaddr, ppn, s2xlate=0, asid=0x99)
    rec_a, ev_a = await h.query_cycle_tracked(env, ctx, entries, req, ret=ret)
    assert ev_a["bypass_hit"] is False
    mismatch_expected["asid"] = exp_fields(ev_a, MISS_FIELDS)
    mismatch_actual["asid"] = actual_fields(env, rec_a, LANE0, MISS_FIELDS)

    # level-0 subpage tag mismatch
    await h.configure(env, ctx)
    entries = []
    ret = h.make_entry(vaddr, ppn, s2xlate=0, asid=0x12)
    ret["s1_tag"] ^= 0x3F
    rec_s, ev_s = await h.query_cycle_tracked(env, ctx, entries, req, ret=ret)
    assert ev_s["bypass_hit"] is False
    mismatch_expected["subpage"] = exp_fields(ev_s, MISS_FIELDS)
    mismatch_actual["subpage"] = actual_fields(env, rec_s, LANE0, MISS_FIELDS)

    # subpage valididx not set (translate type 0, level 0, n=0)
    await h.configure(env, ctx)
    entries = []
    ret = h.make_entry(vaddr, ppn, s2xlate=0, asid=0x12)
    ret["s1_valididx"] = 0
    rec_v, ev_v = await h.query_cycle_tracked(env, ctx, entries, req, ret=ret)
    assert ev_v["bypass_hit"] is False
    mismatch_expected["valididx"] = exp_fields(ev_v, MISS_FIELDS)
    mismatch_actual["valididx"] = actual_fields(env, rec_v, LANE0, MISS_FIELDS)

    # VMID mismatch under only-stage-2 path
    ctx_s2 = model.make_context(
        hgatp_mode=8, hgatp_vmid=0x5, priv_virt=1, priv_dmode=0,
    )
    await h.configure(env, ctx_s2)
    entries = []
    ret = h.make_entry(vaddr, ppn, s2xlate=2, vmid=0x6)
    rec_m, ev_m = await h.query_cycle_tracked(
        env, ctx_s2, entries, req, ret=ret)
    assert ev_m["bypass_hit"] is False
    mismatch_expected["vmid"] = exp_fields(ev_m, MISS_FIELDS)
    mismatch_actual["vmid"] = actual_fields(env, rec_m, LANE0, MISS_FIELDS)

    ut_check(
        "M-ADDR-BYPASS-MISMATCH",
        expected=mismatch_expected,
        actual=mismatch_actual,
    )

    # --- M-ADDR-BYPASS-RESET ---
    await h.configure(env, ctx)
    entries = []
    vaddr = 0x0000_5000_3000 | 0x0CD
    vpn = (vaddr >> 12) & model.mask(38)
    ppn_b = 0x0000_000D_0000 | (vpn & 0x7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret_b = h.make_entry(vaddr, ppn_b, s2xlate=0, asid=0x12)
    rec_hit, ev_hit = await h.query_cycle_tracked(
        env, ctx, entries, req, ret=ret_b)
    assert ev_hit["bypass_hit"] is True

    # Async reset between edges clears bypass qualification and table valid.
    await env.assert_reset_between_edges()
    entries.clear()
    await env.release_reset_between_edges()
    await env.idle(2)
    req_after = model.make_request(
        lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    rec_after, ev_after = await h.query_cycle_tracked(
        env, ctx, entries, req_after, ret=None)
    assert ev_after["bypass_hit"] is False
    ut_check(
        "M-ADDR-BYPASS-RESET",
        expected={
            "before_reset": exp_fields(ev_hit, HIT_FIELDS),
            "after_reset": exp_fields(ev_after, MISS_FIELDS),
        },
        actual={
            "before_reset": actual_fields(env, rec_hit, LANE0, HIT_FIELDS),
            "after_reset": actual_fields(env, rec_after, LANE0, MISS_FIELDS),
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-MODE")
async def test_addr_mode(uca_dtlb_load_env, ut_check):
    """Translation path selection, PBMT priority and translation-off rules."""
    env = uca_dtlb_load_env
    ctx_normal = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    ctx_s1 = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, priv_virt=1, priv_dmode=0)
    ctx_s2 = model.make_context(
        hgatp_mode=8, hgatp_vmid=0x7, priv_virt=1, priv_dmode=0)
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    ctx_off = model.make_context(satp_mode=0, priv_dmode=0)

    await h.configure(env, ctx_normal)
    entries = []

    path_expected = {}
    path_actual = {}
    pbmt_expected = {}
    pbmt_actual = {}

    def sample_entry(vaddr, ppn, s2xlate, **kw):
        base_vpn = (vaddr >> 12) & model.mask(38)
        return h.make_entry(
            vaddr, ppn | (base_vpn & 0x7), s2xlate=s2xlate,
            asid=kw.get("asid", 0x12), vmid=kw.get("vmid", 0),
            s1_pbmt=kw.get("s1_pbmt", 0), s2_pbmt=kw.get("s2_pbmt", 0),
            g=kw.get("g", 0),
        )

    # Normal translation path.
    vaddr = 0x0000_1000_0100 | 0x011
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0011_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(vaddr, ppn, 0)
    rec, ev = await h.query_cycle_tracked(env, ctx_normal, entries, req, ret)
    path_expected["normal"] = exp_fields(ev, HIT_FIELDS)
    path_actual["normal"] = actual_fields(env, rec, LANE0, HIT_FIELDS)

    # PBMT normal: s1_pbmt wins.
    vaddr = 0x0000_1000_0200 | 0x022
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0012_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(vaddr, ppn, 0, s1_pbmt=1, s2_pbmt=3)
    rec, ev = await h.query_cycle_tracked(env, ctx_normal, entries, req, ret)
    pbmt_expected["normal"] = {"resp_bits_pbmt_0": ev["pbmt_0"]}
    pbmt_actual["normal"] = actual_fields(
        env, rec, LANE0, {"resp_bits_pbmt_0": "pbmt_0"})

    # Only stage-1 translation path.
    await h.switch_context(env, ctx_s1)
    vaddr = 0x0000_2000_0300 | 0x033
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0021_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(vaddr, ppn, 1, asid=0x12)
    rec, ev = await h.query_cycle_tracked(env, ctx_s1, entries, req, ret)
    path_expected["only_s1"] = exp_fields(ev, HIT_FIELDS)
    path_actual["only_s1"] = actual_fields(env, rec, LANE0, HIT_FIELDS)

    vaddr = 0x0000_2000_0400 | 0x044
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0022_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(vaddr, ppn, 1, asid=0x12, s1_pbmt=2, s2_pbmt=1)
    rec, ev = await h.query_cycle_tracked(env, ctx_s1, entries, req, ret)
    pbmt_expected["only_s1"] = {"resp_bits_pbmt_0": ev["pbmt_0"]}
    pbmt_actual["only_s1"] = actual_fields(
        env, rec, LANE0, {"resp_bits_pbmt_0": "pbmt_0"})

    # Only stage-2 translation path.
    await h.switch_context(env, ctx_s2)
    vaddr = 0x0000_3000_0500 | 0x055
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0031_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(vaddr, ppn, 2, vmid=0x7)
    rec, ev = await h.query_cycle_tracked(env, ctx_s2, entries, req, ret)
    path_expected["only_s2"] = exp_fields(ev, HIT_FIELDS)
    path_actual["only_s2"] = actual_fields(env, rec, LANE0, HIT_FIELDS)

    vaddr = 0x0000_3000_0600 | 0x066
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0032_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(vaddr, ppn, 2, vmid=0x7, s1_pbmt=1, s2_pbmt=3)
    rec, ev = await h.query_cycle_tracked(env, ctx_s2, entries, req, ret)
    pbmt_expected["only_s2"] = {"resp_bits_pbmt_0": ev["pbmt_0"]}
    pbmt_actual["only_s2"] = actual_fields(
        env, rec, LANE0, {"resp_bits_pbmt_0": "pbmt_0"})

    # Two-stage translation path.
    await h.switch_context(env, ctx_2s)
    vaddr = 0x0000_4000_0700 | 0x077
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0041_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(vaddr, ppn, 3, asid=0x12, vmid=0x7)
    rec, ev = await h.query_cycle_tracked(env, ctx_2s, entries, req, ret)
    path_expected["two_stage"] = exp_fields(ev, HIT_FIELDS)
    path_actual["two_stage"] = actual_fields(env, rec, LANE0, HIT_FIELDS)

    vaddr = 0x0000_4000_0800 | 0x088
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0042_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(
        vaddr, ppn, 3, asid=0x12, vmid=0x7, s1_pbmt=1, s2_pbmt=3)
    rec, ev = await h.query_cycle_tracked(env, ctx_2s, entries, req, ret)
    pbmt_expected["two_stage_s1"] = {"resp_bits_pbmt_0": ev["pbmt_0"]}
    pbmt_actual["two_stage_s1"] = actual_fields(
        env, rec, LANE0, {"resp_bits_pbmt_0": "pbmt_0"})

    vaddr = 0x0000_4000_0900 | 0x099
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0043_0000 | (vpn & 7)
    req = model.make_request(lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = sample_entry(
        vaddr, ppn, 3, asid=0x12, vmid=0x7, s1_pbmt=0, s2_pbmt=3)
    rec, ev = await h.query_cycle_tracked(env, ctx_2s, entries, req, ret)
    pbmt_expected["two_stage_s2"] = {"resp_bits_pbmt_0": ev["pbmt_0"]}
    pbmt_actual["two_stage_s2"] = actual_fields(
        env, rec, LANE0, {"resp_bits_pbmt_0": "pbmt_0"})

    ut_check("M-ADDR-MODE-PATH", expected=path_expected, actual=path_actual)
    ut_check("M-ADDR-PBMT", expected=pbmt_expected, actual=pbmt_actual)

    # --- M-ADDR-XLATE-OFF ---
    await h.configure(env, ctx_off)
    entries = []
    vaddr = 0x0000_6000_0A00 | 0x0AA
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0061_0000 | (vpn & 7)
    entry = h.make_entry(vaddr, ppn, s2xlate=0, s1_pbmt=2, asid=0)
    await h.write_entry(env, ctx_off, entries, entry)

    req_table = model.make_request(
        lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
    rec_t, ev_t = await h.query_cycle_tracked(
        env, ctx_off, entries, req_table, ret=None)

    ret_match = h.make_entry(vaddr, ppn ^ 1, s2xlate=0, asid=0)
    rec_r, ev_r = await h.query_cycle_tracked(
        env, ctx_off, entries, req_table, ret=ret_match)

    pmp = 0x0000_000C_FEDC_BA98
    req_direct = model.make_request(
        lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0,
        no_translate=1, pmp_addr=pmp)
    rec_d, ev_d = await h.query_cycle_tracked(
        env, ctx_off, entries, req_direct, ret=None)

    ut_check(
        "M-ADDR-XLATE-OFF",
        expected={
            "table_off": exp_fields(ev_t, ADDR_FIELDS),
            "bypass_off": exp_fields(ev_r, ADDR_FIELDS),
            "direct": exp_fields(ev_d, ADDR_FIELDS),
        },
        actual={
            "table_off": actual_fields(env, rec_t, LANE0, ADDR_FIELDS),
            "bypass_off": actual_fields(env, rec_r, LANE0, ADDR_FIELDS),
            "direct": actual_fields(env, rec_d, LANE0, ADDR_FIELDS),
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-CROSSPAGE")
async def test_addr_crosspage(uca_dtlb_load_env, ut_check):
    """Cross-page guest address base selection and pointer-mask encoding."""
    # --- M-ADDR-GPA-BASE: s2xlate == 2 branch uses crossPageVaddr ---
    env = uca_dtlb_load_env
    ctx_s2 = model.make_context(
        hgatp_mode=8, hgatp_vmid=0x0, priv_virt=1, priv_dmode=0)
    await h.configure(env, ctx_s2)
    entries = []

    gpa_expected = {}
    gpa_actual = {}
    cases = [
        # (name, vaddr, fullva, cmd)
        ("diff_ld", 0x0000_1000_0000, 0x0000_2000_0000, 0),
        ("inst_same", 0x0000_3000_0000, 0x0000_3000_0000, 2),
        ("same_ld", 0x0000_4000_0000, 0x0000_4000_0000, 0),
    ]
    for idx, (name, va, fva, cmd) in enumerate(cases):
        # Different low offset per sample to keep pages distinct.
        va = va | (0x10 + idx)
        fva = fva | (0x10 + idx)
        vpn = (va >> 12) & model.mask(38)
        ppn = 0x0000_0070_0000 | (vpn & 7)
        req = model.make_request(
            lane=LANE0, vaddr=va, fullva=fva, cmd=cmd)
        ret = h.make_entry(va, ppn, s2xlate=2, vmid=0)
        rec, ev = await h.query_cycle_tracked(
            env, ctx_s2, entries, req, ret=ret)
        # Derive expected gpaddr_0 from the independent cross-page rule.
        if (cmd & 0x3) == 2 or ((fva >> 12) & 1) != ((va >> 12) & 1):
            exp_gpaddr = va & model.mask(50)
        else:
            exp_gpaddr = fva & model.mask(64)
        gpa_expected[name] = {
            "resp_bits_gpaddr_0": exp_gpaddr,
            "resp_bits_miss": 0,
        }
        gpa_actual[name] = actual_fields(env, rec, LANE0, GPADDR_FIELDS)

    ut_check("M-ADDR-GPA-BASE", expected=gpa_expected, actual=gpa_actual)

    # --- M-ADDR-MASK: pointer mask encoding 2/3, sign/zero extension, HLVX ---
    mask_expected = {}
    mask_actual = {}
    mask_cases = [
        # name, menvcfg, satp_mode, hlvx, fullva
        ("mask57_sign", 2, 9, 0, 0x8100_0000_0000_1234),
        ("mask57_zero", 2, 0, 0, 0x8100_0000_0000_1234),
        ("mask48_sign", 3, 9, 0, 0x8000_8000_0000_1234),
        ("mask48_zero", 3, 0, 0, 0x8000_8000_0000_1234),
        ("hlvx_nomask", 3, 9, 1, 0x8000_8000_0000_1234),
    ]
    for name, menvcfg, satp_mode, hlvx, fullva in mask_cases:
        ctx_m = model.make_context(
            satp_mode=satp_mode, satp_asid=0x12, priv_dmode=1,
            pmm_menvcfg=menvcfg,
        )
        await h.configure(env, ctx_m)
        entries = []
        vaddr = 0x0000_0000_5000
        req = model.make_request(
            lane=LANE0, vaddr=vaddr, fullva=fullva, cmd=0, hlvx=hlvx)
        rec, ev = await h.query_cycle_tracked(
            env, ctx_m, entries, req, ret=None)
        mask_expected[name] = {"resp_bits_fullva": ev["fullva"]}
        mask_actual[name] = actual_fields(
            env, rec, LANE0, {"resp_bits_fullva": "fullva"})

    ut_check("M-ADDR-MASK", expected=mask_expected, actual=mask_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-LANE3")
async def test_addr_lane3(uca_dtlb_load_env, ut_check):
    """Lane 3 reduced channel returns paddr_0/pbmt_0 but no unexported fields."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []

    lane3 = 3
    vaddr = 0x0000_7000_0B00 | 0x0BB
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0071_0000 | (vpn & 7)
    req = model.make_request(lane=lane3, vaddr=vaddr, fullva=vaddr, cmd=0)
    ret = h.make_entry(vaddr, ppn, s2xlate=0, s1_pbmt=2, asid=0x12)
    rec, ev = await h.query_cycle_tracked(env, ctx, entries, req, ret=ret)
    assert ev["bypass_hit"] is True

    fields = {
        "resp_bits_paddr_0": "paddr_0",
        "resp_bits_pbmt_0": "pbmt_0",
        "resp_bits_miss": "miss",
    }
    expected = {"bypass": exp_fields(ev, fields)}
    actual = {"bypass": actual_fields(env, rec, lane3, fields)}

    # Table-hit sample on lane 3 after isolating bypass (fresh reset clears
    # the entry written by the previous bypass Return).
    await h.configure(env, ctx)
    entries = []
    entry = h.make_entry(vaddr, ppn, s2xlate=0, s1_pbmt=1, asid=0x12)
    # Direct write (no query) then query without bypass.
    await h.write_entry(env, ctx, entries, entry)
    rec_t, ev_t = await h.query_cycle_tracked(
        env, ctx, entries, req, ret=None)
    assert ev_t["table_hit"] is True
    expected["table"] = exp_fields(ev_t, fields)
    actual["table"] = actual_fields(env, rec_t, lane3, fields)

    ut_check("M-ADDR-LANE3-REDUCED", expected=expected, actual=actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-MODE")
async def test_addr_mode_s_privilege(uca_dtlb_load_env, ut_check):
    """Virtual translation paths in S privilege (only-s1/only-s2/two-stage)."""
    env = uca_dtlb_load_env
    specs = [
        ("only_s1_s", model.make_context(
            vsatp_mode=8, vsatp_asid=0x12, priv_virt=1, priv_dmode=1),
         1, 0),
        ("only_s2_s", model.make_context(
            hgatp_mode=8, hgatp_vmid=0x7, priv_virt=1, priv_dmode=1),
         2, 0x7),
        ("two_stage_s", model.make_context(
            vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
            priv_virt=1, priv_dmode=1),
         3, 0x7),
    ]
    expected = {}
    actual = {}
    for idx, (name, ctx, s2xlate, vmid) in enumerate(specs):
        await h.configure(env, ctx)
        entries = []
        vaddr = 0x0000_5000_1000 | ((idx + 1) << 12) | 0x040
        vpn = (vaddr >> 12) & model.mask(38)
        ppn = 0x0000_0090_0000 | (vpn & 7)
        ret = h.make_entry(
            vaddr, ppn, s2xlate=s2xlate, asid=0x12, vmid=vmid)
        req = model.make_request(
            lane=LANE0, vaddr=vaddr, fullva=vaddr, cmd=0)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=ret)
        assert ev["bypass_hit"] is True
        expected[name] = exp_fields(ev, HIT_FIELDS)
        actual[name] = actual_fields(env, rec, LANE0, HIT_FIELDS)
    ut_check("M-ADDR-MODE-PATH", expected=expected, actual=actual)
    await env.finish(observe_cycles=1)
