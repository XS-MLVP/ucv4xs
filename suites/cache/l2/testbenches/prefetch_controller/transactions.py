"""Semantic transactions and immutable observations for the public leaf interface."""

from dataclasses import dataclass


DEGREE_NAMES = ("stream", "stride", "berti", "sms", "vbop", "pbop")


def _uint(value, width, field):
    if not isinstance(value, int) or not 0 <= value < (1 << width):
        raise ValueError(f"{field} must be an unsigned {width}-bit integer, got {value!r}")


@dataclass(frozen=True)
class FeedbackFrame:
    """One training bit and four lanes of valid/raw unsigned latency bits."""

    training: int
    valid: tuple[int, int, int, int]
    latency: tuple[int, int, int, int]

    def __post_init__(self):
        _uint(self.training, 1, "training")
        for field, values, width in (("valid", self.valid, 1), ("latency", self.latency, 16)):
            if not isinstance(values, tuple):
                raise TypeError(f"feedback {field} must be an immutable tuple")
            if len(values) != 4:
                raise ValueError(f"feedback {field} requires four lane values, got {len(values)}")
            for lane, value in enumerate(values):
                _uint(value, width, f"lane {lane} {field}")


@dataclass(frozen=True)
class ResetTransition:
    asserted: bool

    def __post_init__(self):
        if type(self.asserted) is not bool:
            raise TypeError("reset assertion must be bool")


IDLE = FeedbackFrame(training=0, valid=(0, 0, 0, 0), latency=(0, 0, 0, 0))
DEMAND = FeedbackFrame(training=1, valid=IDLE.valid, latency=IDLE.latency)
RESET_PREFIX = (ResetTransition(True), IDLE, ResetTransition(False))
Event = FeedbackFrame | ResetTransition


def require_event(event, uid):
    if type(event) not in (FeedbackFrame, ResetTransition):
        raise TypeError(
            f"event {uid}: expected FeedbackFrame or ResetTransition, got {type(event).__name__}"
        )


class PrefetchPlan:
    """Queue semantic events for a bounded observation window."""

    def __init__(self):
        self._events: list[Event] = []

    def submit(self, event: Event) -> int:
        """Append an event and return its window-local UID without driving the DUT."""
        uid = len(self._events)
        require_event(event, uid)
        self._events.append(event)
        return uid

    @property
    def events(self) -> tuple[Event, ...]:
        """Return the current queue as an immutable event sequence."""
        return tuple(self._events)


@dataclass(frozen=True)
class Degrees:
    stream: int
    stride: int
    berti: int
    sms: int
    vbop: int
    pbop: int

    def __post_init__(self):
        for field in DEGREE_NAMES:
            _uint(getattr(self, field), 2, field)

    def named(self):
        return {field: getattr(self, field) for field in DEGREE_NAMES}


@dataclass(frozen=True)
class SampleTime:
    """Native half-tick, Toffee event delta, and observation order."""

    tick: int
    delta: int
    order: int


@dataclass(frozen=True)
class InputSample:
    when: SampleTime
    clock: int
    reset: int
    feedback: FeedbackFrame


@dataclass(frozen=True)
class Snapshot:
    uid: int
    before: InputSample
    stable: InputSample
    degrees: Degrees
    rise: SampleTime | None = None
    edge_inputs: InputSample | None = None
