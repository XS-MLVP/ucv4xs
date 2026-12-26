"""Independent expected responses and comparison helpers for TLBFA_1."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Mapping

from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.transactions import ReadRequest, WriteRequest

PERM_STAGE0 = ("pf", "af", "v", "d", "a", "u", "x", "w", "r")
GPERM_STAGE0 = ("pf", "af", "d", "a", "x", "w", "r")
PERM_STAGE1 = ("pf", "af", "v", "d", "a", "u", "x", "w", "r")
GPERM_STAGE1 = ("pf", "af", "d", "a", "x", "w", "r")

STAGE0_FIELDS = (
    ("hit", "ppn_0", "pbmt_0", "g_pbmt_0")
    + tuple(f"perm_0_{bit}" for bit in PERM_STAGE0)
    + tuple(f"g_perm_0_{bit}" for bit in GPERM_STAGE0)
)
STAGE2_FIELDS = (
    ("ppn_1", "pbmt_1", "g_pbmt_1", "s2xlate_0")
    + tuple(f"perm_1_{bit}" for bit in PERM_STAGE1)
    + tuple(f"g_perm_1_{bit}" for bit in GPERM_STAGE1)
)

RESPONSE_FIELD_WIDTHS: dict[str, int] = {
    "hit": 1,
    "ppn_0": 36,
    "ppn_1": 36,
    "pbmt_0": 2,
    "pbmt_1": 2,
    "g_pbmt_0": 2,
    "g_pbmt_1": 2,
    "s2xlate_0": 2,
    **{f"perm_0_{bit}": 1 for bit in PERM_STAGE0},
    **{f"perm_1_{bit}": 1 for bit in PERM_STAGE1},
    **{f"g_perm_0_{bit}": 1 for bit in GPERM_STAGE0},
    **{f"g_perm_1_{bit}": 1 for bit in GPERM_STAGE1},
}

RESPONSE_FIELD_ORDER = STAGE0_FIELDS + STAGE2_FIELDS

LANE3_STAGE2_ABSENT = tuple(
    name for name in RESPONSE_FIELD_ORDER if name not in STAGE0_FIELDS
)

MODEL_SOURCE = (
    "TLBFA_1/component_spec.md#CK-COLD,#CK-SECTOR,#CK-ID,#CK-PAGE,"
    "#合同与判定范围"
)


def _ordered_keys(mapping: Mapping[str, Any]) -> list[str]:
    known = [name for name in RESPONSE_FIELD_ORDER if name in mapping]
    extra = sorted(name for name in mapping if name not in RESPONSE_FIELD_ORDER)
    return known + extra


def compare_response(
    ut_check,
    matrix_id: str,
    expected: Mapping[str, Any],
    actual: Mapping[str, Any],
    *,
    lane: int | None = None,
) -> tuple[str, ...]:
    """Compare one response through the Toffee scoreboard and report missing keys."""
    missing = sorted(name for name in expected if name not in actual)
    if missing:
        raise KeyError(
            f"lane {lane} bound snapshot is missing expected field(s): {missing}"
        )
    expected_pairs = tuple(
        (name, expected[name]) for name in _ordered_keys(expected)
    )
    actual_pairs = tuple((name, actual[name]) for name in _ordered_keys(expected))
    ut_check(matrix_id, expected=expected_pairs, actual=actual_pairs)
    return tuple(actual.keys())


def uncompared_response_fields(
    expected: Mapping[str, Any], actual: Mapping[str, Any]
) -> tuple[str, ...]:
    return tuple(name for name in actual if name not in expected)


@dataclass(frozen=True)
class LeafEntry:
    """Architectural 4 KiB / large-page entry built from legal write inputs."""

    way_idx: int
    s2xlate: int
    tag: int
    asid: int
    vmid: int
    level: int
    n: int
    ppn: int
    ppn_low: tuple[int, ...]
    valididx: int
    pbmt: int
    g_pbmt: int
    pf: int
    af: int
    v: int
    perm_d: int
    perm_a: int
    perm_g: int
    perm_u: int
    perm_x: int
    perm_w: int
    perm_r: int
    g_pf: int
    g_af: int
    g_perm_d: int
    g_perm_a: int
    g_perm_x: int
    g_perm_w: int
    g_perm_r: int
    from_hw_prefetch: int


def leaf_entry_from_write(write: WriteRequest) -> LeafEntry:
    """Build the independent table entry from a legal mode-0/1 write request."""
    if write.s2xlate not in (0, 1):
        raise ValueError(
            "independent confirmed model covers mode 0/1 writes only; "
            f"got s2xlate={write.s2xlate}"
        )
    return LeafEntry(
        way_idx=write.way_idx,
        s2xlate=write.s2xlate,
        tag=write.s1_tag,
        asid=write.s1_asid,
        vmid=write.s1_vmid,
        level=write.s1_level,
        n=write.s1_n,
        ppn=write.s1_ppn & ((1 << 33) - 1),
        ppn_low=tuple(write.s1_ppn_low),
        valididx=write.s1_valididx,
        pbmt=write.s1_pbmt,
        g_pbmt=write.s2_pbmt,
        pf=write.s1_pf,
        af=write.s1_af,
        v=write.s1_v,
        perm_d=write.s1_perm_d,
        perm_a=write.s1_perm_a,
        perm_g=write.s1_perm_g,
        perm_u=write.s1_perm_u,
        perm_x=write.s1_perm_x,
        perm_w=write.s1_perm_w,
        perm_r=write.s1_perm_r,
        g_pf=write.s2_gpf,
        g_af=write.s2_gaf,
        g_perm_d=write.s2_perm_d,
        g_perm_a=write.s2_perm_a,
        g_perm_x=write.s2_perm_x,
        g_perm_w=write.s2_perm_w,
        g_perm_r=write.s2_perm_r,
        from_hw_prefetch=write.from_hw_prefetch,
    )


def _entry_matches(
    entry: LeafEntry,
    request: ReadRequest,
    csr: Mapping[str, int],
) -> bool:
    if entry.s2xlate != request.s2xlate:
        return False
    if request.s2xlate != 0:
        hgatp = csr.get("hgatp_vmid", 0)
        if hgatp >> 14:
            return False
        if entry.vmid != (hgatp & 0x3FFF):
            return False
    if request.s2xlate != 2:
        asid_src = (
            csr.get("satp_asid", 0)
            if request.s2xlate == 0
            else csr.get("vsatp_asid", 0)
        )
        if not entry.perm_g and entry.asid != asid_src:
            return False
    if entry.level == 0:
        expected_tag = request.vpn >> 3
        if entry.n:
            expected_tag &= ~1
        if entry.tag != expected_tag:
            return False
    elif entry.level == 1:
        if entry.tag != (request.vpn >> 3) & ~0x3F:
            return False
    elif entry.level == 2:
        if entry.tag != (request.vpn >> 3) & ~0x7FFF:
            return False
    elif entry.level == 3:
        if entry.tag != (request.vpn >> 3) & ~0xFFFFFF:
            return False
    subpage = request.vpn & 0x7
    if entry.level == 0 and not entry.n:
        if not ((entry.valididx >> subpage) & 1):
            return False
    return True


def _entry_ppn0(entry: LeafEntry, vpn: int) -> int:
    base = ((entry.ppn & ((1 << 33) - 1)) << 3) & ((1 << 36) - 1)
    if entry.n:
        return (base & ~0xF) | (vpn & 0xF)
    if entry.level == 1:
        return (base & ~0x1FF) | (vpn & 0x1FF)
    if entry.level == 2:
        return (base & ~0x3FFFF) | (vpn & 0x3FFFF)
    if entry.level == 3:
        return (base & ~0x7FFFFFF) | (vpn & 0x7FFFFFF)
    return (base & ~0x7) | entry.ppn_low[vpn & 0x7]


def expected_read_fields(
    entries: list[LeafEntry],
    request: ReadRequest,
    csr: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """Compute expected stage-0 response fields from the independent model."""
    context = csr or {}
    matches = [entry for entry in entries if _entry_matches(entry, request, context)]
    if not matches:
        return {"hit": 0}
    if len(matches) > 1:
        return {"hit": 0}
    entry = matches[0]
    fields: dict[str, Any] = {
        "hit": 1,
        "ppn_0": _entry_ppn0(entry, request.vpn),
        "pbmt_0": entry.pbmt,
        "g_pbmt_0": entry.g_pbmt,
    }
    fields.update(
        {
            "perm_0_pf": entry.pf,
            "perm_0_af": entry.af,
            "perm_0_v": entry.v,
            "perm_0_d": entry.perm_d,
            "perm_0_a": entry.perm_a,
            "perm_0_u": entry.perm_u,
            "perm_0_x": entry.perm_x,
            "perm_0_w": entry.perm_w,
            "perm_0_r": entry.perm_r,
            "g_perm_0_pf": entry.g_pf,
            "g_perm_0_af": entry.g_af,
            "g_perm_0_d": entry.g_perm_d,
            "g_perm_0_a": entry.g_perm_a,
            "g_perm_0_x": entry.g_perm_x,
            "g_perm_0_w": entry.g_perm_w,
            "g_perm_0_r": entry.g_perm_r,
        }
    )
    return fields


def expected_multi_hit(
    entries: list[LeafEntry],
    request: ReadRequest,
    csr: Mapping[str, int] | None = None,
) -> int:
    context = csr or {}
    matched = sum(1 for entry in entries if _entry_matches(entry, request, context))
    return int(matched > 1)


def expected_response_widths(
    lane: int, *, stage2_present: bool
) -> dict[str, int]:
    del lane
    fields = list(STAGE0_FIELDS)
    if stage2_present:
        fields.extend(STAGE2_FIELDS)
    return {name: RESPONSE_FIELD_WIDTHS[name] for name in fields}


MINIMAL_COLD_READ_VPN = 0x0
MINIMAL_SECTOR_READ_VPN = 0x12342
MINIMAL_SECTOR_EXPECTED_PPN = 0x34565
MINIMAL_SECTOR_WRITE = WriteRequest(
    way_idx=7,
    s2xlate=0,
    s1_tag=0x2468,
    s1_asid=3,
    s1_level=0,
    s1_n=0,
    s1_ppn=0x34560 >> 3,
    s1_ppn_low=(1, 2, 5, 4, 6, 7, 0, 3),
    s1_valididx=1 << 2,
    s1_v=1,
    s1_perm_r=1,
    s1_perm_a=1,
    s1_perm_d=1,
    s1_perm_u=1,
    s1_perm_w=1,
    s1_perm_x=0,
    s1_perm_g=0,
    s1_pf=0,
    s1_af=1,
    s1_pbmt=1,
    s2_pbmt=2,
    s2_gpf=1,
    s2_gaf=0,
    s2_perm_d=1,
    s2_perm_a=1,
    s2_perm_x=0,
    s2_perm_w=0,
    s2_perm_r=1,
)


def minimal_legal_cold_read(
    lane: int = 0, vpn: int = MINIMAL_COLD_READ_VPN
) -> ReadRequest:
    return ReadRequest(lane=lane, vpn=vpn)


def minimal_legal_sector_write(way_idx: int = 7) -> WriteRequest:
    if way_idx == MINIMAL_SECTOR_WRITE.way_idx:
        return MINIMAL_SECTOR_WRITE
    return replace(MINIMAL_SECTOR_WRITE, way_idx=way_idx)


def minimal_legal_sector_read(
    lane: int = 0, vpn: int = MINIMAL_SECTOR_READ_VPN
) -> ReadRequest:
    return ReadRequest(lane=lane, vpn=vpn)


def expected_minimal_cold_miss() -> dict[str, Any]:
    return {"hit": 0}


def expected_minimal_sector_hit() -> dict[str, Any]:
    return {
        "hit": 1,
        "ppn_0": MINIMAL_SECTOR_EXPECTED_PPN,
        "pbmt_0": MINIMAL_SECTOR_WRITE.s1_pbmt,
        "g_pbmt_0": MINIMAL_SECTOR_WRITE.s2_pbmt,
        "perm_0_pf": MINIMAL_SECTOR_WRITE.s1_pf,
        "perm_0_af": MINIMAL_SECTOR_WRITE.s1_af,
        "perm_0_v": MINIMAL_SECTOR_WRITE.s1_v,
        "perm_0_d": MINIMAL_SECTOR_WRITE.s1_perm_d,
        "perm_0_a": MINIMAL_SECTOR_WRITE.s1_perm_a,
        "perm_0_u": MINIMAL_SECTOR_WRITE.s1_perm_u,
        "perm_0_x": MINIMAL_SECTOR_WRITE.s1_perm_x,
        "perm_0_w": MINIMAL_SECTOR_WRITE.s1_perm_w,
        "perm_0_r": MINIMAL_SECTOR_WRITE.s1_perm_r,
        "g_perm_0_pf": MINIMAL_SECTOR_WRITE.s2_gpf,
        "g_perm_0_af": MINIMAL_SECTOR_WRITE.s2_gaf,
        "g_perm_0_d": MINIMAL_SECTOR_WRITE.s2_perm_d,
        "g_perm_0_a": MINIMAL_SECTOR_WRITE.s2_perm_a,
        "g_perm_0_x": MINIMAL_SECTOR_WRITE.s2_perm_x,
        "g_perm_0_w": MINIMAL_SECTOR_WRITE.s2_perm_w,
        "g_perm_0_r": MINIMAL_SECTOR_WRITE.s2_perm_r,
    }
