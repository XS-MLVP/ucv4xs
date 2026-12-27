"""Replay obligations and degree characterization for the public DefaultConfig leaf."""

from collections.abc import Iterable
from dataclasses import dataclass

from suites.cache.l2.testbenches.prefetch_controller.transactions import Degrees, Event, FeedbackFrame, IDLE, RESET_PREFIX, ResetTransition, require_event


FACILITY_BASIS = (
    "verification facility plan: window-local UID, reset/event phase, and four lane-indexed raw "
    "unsigned 16-bit payloads from input history (no independent physical-latency contract implied)"
)
DEGREE_BASIS = (
    "current RTL characterization P-DEGREE: public-9b0eeb0a5 / DefaultConfig, six named 2-bit "
    "outputs after explicit reset (inferred; not an independent product contract)"
)
CHARACTERIZED_DEGREES = Degrees(stream=1, stride=1, berti=1, sms=1, vbop=1, pbop=1)


@dataclass(frozen=True)
class Obligation:
    """One submitted event owes staged input checks and one stable output frame.

    The UID is the event's position in this replay. Feedback retains the training
    bit and four named-by-index valid/raw unsigned 16-bit payload pairs. Reset
    transitions keep the previously staged feedback and owe two low-phase samples.
    Feedback events owe a low-phase, a rising-edge and a post-edge stable sample.
    """

    uid: int
    event: Event
    feedback: FeedbackFrame
    reset_before: int
    reset_after: int

    @property
    def expects_rising_edge(self) -> bool:
        return isinstance(self.event, FeedbackFrame)


def plan_obligations(events: Iterable[Event]) -> tuple[Obligation, ...]:
    """Derive the input and phase ledger from the submitted plan before driving."""

    reset = 0
    feedback = IDLE
    obligations = []
    for uid, event in enumerate(events):
        require_event(event, uid)
        if uid < len(RESET_PREFIX) and event != RESET_PREFIX[uid]:
            raise ValueError(f"event {uid}: public reset prefix requires {RESET_PREFIX[uid]!r}")
        before = reset
        if isinstance(event, ResetTransition):
            reset = int(event.asserted)
            if reset == before:
                raise ValueError(f"event {uid}: reset does not change level")
        else:
            feedback = event
        obligations.append(Obligation(uid, event, feedback, before, reset))
    if len(obligations) < len(RESET_PREFIX):
        uid = len(obligations)
        raise ValueError(f"event {uid}: public reset prefix is missing {RESET_PREFIX[uid]!r}")
    if reset:
        raise ValueError("replay must release reset before completion")
    return tuple(obligations)
