"""Rising-edge snapshot monitor for ``DummyDPICWrapper_PhyFpRegState``.

The DUT has no RTL output pin, so the only hardware snapshot that exists in
this build is the set of input pins (plus the clock level) at the contract
sampling phase: the stable part of a ``clock`` rising edge.  This monitor uses
Toffee ``SamplingMonitor(RisingEdge(clock))`` so the single ``Execution`` owns
time and the capture path takes **all 256 values, coreid and reset in one
immutable snapshot**.

This is explicitly *not* the DPI call boundary.  The endpoint
``v_difftest_PhyFpRegState`` is not observable here (the registered build does
not define ``DIFFTEST``, Q-CONFIG), so a separate :class:`DpiBoundaryMonitor`
reports the boundary as unavailable instead of inventing calls or arguments.
"""

from __future__ import annotations

from typing import Protocol

from toffee import RisingEdge, SamplingMonitor

from .bundle import CLOCK_PIN, PhyFpRegBundle
from .transactions import (
    DpiBoundaryObservation,
    DpiCall,
    PinSnapshot,
)

DPI_BOUNDARY_UNAVAILABLE = (
    "no v_difftest_PhyFpRegState endpoint recorder was provided and the "
    "registered build recipe defines no DIFFTEST macro, so the DPI call body "
    "is compiled out; call count and actual arguments are unknown (Q-CONFIG/Q-ENV)"
)


class DpiCallRecorder(Protocol):
    """Minimal recorder interface a real/approved DPI endpoint would satisfy."""

    def calls_at_edge(self, tick: int) -> tuple[DpiCall, ...]:
        ...


class PhyFpRegMonitor:
    """Captures one immutable input snapshot per rising clock edge."""

    def __init__(self, bundle: PhyFpRegBundle) -> None:
        self._bundle = bundle
        self._sampling = SamplingMonitor(
            RisingEdge(bundle.pins[CLOCK_PIN]),
            capture=self._capture,
        )

    @property
    def sampling_monitor(self) -> SamplingMonitor:
        return self._sampling

    def _capture(self, event) -> PinSnapshot:
        snapshot = self._bundle.read_inputs()
        return PinSnapshot(
            sequence=int(event.event_id),
            tick=int(event.tick),
            clock=int(snapshot["clock"]),
            reset=int(snapshot["reset"]),
            values=tuple(snapshot["bits"]),
            coreid=int(snapshot["coreid"]),
        )

    async def next_edge(self) -> PinSnapshot:
        """Wait for the next rising edge and return its full snapshot."""

        transfer = await self._sampling.recv()
        return transfer.value


class DpiBoundaryMonitor:
    """Reports the DPI boundary honestly.

    With no approved recorder this class always returns ``present=False``.
    A recorder may only be supplied when the environment owner confirms the
    endpoint/link contract (Q-ENV) and the build really contains the call body
    (Q-CONFIG); otherwise using it would fabricate an oracle.
    """

    def __init__(self, recorder: DpiCallRecorder | None = None) -> None:
        self._recorder = recorder

    @property
    def present(self) -> bool:
        return self._recorder is not None

    def observe(self, tick: int) -> DpiBoundaryObservation:
        if self._recorder is None:
            return DpiBoundaryObservation(
                present=False,
                calls=None,
                reason=DPI_BOUNDARY_UNAVAILABLE,
            )
        calls = tuple(self._recorder.calls_at_edge(tick))
        return DpiBoundaryObservation(present=True, calls=calls, reason="recorded")
