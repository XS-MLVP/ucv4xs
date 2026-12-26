"""P-SIDE Protect scenarios (FC-PIPE-PROTECT) on the real TLB_1 DUT."""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h

LANES = (0, 1, 2, 3)


def pmp_vals(record, lane, fields=("valid", "addr", "cmd", "mode")):
    out = {}
    if "valid" in fields:
        out["valid"] = record.outputs[f"io_pmp_{lane}_valid"].as_int()
    if "addr" in fields:
        out["addr"] = record.outputs[f"io_pmp_{lane}_bits_addr"].as_int()
    if "cmd" in fields:
        out["cmd"] = record.outputs[f"io_pmp_{lane}_bits_cmd"].as_int()
    if "mode" in fields:
        out["mode"] = record.outputs[f"io_pmpMode_{lane}"].as_int()
    return out


def reqs_for_cycle(fields_by_lane):
    reqs = []
    for lane, overrides in fields_by_lane.items():
        fields = {
            "lane": lane,
            "vaddr": overrides.get("vaddr", 0x1000 + lane * 0x1000),
            "fullva": overrides.get("fullva", 0x1000 + lane * 0x1000),
            "cmd": 0,
        }
        fields.update(overrides)
        reqs.append(model.make_request(**fields))
    return reqs


@pytest.mark.asyncio
@pytest.mark.scenario("S-PROTECT-NORMAL")
async def test_protect_normal(uca_dtlb_load_env, ut_check):
    """Non-direct Protect valid equals response qualification, addr is the
    first physical address (not live pmp_addr), and HLVX maps cmd to 7."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []

    # --- M-PMP-VALID: valid follows each lane's response qualification ---
    cycles = [
        {0: {"vaddr": 0x1000, "fullva": 0x1000}},
        {0: {"vaddr": 0x2000, "fullva": 0x2000},
         2: {"vaddr": 0x3000, "fullva": 0x3000}},
        {},
    ]
    valid_expected = {}
    valid_actual = {}
    for idx, fields in enumerate(cycles):
        reqs = reqs_for_cycle(fields)
        rec = await h.drive_cycle(env, requests=reqs)
        for lane in LANES:
            if lane in fields:
                req = model.make_request(lane=lane, **fields[lane])
            else:
                req = model.make_request(lane=lane, vaddr=0, fullva=0)
                req["req_valid"] = 0
            expected = model.protect_expect(
                ctx, req, entries=entries, ret=None)["valid"]
            valid_expected[f"c{idx}_lane{lane}"] = expected
            valid_actual[f"c{idx}_lane{lane}"] = pmp_vals(
                rec, lane, ("valid",))["valid"]
    ut_check("M-PMP-VALID", expected=valid_expected, actual=valid_actual)

    # --- M-PMP-ADDR-NORMAL ---
    # Same-cycle Return bypass gives a known physical address per lane; the
    # live pmp_addr values differ and must be ignored in the non-direct path.
    vaddr = 0x0000_0000_5678 | 0x123
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0001_2340 | (vpn & 7)
    ret = h.make_entry(vaddr, ppn, s2xlate=0, asid=0x12, s1_u=1)
    reqs = []
    pmp_addrs = {}
    for lane in LANES:
        pmp = 0x0000_00FF_EDCB_A980 | (lane << 8) | 0x11
        pmp_addrs[lane] = pmp
        reqs.append(model.make_request(
            lane=lane, vaddr=vaddr, fullva=vaddr, cmd=0, pmp_addr=pmp))
    rec = await h.drive_cycle(env, requests=reqs, ret=ret)
    addr_expected = {}
    addr_actual = {}
    for lane in LANES:
        ev = model.evaluate(ctx, reqs[lane], entries=entries, ret=ret)
        pe = model.protect_expect(
            ctx, reqs[lane], entries=entries, ret=ret,
            live_pmp_addr=pmp_addrs[lane])
        assert ev["bypass_hit"] is True
        addr_expected[f"lane{lane}_addr"] = pe["addr"]
        addr_actual[f"lane{lane}_addr"] = pmp_vals(
            rec, lane, ("addr",))["addr"]
    ut_check("M-PMP-ADDR-NORMAL", expected=addr_expected,
             actual=addr_actual)

    # --- M-PMP-CMD-HLVX ---
    cmd_reqs = [
        model.make_request(lane=0, vaddr=0x9000, fullva=0x9000,
                           cmd=0, hlvx=0),
        model.make_request(lane=1, vaddr=0x9000, fullva=0x9000,
                           cmd=1, hlvx=1),
        model.make_request(lane=2, vaddr=0x9000, fullva=0x9000,
                           cmd=2, hlvx=0),
        model.make_request(lane=3, vaddr=0x9000, fullva=0x9000,
                           cmd=5, hlvx=1),
    ]
    rec_cmd = await h.drive_cycle(env, requests=cmd_reqs)
    cmd_expected = {}
    cmd_actual = {}
    for lane, req in enumerate(cmd_reqs):
        pe = model.protect_expect(
            ctx, req, entries=entries, ret=None)
        cmd_expected[f"lane{lane}_cmd"] = pe["cmd"]
        cmd_actual[f"lane{lane}_cmd"] = pmp_vals(
            rec_cmd, lane, ("cmd",))["cmd"]
    ut_check("M-PMP-CMD-HLVX", expected=cmd_expected, actual=cmd_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-PROTECT-DIRECT")
async def test_protect_direct(uca_dtlb_load_env, ut_check):
    """Direct path takes the response-cycle real-time pmp_addr; alternating
    direct/normal cycles do not contaminate each other."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=0, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []

    samples = [
        # name, per-lane req overrides (pmp_addr/vaddr/no_translate)
        ("direct0", {
            0: {"no_translate": 1, "pmp_addr": 0x0000_0001_1111_0001},
            1: {"no_translate": 1, "pmp_addr": 0x0000_0002_2222_0002},
            2: {"no_translate": 1, "pmp_addr": 0x0000_0003_3333_0003},
            3: {"no_translate": 1, "pmp_addr": 0x0000_0004_4444_0004},
        }),
        ("normal1", {
            0: {"vaddr": 0x0000_5000_0001,
                "pmp_addr": 0x0000_00AA_0000_0001},
            1: {"vaddr": 0x0000_6000_0002,
                "pmp_addr": 0x0000_00AA_0000_0002},
            2: {"vaddr": 0x0000_7000_0003,
                "pmp_addr": 0x0000_00AA_0000_0003},
            3: {"vaddr": 0x0000_8000_0004,
                "pmp_addr": 0x0000_00AA_0000_0004},
        }),
        ("direct2", {
            0: {"no_translate": 1, "pmp_addr": 0x0000_0005_5555_0005},
            1: {"no_translate": 1, "pmp_addr": 0x0000_0006_6666_0006},
            2: {"no_translate": 1, "pmp_addr": 0x0000_0007_7777_0007},
            3: {"no_translate": 1, "pmp_addr": 0x0000_0008_8888_0008},
        }),
        ("mixed3", {
            0: {"no_translate": 1, "pmp_addr": 0x0000_0009_9999_0009},
            1: {"vaddr": 0x0000_A000_0001,
                "pmp_addr": 0x0000_00BB_0000_0001},
            2: {"no_translate": 1, "pmp_addr": 0x0000_000A_AAAA_000A},
            3: {"vaddr": 0x0000_B000_0002,
                "pmp_addr": 0x0000_00BB_0000_0002},
        }),
        ("direct_cmd", {
            0: {"no_translate": 1, "cmd": 1,
                "pmp_addr": 0x0000_000B_BBBB_000B},
            1: {"no_translate": 1, "cmd": 2,
                "pmp_addr": 0x0000_000C_CCCC_000C},
            2: {"no_translate": 1, "cmd": 5, "hlvx": 1,
                "pmp_addr": 0x0000_000D_DDDD_000D},
            3: {"no_translate": 1, "cmd": 2,
                "pmp_addr": 0x0000_000E_EEEE_000E},
        }),
    ]

    direct_expected = {}
    direct_actual = {}
    alt_expected = {}
    alt_actual = {}
    for name, per_lane in samples:
        reqs = reqs_for_cycle(per_lane)
        rec = await h.drive_cycle(env, requests=reqs)
        for lane in LANES:
            req = next(r for r in reqs if r["lane"] == lane)
            pe = model.protect_expect(
                ctx, req, entries=entries, ret=None,
                live_pmp_addr=req["pmp_addr"])
            exp = {"valid": pe["valid"], "addr": pe["addr"],
                   "cmd": pe["cmd"]}
            act = pmp_vals(rec, lane, ("valid", "addr", "cmd"))
            alt_expected[f"{name}_lane{lane}"] = exp
            alt_actual[f"{name}_lane{lane}"] = act
            if name in ("direct0", "direct2", "direct_cmd"):
                direct_expected[f"{name}_lane{lane}"] = exp
                direct_actual[f"{name}_lane{lane}"] = act
    ut_check("M-PMP-DIRECT-ADDR", expected=direct_expected,
             actual=direct_actual)
    ut_check("M-PMP-DIRECT-ALT", expected=alt_expected, actual=alt_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-PROTECT-IDLE-DIRECT")
async def test_protect_idle_direct(uca_dtlb_load_env, ut_check):
    """A registered direct select from an idle or bundle-cancelled cycle still
    asserts next-cycle Protect with live pmp_addr and old/payload command."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=0, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []

    idle_expected = {}
    idle_actual = {}
    cmd_expected = {}
    cmd_actual = {}

    # Register an old payload with hlvx=1, cmd=2, then drive an idle cycle with
    # direct select on lanes 0 and 2.
    setup_a = model.make_request(
        lane=0, vaddr=0x1000, fullva=0x1000, cmd=2, hlvx=1,
        no_translate=0)
    setup_a2 = model.make_request(
        lane=2, vaddr=0x1800, fullva=0x1800, cmd=0, hlvx=0,
        no_translate=0)
    await h.drive_cycle(env, requests=[setup_a, setup_a2])
    p_idle0 = 0x0000_0001_ABCD_0001
    p_idle2 = 0x0000_0002_CDEF_0002
    rec_idle = await env.step(h.merge_vectors(
        h.lane_off_overrides(),
        {
            "io_requestor_0_req_bits_no_translate": 1,
            "io_requestor_0_req_bits_pmp_addr": p_idle0,
            "io_requestor_2_req_bits_no_translate": 1,
            "io_requestor_2_req_bits_pmp_addr": p_idle2,
        },
    ))
    req_idle0 = model.make_request(
        lane=0, vaddr=0, fullva=0, no_translate=1, pmp_addr=p_idle0)
    req_idle0["req_valid"] = 0
    req_idle2 = model.make_request(
        lane=2, vaddr=0, fullva=0, no_translate=1, pmp_addr=p_idle2)
    req_idle2["req_valid"] = 0
    pe0 = model.protect_expect(
        ctx, req_idle0, entries=entries, ret=None,
        live_pmp_addr=p_idle0, prev_cmd=2, prev_hlvx=1)
    pe2 = model.protect_expect(
        ctx, req_idle2, entries=entries, ret=None,
        live_pmp_addr=p_idle2, prev_cmd=0, prev_hlvx=0)
    idle_expected["idle_lane0"] = {
        "valid": pe0["valid"], "addr": pe0["addr"]}
    idle_actual["idle_lane0"] = pmp_vals(rec_idle, 0, ("valid", "addr"))
    idle_expected["idle_lane2"] = {
        "valid": pe2["valid"], "addr": pe2["addr"]}
    idle_actual["idle_lane2"] = pmp_vals(rec_idle, 2, ("valid", "addr"))
    cmd_expected["idle_lane0"] = pe0["cmd"]
    cmd_actual["idle_lane0"] = pmp_vals(rec_idle, 0, ("cmd",))["cmd"]
    cmd_expected["idle_lane2"] = pe2["cmd"]
    cmd_actual["idle_lane2"] = pmp_vals(rec_idle, 2, ("cmd",))["cmd"]

    # Register an old payload with hlvx=0, cmd=3, then idle direct again.
    setup_b = model.make_request(
        lane=0, vaddr=0x2000, fullva=0x2000, cmd=3, hlvx=0,
        no_translate=0)
    await h.drive_cycle(env, requests=[setup_b])
    p_idle_b = 0x0000_0003_1357_0003
    rec_idle_b = await env.step(h.merge_vectors(
        h.lane_off_overrides(),
        {
            "io_requestor_0_req_bits_no_translate": 1,
            "io_requestor_0_req_bits_pmp_addr": p_idle_b,
        },
    ))
    req_idle_b = model.make_request(
        lane=0, vaddr=0, fullva=0, no_translate=1, pmp_addr=p_idle_b)
    req_idle_b["req_valid"] = 0
    pe_b = model.protect_expect(
        ctx, req_idle_b, entries=entries, ret=None,
        live_pmp_addr=p_idle_b, prev_cmd=3, prev_hlvx=0)
    idle_expected["idle_old_cmd3"] = {
        "valid": pe_b["valid"], "addr": pe_b["addr"]}
    idle_actual["idle_old_cmd3"] = pmp_vals(
        rec_idle_b, 0, ("valid", "addr"))
    cmd_expected["idle_old_cmd3"] = pe_b["cmd"]
    cmd_actual["idle_old_cmd3"] = pmp_vals(rec_idle_b, 0, ("cmd",))["cmd"]

    # Bundle-cancelled cycle with direct=1.
    p_cancel = 0x0000_0004_2468_0004
    req_cancel = model.make_request(
        lane=0, vaddr=0x3000, fullva=0x3000, cmd=2, hlvx=1,
        kill=1, no_translate=1, pmp_addr=p_cancel)
    rec_cancel = await h.drive_cycle(env, requests=[req_cancel])
    pe_c = model.protect_expect(
        ctx, req_cancel, entries=entries, ret=None,
        live_pmp_addr=p_cancel)
    idle_expected["cancelled_lane0"] = {
        "valid": pe_c["valid"], "addr": pe_c["addr"]}
    idle_actual["cancelled_lane0"] = pmp_vals(
        rec_cancel, 0, ("valid", "addr"))
    cmd_expected["cancelled_lane0"] = pe_c["cmd"]
    cmd_actual["cancelled_lane0"] = pmp_vals(
        rec_cancel, 0, ("cmd",))["cmd"]

    ut_check("M-PMP-DIRECT-IDLE", expected=idle_expected,
             actual=idle_actual)
    ut_check("M-PMP-DIRECT-IDLE-CMD", expected=cmd_expected,
             actual=cmd_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-PROTECT-MODE")
async def test_protect_mode(uca_dtlb_load_env, ut_check):
    """io_pmpMode selects delayed data privilege for prefetch/non-special and
    delayed virtual privilege for special virtual accesses."""
    env = uca_dtlb_load_env
    ctx1 = model.make_context(
        priv_dmode=1, priv_spvp=0, priv_virt=0, satp_mode=0)
    ctx2 = model.make_context(
        priv_dmode=0, priv_spvp=1, priv_virt=0, satp_mode=0)

    expected = {}
    actual = {}

    async def run_cycle(label, ctx):
        reqs = [
            model.make_request(
                lane=0, vaddr=0x1000, fullva=0x1000, cmd=0,
                hyperinst=0, fromHwPrefetch=0),
            model.make_request(
                lane=1, vaddr=0x2000, fullva=0x2000, cmd=0,
                hyperinst=1, fromHwPrefetch=0),
            model.make_request(
                lane=2, vaddr=0x3000, fullva=0x3000, cmd=0,
                hyperinst=1, fromHwPrefetch=1),
            model.make_request(
                lane=3, vaddr=0x4000, fullva=0x4000, cmd=0,
                hyperinst=1, kill=1, fromHwPrefetch=0),
        ]
        rec = await h.drive_cycle(env, requests=reqs)
        for lane, req in enumerate(reqs):
            pe = model.protect_expect(ctx, req, entries=[], ret=None)
            expected[f"{label}_lane{lane}"] = pe["mode"]
            actual[f"{label}_lane{lane}"] = pmp_vals(
                rec, lane, ("mode",))["mode"]

    await h.configure(env, ctx1)
    await run_cycle("ctx1", ctx1)
    await h.switch_context(env, ctx2)
    await run_cycle("ctx2", ctx2)
    ut_check("M-PMP-MODE", expected=expected, actual=actual)
    await env.finish(observe_cycles=1)
