"""Cycle-accurate output and input snapshot monitor for LoadQueueReplay.

A single Toffee `SamplingMonitor` triggered on `RisingEdge(clock)` captures an
immutable snapshot of all 414 input ports and all 146 output ports on every
rising edge. The environment is the single consumer of this monitor stream.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import Bundle, RisingEdge, SamplingMonitor

from .bundle import flat_schema, input_monitor_specs, output_monitor_specs


def _plain_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {name: _plain_value(item) for name, item in value.items()}
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    inner = getattr(value, "value", None)
    if inner is not None and not callable(inner):
        return int(inner)
    return int(value)


def _plain_mapping(value: Any) -> Mapping[str, int]:
    if hasattr(value, "as_dict"):
        value = value.as_dict()
    if not isinstance(value, Mapping):
        raise TypeError("snapshot value must be a mapping")
    return MappingProxyType({str(k): int(_plain_value(v)) for k, v in value.items()})


@dataclass(frozen=True)
class CycleSample:
    """Immutable snapshot of all input and output pins at one rising edge."""

    cycle: int
    inputs: Mapping[str, int]
    outputs: Mapping[str, int]

    def input(self, port: str) -> int:
        return self.inputs[port]

    def output(self, port: str) -> int:
        return self.outputs[port]

    def replay_valid(self, lane: int) -> int:
        return self.outputs[f"io_replay_{lane}_valid"]

    def replay_ready(self, lane: int) -> int:
        return self.inputs[f"io_replay_{lane}_ready"]

    def replay_fire(self, lane: int) -> bool:
        return bool(self.replay_valid(lane) and self.replay_ready(lane))

    def fires(self) -> tuple[int, ...]:
        return tuple(lane for lane in range(3) if self.replay_fire(lane))


class LqrCycleMonitor(SamplingMonitor):
    """Capture one immutable CycleSample per rising clock edge."""

    def __init__(self, dut: Any, clock: Any, *, capacity: int = 256):
        self.input_bundle = Bundle.bind(
            dut,
            flat_schema(input_monitor_specs()),
            path="lqr.monitor.inputs",
        )
        self.output_bundle = Bundle.bind(
            dut,
            flat_schema(output_monitor_specs()),
            path="lqr.monitor.outputs",
        )
        self._next_cycle = 0
        super().__init__(
            RisingEdge(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event: Any) -> CycleSample:
        cycle = self._next_cycle
        self._next_cycle += 1
        return CycleSample(
            cycle=cycle,
            inputs=_plain_mapping(self.input_bundle.sample()),
            outputs=_plain_mapping(self.output_bundle.sample()),
        )
