"""Independent comparison and completion checking for MissReadyGen.

Expected values come from model.predict(stimulus); observed values come from
the frozen ObservationVector captured at the same combinational evaluation
point.  Every channel, every exported payload field and the valid/ready
handshake bits are compared; any missing/extra channel, missing/extra field,
width/out-of-range value or bit difference raises through a Toffee Scoreboard
(ScoreboardMismatch).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import Scoreboard

from env.bundle import CHANNEL_COUNT, CHANNEL_FIELDS, FIELD_WIDTHS
from model import ChannelExpectation, ExpectedVector
from transactions import ChannelObservation, ObservationVector

TOTAL_PAYLOAD_FIELDS = sum(
    len(CHANNEL_FIELDS[channel]) for channel in range(CHANNEL_COUNT)
)
TOTAL_PAYLOAD_BITS = sum(
    FIELD_WIDTHS[field]
    for channel in range(CHANNEL_COUNT)
    for field in CHANNEL_FIELDS[channel]
)
#: Payload bits plus the per-channel valid and in_ready single-bit outputs.
TOTAL_COMPARED_BITS = TOTAL_PAYLOAD_BITS + 2 * CHANNEL_COUNT


@dataclass(frozen=True)
class CheckReport:
    """Coverage of one successful independent comparison."""

    compared_channels: int
    compared_fields: int
    compared_bits: int


@dataclass(frozen=True)
class ComparisonDifference:
    """Structured description of one expected/actual difference."""

    channel: int
    signal: str
    expected: Any
    actual: Any
    detail: str = ""

    def describe(self) -> str:
        suffix = f" ({self.detail})" if self.detail else ""
        return (
            f"channel {self.channel} {self.signal}: "
            f"expected={self.expected!r}, actual={self.actual!r}{suffix}"
        )


def _index_records(records: tuple[Any, ...], kind: str) -> dict[int, Any]:
    indexed: dict[int, Any] = {}
    for record in records:
        channel = getattr(record, "channel", None)
        if not isinstance(channel, int) or isinstance(channel, bool) or channel not in CHANNEL_FIELDS:
            raise AssertionError(
                f"{kind} record has invalid channel identifier: {record!r}"
            )
        if channel in indexed:
            raise AssertionError(f"{kind} contains duplicate channel {channel}")
        indexed[channel] = record
    return indexed


def compare_expected_observation(
    expected: ExpectedVector,
    actual: ObservationVector,
) -> None:
    """Compare a frozen observation with independent expected values.

    Raises AssertionError listing every detected difference (bounded for
    readability).  A passing comparison establishes that all four channels and
    all 55 exported payload fields plus valid and in_ready were compared.
    """

    if not isinstance(expected, ExpectedVector):
        raise TypeError(f"expected must be ExpectedVector, got {type(expected).__name__}")
    if not isinstance(actual, ObservationVector):
        raise TypeError(
            f"actual must be ObservationVector, got {type(actual).__name__}"
        )

    differences: list[ComparisonDifference] = []
    expected_map = _index_records(expected.channels, "expected")
    observed_map = _index_records(actual.channels, "actual")

    for channel in range(CHANNEL_COUNT):
        exp = expected_map.get(channel)
        obs = observed_map.get(channel)
        if exp is None:
            differences.append(
                ComparisonDifference(channel, "channel", None, "present", "missing expected channel")
            )
            continue
        if obs is None:
            differences.append(
                ComparisonDifference(channel, "channel", "present", None, "missing observed channel")
            )
            continue

        exp_valid = int(exp.req_valid)
        obs_valid = int(obs.req_valid)
        if exp_valid != obs_valid:
            differences.append(
                ComparisonDifference(
                    channel,
                    f"io_queryMQ_{channel}_req_valid",
                    exp_valid,
                    obs_valid,
                )
            )
        exp_ready = int(exp.in_ready)
        obs_ready = int(obs.in_ready)
        if exp_ready != obs_ready:
            differences.append(
                ComparisonDifference(
                    channel,
                    f"io_in_{channel}_ready",
                    exp_ready,
                    obs_ready,
                )
            )

        fields = CHANNEL_FIELDS[channel]
        exp_bits = exp.req_bits
        obs_bits = obs.req_bits
        if not hasattr(exp_bits, "items"):
            differences.append(
                ComparisonDifference(channel, "req_bits", type(exp_bits).__name__, "mapping")
            )
            continue
        if not hasattr(obs_bits, "items"):
            differences.append(
                ComparisonDifference(channel, "req_bits", "mapping", type(obs_bits).__name__)
            )
            continue
        expected_keys = set(exp_bits.keys())
        observed_keys = set(obs_bits.keys())
        missing_observed = [name for name in fields if name not in observed_keys]
        extra_observed = sorted(observed_keys - set(fields))
        missing_expected = [name for name in fields if name not in expected_keys]
        extra_expected = sorted(expected_keys - set(fields))
        for name in missing_observed:
            differences.append(
                ComparisonDifference(
                    channel,
                    f"io_queryMQ_{channel}_req_bits_{name}",
                    int(exp_bits[name]) if name in expected_keys else None,
                    "<missing output field>",
                )
            )
        for name in extra_observed:
            differences.append(
                ComparisonDifference(
                    channel,
                    f"io_queryMQ_{channel}_req_bits_{name}",
                    "<unexpected field>",
                    obs_bits[name],
                )
            )
        for name in missing_expected:
            differences.append(
                ComparisonDifference(
                    channel,
                    f"io_queryMQ_{channel}_req_bits_{name}",
                    "<missing expected field>",
                    int(obs_bits[name]) if name in observed_keys else None,
                )
            )
        for name in extra_expected:
            differences.append(
                ComparisonDifference(
                    channel,
                    f"io_queryMQ_{channel}_req_bits_{name}",
                    exp_bits[name],
                    "<unexpected expected field>",
                )
            )

        for name in fields:
            if name not in expected_keys or name not in observed_keys:
                continue
            exp_value = int(exp_bits[name])
            obs_value = int(obs_bits[name])
            width = FIELD_WIDTHS[name]
            detail = f"width={width}"
            if exp_value < 0 or exp_value >= (1 << width):
                detail += ", expected out of range"
            if obs_value < 0 or obs_value >= (1 << width):
                detail += ", actual out of range"
            if exp_value != obs_value:
                differences.append(
                    ComparisonDifference(
                        channel,
                        f"io_queryMQ_{channel}_req_bits_{name}",
                        exp_value,
                        obs_value,
                        detail,
                    )
                )

    for channel in sorted(set(observed_map) - set(range(CHANNEL_COUNT))):
        differences.append(
            ComparisonDifference(channel, "channel", "absent", "present", "unexpected channel")
        )

    if differences:
        limit = 24
        lines = [item.describe() for item in differences[:limit]]
        if len(differences) > limit:
            lines.append(f"... {len(differences) - limit} more differences")
        raise AssertionError("MissReadyGen comparison failed:\n  " + "\n  ".join(lines))


class MissReadyGenChecker:
    """Toffee Scoreboard-backed independent comparison for MissReadyGen."""

    def __init__(self, *, max_differences: int = 20) -> None:
        self.scoreboard = Scoreboard(
            "MissReadyGen",
            compare=compare_expected_observation,
            max_differences=max_differences,
        )
        self.checked = 0
        self.passed = 0
        self.failed = 0

    def check(
        self,
        observation: ObservationVector,
        expected: ExpectedVector,
    ) -> CheckReport:
        try:
            self.scoreboard.check(expected=expected, actual=observation)
        except BaseException:
            self.failed += 1
            raise
        self.checked += 1
        self.passed += 1
        return CheckReport(
            compared_channels=CHANNEL_COUNT,
            compared_fields=TOTAL_PAYLOAD_FIELDS,
            compared_bits=TOTAL_COMPARED_BITS,
        )

    def completion_errors(self, observation: ObservationVector) -> tuple[str, ...]:
        """List channels or fields missing from an observation snapshot."""

        errors: list[str] = []
        try:
            observed = _index_records(observation.channels, "actual")
        except AssertionError as error:
            return (str(error),)
        for channel in range(CHANNEL_COUNT):
            if channel not in observed:
                errors.append(f"channel {channel} missing")
                continue
            record = observed[channel]
            if not isinstance(record, ChannelObservation):
                errors.append(f"channel {channel} is not a ChannelObservation")
                continue
            fields = set(CHANNEL_FIELDS[channel])
            keys = set(record.req_bits.keys())
            if fields - keys:
                errors.append(
                    f"channel {channel} missing fields: {sorted(fields - keys)}"
                )
            if keys - fields:
                errors.append(
                    f"channel {channel} unexpected fields: {sorted(keys - fields)}"
                )
        extra = sorted(set(observed) - set(range(CHANNEL_COUNT)))
        if extra:
            errors.append(f"unexpected channels: {extra}")
        return tuple(errors)


__all__ = [
    "CheckReport",
    "ComparisonDifference",
    "MissReadyGenChecker",
    "TOTAL_COMPARED_BITS",
    "TOTAL_PAYLOAD_BITS",
    "TOTAL_PAYLOAD_FIELDS",
    "compare_expected_observation",
];
