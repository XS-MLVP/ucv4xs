"""Independent specification model helpers for TLB_3 scenario tests.

The helpers in this module derive expected translation, memory type and
permission results from TLB_3/component_spec.md (P-PIPE, P-XLATE, P-WALK,
P-STORE) and the design requirements in docs/spec/design/TLB_3.md.  They do
not read DUT internal state or copy RTL intermediate signals.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import Config, Fill, Fence, Pending, Redirect

PA_WIDTH = 48
PA_MASK = (1 << PA_WIDTH) - 1
VPN_MASK = (1 << 38) - 1
S1_TAG_MASK = (1 << 35) - 1
S2_TAG_MASK = (1 << 38) - 1


def vpn_of(vaddr: int) -> int:
    return (vaddr >> 12) & VPN_MASK


def page_vaddr(vpn: int, offset: int = 0) -> int:
    return ((vpn << 12) | (offset & 0xFFF)) & ((1 << 50) - 1)


def stage_of(cfg: Config, virt: int) -> int:
    if not virt:
        return 0
    vs = cfg.io_csr_vsatp_mode
    hg = cfg.io_csr_hgatp_mode
    if vs != 0 and hg != 0:
        return 3
    if vs == 0:
        return 2
    return 1


def translation_enabled(cfg: Config, virt: int) -> bool:
    if cfg.io_csr_priv_dmode == 3:
        return False
    if not virt:
        return cfg.io_csr_satp_mode in (8, 9)
    return cfg.io_csr_vsatp_mode in (8, 9) or cfg.io_csr_hgatp_mode in (8, 9)


def stage_config(
    stage: int,
    *,
    asid: int = 0x11,
    vsatp_asid: int = 0x22,
    vmid: int = 0x33,
    dmode: int = 1,
    **changes: int,
) -> Config:
    if stage == 0:
        base = Config(
            io_csr_satp_mode=8,
            io_csr_satp_asid=asid,
            io_csr_priv_dmode=dmode,
        )
    elif stage == 1:
        base = Config(
            io_csr_priv_virt=1,
            io_csr_vsatp_mode=8,
            io_csr_vsatp_asid=vsatp_asid,
            io_csr_hgatp_mode=0,
            io_csr_hgatp_vmid=vmid,
            io_csr_priv_dmode=dmode,
        )
    elif stage == 2:
        base = Config(
            io_csr_priv_virt=1,
            io_csr_vsatp_mode=0,
            io_csr_vsatp_asid=vsatp_asid,
            io_csr_hgatp_mode=8,
            io_csr_hgatp_vmid=vmid,
            io_csr_priv_dmode=dmode,
        )
    elif stage == 3:
        base = Config(
            io_csr_priv_virt=1,
            io_csr_vsatp_mode=8,
            io_csr_vsatp_asid=vsatp_asid,
            io_csr_hgatp_mode=8,
            io_csr_hgatp_vmid=vmid,
            io_csr_priv_dmode=dmode,
        )
    else:
        raise ValueError(f"unknown stage {stage}")
    if changes:
        base = base.replace(**changes)
    return base


def _s1_ppn_fields(level: int, n: int, ppn: int) -> Dict[str, int]:
    fields: Dict[str, int] = {}
    if level == 0 and n == 0:
        low = ppn & 0x7
        fields["io_ptw_resp_bits_s1_entry_ppn"] = (ppn >> 3) & ((1 << 33) - 1)
        for i in range(8):
            fields[f"io_ptw_resp_bits_s1_ppn_low_{i}"] = low
    elif level == 1:
        # 2MB superpage: stored PPN[32:6] supplies PPN[35:9]; lower 9 PPN
        # bits come from the query virtual address.
        fields["io_ptw_resp_bits_s1_entry_ppn"] = ((ppn >> 9) << 6) & ((1 << 33) - 1)
        for i in range(8):
            fields[f"io_ptw_resp_bits_s1_ppn_low_{i}"] = 0
    elif level == 2:
        # 1GB superpage: stored PPN[32:15] supplies PPN[35:18].
        fields["io_ptw_resp_bits_s1_entry_ppn"] = ((ppn >> 18) << 15) & ((1 << 33) - 1)
        for i in range(8):
            fields[f"io_ptw_resp_bits_s1_ppn_low_{i}"] = 0
    elif level == 0 and n == 1:
        fields["io_ptw_resp_bits_s1_entry_ppn"] = ((ppn >> 4) << 1) & ((1 << 33) - 1)
        for i in range(8):
            fields[f"io_ptw_resp_bits_s1_ppn_low_{i}"] = 0
    else:
        raise ValueError("unsupported level/n combination")
    return fields


def make_fill(
    vpn: int,
    stage: int,
    *,
    ppn: int = 0,
    level: int = 0,
    n: int = 0,
    s1_pbmt: int = 0,
    s2_pbmt: int = 0,
    asid: int = 0,
    vmid: int = 0,
    perm_g: int = 0,
    s1_perms: Optional[Dict[str, int]] = None,
    s2_perms: Optional[Dict[str, int]] = None,
    s1_pf: int = 0,
    s1_af: int = 0,
    s2_gpf: int = 0,
    s2_gaf: int = 0,
    s1_v: int = 1,
    valididx: Optional[int] = None,
    pteidx: int = 0xFF,
    get_gpa: int = 0,
    from_hw_prefetch: int = 0,
) -> Fill:
    """Build a legal PTW fill matching a query for ``vpn``.

    Default stage-1 permissions are a valid, readable supervisor page.  The
    caller can override individual permission/exception bits.
    """
    s1 = {
        "d": 1,
        "a": 1,
        "g": perm_g,
        "u": 0,
        "x": 0,
        "w": 0,
        "r": 1,
    }
    if s1_perms:
        s1.update(s1_perms)
    s2 = {
        "d": 1,
        "a": 1,
        "x": 0,
        "w": 0,
        "r": 1,
    }
    if s2_perms:
        s2.update(s2_perms)

    tag = (vpn >> 3) & S1_TAG_MASK
    fields: Dict[str, int] = {
        "io_ptw_resp_valid": 1,
        "io_ptw_resp_bits_s2xlate": stage,
        "io_ptw_resp_bits_s1_entry_tag": tag,
        "io_ptw_resp_bits_s1_entry_asid": asid,
        "io_ptw_resp_bits_s1_entry_vmid": vmid & 0x3FFF,
        "io_ptw_resp_bits_s1_entry_n": n,
        "io_ptw_resp_bits_s1_entry_pbmt": s1_pbmt,
        "io_ptw_resp_bits_s1_entry_perm_d": s1["d"],
        "io_ptw_resp_bits_s1_entry_perm_a": s1["a"],
        "io_ptw_resp_bits_s1_entry_perm_g": s1["g"],
        "io_ptw_resp_bits_s1_entry_perm_u": s1["u"],
        "io_ptw_resp_bits_s1_entry_perm_x": s1["x"],
        "io_ptw_resp_bits_s1_entry_perm_w": s1["w"],
        "io_ptw_resp_bits_s1_entry_perm_r": s1["r"],
        "io_ptw_resp_bits_s1_entry_level": level,
        "io_ptw_resp_bits_s1_entry_v": s1_v,
        "io_ptw_resp_bits_s1_addr_low": vpn & 7,
        "io_ptw_resp_bits_s1_pf": s1_pf,
        "io_ptw_resp_bits_s1_af": s1_af,
        "io_ptw_resp_bits_s2_entry_tag": vpn & S2_TAG_MASK,
        "io_ptw_resp_bits_s2_entry_vmid": vmid & 0x3FFF,
        "io_ptw_resp_bits_s2_entry_n": 0,
        "io_ptw_resp_bits_s2_entry_pbmt": s2_pbmt,
        "io_ptw_resp_bits_s2_entry_ppn": ppn & ((1 << 36) - 1),
        "io_ptw_resp_bits_s2_entry_perm_d": s2["d"],
        "io_ptw_resp_bits_s2_entry_perm_a": s2["a"],
        "io_ptw_resp_bits_s2_entry_perm_x": s2["x"],
        "io_ptw_resp_bits_s2_entry_perm_w": s2["w"],
        "io_ptw_resp_bits_s2_entry_perm_r": s2["r"],
        "io_ptw_resp_bits_s2_entry_level": 0,
        "io_ptw_resp_bits_s2_gpf": s2_gpf,
        "io_ptw_resp_bits_s2_gaf": s2_gaf,
        "io_ptw_resp_bits_getGpa": get_gpa,
        "io_ptw_resp_bits_fromHwPrefetch": from_hw_prefetch,
    }
    if stage in (0, 1, 3):
        fields.update(_s1_ppn_fields(level, n, ppn))
    else:
        for i in range(8):
            fields[f"io_ptw_resp_bits_s1_ppn_low_{i}"] = 0
        fields["io_ptw_resp_bits_s1_entry_ppn"] = 0

    if valididx is None:
        valididx = 1 << (vpn & 7) if level == 0 and n == 0 else 0xFF
    if pteidx == 0xFF and level == 0 and n == 0:
        pteidx = 1 << (vpn & 7)
    for i in range(8):
        fields[f"io_ptw_resp_bits_s1_valididx_{i}"] = (valididx >> i) & 1
        fields[f"io_ptw_resp_bits_s1_pteidx_{i}"] = (pteidx >> i) & 1
    return Fill(**fields)


def auto_fill(cfg: Config, vpn: int, stage: int, **kwargs: Any) -> Fill:
    """Build a fill whose context fields match ``cfg`` for ``stage``."""
    asid = cfg.io_csr_satp_asid if stage == 0 else cfg.io_csr_vsatp_asid
    vmid = cfg.io_csr_hgatp_vmid & 0x3FFF
    kwargs.setdefault("asid", asid)
    kwargs.setdefault("vmid", vmid)
    return make_fill(vpn, stage, **kwargs)


def expected_paddr(vaddr: int, stage: int, ppn: int, *, level: int = 0, n: int = 0) -> int:
    """Specification-precision 48-bit physical address for a hit.

    For stage 0/1/3 the effective 36-bit PPN is supplied by the returned
    translation fields; level 1/2 pages carry the lower PPN bits from the
    sampled virtual address page offset.
    """
    if stage in (2, 3):
        ppn36 = ppn & ((1 << 36) - 1)
        return ((ppn36 << 12) | (vaddr & 0xFFF)) & PA_MASK
    if level == 0:
        ppn36 = ppn & ((1 << 36) - 1)
        return ((ppn36 << 12) | (vaddr & 0xFFF)) & PA_MASK
    if level == 1:
        return (((ppn >> 9) << 21) | (vaddr & 0x1FFFFF)) & PA_MASK
    if level == 2:
        return (((ppn >> 18) << 30) | (vaddr & 0x3FFFFFFF)) & PA_MASK
    raise ValueError("unsupported level")


def expected_pbmt(stage: int, s1_pbmt: int, s2_pbmt: int) -> int:
    if stage in (0, 1):
        return s1_pbmt
    if stage == 2:
        return s2_pbmt
    return s1_pbmt if s1_pbmt else s2_pbmt


def expected_access(
    cfg: Config,
    virt: int,
    *,
    s1: Dict[str, int],
    s2: Dict[str, int],
    s1_pf: int = 0,
    s1_af: int = 0,
    s2_gpf: int = 0,
    s2_gaf: int = 0,
    s1_v: int = 1,
) -> Dict[str, int]:
    """Independent read-permission model per P-XLATE and FC-DATA."""
    stage = stage_of(cfg, virt)
    translate = translation_enabled(cfg, virt)
    s1_valid = translate and stage != 2
    s2_valid = translate and stage in (2, 3)
    mode = cfg.io_csr_priv_dmode
    sum_bit = cfg.io_csr_priv_vsum if virt else cfg.io_csr_priv_sum
    s1_mxr = (virt & cfg.io_csr_priv_vmxr) | cfg.io_csr_priv_mxr
    s2_mxr = cfg.io_csr_priv_mxr

    af_raw = (s1_valid and s1_af) or (s2_valid and s2_gaf)
    mode_denied = (mode == 0 and not s1["u"]) or (
        mode == 1 and s1["u"] and not sum_bit
    )
    s1_read = bool(s1["r"] or (s1_mxr and s1["x"]))
    raw_pf = (
        (not ((not mode_denied) and s1_read))
        or bool(s1_pf)
        or (not s1["a"])
    )
    is_fake = (not s1_v) and (not s1_pf) and (not s1_af) and stage != 2
    is_nonleaf = (
        (not (s1["r"] or s1["w"] or s1["x"]))
        and bool(s1_v)
        and not s1_pf
        and not s1_af
    )
    pf_ld = bool(raw_pf and s1_valid and not af_raw and not is_fake and not is_nonleaf)
    s2_read = bool(s2["r"] or (s2_mxr and s2["x"]))
    raw_gpf = (not s2_read) or bool(s2_gpf) or (not s2["a"])
    gpf_ld = bool(raw_gpf and s2_valid and not af_raw and not pf_ld)
    af_ld = bool(af_raw and (s1_valid or s2_valid))
    if af_ld:
        pf_ld = False
        gpf_ld = False
    return {
        "af_ld": int(af_ld),
        "pf_ld": int(pf_ld),
        "gpf_ld": int(gpf_ld),
    }


def entry_perms_from_fill(fill: Fill) -> Dict[str, Any]:
    s1 = {
        "r": fill.io_ptw_resp_bits_s1_entry_perm_r,
        "w": fill.io_ptw_resp_bits_s1_entry_perm_w,
        "x": fill.io_ptw_resp_bits_s1_entry_perm_x,
        "u": fill.io_ptw_resp_bits_s1_entry_perm_u,
        "a": fill.io_ptw_resp_bits_s1_entry_perm_a,
        "d": fill.io_ptw_resp_bits_s1_entry_perm_d,
        "g": fill.io_ptw_resp_bits_s1_entry_perm_g,
    }
    s2 = {
        "r": fill.io_ptw_resp_bits_s2_entry_perm_r,
        "w": fill.io_ptw_resp_bits_s2_entry_perm_w,
        "x": fill.io_ptw_resp_bits_s2_entry_perm_x,
        "a": fill.io_ptw_resp_bits_s2_entry_perm_a,
        "d": fill.io_ptw_resp_bits_s2_entry_perm_d,
    }
    return {
        "s1": s1,
        "s2": s2,
        "s1_pf": fill.io_ptw_resp_bits_s1_pf,
        "s1_af": fill.io_ptw_resp_bits_s1_af,
        "s2_gpf": fill.io_ptw_resp_bits_s2_gpf,
        "s2_gaf": fill.io_ptw_resp_bits_s2_gaf,
        "s1_v": fill.io_ptw_resp_bits_s1_entry_v,
        "s1_pbmt": fill.io_ptw_resp_bits_s1_entry_pbmt,
        "s2_pbmt": fill.io_ptw_resp_bits_s2_entry_pbmt,
    }


def check_dict(ut_check, tag: str, lane: int, snapshot, expected: Dict[str, Any]) -> None:
    """Compare only the supplied fields against one response snapshot."""
    result = snapshot.result(lane)
    protect = snapshot.protect(lane)
    walk = snapshot.walk(lane)
    actual_map = {
        "valid": result.valid,
        "paddr": result.paddr,
        "pbmt": result.pbmt,
        "miss": result.miss,
        "gpf_ld": result.gpf_ld,
        "pf_ld": result.pf_ld,
        "af_ld": result.af_ld,
        "protect_valid": protect.valid,
        "protect_addr": protect.addr,
        "protect_mode": protect.mode,
        "walk_valid": walk.valid,
        "walk_vpn": walk.vpn,
        "walk_stage": walk.s2xlate,
        "walk_getgpa": walk.get_gpa,
        "walk_prefetch": walk.from_hw_prefetch,
    }
    exp = {"lane": lane}
    act = {"lane": lane}
    for key, value in expected.items():
        if key not in actual_map:
            raise KeyError(f"unsupported comparison field {key!r}")
        exp[key] = value
        act[key] = actual_map[key]
    ut_check(tag, expected=exp, actual=act)


def fill_step_kwargs(fill: Optional[Fill] = None, **kwargs: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    if fill is not None:
        out["fill"] = fill
    out.update(kwargs)
    return out
