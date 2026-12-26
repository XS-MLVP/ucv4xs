"""Native-coverage closure tests for TLB_1.

These tests drive legal, model-checked stimulus that exercises full table
depth, all four lanes, wide data patterns and replacement steering so that
native line/branch/toggle counters reflect reachable design behavior.
"""

from __future__ import annotations

from random import Random

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h

HIT_FIELDS = {
    "resp_bits_paddr_0": "paddr_0",
    "resp_bits_pbmt_0": "pbmt_0",
    "resp_bits_miss": "miss",
}
MISS_FIELDS = {"resp_bits_miss": "miss"}


def req_page(lane, page, **kw):
    return model.make_request(lane=lane, vaddr=page, fullva=page, cmd=0, **kw)


def _pair(s, w):
    return (s, ("l", w), ("l", w + 1))


def _build_tree():
    n_00000 = _pair(0, 0)
    n_00001 = _pair(1, 2)
    n_0000 = (2, n_00000, n_00001)
    n_00010 = _pair(3, 4)
    n_00011 = _pair(4, 6)
    n_0001 = (5, n_00010, n_00011)
    n_000 = (6, n_0000, n_0001)
    n_00100 = _pair(7, 8)
    n_00101 = _pair(8, 10)
    n_0010 = (9, n_00100, n_00101)
    n_00110 = _pair(10, 12)
    n_00111 = _pair(11, 14)
    n_0011 = (12, n_00110, n_00111)
    n_001 = (13, n_0010, n_0011)
    n_00 = (14, n_000, n_001)
    n_01000 = _pair(15, 16)
    n_01001 = _pair(16, 18)
    n_0100 = (17, n_01000, n_01001)
    n_01010 = _pair(18, 20)
    n_01011 = _pair(19, 22)
    n_0101 = (20, n_01010, n_01011)
    n_010 = (21, n_0100, n_0101)
    n_01100 = _pair(22, 24)
    n_01101 = _pair(23, 26)
    n_0110 = (24, n_01100, n_01101)
    n_01110 = _pair(25, 28)
    n_01111 = _pair(26, 30)
    n_0111 = (27, n_01110, n_01111)
    n_011 = (28, n_0110, n_0111)
    n_01 = (29, n_010, n_011)
    n_0 = (30, n_00, n_01)
    n_10000 = _pair(31, 32)
    n_10001 = _pair(32, 34)
    n_1000 = (33, n_10000, n_10001)
    n_10010 = _pair(34, 36)
    n_10011 = _pair(35, 38)
    n_1001 = (36, n_10010, n_10011)
    n_100 = (37, n_1000, n_1001)
    n_10100 = _pair(38, 40)
    n_10101 = _pair(39, 42)
    n_1010 = (40, n_10100, n_10101)
    n_10110 = _pair(41, 44)
    n_10111 = _pair(42, 46)
    n_1011 = (43, n_10110, n_10111)
    n_101 = (44, n_1010, n_1011)
    n_10 = (45, n_100, n_101)
    return (46, n_0, n_10)


class PLRU:
    """Reproduction of the 47-bit replacement history used for steering."""

    ROOT = _build_tree()

    def __init__(self):
        self.state = [0] * 47
        self.way_page = [None] * 48
        self.ever = set()

    @staticmethod
    def _range(node):
        if node[0] == "l":
            return node[1], node[1]
        return PLRU._range(node[1])[0], PLRU._range(node[2])[1]

    def victim(self):
        node = self.ROOT
        while node[0] != "l":
            idx, c0, c1 = node
            node = c0 if self.state[idx] == 0 else c1
        return node[1]

    def touch(self, w):
        node = self.ROOT
        while node[0] != "l":
            idx, c0, c1 = node
            lo, hi = self._range(c0)
            if lo <= w <= hi:
                self.state[idx] = 1
                node = c0
            else:
                self.state[idx] = 0
                node = c1

    def touch_page(self, page):
        w = self.way_page.index(page)
        self.touch(w)


PATTERNS = (
    0x0000000000000000,
    0xFFFFFFFFFFFFFFFF,
    0xAAAAAAAAAAAAAAAA,
    0x5555555555555555,
    0xFFFF0000FFFF0000,
    0x0000FFFF0000FFFF,
    0xCCCCCCCCCCCCCCCC,
    0x3333333333333333,
)


def make_pattern_entry(i, ctx, s2xlate, mode="normal"):
    pat = PATTERNS[i % len(PATTERNS)]
    if mode == "leveln":
        vpn = ((i & model.mask(11)) << 27) | (pat & model.mask(27))
    else:
        vpn = (((pat & model.mask(20)) << 18)
               | ((i * 0x9E37) & model.mask(18)))
    va = (vpn << 12) | ((pat >> 40) & 0xFFF)
    ppn = (pat ^ (i * 0x9E3779B1)) & model.mask(36)
    k = vpn & 7
    g = pat & 1
    if s2xlate == 0:
        asid = (pat >> 8) & 0xFFFF if g else ctx["satp_asid"]
        vmid = (pat >> 24) & 0x3FFF
    elif s2xlate == 1:
        asid = (pat >> 8) & 0xFFFF if g else ctx["vsatp_asid"]
        vmid = 0
    elif s2xlate == 2:
        asid = (pat >> 8) & 0xFFFF
        vmid = ctx["hgatp_vmid"]
    else:
        asid = (pat >> 8) & 0xFFFF if g else ctx["vsatp_asid"]
        vmid = ctx["hgatp_vmid"]
    safe_s2 = s2xlate == 3
    from_hw = ((pat >> 27) & 1) if s2xlate == 0 else 0
    if mode == "perm":
        s1_r = (pat >> 3) & 1
        s1_w = (pat >> 4) & 1
        s1_x = (pat >> 5) & 1
        s1_u = (pat >> 6) & 1
        s1_a = (pat >> 7) & 1
        s1_d = (pat >> 8) & 1
        s1_v = (pat >> 9) & 1
        s1_pf = (pat >> 10) & 1
        s1_af = (pat >> 11) & 1
        from_hw = 0
    else:
        s1_r = s1_w = s1_x = s1_u = s1_a = s1_d = 1
        s1_v = 1
        s1_pf = 0
        s1_af = 0
    entry = h.make_entry(
        va, ppn, s2xlate=s2xlate, asid=asid, vmid=vmid, g=g,
        s1_pbmt=(pat >> 16) & 3, s2_pbmt=(pat >> 18) & 3,
        s1_r=s1_r, s1_w=s1_w, s1_x=s1_x, s1_u=s1_u, s1_a=s1_a,
        s1_d=s1_d, s1_v=s1_v, s1_pf=s1_pf, s1_af=s1_af,
        s2_r=1 if safe_s2 else (pat >> 20) & 1,
        s2_w=1 if safe_s2 else (pat >> 21) & 1,
        s2_x=1 if safe_s2 else (pat >> 22) & 1,
        s2_a=1 if safe_s2 else (pat >> 23) & 1,
        s2_d=1 if safe_s2 else (pat >> 24) & 1,
        s2_gpf=0 if safe_s2 else (pat >> 25) & 1,
        s2_gaf=0 if safe_s2 else (pat >> 26) & 1,
        getGpa=0, fromHwPrefetch=from_hw)
    if mode == "leveln":
        entry["s1_level"] = pat & 3
        entry["s1_n"] = (pat >> 2) & 1
    else:
        entry["s1_level"] = 0
        entry["s1_n"] = 0
    entry["s1_valididx"] = ((pat >> 28) & 0xFF) | (1 << k)
    entry["s1_pteidx"] = ((pat >> 36) & 0xFF) | (1 << k)
    low = [(ppn >> (3 * j)) & 7 for j in range(8)]
    low[k] = ppn & 7
    entry["s1_ppn_low"] = low
    entry["s2_level"] = 0
    entry["s2_n"] = 0
    return va, entry


async def sweep_phase(env, ctx, s2xlate, rng, steps, exp, act, tag,
                      mode="normal", all_lanes=False):
    await h.configure(env, ctx)
    plru = PLRU()
    entries = []
    present = []

    def do_write(va):
        w = plru.victim()
        old = plru.way_page[w]
        if old is not None:
            present.remove(old)
        plru.way_page[w] = va
        plru.ever.add(w)
        present.append(va)

    for i in range(32):
        va, entry = make_pattern_entry(i, ctx, s2xlate, mode)
        await h.write_entry(env, ctx, entries, entry)
        do_write(va)
        lane = i % 4
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req_page(lane, va))
        assert ev["table_hit"] is True, f"{tag} fill {i} oracle miss"
        exp[f"{tag}f{i}"] = {k: ev[v] for k, v in HIT_FIELDS.items()}
        act[f"{tag}f{i}"] = h.response_map(env, rec, lane, tuple(HIT_FIELDS))
        plru.touch_page(va)
    for j in range(steps):
        p = present[rng.randrange(len(present))]
        await h.drive_cycle(env, requests=[req_page(rng.randrange(4), p)])
        plru.touch_page(p)
        va, entry = make_pattern_entry(32 + j, ctx, s2xlate, mode)
        await h.write_entry(env, ctx, entries, entry)
        do_write(va)
        lane = j % 4
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req_page(lane, va))
        assert ev["table_hit"] is True, f"{tag} steer {j} oracle miss"
        exp[f"{tag}s{j}"] = {k: ev[v] for k, v in HIT_FIELDS.items()}
        act[f"{tag}s{j}"] = h.response_map(env, rec, lane, tuple(HIT_FIELDS))
        plru.touch_page(va)
    assert len(plru.ever) == 48, f"{tag} steering reached {len(plru.ever)} ways"
    if all_lanes:
        for p in present:
            for lane in range(4):
                await h.drive_cycle(env, requests=[req_page(lane, p)])


@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-REPLACE")
async def test_table_depth_and_toggle_sweep(uca_dtlb_load_env, ut_check, request):
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed ^ 0x5A17)
    exp = {}
    act = {}
    ctx0 = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await sweep_phase(env, ctx0, 0, rng, 140, exp, act, "s0",
                      all_lanes=True)
    ctx1 = model.make_context(
        vsatp_mode=8, vsatp_asid=0x34, priv_virt=1, priv_dmode=0)
    await sweep_phase(env, ctx1, 1, rng, 90, exp, act, "s1")
    ctx2 = model.make_context(
        hgatp_mode=8, hgatp_vmid=0x2A, priv_virt=1, vsatp_mode=0,
        priv_dmode=0)
    await sweep_phase(env, ctx2, 2, rng, 90, exp, act, "s2",
                      all_lanes=True)
    ctx3 = model.make_context(
        vsatp_mode=8, vsatp_asid=0x34, hgatp_mode=8, hgatp_vmid=0x2A,
        priv_virt=1, priv_dmode=0)
    await sweep_phase(env, ctx3, 3, rng, 110, exp, act, "s3")
    await sweep_phase(env, ctx0, 0, rng, 80, exp, act, "lv", mode="leveln")
    await sweep_phase(env, ctx0, 0, rng, 80, exp, act, "pm", mode="perm")
    ut_check("M-WRITE-DEPTH", expected=exp, actual=act)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-PRECHECK")
@pytest.mark.scenario("S-WALK-GPA-CAUSE")
async def test_multilane_gpa_prefault_and_port_sweep(uca_dtlb_load_env, ut_check):
    env = uca_dtlb_load_env
    exp = {}
    act = {}
    # --- hyperinst / prefault / command sweep on all lanes ---
    ctx0 = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx0)
    entries = []
    for lane in range(4):
        for k, (cmd, hyper, check, fva_hi) in enumerate((
                (0, 1, 0, 0), (0, 0, 1, 1), (2, 1, 1, 1),
                (1, 0, 1, 1), (5, 1, 0, 0), (6, 0, 0, 0))):
            va = (0x1000 + lane * 0x100 + k) << 12
            fullva = va | (fva_hi << 63)
            req = model.make_request(
                lane=lane, vaddr=va, fullva=fullva, cmd=cmd,
                hyperinst=hyper, checkfullva=check)
            rec, ev = await h.query_cycle_tracked(env, ctx0, entries, req)
            key = f"pf{lane}_{k}"
            exp[key] = {kk: ev[vv] for kk, vv in HIT_FIELDS.items()}
            act[key] = h.response_map(env, rec, lane, tuple(HIT_FIELDS))
    ut_check("M-EXCP-PF-BOUND", expected=exp, actual=act)

    # --- GPA refill on lane 0, 1 and 2 (priority and response muxes) ---
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=7,
        priv_virt=1, priv_dmode=0)
    gpa_exp = {}
    gpa_act = {}
    for lane in (0, 1, 2):
        await h.configure(env, ctx_2s)
        entries = []
        va = 0x0000_5000_0000 | (lane << 8) | 0x111
        vpn = (va >> 12) & model.mask(38)
        ppn = 0x0010_0000 | (vpn & 7)
        entry = h.make_entry(
            va, ppn, s2xlate=3, asid=0x12, vmid=7, s2_gpf=1,
            s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1)
        await h.write_entry(env, ctx_2s, entries, entry)
        req = model.make_request(lane=lane, vaddr=va, fullva=va, cmd=2)
        rec, ev = await h.query_cycle_tracked(env, ctx_2s, entries, req)
        key = f"gpa_l{lane}"
        gpa_exp[key] = {
            **{kk: ev[vv] for kk, vv in HIT_FIELDS.items()},
            "walk_valid": ev["walk_valid"],
            "walk_getGpa": ev["walk_getGpa"],
            "walk_vpn": ev["walk_vpn"],
            "walk_s2xlate": ev["walk_s2xlate"],
        }
        gpa_act[key] = {
            **h.response_map(env, rec, lane, tuple(HIT_FIELDS)),
            "walk_valid": rec.outputs[f"io_ptw_req_{lane}_valid"].as_int(),
            "walk_getGpa": rec.outputs[
                f"io_ptw_req_{lane}_bits_getGpa"].as_int(),
            "walk_vpn": rec.outputs[
                f"io_ptw_req_{lane}_bits_vpn"].as_int(),
            "walk_s2xlate": rec.outputs[
                f"io_ptw_req_{lane}_bits_s2xlate"].as_int(),
        }
        await env.idle(1)
        va_bad = va ^ (1 << 20)
        ret_bad2 = h.make_entry(
            va_bad, 0x0020_0000 | ((va_bad >> 12) & 7),
            s2xlate=2, asid=0x12, vmid=7, s2_gpf=1, getGpa=1)
        await h.drive_cycle(env, requests=None, ret=ret_bad2)
        ret_nonleaf = h.make_entry(
            va_bad, 0x0030_0000 | ((va_bad >> 12) & 7),
            s2xlate=3, asid=0x12, vmid=7, s2_gpf=1, getGpa=1,
            s1_r=0, s1_w=0, s1_x=0, s1_a=1, s1_d=1, s1_u=1,
            s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1)
        ret_nonleaf["s1_level"] = 1
        await h.drive_cycle(env, requests=None, ret=ret_nonleaf)
        ret_match = dict(entry)
        ret_match["getGpa"] = 1
        await h.drive_cycle(env, requests=None, ret=ret_match)
        await env.idle(1)
        # Re-establish occupancy, then match a redirect on this lane to
        # exercise the per-lane need_gpa clear muxes.
        rec2, ev2 = await h.query_cycle_tracked(env, ctx_2s, entries, req)
        assert ev2["walk_valid"] == 1
        cleanup_req = model.make_request(
            lane=lane, vaddr=va_bad, fullva=va_bad, cmd=0, no_translate=1)
        redirect_extra = {
            "io_redirect_valid": 1,
            "io_redirect_bits_level": 1,
            "io_redirect_bits_robIdx_flag": 0,
            "io_redirect_bits_robIdx_value": 0,
            "io_redirect_bits_robIdx_isFormer": 0,
        }
        await h.drive_cycle(
            env, requests=[cleanup_req], extra=redirect_extra)
        await env.idle(1)
    ut_check("M-WALK-GPA-ISSUE", expected=gpa_exp, actual=gpa_act)

    # --- fence and CSR field sweep ---
    await h.configure(env, ctx0)
    for k, (addr, fid) in enumerate((
            (0, 0),
            (model.mask(50), model.mask(16)),
            (0x2AAAAAAAAAAAA, 0xAAAA),
            (0x1555555555555, 0x5555))):
        fields = {
            "io_sfence_valid": 1,
            "io_sfence_bits_rs1": k & 1,
            "io_sfence_bits_rs2": (k >> 1) & 1,
            "io_sfence_bits_addr": addr & model.mask(50),
            "io_sfence_bits_id": fid & model.mask(16),
            "io_sfence_bits_hv": k & 1,
            "io_sfence_bits_hg": (k >> 1) & 1,
        }
        await env.step(h.merge_vectors(h.lane_off_overrides(), fields))
        for _ in range(3):
            await env.step(h.lane_off_overrides())
    csr_patterns = [
        model.make_context(
            satp_mode=8, satp_asid=0xFFFF, vsatp_mode=9, vsatp_asid=0xAAAA,
            hgatp_mode=9, hgatp_vmid=0x3FFF, mbmc_BME=1, mbmc_CMODE=1,
            priv_mxr=1, priv_sum=1, priv_vmxr=1, priv_vsum=1, priv_virt=1,
            priv_virtChanged=1, priv_fenceVirt=1, priv_spvp=1,
            priv_imode=3, priv_dmode=3, pfRefresh_enable=1,
            pmm_mseccfg=3, pmm_menvcfg=3, pmm_henvcfg=3, pmm_hstatus=3,
            pmm_senvcfg=3),
        model.make_context(
            satp_mode=9, satp_asid=0x5555, vsatp_mode=8, vsatp_asid=0x5555,
            hgatp_mode=8, hgatp_vmid=0x2AAA, mbmc_BME=0, mbmc_CMODE=0,
            priv_mxr=0, priv_sum=0, priv_vmxr=0, priv_vsum=0, priv_virt=0,
            priv_virtChanged=0, priv_fenceVirt=0, priv_spvp=0,
            priv_imode=1, priv_dmode=1, pfRefresh_enable=0,
            pmm_mseccfg=1, pmm_menvcfg=2, pmm_henvcfg=1, pmm_hstatus=2,
            pmm_senvcfg=1),
        model.make_context(
            satp_mode=0, satp_asid=0xAAAA, vsatp_mode=0, vsatp_asid=0xFFFF,
            hgatp_mode=0, hgatp_vmid=0x1555, mbmc_BME=1, mbmc_CMODE=0,
            priv_mxr=1, priv_sum=0, priv_vmxr=0, priv_vsum=1, priv_virt=0,
            priv_virtChanged=1, priv_fenceVirt=0, priv_spvp=1,
            priv_imode=0, priv_dmode=0, pfRefresh_enable=1,
            pmm_mseccfg=2, pmm_menvcfg=3, pmm_henvcfg=0, pmm_hstatus=3,
            pmm_senvcfg=2),
    ]
    for ctxp in csr_patterns:
        await h.switch_context(env, ctxp, idle_cycles=3)

    # --- GPA priority muxes with redirect + matching refill / clear ---
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=7,
        priv_virt=1, priv_dmode=0)
    redirect_extra = {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": 1,
        "io_redirect_bits_robIdx_flag": 0,
        "io_redirect_bits_robIdx_value": 0,
        "io_redirect_bits_robIdx_isFormer": 0,
    }
    mux_exp = {}
    mux_act = {}
    mux_cases = [
        ((2, 0, 0, 0), "leaf", True),
        ((2, 0, 0, 0), "nonleaf", True),
        ((2, 2, 0, 0), "leaf", True),
        ((2, 2, 0, 0), "nonleaf", True),
        ((2, 2, 2, 0), "leaf", True),
        ((2, 2, 2, 0), "nonleaf", True),
        ((2, 2, 0, 2), None, False),
        ((2, 0, 2, 2), None, False),
        ((0, 2, 2, 2), None, False),
    ]
    for ci, (cmds, variant, with_ret) in enumerate(mux_cases):
        await h.configure(env, ctx_2s)
        entries = []
        va3 = 0x0000_6000_0000 | (ci << 4) | 0x111
        vpn3 = (va3 >> 12) & model.mask(38)
        entry3 = h.make_entry(
            va3, 0x0010_0000 | (vpn3 & 7), s2xlate=3, asid=0x12,
            vmid=7, s2_gpf=1, s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1)
        await h.write_entry(env, ctx_2s, entries, entry3)
        req3 = model.make_request(lane=3, vaddr=va3, fullva=va3, cmd=2)
        rec, ev = await h.query_cycle_tracked(env, ctx_2s, entries, req3)
        key = f"g{ci}"
        mux_exp[key] = {kk: ev[vv] for kk, vv in HIT_FIELDS.items()}
        mux_act[key] = h.response_map(env, rec, 3, tuple(HIT_FIELDS))
        await env.idle(1)
        reg_reqs = []
        for lane in range(4):
            reg_reqs.append(model.make_request(
                lane=lane, vaddr=0x0000_6200_0000 | (lane << 8) | ci,
                fullva=0x0000_6200_0000 | (lane << 8) | ci,
                cmd=cmds[lane], no_translate=1))
        await h.drive_cycle(env, requests=reg_reqs)
        ret = None
        if with_ret:
            ret = dict(entry3)
            ret["getGpa"] = 1
            if variant == "nonleaf":
                ret["s1_perm_r"] = 0
                ret["s1_perm_x"] = 0
                ret["s1_perm_w"] = 0
            else:
                ret["s1_perm_w"] = 1
        await h.drive_cycle(
            env, requests=None, ret=ret, extra=redirect_extra)
        await env.idle(1)
    # Non-leaf matching refill without redirect (else branch of _GEN_39).
    await h.configure(env, ctx_2s)
    entries = []
    va_nl = 0x0000_6300_0000 | 0x111
    vpn_nl = (va_nl >> 12) & model.mask(38)
    entry_nl = h.make_entry(
        va_nl, 0x0010_0000 | (vpn_nl & 7), s2xlate=3, asid=0x12,
        vmid=7, s2_gpf=1, s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1)
    await h.write_entry(env, ctx_2s, entries, entry_nl)
    req_nl = model.make_request(lane=3, vaddr=va_nl, fullva=va_nl, cmd=2)
    rec, ev = await h.query_cycle_tracked(env, ctx_2s, entries, req_nl)
    mux_exp["else_nl"] = {kk: ev[vv] for kk, vv in HIT_FIELDS.items()}
    mux_act["else_nl"] = h.response_map(env, rec, 3, tuple(HIT_FIELDS))
    await env.idle(1)
    ret_nl = dict(entry_nl)
    ret_nl["getGpa"] = 1
    ret_nl["s1_perm_r"] = 0
    ret_nl["s1_perm_x"] = 0
    ret_nl["s1_perm_w"] = 0
    await h.drive_cycle(env, requests=None, ret=ret_nl)
    await env.idle(1)
    ut_check("M-WALK-GPA-ISSUE", expected=mux_exp, actual=mux_act)

    # --- randomized fill with lane-1 queries (all replacement ways) ---
    await h.configure(env, ctx0)
    entries = []
    rng2 = Random(0xC0FFEE)
    for i in range(240):
        if i >= 4:
            p = 0x0000_8000_0000 | ((i - 1 - rng2.randrange(4)) << 12)
            await h.drive_cycle(
                env, requests=[req_page(rng2.randrange(4), p)])
        va = 0x0000_8000_0000 | (i << 12)
        vpn = (va >> 12) & model.mask(38)
        entry = h.make_entry(
            va, 0x0040_0000 | (vpn & 7), s2xlate=0, asid=0x12)
        await h.write_entry(env, ctx0, entries, entry)
        await h.drive_cycle(env, requests=[req_page(1, va)])

    # --- multi-hit responses on every lane ---
    await h.configure(env, ctx0)
    entries = []
    va = 0x0000_7000_0000 | 0x111
    vpn = (va >> 12) & model.mask(38)
    entry = h.make_entry(
        va, 0x0010_0000 | (vpn & 7), s2xlate=0, asid=0x12)
    await h.write_entry(env, ctx0, entries, entry)
    await h.drive_cycle(env, requests=[req_page(0, va)])
    await h.write_entry(env, ctx0, entries, entry)
    for lane in range(4):
        await h.drive_cycle(env, requests=[req_page(lane, va)])
    for lane in range(4):
        await h.drive_cycle(env, requests=[req_page(lane, 0x9000)])
    await env.finish(observe_cycles=1)
