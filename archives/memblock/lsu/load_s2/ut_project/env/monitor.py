"""Cycle snapshot monitor for LoadUnitS2.

Samples every one of the 331 real exported ports through the Toffee Bundle at
a rising clock edge, producing one immutable CycleSample.  The same
physical-value map is passed to the existing functional coverage snapshot
reader once per edge, so output checking and coverage consume one snapshot
rather than two independent reads.  The monitor is a passive Toffee
SamplingMonitor; it never drives pins.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import RisingEdge, SamplingMonitor

from coverage import get_coverage
from coverage.snapshot import read_dut_snapshot
from env.bundle import CHANNELS, FIELD_BY_CHANNEL, OUTPUT_CHANNELS


@dataclass(frozen=True, slots=True)
class _Value:
    value: int


class _PortValueView:
    """Attribute view with .value leaves for coverage.snapshot.read_dut_snapshot."""

    __slots__ = ("_physical",)

    def __init__(self, physical: Mapping[str, int]):
        object.__setattr__(self, "_physical", physical)

    def __getattr__(self, name: str) -> _Value:
        try:
            return _Value(int(self._physical[name]))
        except KeyError as error:
            raise AttributeError(name) from error


@dataclass(frozen=True, slots=True)
class CycleSample:
    """Immutable values of all 331 exported ports at one rising edge."""

    index: int
    tick: int | None
    channels: Mapping[str, Mapping[str, int]]
    physical: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "channels",
            MappingProxyType({
                channel: MappingProxyType(dict(values))
                for channel, values in self.channels.items()
            }),
        )
        object.__setattr__(
            self, "physical", MappingProxyType(dict(self.physical))
        )

    @classmethod
    def from_bundle_value(
        cls, bundle_value: Any, *, index: int, tick: int | None
    ) -> "CycleSample":
        channels: dict[str, dict[str, int]] = {}
        physical: dict[str, int] = {}
        for channel in CHANNELS:
            channel_value = getattr(bundle_value, channel)
            row: dict[str, int] = {}
            for field_name, spec in FIELD_BY_CHANNEL[channel].items():
                raw = getattr(channel_value, field_name)
                try:
                    value = int(raw)
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"sampled {channel}.{field_name} is not a known integer value: {raw!r}"
                    ) from error
                row[field_name] = value
                physical[spec.port] = value
            channels[channel] = row
        return cls(index, tick, channels, physical)

    def channel(self, name: str) -> Mapping[str, int]:
        return self.channels[name]

    def field(self, channel: str, field: str) -> int:
        return self.channels[channel][field]

    def output_channels(self) -> dict[str, dict[str, int]]:
        return {
            channel: dict(self.channels[channel])
            for channel in OUTPUT_CHANNELS
        }


def create_cycle_monitor(
    clock: Any,
    bundles: Any,
    *,
    coverage_recorder: Any = None,
    capacity: int = 256,
) -> SamplingMonitor:
    """Create the single passive rising-edge monitor bound to the real DUT."""
    recorder = get_coverage() if coverage_recorder is None else coverage_recorder
    counter = itertools.count()

    def capture(event: Any) -> CycleSample:
        sample = CycleSample.from_bundle_value(
            bundles.sample(),
            index=next(counter),
            tick=getattr(event, "tick", None),
        )
        # Coverage consumes the same physical snapshot as the checker.
        recorder.sample_cycle(read_dut_snapshot(_PortValueView(sample.physical)))
        return sample

    return SamplingMonitor(
        RisingEdge(clock),
        capture=capture,
        delivery="lossless",
        capacity=capacity,
    )
