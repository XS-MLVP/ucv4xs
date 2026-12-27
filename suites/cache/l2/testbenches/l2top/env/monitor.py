"""Capture immutable seven-lane samples at the first stable window and rising edge."""

from types import MappingProxyType

from toffee import RisingEdge, SamplingMonitor

from suites.cache.l2.testbenches.l2top.coverage import IrqWindow


class IrqMonitor:
    def __init__(self, bundle, clock_signal):
        self._bundle = bundle
        self.edge = 0
        self.drive_edge = 0
        self.rising = SamplingMonitor(RisingEdge(clock_signal), capture=self._on_edge)

    def capture(self):
        inputs, outputs, input_widths, output_widths = self._bundle.snapshot()
        # The native fixture establishes one ordinary reset epoch per DUT.
        return IrqWindow(
            inputs, outputs, epoch=0, edge=self.edge, drive_edge=self.drive_edge,
            input_widths=input_widths, output_widths=output_widths,
        )

    def _on_edge(self, _event):
        self.edge += 1
        return self.capture()

    async def hold_one_edge(self):
        return (await self.rising.recv()).value



class ColdMonitor:
    """Freeze all lanes after low-phase settle and associate exactly one rising edge."""

    def __init__(self, bundle, clock):
        self.bundle = bundle
        self.clock = clock
        self.count = 0
        self.rising = SamplingMonitor(RisingEdge(clock), capture=self._edge)

    def _edge(self, _event):
        self.count += 1
        return self.count

    async def sample(self, cycle):
        assert int(self.clock.value) == 0, "cold Get needs a low-phase snapshot"
        sample = MappingProxyType({k: int(v) for k, v in self.bundle.snapshot.sample().items()})
        assert (await self.rising.recv()).value == cycle, "lost or extra rising edge"
        return sample
