"""Direct Toffee scoreboard and local phase obligations for the L2Cache cut."""

from dataclasses import dataclass

from toffee import CheckContext, Scoreboard

from .transactions import Command, Expectation, Feedback, Snapshot


class CompletionError(AssertionError):
    """An environment-local observation was not delivered as scheduled."""


@dataclass(frozen=True)
class Levels:
    clock: int
    reset: int
    incoming: Command
    feedback: tuple[Feedback, ...]


@dataclass(frozen=True)
class LocalRise:
    uid: int
    levels: Levels
    expect: Expectation


@dataclass(frozen=True)
class Boundary:
    sequence: int
    uid: int | None
    tick: int
    phase: str
    snapshot: Snapshot
    startup_ingress: tuple[int, ...] | None = None


class PhaseChecker:
    """No reference answers are derived from DUT state or coverage decode.

    The interface has no response-valid/ready stream, so these synchronous
    Scoreboard checks are driven by the agent's explicit stable-phase requests
    rather than by a second asynchronous Execution consumer.
    """

    def __init__(self, observer):
        self._board = Scoreboard("L2Cache stable cut")
        self._observer = observer
        self._previous: Boundary | None = None
        self._previous_full = False
        self._offered: LocalRise | None = None
        self._accepted = None
        self._terminal = None

    def offer(self, plan):
        if self._offered is not None:
            raise CompletionError(f"outstanding local rise uid={self._offered.uid}")
        self._offered = plan

    def pending(self, uid):
        if self._offered is None or self._offered.uid != uid:
            raise CompletionError(
                f"no offered local rise uid={uid}; last terminal={self._terminal}"
            )
        return self._offered

    def cancel(self, uid):
        self.pending(uid)
        if self._accepted is not None:
            raise CompletionError(f"cannot cancel sampled local rise uid={uid}")
        self._offered = None
        self._terminal = (uid, "cancelled-before-rise")

    def finish(self):
        if self._offered is not None:
            state = "sampled" if self._accepted is not None else "offered"
            raise CompletionError(
                f"outstanding local rise uid={self._offered.uid} ({state}); "
                "no terminal comparison"
            )

    def consume(self, event, boundary, levels, expect):
        snap = boundary.snapshot
        context = CheckContext(
            self._board.name,
            self._board.mode,
            sequence_id=boundary.uid if boundary.uid is not None else boundary.sequence,
            request=(boundary.phase, None if expect is None else expect.source),
            observed_event=event,
        )
        observed = Levels(
            snap.clock,
            snap.reset,
            snap.incoming,
            tuple(
                Feedback(a, d)
                for a, d in zip(
                    snap.feedback_ack, snap.feedback_data, strict=True
                )
            ),
        )
        self._board.check(expected=levels, actual=observed, context=context)
        if boundary.uid is not None:
            plan = self.pending(boundary.uid)
            if (
                boundary.phase != "rise"
                or plan.levels != levels
                or plan.expect is not expect
            ):
                raise CompletionError(
                    f"first local sample mismatches plan uid={plan.uid}"
                )
            self._accepted = plan.uid  # a checked pin-level sample, NOT target acceptance
        full = expect is not None and expect.outputs.data is not None
        checked = expect.checked if full else frozenset()
        if checked and not self._previous_full:
            raise ValueError(
                f"{boundary.phase}: coverage requires a fully compared predecessor"
            )
        if expect is not None:
            self._board.check(
                expected=expect.outputs,
                actual=type(expect.outputs)(
                    snap.lanes, snap.ack, snap.data if full else None
                ),
                context=context,
            )
        # The very same immutable object used above, in the same ordered stream.
        self._observer.observe(snap, checked=checked)
        self._previous = boundary
        self._previous_full = full
        if boundary.uid is not None:
            self._terminal = (boundary.uid, "compared")
            self._offered = None
            self._accepted = None

    def invalidate(self):
        self._observer.discard()
