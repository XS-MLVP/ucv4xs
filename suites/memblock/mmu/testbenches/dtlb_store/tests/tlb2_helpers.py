"""Independent TLB_2 transaction builders and port-field selectors.

Expected values used by the scenario tests come from the confirmed TLB_2
component specification and the design/verification contracts:

* ``TLB_2/component_spec.md`` P-PIPE, P-LOOKUP, P-WALK and appendix A/B;
* ``ut_project/docs/spec/design/TLB_2.md`` FC/CK requirements;
* ``ut_project/docs/spec/verification/TLB_2.md`` scenario stimulus/expected.

The builders below describe the legal PTW Return and Query encodings (field
names/widths from appendix A) and the port selectors read the same-edge DUT
snapshot produced by the environment.  They never read DUT internal state to
derive an expected value.
"""

from suites.memblock.mmu.testbenches.dtlb_store.env.ucagent import build_inputs  # re-exported for convenience

MASK48 = (1 << 48) - 1
MASK50 = (1 << 50) - 1
MASK44 = (1 << 44) - 1
MASK38 = (1 << 38) - 1
MASK36 = (1 << 36) - 1
MASK33 = (1 << 33) - 1
MASK64 = (1 << 64) - 1


def cfg(**kwargs):
    """Return a sparse Config payload (unspecified ports default to zero)."""
    return dict(kwargs)


def query(vaddr, cmd=0, fullva=None, **extra):
    """Build one legal active Query payload."""
    payload = {
        "valid": 1,
        "vaddr": vaddr & MASK50,
        "fullva": (vaddr & MASK50) if fullva is None else (fullva & MASK64),
        "cmd": cmd,
    }
    payload.update(extra)
    return payload


def inactive_query():
    return {"valid": 0}


def _vpn_of(vaddr):
    return (vaddr >> 12) & MASK38


def make_return(vaddr, gvpn=0, *, s2xlate=0,
                s1_level=0, s2_level=0,
                s1_asid=0, s1_vmid=0, s2_vmid=None,
                s1_n=0, s2_n=0,
                pbmt=0, s2_pbmt=0,
                r=1, w=1, x=1, u=1, a=1, d=1, g=0,
                s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
                s1_v=1, s1_pf=0, s1_af=0, s2_gpf=0, s2_gaf=0,
                s1_tag=None, s2_tag=None, s1_ppn=None, s2_ppn=None,
                s1_ppn_low=None, addr_low=None,
                valididx=0xFF, pteidx=0,
                get_gpa=0, from_hw_prefetch=0,
                valid=1, **extra):
    """Build one legal single-route Return broadcast.

    ``gvpn`` is the 44-bit guest physical page number used by the S1 leaf
    encoding (the interface splits it into the 41-bit entry PPN and the 3-bit
    per-page low field).  For S2-only and two-stage entries the same value is
    mirrored into the 38-bit S2 entry PPN unless ``s2_ppn`` is supplied.
    """
    vpn = _vpn_of(vaddr)
    if s1_tag is None:
        s1_tag = (vpn >> 3) & ((1 << 35) - 1)
    if s2_tag is None:
        s2_tag = vpn & MASK38
    if addr_low is None:
        addr_low = vpn & 0x7
    if s1_ppn is None:
        s1_ppn = (gvpn >> 3) & ((1 << 41) - 1)
    if s1_ppn_low is None:
        s1_ppn_low = gvpn & 0x7
    if s2_ppn is None:
        s2_ppn = gvpn & MASK38
    if s2_vmid is None:
        s2_vmid = s1_vmid if s1_vmid else 0
    valididx_bits = [(valididx >> i) & 1 for i in range(8)]
    pteidx_bits = [(pteidx >> i) & 1 for i in range(8)]
    payload = {
        "valid": valid,
        "s2xlate": s2xlate,
        "s1_entry_tag": s1_tag & ((1 << 35) - 1),
        "s1_entry_asid": s1_asid & 0xFFFF,
        "s1_entry_vmid": s1_vmid & 0x3FFF,
        "s1_entry_n": s1_n,
        "s1_entry_pbmt": pbmt & 0x3,
        "s1_entry_perm_d": d,
        "s1_entry_perm_a": a,
        "s1_entry_perm_g": g,
        "s1_entry_perm_u": u,
        "s1_entry_perm_x": x,
        "s1_entry_perm_w": w,
        "s1_entry_perm_r": r,
        "s1_entry_level": s1_level & 0x3,
        "s1_entry_v": s1_v,
        "s1_entry_ppn": s1_ppn & ((1 << 41) - 1),
        "s1_addr_low": addr_low & 0x7,
        "s1_pf": s1_pf,
        "s1_af": s1_af,
        "s2_entry_tag": s2_tag & MASK38,
        "s2_entry_vmid": s2_vmid & 0x3FFF,
        "s2_entry_n": s2_n,
        "s2_entry_pbmt": s2_pbmt & 0x3,
        "s2_entry_ppn": s2_ppn & MASK38,
        "s2_entry_perm_d": s2_d,
        "s2_entry_perm_a": s2_a,
        "s2_entry_perm_x": s2_x,
        "s2_entry_perm_w": s2_w,
        "s2_entry_perm_r": s2_r,
        "s2_entry_level": s2_level & 0x3,
        "s2_gpf": s2_gpf,
        "s2_gaf": s2_gaf,
        "get_gpa": get_gpa,
        "from_hw_prefetch": from_hw_prefetch,
    }
    for i in range(8):
        payload[f"s1_ppn_low_{i}"] = s1_ppn_low & 0x7
        payload[f"s1_valididx_{i}"] = valididx_bits[i]
        payload[f"s1_pteidx_{i}"] = pteidx_bits[i]
    payload.update(extra)
    return payload


def effective_va(fullva, pmm=0, sign_extend=False):
    """Independent P-LOOKUP effectiveVa rule for PMM selection 0/2/3."""
    fullva &= MASK64
    if pmm == 2:
        low = fullva & ((1 << 57) - 1)
        if sign_extend and ((fullva >> 56) & 1):
            low |= ((1 << 7) - 1) << 57
        return low & MASK64
    if pmm == 3:
        low = fullva & ((1 << 48) - 1)
        if sign_extend and ((fullva >> 47) & 1):
            low |= ((1 << 16) - 1) << 48
        return low & MASK64
    return fullva


def s1_leaf_paddr(gvpn, vaddr):
    """P-LOOKUP physical address for an S1 leaf page (48-bit paddr)."""
    return (((gvpn & MASK36) << 12) | (vaddr & 0xFFF)) & MASK48


def s2_leaf_paddr(gvpn, vaddr):
    """P-LOOKUP physical address when the S2 entry supplies the PPN."""
    return (((gvpn & MASK36) << 12) | (vaddr & 0xFFF)) & MASK48


def s1_gpa(gvpn, offset_or_index):
    """P-WALK GPA for S1 leaf offset or non-leaf page-table index*8."""
    return (((gvpn & MASK44) << 12) | (offset_or_index & 0xFFF)) & MASK64


REPLY_FIELDS = (
    "valid", "paddr_0", "gpaddr_0", "fullva", "pbmt_0", "miss",
    "is_for_vs_nonleaf_pte", "va_need_ext", "is_hyper",
    "gpf_ld", "gpf_st", "pf_ld", "pf_st", "af_ld", "af_st",
)
WALK_FIELDS = ("valid", "vpn", "s2xlate", "get_gpa", "from_hw_prefetch")
PROTECT_FIELDS = ("valid", "addr", "cmd", "pmp_mode")
EXCP_FIELDS = ("gpf_ld", "gpf_st", "pf_ld", "pf_st", "af_ld", "af_st")


def reply_sel(resp, *keys, lane=0):
    reply = resp[f"reply{lane}"]
    return {key: reply[key] for key in keys}


def reply_all(resp, lane=0):
    reply = resp[f"reply{lane}"]
    return {key: reply[key] for key in REPLY_FIELDS}


def walk_sel(resp, *keys, lane=0):
    walk = resp[f"walk{lane}"]
    return {key: walk[key] for key in keys}


def walk_all(resp, lane=0):
    walk = resp[f"walk{lane}"]
    return {key: walk[key] for key in WALK_FIELDS}


def protect_sel(resp, *keys, lane=0):
    protect = resp[f"protect{lane}"]
    return {key: protect[key] for key in keys}


def exc_sel(resp, lane=0):
    return {key: resp[f"reply{lane}"][key] for key in EXCP_FIELDS}


def empty_actual(resp):
    return {
        "reply0_valid": resp["reply0"]["valid"],
        "reply1_valid": resp["reply1"]["valid"],
        "protect0_valid": resp["protect0"]["valid"],
        "protect1_valid": resp["protect1"]["valid"],
        "walk0_valid": resp["walk0"]["valid"],
        "walk1_valid": resp["walk1"]["valid"],
    }


EMPTY_EXPECTED = {
    "reply0_valid": 0,
    "reply1_valid": 0,
    "protect0_valid": 0,
    "protect1_valid": 0,
    "walk0_valid": 0,
    "walk1_valid": 0,
}


def per_config(**overrides):
    base = {
        "satp_mode": 0,
        "satp_asid": 0,
        "satp_changed": 0,
        "vsatp_mode": 0,
        "vsatp_asid": 0,
        "vsatp_changed": 0,
        "hgatp_mode": 0,
        "hgatp_vmid": 0,
        "hgatp_changed": 0,
        "priv_mxr": 0,
        "priv_sum": 0,
        "priv_vmxr": 0,
        "priv_vsum": 0,
        "priv_virt": 0,
        "priv_virt_changed": 0,
        "priv_fence_virt": 0,
        "priv_spvp": 0,
        "priv_imode": 0,
        "priv_dmode": 0,
    }
    base.update(overrides)
    return base
