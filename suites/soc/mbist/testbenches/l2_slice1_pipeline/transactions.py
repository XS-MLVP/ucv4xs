"""Typed, known-value transactions at the L2Slice_1 cut point.

Addresses are unsigned pin codes. The transaction types describe the physical
domain; permissible production commands and downstream acceptance remain open.
Unknown constructor keywords are rejected by the generated dataclass constructors.
A zero default is only the local idle level, never evidence that an omitted
production field was observed or accepted.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from enum import StrEnum
from types import MappingProxyType


def _unsigned(name, value, width):
    if type(value) is not int or not 0 <= value < 1 << width:
        raise ValueError(f"{name}: expected an unsigned {width}-bit integer, got {value!r}")


def _require_type(name, value, cls):
    if type(value) is not cls:
        raise TypeError(f"{name}: expected {cls.__name__}, got {type(value).__name__}")


_COMMAND_WIDTHS = (6, 1, 1, 1, 8, 13, 148, 1, 13)
_FORWARD_WIDTHS = (
    (6, 1, 1, 1, 8, 10, 148, 1, 10),
    (6, 1, 1, 1, 1, 13, 137, 1, 13),
)


def _validate_fields(prefix, record, widths):
    for field, width in zip(fields(record), widths, strict=True):
        _unsigned(f"{prefix}.{field.name}", getattr(record, field.name), width)


class Phase(StrEnum):
    RISING = "rising"
    BETWEEN_EDGES = "between_edges"
    RESET_ASSERT = "reset_assert"
    RESET_RELEASE = "reset_release"


@dataclass(frozen=True)
class Command:
    """Complete upstream MBIST command, including both addresses.

    The declared zero defaults form an idle command.
    """

    array: int = 0
    all: int = 0
    req: int = 0
    writeen: int = 0
    be: int = 0
    addr: int = 0
    indata: int = 0
    readen: int = 0
    addr_rd: int = 0

    def __post_init__(self):
        _validate_fields("command", self, _COMMAND_WIDTHS)


@dataclass(frozen=True)
class Feedback:
    """Known feedback levels from one lane, defaulting to deasserted ACK and zero data."""

    ack: int = 0
    data: int = 0

    def __post_init__(self):
        _unsigned("ack", self.ack, 1)
        _unsigned("data", self.data, 148)


@dataclass(frozen=True)
class Inputs:
    """Complete cut-point levels. No-argument construction explicitly selects idle."""

    command: Command = Command()
    lane0: Feedback = Feedback()
    lane1: Feedback = Feedback()
    reset: int = 0

    def __post_init__(self):
        _require_type("command", self.command, Command)
        _require_type("lane0", self.lane0, Feedback)
        _require_type("lane1", self.lane1, Feedback)
        _unsigned("reset", self.reset, 1)
        _unsigned("lane 1 data", self.lane1.data, 137)


@dataclass(frozen=True)
class Forward:
    """The expected or observed forward fields for one lane."""

    array: int = 0
    all: int = 0
    req: int = 0
    writeen: int = 0
    be: int = 0
    addr: int = 0
    indata: int = 0
    readen: int = 0
    addr_rd: int = 0


@dataclass(frozen=True)
class ExpectedWindow:
    """Independent output expectation supplied before stepping the DUT.

    readback=None leaves the startup word unspecified. A scenario supplies a
    concrete value once its input-side history has established the readback.
    """

    lane0: Forward
    lane1: Forward
    ack: int
    readback: int | None = None
    checkpoints: frozenset[str] = frozenset()

    def __post_init__(self):
        for index, lane in enumerate((self.lane0, self.lane1)):
            name = f"lane{index}"
            _require_type(name, lane, Forward)
            _validate_fields(name, lane, _FORWARD_WIDTHS[index])
        _unsigned("ack", self.ack, 1)
        if self.readback is not None:
            _unsigned("readback", self.readback, 148)
        if isinstance(self.checkpoints, (str, bytes, Mapping)) or not isinstance(
            self.checkpoints, Iterable
        ):
            raise TypeError("checkpoints: expected an iterable of checkpoint names")
        checkpoints = tuple(self.checkpoints)
        if any(type(name) is not str or not name for name in checkpoints):
            raise TypeError("checkpoints: expected nonempty string names")
        object.__setattr__(self, "checkpoints", frozenset(checkpoints))


@dataclass(frozen=True)
class WindowResult:
    """A compared local response window and its input-history position.

    ``phase`` says where the DUT was sampled, not whether a downstream target
    accepted, committed, or consumed a transaction.  The leaf exposes neither a
    ready signal nor response identity: a rising window records one local
    sampling event, a between-edge window records a response-level change, and
    ``PipelineAgent.finish`` closes only the local comparison obligation.
    """

    serial: int
    phase: Phase
    rises: int
    lane0: Forward
    lane1: Forward
    ack: int
    readback: int | None


@dataclass(frozen=True)
class DriveRecord:
    before: Mapping[str, int]
    after: Mapping[str, int]

    def __post_init__(self):
        object.__setattr__(self, "before", MappingProxyType(dict(self.before)))
        object.__setattr__(self, "after", MappingProxyType(dict(self.after)))
