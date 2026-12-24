"""Per-edge output sampler for the IssuePipeVstd environment.

Reuse note (package-layout / ut_environment): Toffee ``SamplingMonitor`` is the
preferred passive monitor, but its subscription keeps clock work armed for the
whole ``Execution`` lifetime, which would advance this DUT's single clock
independently of the env's awaited edge.  This env needs deterministic,
request/response-anchored cycle control and a single advancer, so it samples all
output bundles synchronously and immutably at the exact ``posedge`` the env just
awaited (no hidden advance) and hands the same snapshot to the checker and to
functional coverage.  The deviation and reason are recorded here rather than
mixing a second clock driver into the environment.
"""

from collections import deque
from typing import Any, Deque, Dict

__all__ = ["EdgeMonitor"]


class EdgeMonitor:
    def __init__(self, ports: Any, history: int = 64) -> None:
        self.ports = ports
        self.latest: Dict[str, Any] | None = None
        self.samples = 0
        self.history: Deque[Dict[str, Any]] = deque(maxlen=history)

    def capture(self) -> Dict[str, Any]:
        """Capture an immutable all-channel snapshot at the current edge.

        ``Bundle.sample`` returns an immutable ``BundleValue``; a single call per
        edge gives a same-edge snapshot of every output channel.  The snapshot is
        shared by the checker and any consumer, never re-read from the live DUT.
        """
        snapshot = self.ports.sample_outputs()
        self.latest = snapshot
        self.samples += 1
        self.history.append(snapshot)
        return snapshot

    def channel(self, name: str) -> Any:
        if self.latest is None:
            raise RuntimeError("no output snapshot captured yet")
        return self.latest[name]

    def clear(self) -> None:
        self.latest = None
        self.history.clear()
        self.samples = 0
