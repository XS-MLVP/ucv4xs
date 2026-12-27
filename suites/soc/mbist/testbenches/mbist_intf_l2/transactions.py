"""Logical two-state levels and identity for a leaf combinational window."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from types import MappingProxyType


# Logical field widths from the registered verification spec, P-SELECT through P-RETURN.
FIELD_WIDTHS = MappingProxyType({
    "array": 7,
    "all": 1,
    "req": 1,
    "writeen": 1,
    "be": 64,
    "addr": 13,
    "indata": 256,
    "readen": 1,
    "addr_rd": 13,
    "ack": 1,
    "outdata": 256,
})


@dataclass(frozen=True, slots=True)
class MbistLevels:
    """All 11 persistent input levels from both sides of the leaf."""

    array: int
    all: int
    req: int
    writeen: int
    be: int
    addr: int
    indata: int
    readen: int
    addr_rd: int
    ack: int
    outdata: int

    def __post_init__(self):
        for field, width in FIELD_WIDTHS.items():
            value = getattr(self, field)
            if type(value) is not int or not 0 <= value < (1 << width):
                raise ValueError(f"{field} must be an unsigned {width}-bit value, got {value!r}")

    def as_fields(self):
        return asdict(self)


@dataclass(frozen=True, slots=True)
class PlannedWindow:
    window_id: int
    levels: MbistLevels


@dataclass(frozen=True, slots=True)
class StableSnapshot:
    """Inputs and outputs captured together immediately after one settle."""

    window_id: int
    inputs: Mapping[str, int]
    outputs: Mapping[str, int]

    def __post_init__(self):
        object.__setattr__(self, "inputs", MappingProxyType(dict(self.inputs)))
        object.__setattr__(self, "outputs", MappingProxyType(dict(self.outputs)))
