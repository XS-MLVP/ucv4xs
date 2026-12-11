"""Capture all leaf channels together at explicit settled checkpoints."""

from types import MappingProxyType

from toffee import CombStable, SamplingMonitor

from suites.cache.l2.testbenches.stash_prefetcher.coverage import Edge
from .bundle import TX_WIDTHS


class LeafMonitor(SamplingMonitor):
    """Capture immutable values on native combinational-settled events."""

    def __init__(self, ports):
        self._ports = ports
        self._cycle = None
        super().__init__(CombStable(), capture=self._capture, capacity=2)

    def arm_checkpoint(self, cycle):
        if self._cycle is not None:
            raise RuntimeError("previous sampling checkpoint is still pending")
        self._cycle = cycle

    def _capture(self, event):
        cycle, self._cycle = self._cycle, None
        if cycle is None:
            raise RuntimeError(f"unrequested sampling checkpoint at tick {event.tick}")
        read = self._ports.read
        tx = None
        if read("tx_valid"):
            tx = MappingProxyType({field: read(field) for field in TX_WIDTHS})
        return Edge(
            cycle=cycle,
            reset=bool(read("reset")),
            hint_valid=bool(read("hint_valid")),
            hint_enable=bool(read("hint_enable")),
            hint_addr=read("hint_addr"),
            tx_ready=bool(read("tx_ready")),
            tx=tx,
            rsp_valid=bool(read("rsp_valid")),
            rsp_ready=bool(read("rsp_ready")),
            rsp_id=read("rsp_id"),
        )
