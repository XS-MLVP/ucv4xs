"""Leaf-level digital events; the production legal domain remains OPEN."""

from dataclasses import dataclass
from enum import Enum


class EventKind(Enum):
    DATA = "input_change_after_settle"
    ASSERT_RESET = "reset_assert_after_settle"
    RELEASE_RESET = "reset_release_after_settle"
    RISE = "rising_edge_after_settle"
    FALL = "falling_edge_after_settle"
    QUIET = "quiet_after_settle"


@dataclass(frozen=True)
class Event:
    """One ordered input event with planned pre/post output expectations.

    before and after are expected output levels from the planned stimulus
    history. DATA carries its binary input level. DATA and reset events hold
    the current clock phase, while RISE and FALL change it. Same-value data
    drives are valid. No event combines input, reset or clock changes, and
    output observation does not imply handshake acceptance.
    """

    kind: EventKind
    before: int
    after: int
    data: int | None = None

    def __post_init__(self):
        if not isinstance(self.kind, EventKind):
            raise ValueError("unknown event kind")
        for name in ("before", "after"):
            if type(getattr(self, name)) is not int or getattr(self, name) not in (0, 1):
                raise ValueError(f"{name} must be binary")
        if self.kind is EventKind.DATA:
            if type(self.data) is not int or self.data not in (0, 1):
                raise ValueError("data event requires a binary level")
        elif self.data is not None:
            raise ValueError("only data events carry a level")


@dataclass(frozen=True)
class Pins:
    """Complete binary pin snapshot at one settled transaction boundary."""

    clock: int
    reset: int
    auto_in_0: int
    auto_out_0: int

    def __post_init__(self):
        for name in ("clock", "reset", "auto_in_0", "auto_out_0"):
            value = getattr(self, name)
            if type(value) is not int or value not in (0, 1):
                raise ValueError(f"{name} must be binary")

    @property
    def phase(self):
        return "high" if self.clock else "low"


@dataclass(frozen=True)
class Observation:
    """Immutable all-pin sample associated with one event identity and phase."""

    uid: int
    position: str
    event: str
    pins: Pins

    @property
    def sampled_output(self) -> int:
        """Value captured in this immutable event observation."""
        return self.pins.auto_out_0

    def __post_init__(self):
        if type(self.uid) is not int or self.uid < 1:
            raise ValueError("observation uid must be a positive integer")
        if self.position not in ("before", "after"):
            raise ValueError("observation position must be before or after")
        if not isinstance(self.event, str) or not self.event:
            raise ValueError("observation event must be non-empty")
        if self.pins is None:
            raise ValueError("observation requires pin fields")


@dataclass(frozen=True)
class Delivery:
    """One emitted input event's compared before/after observations.

    This records observation and comparison, not a DUT handshake acceptance.
    """

    before: Observation
    after: Observation

    def __post_init__(self):
        if not isinstance(self.before, Observation) or not isinstance(self.after, Observation):
            raise ValueError("delivery requires before/after observations")
        if self.before.position != "before" or self.after.position != "after":
            raise ValueError("delivery requires before/after observation positions")
        if not isinstance(self.before.pins, Pins) or not isinstance(self.after.pins, Pins):
            raise ValueError("delivery requires complete pin snapshots")
        if (self.before.uid, self.before.event) != (self.after.uid, self.after.event):
            raise ValueError("delivery observations must share event identity")
