"""Same-edge output monitor for the IssueQueueFaluFmulFdiv_1 environment.

The environment is the single clock advancer.  The deq port has no ready, so a
micro-op is issued at the posedge where ``out_deq_0_valid`` is high just before
the edge.  ``sample_deq`` therefore records that combinational deq view at the
pre-edge phase; that is the transaction the DUT consumes on the edge.  The full
``sample`` below keeps the post-edge registered status/busy view used by
``current()`` and never re-records deq events (which would double count).

Toffee ``SamplingMonitor`` is a lossless queue with its own consumer; for this
DUT the response stream is consumed by exactly one component (the checker/receive
path), so a bounded history here keeps the single-consumer contract while still
recording every deq event in order.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class OutputSnapshot:
    """One edge-aligned observation of every output channel."""

    cycle: int
    deq: Mapping[str, Any]
    status: Mapping[str, Any]
    busy: Mapping[str, Any]

    @property
    def deq_valid(self) -> bool:
        return bool(self.deq["valid"])

    @property
    def valid_num(self) -> int:
        return int(self.status["validNum"])

    @property
    def can_accept(self) -> int:
        return int(self.status["canAccept"])


class OutputMonitor:
    """Bounded, ordered history of output snapshots from the real DUT."""

    def __init__(self, bundles: Mapping[str, Any], *, history: int = 8192) -> None:
        self.bundles = bundles
        self.latest: OutputSnapshot | None = None
        self.deq_events: deque[OutputSnapshot] = deque()
        self._history: deque[OutputSnapshot] = deque(maxlen=history)
        self.sampled_edges = 0

    def sample_deq(self, cycle: int) -> OutputSnapshot:
        """Sample the combinational deq view just before an issuing edge.

        A transaction is issued exactly on the posedge for which this view shows
        ``valid=1``; recording it here captures same-cycle wakeup-driven issues
        even though ``valid`` is deasserted by the registered ``issued`` bit
        right after the edge.
        """
        snapshot = OutputSnapshot(
            cycle=cycle,
            deq=self.bundles["deq"].sample().as_dict(),
            status=self.bundles["status"].sample().as_dict(),
            busy=self.bundles["busy_out"].sample().as_dict(),
        )
        if snapshot.deq_valid:
            self.deq_events.append(snapshot)
        return snapshot

    def sample(self, cycle: int) -> OutputSnapshot:
        """Take the post-edge registered snapshot used by ``current()``."""
        snapshot = OutputSnapshot(
            cycle=cycle,
            deq=self.bundles["deq"].sample().as_dict(),
            status=self.bundles["status"].sample().as_dict(),
            busy=self.bundles["busy_out"].sample().as_dict(),
        )
        self.latest = snapshot
        self._history.append(snapshot)
        self.sampled_edges += 1
        return snapshot

    def pop_deq(self) -> OutputSnapshot | None:
        if not self.deq_events:
            return None
        return self.deq_events.popleft()

    @property
    def pending_deq(self) -> int:
        return len(self.deq_events)

    def status_at(self, cycle: int) -> Mapping[str, Any] | None:
        for snapshot in reversed(self._history):
            if snapshot.cycle == cycle:
                return snapshot.status
        return None

    def history(self) -> tuple[OutputSnapshot, ...]:
        return tuple(self._history)
