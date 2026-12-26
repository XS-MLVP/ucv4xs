"""Per-phase immutable snapshots for LoadUnitS3 via Toffee SamplingMonitor."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import CombStable, RisingEdge, SamplingMonitor

from .bundle import LoadUnitS3Bundle


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """Immutable snapshot of all real input/output ports at one phase."""

    kind: str
    tick: int
    phase: str
    event_id: int
    inputs: Mapping[str, Any]
    outputs: Mapping[str, Any]

    def input(self, name: str) -> Any:
        return self.inputs[name]

    def output(self, name: str) -> Any:
        return self.outputs[name]


class LoadUnitS3Monitor:
    """Capture immutable full-port snapshots at comb-stable and rising edge.

    A SamplingMonitor owns each trigger stream; the environment is the single
    consumer and always receives one snapshot per triggered phase.  Capture is
    synchronous and reads fresh real port values through the Bundle, never
    live DUT state at a later time.
    """

    def __init__(self, dut: Any, bundle: LoadUnitS3Bundle) -> None:
        self.dut = dut
        self.bundle = bundle
        self.clock = dut.clock
        self.comb_monitor = SamplingMonitor(
            CombStable(),
            capture=lambda event: self._capture(event, "comb"),
            delivery="lossless",
            capacity=64,
        )
        self.edge_monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=lambda event: self._capture(event, "edge"),
            delivery="lossless",
            capacity=64,
        )
        self.monitors = (self.comb_monitor, self.edge_monitor)

    def _capture(self, event: Any, kind: str) -> CycleSnapshot:
        flat = self.bundle.sample()
        inputs = {
            name: value
            for name, value in flat.items()
            if self.bundle.spec_by_name[name].is_input
        }
        outputs = {
            name: value
            for name, value in flat.items()
            if self.bundle.spec_by_name[name].is_output
        }
        return CycleSnapshot(
            kind=kind,
            tick=int(getattr(event, "tick", 0)),
            phase=str(getattr(event, "phase", "")),
            event_id=int(getattr(event, "event_id", 0)),
            inputs=MappingProxyType(inputs),
            outputs=MappingProxyType(outputs),
        )

    async def next_comb(self) -> CycleSnapshot:
        await CombStable()
        transfer = await self.comb_monitor.recv()
        snapshot = transfer.value
        if not isinstance(snapshot, CycleSnapshot) or snapshot.kind != "comb":
            raise TypeError("comb monitor returned a non-comb snapshot")
        return snapshot

    async def next_edge(self) -> CycleSnapshot:
        await RisingEdge(self.clock)
        transfer = await self.edge_monitor.recv()
        snapshot = transfer.value
        if not isinstance(snapshot, CycleSnapshot) or snapshot.kind != "edge":
            raise TypeError("edge monitor returned a non-edge snapshot")
        return snapshot


__all__ = ["CycleSnapshot", "LoadUnitS3Monitor"];
