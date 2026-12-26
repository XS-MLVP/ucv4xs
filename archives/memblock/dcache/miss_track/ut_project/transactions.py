"""Transaction and snapshot types for the MissTrack Toffee UT environment.

These types describe only the real exported MissTrack port contract
(ut_project/dut/MissTrack/__init__.py).  They validate widths and required
fields at construction time so a malformed or truncated value cannot silently
become zero padding.
"""

from __future__ import annotations

from dataclasses import dataclass, replace as _dataclass_replace
from typing import Any, Iterable

VADDR_BITS = 50
IDX_BITS = 8
WAY_BITS = 4
VLINE_BITS = 44
LANES = 3
ENTRIES = 16
WAYS = 4


def _require_u(name: str, value: Any, bits: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if value < 0 or value >= (1 << bits):
        raise ValueError(f"{name}={value} does not fit in {bits} bits")
    return value


def _require_bit(name: str, value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if not isinstance(value, int) or value not in (0, 1):
        raise ValueError(f"{name} must be 0 or 1, got {value!r}")
    return value


def _triple(name: str, value: Any, checker) -> tuple[Any, Any, Any]:
    if isinstance(value, (tuple, list)):
        if len(value) != LANES:
            raise ValueError(f"{name} must have {LANES} lane entries, got {len(value)}")
        items = value
    else:
        items = (value, value, value)
    return tuple(checker(f"{name}[{lane}]", item) for lane, item in enumerate(items))


def _triple_bits(name: str, value: Any, bits: int) -> tuple[int, int, int]:
    return _triple(name, value, lambda n, v: _require_u(n, v, bits))


def _triple_valid(name: str, value: Any) -> tuple[int, int, int]:
    return _triple(name, value, _require_bit)


def source_vline(vaddr: int) -> int:
    """vaddr[49:6]: full virtual line key (64-byte block)."""
    _require_u("vaddr", vaddr, VADDR_BITS)
    return (vaddr >> 6) & ((1 << VLINE_BITS) - 1)


def dcache_idx(vaddr: int) -> int:
    """Independent index encoding: {XOR(vaddr[47:12] 2-bit pairs), vaddr[11:6]}."""
    _require_u("vaddr", vaddr, VADDR_BITS)
    folded = 0
    for bit in range(12, 48, 2):
        folded ^= (vaddr >> bit) & 0x3
    return ((folded & 0x3) << 6) | ((vaddr >> 6) & 0x3F)


def require_onehot_way(name: str, value: Any) -> int:
    """Validate a legal one-hot 4-bit way value (MT-REQ-006/007)."""
    way = _require_u(name, value, WAY_BITS)
    if way == 0 or (way & (way - 1)) != 0:
        raise ValueError(f"{name}={way:#x} is not a one-hot 4-bit way")
    return way


def require_lane(lane: Any) -> int:
    """Validate a load lane index in 0..2."""
    if isinstance(lane, bool) or not isinstance(lane, int):
        raise TypeError(f"lane must be an integer, got {type(lane).__name__}")
    if lane not in (0, 1, 2):
        raise ValueError(f"load lane must be 0..2, got {lane}")
    return lane


def way_index(onehot_way: int) -> int:
    """OHToUInt for a legal one-hot 4-bit way value."""
    return require_onehot_way("way", onehot_way).bit_length() - 1


def popcount(value: int) -> int:
    return int(value).bit_count()


@dataclass(frozen=True)
class CycleInput:
    """All top-level non-clock inputs sampled at one rising clock edge.

    reset is the asynchronous active-high reset pin; all other fields are the
    DUT input ports.  way fields accept all 4-bit values because non-one-hot
    boundary probes are part of the verification plan, while valid bits and
    address field widths are strictly validated.
    """

    reset: int = 0
    clear: int = 0
    s0_valid: tuple[int, int, int] = (0, 0, 0)
    s0_vaddr: tuple[int, int, int] = (0, 0, 0)
    s2_valid: tuple[int, int, int] = (0, 0, 0)
    s2_vaddr: tuple[int, int, int] = (0, 0, 0)
    s2_way: tuple[int, int, int] = (0, 0, 0)
    install_valid: int = 0
    install_vaddr: int = 0
    install_way: int = 0
    invalidate_valid: int = 0
    invalidate_idx: int = 0
    invalidate_way: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "reset", _require_bit("reset", self.reset))
        object.__setattr__(self, "clear", _require_bit("clear", self.clear))
        object.__setattr__(self, "s0_valid", _triple_valid("s0_valid", self.s0_valid))
        object.__setattr__(self, "s0_vaddr", _triple_bits("s0_vaddr", self.s0_vaddr, VADDR_BITS))
        object.__setattr__(self, "s2_valid", _triple_valid("s2_valid", self.s2_valid))
        object.__setattr__(self, "s2_vaddr", _triple_bits("s2_vaddr", self.s2_vaddr, VADDR_BITS))
        object.__setattr__(self, "s2_way", _triple_bits("s2_way", self.s2_way, WAY_BITS))
        object.__setattr__(self, "install_valid", _require_bit("install_valid", self.install_valid))
        object.__setattr__(self, "install_vaddr", _require_u("install_vaddr", self.install_vaddr, VADDR_BITS))
        object.__setattr__(self, "install_way", _require_u("install_way", self.install_way, WAY_BITS))
        object.__setattr__(self, "invalidate_valid", _require_bit("invalidate_valid", self.invalidate_valid))
        object.__setattr__(self, "invalidate_idx", _require_u("invalidate_idx", self.invalidate_idx, IDX_BITS))
        object.__setattr__(self, "invalidate_way", _require_u("invalidate_way", self.invalidate_way, WAY_BITS))

    def replace(self, **changes: Any) -> "CycleInput":
        return _dataclass_replace(self, **changes)

    def is_idle(self) -> bool:
        return self == CycleInput()

    def install_present(self) -> bool:
        return bool(self.install_valid)

    def s0_lanes(self) -> tuple[int, ...]:
        return tuple(lane for lane in range(LANES) if self.s0_valid[lane])

    def s2_lanes(self) -> tuple[int, ...]:
        return tuple(lane for lane in range(LANES) if self.s2_valid[lane])

    def summary(self) -> str:
        return (
            f"reset={self.reset} clear={self.clear} "
            f"s0_valid={self.s0_valid} s0_vaddr={tuple(hex(v) for v in self.s0_vaddr)} "
            f"s2_valid={self.s2_valid} s2_vaddr={tuple(hex(v) for v in self.s2_vaddr)} "
            f"s2_way={tuple(hex(v) for v in self.s2_way)} "
            f"install=({self.install_valid},{hex(self.install_vaddr)},{self.install_way:#x}) "
            f"invalidate=({self.invalidate_valid},{self.invalidate_idx:#x},{self.invalidate_way:#x})"
        )


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable snapshot captured synchronously at one rising edge."""

    inputs: CycleInput
    spec: tuple[int, int, int]
    tick: int | None = None
    phase: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "spec", tuple(_require_bit(f"spec[{i}]", v) for i, v in enumerate(self.spec)))
        if len(self.spec) != LANES:
            raise ValueError("spec must have one bit per load lane")

    def summary(self) -> str:
        return f"tick={self.tick} spec={self.spec} inputs=({self.inputs.summary()})"


# ---------------------------------------------------------------------------
# Strict legal-domain transaction requests (stage 9 API boundary)
# ---------------------------------------------------------------------------
#
# CycleInput is the full per-edge snapshot shared by driver, monitor and
# checker; its defaults describe an idle cycle.  The request classes below are
# the legal-domain entry points used by tests: every field is required
# (omitting it is a TypeError), unknown keyword fields are rejected by the
# dataclass constructor, widths and lane ranges are validated, and install /
# s2-training ways must be one-hot as required by MT-REQ-006/007.  Non-one-hot
# ways remain reachable only through an explicitly out-of-domain raw CycleInput
# boundary probe, never through these normal transactions.


@dataclass(frozen=True)
class InstallTxn:
    """One legal install event: 50-bit vaddr and one-hot 4-bit way."""

    vaddr: int
    way: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "vaddr", _require_u("vaddr", self.vaddr, VADDR_BITS))
        object.__setattr__(self, "way", require_onehot_way("way", self.way))

    def to_cycle_input(self) -> "CycleInput":
        return CycleInput(
            install_valid=1, install_vaddr=self.vaddr, install_way=self.way
        )


@dataclass(frozen=True)
class S2TrainTxn:
    """One legal s2 accurate-hit training event on load lane 0..2."""

    lane: int
    vaddr: int
    way: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "lane", require_lane(self.lane))
        object.__setattr__(self, "vaddr", _require_u("vaddr", self.vaddr, VADDR_BITS))
        object.__setattr__(self, "way", require_onehot_way("way", self.way))

    def to_cycle_input(self) -> "CycleInput":
        s2_valid = [0, 0, 0]
        s2_vaddr = [0, 0, 0]
        s2_way = [0, 0, 0]
        s2_valid[self.lane] = 1
        s2_vaddr[self.lane] = self.vaddr
        s2_way[self.lane] = self.way
        return CycleInput(
            s2_valid=tuple(s2_valid),
            s2_vaddr=tuple(s2_vaddr),
            s2_way=tuple(s2_way),
        )


@dataclass(frozen=True)
class QueryTxn:
    """One legal s0 speculative query on load lane 0..2."""

    lane: int
    vaddr: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "lane", require_lane(self.lane))
        object.__setattr__(self, "vaddr", _require_u("vaddr", self.vaddr, VADDR_BITS))

    def to_cycle_input(self) -> "CycleInput":
        s0_valid = [0, 0, 0]
        s0_vaddr = [0, 0, 0]
        s0_valid[self.lane] = 1
        s0_vaddr[self.lane] = self.vaddr
        return CycleInput(s0_valid=tuple(s0_valid), s0_vaddr=tuple(s0_vaddr))


@dataclass(frozen=True)
class InvalidateTxn:
    """One legal invalidate request: 8-bit idx and 4-bit way mask."""

    idx: int
    way: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "idx", _require_u("idx", self.idx, IDX_BITS))
        object.__setattr__(self, "way", _require_u("way", self.way, WAY_BITS))

    def to_cycle_input(self) -> "CycleInput":
        return CycleInput(
            invalidate_valid=1,
            invalidate_idx=self.idx,
            invalidate_way=self.way,
        )


@dataclass(frozen=True)
class ClearTxn:
    """One legal global clear level asserted on the sampling edge."""

    def to_cycle_input(self) -> "CycleInput":
        return CycleInput(clear=1)


Transaction = InstallTxn | S2TrainTxn | QueryTxn | InvalidateTxn | ClearTxn
LEGAL_TRANSACTIONS = (InstallTxn, S2TrainTxn, QueryTxn, InvalidateTxn, ClearTxn)


def transaction_to_cycle_input(transaction: Any) -> CycleInput:
    """Convert a strict legal transaction to its per-edge CycleInput."""
    if not isinstance(transaction, LEGAL_TRANSACTIONS):
        raise TypeError(
            "expected one of "
            + ", ".join(cls.__name__ for cls in LEGAL_TRANSACTIONS)
            + f"; got {type(transaction).__name__}"
        )
    return transaction.to_cycle_input()
