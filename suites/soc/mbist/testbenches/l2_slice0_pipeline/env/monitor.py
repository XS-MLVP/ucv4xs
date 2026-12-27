"""Freeze clock, actual inputs and all outputs at each explicit stable phase."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from toffee import CombStable, SamplingMonitor

from .bundle import DRIVE_PINS, OBSERVE_PINS


@dataclass(frozen=True)
class PinSnapshot:
    clock: int
    inputs: Mapping[str, int]
    outputs: Mapping[str, int]


class LeafMonitor(SamplingMonitor):
    def __init__(self, bundle):
        self._bundle = bundle
        super().__init__(CombStable(), capture=self._capture)

    def _capture(self, _event):
        values = self._bundle.snapshot()
        return PinSnapshot(
            int(values["clock"]),
            MappingProxyType({name: int(values[name]) for name in DRIVE_PINS}),
            MappingProxyType({name: int(values[name]) for name in OBSERVE_PINS}),
        )


__all__ = ["LeafMonitor", "PinSnapshot"]
