"""Transaction and observation records for VecExcpDataMergeModule."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class ExceptionTxn:
    vstart: int = 0
    vsew: int = 0
    veew: int = 0
    vlmul: int = 0
    nf: int = 0
    is_stride: bool = False
    is_indexed: bool = False
    is_whole: bool = False
    is_vlm: bool = False

    def validate(self) -> None:
        if not 0 <= self.vstart <= 127:
            raise ValueError(f"vstart out of range: {self.vstart}")
        for name, value in (("vsew", self.vsew), ("veew", self.veew)):
            if not 0 <= value <= 3:
                raise ValueError(f"{name} must be e8/e16/e32/e64: {value}")
        if self.vlmul == 4 or not 0 <= self.vlmul <= 7:
            raise ValueError(f"reserved vlmul encoding: {self.vlmul}")
        if not 0 <= self.nf <= 7:
            raise ValueError(f"nf out of range: {self.nf}")
        if self.is_vlm and self.nf != 0:
            raise ValueError("mask load scenario requires nf=0")

    @classmethod
    def from_mapping(cls, payload):
        """Build from a complete field mapping, rejecting missing/unknown keys."""
        allowed = {
            "vstart",
            "vsew",
            "veew",
            "vlmul",
            "nf",
            "is_stride",
            "is_indexed",
            "is_whole",
            "is_vlm",
        }
        missing = allowed - set(payload)
        unknown = set(payload) - allowed
        if missing:
            raise ValueError(f"missing transaction fields: {sorted(missing)}")
        if unknown:
            raise ValueError(f"unknown transaction fields: {sorted(unknown)}")
        txn = cls(**payload)
        txn.validate()
        return txn


@dataclass(frozen=True)
class RegMapEntry:
    lreg: int
    old_preg: int
    new_preg: int


def validate_regmaps(regmaps) -> None:
    if len(regmaps) != 8:
        raise ValueError(f"regmaps must contain 8 entries, got {len(regmaps)}")
    for idx, entry in enumerate(regmaps):
        if not isinstance(entry, RegMapEntry):
            raise TypeError(f"regmap[{idx}] must be RegMapEntry")
        if not 0 <= entry.lreg <= 63:
            raise ValueError(f"regmap[{idx}].lreg out of range: {entry.lreg}")
        if not 0 <= entry.old_preg <= 127:
            raise ValueError(f"regmap[{idx}].old_preg out of range: {entry.old_preg}")
        if not 0 <= entry.new_preg <= 127:
            raise ValueError(f"regmap[{idx}].new_preg out of range: {entry.new_preg}")


@dataclass(frozen=True)
class ReadChannel:
    lane: int
    source: str
    valid: bool
    addr: Optional[int] = None
    is_v0: Optional[bool] = None


@dataclass(frozen=True)
class WriteChannel:
    lane: int
    valid: bool
    addr: Optional[int] = None
    data: Optional[int] = None
    is_v0: Optional[bool] = None
    kind: str = "unknown"


@dataclass
class ExpectedTransaction:
    read_batches: list[tuple[ReadChannel, ...]] = field(default_factory=list)
    write_batches: list[tuple[WriteChannel, ...]] = field(default_factory=list)
    use_new_until: int = 0
    need_merge_until: int = 0
    handle_until: int = 0
    e8_offset: int = 0
    deew_shift: int = 0
    max_vd_idx: int = 0
    dvemul: int = 0
    ivemul: int = 0
    non_seg_indexed: bool = False


@dataclass
class ObservedTransaction:
    read_batches: list[tuple[ReadChannel, ...]] = field(default_factory=list)
    write_batches: list[tuple[WriteChannel, ...]] = field(default_factory=list)
    busy_trace: list[int] = field(default_factory=list)
    offered: bool = False
    accepted: bool = False
    idle_before_quiet: bool = True
    idle_after_quiet: bool = True
    saw_busy: bool = False
    completed: bool = False
    cycles: int = 0


@dataclass
class TransactionResult:
    expected: ExpectedTransaction
    observed: ObservedTransaction


def make_regmaps(
    *,
    start_lreg: int = 1,
    old_base: int = 8,
    new_base: int = 40,
) -> list[RegMapEntry]:
    """Create eight distinct logical/old/new register mappings."""
    if start_lreg < 0 or start_lreg + 7 > 63:
        raise ValueError(f"lreg range out of bounds: {start_lreg}")
    if old_base < 0 or old_base + 7 > 127 or new_base < 0 or new_base + 7 > 127:
        raise ValueError("physical register range out of bounds")
    return [
        RegMapEntry(
            lreg=start_lreg + idx,
            old_preg=old_base + idx,
            new_preg=new_base + idx,
        )
        for idx in range(8)
    ]


def _register_pattern(addr: int) -> int:
    value = 0
    for byte_idx in range(16):
        byte = (addr * 17 + byte_idx * 31 + 3) & 0xFF
        value |= byte << (byte_idx * 8)
    return value


def make_vprf() -> dict[int, int]:
    """Create deterministic distinct 128-bit contents for all physical slots."""
    return {addr: _register_pattern(addr) for addr in range(128)}
