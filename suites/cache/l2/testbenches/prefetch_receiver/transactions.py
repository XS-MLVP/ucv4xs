"""Immutable values for a checked, two-state PrefetchReceiver window."""

from dataclasses import dataclass
from typing import NamedTuple


def _validate_fields(values, fields):
    for field, width in fields:
        value = getattr(values, field)
        if type(value) not in (int, bool) or not 0 <= value < (1 << width):
            raise ValueError(f"{field} must be a known unsigned {width}-bit value")


@dataclass(frozen=True)
class WindowInputs:
    """A complete leaf input vector. Address is a 64-bit byte-address bit pattern."""

    enable: int
    recv_valid: int
    address: int
    source: int

    def __post_init__(self):
        self.validate()

    def validate(self) -> None:
        """Check the complete unsigned leaf encoding of a request."""
        _validate_fields(self, (("enable", 1), ("recv_valid", 1), ("address", 64), ("source", 5)))


class WindowOutputs(NamedTuple):
    """Qualification and three payload fields, all observed regardless of valid."""

    valid: int
    tag: int
    set_index: int
    source: int

    def validate_expected(self):
        _validate_fields(self, (("valid", 1), ("tag", 32), ("set_index", 10), ("source", 5)))


class StableWindow(NamedTuple):
    """One monitor snapshot after combinational settling."""

    index: int
    enable: int
    recv_valid: int
    address: int
    source: int
    observed: WindowOutputs

    @property
    def inputs(self) -> WindowInputs:
        return WindowInputs(self.enable, self.recv_valid, self.address, self.source)
