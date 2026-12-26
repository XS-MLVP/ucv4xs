"""Independent scenario formulas and input helpers for DeqModule templates.

All expected values are derived from the candidate requirements in
ut_project/docs/spec/design/DeqModule.md and
ut_project/docs/spec/verification/DeqModule.md (basis=inferred/open). No helper
reads DUT internals or live DUT outputs to form expected values.
"""

from __future__ import annotations

from transactions import TRANSACTION_DEQ_FIELDS, TRANSACTION_RDATA_FIELDS

RDATA_IDLE = {name: 0 for name in TRANSACTION_RDATA_FIELDS}
DEQ_IDLE = {name: 0 for name in TRANSACTION_DEQ_FIELDS}

MASK16 = (1 << 16) - 1
MASK48 = (1 << 48) - 1
MASK50 = (1 << 50) - 1
MASK64 = (1 << 64) - 1
MASK128 = (1 << 128) - 1

DATA_PATTERN = int.from_bytes(bytes((0x10 + i) & 0xFF for i in range(16)), "little")


def rotl(value: int, bits: int, width: int) -> int:
    mask = (1 << width) - 1
    value &= mask
    bits %= width
    if bits == 0:
        return value
    return ((value << bits) | (value >> (width - bits))) & mask


def lane0_payload(vaddr, paddr_high, byte_mask, data, *, wline=0, **_ignored):
    """R-CACHE lane0 aligned store payload (candidate inferred formula)."""
    off = vaddr & 0xF
    out_data = rotl(data, off * 8, 128)
    out_mask = rotl(byte_mask, off, 16)
    unalign = (0xFFFF << off) & 0xFFFF
    addr = (((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFF0)) & MASK48
    return {
        "addr": addr,
        "vaddr": (vaddr & ~0xF) & MASK50,
        "data": out_data,
        "mask": out_mask & unalign,
        "wline": wline,
    }


def lane1_payload(vaddr, paddr_high, byte_mask, data, *, wline=0, **_ignored):
    """R-LANE1 normal lane1 payload: mask is NOT ANDed with unalignMask."""
    off = vaddr & 0xF
    out_data = rotl(data, off * 8, 128)
    out_mask = rotl(byte_mask, off, 16)
    addr = (((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFF0)) & MASK48
    return {
        "addr": addr,
        "vaddr": (vaddr & ~0xF) & MASK50,
        "data": out_data,
        "mask": out_mask,
        "wline": wline,
    }


def split_payload(vaddr, paddr_high, byte_mask, data, *, uq_paddr=None, uq_match=False):
    """R-SPLIT two same-cycle segments; UQ paddr overrides segment-2 addr."""
    off = vaddr & 0xF
    out_data = rotl(data, off * 8, 128)
    out_mask = rotl(byte_mask, off, 16)
    unalign = (0xFFFF << off) & 0xFFFF
    addr0 = (((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFF0)) & MASK48
    vaddr0 = (vaddr & ~0xF) & MASK50
    seg0 = {
        "addr": addr0,
        "vaddr": vaddr0,
        "data": out_data,
        "mask": out_mask & unalign,
        "wline": 0,
    }
    if uq_match:
        addr1 = (uq_paddr or 0) & MASK48
    else:
        addr1 = (addr0 + 0x10) & MASK48
    seg1 = {
        "addr": addr1,
        "vaddr": (vaddr0 + 0x10) & MASK50,
        "data": out_data,
        "mask": out_mask & ((~unalign) & 0xFFFF),
        "wline": 0,
    }
    return seg0, seg1


def sqptr8(first, second, value):
    return ((first & 1) << 7) | ((second & 1) << 6) | (value & 0x3F)


def sqptr_parts(byte):
    byte &= 0xFF
    return (byte >> 7) & 1, (byte >> 6) & 1, byte & 0x3F


def assert_fields(actual, expected, context):
    for key, value in expected.items():
        assert actual[key] == value, (
            f"{context}.{key}: expected={value:#x} observed={actual[key]:#x}"
        )


def assert_no_requests(snap, context):
    assert snap.outputs["sbuffer_req0"]["valid"] == 0, f"{context}: req0 valid"
    assert snap.outputs["sbuffer_req1"]["valid"] == 0, f"{context}: req1 valid"
    assert snap.outputs["uncache_req"]["valid"] == 0, f"{context}: uncache valid"
    assert snap.outputs["dcache"]["req_valid"] == 0, f"{context}: dcache valid"
    assert snap.outputs["writeback"]["valid"] == 0, f"{context}: wb valid"
    assert snap.outputs["exception_info"]["valid"] == 0, f"{context}: exc valid"
    assert snap.outputs["sbuffer_ctrl"]["flush"] == 0, f"{context}: flush"
    assert snap.outputs["mmio_busy"]["mmio_busy"] == 0, f"{context}: busy"


_LANE0_DEFAULTS = {
    "vaddr": 0, "paddr_high": 0, "byte_mask": 0, "data": 0,
    "memory_type": 0, "cbo_type": 0, "is_hyper": 0,
    "data_valid": 1, "addr_valid": 1, "vec_inactive": 0,
    "cross16_byte": 0, "has_exception": 0, "committed": 1, "is_cbo": 0,
}
_LANE1_DEFAULTS = {
    "vaddr": 0, "paddr_high": 0, "byte_mask": 0, "data": 0,
    "memory_type": 0, "cbo_type": 0, "vec_inactive": 0,
    "cross16_byte": 0, "committed": 0, "is_cbo": 0,
}


def rdata_lane0(**overrides):
    names = set(_LANE0_DEFAULTS)
    unknown = sorted(set(overrides) - names)
    if unknown:
        raise KeyError(f"unknown lane0 fields: {unknown}")
    values = dict(_LANE0_DEFAULTS)
    values.update(overrides)
    return {f"rdata0_{key}": value for key, value in values.items()}


def rdata_lane1(**overrides):
    names = set(_LANE1_DEFAULTS)
    unknown = sorted(set(overrides) - names)
    if unknown:
        raise KeyError(f"unknown lane1 fields: {unknown}")
    values = dict(_LANE1_DEFAULTS)
    values.update(overrides)
    return {f"rdata1_{key}": value for key, value in values.items()}


def uncache_payload(vaddr, paddr_high, byte_mask, data, memory_type, *,
                    rob_flag=0, rob_value=0, rob_former=0, id_value=0):
    """R-UNCACHE state1 request payload (candidate inferred formula)."""
    off = vaddr & 0xF
    out_data = rotl(data, off * 8, 128)
    out_mask = rotl(byte_mask, off, 16)
    if (vaddr >> 3) & 1:
        req_data = (out_data >> 64) & MASK64
        req_mask = (out_mask >> 8) & 0xFF
    else:
        req_data = out_data & MASK64
        req_mask = out_mask & 0xFF
    addr = (((paddr_high & 0xFFFFFFFFF) << 12) | (vaddr & 0xFFF)) & MASK48
    nc = int(bool(memory_type & 1) and not bool(memory_type & 2))
    return {
        "rob_idx_flag": rob_flag & 1,
        "rob_idx_value": rob_value & 0xFF,
        "rob_idx_is_former": rob_former & 1,
        "addr": addr,
        "vaddr": vaddr & MASK50,
        "data": req_data,
        "mask": req_mask,
        "id": id_value & 0x3F,
        "nc": nc,
        "mem_back_type_mm": int(not bool(memory_type & 4)),
    }
