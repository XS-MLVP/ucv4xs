"""Rising-edge full-channel sampler for the IssueQueueVialu bundle.

One ``SamplingMonitor`` captures an immutable snapshot of every declared input
and output field at each rising clock edge.  The environment is the single
consumer of this stream: it updates its independent model from the same
snapshot that later stages use for checking and coverage.
"""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Monitor, RisingEdge, SamplingMonitor


@dataclass(frozen=True)
class CycleSnapshot:
    fields: MappingProxyType
    tick: int

    def __getitem__(self, name):
        return self.fields[name]

    def get(self, name, default=0):
        return self.fields.get(name, default)

    @property
    def valid_num(self):
        return int(self.fields["valid_num"])

    @property
    def can_accept(self):
        return int(self.fields["can_accept"])

    @property
    def deq_valid(self):
        return int(self.fields["deq_valid"])


class IssueQueueMonitor(Monitor):
    def __init__(self, bundle):
        self.bundle = bundle
        self.monitor = SamplingMonitor(
            RisingEdge(bundle.dut.clock),
            capture=self._capture,
            delivery="lossless",
            capacity=256,
        )

    def _capture(self, event):
        values = self.bundle.sample().as_dict()
        return CycleSnapshot(
            fields=MappingProxyType({name: int(value) for name, value in values.items()}),
            tick=int(event.tick),
        )

    def start(self, execution):
        self.monitor.start(execution)
        return self

    async def recv(self):
        return await self.monitor.recv()

    async def recv_snapshot(self):
        return (await self.monitor.recv()).value

    async def aclose(self):
        await self.monitor.aclose()


__all__ = ["CycleSnapshot", "IssueQueueMonitor"]
