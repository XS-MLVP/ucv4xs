"""Ordered, bounded comparison of actual pin observations."""

from toffee import Scoreboard

from suites.soc.plic.testbenches.int_buffer.transactions import Observation, Pins


class EventChecker:
    """Two obligations per issued event: pre and settled post.

    Expected Pins are supplied by the planned level history and explicit
    candidate output values. Actual pins never seed expected values.
    """

    def __init__(self):
        self.scoreboard = Scoreboard("int_buffer.events")
        self._pending = []
        self._next_uid = 1
        self.completed = 0

    def expect(self, uid, event, before: Pins, after: Pins):
        if self._pending or uid != self._next_uid:
            raise AssertionError("previous event incomplete or duplicate event identity")
        self._pending = [
            Observation(uid, "before", event, before),
            Observation(uid, "after", event, after),
        ]
        self._next_uid += 1

    def consume(self, actual: Observation):
        if not self._pending:
            raise AssertionError("unexpected or duplicate observation")
        if not isinstance(actual, Observation):
            raise AssertionError("observation must include event identity and pin snapshot")
        expected = self._pending[0]
        if (actual.uid, actual.position, actual.event) != (
            expected.uid, expected.position, expected.event
        ):
            raise AssertionError(f"observation identity/phase: expected {expected}, got {actual}")
        # Reject malformed deliveries with the missing field named explicitly.
        for field in ("clock", "reset", "auto_in_0", "auto_out_0"):
            if not hasattr(actual.pins, field):
                raise AssertionError(f"missing observation field: {field}")
            value = getattr(actual.pins, field)
            if type(value) is not int or value not in (0, 1):
                raise AssertionError(f"observation field must be binary: {field}")
        self.scoreboard.check(expected=expected.pins, actual=actual.pins)
        self._pending.pop(0)
        if not self._pending:
            self.completed += 1

    def finish(self):
        if self._pending:
            raise AssertionError(f"missing observations: {self._pending}")
        if self.completed == 0:
            raise AssertionError("no event completed")
        if self.completed != self._next_uid - 1:
            raise AssertionError("event completion count mismatch")
