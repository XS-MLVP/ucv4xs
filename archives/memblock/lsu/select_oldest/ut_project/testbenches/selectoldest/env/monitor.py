"""Same-settle snapshot monitor for SelectOldest.

SelectOldest is purely combinational, so there is no clock edge to trigger a
SamplingMonitor.  The monitor owns all output pins exclusively through the
bundle, performs only passive reads, and captures all four input lanes plus
the output valid/payload in one snapshot after the combinational settle.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Dict, Mapping, Tuple

try:
    from .bundle import ClaimConflictError, SelectOldestBundle
except ImportError:  # pragma: no cover - direct module import fallback
    from env.bundle import ClaimConflictError, SelectOldestBundle

import toffee


@dataclass(frozen=True)
class CombSample:
    """Immutable snapshot of all lanes and outputs at one combinational settle."""

    inputs: Tuple[Mapping[str, int], ...]
    out_valid: int
    out_bits: Mapping[str, int]

    def to_dict(self) -> Dict[str, object]:
        return {
            "inputs": [dict(lane) for lane in self.inputs],
            "out_valid": self.out_valid,
            "out_bits": dict(self.out_bits),
        }

    def selected_output_bits(self) -> Mapping[str, int]:
        return self.out_bits


class Monitor(toffee.Monitor):
    """Exclusive observer claim holder and snapshot capture path."""

    def __init__(self, bundle: SelectOldestBundle, owner: str = "selectoldest.monitor"):
        if not isinstance(bundle, SelectOldestBundle):
            raise TypeError("SelectOldestMonitor requires a SelectOldestBundle")
        self._bundle = bundle
        self._owner = owner
        self._claimed = False
        self._closed = False
        self._bundle.claim_outputs(owner)
        self._claimed = True

    @property
    def owner(self) -> str:
        return self._owner

    def bind(self, bundle):
        if bundle is not self._bundle:
            raise ClaimConflictError("monitor is already bound to another bundle")
        return self

    def _require_open(self):
        if self._closed:
            raise ClaimConflictError("monitor is closed and its output claims released")

    def capture(self) -> CombSample:
        self._require_open()
        raw = self._bundle.snapshot()
        inputs = tuple(MappingProxyType(dict(lane)) for lane in raw["inputs"])
        out_bits = MappingProxyType(dict(raw["out_bits"]))
        return CombSample(
            inputs=inputs,
            out_valid=int(raw["out_valid"]),
            out_bits=out_bits,
        )

    def sample(self) -> CombSample:
        return self.capture()

    def read(self) -> CombSample:
        return self.capture()

    def snapshot(self) -> CombSample:
        return self.capture()

    # Toffee Monitor lifecycle interface (not driven by an Execution for this
    # combinational DUT, but implemented so the adapter is a concrete class).
    async def start(self):
        self._require_open()
        return self

    async def recv(self):
        return self.capture()

    async def aclose(self):
        self.close()

    def release(self):
        if self._claimed:
            self._bundle.release(self._owner)
            self._claimed = False
        self._closed = True

    def close(self):
        self.release()


SelectOldestMonitor = Monitor
MonitorComponent = Monitor
ToffeeMonitor = toffee.Monitor

__all__ = ["CombSample", "Monitor", "MonitorComponent", "SelectOldestMonitor", "ToffeeMonitor"]
