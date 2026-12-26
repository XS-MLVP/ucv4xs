"""Independent comparison chain for DCacheEccDetect_160 observations."""

from __future__ import annotations

from typing import Any

from toffee import Scoreboard

from transactions import EccRequest, EccResponse


class EccInputEmissionError(AssertionError):
    """The captured input ports do not match the driven request."""


class EccChecker:
    """Compare each captured response against the independent candidate oracle.

    Uses Toffee Scoreboard direct mode for one-shot value comparison. Every
    comparison checks all three output fields (36-bit error mask, correctable,
    uncorrectable); a missing field is rejected rather than defaulted.
    """

    FIELDS = ("error_mask", "correctable", "uncorrectable")

    def __init__(self, name: str = "dcache_ecc_compare") -> None:
        self.name = name
        self.scoreboard = Scoreboard(name)

    def check_emitted_input(
        self, *, request: EccRequest, observation: Any
    ) -> None:
        """Confirm the same-evaluation snapshot actually observed the driven input."""
        observed_valid = int(getattr(observation, "valid"))
        observed_encoded = int(getattr(observation, "encoded"))
        if observed_valid != request.valid or observed_encoded != request.encoded:
            raise EccInputEmissionError(
                "captured input ports do not match driven request: "
                f"expected valid={request.valid} encoded={request.encoded:#x}, "
                f"observed valid={observed_valid} encoded={observed_encoded:#x}"
            )

    def check(self, *, expected: EccResponse, actual: EccResponse) -> None:
        expected_payload = expected.as_dict()
        actual_payload = actual.as_dict()
        if tuple(expected_payload) != self.FIELDS or tuple(actual_payload) != self.FIELDS:
            raise AssertionError(
                f"comparison fields must be exactly {self.FIELDS}: "
                f"expected={tuple(expected_payload)}, actual={tuple(actual_payload)}"
            )
        self.scoreboard.check(expected=expected_payload, actual=actual_payload)

    @property
    def status(self):
        return self.scoreboard.status
