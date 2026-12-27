"""Candidate event-history model for the fixed IntBuffer leaf.

This model is a characterization candidate, not an independent functional
contract. Its six transition rules remain inferred from the supplied RTL and
linked to IB-OPEN-INPUT-DOMAIN, IB-OPEN-RESET-TIMING, and IB-OPEN-STARTUP.
It models only stable, separated binary DATA, clock, and reset events for
int_buffer. It does not define producer legality, exact coincident events,
X/Z behavior, analog timing, or the power-up state.

The initial state must be explicitly established by a settled reset before
constructing the model. The native fixture does this in reset_to_idle and
hands the environment a low-clock, released-reset, zero-data, zero-output
candidate state. The output is only compared at stable event boundaries:
before a drive, then after the drive and simulator settling, before the next
event. No actual pin value or internal DUT state is an input to this model.
"""

from dataclasses import dataclass

from suites.soc.plic.testbenches.int_buffer.transactions import Event, EventKind


@dataclass(frozen=True)
class CandidateTransition:
    """Candidate output values and applicability for one planned event."""

    event: str
    before_output: int
    after_output: int
    precondition: str
    visibility: str


class IntBufferReferenceModel:
    """Predict output levels from an explicit, ordered binary input history."""

    def __init__(self, *, clock: int, reset: int, data: int, output: int,
                 reset_was_explicitly_asserted: bool):
        for name, value in (
            ("clock", clock),
            ("reset", reset),
            ("data", data),
            ("output", output),
        ):
            if type(value) is not int or value not in (0, 1):
                raise ValueError(f"{name} must be a binary integer")
        if reset_was_explicitly_asserted is not True:
            raise ValueError("candidate model requires an explicitly planned reset")
        if reset != 0 or output != 0:
            raise ValueError("post-reset starting state requires reset=0 and output=0")
        self._clock = clock
        self._reset = reset
        self._data = data
        self._output = output

    def advance(self, event: Event) -> CandidateTransition:
        """Apply one separated event and return its candidate stable outputs.

        Event.before/after are deliberately not read here. The event's data
        level and this model's prior input history are the only transition
        inputs. The caller may compare the transaction's declared expectations
        with this result before sending it to the actual-pin checker.
        """
        if not isinstance(event, Event):
            raise TypeError("reference model requires an Event")

        next_clock = self._clock
        next_reset = self._reset
        next_data = self._data
        next_output = self._output

        if event.kind is EventKind.DATA:
            next_data = event.data
            precondition = "clock/reset remain stable; binary data event settles"
        elif event.kind is EventKind.ASSERT_RESET:
            if self._reset != 0:
                raise ValueError("reset assertion requires reset=0")
            next_reset = 1
            next_output = 0
            precondition = "clock is stable; reset rises as a separate settled event"
        elif event.kind is EventKind.RELEASE_RESET:
            if self._reset != 1:
                raise ValueError("reset release requires reset=1")
            next_reset = 0
            precondition = "clock is stable; reset falls as a separate settled event"
        elif event.kind is EventKind.RISE:
            if self._clock != 0:
                raise ValueError("rising event requires low phase")
            next_clock = 1
            next_output = 0 if self._reset else self._data
            precondition = "data and reset are stable before the rising edge"
        elif event.kind is EventKind.FALL:
            if self._clock != 1:
                raise ValueError("falling event requires high phase")
            next_clock = 0
            precondition = "falling edge is separated from data and reset events"
        elif event.kind is EventKind.QUIET:
            precondition = "clock, reset, and data remain stable"
        else:
            raise ValueError(f"unsupported event kind: {event.kind!r}")

        transition = CandidateTransition(
            event=event.kind.value,
            before_output=self._output,
            after_output=next_output,
            precondition=precondition,
            visibility=(
                "before: stable pre-event snapshot; after: event settled, "
                "including sequential update and output propagation, before "
                "the next drive"
            ),
        )
        self._clock = next_clock
        self._reset = next_reset
        self._data = next_data
        self._output = next_output
        return transition
