"""Same-observation output sampling for the IssueQueueVialu_1 DUT."""

from __future__ import annotations

from suites.backend.vec_region.testbenches.iq_vialu_1.transactions import CycleSnapshot, SignalSnapshot


class IssueQueueMonitor:
    """Capture every output channel at one combinational observation point."""

    def __init__(self, ports):
        self.ports = ports

    @staticmethod
    def _capture(bundle) -> SignalSnapshot:
        return SignalSnapshot(
            {name: int(node.value) for name, node in bundle.items()}
        )

    def sample(self) -> CycleSnapshot:
        issue = self._capture(self.ports.issue)
        busy_vp = self._capture(self.ports.busy_out["vpWbFuBusyTable"])
        busy_v0 = self._capture(self.ports.busy_out["v0WbFuBusyTable"])
        busy_out = SignalSnapshot(
            {f"vp._{name}": value for name, value in busy_vp.values.items()}
            | {f"v0._{name}": value for name, value in busy_v0.values.items()}
        )
        status = self._capture(self.ports.status)
        return CycleSnapshot(issue=issue, busy_out=busy_out, status=status)
