"""Frozen transaction inputs and field expectations for LCredit2Decoupled."""

from dataclasses import dataclass
from typing import Self


FIELD_WIDTHS = (
    ("qos", 4),
    ("srcID", 11),
    ("txnID", 12),
    ("fwdNID", 11),
    ("fwdTxnID", 12),
    ("opcode", 5),
    ("addr", 45),
    ("ns", 1),
    ("doNotGoToSD", 1),
    ("retToSrc", 1),
    ("traceTag", 1),
    ("mpam_perfMonGroup", 1),
    ("mpam_partID", 9),
    ("mpam_mpamNS", 1),
)
OUTPUT_FIELDS = tuple(name for name, _width in FIELD_WIDTHS)
FLIT_WIDTH = sum(width for _name, width in FIELD_WIDTHS)
OPCODE_INDEX = OUTPUT_FIELDS.index("opcode")

if FLIT_WIDTH != 115:
    raise RuntimeError(f"field table must describe a 115-bit flit, got {FLIT_WIDTH}")


def validate_uint(value: int, width: int, label: str) -> None:
    """Reject booleans and values that do not fit the physical unsigned width."""
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{label} requires an unsigned {width}-bit integer, got {value!r}")


@dataclass(frozen=True)
class Flit:
    """One leaf-port stimulus and its separately supplied field expectation.

    The vector is in OUTPUT_FIELDS order. Construct it from a frozen field
    control or another stated oracle. The driver uses only the raw input word.
    """

    word: int
    fields: tuple[int, ...]

    def __post_init__(self) -> None:
        validate_uint(self.word, FLIT_WIDTH, "flit")
        if type(self.fields) is not tuple or len(self.fields) != len(FIELD_WIDTHS):
            raise ValueError("expected flit requires all fourteen fields in an immutable tuple")
        for (name, width), value in zip(FIELD_WIDTHS, self.fields, strict=True):
            validate_uint(value, width, name)

    @classmethod
    def from_fields(cls, word: int, /, **fields: int) -> Self:
        """Freeze a complete named expectation alongside the caller's raw word."""
        unknown = sorted(fields.keys() - set(OUTPUT_FIELDS))
        missing = [name for name in OUTPUT_FIELDS if name not in fields]
        if unknown or missing:
            raise ValueError(f"invalid expected flit fields: unknown={unknown}, missing={missing}")
        return cls(word, tuple(fields[name] for name in OUTPUT_FIELDS))

    @property
    def opcode(self) -> int:
        return self.fields[OPCODE_INDEX]
