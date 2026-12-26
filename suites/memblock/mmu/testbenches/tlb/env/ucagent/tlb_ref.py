"""Independent reference helpers for TLB scenario tests.

The helpers build legal stimulus payloads and independent expectations from the
confirmed contract ``TLB/component_spec.md`` (P-QUERY/P-LOOKUP/P-WALK/P-CANCEL)
and ``docs/spec/verification/TLB.md``.  They never read DUT output or internal
state to construct an expectation.
"""

from __future__ import annotations

from . import INPUT_WIDTHS

MASK36 = (1 << 36) - 1
MASK38 = (1 << 38) - 1
MASK50 = (1 << 50) - 1
MASK64 = (1 << 64) - 1


def tag_for(vpn, *, n=False):
    """Build the 35-bit S1 tag for a level-0 leaf query VPN."""
    tag = (((vpn >> 27) & 0x7FF) << 24) | (((vpn >> 18) & 0x1FF) << 15) | (
        ((vpn >> 9) & 0x1FF) << 6
    )
    if n:
        tag |= ((vpn >> 4) & 0x1F) << 1
    else:
        tag |= (vpn >> 3) & 0x3F
    return tag & ((1 << 35) - 1)


def _base_refill():
    return {name: 0 for name in INPUT_WIDTHS if name.startswith("io_ptw_resp_bits_")}


def _set_s1_ppn(payload, vpn, ppn0, level, n):
    if level == 0 and not n:
        payload["io_ptw_resp_bits_s1_entry_ppn"] = (ppn0 >> 3) & ((1 << 41) - 1)
        low = ppn0 & 7
        for index in range(8):
            payload[f"io_ptw_resp_bits_s1_ppn_low_{index}"] = low
    elif level == 0 and n:
        payload["io_ptw_resp_bits_s1_entry_ppn"] = ((ppn0 >> 4) << 1) & ((1 << 41) - 1)
    elif level == 1:
        payload["io_ptw_resp_bits_s1_entry_ppn"] = ((ppn0 >> 9) << 6) & ((1 << 41) - 1)
    elif level == 2:
        payload["io_ptw_resp_bits_s1_entry_ppn"] = ((ppn0 >> 18) << 15) & ((1 << 41) - 1)
    elif level == 3:
        payload["io_ptw_resp_bits_s1_entry_ppn"] = ((ppn0 >> 27) << 24) & ((1 << 41) - 1)
    else:
        raise ValueError(f"bad level {level}")


def _set_s1_perms(payload, *, r=1, x=1, a=1, w=0, u=0, d=0, g=0, pf=0, af=0):
    payload["io_ptw_resp_bits_s1_entry_perm_r"] = r
    payload["io_ptw_resp_bits_s1_entry_perm_x"] = x
    payload["io_ptw_resp_bits_s1_entry_perm_a"] = a
    payload["io_ptw_resp_bits_s1_entry_perm_w"] = w
    payload["io_ptw_resp_bits_s1_entry_perm_u"] = u
    payload["io_ptw_resp_bits_s1_entry_perm_d"] = d
    payload["io_ptw_resp_bits_s1_entry_perm_g"] = g
    payload["io_ptw_resp_bits_s1_pf"] = pf
    payload["io_ptw_resp_bits_s1_af"] = af


def _set_s2_perms(payload, *, r=1, x=1, a=1, w=0, d=0, gpf=0, gaf=0):
    payload["io_ptw_resp_bits_s2_entry_perm_r"] = r
    payload["io_ptw_resp_bits_s2_entry_perm_x"] = x
    payload["io_ptw_resp_bits_s2_entry_perm_a"] = a
    payload["io_ptw_resp_bits_s2_entry_perm_w"] = w
    payload["io_ptw_resp_bits_s2_entry_perm_d"] = d
    payload["io_ptw_resp_bits_s2_gpf"] = gpf
    payload["io_ptw_resp_bits_s2_gaf"] = gaf


def _set_valididx(payload, valididx, pteidx):
    for index in range(8):
        payload[f"io_ptw_resp_bits_s1_valididx_{index}"] = (valididx >> index) & 1
        payload[f"io_ptw_resp_bits_s1_pteidx_{index}"] = (pteidx >> index) & 1


def s1_payload(
    vpn,
    *,
    stage=0,
    ppn0=0,
    level=0,
    asid=0,
    vmid=0,
    pbmt=0,
    n=False,
    s1_v=1,
    valididx=0xFF,
    pteidx=0xFF,
    perms=None,
    s1_pf=0,
    s1_af=0,
    get_gpa=0,
    from_hw_prefetch=0,
    s2_pbmt=0,
    s2_ppn=0,
    s2_level=0,
    s2_gpf=0,
    s2_gaf=0,
):
    payload = _base_refill()
    payload["io_ptw_resp_valid"] = 1
    payload["io_ptw_resp_bits_s2xlate"] = stage
    payload["io_ptw_resp_bits_s1_entry_tag"] = tag_for(vpn, n=n)
    payload["io_ptw_resp_bits_s1_entry_asid"] = asid
    payload["io_ptw_resp_bits_s1_entry_vmid"] = vmid & 0x3FFF
    payload["io_ptw_resp_bits_s1_entry_n"] = 1 if n else 0
    payload["io_ptw_resp_bits_s1_entry_pbmt"] = pbmt
    payload["io_ptw_resp_bits_s1_entry_level"] = level
    payload["io_ptw_resp_bits_s1_entry_v"] = s1_v
    payload["io_ptw_resp_bits_s1_addr_low"] = vpn & 7
    _set_s1_ppn(payload, vpn, ppn0, level, n)
    _set_valididx(payload, valididx, pteidx)
    perm = dict(r=1, x=1, a=1, w=0, u=0, d=0, g=0, pf=s1_pf, af=s1_af)
    if perms:
        perm.update(perms)
    _set_s1_perms(payload, **perm)
    payload["io_ptw_resp_bits_s2_entry_pbmt"] = s2_pbmt
    payload["io_ptw_resp_bits_s2_entry_ppn"] = s2_ppn & MASK38
    payload["io_ptw_resp_bits_s2_entry_level"] = s2_level
    payload["io_ptw_resp_bits_s2_entry_vmid"] = vmid & 0x3FFF
    _set_s2_perms(payload, gpf=s2_gpf, gaf=s2_gaf)
    payload["io_ptw_resp_bits_getGpa"] = get_gpa
    payload["io_ptw_resp_bits_fromHwPrefetch"] = from_hw_prefetch
    return payload


def s2_payload(
    vpn,
    *,
    ppn0=0,
    vmid=0,
    pbmt=0,
    perms=None,
    gpf=0,
    gaf=0,
    tag=None,
    n=0,
    s1_asid=0,
):
    payload = _base_refill()
    payload["io_ptw_resp_valid"] = 1
    payload["io_ptw_resp_bits_s2xlate"] = 2
    payload["io_ptw_resp_bits_s1_entry_asid"] = s1_asid
    payload["io_ptw_resp_bits_s2_entry_tag"] = vpn if tag is None else tag
    payload["io_ptw_resp_bits_s2_entry_vmid"] = vmid & 0x3FFF
    payload["io_ptw_resp_bits_s2_entry_n"] = n
    payload["io_ptw_resp_bits_s2_entry_pbmt"] = pbmt
    payload["io_ptw_resp_bits_s2_entry_ppn"] = ppn0 & MASK36
    payload["io_ptw_resp_bits_s2_entry_level"] = 0
    perm = dict(r=1, x=1, a=1, w=0, d=0, gpf=gpf, gaf=gaf)
    if perms:
        perm.update(perms)
    _set_s2_perms(payload, **perm)
    return payload


def s3_payload(
    vpn,
    *,
    s1_ppn0=0,
    s2_ppn0=0,
    asid=0,
    vmid=0,
    s1_pbmt=0,
    s2_pbmt=0,
    s1_valididx=0xFF,
    s1_pteidx=0xFF,
    s1_n=False,
    s1_v=1,
    s1_pf=0,
    s1_af=0,
    s2_gpf=0,
    s2_gaf=0,
):
    payload = _base_refill()
    payload["io_ptw_resp_valid"] = 1
    payload["io_ptw_resp_bits_s2xlate"] = 3
    payload["io_ptw_resp_bits_s1_entry_tag"] = tag_for(vpn, n=s1_n)
    payload["io_ptw_resp_bits_s1_entry_asid"] = asid
    payload["io_ptw_resp_bits_s1_entry_vmid"] = vmid & 0x3FFF
    payload["io_ptw_resp_bits_s1_entry_n"] = 1 if s1_n else 0
    payload["io_ptw_resp_bits_s1_entry_pbmt"] = s1_pbmt
    payload["io_ptw_resp_bits_s1_entry_level"] = 0
    payload["io_ptw_resp_bits_s1_entry_v"] = s1_v
    payload["io_ptw_resp_bits_s1_addr_low"] = vpn & 7
    _set_s1_ppn(payload, vpn, s1_ppn0, 0, s1_n)
    _set_valididx(payload, s1_valididx, s1_pteidx)
    _set_s1_perms(payload, pf=s1_pf, af=s1_af)
    payload["io_ptw_resp_bits_s2_entry_tag"] = vpn & MASK38
    payload["io_ptw_resp_bits_s2_entry_vmid"] = vmid & 0x3FFF
    payload["io_ptw_resp_bits_s2_entry_n"] = 0
    payload["io_ptw_resp_bits_s2_entry_pbmt"] = s2_pbmt
    payload["io_ptw_resp_bits_s2_entry_ppn"] = s2_ppn0 & MASK36
    payload["io_ptw_resp_bits_s2_entry_level"] = 0
    _set_s2_perms(payload, gpf=s2_gpf, gaf=s2_gaf)
    return payload


# ---------------------------------------------------------------------------
# Configurations (delayed control inputs)
# ---------------------------------------------------------------------------

def cfg_bare(*, imode=1, **extra):
    cfg = {"io_csr_priv_imode": imode}
    cfg.update(extra)
    return cfg


def cfg_stage0(*, mode=8, asid=0x12, imode=1, **extra):
    cfg = {
        "io_csr_priv_imode": imode,
        "io_csr_priv_virt": 0,
        "io_csr_satp_mode": mode,
        "io_csr_satp_asid": asid,
        "io_csr_vsatp_mode": 0,
        "io_csr_hgatp_mode": 0,
    }
    cfg.update(extra)
    return cfg


def cfg_stage1(*, vsatp_asid=0x12, hgatp_vmid=0, imode=1, vsatp_mode=8, **extra):
    cfg = {
        "io_csr_priv_imode": imode,
        "io_csr_priv_virt": 1,
        "io_csr_satp_mode": 0,
        "io_csr_vsatp_mode": vsatp_mode,
        "io_csr_vsatp_asid": vsatp_asid,
        "io_csr_hgatp_mode": 0,
        "io_csr_hgatp_vmid": hgatp_vmid,
    }
    cfg.update(extra)
    return cfg


def cfg_stage2(*, hgatp_vmid=0, imode=1, hgatp_mode=8, **extra):
    cfg = {
        "io_csr_priv_imode": imode,
        "io_csr_priv_virt": 1,
        "io_csr_satp_mode": 0,
        "io_csr_vsatp_mode": 0,
        "io_csr_hgatp_mode": hgatp_mode,
        "io_csr_hgatp_vmid": hgatp_vmid,
    }
    cfg.update(extra)
    return cfg


def cfg_stage3(
    *,
    vsatp_asid=0x12,
    hgatp_vmid=0,
    imode=1,
    vsatp_mode=8,
    hgatp_mode=8,
    **extra,
):
    cfg = {
        "io_csr_priv_imode": imode,
        "io_csr_priv_virt": 1,
        "io_csr_satp_mode": 0,
        "io_csr_vsatp_mode": vsatp_mode,
        "io_csr_vsatp_asid": vsatp_asid,
        "io_csr_hgatp_mode": hgatp_mode,
        "io_csr_hgatp_vmid": hgatp_vmid,
    }
    cfg.update(extra)
    return cfg


# ---------------------------------------------------------------------------
# Independent expectations
# ---------------------------------------------------------------------------

def paddr_from_ppn0(vaddr, ppn0):
    return ((ppn0 & MASK36) << 12) | (vaddr & 0xFFF)


def paddr_level(vaddr, ppn0, level):
    """Physical address for a leaf at ``level`` whose low PPN bits come from vaddr."""
    low_bits = 12 + 9 * level
    return ((ppn0 >> (9 * level)) << low_bits) | (vaddr & ((1 << low_bits) - 1))


def gpaddr_from_s1(vaddr, s1_ppn41, s1_ppn_low, level=0, n=False, leaf=True):
    """Independent gpaddr for a stage-0/1/3 S1 leaf in the bypass path."""
    vpn = (vaddr >> 12) & MASK38
    ppn = s1_ppn41 & ((1 << 41) - 1)
    if not leaf:
        gvpn = (ppn << 3) | (s1_ppn_low & 7)
    elif level == 0 and n:
        gvpn = (ppn << 3) | (vpn & 0xF)
    elif level == 0:
        gvpn = (ppn << 3) | (s1_ppn_low & 7)
    elif level == 1:
        gvpn = ((ppn >> 6) << 9) | (vpn & 0x1FF)
    elif level == 2:
        gvpn = ((ppn >> 15) << 18) | (vpn & 0x3FFFF)
    elif level == 3:
        gvpn = ((ppn >> 24) << 27) | (vpn & 0x7FFFFFF)
    else:
        raise ValueError(level)
    return ((gvpn & ((1 << 44) - 1)) << 12) | (vaddr & 0xFFF)


def hit_expectation(vaddr, ppn0, *, pbmt=0):
    return hit_expectation_paddr(paddr_from_ppn0(vaddr, ppn0), pbmt=pbmt)


def hit_expectation_paddr(paddr, *, pbmt=0):
    return {
        "io_requestor_0_resp_bits_paddr_0": paddr & ((1 << 48) - 1),
        "io_requestor_0_resp_bits_pbmt_0": pbmt,
        "io_requestor_0_resp_bits_miss": 0,
        "io_requestor_0_resp_bits_isForVSnonLeafPTE": 0,
        "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
        "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
        "io_requestor_0_resp_bits_excp_0_af_instr": 0,
        "io_ptw_req_0_valid": 0,
    }


def miss_expectation(vaddr, stage=0, *, walk_valid=1, get_gpa=0):
    return {
        "io_requestor_0_resp_bits_miss": 1,
        "io_ptw_req_0_valid": walk_valid,
        "io_ptw_req_0_bits_vpn": (vaddr >> 12) & MASK38,
        "io_ptw_req_0_bits_s2xlate": stage,
        "io_ptw_req_0_bits_getGpa": get_gpa,
    }


def bare_expectation(vaddr):
    return {
        "io_requestor_0_resp_bits_paddr_0": vaddr & ((1 << 48) - 1),
        "io_requestor_0_resp_bits_pbmt_0": 0,
        "io_requestor_0_resp_bits_miss": 0,
        "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
        "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
        "io_requestor_0_resp_bits_excp_0_af_instr": 0,
        "io_ptw_req_0_valid": 0,
    }


# ---------------------------------------------------------------------------
# Cycle driving helpers (explicitly reset per-cycle control pins)
# ---------------------------------------------------------------------------

async def idle(env, **updates):
    payload = {
        "io_requestor_0_req_valid": 0,
        "io_flushPipe_0": 0,
        "io_ptw_resp_valid": 0,
    }
    payload.update(updates)
    return await env.cycle(updates=payload)


async def apply_config(env, updates, *, settle_cycles=3):
    await idle(env, **updates)
    for _ in range(settle_cycles):
        await idle(env)


async def refill(env, payload, *, idle_after=1):
    upd = dict(payload)
    upd["io_requestor_0_req_valid"] = 0
    upd["io_flushPipe_0"] = 0
    record = await env.cycle(updates=upd)
    for _ in range(idle_after):
        await idle(env)
    return record


async def query(env, vaddr, *, fullva=None, refill_payload=None, flush=0, **updates):
    if fullva is None:
        fullva = vaddr
    extra = {
        "io_flushPipe_0": flush,
        "io_ptw_resp_valid": 0,
    }
    if refill_payload is not None:
        extra.update(refill_payload)
    extra.update(updates)
    tx = env.offer_query({"vaddr": vaddr, "fullva": fullva}, updates=extra)
    record = await env.wait_response(tx)
    return tx, record


def check_cell(env, ut_check, matrix_id, expected, record, *, label=None):
    """Record a matrix comparison and settle the transaction in the env."""
    actual = {name: record.values[name] for name in expected}
    ut_check(matrix_id, expected=expected, actual=actual)
    env.compare(expected, record, label=label)
    return actual
