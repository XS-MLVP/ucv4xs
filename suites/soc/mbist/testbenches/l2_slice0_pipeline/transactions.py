"""Two-state stimulus and observation types for the exported MBIST leaf.

The values describe local L2Slice port levels only.  Product-level command
legality, target acceptance and upstream consumption remain OPEN in the
verification specification.
"""

from dataclasses import dataclass
from enum import Enum
from typing import cast


# Preserve explicit zero as a legal value while distinguishing omitted fields.
_OMITTED = object()


def _uint(name: str, value: int, width: int) -> None:
    if not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(
            f"{name} must be an unsigned {width}-bit value, got {value!r}"
        )


@dataclass(frozen=True)
class Payload:
    """An explicit four-field pin payload, or Payload() for all-zero levels."""

    write_address: int = cast(int, _OMITTED)
    read_address: int = cast(int, _OMITTED)
    byte_enable: int = cast(int, _OMITTED)
    write_data: int = cast(int, _OMITTED)

    def __post_init__(self):
        fields = (
            ("write_address", 13),
            ("read_address", 13),
            ("byte_enable", 8),
            ("write_data", 148),
        )
        idle = all(getattr(self, name) is _OMITTED for name, _ in fields)
        for name, width in fields:
            value = getattr(self, name)
            if idle:
                object.__setattr__(self, name, 0)
            elif value is _OMITTED:
                raise TypeError(
                    f"payload requires {name} when any field is specified"
                )
            else:
                _uint(name, value, width)


_IDLE_PAYLOAD = Payload()


@dataclass(frozen=True)
class Command:
    """Leaf command levels. Disabled controls and unused idle fields default to zero."""

    array: int = cast(int, _OMITTED)
    broadcast: int = 0
    request: int = 0
    write_enable: int = 0
    read_enable: int = 0
    payload: Payload = cast(Payload, _OMITTED)

    def __post_init__(self):
        for name in ("broadcast", "request", "write_enable", "read_enable"):
            _uint(name, getattr(self, name), 1)
        if self.array is _OMITTED:
            if self.broadcast or self.request:
                raise TypeError(
                    "command requires array with request or broadcast asserted"
                )
            object.__setattr__(self, "array", 0)
        _uint("array", self.array, 6)
        if self.payload is _OMITTED:
            if self.write_enable or self.read_enable:
                raise TypeError(
                    "command requires payload with either enable asserted"
                )
            object.__setattr__(self, "payload", _IDLE_PAYLOAD)
        if type(self.payload) is not Payload:
            raise TypeError("command payload must be a Payload")


@dataclass(frozen=True)
class ChildResponse:
    """Independent child levels, each defaulting to its idle zero."""

    ack: int = 0
    read_data: int = 0

    def __post_init__(self):
        _uint("child ACK", self.ack, 1)
        _uint("child read_data", self.read_data, 148)


@dataclass(frozen=True)
class LeafInputs:
    """Complete immutable launch frame for the leaf transaction API.

    The frame carries the parent command, two child-response producer levels,
    and reset.  Product command legality remains OPEN-CTRL-01; no target
    acceptance or completion field exists in the interface.
    """

    command: Command = Command()
    directory: ChildResponse = ChildResponse()
    data_storage: ChildResponse = ChildResponse()
    reset: int = 0

    def __post_init__(self):
        _uint("reset", self.reset, 1)
        if type(self.command) is not Command:
            raise TypeError("leaf command must be a Command")
        if type(self.directory) is not ChildResponse:
            raise TypeError("Directory response must be a ChildResponse")
        if type(self.data_storage) is not ChildResponse:
            raise TypeError("DataStorage response must be a ChildResponse")
        _uint("DataStorage read_data", self.data_storage.read_data, 137)


def require_leaf_inputs(frame: object) -> LeafInputs:
    """Admit only the complete immutable transaction type at the environment boundary."""
    if type(frame) is not LeafInputs:
        raise TypeError(f"expected LeafInputs, got {type(frame).__name__}")
    return frame


class Phase(str, Enum):
    WINDOW = "window"
    BEFORE_EDGE = "before-edge"
    EDGE = "edge"


@dataclass(frozen=True)
class ObservationId:
    variant: str
    reset_generation: int
    edge: int
    phase: Phase
    occurrence: int

    @property
    def coverage_key(self):
        return (
            self.variant,
            self.reset_generation,
            self.edge,
            (self.phase.value, self.occurrence),
        )


@dataclass(frozen=True)
class LeafObservation:
    """Compared local response levels, not target acceptance or completion.

    ``None`` marks read data with no established history.  The interface has no
    completion pulse; observation settlement is tracked separately by the
    checker ledger.
    """

    identity: ObservationId
    directory: Command
    data_storage: Command
    ack: int
    read_data: int | None


__all__ = [
    "ChildResponse",
    "Command",
    "LeafInputs",
    "LeafObservation",
    "ObservationId",
    "Payload",
    "Phase",
    "require_leaf_inputs",
]
