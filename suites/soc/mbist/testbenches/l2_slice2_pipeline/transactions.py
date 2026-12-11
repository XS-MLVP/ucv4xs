"""Typed known-value MBIST levels and observation windows for L2Slice_2."""

from dataclasses import dataclass
from typing import Literal

Phase = Literal["PRE", "POST", "MID", "ASSERT", "RELEASE"]


def _validate_fields(record, widths: tuple[int, ...]) -> None:
    for (name, value), width in zip(vars(record).items(), widths, strict=True):
        if type(value) is not int or not 0 <= value < 1 << width:
            raise ValueError(f"{name}={value!r} does not fit {width} bits")


@dataclass(frozen=True)
class ParentCommand:
    """A complete leaf port-level command. Addresses are raw encodings."""

    array: int
    all: int
    req: int
    writeen: int
    be: int
    addr: int
    indata: int
    readen: int
    addr_rd: int

    def __post_init__(self):
        _validate_fields(self, (7, 1, 1, 1, 8, 13, 148, 1, 13))


@dataclass(frozen=True)
class ChildResponse:
    """Child ACK level and presented word. ACK carries no observed identity."""

    ack: int
    outdata: int

    def __post_init__(self):
        _validate_fields(self, (1, 148))


@dataclass(frozen=True)
class Inputs:
    """Parent and both child drive groups, held through a window until changed."""

    parent: ParentCommand
    child0: ChildResponse
    child1: ChildResponse

    def __post_init__(self):
        if not isinstance(self.parent, ParentCommand):
            raise TypeError("parent must be a ParentCommand")
        if not all(isinstance(child, ChildResponse) for child in (self.child0, self.child1)):
            raise TypeError("both children require a ChildResponse")
        if self.child1.outdata >= 1 << 137:
            raise ValueError("child1 outdata does not fit 137 bits")


IDLE_COMMAND = ParentCommand(0, 0, 0, 0, 0, 0, 0, 0, 0)
IDLE_RESPONSE = ChildResponse(0, 0)
IDLE_INPUTS = Inputs(IDLE_COMMAND, IDLE_RESPONSE, IDLE_RESPONSE)


@dataclass(frozen=True)
class Outputs:
    """The two forwarded commands, parent ACK, and the observed parent word.

    For expected values, outdata=None denotes an explicitly unproved power-up
    history. Other fields require values in every planned window.
    """

    child0: ParentCommand
    child1: ParentCommand
    ack: int
    outdata: int | None

    def __post_init__(self):
        if not all(isinstance(child, ParentCommand) for child in (self.child0, self.child1)):
            raise TypeError("both outputs require a forwarded command")
        if self.child0.array >= 1 << 6 or max(self.child0.addr, self.child0.addr_rd) >= 1 << 10:
            raise ValueError("child0 forwarded array or address exceeds the leaf width")
        if self.child1.be >= 2 or self.child1.indata >= 1 << 137:
            raise ValueError("child1 forwarded mask or data exceeds the leaf width")
        if type(self.ack) is not int or self.ack not in (0, 1):
            raise ValueError("ack must be a one-bit level")
        if self.outdata is not None and (
            type(self.outdata) is not int or not 0 <= self.outdata < 1 << 148
        ):
            raise ValueError("outdata does not fit 148 bits")


@dataclass(frozen=True)
class WindowObservation:
    """Decoded immutable observation from one actual simulator event."""

    ordinal: int
    edge: int
    timestamp: int
    phase: Phase
    reset: int
    inputs: Inputs
    outputs: Outputs
