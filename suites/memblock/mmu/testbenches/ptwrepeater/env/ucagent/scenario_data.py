"""Deterministic legal transaction builders for scenario tests."""

from __future__ import annotations

from suites.memblock.mmu.testbenches.ptwrepeater.transactions import Request, Response


def make_request(vpn: int, s2xlate: int = 0) -> Request:
    return Request(vpn=vpn, s2xlate=s2xlate)


def make_response(
    tag: int = 0,
    *,
    faults: dict[str, int] | None = None,
    overrides: dict[str, int] | None = None,
) -> Response:
    """Build a complete 268-bit response with tag-dependent field values."""
    tag = int(tag)
    base = {
        "s2xlate": tag & 0x3,
        "s1_entry_tag": (0x15A5A5A5A + tag) & ((1 << 35) - 1),
        "s1_entry_asid": (0x1000 + tag) & 0xFFFF,
        "s1_entry_vmid": (0x123 + tag) & 0x3FFF,
        "s1_entry_n": tag & 1,
        "s1_entry_pbmt": (tag >> 1) & 0x3,
        "s1_entry_perm_d": (tag >> 2) & 1,
        "s1_entry_perm_a": (tag >> 3) & 1,
        "s1_entry_perm_g": (tag >> 4) & 1,
        "s1_entry_perm_u": (tag >> 5) & 1,
        "s1_entry_perm_x": (tag >> 6) & 1,
        "s1_entry_perm_w": (tag >> 7) & 1,
        "s1_entry_perm_r": (tag >> 8) & 1,
        "s1_entry_level": (tag >> 1) & 0x3,
        "s1_entry_v": (tag >> 2) & 1,
        "s1_entry_ppn": (0x1ABCDEF0123 + tag) & ((1 << 41) - 1),
        "s1_addr_low": tag & 0x7,
        "s1_ppn_low_0": (tag + 0) & 0x7,
        "s1_ppn_low_1": (tag + 1) & 0x7,
        "s1_ppn_low_2": (tag + 2) & 0x7,
        "s1_ppn_low_3": (tag + 3) & 0x7,
        "s1_ppn_low_4": (tag + 4) & 0x7,
        "s1_ppn_low_5": (tag + 5) & 0x7,
        "s1_ppn_low_6": (tag + 6) & 0x7,
        "s1_ppn_low_7": (tag + 7) & 0x7,
        "s1_valididx_0": tag & 1,
        "s1_valididx_1": (tag >> 1) & 1,
        "s1_valididx_2": (tag >> 2) & 1,
        "s1_valididx_3": (tag >> 3) & 1,
        "s1_valididx_4": (tag >> 4) & 1,
        "s1_valididx_5": (tag >> 5) & 1,
        "s1_valididx_6": (tag >> 6) & 1,
        "s1_valididx_7": (tag >> 7) & 1,
        "s1_pteidx_0": (tag >> 7) & 1,
        "s1_pteidx_1": (tag >> 6) & 1,
        "s1_pteidx_2": (tag >> 5) & 1,
        "s1_pteidx_3": (tag >> 4) & 1,
        "s1_pteidx_4": (tag >> 3) & 1,
        "s1_pteidx_5": (tag >> 2) & 1,
        "s1_pteidx_6": (tag >> 1) & 1,
        "s1_pteidx_7": tag & 1,
        "s1_pf": 0,
        "s1_af": 0,
        "s2_entry_tag": (0x2AB2AB2AB2 + tag) & ((1 << 38) - 1),
        "s2_entry_vmid": (0x2ABC + tag) & 0x3FFF,
        "s2_entry_n": tag & 1,
        "s2_entry_pbmt": (tag >> 1) & 0x3,
        "s2_entry_ppn": (0x3CDEF01234 + tag) & ((1 << 38) - 1),
        "s2_entry_perm_d": (tag >> 2) & 1,
        "s2_entry_perm_a": (tag >> 3) & 1,
        "s2_entry_perm_x": (tag >> 4) & 1,
        "s2_entry_perm_w": (tag >> 5) & 1,
        "s2_entry_perm_r": (tag >> 6) & 1,
        "s2_entry_level": (tag >> 1) & 0x3,
        "s2_gpf": 0,
        "s2_gaf": 0,
    }
    if faults:
        base.update(faults)
    if overrides:
        base.update(overrides)
    return Response.from_overrides(**base)
