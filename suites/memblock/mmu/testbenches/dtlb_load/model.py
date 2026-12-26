"""Independent specification oracle for TLB_1.

The functions in this module derive expected results from
``TLB_1/component_spec.md`` (P-ISSUE / P-LOOKUP / P-FILL / P-WALK / P-SIDE)
and the parameter/appendix rules.  They never read DUT output or internal
state; they only take the legal request vector, the stable Context and the
shadow table / Return history maintained by the test.

Field naming follows the public port suffixes where practical; a Return or
shadow-table entry is a plain ``dict`` holding the logical fields
(``s1_tag``, ``s2_ppn`` and so on).
"""

from __future__ import annotations

MASKS = {w: (1 << w) - 1 for w in range(0, 65)}


def mask(width: int) -> int:
    return MASKS[width]


def sign_extend(value: int, width: int, out_width: int = 64) -> int:
    value &= mask(width)
    if value & (1 << (width - 1)):
        return value | (mask(out_width) ^ mask(width))
    return value


def any_bits(value: int, hi: int, lo: int) -> bool:
    return bool((value >> lo) & mask(hi - lo + 1))


# ---------------------------------------------------------------------------
# Logical Context / request / Return builders
# ---------------------------------------------------------------------------

CSR_FIELDS = (
    "satp_mode", "satp_asid", "satp_changed",
    "vsatp_mode", "vsatp_asid", "vsatp_changed",
    "hgatp_mode", "hgatp_vmid", "hgatp_changed",
    "mbmc_BME", "mbmc_CMODE",
    "priv_mxr", "priv_sum", "priv_vmxr", "priv_vsum",
    "priv_virt", "priv_virtChanged", "priv_fenceVirt", "priv_spvp",
    "priv_imode", "priv_dmode", "pfRefresh_enable",
    "pmm_mseccfg", "pmm_menvcfg", "pmm_henvcfg", "pmm_hstatus",
    "pmm_senvcfg",
)


def make_context(**overrides) -> dict:
    ctx = {name: 0 for name in CSR_FIELDS}
    unknown = set(overrides) - set(CSR_FIELDS)
    if unknown:
        raise ValueError(f"unknown context fields: {sorted(unknown)}")
    ctx.update({k: int(v) for k, v in overrides.items()})
    return ctx


def make_request(**overrides) -> dict:
    req = {
        "lane": 0,
        "vaddr": 0,
        "fullva": 0,
        "cmd": 0,
        "checkfullva": 0,
        "hyperinst": 0,
        "hlvx": 0,
        "kill": 0,
        "fromHwPrefetch": 0,
        "no_translate": 0,
        "pmp_addr": 0,
        "debug_robIdx_flag": 0,
        "debug_robIdx_value": 0,
        "debug_robIdx_isFormer": 0,
        "req_kill": 0,
        "frm_mabuf": 0,
    }
    unknown = set(overrides) - set(req)
    if unknown:
        raise ValueError(f"unknown request fields: {sorted(unknown)}")
    req.update({k: int(v) for k, v in overrides.items()})
    return req


RETURN_FIELDS = (
    "s2xlate", "getGpa", "fromHwPrefetch",
    "s1_tag", "s1_asid", "s1_vmid", "s1_n", "s1_pbmt",
    "s1_perm_d", "s1_perm_a", "s1_perm_g", "s1_perm_u",
    "s1_perm_x", "s1_perm_w", "s1_perm_r",
    "s1_level", "s1_v", "s1_ppn", "s1_addr_low", "s1_pf", "s1_af",
    "s2_tag", "s2_vmid", "s2_n", "s2_pbmt", "s2_ppn",
    "s2_perm_d", "s2_perm_a", "s2_perm_x", "s2_perm_w", "s2_perm_r",
    "s2_level", "s2_gpf", "s2_gaf",
)


def make_return(**overrides) -> dict:
    ret = {name: 0 for name in RETURN_FIELDS}
    ret["s1_ppn_low"] = [0] * 8
    ret["s1_valididx"] = 0
    ret["s1_pteidx"] = 0
    for name, value in overrides.items():
        if name in ("s1_ppn_low",):
            vals = list(value)
            if len(vals) != 8:
                raise ValueError("s1_ppn_low needs 8 entries")
            ret[name] = [int(v) & 0x7 for v in vals]
        elif name in ("s1_valididx", "s1_pteidx"):
            if isinstance(value, (list, tuple)):
                bits = 0
                for idx, bit in enumerate(value):
                    if bit:
                        bits |= 1 << idx
                ret[name] = bits
            else:
                ret[name] = int(value)
        elif name in RETURN_FIELDS:
            ret[name] = int(value)
        else:
            raise ValueError(f"unknown return field: {name}")
    return ret


def return_port_fields(ret: dict) -> dict:
    """Map logical Return fields onto the real input port names."""
    out = {
        "io_ptw_resp_valid": 1,
        "io_ptw_resp_bits_s2xlate": int(ret["s2xlate"]),
        "io_ptw_resp_bits_getGpa": int(ret["getGpa"]),
        "io_ptw_resp_bits_fromHwPrefetch": int(ret["fromHwPrefetch"]),
        "io_ptw_resp_bits_s1_entry_tag": int(ret["s1_tag"]),
        "io_ptw_resp_bits_s1_entry_asid": int(ret["s1_asid"]),
        "io_ptw_resp_bits_s1_entry_vmid": int(ret["s1_vmid"]),
        "io_ptw_resp_bits_s1_entry_n": int(ret["s1_n"]),
        "io_ptw_resp_bits_s1_entry_pbmt": int(ret["s1_pbmt"]),
        "io_ptw_resp_bits_s1_entry_perm_d": int(ret["s1_perm_d"]),
        "io_ptw_resp_bits_s1_entry_perm_a": int(ret["s1_perm_a"]),
        "io_ptw_resp_bits_s1_entry_perm_g": int(ret["s1_perm_g"]),
        "io_ptw_resp_bits_s1_entry_perm_u": int(ret["s1_perm_u"]),
        "io_ptw_resp_bits_s1_entry_perm_x": int(ret["s1_perm_x"]),
        "io_ptw_resp_bits_s1_entry_perm_w": int(ret["s1_perm_w"]),
        "io_ptw_resp_bits_s1_entry_perm_r": int(ret["s1_perm_r"]),
        "io_ptw_resp_bits_s1_entry_level": int(ret["s1_level"]),
        "io_ptw_resp_bits_s1_entry_v": int(ret["s1_v"]),
        "io_ptw_resp_bits_s1_entry_ppn": int(ret["s1_ppn"]),
        "io_ptw_resp_bits_s1_addr_low": int(ret["s1_addr_low"]),
        "io_ptw_resp_bits_s1_pf": int(ret["s1_pf"]),
        "io_ptw_resp_bits_s1_af": int(ret["s1_af"]),
        "io_ptw_resp_bits_s2_entry_tag": int(ret["s2_tag"]),
        "io_ptw_resp_bits_s2_entry_vmid": int(ret["s2_vmid"]),
        "io_ptw_resp_bits_s2_entry_n": int(ret["s2_n"]),
        "io_ptw_resp_bits_s2_entry_pbmt": int(ret["s2_pbmt"]),
        "io_ptw_resp_bits_s2_entry_ppn": int(ret["s2_ppn"]),
        "io_ptw_resp_bits_s2_entry_perm_d": int(ret["s2_perm_d"]),
        "io_ptw_resp_bits_s2_entry_perm_a": int(ret["s2_perm_a"]),
        "io_ptw_resp_bits_s2_entry_perm_x": int(ret["s2_perm_x"]),
        "io_ptw_resp_bits_s2_entry_perm_w": int(ret["s2_perm_w"]),
        "io_ptw_resp_bits_s2_entry_perm_r": int(ret["s2_perm_r"]),
        "io_ptw_resp_bits_s2_entry_level": int(ret["s2_level"]),
        "io_ptw_resp_bits_s2_gpf": int(ret["s2_gpf"]),
        "io_ptw_resp_bits_s2_gaf": int(ret["s2_gaf"]),
    }
    for idx in range(8):
        out[f"io_ptw_resp_bits_s1_ppn_low_{idx}"] = int(ret["s1_ppn_low"][idx])
        out[f"io_ptw_resp_bits_s1_valididx_{idx}"] = (
            int(ret["s1_valididx"]) >> idx) & 1
        out[f"io_ptw_resp_bits_s1_pteidx_{idx}"] = (
            int(ret["s1_pteidx"]) >> idx) & 1
    return out


def request_port_fields(req: dict) -> dict:
    """Map a logical request dict onto real query input ports."""
    lane = int(req["lane"])
    prefix = f"io_requestor_{lane}_"
    out = {
        prefix + "req_valid": 1,
        prefix + "req_bits_vaddr": int(req["vaddr"]),
        prefix + "req_bits_fullva": int(req["fullva"]),
        prefix + "req_bits_checkfullva": int(req["checkfullva"]),
        prefix + "req_bits_cmd": int(req["cmd"]),
        prefix + "req_bits_hyperinst": int(req["hyperinst"]),
        prefix + "req_bits_hlvx": int(req["hlvx"]),
        prefix + "req_bits_kill": int(req["kill"]),
        prefix + "req_bits_fromHwPrefetch": int(req["fromHwPrefetch"]),
        prefix + "req_bits_no_translate": int(req["no_translate"]),
        prefix + "req_bits_pmp_addr": int(req["pmp_addr"]),
        prefix + "req_bits_debug_robIdx_flag": int(req["debug_robIdx_flag"]),
        prefix + "req_bits_debug_robIdx_value": int(req["debug_robIdx_value"]),
        prefix + "req_bits_debug_robIdx_isFormer": int(
            req["debug_robIdx_isFormer"]),
    }
    if lane == 3:
        out[prefix + "req_bits_frm_mabuf"] = int(req["frm_mabuf"])
    else:
        out[prefix + "req_kill"] = int(req["req_kill"])
    return out


# ---------------------------------------------------------------------------
# P-LOOKUP: translation path, precheck, address splice and access check
# ---------------------------------------------------------------------------

def is_virt_pre(ctx: dict, req: dict) -> bool:
    return bool(ctx["priv_virt"] or req["hyperinst"])


def s2xlate_of(ctx: dict, req: dict) -> int:
    """Translation type 0 normal, 1 s1-only, 2 s2-only, 3 two-stage."""
    if not is_virt_pre(ctx, req):
        return 0
    vs = ctx["vsatp_mode"]
    hg = ctx["hgatp_mode"]
    if vs != 0 and hg != 0:
        return 3
    if vs == 0:
        return 2
    return 1


def access_translate_enable(ctx: dict, req: dict) -> bool:
    """P-LOOKUP translation-enable for the access check / perf count.

    ``virt_out`` is captured from Context on a valid request; ``isHyper``
    uses the accepted (non bundle-killed) qualification.  For accepted legal
    requests the two agree with the precheck view except that a bundle-killed
    request still has ``virt_out`` but not ``isHyper``.
    """
    active = req.get("req_valid", 1) == 1 and not req["kill"]
    is_hyper = active and bool(req["hyperinst"])
    is_virt = bool(ctx["priv_virt"]) or is_hyper
    mode = ctx["priv_spvp"] if is_hyper else ctx["priv_dmode"]
    satp_sv = ctx["satp_mode"] in (8, 9)
    virt_sv = ctx["vsatp_mode"] in (8, 9) or ctx["hgatp_mode"] in (8, 9)
    if mode == 3:
        return False
    if is_virt:
        enabled = virt_sv
    else:
        enabled = satp_sv
    return bool(enabled and not req["no_translate"])


def _pmm(ctx: dict, req: dict) -> int:
    premode = ctx["priv_spvp"] if req["hyperinst"] else ctx["priv_dmode"]
    isv = is_virt_pre(ctx, req)
    if req["hlvx"]:
        return 0
    if premode == 3:
        return ctx["pmm_mseccfg"]
    if (isv and ctx["priv_vmxr"]) or ctx["priv_mxr"]:
        return 0
    if (not isv) and premode == 1:
        return ctx["pmm_menvcfg"]
    if isv and premode == 1:
        return ctx["pmm_henvcfg"]
    if req["hyperinst"] and ctx["priv_imode"] == 0:
        return ctx["pmm_hstatus"]
    if premode == 0:
        return ctx["pmm_senvcfg"]
    return 0


def precheck(ctx: dict, req: dict) -> dict:
    premode = ctx["priv_spvp"] if req["hyperinst"] else ctx["priv_dmode"]
    isv = is_virt_pre(ctx, req)
    satp_sv = ctx["satp_mode"] in (8, 9)
    vs_sv = ctx["vsatp_mode"] in (8, 9)
    hg_sv = ctx["hgatp_mode"] in (8, 9)
    prevm_en = (not isv) and satp_sv and premode != 3
    pres2_en = isv and (vs_sv or hg_sv) and premode != 3
    s2 = s2xlate_of(ctx, req)
    pmm = _pmm(ctx, req)
    fullva = req["fullva"] & mask(64)
    if pmm == 2:
        width = 57
        masked = fullva & mask(57)
    elif pmm == 3:
        width = 48
        masked = fullva & mask(48)
    else:
        width = 64
        masked = fullva
    sign_extend_ok = bool(
        prevm_en or (pres2_en and ctx["vsatp_mode"] != 0)
    )
    if width == 64:
        effective_va = fullva
    elif sign_extend_ok:
        effective_va = sign_extend(masked, width, 64)
    else:
        effective_va = masked
    pf48 = sign_extend(effective_va & mask(48), 48, 64) != effective_va
    pf39 = sign_extend(effective_va & mask(39), 39, 64) != effective_va
    gen2 = bool(req.get("req_valid", 1) == 1 and req["checkfullva"])
    gen3 = bool(prevm_en or pres2_en)
    gen4 = s2 == 2
    pf = False
    if gen2 and gen3 and not gen4:
        if s2 in (1, 3):
            pf = pf48 if ctx["vsatp_mode"] == 9 else (
                pf39 if ctx["vsatp_mode"] == 8 else False)
        else:
            pf = pf48 if ctx["satp_mode"] == 9 else (
                pf39 if ctx["satp_mode"] == 8 else False)
    gpf = False
    if gen2 and gen3 and gen4:
        if ctx["hgatp_mode"] == 9:
            gpf = any_bits(effective_va, 63, 50)
        elif ctx["hgatp_mode"] == 8:
            gpf = any_bits(effective_va, 63, 41)
    af = False
    if gen2 and not gen3:
        af = any_bits(effective_va, 63, 48)
    return {
        "effective_va": effective_va,
        "vpn": (req["vaddr"] >> 12) & mask(38),
        "s2xlate": s2,
        "pmm": pmm,
        "prefault_pf": bool(pf),
        "prefault_gpf": bool(gpf),
        "prefault_af": bool(af),
        "prefault_any": bool(pf or gpf or af),
    }


def s1_combine44(ppn: int, level: int, qvpn: int, n: int, ppn_low) -> int:
    """Build the intermediate 44-bit PPN result for a stage-1 entry."""
    ppn &= mask(41)
    qvpn &= mask(38)
    ppn_low = list(ppn_low) if ppn_low is not None else [0] * 8
    if level == 3:
        return ((ppn >> 24) & mask(17)) << 27 | (qvpn & mask(27))
    if level == 2:
        return ((ppn >> 15) & mask(26)) << 18 | (qvpn & mask(18))
    if level == 1:
        return ((ppn >> 6) & mask(35)) << 9 | (qvpn & mask(9))
    if n:
        return ((ppn >> 1) & mask(40)) << 4 | (qvpn & 0xF)
    return (ppn & mask(41)) << 3 | (ppn_low[qvpn & 7] & 0x7)


def s2_combine38(ppn: int, level: int, gvpn27: int, n: int) -> int:
    """Build the intermediate 38-bit PPN result for a stage-2 entry."""
    ppn &= mask(38)
    gvpn27 &= mask(27)
    if level == 3:
        return ((ppn >> 27) & mask(11)) << 27 | (gvpn27 & mask(27))
    if level == 2:
        return ((ppn >> 18) & mask(20)) << 18 | (gvpn27 & mask(18))
    if level == 1:
        return ((ppn >> 9) & mask(29)) << 9 | (gvpn27 & mask(9))
    if n:
        return ((ppn >> 4) & mask(34)) << 4 | (gvpn27 & 0xF)
    return ppn & mask(38)


def match_fields(ctx: dict, req: dict, sel: dict, s2xlate: int) -> bool:
    """Return-match / table-match predicate for one entry-like dict."""
    vpn = (req["vaddr"] >> 12) & mask(38)

    def s1_tag_matches():
        tm1 = ((sel["s1_tag"] >> 6) & mask(9)) == ((vpn >> 9) & mask(9))
        tm2 = ((sel["s1_tag"] >> 15) & mask(9)) == ((vpn >> 18) & mask(9))
        tm3 = ((sel["s1_tag"] >> 24) & mask(11)) == ((vpn >> 27) & mask(11))
        return tm1, tm2, tm3

    def s2_tag_matches():
        tm1 = ((sel["s2_tag"] >> 9) & mask(9)) == ((vpn >> 9) & mask(9))
        tm2 = ((sel["s2_tag"] >> 18) & mask(9)) == ((vpn >> 18) & mask(9))
        tm3 = ((sel["s2_tag"] >> 27) & mask(11)) == ((vpn >> 27) & mask(11))
        return tm1, tm2, tm3

    if s2xlate == 0:
        asid_ok = (sel["s1_asid"] == ctx["satp_asid"]) or sel["s1_perm_g"]
        lvl = sel["s1_level"]
        tm1, tm2, tm3 = s1_tag_matches()
        if lvl == 0:
            if sel["s1_n"]:
                low_ok = (((sel["s1_tag"] >> 1) & 0x1F)
                          == ((vpn >> 4) & 0x1F))
            else:
                low_ok = ((sel["s1_tag"] & 0x3F)
                          == ((vpn >> 3) & 0x3F))
            sub = tm3 and tm2 and tm1 and low_ok
        elif lvl == 1:
            sub = tm3 and tm2 and tm1
        else:
            sub = ((lvl != 2) or tm2) and tm3
        stage_n = (
            lvl != 0
            or sel["s1_n"]
            or bool((sel["s1_valididx"] >> (vpn & 7)) & 1)
        )
        return bool(asid_ok and sub and stage_n)

    if s2xlate == 2:
        vmid_ok = sel["s2_vmid"] == ctx["hgatp_vmid"]
        lvl = sel["s2_level"]
        tm1, tm2, tm3 = s2_tag_matches()
        if lvl == 0:
            if sel["s2_n"]:
                low_ok = (((sel["s2_tag"] >> 4) & 0x1F)
                          == ((vpn >> 4) & 0x1F))
            else:
                low_ok = ((sel["s2_tag"] & 0x1FF)
                          == (vpn & 0x1FF))
            sub = tm3 and tm2 and tm1 and low_ok
        elif lvl == 1:
            sub = tm3 and tm2 and tm1
        else:
            sub = ((lvl != 2) or tm2) and tm3
        return bool(vmid_ok and sub)

    # s2xlate 1 (s1-only) or 3 (two-stage)
    if s2xlate == 1 or sel["s1_level"] < sel["s2_level"]:
        lvl = sel["s1_level"]
    else:
        lvl = sel["s2_level"]
    tm1, tm2, tm3 = s1_tag_matches()
    if lvl == 0:
        if s2xlate == 1:
            n_logic = bool(sel["s1_n"])
        else:
            n_logic = bool(
                (sel["s1_n"] and sel["s2_level"] != 0)
                or (sel["s2_n"] and sel["s1_level"] != 0)
                or (sel["s1_n"] and sel["s2_n"])
            )
        if n_logic:
            low_ok = (((sel["s1_tag"] >> 1) & 0x1F)
                      == ((vpn >> 4) & 0x1F))
        else:
            low_ok = (
                ((sel["s1_tag"] & 0x3F) == ((vpn >> 3) & 0x3F))
                and ((sel["s1_addr_low"] & 0x7) == (vpn & 7))
            )
        sub = tm3 and tm2 and tm1 and low_ok
    elif lvl == 1:
        sub = tm3 and tm2 and tm1
    else:
        sub = ((lvl != 2) or tm2) and tm3
    vmid_ok = sel["s1_vmid"] == ctx["hgatp_vmid"]
    asid_ok = (sel["s1_asid"] == ctx["vsatp_asid"]) or sel["s1_perm_g"]
    return bool(vmid_ok and asid_ok and sub)


def bypass_hit(ctx: dict, req: dict, ret: dict | None) -> bool:
    if not ret or not ret.get("valid", 1):
        return False
    if ret.get("getGpa", 0):
        # A getGpa return is a refill of a GPA walk result; it does not drive
        # the normal translation bypass path (handled by P-WALK tests).
        return False
    s2 = s2xlate_of(ctx, req)
    if s2 != ret["s2xlate"]:
        return False
    return match_fields(ctx, req, ret, s2)


def _ppn_pbmt(ctx: dict, req: dict, sel: dict) -> tuple[int, int]:
    s2 = s2xlate_of(ctx, req)
    vpn = (req["vaddr"] >> 12) & mask(38)
    if s2 in (2, 3):
        if s2 == 2:
            gvpn27 = vpn & mask(27)
        else:
            gvpn27 = (s1_combine44(
                sel["s1_ppn"], sel["s1_level"], vpn, sel["s1_n"],
                sel.get("s1_ppn_low"), ) & mask(27))
        ppn = s2_combine38(
            sel["s2_ppn"], sel["s2_level"], gvpn27, sel["s2_n"]) & mask(36)
    else:
        ppn = s1_combine44(
            sel["s1_ppn"], sel["s1_level"], vpn, sel["s1_n"],
            sel.get("s1_ppn_low")) & mask(36)
    if s2 in (0, 1):
        pbmt = sel["s1_pbmt"]
    elif s2 == 2:
        pbmt = sel["s2_pbmt"]
    else:
        pbmt = sel["s1_pbmt"] if sel["s1_pbmt"] else sel["s2_pbmt"]
    return ppn, pbmt


def access_check(ctx: dict, req: dict, perms: dict) -> dict:
    """Independent TlbAccessCheck model (P-LOOKUP access rules)."""
    s2 = s2xlate_of(ctx, req)
    active = req.get("req_valid", 1) == 1 and not req["kill"]
    is_hyper = active and bool(req["hyperinst"])
    is_virt = bool(ctx["priv_virt"]) or is_hyper
    mode = ctx["priv_spvp"] if is_hyper else ctx["priv_dmode"]
    sum_bit = ctx["priv_vsum"] if is_virt else ctx["priv_sum"]
    mxr = ctx["priv_mxr"]
    s1_mxr = bool((is_virt and ctx["priv_vmxr"]) or mxr)
    s2_mxr = bool(mxr)
    translate = access_translate_enable(ctx, req)
    cmd = req["cmd"] & 0x7
    hlvx = bool(req["hlvx"])
    is_ld = (cmd & 0x3) == 0 and cmd != 5
    is_st = (cmd & 0x3) == 1 or cmd == 5
    is_inst = (cmd & 0x3) == 2

    p = {k: int(v) for k, v in perms.items()}
    s1_valid = translate and s2 != 2
    s2_valid = translate and s2 in (2, 3)
    fault_valid = s1_valid or s2_valid
    af = bool((s1_valid and p.get("perm_af", 0))
              or (s2_valid and p.get("g_af", 0)))
    mode_bad = bool(
        (mode == 0 and not p.get("perm_u", 0))
        or (mode == 1 and p.get("perm_u", 0) and not sum_bit)
    )
    st_update = bool((not p.get("perm_a", 0) or not p.get("perm_d", 0))
                     and is_st)
    instr_update = bool(not p.get("perm_a", 0) and is_inst)
    st_pf = bool((not ((not mode_bad) and p.get("perm_w", 0))
                  or p.get("pf", 0)) and is_st)
    instr_pf = bool((not ((not mode_bad) and p.get("perm_x", 0))
                     or p.get("pf", 0)) and is_inst)
    is_fake = bool((not p.get("v", 0)) and not p.get("pf", 0)
                   and not p.get("perm_af", 0) and s2 != 2)
    is_nonleaf = bool(
        not (p.get("perm_r", 0) or p.get("perm_w", 0) or p.get("perm_x", 0))
        and p.get("v", 0) and not p.get("pf", 0)
        and not p.get("perm_af", 0)
    )
    ld_ok_perm = p.get("perm_x", 0) if hlvx else (
        p.get("perm_r", 0) or (s1_mxr and p.get("perm_x", 0)))
    pf_ld_core = bool(
        (not ((not mode_bad) and ld_ok_perm) or p.get("pf", 0)) and is_ld
        or (not p.get("perm_a", 0) and is_ld)
    )
    has_pf = bool(
        (pf_ld_core or st_pf or st_update or instr_pf or instr_update)
        and s1_valid and not af and not is_fake and not is_nonleaf
    )
    g_ld_ok = p.get("g_x", 0) if hlvx else (
        p.get("g_r", 0) or (s2_mxr and p.get("g_x", 0)))
    gpf_ld = bool(
        ((not g_ld_ok or p.get("g_pf", 0)) and is_ld
         or (not p.get("g_a", 0) and is_ld))
        and s2_valid and not af and not has_pf
    )
    gpf_st = bool(
        ((not p.get("g_w", 0) or p.get("g_pf", 0)) and is_st
         or (not p.get("g_a", 0) or not p.get("g_d", 0)) and is_st)
        and s2_valid and not af and not has_pf
    )
    gpf_inst = bool(
        ((not p.get("g_x", 0) or p.get("g_pf", 0)) and is_inst
         or (not p.get("g_a", 0) and is_inst))
        and s2_valid and not af and not has_pf
    )
    pf_ld = bool(pf_ld_core and s1_valid and not af
                 and not is_fake and not is_nonleaf)
    pf_st = bool((st_pf or st_update) and s1_valid and not af
                 and not is_fake and not is_nonleaf)
    pf_inst = bool((instr_pf or instr_update) and s1_valid and not af
                   and not is_fake and not is_nonleaf)
    af_ld = bool(af and (cmd & 0x3) == 0 and fault_valid)
    af_st = bool(af and (cmd & 0x3) == 1 and fault_valid)
    af_inst = bool(af and (cmd & 0x3) == 2 and fault_valid)
    pbmt = 0
    if translate:
        if s2 in (0, 1):
            pbmt = p.get("pbmt", 0)
        elif s2 == 2:
            pbmt = p.get("g_pbmt", 0)
        else:
            pbmt = p.get("pbmt", 0) if p.get("pbmt", 0) else p.get("g_pbmt", 0)
    return {
        "gpf_ld": gpf_ld, "gpf_st": gpf_st, "gpf_instr": gpf_inst,
        "pf_ld": pf_ld, "pf_st": pf_st, "pf_instr": pf_inst,
        "af_ld": af_ld, "af_st": af_st, "af_instr": af_inst,
        "isForVSnonLeafPTE": bool(is_nonleaf or is_fake),
        "hasPm": has_pf,
        "pbmt": pbmt,
        "isHyper": bool(is_hyper),
        "translateEnable": bool(translate),
        "isLd": bool(is_ld), "isSt": bool(is_st), "isInst": bool(is_inst),
    }


def perms_from_sel(sel: dict | None) -> dict:
    if not sel:
        return {}
    return {
        "pf": sel.get("s1_pf", 0),
        "perm_af": sel.get("s1_af", 0),
        "v": sel.get("s1_v", 0),
        "perm_d": sel.get("s1_perm_d", 0),
        "perm_a": sel.get("s1_perm_a", 0),
        "perm_u": sel.get("s1_perm_u", 0),
        "perm_x": sel.get("s1_perm_x", 0),
        "perm_w": sel.get("s1_perm_w", 0),
        "perm_r": sel.get("s1_perm_r", 0),
        "g_pf": sel.get("s2_gpf", 0),
        "g_af": sel.get("s2_gaf", 0),
        "g_d": sel.get("s2_perm_d", 0),
        "g_a": sel.get("s2_perm_a", 0),
        "g_x": sel.get("s2_perm_x", 0),
        "g_w": sel.get("s2_perm_w", 0),
        "g_r": sel.get("s2_perm_r", 0),
        "pbmt": sel.get("s1_pbmt", 0),
        "g_pbmt": sel.get("s2_pbmt", 0),
    }


def table_hit(ctx: dict, req: dict, entries) -> dict | None:
    s2 = s2xlate_of(ctx, req)
    vpn = (req["vaddr"] >> 12) & mask(38)
    k = vpn & 7
    for entry in entries or []:
        if not entry.get("valid", 1):
            continue
        if entry.get("getGpa", 0):
            continue
        if entry["s2xlate"] != s2:
            continue
        # Table writes derive the subpage valid/PTE index masks from the
        # stored tag/page; both must select the requested subpage.
        valididx = ((1 << (entry["s2_tag"] & 7)) if s2 == 2
                    else entry.get("s1_valididx", 0))
        if not ((valididx >> k) & 1):
            continue
        lvl = (entry["s2_level"] if s2 == 2 else entry["s1_level"])
        if s2 == 3:
            lvl = min(entry["s1_level"], entry["s2_level"])
        if s2 in (2, 3) and lvl == 0:
            ent_n = (entry["s2_n"] if s2 == 2 else (
                entry["s1_n"] or entry["s2_n"]))
            if not ent_n:
                pteidx = ((1 << (entry["s2_tag"] & 7)) if s2 == 2
                          else entry.get("s1_pteidx", 0))
                if not ((pteidx >> k) & 1):
                    continue
        if not match_fields(ctx, req, entry, s2):
            continue
        return entry
    return None


def evaluate(ctx: dict, req: dict, entries=None, ret=None,
             *, prev_raw_valid: bool = False,
             shared_block: bool = False,
             prev_return_block: bool = False,
             matched_return_current: bool = False,
             matched_gpa_result: bool = False,
             rob_pending=(0, 0, 0),
             last_redirect_match: bool = False) -> dict:
    """Compute expectation for one response record of one lane.

    Parameters are the stable Context, the request dict driven in this cycle,
    the shadow table entries visible before this edge and an optional
    same-cycle Return.  ``req`` is expected to be a valid (req_valid=1)
    request; bookkeeping fields are included for convenience.
    """
    req = dict(req)
    req.setdefault("req_valid", 1)
    pre = precheck(ctx, req)
    s2 = pre["s2xlate"]
    vpn = pre["vpn"]
    bypass = bypass_hit(ctx, req, ret)
    table_sel = table_hit(ctx, req, entries)
    hit = bool(bypass or table_sel is not None)
    sel = ret if bypass else (table_sel if table_sel is not None else None)
    ppn, _ = _ppn_pbmt(ctx, req, sel) if sel is not None else (0, 0)
    perms = perms_from_sel(sel)
    chk = access_check(ctx, req, perms)
    translate = chk["translateEnable"]
    hit_ppn = ppn if hit else 0
    if translate:
        paddr_0 = ((hit_ppn & mask(36)) << 12) | (req["vaddr"] & 0xFFF)
    else:
        paddr_0 = (req["pmp_addr"] & mask(48)) if req["no_translate"] \
            else (req["vaddr"] & mask(48))
    pbmt_0 = chk["pbmt"] if translate else 0
    if translate and sel is not None:
        pbmt_0 = _ppn_pbmt(ctx, req, sel)[1]
    else:
        pbmt_0 = 0
    has_gpf = bool(hit and (chk["gpf_ld"] or chk["gpf_st"]
                            or chk["gpf_instr"]))
    accepted = (req.get("req_valid", 1) == 1) and not req["kill"]
    gpf_ms = bool(
        has_gpf and not bypass and s2 != 2 and not req["fromHwPrefetch"]
        and not last_redirect_match and not matched_gpa_result
    )
    result_miss = bool((not hit and translate) or gpf_ms)
    reg_prefault = pre["prefault_any"]
    public_miss = bool(not reg_prefault and result_miss)
    fast_miss = bool(not hit and translate)

    # Exception outputs: precheck faults take priority when registered.
    exc = {
        "pf_ld": chk["pf_ld"], "pf_st": chk["pf_st"],
        "gpf_ld": chk["gpf_ld"], "gpf_st": chk["gpf_st"],
        "af_ld": chk["af_ld"], "af_st": chk["af_st"],
    }
    if reg_prefault:
        is_ld = chk["isLd"]
        is_st = chk["isSt"]
        exc = {
            "pf_ld": bool(pre["prefault_pf"] and is_ld),
            "pf_st": bool(pre["prefault_pf"] and is_st),
            "gpf_ld": bool(pre["prefault_gpf"] and is_ld),
            "gpf_st": bool(pre["prefault_gpf"] and is_st),
            "af_ld": bool(pre["prefault_af"] and (req["cmd"] & 0x3) == 0),
            "af_st": bool(pre["prefault_af"] and (req["cmd"] & 0x3) == 1),
        }
    late_kill = bool(req["req_kill"] and prev_raw_valid)
    if req.get("lane") == 3:
        late_kill = False
    candidate = bool(accepted and result_miss)
    rob_triplet = (
        req["debug_robIdx_flag"],
        req["debug_robIdx_value"],
        req["debug_robIdx_isFormer"],
    )
    can_get_gpa = bool(
        rob_triplet == tuple(rob_pending)
        or (req["cmd"] & 0x3) == 2
        or (req.get("lane") == 3 and req["frm_mabuf"])
    )
    replay_needed = bool(
        gpf_ms and accepted and not req["req_kill"] and not can_get_gpa
    )
    block = bool(shared_block or prev_return_block
                 or matched_return_current or replay_needed)
    walk_valid = bool(candidate and not block and not late_kill)
    retry = bool(late_kill or (candidate and block))
    return {
        "resp_valid": int(accepted),
        "paddr_0": paddr_0,
        "pbmt_0": pbmt_0,
        "fullva": pre["effective_va"],
        "miss": int(public_miss),
        "fastMiss": int(fast_miss),
        "isForVSnonLeafPTE": int(
            (not reg_prefault) and chk["isForVSnonLeafPTE"]),
        "isHyper": int(chk["isHyper"]),
        "vaNeedExt": int(not reg_prefault),
        "excp_0_gpf_ld": int(exc["gpf_ld"]),
        "excp_0_gpf_st": int(exc["gpf_st"]),
        "excp_0_pf_ld": int(exc["pf_ld"]),
        "excp_0_pf_st": int(exc["pf_st"]),
        "excp_0_af_ld": int(exc["af_ld"]),
        "excp_0_af_st": int(exc["af_st"]),
        "s2xlate": s2,
        "hit": hit,
        "bypass_hit": bool(bypass),
        "table_hit": table_sel is not None,
        "has_gpf": has_gpf,
        "walk_valid": int(walk_valid),
        "walk_vpn": vpn,
        "walk_s2xlate": s2,
        "walk_getGpa": int(has_gpf),
        "walk_fromHwPrefetch": int(req["fromHwPrefetch"]),
        "retry": int(retry),
    }


# ---------------------------------------------------------------------------
# P-FILL write gate helper (batch-independent bootstrap; replacement/fences
# are already anchored here so later scenarios can reuse the same contract).
# ---------------------------------------------------------------------------

def write_gate_open(ctx: dict, fence_active: bool = False,
                    need_gpa: bool = False,
                    need_gpa_wire: bool = False,
                    ret: dict | None = None) -> bool:
    """P-FILL write enable for a normal (non refill) Return."""
    if not ret or not ret.get("valid", 1):
        return False
    if ret.get("getGpa", 0):
        return False
    if need_gpa or need_gpa_wire or fence_active:
        return False
    if (ctx["satp_changed"] or ctx["vsatp_changed"] or ctx["hgatp_changed"]
            or ctx["priv_virtChanged"]):
        return False
    return True


# ---------------------------------------------------------------------------
# P-SIDE protect / count model
# ---------------------------------------------------------------------------

def protect_expect(ctx: dict, req: dict, entries=None, ret=None,
                   *, live_pmp_addr: int | None = None,
                   prev_cmd: int | None = None,
                   prev_hlvx: int | None = None,
                   prev_req_valid: bool = False) -> dict:
    """Independent Protect output for one response cycle (n+1)."""
    ev = evaluate(ctx, req, entries=entries, ret=ret)
    direct = bool(req["no_translate"])
    valid = bool(ev["resp_valid"] or direct)
    if live_pmp_addr is None:
        live_pmp_addr = req["pmp_addr"]
    if direct:
        addr = live_pmp_addr & mask(48)
    else:
        addr = ev["paddr_0"] & mask(48)
    cmd = 7 if req["hlvx"] else (req["cmd"] & 0x7)
    if direct and not req.get("req_valid", 1):
        cmd = (7 if prev_hlvx else (prev_cmd or 0)) & 0x7
    is_hyper = bool(ev["isHyper"])
    mode = (ctx["priv_dmode"] if (req["fromHwPrefetch"] or not is_hyper)
            else ctx["priv_spvp"])
    return {
        "valid": int(valid),
        "addr": addr,
        "cmd": cmd,
        "mode": mode,
    }


def perf0_count_for_request(ctx: dict, req: dict) -> int:
    """Perf_0 summand for one lane in one cycle (translate & raw valid)."""
    if req.get("req_valid", 1) != 1:
        return 0
    return int(access_translate_enable(ctx, req))


def perf1_count_for_request(ctx: dict, req: dict, entries=None,
                            ret=None) -> int:
    """Perf_1 summand: Walk valid for one lane in one cycle (no block)."""
    ev = evaluate(ctx, req, entries=entries, ret=ret)
    return int(ev["walk_valid"])
