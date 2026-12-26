"""P-FILL table write / replacement / fence / reset scenarios (TLB_1)."""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h

LANE0 = 0
MISS = {"resp_bits_miss": "miss"}
HIT_FIELDS = {
    "resp_bits_paddr_0": "paddr_0",
    "resp_bits_pbmt_0": "pbmt_0",
    "resp_bits_miss": "miss",
}


def req_page(lane, page, **kw):
    return model.make_request(
        lane=lane, vaddr=page, fullva=page, cmd=0, **kw)


def read_miss(record, lane=LANE0):
    return record.outputs[f"io_requestor_{lane}_resp_bits_miss"].as_int()


def read_field(env, record, lane, field):
    return env.lane_response(record, lane).values[field]


async def query_page(env, ctx, entries, page, lane=LANE0, **req_kw):
    req = req_page(lane, page, **req_kw)
    rec, ev = await h.query_cycle_tracked(env, ctx, entries, req)
    return rec, ev


def entry_for(page, index, *, s2xlate=0, asid=0x12, vmid=0, g=0,
              fromHwPrefetch=0, pbmt=0, getGpa=0, s1_pf=0):
    ppn = 0x0010_0000 + index * 0x10 + (page & 7)
    return h.make_entry(
        page, ppn, s2xlate=s2xlate, s1_pbmt=pbmt, asid=asid,
        vmid=vmid, g=g, fromHwPrefetch=fromHwPrefetch, getGpa=getGpa,
        s1_r=1, s1_w=1, s1_x=1, s1_u=1, s1_a=1, s1_d=1,
        s1_v=1, s1_pf=s1_pf, s1_af=0,
        s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
        s2_gpf=0, s2_gaf=0)


FENCE_KEYS = (
    "io_sfence_valid", "io_sfence_bits_rs1", "io_sfence_bits_rs2",
    "io_sfence_bits_addr", "io_sfence_bits_id",
    "io_sfence_bits_hv", "io_sfence_bits_hg",
)


async def drive_fence(env, *, rs1=0, rs2=0, addr=0, fid=0, hv=0, hg=0,
                      entries=None):
    fields = {
        "io_sfence_valid": 1,
        "io_sfence_bits_rs1": rs1,
        "io_sfence_bits_rs2": rs2,
        "io_sfence_bits_addr": addr & model.mask(50),
        "io_sfence_bits_id": fid & model.mask(16),
        "io_sfence_bits_hv": hv,
        "io_sfence_bits_hg": hg,
    }
    await env.step(h.merge_vectors(h.lane_off_overrides(), fields))
    # two-stage fence delay: F1 (1st idle), F2 (2nd idle, effective edge)
    await env.step(h.lane_off_overrides())
    await env.step(h.lane_off_overrides())
    if hv and hg:
        category = "gpa_over_virtual"
    elif hg:
        category = "gpa"
    elif hv:
        category = "virtual"
    else:
        category = "normal"
    h.sample_fill_event(env, entries=entries, fence_category=category)


async def query_pages(env, pages_with_ctx, *, entries=None, scopes=None):
    """pages_with_ctx: list of (key, page, ctx). Returns {key: miss}."""
    out = {}
    current = None
    for key, page, ctx in pages_with_ctx:
        if current is None or ctx != current:
            await h.switch_context(env, ctx)
            current = dict(ctx)
        rec = await h.drive_cycle(env, requests=[req_page(LANE0, page)])
        out[key] = read_miss(rec)
        h.sample_fill_event(
            env, entries=entries,
            fence_scope=(scopes or {}).get(key, "not_applicable"))
    return out


@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-GATE")
async def test_write_gate(uca_dtlb_load_env, ut_check):
    """Write enable gating by change flags, delayed fence, refill busy, and
    non-queuing/keep-existing behavior."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    allow_expected = {}
    allow_actual = {}
    change_expected = {}
    change_actual = {}
    fence_expected = {}
    fence_actual = {}
    busy_expected = {}
    busy_actual = {}
    noqueue_expected = {}
    noqueue_actual = {}
    keep_expected = {}
    keep_actual = {}

    # --- M-WRITE-ALLOW ---
    await h.configure(env, ctx)
    entries = []
    page_p = 0x0000_1000_0000 | 0x111
    entry_p = entry_for(page_p, 1, pbmt=1)
    await h.write_entry(env, ctx, entries, entry_p)
    rec, ev = await query_page(env, ctx, entries, page_p)
    assert ev["table_hit"] is True
    allow_expected["allow"] = {
        "resp_bits_paddr_0": ev["paddr_0"],
        "resp_bits_pbmt_0": ev["pbmt_0"],
        "resp_bits_miss": ev["miss"],
    }
    allow_actual["allow"] = {
        "resp_bits_paddr_0": read_field(env, rec, LANE0, "resp_bits_paddr_0"),
        "resp_bits_pbmt_0": read_field(env, rec, LANE0, "resp_bits_pbmt_0"),
        "resp_bits_miss": read_miss(rec),
    }
    ut_check("M-WRITE-ALLOW", expected=allow_expected,
             actual=allow_actual)

    # --- M-WRITE-BLOCK-CHANGE ---
    for field in ("satp_changed", "vsatp_changed", "hgatp_changed",
                  "priv_virtChanged"):
        fields = {"satp_mode": 8, "satp_asid": 0x12, "priv_dmode": 0}
        fields[field] = 1
        ctx_c = model.make_context(**fields)
        await h.configure(env, ctx_c)
        entries = []
        page_c = 0x0000_1100_0000 | 0x222
        entry_c = entry_for(page_c, 2)
        await h.write_entry(env, ctx_c, entries, entry_c)
        rec_c, ev_c = await query_page(env, ctx_c, entries, page_c)
        assert ev_c["table_hit"] is False
        change_expected[field] = {"resp_bits_miss": ev_c["miss"]}
        change_actual[field] = {"resp_bits_miss": read_miss(rec_c)}
    ut_check("M-WRITE-BLOCK-CHANGE", expected=change_expected,
             actual=change_actual)

    # --- M-WRITE-BLOCK-FENCE ---
    await h.configure(env, ctx)
    entries = []
    page_f = 0x0000_1200_0000 | 0x333
    entry_f = entry_for(page_f, 3)
    # fence step F0
    fence_fields = {
        "io_sfence_valid": 1,
        "io_sfence_bits_rs1": 1,
        "io_sfence_bits_rs2": 1,
        "io_sfence_bits_addr": 0,
        "io_sfence_bits_id": 0,
        "io_sfence_bits_hv": 0,
        "io_sfence_bits_hg": 0,
    }
    await env.step(h.merge_vectors(h.lane_off_overrides(), fence_fields))
    # F1 idle; F2 return write attempt while delayed fence is active
    await env.step(h.lane_off_overrides())
    await h.drive_cycle(env, requests=None, ret=entry_f)
    h.sample_fill_event(
        env, entries=entries, write_gate="blocked_fence",
        return_fence_overlap="overlapped", fence_category="normal")
    rec_f, ev_f = await query_page(env, ctx, entries, page_f)
    assert ev_f["table_hit"] is False
    fence_expected["fence_block"] = {"resp_bits_miss": ev_f["miss"]}
    fence_actual["fence_block"] = {"resp_bits_miss": read_miss(rec_f)}
    ut_check("M-WRITE-BLOCK-FENCE", expected=fence_expected,
             actual=fence_actual)

    # --- M-WRITE-BLOCK-BUSY ---
    # (a) shared GPA refill busy blocks a normal write.
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    await h.configure(env, ctx_2s)
    entries = []
    page_a = 0x0000_1300_0000 | 0x444
    entry_a = h.make_entry(
        page_a, 0x0013_0000 | (page_a & 7), s2xlate=3, asid=0x12,
        vmid=0x7, s1_r=1, s1_w=1, s1_x=1, s1_u=1, s1_a=1, s1_d=1,
        s1_v=1, s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
        s2_gpf=1, s2_gaf=0)
    await h.write_entry(env, ctx_2s, entries, entry_a)
    rec_occ, ev_occ = await query_page(env, ctx_2s, entries, page_a)
    assert ev_occ["walk_valid"] == 1 and ev_occ["walk_getGpa"] == 1
    await env.idle(1)
    page_b = 0x0000_1400_0000 | 0x555
    entry_b = entry_for(page_b, 4, s2xlate=3, vmid=0x7)
    await h.drive_cycle(env, requests=None, ret=entry_b)  # blocked by need_gpa
    h.sample_fill_event(
        env, entries=entries, write_gate="blocked_occupancy")
    rec_b, ev_b = await query_page(env, ctx_2s, entries, page_b)
    assert ev_b["table_hit"] is False
    busy_expected["need_gpa_busy"] = {"resp_bits_miss": ev_b["miss"]}
    busy_actual["need_gpa_busy"] = {"resp_bits_miss": read_miss(rec_b)}

    # (b) a getGpa refill return itself cannot use the normal write port.
    await h.configure(env, ctx)
    entries = []
    page_r = 0x0000_1500_0000 | 0x666
    entry_r = entry_for(page_r, 5, getGpa=1)
    await h.drive_cycle(env, requests=None, ret=entry_r)
    h.sample_fill_event(
        env, entries=entries, write_gate="blocked_gpa_return")
    rec_r, ev_r = await query_page(env, ctx, entries, page_r)
    assert ev_r["table_hit"] is False
    busy_expected["refill_return"] = {"resp_bits_miss": ev_r["miss"]}
    busy_actual["refill_return"] = {"resp_bits_miss": read_miss(rec_r)}

    # (c) a new GPA refill need in the same cycle blocks a normal write.
    await h.configure(env, ctx_2s)
    entries = []
    page_nn = 0x0000_1550_0000 | 0x667
    vpn_nn = (page_nn >> 12) & model.mask(38)
    entry_nn = h.make_entry(
        page_nn, 0x0015_5000 | (vpn_nn & 7), s2xlate=3, asid=0x12,
        vmid=0x7, s2_gpf=1)
    await h.write_entry(env, ctx_2s, entries, entry_nn)
    page_w = 0x0000_1560_0000 | 0x668
    entry_w = entry_for(page_w, 6, s2xlate=3, vmid=0x7)
    req_nn = req_page(LANE0, page_nn)
    rec_nn, ev_nn = await query_page(env, ctx_2s, entries, page_nn)
    assert ev_nn["walk_valid"] == 1
    await h.drive_cycle(env, requests=None, ret=entry_w)
    h.sample_fill_event(
        env, entries=entries, write_gate="blocked_new_need")
    rec_nw, ev_nw = await query_page(env, ctx_2s, entries, page_w)
    assert ev_nw["table_hit"] is False
    busy_expected["new_need"] = {
        "resp_bits_miss": ev_nw["miss"],
        "query_walk": ev_nn["walk_valid"],
    }
    busy_actual["new_need"] = {
        "resp_bits_miss": read_miss(rec_nw),
        "query_walk": rec_nn.outputs["io_ptw_req_0_valid"].as_int(),
    }
    ut_check("M-WRITE-BLOCK-BUSY", expected=busy_expected,
             actual=busy_actual)

    # --- M-WRITE-NOQUEUE ---
    ctx_changed = model.make_context(
        satp_mode=8, satp_asid=0x12, priv_dmode=0, satp_changed=1)
    await h.configure(env, ctx_changed)
    entries = []
    page_n = 0x0000_1600_0000 | 0x777
    entry_n = entry_for(page_n, 6)
    await h.write_entry(env, ctx_changed, entries, entry_n)  # blocked
    await h.switch_context(env, ctx)  # clear change flag
    rec_n, ev_n = await query_page(env, ctx, entries, page_n)
    assert ev_n["table_hit"] is False
    h.sample_fill_event(
        env, entries=entries, noqueue_check="no_late_write")
    noqueue_expected["not_queued"] = {"resp_bits_miss": ev_n["miss"]}
    noqueue_actual["not_queued"] = {"resp_bits_miss": read_miss(rec_n)}
    ut_check("M-WRITE-NOQUEUE", expected=noqueue_expected,
             actual=noqueue_actual)

    # --- M-WRITE-BLOCK-KEEP ---
    await h.configure(env, ctx)
    entries = []
    page_keep = 0x0000_1700_0000 | 0x888
    entry_keep = entry_for(page_keep, 7, pbmt=2)
    await h.write_entry(env, ctx, entries, entry_keep)
    await h.switch_context(env, ctx_changed)
    page_new = 0x0000_1800_0000 | 0x999
    entry_new = entry_for(page_new, 8)
    await h.write_entry(env, ctx_changed, entries, entry_new)  # blocked
    rec_k, ev_k = await query_page(env, ctx_changed, entries, page_keep)
    rec_p, ev_p = await query_page(env, ctx_changed, entries, page_new)
    assert ev_k["table_hit"] is True and ev_p["table_hit"] is False
    h.sample_fill_event(
        env, entries=entries, keep_existing="existing_kept")
    keep_expected = {
        "existing_hit": {
            "resp_bits_paddr_0": ev_k["paddr_0"],
            "resp_bits_pbmt_0": ev_k["pbmt_0"],
            "resp_bits_miss": ev_k["miss"],
        },
        "blocked_miss": {"resp_bits_miss": ev_p["miss"]},
    }
    keep_actual = {
        "existing_hit": {
            "resp_bits_paddr_0": read_field(
                env, rec_k, LANE0, "resp_bits_paddr_0"),
            "resp_bits_pbmt_0": read_field(
                env, rec_k, LANE0, "resp_bits_pbmt_0"),
            "resp_bits_miss": read_miss(rec_k),
        },
        "blocked_miss": {"resp_bits_miss": read_miss(rec_p)},
    }
    ut_check("M-WRITE-BLOCK-KEEP", expected=keep_expected,
             actual=keep_actual)
    await env.finish(observe_cycles=1)


async def fill_and_evict(env, ctx, base_page, ppn_base):
    """Write 48 pages (query each), write page 49, report hit/miss counts."""
    entries = []
    pages = [base_page + i * 0x1000 for i in range(49)]
    fill_misses = 0
    for i in range(48):
        entry = h.make_entry(
            pages[i], ppn_base + i, s2xlate=0, asid=0x12)
        await h.write_entry(env, ctx, entries, entry)
        rec, ev = await query_page(env, ctx, entries, pages[i])
        fill_misses += read_miss(rec)
    entry_new = h.make_entry(
        pages[48], ppn_base + 48, s2xlate=0, asid=0x12)
    await h.write_entry(env, ctx, entries, entry_new)
    rec_new, _ = await query_page(env, ctx, entries, pages[48])
    new_miss = read_miss(rec_new)
    old_misses = []
    for i in range(48):
        rec, _ = await query_page(env, ctx, entries, pages[i])
        if read_miss(rec):
            old_misses.append(i)
    return fill_misses, new_miss, old_misses, pages


@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-REPLACE")
async def test_write_replace(uca_dtlb_load_env, ut_check):
    """Depth 48 fill/replacement and touch updating replacement history."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    fill_misses, new_miss, old_misses, pages = await fill_and_evict(
        env, ctx, 0x0000_2000_0000, 0x0020_0000)
    depth_expected = {
        "fill_48_all_queryable": 1,
        "new_page_hit": 1,
        "replacement_observed": 1,
    }
    depth_actual = {
        "fill_48_all_queryable": int(fill_misses == 0),
        "new_page_hit": int(new_miss == 0),
        "replacement_observed": int(1 <= len(old_misses) < 48),
    }
    ut_check("M-WRITE-DEPTH", expected=depth_expected, actual=depth_actual)
    assert fill_misses == 0 and new_miss == 0
    assert 1 <= len(old_misses) < 48, old_misses

    # Touch differential: filling with read touches vs write-only filling
    # must produce different surviving sets after the 49th write.
    await h.configure(env, ctx)
    entries = []
    for i in range(48):
        entry = h.make_entry(
            pages[i], 0x0020_0000 + i, s2xlate=0, asid=0x12)
        await h.write_entry(env, ctx, entries, entry)
        await query_page(env, ctx, entries, pages[i])
    entry_new = h.make_entry(
        pages[48], 0x0020_0030, s2xlate=0, asid=0x12)
    await h.write_entry(env, ctx, entries, entry_new)
    rec_new_t, _ = await query_page(env, ctx, entries, pages[48])
    assert read_miss(rec_new_t) == 0
    surviving_touch = set()
    for i in range(48):
        rec, _ = await query_page(env, ctx, entries, pages[i])
        if read_miss(rec) == 0:
            surviving_touch.add(i)

    await h.configure(env, ctx)
    entries = []
    for i in range(48):
        entry = h.make_entry(
            pages[i], 0x0020_0000 + i, s2xlate=0, asid=0x12)
        await h.write_entry(env, ctx, entries, entry)
    await h.write_entry(env, ctx, entries, entry_new)
    rec_new_nt, _ = await query_page(env, ctx, entries, pages[48])
    assert read_miss(rec_new_nt) == 0
    surviving_notouch = set()
    for i in range(48):
        rec, _ = await query_page(env, ctx, entries, pages[i])
        if read_miss(rec) == 0:
            surviving_notouch.add(i)
    touch_expected = {"touch_changes_replacement": 1}
    touch_actual = {
        "touch_changes_replacement": int(
            surviving_touch != surviving_notouch),
    }
    ut_check("M-WRITE-TOUCH", expected=touch_expected,
             actual=touch_actual)
    assert surviving_touch != surviving_notouch
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-FENCE-GENERAL")
async def test_write_fence_general(uca_dtlb_load_env, ut_check):
    """Normal/virtual fence range and ASID branches, global protection."""
    env = uca_dtlb_load_env
    ctx12 = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    ctx34 = model.make_context(satp_mode=8, satp_asid=0x34, priv_dmode=0)
    pages = {
        "E1": 0x0000_3000_0000 | 0x111,
        "E2": 0x0000_3100_0000 | 0x222,
        "E3": 0x0000_3200_0000 | 0x333,
        "E4": 0x0000_3300_0000 | 0x444,
    }
    entry_specs = {
        "E1": (0x12, 0),
        "E2": (0x34, 0),
        "E3": (0x34, 1),
        "E4": (0x12, 1),
    }
    ctx_for = {
        "E1": ctx12, "E4": ctx12, "E2": ctx34, "E3": ctx34,
    }
    query_list = [
        ("E1", pages["E1"], ctx12),
        ("E4", pages["E4"], ctx12),
        ("E2", pages["E2"], ctx34),
        ("E3", pages["E3"], ctx34),
    ]

    range_expected = {}
    range_actual = {}
    asid_expected = {}
    asid_actual = {}

    async def setup_four(entries, index_base):
        for key in ("E1", "E2", "E3", "E4"):
            page = pages[key]
            asid, g = entry_specs[key]
            entry = entry_for(page, index_base + len(entries), asid=asid, g=g)
            await h.write_entry(env, ctx12, entries, entry)
            await h.switch_context(env, ctx_for[key])
            rec = await h.drive_cycle(
                env, requests=[req_page(LANE0, page)])
            assert read_miss(rec) == 0, f"setup touch {key} missed"
        await h.switch_context(env, ctx12)

    # --- M-WRITE-FENCE-ASID ---
    await h.configure(env, ctx12)
    entries = []
    await setup_four(entries, 10)
    initial = await query_pages(env, query_list, entries=entries)
    assert all(v == 0 for v in initial.values()), initial

    await drive_fence(env, rs1=1, rs2=0, fid=0x12, hv=0, hg=0,
                      entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={"E1": "matched", "E2": "not_matched",
                "E3": "asid_global_protected",
                "E4": "asid_global_protected"})
    asid_expected["asid_12"] = {"E1": 1, "E2": 0, "E3": 0, "E4": 0}
    asid_actual["asid_12"] = res
    assert res == asid_expected["asid_12"]

    await drive_fence(env, rs1=1, rs2=0, fid=0x34, hv=0, hg=0,
                      entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={"E1": "not_matched", "E2": "matched",
                "E3": "asid_global_protected",
                "E4": "asid_global_protected"})
    asid_expected["asid_34"] = {"E1": 1, "E2": 1, "E3": 0, "E4": 0}
    asid_actual["asid_34"] = res
    assert res == asid_expected["asid_34"]

    await drive_fence(env, rs1=1, rs2=1, fid=0, hv=0, hg=0, entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={key: "matched" for key in ("E1", "E2", "E3", "E4")})
    asid_expected["all"] = {"E1": 1, "E2": 1, "E3": 1, "E4": 1}
    asid_actual["all"] = res
    ut_check("M-WRITE-FENCE-ASID", expected=asid_expected,
             actual=asid_actual)

    # --- M-WRITE-FENCE-RANGE ---
    await h.configure(env, ctx12)
    entries = []
    await setup_four(entries, 20)
    assert all(v == 0 for v in (await query_pages(
        env, query_list, entries=entries)).values())

    await drive_fence(
        env, rs1=0, rs2=0, addr=pages["E1"], fid=0x12, hv=0, hg=0,
        entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={"E1": "matched", "E2": "not_matched",
                "E3": "not_matched", "E4": "not_matched"})
    range_expected["range_asid"] = {"E1": 1, "E2": 0, "E3": 0, "E4": 0}
    range_actual["range_asid"] = res
    assert res == range_expected["range_asid"]

    await drive_fence(
        env, rs1=0, rs2=1, addr=pages["E3"], fid=0, hv=0, hg=0,
        entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={"E1": "not_matched", "E2": "not_matched",
                "E3": "matched", "E4": "not_matched"})
    range_expected["range_global_addr"] = {
        "E1": 1, "E2": 0, "E3": 1, "E4": 0}
    range_actual["range_global_addr"] = res
    assert res == range_expected["range_global_addr"]
    ut_check("M-WRITE-FENCE-RANGE", expected=range_expected,
             actual=range_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-FENCE-GPA")
async def test_write_fence_gpa(uca_dtlb_load_env, ut_check):
    """Guest-physical fence scope/range bit and category priority."""
    env = uca_dtlb_load_env
    ctx_2s7 = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=7,
        priv_virt=1, priv_dmode=0)
    ctx_2s9 = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=9,
        priv_virt=1, priv_dmode=0)
    ctx_s2_7 = model.make_context(
        hgatp_mode=8, hgatp_vmid=7, priv_virt=1, vsatp_mode=0,
        priv_dmode=0)
    ctx_norm = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)

    pages = {
        "A": 0x0000_4000_0000 | 0x111,  # s2xlate 3, vmid 7
        "B": 0x0000_4100_0000 | 0x222,  # s2xlate 3, vmid 9
        "C": 0x0000_4200_0000 | 0x333,  # s2xlate 2, vmid 7
        "D": 0x0000_4300_0000 | 0x444,  # normal entry
    }
    query_list = [
        ("A", pages["A"], ctx_2s7),
        ("B", pages["B"], ctx_2s9),
        ("C", pages["C"], ctx_s2_7),
        ("D", pages["D"], ctx_norm),
    ]
    scope_expected = {}
    scope_actual = {}
    prio_expected = {}
    prio_actual = {}

    async def setup_entries():
        await h.configure(env, ctx_2s7)
        entries = []
        e_a = entry_for(pages["A"], 30, s2xlate=3, asid=0x12, vmid=7)
        e_b = entry_for(pages["B"], 31, s2xlate=3, asid=0x12, vmid=9)
        e_c = entry_for(pages["C"], 32, s2xlate=2, asid=0x12, vmid=7)
        e_d = entry_for(pages["D"], 33, s2xlate=0, asid=0x12)
        touches = (("A", ctx_2s7), ("B", ctx_2s9),
                   ("C", ctx_s2_7), ("D", ctx_norm))
        for entry, (key, touch_ctx) in zip(
                (e_a, e_b, e_c, e_d), touches):
            await h.write_entry(env, ctx_2s7, entries, entry)
            await h.switch_context(env, touch_ctx)
            rec = await h.drive_cycle(
                env, requests=[req_page(LANE0, pages[key])])
            assert read_miss(rec) == 0, f"setup touch {key} missed"
        return entries

    entries = await setup_entries()
    init = await query_pages(env, query_list, entries=entries)
    assert all(v == 0 for v in init.values()), init

    # --- M-WRITE-FENCE-GPA-SCOPE ---
    await h.switch_context(env, ctx_2s7)
    await drive_fence(env, rs1=0, rs2=0, fid=7, hv=0, hg=1, entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={"A": "gpa_rs2_clear", "B": "not_matched",
                "C": "gpa_rs2_clear", "D": "not_matched"})
    scope_expected["gpa_id7"] = {"A": 1, "B": 0, "C": 1, "D": 0}
    scope_actual["gpa_id7"] = res
    assert res == scope_expected["gpa_id7"]

    await h.switch_context(env, ctx_2s7)
    await drive_fence(env, rs1=0, rs2=1, fid=0, hv=0, hg=1, entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={"A": "gpa_rs2_set", "B": "gpa_rs2_set",
                "C": "gpa_rs2_set", "D": "not_matched"})
    scope_expected["gpa_all_s2"] = {"A": 1, "B": 1, "C": 1, "D": 0}
    scope_actual["gpa_all_s2"] = res
    ut_check("M-WRITE-FENCE-GPA-SCOPE", expected=scope_expected,
             actual=scope_actual)

    # --- M-WRITE-FENCE-PRIO ---
    entries = await setup_entries()
    assert all(v == 0 for v in (await query_pages(
        env, query_list, entries=entries)).values())
    # Virtual fence with vmid matching context (7): clears only vmid=7.
    await h.switch_context(env, ctx_2s7)
    await drive_fence(env, rs1=0, rs2=1, fid=0, hv=1, hg=0, entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={"A": "matched", "B": "not_matched",
                "C": "matched", "D": "not_matched"})
    prio_expected["virt_scope"] = {"A": 1, "B": 0, "C": 1, "D": 0}
    prio_actual["virt_scope"] = res
    assert res == prio_expected["virt_scope"]

    # Both hv and hg set: GPA fence has priority (all s2 entries cleared),
    # normal entries remain because sfence_valid is suppressed.
    await h.switch_context(env, ctx_2s7)
    await drive_fence(env, rs1=0, rs2=1, fid=0, hv=1, hg=1, entries=entries)
    res = await query_pages(
        env, query_list, entries=entries,
        scopes={"A": "gpa_rs2_set", "B": "gpa_rs2_set",
                "C": "gpa_rs2_set", "D": "not_matched"})
    prio_expected["gpa_priority"] = {"A": 1, "B": 1, "C": 1, "D": 0}
    prio_actual["gpa_priority"] = res
    ut_check("M-WRITE-FENCE-PRIO", expected=prio_expected,
             actual=prio_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-FENCE-MASK")
async def test_write_fence_mask(uca_dtlb_load_env, ut_check):
    """Multi-hit mask forces clear; normal clear mask clears prefetched
    entries on normal access only."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    multi_expected = {"first_miss": 0, "after_hit_miss": 1,
                      "after_clear_miss": 1, "unrelated_miss": 0}
    multi_actual = {}
    normal_expected = {
        "prefetch_req_kept": 0,
        "normal_first_pf": 1,
        "normal_after_clear_miss": 1,
        "normal_after_clear_pf": 0,
        "nonprefetch_pf_kept_miss": 0,
        "nonprefetch_pf_kept_pf": 1,
        "unrelated_kept": 0,
    }
    normal_actual = {}

    # --- M-WRITE-MULTIHIT-MASK ---
    await h.configure(env, ctx)
    entries = []
    page_m = 0x0000_5000_0000 | 0x111
    page_u = 0x0000_5100_0000 | 0x222
    e_m = entry_for(page_m, 40, fromHwPrefetch=0)
    e_u = entry_for(page_u, 41, fromHwPrefetch=0)
    await h.write_entry(env, ctx, entries, e_u)
    await query_page(env, ctx, entries, page_u)
    await h.write_entry(env, ctx, entries, e_m)
    rec1, _ = await query_page(env, ctx, entries, page_m)
    multi_actual["first_miss"] = read_miss(rec1)
    # Touch has updated replacement history; write same page again to build
    # a second matching entry in a different way.
    await h.write_entry(env, ctx, entries, e_m)
    rec2, _ = await query_page(env, ctx, entries, page_m)
    multi_actual["after_hit_miss"] = read_miss(rec2)
    rec3, _ = await query_page(env, ctx, entries, page_m)
    multi_actual["after_clear_miss"] = read_miss(rec3)
    rec_u, _ = await query_page(env, ctx, entries, page_u)
    multi_actual["unrelated_miss"] = read_miss(rec_u)
    assert multi_actual == multi_expected, multi_actual
    h.sample_fill_event(
        env, entries=entries, mask_case="multihit_forced_clear")
    ut_check("M-WRITE-MULTIHIT-MASK", expected=multi_expected,
             actual=multi_actual)

    # --- M-WRITE-NORMAL-CLEAR-MASK ---
    # hwPfRejectVec marks prefetched entries that carry a PF/GPF: a normal
    # (non-prefetch) request hitting them clears the entry when not selected
    # for write. Non-prefetched or valid prefetched entries stay.
    await h.configure(env, ctx)
    entries = []
    page_h = 0x0000_5200_0000 | 0x333
    page_h2 = 0x0000_5300_0000 | 0x444
    page_r = 0x0000_5400_0000 | 0x555
    e_h = entry_for(page_h, 42, fromHwPrefetch=1, s1_pf=1)
    e_h2 = entry_for(page_h2, 43, fromHwPrefetch=0, s1_pf=1)
    e_r = entry_for(page_r, 44, fromHwPrefetch=0, s1_pf=0)
    await h.write_entry(env, ctx, entries, e_h)
    rec_touch_h, _ = await query_page(
        env, ctx, entries, page_h, fromHwPrefetch=1)
    assert read_miss(rec_touch_h) == 0
    await h.write_entry(env, ctx, entries, e_h2)
    rec_touch_h2, _ = await query_page(
        env, ctx, entries, page_h2, fromHwPrefetch=1)
    assert read_miss(rec_touch_h2) == 0
    await h.write_entry(env, ctx, entries, e_r)
    rec_touch_r, _ = await query_page(env, ctx, entries, page_r)
    assert read_miss(rec_touch_r) == 0

    # Prefetch-flag requests do not trigger normal clear.
    rec_h_pre, _ = await query_page(
        env, ctx, entries, page_h, fromHwPrefetch=1)
    normal_actual["prefetch_req_kept"] = read_miss(rec_h_pre)
    rec_h, _ = await query_page(env, ctx, entries, page_h)
    normal_actual["normal_first_pf"] = read_field(
        env, rec_h, LANE0, "resp_bits_excp_0_pf_ld")
    rec_h_after, _ = await query_page(env, ctx, entries, page_h)
    normal_actual["normal_after_clear_miss"] = read_miss(rec_h_after)
    normal_actual["normal_after_clear_pf"] = read_field(
        env, rec_h_after, LANE0, "resp_bits_excp_0_pf_ld")
    h.sample_fill_event(
        env, entries=entries, mask_case="normal_clear_mask")
    rec_h2a, _ = await query_page(env, ctx, entries, page_h2)
    rec_h2b, _ = await query_page(env, ctx, entries, page_h2)
    normal_actual["nonprefetch_pf_kept_miss"] = read_miss(rec_h2b)
    normal_actual["nonprefetch_pf_kept_pf"] = read_field(
        env, rec_h2b, LANE0, "resp_bits_excp_0_pf_ld")
    rec_ra, _ = await query_page(env, ctx, entries, page_r)
    rec_rb, _ = await query_page(env, ctx, entries, page_r)
    normal_actual["unrelated_kept"] = read_miss(rec_rb)

    # Selected-write control: a normal return write selects the prefetched
    # PF entry's way in the same cycle, so the normal clear mask keeps it.
    await h.configure(env, ctx)
    entries = []
    page_sw = 0x0000_5500_0000 | 0x666
    e_sw = entry_for(page_sw, 45, fromHwPrefetch=1, s1_pf=1)
    await h.write_entry(env, ctx, entries, e_sw)
    e_sw2 = entry_for(page_sw, 46, fromHwPrefetch=1, s1_pf=1)
    rec_sw, ev_sw = await h.query_cycle_tracked(
        env, ctx, entries, req_page(LANE0, page_sw), ret=e_sw2)
    assert ev_sw["hit"] is True
    rec_sw_kept, ev_sw_kept = await h.query_cycle_tracked(
        env, ctx, entries,
        req_page(LANE0, page_sw, fromHwPrefetch=1), ret=None)
    kept_miss = read_miss(rec_sw_kept)
    assert kept_miss == 0
    entries.clear()
    rec_sw_clr, ev_sw_clr = await h.query_cycle_tracked(
        env, ctx, entries, req_page(LANE0, page_sw), ret=None)
    assert read_miss(rec_sw_clr) == 1
    rec_sw_after, _ = await h.query_cycle_tracked(
        env, ctx, entries,
        req_page(LANE0, page_sw, fromHwPrefetch=1), ret=None)
    assert read_miss(rec_sw_after) == 1
    h.sample_fill_event(
        env, entries=entries, table_level="partial",
        mask_case="write_selected_no_clear")
    normal_expected["write_selected_kept_miss"] = 0
    normal_actual["write_selected_kept_miss"] = kept_miss
    normal_expected["write_selected_after_clear_miss"] = 1
    normal_actual["write_selected_after_clear_miss"] = read_miss(rec_sw_clr)
    normal_expected["write_selected_prefetch_after_clear_miss"] = 1
    normal_actual["write_selected_prefetch_after_clear_miss"] = read_miss(
        rec_sw_after)
    assert normal_actual == normal_expected, normal_actual
    ut_check("M-WRITE-NORMAL-CLEAR-MASK", expected=normal_expected,
             actual=normal_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-RESET")
async def test_write_reset(uca_dtlb_load_env, ut_check):
    """Reset clears all table valid bits and reinitializes history."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []
    pages = [0x0000_6000_0000 | (i << 12) | (0x10 + i) for i in range(3)]
    for i, page in enumerate(pages):
        entry = entry_for(page, 50 + i)
        await h.write_entry(env, ctx, entries, entry)
        rec, _ = await query_page(env, ctx, entries, page)
        assert read_miss(rec) == 0
    for page in pages:
        rec, _ = await query_page(env, ctx, entries, page)
        assert read_miss(rec) == 0
    await env.assert_reset_between_edges()
    entries.clear()
    await env.release_reset_between_edges()
    await env.idle(2)
    valid_expected = {}
    valid_actual = {}
    for i, page in enumerate(pages):
        rec, ev = await query_page(env, ctx, entries, page)
        assert ev["table_hit"] is False
        valid_expected[f"page{i}_miss"] = 1
        valid_actual[f"page{i}_miss"] = read_miss(rec)
    h.sample_fill_event(
        env, entries=entries, reset_event="valid_cleared")
    ut_check("M-WRITE-RESET-VALID", expected=valid_expected,
             actual=valid_actual)

    # --- M-WRITE-RESET-HIST ---
    base_page = 0x0000_6100_0000
    ppn_base = 0x0061_0000
    # Dirty replacement history first, then reset.
    await h.configure(env, ctx)
    entries = []
    for i in range(3):
        page = base_page + i * 0x1000
        entry = h.make_entry(page, ppn_base + i, s2xlate=0, asid=0x12)
        await h.write_entry(env, ctx, entries, entry)
        await query_page(env, ctx, entries, page)
    await env.assert_reset_between_edges()
    entries.clear()
    await env.release_reset_between_edges()
    await env.idle(2)

    _, new_miss_a, old_misses_a, _ = await fill_and_evict(
        env, ctx, base_page, ppn_base)
    assert new_miss_a == 0
    surviving_a = set(range(48)) - set(old_misses_a)

    await env.assert_reset_between_edges()
    await env.release_reset_between_edges()
    await env.idle(2)
    _, new_miss_b, old_misses_b, _ = await fill_and_evict(
        env, ctx, base_page, ppn_base)
    assert new_miss_b == 0
    surviving_b = set(range(48)) - set(old_misses_b)

    hist_expected = {
        "new_hit_a": 1,
        "new_hit_b": 1,
        "history_rebuilt_same": 1,
    }
    hist_actual = {
        "new_hit_a": int(new_miss_a == 0),
        "new_hit_b": int(new_miss_b == 0),
        "history_rebuilt_same": int(surviving_a == surviving_b),
    }
    ut_check("M-WRITE-RESET-HIST", expected=hist_expected,
             actual=hist_actual)
    assert surviving_a == surviving_b, (surviving_a, surviving_b)
    h.sample_fill_event(
        env, entries=entries, reset_event="history_cleared")
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-REPLACE")
async def test_write_consecutive_fill(uca_dtlb_load_env, ut_check):
    """Targeted S-REPL-1 check: two qualified Returns on consecutive cycles
    must both be stored in an empty table and remain queryable."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []
    page_a = 0x0000_2000_0000 | 0x111
    page_b = 0x0000_2100_0000 | 0x222
    ppn_a = 0x0020_0000 + (page_a & 7)
    ppn_b = 0x0020_0010 + (page_b & 7)
    entry_a = h.make_entry(page_a, ppn_a, s2xlate=0, asid=0x12)
    entry_b = h.make_entry(page_b, ppn_b, s2xlate=0, asid=0x12)
    await h.write_entry(env, ctx, entries, entry_a)
    await h.write_entry(env, ctx, entries, entry_b)
    assert len(entries) == 2
    await env.idle(2)
    expected = {}
    actual = {}
    for name, page in (("A", page_a), ("B", page_b)):
        req = req_page(LANE0, page)
        rec, ev = await h.query_cycle(env, ctx, entries, req)
        assert ev["table_hit"] is True
        expected[name] = {
            "resp_bits_miss": ev["miss"],
            "resp_bits_paddr_0": ev["paddr_0"],
        }
        actual[name] = {
            "resp_bits_miss": read_miss(rec),
            "resp_bits_paddr_0": read_field(
                env, rec, LANE0, "resp_bits_paddr_0"),
        }
    ut_check("M-WRITE-DEPTH", expected=expected, actual=actual)
    await env.finish(observe_cycles=1)
