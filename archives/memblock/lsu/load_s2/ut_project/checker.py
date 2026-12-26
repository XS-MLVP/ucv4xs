"""Cycle checker for the LoadUnitS2 environment.

Uses Toffee's direct Scoreboard.check(expected=..., actual=...) comparison on
projected field dictionaries.  A projection removes only fields explicitly
marked unchecked by the candidate model (uninitialised payload/perf before
their first deterministic update); every other output field is compared on
every edge.  Input delivery is verified separately against the immutable
request, so a driver bug fails at the input boundary instead of being hidden
as an output mismatch.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Scoreboard, ScoreboardMismatch, ScoreboardStatus

from env.bundle import FIELD_BY_CHANNEL
from model import ExpectedOutputs
from transactions import (
    TRANSACTION_INPUT_CHANNELS,
    TRANSACTION_OUTPUT_CHANNELS,
    LoadUnitS2Request,
)


class CycleCheckError(AssertionError):
    """The projected expected and actual outputs differ on one cycle."""

    def __init__(self, cycle_index: int, message: str, differences: Any = ()) -> None:
        super().__init__(f"LoadUnitS2 cycle {cycle_index} output mismatch: {message}")
        self.cycle_index = cycle_index
        self.differences = tuple(differences) if differences is not None else ()


class InputDeliveryError(AssertionError):
    """Sampled DUT input values (or reset) differ from the driven request."""


class LoadUnitS2Checker:
    """Per-cycle output comparison plus input-delivery contract checks."""

    def __init__(self, name: str = "LoadUnitS2.cycle") -> None:
        self.scoreboard = Scoreboard(name, max_differences=256)
        self.cycles = 0
        self.checked_fields = 0
        self.unchecked_fields = 0

    @property
    def status(self) -> ScoreboardStatus:
        return self.scoreboard.status

    def project(
        self,
        expected: ExpectedOutputs,
        actual_channels: Mapping[str, Mapping[str, int]],
    ) -> tuple[dict[str, dict[str, int]], dict[str, dict[str, int]], int]:
        """Project expected/actual onto the fields checked this cycle."""
        if set(actual_channels) != set(TRANSACTION_OUTPUT_CHANNELS):
            missing = sorted(set(TRANSACTION_OUTPUT_CHANNELS) - set(actual_channels))
            extra = sorted(set(actual_channels) - set(TRANSACTION_OUTPUT_CHANNELS))
            raise RuntimeError(
                f"actual output channel mismatch: missing={missing}, extra={extra}"
            )
        if set(expected.channels) != set(TRANSACTION_OUTPUT_CHANNELS):
            missing = sorted(set(TRANSACTION_OUTPUT_CHANNELS) - set(expected.channels))
            extra = sorted(set(expected.channels) - set(TRANSACTION_OUTPUT_CHANNELS))
            raise RuntimeError(
                f"expected output channel mismatch: missing={missing}, extra={extra}"
            )
        expected_projection: dict[str, dict[str, int]] = {}
        actual_projection: dict[str, dict[str, int]] = {}
        skipped = 0
        for channel in TRANSACTION_OUTPUT_CHANNELS:
            fields = FIELD_BY_CHANNEL[channel]
            actual_values = actual_channels[channel]
            expected_values = expected.channels[channel]
            if set(actual_values) != set(fields):
                missing = sorted(set(fields) - set(actual_values))
                extra = sorted(set(actual_values) - set(fields))
                raise RuntimeError(
                    f"actual channel {channel} shape mismatch: missing={missing}, extra={extra}"
                )
            if set(expected_values) != set(fields):
                missing = sorted(set(fields) - set(expected_values))
                extra = sorted(set(expected_values) - set(fields))
                raise RuntimeError(
                    f"expected channel {channel} shape mismatch: missing={missing}, extra={extra}"
                )
            exp_row: dict[str, int] = {}
            act_row: dict[str, int] = {}
            for field in fields:
                if (channel, field) in expected.unchecked:
                    skipped += 1
                    continue
                exp_row[field] = int(expected_values[field])
                act_row[field] = int(actual_values[field])
            if exp_row:
                expected_projection[channel] = exp_row
                actual_projection[channel] = act_row
        return expected_projection, actual_projection, skipped

    def check_cycle(
        self,
        expected: ExpectedOutputs,
        actual_channels: Mapping[str, Mapping[str, int]],
        *,
        cycle_index: int,
    ) -> None:
        """Compare one cycle's predicted fields with the observed snapshot."""
        self.cycles += 1
        expected_projection, actual_projection, skipped = self.project(
            expected, actual_channels
        )
        try:
            self.scoreboard.check(
                expected=expected_projection,
                actual=actual_projection,
            )
        except ScoreboardMismatch as error:
            raise CycleCheckError(
                cycle_index, str(error), getattr(error, "differences", ())
            ) from error
        self.checked_fields += sum(len(row) for row in expected_projection.values())
        self.unchecked_fields += skipped

    def check_input_delivery(
        self,
        request: LoadUnitS2Request,
        sample: Any,
        *,
        expected_reset: int | None = None,
    ) -> None:
        """Verify all sampled transaction inputs and reset equal the driven controls."""
        differences: list[str] = []
        for channel in TRANSACTION_INPUT_CHANNELS:
            actual_channel = sample.channel(channel)
            expected_channel = request.channels[channel]
            for field, expected_value in expected_channel.items():
                actual_value = int(actual_channel[field])
                if actual_value != int(expected_value):
                    differences.append(
                        f"{channel}.{field}: expected={int(expected_value):#x} "
                        f"actual={actual_value:#x}"
                    )
        if expected_reset is not None:
            actual_reset = int(sample.channel("clock_reset")["reset"])
            if actual_reset != int(expected_reset):
                differences.append(
                    f"clock_reset.reset: expected={int(expected_reset)} actual={actual_reset}"
                )
        if differences:
            shown = "; ".join(differences[:32])
            more = f" ... (+{len(differences) - 32} more)" if len(differences) > 32 else ""
            raise InputDeliveryError(
                f"LoadUnitS2 input delivery mismatch on cycle {sample.index}: {shown}{more}"
            )
