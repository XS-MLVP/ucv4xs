"""Shared independent oracles and observation helpers for PTW scenarios.

All expected values here are derived from ``PTW/component_spec.md`` (P-ACCEPT,
P-WALK, P-RESULT, P-CONTROL and appendices) and simple integer models, never
from DUT outputs or RTL internals.  The helpers only translate observable DUT
snapshots/logs into the projections compared by ``ut_check``.
"""

from __future__ import annotations

from typing import Any

MASK36 = (1 << 36) - 1
MASK44 = (1 << 44) - 1
MASK48 = (1 << 48) - 1


# ---------------------------------------------------------------------------
# independent PTE / address / response models
# ---------------------------------------------------------------------------
def leaf_flags(
    *,
    d: int = 1,
    a: int = 1,
    g: int = 0,
    u: int = 1,
    x: int = 1,
    w: int = 1,
    r: int = 1,
    v: int = 1,
) -> int:
    return (
        (d << 7)
        | (a << 6)
        | (g << 5)
        | (u << 4)
        | (x << 3)
        | (w << 2)
        | (r << 1)
        | v
    )


def leaf_pte(
    *,
    ppn: int = 0x40000,
    n: int = 0,
    pbmt: int = 0,
    reserved: int = 0,
    ppn_high: int = 0,
    flags: int | None = None,
) -> int:
    value = (
        ((n & 1) << 63)
        | ((pbmt & 0x3) << 61)
        | ((reserved & 0x7F) << 54)
        | ((ppn_high & 0xFF) << 46)
        | ((ppn & MASK44) << 10)
        | (leaf_flags() if flags is None else flags)
    )
    return value


def level_aligned_leaf_ppn(level: int) -> int:
    """A valid leaf page number whose low alignment bits are zero."""
    if level == 3:
        return 1 << 27
    if level == 2:
        return 1 << 18
    if level == 1:
        return 1 << 12
    return 0x40


def vpn_index(vpn: int, level: int) -> int:
    shift = {3: 27, 2: 18, 1: 9}[level]
    return (vpn >> shift) & 0x1FF


def read_pte_address(level: int, vpn: int, page_number: int) -> int:
    """48-bit MEM/PMP read address for a direct table walk."""
    index = vpn_index(vpn, level)
    return (((page_number & MASK36) << 12) | (index << 3)) & MASK48


def generated_entry(
    pte: int,
    *,
    level: int,
    vpn: int,
    asid: int,
    vmid: int,
    pte_valid: int = 1,
    pf: int = 0,
    af: int = 0,
    cf: int = 0,
    resp_level: int | None = None,
    ppn_fallback: int = 0,
) -> dict[str, int]:
    """One generated-group response entry derived from the PTE contract."""
    pte_n = (pte >> 63) & 1
    pbmt = (pte >> 61) & 0x3
    pte_ppn_high = (pte >> 46) & 0xFF
    pte_ppn = (pte >> 10) & MASK36
    full_ppn = ((pte_ppn_high << 36) | pte_ppn) & MASK44
    lvl = level if resp_level is None else resp_level

    resp_pte_pbmt = pbmt if pte_valid else 0
    resp_low36 = pte_ppn if pte_valid else (ppn_fallback & MASK36)
    resp_high8 = pte_ppn_high if pte_valid else ((ppn_fallback >> 36) & 0xFF)
    ppn_out = ((resp_high8 << 36) | resp_low36) >> 3
    ppn_low = resp_low36 & 0x7
    n_out = 1 if (pte_valid and pte_n and (resp_low36 & 0xF) == 0x8 and lvl == 0) else 0

    def perm(bit: int) -> int:
        return ((pte >> bit) & 1) if pte_valid else 0

    return {
        "tag": (vpn >> 3) & ((1 << 35) - 1),
        "asid": asid & 0xFFFF,
        "vmid": vmid & 0x3FFF,
        "n": n_out,
        "pbmt": resp_pte_pbmt,
        "perm_d": perm(7),
        "perm_a": perm(6),
        "perm_g": perm(5),
        "perm_u": perm(4),
        "perm_x": perm(3),
        "perm_w": perm(2),
        "perm_r": perm(1),
        "level": lvl & 0x3,
        "v": (pte & 1) if pte_valid else 0,
        "ppn": ppn_out,
        "ppn_low": ppn_low,
        "af": af & 1,
        "pf": pf & 1,
        "cf": cf & 1,
    }


def generated_response(
    *,
    source: int,
    s2xlate: int,
    pte: int,
    level: int,
    vpn: int,
    asid: int,
    vmid: int,
    pte_valid: int = 1,
    pf: int = 0,
    af: int = 0,
    cf: int = 0,
    resp_level: int | None = None,
    ppn_fallback: int = 0,
) -> dict[str, Any]:
    entry = generated_entry(
        pte,
        level=level,
        vpn=vpn,
        asid=asid,
        vmid=vmid,
        pte_valid=pte_valid,
        pf=pf,
        af=af,
        cf=cf,
        resp_level=resp_level,
        ppn_fallback=ppn_fallback,
    )
    return {
        "source": source & 0x3,
        "s2xlate": s2xlate & 0x3,
        "entries": [dict(entry) for _ in range(8)],
        "pteidx": 1 << (vpn & 0x7),
        "not_super": 0,
    }


def pte_low_bits(pte: int) -> dict[str, int]:
    return {
        "n": (pte >> 63) & 0x1,
        "pbmt": (pte >> 61) & 0x3,
        "reserved": (pte >> 54) & 0x7F,
        "ppn_high": (pte >> 46) & 0xFF,
        "ppn": (pte >> 10) & MASK36,
        "perm_d": (pte >> 7) & 0x1,
        "perm_a": (pte >> 6) & 0x1,
        "perm_g": (pte >> 5) & 0x1,
        "perm_u": (pte >> 4) & 0x1,
        "perm_x": (pte >> 3) & 0x1,
        "perm_w": (pte >> 2) & 0x1,
        "perm_r": (pte >> 1) & 0x1,
        "v": pte & 0x1,
    }


def page_fault_from_pte(pte: int, *, level: int, pbmte_enabled: int) -> int:
    """Independent page-fault decision from P-WALK PTE rules."""
    f = pte_low_bits(pte)
    r, w, x = f["perm_r"], f["perm_w"], f["perm_x"]
    v = f["v"]
    n = f["n"]
    pbmt = f["pbmt"]
    ppn = f["ppn"]
    is_leaf = bool(r or w or x)
    fault = bool(
        f["reserved"] != 0
        or pbmt == 3
        or ((not pbmte_enabled) and pbmt != 0)
    )
    if (not is_leaf) and v:
        if f["perm_u"] or f["perm_a"] or f["perm_d"] or n or pbmt != 0:
            fault = True
    else:
        if not v:
            fault = True
        if (not r) and w:
            fault = True
        if n and ((ppn & 0xF) != 0x8 or level != 0):
            fault = True
        if is_leaf and v:
            if level == 1 and (ppn & 0x1FF) != 0:
                fault = True
            if level == 2 and (ppn & 0x3FFFF) != 0:
                fault = True
            if level == 3 and (ppn & 0x7FFFFFF) != 0:
                fault = True
    return int(fault)


def pte_expected_response(
    *,
    pte: int,
    level: int,
    vpn: int,
    source: int,
    s2xlate: int,
    asid: int,
    vmid: int,
    pbmte_enabled: int,
    bitmap_enable: int = 0,
    bitmap_cf: int = 0,
    access_fault: int = 0,
    guest_fault: int = 0,
    pte_valid: int = 1,
    resp_level: int | None = None,
    ppn_fallback: int = 0,
    ppn_af_override: int | None = None,
):
    raw_s2xlate = s2xlate
    enable_s2 = raw_s2xlate != 0
    only_s1 = raw_s2xlate == 1
    if pte_valid:
        f = pte_low_bits(pte)
        pf = page_fault_from_pte(pte, level=level, pbmte_enabled=pbmte_enabled)
        if ppn_af_override is None:
            ppn_af = int(
                ((not enable_s2) or only_s1)
                and bool(
                    (bool(f["ppn_high"]) and bool(f["v"]))
                    or (bitmap_enable and bitmap_cf)
                )
            )
        else:
            ppn_af = int(ppn_af_override)
        af = int(
            (access_fault or ppn_af)
            and not pf
            and not guest_fault
        )
        cf_out = int(bitmap_enable and bitmap_cf)
    else:
        pf = 0
        ppn_af = int(ppn_af_override or 0)
        af = int(access_fault and not guest_fault)
        cf_out = 0
    lvl = level if resp_level is None else resp_level
    entry = generated_entry(
        pte if pte_valid else 0,
        level=level,
        vpn=vpn,
        asid=asid,
        vmid=vmid,
        pte_valid=pte_valid,
        pf=pf,
        af=af,
        cf=cf_out,
        resp_level=lvl,
        ppn_fallback=ppn_fallback,
    )
    return {
        "source": source & 0x3,
        "s2xlate": s2xlate & 0x3,
        "entries": [dict(entry) for _ in range(8)],
        "pteidx": 1 << (vpn & 0x7),
        "not_super": 0,
    }


def h_merged_mem_address(
    *,
    host_ppn: int,
    guest_ppn: int,
    level: int,
    n: int,
    vpn_index: int,
) -> int:
    """MEM address after merging an intermediate H response with the guest page."""
    if level == 0:
        if n:
            merged = (host_ppn & ~0xF) | (guest_ppn & 0xF)
        else:
            merged = host_ppn
    elif level == 1:
        merged = (host_ppn & ~0x1FF) | (guest_ppn & 0x1FF)
    elif level == 2:
        merged = (host_ppn & ~0x3FFFF) | (guest_ppn & 0x3FFFF)
    else:
        merged = (host_ppn & ~0x7FFFFFF) | (guest_ppn & 0x7FFFFFF)
    return (((merged & MASK36) << 12) | ((vpn_index & 0x1FF) << 3)) & MASK48


def reuse_entries(entries: list[Any]) -> list[dict[str, int]]:
    """Response entries for the stage-1 reuse group (AF forced clear)."""
    result = []
    for entry in entries:
        data = {
            name: getattr(entry, name)
            for name in (
                "tag", "asid", "vmid", "n", "pbmt",
                "perm_d", "perm_a", "perm_g", "perm_u", "perm_x", "perm_w", "perm_r",
                "level", "v", "ppn", "ppn_low", "pf", "cf",
            )
        }
        data["af"] = 0
        result.append(data)
    return result


def reuse_response(
    *,
    request: Any,
    source: int,
    s2xlate: int,
    pteidx_mask: int,
) -> dict[str, Any]:
    return {
        "source": source & 0x3,
        "s2xlate": s2xlate & 0x3,
        "entries": reuse_entries(request.entries),
        "pteidx": pteidx_mask & 0xFF,
        "not_super": request.not_super & 1,
    }


def stage1_guest_ppn(entry: Any, slot: int) -> int:
    """Rebuild the 44-bit guest page number from a stage-1 slot (P-ACCEPT)."""
    idx = slot & 0x7
    level = entry.level
    ppn = entry.ppn & ((1 << 41) - 1)
    tag = entry.tag
    if level == 0:
        if entry.n:
            return (((ppn >> 1) << 4) | ((tag & 1) << 3) | idx) & MASK44
        return ((ppn << 3) | (entry.ppn_low & 0x7)) & MASK44
    if level == 1:
        return (((ppn >> 6) << 9) | ((tag & 0x3F) << 3) | idx) & MASK44
    if level == 2:
        return (((ppn >> 15) << 18) | ((tag & 0x7FFF) << 3) | idx) & MASK44
    return (((ppn >> 24) << 27) | ((tag & 0xFFFFFF) << 3) | idx) & MASK44


# ---------------------------------------------------------------------------
# observation projections
# ---------------------------------------------------------------------------
def response_projection(response: Any, *, include_h: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "source": response.source,
        "s2xlate": response.s2xlate,
        "entries": response.entries,
        "pteidx": response.pteidx,
        "not_super": response.not_super,
    }
    if include_h:
        data["h_resp"] = dict(response.h_resp)
        data["gpf"] = response.gpf
        data["gaf"] = response.gaf
    return data


def fault_projection(response: Any) -> dict[str, list[int]]:
    return {
        "af": [entry["af"] for entry in response.entries],
        "pf": [entry["pf"] for entry in response.entries],
        "cf": [entry["cf"] for entry in response.entries],
    }


def trace_slice(env: Any, start: int) -> list[dict[str, Any]]:
    return env.trace[start:]


def trace_at(env: Any, start: int, edge: int) -> dict[str, Any]:
    matches = [entry for entry in env.trace[start:] if entry["edge"] == edge]
    if len(matches) != 1:
        raise AssertionError(
            f"expected exactly one trace entry for edge {edge} after index {start}, got {len(matches)}"
        )
    return matches[0]


def accept_trace(env: Any, acceptance: Any, start: int) -> dict[str, Any]:
    return trace_at(env, start, acceptance.accept_edge)


def set_csr_preserving(env: Any, **changes: int) -> None:
    """Change selected CSR pins while preserving all other current CSR values."""
    mapping = {
        "satp_mode": "io_csr_satp_mode",
        "satp_asid": "io_csr_satp_asid",
        "satp_ppn": "io_csr_satp_ppn",
        "vsatp_mode": "io_csr_vsatp_mode",
        "vsatp_asid": "io_csr_vsatp_asid",
        "vsatp_ppn": "io_csr_vsatp_ppn",
        "hgatp_mode": "io_csr_hgatp_mode",
        "hgatp_vmid": "io_csr_hgatp_vmid",
        "bme": "io_csr_mbmc_BME",
        "cmode": "io_csr_mbmc_CMODE",
        "mpbmte": "io_csr_mPBMTE",
        "hpbmte": "io_csr_hPBMTE",
    }
    values = {key: env.control[pin] for key, pin in mapping.items()}
    values.update(changes)
    env.set_csr(**values)


async def fresh_reset(
    env: Any,
    *,
    csr: dict[str, int] | None = None,
    mem_read: Any = None,
) -> None:
    """Reset the DUT and restore deterministic peripheral/control defaults."""
    env.clear_flush()
    env.mem.ready_policy = 1
    env.mem.mask_policy = 0
    env.mem.latency = 1
    env.h.ready_policy = 1
    env.h.latency = 1
    env.h.response_queue.clear()
    from suites.memblock.mmu.testbenches.ptw.transactions import HResponse

    env.h.default_response = HResponse()
    env.bitmap.ready_policy = 1
    env.bitmap.latency = 1
    env.bitmap.cf_queue.clear()
    env.bitmap.default_cf = 0
    env.pmp.set_response(ld=0, mmio=0)
    env.ll.ready_policy = 1
    env.resp.ready_policy = 1
    await env.reset()
    env.clear_flush()
    env.set_csr(
        satp_mode=0,
        satp_asid=0,
        satp_ppn=0,
        vsatp_mode=0,
        vsatp_asid=0,
        vsatp_ppn=0,
        hgatp_mode=0,
        hgatp_vmid=0,
        bme=0,
        cmode=0,
        mpbmte=0,
        hpbmte=0,
    )
    if csr:
        env.set_csr(**csr)
    if mem_read is not None:
        env.mem.set_read_fn(mem_read)
