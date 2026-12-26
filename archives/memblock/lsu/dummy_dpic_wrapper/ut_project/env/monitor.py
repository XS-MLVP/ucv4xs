"""Input-pin monitor reused from Toffee SamplingMonitor."""

from __future__ import annotations

from toffee import RisingEdge, SamplingMonitor

from transactions import InputEdgeObservation

INPUT_PORT_NAMES = (
    "clock",
    "reset",
    "io_valid",
    "io_bits_valid",
    "io_bits_success",
    "io_bits_coreid",
)


class InputEdgeMonitor(SamplingMonitor):
    """Capture all physical input pins synchronously on each clock rising edge.

    capture returns an immutable BundleValue; no live DUT state is returned and
    the monitor never drives pins. This observes input pins only because the DUT
    has no output ports and the current build has no DPI observation path.
    """

    def __init__(self, ports, clock):
        self._ports = ports
        super().__init__(
            RisingEdge(clock),
            capture=lambda event: ports.sample(),
            delivery="lossless",
            capacity=256,
        )

    async def recv_edge(self) -> InputEdgeObservation:
        transfer = await self.recv()
        return observation_from_transfer(transfer)


def observation_from_transfer(transfer) -> InputEdgeObservation:
    snapshot = transfer.value
    present = set(snapshot.keys())
    if present != set(INPUT_PORT_NAMES):
        raise ValueError(
            "input monitor snapshot shape mismatch: "
            f"expected={sorted(INPUT_PORT_NAMES)}, actual={sorted(present)}"
        )
    event = transfer.event
    phase = event.phase
    phase_name = getattr(phase, "name", str(phase))
    values = {}
    for name in INPUT_PORT_NAMES:
        node = snapshot[name]
        values[name] = node.as_int() if hasattr(node, "as_int") else int(node)
    return InputEdgeObservation(
        tick=int(event.tick),
        phase=str(phase_name),
        **values,
    )
