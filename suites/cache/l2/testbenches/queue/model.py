"""Independent Queue4_PrefetchTrain predictions for DefaultConfig.

This reference model applies to the fixed DefaultConfig leaf top
``Queue4_PrefetchTrain`` (no runtime parameterization). It consumes only issued
``Offer`` history, the reset level, and the candidate capacity/order rules in
the verification specification. DUT outputs, internal pointers, and RAM
contents never enter prediction or state updates.

A test-assigned UID identifies one launch attempt. Queue entries are ordered by
submission, never by physical slot or numeric UID. Each logical entry retains
the raw five-field 95-bit payload (32 + 10 + 1 + 8 + 44); the 11 extra input
fields remain input provenance only and never affect capacity or order. All
candidate behavior remains ``inferred``/``open`` until an independent source is
provided.
"""

from collections import deque
from dataclasses import dataclass

from suites.cache.l2.testbenches.queue.transactions import Offer


CONFIG = "DefaultConfig"
TOP = "Queue4_PrefetchTrain"
CAPACITY = 4
PAYLOAD_BITS = 95


@dataclass(frozen=True)
class ExpectedEdge:
    before: Offer | None
    after: Offer | None
    accepted: Offer | None
    rejected: Offer | None
    completed: Offer | None
    occupancy: int


class QueueModel:
    """Input-history FIFO with explicit per-UID lifecycle ledgers."""

    def __init__(self):
        self._entries: deque[Offer] = deque()
        self._offered: list[int] = []
        self._accepted: list[int] = []
        self._rejected: list[int] = []
        self._completed: list[int] = []
        self._cancelled: list[int] = []
        self._seen_uids: set[int] = set()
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

    @property
    def offered(self) -> tuple[int, ...]:
        return tuple(self._offered)

    @property
    def accepted(self) -> tuple[int, ...]:
        return tuple(self._accepted)

    @property
    def rejected(self) -> tuple[int, ...]:
        return tuple(self._rejected)

    @property
    def completed(self) -> tuple[int, ...]:
        return tuple(self._completed)

    @property
    def cancelled(self) -> tuple[int, ...]:
        return tuple(self._cancelled)

    def predict(self, offer: Offer | None, *, ready: bool) -> ExpectedEdge:
        if offer is not None and not isinstance(offer, Offer):
            raise TypeError("Queue model requires an Offer or None")
        if type(ready) is not bool:
            raise ValueError("Queue model ready must be a bool")
        before = self.head
        if self.reset:
            return ExpectedEdge(None, None, None, offer, None, 0)

        # Capacity belongs to the pre-edge state. A same-edge dequeue does not
        # create capacity for the proposal sampled on that same edge.
        accepted = offer if self.occupancy < CAPACITY else None
        rejected = None if accepted is not None else offer
        completed = before if ready else None
        if completed is not None:
            after = self._entries[1] if self.occupancy > 1 else accepted
        else:
            after = before if before is not None else accepted
        return ExpectedEdge(
            before,
            after,
            accepted,
            rejected,
            completed,
            self.occupancy,
        )

    def commit(self, expected: ExpectedEdge) -> None:
        """Advance history only for an edge matching the current state."""
        if not isinstance(expected, ExpectedEdge):
            raise TypeError("Queue model commit requires an ExpectedEdge")
        items = (
            expected.before,
            expected.after,
            expected.accepted,
            expected.rejected,
            expected.completed,
        )
        if any(item is not None and not isinstance(item, Offer) for item in items):
            raise TypeError("Queue expected edge entries must be Offer or None")
        if expected.accepted is not None and expected.rejected is not None:
            raise ValueError("Queue expected edge cannot both accept and reject")
        if expected.occupancy != self.occupancy:
            raise ValueError("Queue expected edge has stale occupancy")
        if expected.before is not self.head:
            raise ValueError("Queue expected edge has a stale pre-edge head")

        launched = (
            expected.accepted
            if expected.accepted is not None
            else expected.rejected
        )
        if launched is not None and launched.uid in self._seen_uids:
            raise ValueError(
                f"Queue proposal UID already committed: {launched.uid}"
            )

        if self.reset:
            if (
                expected.before is not None
                or expected.completed is not None
                or expected.after is not None
                or expected.accepted is not None
            ):
                raise ValueError("Queue reset edge must reject without side effects")
        else:
            if self.occupancy >= CAPACITY and expected.accepted is not None:
                raise ValueError("Queue model cannot accept a proposal while full")
            if self.occupancy < CAPACITY and expected.rejected is not None:
                raise ValueError("Queue model cannot reject a proposal with capacity")
            if expected.completed is not None and expected.completed is not self.head:
                raise ValueError("Queue completion must be the pre-edge head")

        remaining = deque(self._entries)
        if expected.completed is not None:
            remaining.popleft()
        if expected.accepted is not None:
            remaining.append(expected.accepted)
        expected_after = remaining[0] if remaining else None
        if expected.after != expected_after:
            raise ValueError("Queue expected post-edge head is inconsistent")

        if launched is not None:
            self._seen_uids.add(launched.uid)
            self._offered.append(launched.uid)
        if expected.rejected is not None:
            self._rejected.append(expected.rejected.uid)
        if expected.completed is not None:
            self._entries.popleft()
            self._completed.append(expected.completed.uid)
        if expected.accepted is not None:
            self._entries.append(expected.accepted)
            self._accepted.append(expected.accepted.uid)

    def set_reset(self, asserted: bool) -> tuple[int, ...]:
        if type(asserted) is not bool:
            raise ValueError("Queue reset level must be a bool")
        if asserted:
            if self.reset:
                return ()
            self.reset = True
            cancelled = self.outstanding
            self._entries.clear()
            self._cancelled.extend(cancelled)
            self.epoch += 1
            return cancelled
        self.reset = False
        return ()
