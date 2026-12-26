"""Toffee monitor helpers for DCacheWrapper interfaces.

Ready/valid channels use ReadyValidMonitor so delivery is gated by the exact
fire condition (valid && ready) at the DriveStable phase.  Valid-only events
use SamplingMonitor with a Value(valid == 1) trigger, and a same-edge snapshot
monitor captures all key output bundles from one sampled event.
"""

from __future__ import annotations

from typing import Any, Callable, Mapping

from toffee import (
    DriveStable,
    ReadyValidMonitor,
    RisingEdge,
    SamplingMonitor,
    Value,
)


def dict_decoder(value: Any) -> Any:
    """Decode a sampled BundleValue to nested plain Python values."""
    if hasattr(value, "as_dict"):
        return value.as_dict()
    return value


def make_ready_valid_monitor(
    interface: Any,
    *,
    name: str,
    decoder: Callable[[Any], Any] | None = None,
    capacity: int = 64,
) -> ReadyValidMonitor:
    """Monitor accepted beats of a ready/valid interface."""
    return ReadyValidMonitor(
        interface.monitor_view(),
        decoder=dict_decoder if decoder is None else decoder,
        delivery="lossless",
        capacity=capacity,
    )


def make_valid_event_monitor(
    clock: Any,
    valid: Any,
    capture: Callable[[], Any],
    *,
    name: str,
    delivery: str = "lossless",
    capacity: int = 64,
) -> SamplingMonitor:
    """Monitor cycles where a valid-only output event is asserted."""
    trigger = Value(valid, 1, sample=DriveStable(clock), mode="each_sample")
    return SamplingMonitor(
        trigger,
        capture=lambda event: capture(),
        delivery=delivery,
        capacity=capacity,
    )


def make_snapshot_monitor(
    clock: Any,
    bundles: Mapping[str, Any],
    *,
    name: str = "same_edge_snapshot",
    delivery: str = "latest",
    capacity: int = 8,
) -> SamplingMonitor:
    """Capture every named bundle from one rising-edge sample."""
    frozen = dict(bundles)

    def capture(event: Any) -> dict[str, Any]:
        return {
            key: bundle.sample().as_dict()
            for key, bundle in frozen.items()
        }

    return SamplingMonitor(
        RisingEdge(clock),
        capture=capture,
        delivery=delivery,
        capacity=capacity,
    )
