"""Queue predictions from the command history and the inferred leaf contract.

The FIFO is an ordered list of proposal identities with a capacity of four.
The rules are Q-EMPTY, Q-FULL, Q-MIDDLE, Q-FIFO and Q-RESET in the design spec.
This model describes externally observable leaf behavior using command history.
OPEN-001 still limits production permissions, field semantics and integration.
"""

from collections import deque
from dataclasses import dataclass

from suites.cache.l2.testbenches.queue.transactions import Offer


CAPACITY = 4


@dataclass(frozen=True)
class ExpectedEdge:
    before: Offer | None
    after: Offer | None
    accepted: Offer | None
    rejected: Offer | None
    completed: Offer | None
    occupancy: int


class QueueModel:
    def __init__(self):
        self._entries: deque[Offer] = deque()
        self.reset = False
        self.epoch = 0

    @property
    def occupancy(self) -> int:
        return len(self._entries)

    @property
    def head(self) -> Offer | None:
        return self._entries[0] if self._entries else None

    @property
    def outstanding(self) -> tuple[int, ...]:
        return tuple(item.uid for item in self._entries)

    def predict(self, offer: Offer | None, *, ready: bool) -> ExpectedEdge:
        before = self.head
        if self.reset:
            return ExpectedEdge(None, None, None, offer, None, 0)

        # Capacity belongs to the pre-edge state. The consumer takes the old
        # head; freeing a slot cannot grant a simultaneous full-queue offer.
        accepted = offer if self.occupancy < CAPACITY else None
        rejected = None if accepted else offer
        completed = before if ready else None
        if completed:
            after = self._entries[1] if self.occupancy > 1 else accepted
        else:
            after = before or accepted
        return ExpectedEdge(before, after, accepted, rejected, completed, self.occupancy)

    def commit(self, expected: ExpectedEdge) -> None:
        if expected.completed is not None:
            self._entries.popleft()
        if expected.accepted is not None:
            self._entries.append(expected.accepted)

    def set_reset(self, asserted: bool) -> tuple[int, ...]:
        self.reset = asserted
        if asserted:
            cancelled = self.outstanding
            self._entries.clear()
            self.epoch += 1
            return cancelled
        return ()
