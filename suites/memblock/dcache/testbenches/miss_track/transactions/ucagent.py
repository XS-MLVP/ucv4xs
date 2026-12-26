"""Transaction types for MissTrack port-level verification."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Tuple

VADDR_BITS = 50
IDX_BITS = 8
WAY_BITS = 4


def _check_uint(name: str, value: int, width: int) -> None:
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value!r} is not an unsigned {width}-bit integer")


def _check_bool(name: str, value: bool) -> None:
    if type(value) is not bool:
        raise ValueError(f"{name}={value!r} must be a bool")


@dataclass(frozen=True)
class Install:
    """io_install_* event (vaddr is the virtual 50-bit address, way 4-bit mask)."""

    valid: bool = False
    vaddr: int = 0
    way: int = 0

    def __post_init__(self) -> None:
        _check_bool("install.valid", self.valid)
        _check_uint("install.vaddr", self.vaddr, VADDR_BITS)
        _check_uint("install.way", self.way, WAY_BITS)


@dataclass(frozen=True)
class S2Train:
    """One lane's s2_valid/vaddr/way training event."""

    valid: bool = False
    vaddr: int = 0
    way: int = 0

    def __post_init__(self) -> None:
        _check_bool("s2.valid", self.valid)
        _check_uint("s2.vaddr", self.vaddr, VADDR_BITS)
        _check_uint("s2.way", self.way, WAY_BITS)


@dataclass(frozen=True)
class LaneInput:
    """S0 query and S2 training fields for one load lane in one cycle."""

    s0_valid: bool = False
    s0_vaddr: int = 0
    s2_valid: bool = False
    s2_vaddr: int = 0
    s2_way: int = 0

    def __post_init__(self) -> None:
        _check_bool("s0_valid", self.s0_valid)
        _check_uint("s0_vaddr", self.s0_vaddr, VADDR_BITS)
        _check_bool("s2_valid", self.s2_valid)
        _check_uint("s2_vaddr", self.s2_vaddr, VADDR_BITS)
        _check_uint("s2_way", self.s2_way, WAY_BITS)


@dataclass(frozen=True)
class Invalidate:
    """io_invalidate_* event: idx is 8-bit table index, way a 4-bit mask."""

    valid: bool = False
    idx: int = 0
    way: int = 0

    def __post_init__(self) -> None:
        _check_bool("invalidate.valid", self.valid)
        _check_uint("invalidate.idx", self.idx, IDX_BITS)
        _check_uint("invalidate.way", self.way, WAY_BITS)


def _default_lanes() -> Tuple[LaneInput, LaneInput, LaneInput]:
    return (LaneInput(), LaneInput(), LaneInput())


@dataclass(frozen=True)
class CycleRequest:
    """One legal clock-cycle stimulus for MissTrack."""

    lanes: Tuple[LaneInput, LaneInput, LaneInput] = field(default_factory=_default_lanes)
    install: Install = field(default_factory=Install)
    invalidate: Invalidate = field(default_factory=Invalidate)
    clear: bool = False

    def __post_init__(self) -> None:
        if len(self.lanes) != 3:
            raise ValueError(f"lanes must have exactly 3 entries, got {len(self.lanes)}")
        _check_bool("clear", self.clear)


@dataclass(frozen=True)
class LaneOutput:
    """Immutable sample of one lane's single-bit io_spec output."""

    lane: int
    io_spec: int


@dataclass(frozen=True)
class CycleOutput:
    """Immutable sample of all three public outputs after a cycle."""

    lanes: Tuple[LaneOutput, LaneOutput, LaneOutput]
    cycle: int

    def as_tuple(self) -> Tuple[int, int, int]:
        return tuple(item.io_spec for item in self.lanes)
