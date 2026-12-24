#coding=utf8
"""Direct response checker for the GPAMem environment.

The interface has no response-valid channel and no asynchronous association
key.  The response owner is therefore the environment's single monitor
consumer, which knows the accepted read identity and the cycle of its first
response.  This wrapper uses Toffee's DIRECT Scoreboard mode to compare the
two observed response fields against the independent reference model:

* expected is a ReadObservation built from the model, never from DUT output;
* actual is the two real output pins from the same all-channel snapshot;
* context records the request identity and the observed edge;
* a mismatch raises Toffee's ScoreboardMismatch, which is a pytest-native
  AssertionError and is not converted into a pass.

The Scoreboard is deliberately not bound to an async driver/monitor stream.
The environment's driver plus monitor already own the single response stream;
binding the same monitor again would create a second consumer and violate the
one-consumer rule.  Applicable component ownership is therefore drivers and
monitor only.
"""

from __future__ import annotations

from typing import Any, Optional

from toffee import CheckContext, Scoreboard, ScoreboardMode

from .transactions import ReadObservation


class GPAMemChecker:
    """Own the DIRECT-mode response comparison for one environment."""

    NAME = "gpamem_read_response"

    def __init__(self) -> None:
        self.scoreboard = Scoreboard(self.NAME)
        self.checked = 0
        self.passed = 0
        self.failed = 0

    @property
    def status(self):
        return self.scoreboard.status

    def check_read(
        self,
        *,
        expected: ReadObservation,
        observed: ReadObservation,
        request: Any,
        observed_event: Optional[Any] = None,
    ) -> None:
        """Compare one read response, raising on any field difference."""

        if not isinstance(expected, ReadObservation):
            raise TypeError("expected must be ReadObservation")
        if not isinstance(observed, ReadObservation):
            raise TypeError("observed must be ReadObservation")
        context = CheckContext(
            self.scoreboard.name,
            ScoreboardMode.DIRECT,
            request=request,
            observed_event=observed_event,
        )
        try:
            self.scoreboard.check(
                expected=expected,
                actual=observed,
                context=context,
            )
        except BaseException:
            self.failed += 1
            raise
        self.checked += 1
        self.passed += 1

    def summary(self) -> dict:
        return {
            "name": self.scoreboard.name,
            "mode": self.scoreboard.mode.value,
            "checked": self.checked,
            "passed": self.passed,
            "failed": self.failed,
            "scoreboard": {
                "checked": self.scoreboard.status.checked,
                "passed": self.scoreboard.status.passed,
                "failed": self.scoreboard.status.failed,
            },
        }


__all__ = ["GPAMemChecker"]
