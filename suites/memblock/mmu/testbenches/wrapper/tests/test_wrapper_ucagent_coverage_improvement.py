"""Deterministic native-coverage improvement test for TlbStorageWrapper.

The case drives legal fills across all 48 ways with diverse payload patterns
(modes 0-3, level/N, sector/PTE masks, PPN/permission fields, fault and
prefetch sources), exercises a full-table duplicate conflict and clear, toggles
fence/context input bits, and finishes with a normal full-field read compare.
Expected values come only from the independent reference model; comparisons
use the planned matrix ids.
"""

import pytest

from suites.memblock.mmu.testbenches.wrapper.env.ucagent import make_write
from suites.memblock.mmu.testbenches.wrapper.env.ucagent.reference import TlbReferenceModel
from suites.memblock.mmu.testbenches.wrapper.env.ucagent.scenario_support import (
    ctx,
    drive,
    fence,
    page_vpn,
    page_write,
    read_check,
    read_req,
    reset_both,
)


def _write_zero(mode, *, level=0, n=0):
    return make_write(
        valid=1,
        s2xlate=mode,
        s1_entry_level=level,
        s1_entry_n=n,
        s2_entry_level=level,
        s2_entry_n=n,
    )


def _write_all_ones(mode, *, level=0, n=0):
    return make_write(
        valid=1,
        s2xlate=mode,
        s1_entry_tag=(1 << 35) - 1,
        s1_entry_asid=(1 << 16) - 1,
        s1_entry_vmid=(1 << 14) - 1,
        s1_entry_n=n,
        s1_entry_pbmt=0x3,
        s1_entry_perm_d=1,
        s1_entry_perm_a=1,
        s1_entry_perm_g=1,
        s1_entry_perm_u=1,
        s1_entry_perm_x=1,
        s1_entry_perm_w=1,
        s1_entry_perm_r=1,
        s1_entry_level=level,
        s1_entry_v=1,
        s1_entry_ppn=(1 << 41) - 1,
        s1_ppn_low_0=7,
        s1_ppn_low_1=7,
        s1_ppn_low_2=7,
        s1_ppn_low_3=7,
        s1_ppn_low_4=7,
        s1_ppn_low_5=7,
        s1_ppn_low_6=7,
        s1_ppn_low_7=7,
        s1_valididx_0=1,
        s1_valididx_1=1,
        s1_valididx_2=1,
        s1_valididx_3=1,
        s1_valididx_4=1,
        s1_valididx_5=1,
        s1_valididx_6=1,
        s1_valididx_7=1,
        s1_pteidx_0=1,
        s1_pteidx_1=1,
        s1_pteidx_2=1,
        s1_pteidx_3=1,
        s1_pteidx_4=1,
        s1_pteidx_5=1,
        s1_pteidx_6=1,
        s1_pteidx_7=1,
        s1_pf=1,
        s1_af=1,
        s2_entry_tag=(1 << 38) - 1,
        s2_entry_vmid=(1 << 14) - 1,
        s2_entry_n=n,
        s2_entry_pbmt=0x3,
        s2_entry_ppn=(1 << 38) - 1,
        s2_entry_perm_d=1,
        s2_entry_perm_a=1,
        s2_entry_perm_x=1,
        s2_entry_perm_w=1,
        s2_entry_perm_r=1,
        s2_entry_level=level,
        s2_gpf=1,
        s2_gaf=1,
        fromHwPrefetch=1,
    )


def _ctx_ones():
    return ctx(
        satp_asid=0xFFFF,
        vsatp_asid=0xFFFF,
        hgatp_vmid=0xFFFF,
        mbmc_BME=1,
        mbmc_CMODE=1,
        priv_fenceVirt=1,
        pfRefresh_enable=1,
    )


_VARIANTS = (
    (lambda: _write_zero(0), False),
    (lambda: _write_all_ones(0), True),
    (lambda: _write_zero(1), False),
    (lambda: _write_all_ones(2), True),
    (lambda: _write_zero(2), False),
    (lambda: _write_zero(3), False),
    (lambda: _write_all_ones(0, level=3, n=1), True),
    (lambda: _write_zero(0), False),
)


@pytest.mark.scenario(
    "S-FILL-MODE-FIELDS",
    "S-FILL-TREE-REUSE",
    "S-REJECT-DUP",
    "S-REJECT-PF-CLEAR",
    "S-FENCE-TYPES",
)
async def test_native_toggle_fill_and_ports(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()
    await reset_both(env, model)

    counts = [0] * 48
    for _ in range(4000):
        if all(c >= len(_VARIANTS) for c in counts):
            break
        way = model.tree.select()
        idx = counts[way]
        if idx < len(_VARIANTS):
            build, ones = _VARIANTS[idx]
            payload = build()
            counts[way] += 1
        else:
            payload = _write_zero(0)
            ones = False
        context = _ctx_ones() if ones else ctx()
        await drive(env, model, write=payload, context=context)
        await drive(env, model)
    else:
        raise AssertionError(f"variant schedule did not complete: {counts}")

    fault_write = make_write(
        valid=1,
        s2xlate=0,
        s1_pf=1,
        fromHwPrefetch=1,
    )
    fault_done = [False] * 48
    for _ in range(600):
        if all(fault_done):
            break
        way = model.tree.select()
        await drive(env, model, write=fault_write, context=ctx())
        await drive(env, model)
        fault_done[way] = True
    else:
        raise AssertionError(f"fault fill incomplete: {fault_done}")

    await drive(
        env,
        model,
        read=read_req(0, 0),
        context=ctx(pfRefresh_enable=1),
        pf_clear=1,
        matrix_id="M-REJECT-PF",
    )
    await drive(env, model, context=ctx())

    match_vpn = page_vpn(0x123, seg1=0x45, seg2=0x67, low=0)
    match_write = page_write(
        match_vpn,
        mode=0,
        level=0,
        n=0,
        asid=0,
        vmid=0,
        valididx=0xFF,
        pteidx=0xFF,
    )
    match_done = [False] * 48
    for _ in range(600):
        if all(match_done):
            break
        way = model.tree.select()
        await drive(env, model, write=match_write, context=ctx())
        await drive(env, model)
        match_done[way] = True
    else:
        raise AssertionError(f"match fill incomplete: {match_done}")

    await drive(
        env, model, read=read_req(match_vpn, 0), context=ctx(), matrix_id="M-REJECT-DUP"
    )
    await drive(
        env, model, read=read_req(match_vpn, 0), context=ctx(), matrix_id="M-REJECT-DUP"
    )
    await drive(
        env, model, read=read_req(match_vpn, 0), context=ctx(), matrix_id="M-REJECT-DUP"
    )

    await drive(
        env, model, fence_req=fence(valid=1, rs1=0, rs2=0, addr=0, id=0), context=ctx()
    )
    await drive(
        env,
        model,
        fence_req=fence(
            valid=1,
            rs1=1,
            rs2=1,
            addr=(1 << 50) - 1,
            id=0xFFFF,
            hv=1,
        ),
        context=_ctx_ones(),
    )
    await drive(
        env,
        model,
        fence_req=fence(valid=1, rs1=0, rs2=0, addr=0, id=0, hg=1),
        context=ctx(),
    )

    await reset_both(env, model)
    final_vpn = page_vpn(0x456, seg1=0x12, seg2=0x34, low=0)
    await drive(env, model, write=page_write(final_vpn, mode=0, level=3))
    await drive(env, model)
    await read_check(
        env, model, final_vpn, mode=0, matrix_id="M-FILL-FIELDS", full=True
    )
    await env.finish()
