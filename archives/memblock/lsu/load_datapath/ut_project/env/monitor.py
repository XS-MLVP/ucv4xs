"""Same-edge snapshot monitor for LoadUnitDataPath public ports."""

from __future__ import annotations

from typing import Any, Callable

from toffee import RisingEdge, SamplingMonitor

from transactions import CycleSnapshot, S1Meta, S2Response, S3Output


def _as_bool(value: Any) -> bool:
    if hasattr(value, "as_int"):
        return bool(value.as_int())
    return bool(int(value))


def make_snapshot_capture(
    channels: Any,
    *,
    scenario_provider: Callable[[], str | None] | None = None,
) -> Callable[[Any], CycleSnapshot]:
    """Build the synchronous capture used by SamplingMonitor at RisingEdge."""

    def capture(event: Any) -> CycleSnapshot:
        reset_value = channels.reset.sample()["reset"]
        scenario = scenario_provider() if scenario_provider is not None else None
        s1 = S1Meta.from_snapshot(
            channels.s1_meta.sample(), scenario=scenario
        )
        s2 = S2Response.from_snapshot(channels.s2_response.sample())
        s3 = S3Output.from_snapshot(channels.s3_output.sample())
        return CycleSnapshot(
            tick=event.tick,
            phase=event.phase.name,
            reset=_as_bool(reset_value),
            s1_meta=s1,
            s2_response=s2,
            s3_output=s3,
        )

    return capture


def make_monitor(
    channels: Any,
    *,
    clock: Any,
    scenario_provider: Callable[[], str | None] | None = None,
    capacity: int = 256,
) -> SamplingMonitor[CycleSnapshot]:
    """Create the single lossless RisingEdge SamplingMonitor."""
    return SamplingMonitor(
        RisingEdge(clock),
        capture=make_snapshot_capture(channels, scenario_provider=scenario_provider),
        delivery="lossless",
        capacity=capacity,
    )
