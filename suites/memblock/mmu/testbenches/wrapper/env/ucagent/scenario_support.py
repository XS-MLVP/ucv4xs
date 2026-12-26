"""Shared scenario stimulus and comparison helpers for TlbStorageWrapper tests.

Stimulus construction and independent expected values come from the
verification specification and the independent reference model. Nothing here
reads DUT internal registers.
"""

from __future__ import annotations

from typing import Any

from suites.memblock.mmu.testbenches.wrapper.env.ucagent import (
    Context,
    FenceRequest,
    ReadRequest,
    WriteRequest,
    make_write,
)
from suites.memblock.mmu.testbenches.wrapper.env.ucagent.coverage_sampler import CoverageTracker
from suites.memblock.mmu.testbenches.wrapper.env.ucagent.reference import ALL_RESPONSE_FIELDS, TlbReferenceModel


DATA_FIELDS = tuple(
    name for name in ALL_RESPONSE_FIELDS if name not in ("hit", "multiHit")
)


def _coverage_tracker(env):
    tracker = getattr(env, "_coverage_tracker", None)
    if tracker is None and getattr(env, "coverage", None) is not None:
        tracker = CoverageTracker(env.coverage)
        env._coverage_tracker = tracker
    return tracker


def ctx(
    *,
    satp_asid: int = 0,
    vsatp_asid: int = 0,
    hgatp_vmid: int = 0,
    mbmc_BME: int = 0,
    mbmc_CMODE: int = 0,
    priv_fenceVirt: int = 0,
    pfRefresh_enable: int = 0,
) -> Context:
    return Context(
        satp_asid=satp_asid,
        vsatp_asid=vsatp_asid,
        hgatp_vmid=hgatp_vmid,
        mbmc_BME=mbmc_BME,
        mbmc_CMODE=mbmc_CMODE,
        priv_fenceVirt=priv_fenceVirt,
        pfRefresh_enable=pf_refresh(pfRefresh_enable),
    )


def pf_refresh(value: int) -> int:
    return value


def fence(
    *,
    valid: int = 1,
    rs1: int = 0,
    rs2: int = 0,
    addr: int = 0,
    id: int = 0,
    hv: int = 0,
    hg: int = 0,
) -> FenceRequest:
    return FenceRequest(
        valid=valid,
        rs1=rs1,
        rs2=rs2,
        addr=addr,
        id=id,
        hv=hv,
        hg=hg,
    )


def read_req(vpn: int, mode: int = 0, valid: int = 1) -> ReadRequest:
    return ReadRequest(valid=valid, vpn=vpn, s2xlate=mode)


def page_vpn(tag_top: int, *, seg1: int = 0, seg2: int = 0, low: int = 0) -> int:
    """Build a 38-bit vpn with tag segments top11/9/9/low6 and low3 sector."""
    tag_top &= 0x7FF
    seg1 &= 0x1FF
    seg2 &= 0x1FF
    low &= 0x3F
    return (
        (tag_top << 27)
        | (seg1 << 18)
        | (seg2 << 9)
        | (low << 3)
        | 0
    )


def page_write(
    vpn: int,
    *,
    mode: int = 0,
    level: int = 3,
    n: int = 0,
    asid: int = 0,
    vmid: int = 0,
    perm_g: int = 0,
    valididx: int = 0xFF,
    pteidx: int = 0xFF,
    s1_ppn: int = 0x1A2B3C45,
    s2_ppn: int = 0x2C3D4E56,
    s2_tag: int | None = None,
    s1_tag: int | None = None,
    s2_level: int | None = None,
    s2_n: int | None = None,
    s2_vmid: int | None = None,
    s1_pf: int = 0,
    s1_af: int = 0,
    s1_v: int = 1,
    s2_gpf: int = 0,
    s2_gaf: int = 0,
    from_hw_prefetch: int = 0,
    pbmt: int = 1,
    g_pbmt: int = 2,
    s1_perms: tuple[int, int, int, int, int] | None = None,
    s2_perms: tuple[int, int, int, int, int] | None = None,
    ppn_low_base: int = 1,
) -> WriteRequest:
    """Build a complete legal write payload for one page entry."""
    tag35 = (vpn >> 3) if s1_tag is None else s1_tag
    tag38 = (vpn & ((1 << 38) - 1)) if s2_tag is None else s2_tag
    if s2_level is None:
        s2_level = level
    if s2_n is None:
        s2_n = n
    if s2_vmid is None:
        s2_vmid = vmid
    if s1_perms is None:
        # d, a, u, x, w, r -> choose d,a,x,w,r set, u clear
        s1_perms = (1, 1, 0, 1, 1, 1)
    if s2_perms is None:
        s2_perms = (1, 1, 1, 1, 1)
    d1, a1, u1, x1, w1, r1 = s1_perms
    d2, a2, x2, w2, r2 = s2_perms
    return make_write(
        valid=1,
        s2xlate=mode,
        s1_entry_tag=tag35 & ((1 << 35) - 1),
        s1_entry_asid=asid,
        s1_entry_vmid=vmid,
        s1_entry_n=n,
        s1_entry_pbmt=pbmt,
        s1_entry_perm_d=d1,
        s1_entry_perm_a=a1,
        s1_entry_perm_g=perm_g,
        s1_entry_perm_u=u1,
        s1_entry_perm_x=x1,
        s1_entry_perm_w=w1,
        s1_entry_perm_r=r1,
        s1_entry_level=level,
        s1_entry_v=s1_v,
        s1_entry_ppn=s1_ppn & ((1 << 41) - 1),
        s1_ppn_low_0=(ppn_low_base + 0) & 7,
        s1_ppn_low_1=(ppn_low_base + 1) & 7,
        s1_ppn_low_2=(ppn_low_base + 2) & 7,
        s1_ppn_low_3=(ppn_low_base + 3) & 7,
        s1_ppn_low_4=(ppn_low_base + 4) & 7,
        s1_ppn_low_5=(ppn_low_base + 5) & 7,
        s1_ppn_low_6=(ppn_low_base + 6) & 7,
        s1_ppn_low_7=(ppn_low_base + 7) & 7,
        s1_valididx_0=(valididx >> 0) & 1,
        s1_valididx_1=(valididx >> 1) & 1,
        s1_valididx_2=(valididx >> 2) & 1,
        s1_valididx_3=(valididx >> 3) & 1,
        s1_valididx_4=(valididx >> 4) & 1,
        s1_valididx_5=(valididx >> 5) & 1,
        s1_valididx_6=(valididx >> 6) & 1,
        s1_valididx_7=(valididx >> 7) & 1,
        s1_pteidx_0=(pteidx >> 0) & 1,
        s1_pteidx_1=(pteidx >> 1) & 1,
        s1_pteidx_2=(pteidx >> 2) & 1,
        s1_pteidx_3=(pteidx >> 3) & 1,
        s1_pteidx_4=(pteidx >> 4) & 1,
        s1_pteidx_5=(pteidx >> 5) & 1,
        s1_pteidx_6=(pteidx >> 6) & 1,
        s1_pteidx_7=(pteidx >> 7) & 1,
        s1_pf=s1_pf,
        s1_af=s1_af,
        s2_entry_tag=tag38 & ((1 << 38) - 1),
        s2_entry_vmid=s2_vmid,
        s2_entry_n=s2_n,
        s2_entry_pbmt=g_pbmt,
        s2_entry_ppn=s2_ppn & ((1 << 38) - 1),
        s2_entry_perm_d=d2,
        s2_entry_perm_a=a2,
        s2_entry_perm_x=x2,
        s2_entry_perm_w=w2,
        s2_entry_perm_r=r2,
        s2_entry_level=s2_level,
        s2_gpf=s2_gpf,
        s2_gaf=s2_gaf,
        fromHwPrefetch=from_hw_prefetch,
    )


def matching_context(
    *,
    mode: int,
    asid: int,
    vmid: int,
    perm_g: int = 0,
) -> Context:
    """Context that matches a stored entry of the given mode/identity."""
    if mode == 0:
        return ctx(satp_asid=0 if perm_g else asid)
    return ctx(
        vsatp_asid=0 if (perm_g or mode == 2) else asid,
        hgatp_vmid=vmid,
    )


def compare_outputs(
    env,
    matrix_id: str,
    expected: dict[str, int],
    actual: dict[str, int | None],
    *,
    full: bool = False,
    fields: tuple[str, ...] | None = None,
) -> dict[str, int]:
    selected = {"hit": actual["hit"], "multiHit": actual["multiHit"]}
    expected_selected = {
        "hit": expected["hit"],
        "multiHit": expected["multiHit"],
    }
    if expected["hit"] == 1:
        if fields is not None:
            use = fields
        elif full:
            use = DATA_FIELDS
        else:
            use = ("s2xlate",)
        for name in use:
            expected_selected[name] = expected[name]
            selected[name] = actual[name]
    env.check_response(matrix_id, expected=expected_selected, actual=selected)
    return selected


async def reset_both(
    env,
    model: TlbReferenceModel,
    *,
    cycles: int = 1,
    context: Context | None = None,
) -> None:
    c = context if context is not None else ctx()
    records = await env.reset(cycles=cycles, context=c)
    tracker = _coverage_tracker(env)
    for rec in records:
        exp = model.step(
            read=None,
            write=None,
            fence=None,
            context=c,
            pf_clear=0,
            reset=rec.reset,
        )
        if tracker is not None:
            tracker.on_cycle(rec, exp, model, compared=False)


async def drive(
    env,
    model: TlbReferenceModel,
    *,
    read: ReadRequest | None = None,
    write: WriteRequest | None = None,
    fence_req: FenceRequest | None = None,
    context: Context | None = None,
    pf_clear: int = 0,
    reset: int = 0,
    matrix_id: str | None = None,
    full: bool = False,
    fields: tuple[str, ...] | None = None,
):
    c = context if context is not None else ctx()
    rec = await env.cycle(
        read=read,
        write=write,
        fence=fence_req,
        context=c,
        pf_clear=pf_clear,
        reset=reset,
    )
    exp = model.step(
        read=read,
        write=write,
        fence=fence_req,
        context=c,
        pf_clear=pf_clear,
        reset=reset,
    )
    tracker = _coverage_tracker(env)
    if tracker is not None:
        tracker.on_cycle(
            rec,
            exp,
            model,
            compared=bool(matrix_id is not None and rec.read.valid),
        )
    if matrix_id is not None and rec.read.valid:
        compare_outputs(
            env,
            matrix_id,
            exp,
            rec.outputs,
            full=full,
            fields=fields,
        )
    return rec, exp


async def read_check(
    env,
    model: TlbReferenceModel,
    vpn: int,
    *,
    mode: int = 0,
    context: Context | None = None,
    matrix_id: str,
    full: bool = False,
    fields: tuple[str, ...] | None = None,
):
    return await drive(
        env,
        model,
        read=read_req(vpn, mode),
        context=context,
        matrix_id=matrix_id,
        full=full,
        fields=fields,
    )


async def spaced_write(
    env,
    model: TlbReferenceModel,
    write: WriteRequest,
    *,
    context: Context | None = None,
    matrix_id: str | None = None,
    full: bool = False,
):
    """Write one entry and insert an idle beat so its touch is applied."""
    rec, exp = await drive(
        env,
        model,
        write=write,
        context=context,
        matrix_id=None,
    )
    # Do not compare write beat (no read valid); idle applies pending write touch.
    await drive(env, model, context=context)
    if matrix_id is not None:
        # Optional read-back comparison is left to caller; no output here.
        return rec, exp
    return rec, exp
