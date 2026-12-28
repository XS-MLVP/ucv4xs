"""Rising-edge full-port sampling for MbistPipeFrontend."""

from toffee import RisingEdge, SamplingMonitor

from .bundle import PinSnapshot, PortBinding


class PortMonitor:
    """Capture every input/output pin on each rising clock edge."""

    def __init__(
        self,
        binding: PortBinding,
        *,
        clock_source=None,
        capacity: int = 4096,
    ):
        self.binding = binding
        self._edge_index = 0
        self.monitor = SamplingMonitor(
            RisingEdge(binding.clock_pin if clock_source is None else clock_source),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event) -> PinSnapshot:
        # XEvent.tick is an expanding simulator tick and may increase by two
        # for one rising edge. Transaction phase checks use edge ordinal.
        edge = self._edge_index
        self._edge_index += 1
        return self.binding.sample(cycle=edge)

    def start(self, execution):
        return self.monitor.start(execution)

    async def recv(self) -> PinSnapshot:
        observed = await self.monitor.recv()
        return observed.value
