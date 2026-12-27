"""Compare coherent Queue snapshots and settle each verification UID."""

from toffee import Scoreboard

from suites.cache.l2.testbenches.queue.model import CAPACITY, ExpectedEdge
from suites.cache.l2.testbenches.queue.transactions import Offer, QueueSnapshot


def payload(item: Offer | None):
    return item.payload if item is not None else None


class QueueMismatch(AssertionError):
    """A checked Queue observation or completion obligation disagreed."""


class QueueChecker:
    def __init__(self):
        self._scoreboard = Scoreboard("queue")
        self.offered: set[int] = set()
        self.accepted: set[int] = set()
        self.rejected: set[int] = set()
        self.delivered: list[int] = []
        self.cancelled: set[int] = set()
        self._pending: dict[int, Offer] = {}
        self.actual_transfers = 0

    @property
    def completed(self) -> tuple[int, ...]:
        return tuple(self.delivered)

    @property
    def outstanding(self) -> frozenset[int]:
        return frozenset(self._pending)

    def require_fresh(self, offer: Offer | None) -> None:
        if offer is not None and offer.uid in self.offered:
            raise ValueError(f"Queue proposal UID already used: {offer.uid}")

    def compare(self, point, *, expected, actual) -> None:
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except AssertionError as exc:
            raise QueueMismatch(
                f"{point}: expected {expected!r}, observed {actual!r}"
            ) from exc

    def check_edge(
        self,
        cycle,
        command,
        ready,
        reset,
        before,
        after,
        expected,
        *,
        idle_payload=None,
    ):
        """Check old head, actual transfer, and settled post-edge head."""
        actual_transfer = before.transfer is not None
        inputs = (
            reset,
            ready,
            payload(command),
            command.extras if command is not None else None,
        )
        for phase, snapshot, head in (
            ("pre-edge", before, expected.before),
            ("post-edge", after, expected.after),
        ):
            self.compare(
                f"cycle {cycle} {phase} controls/payload",
                expected=inputs,
                actual=(
                    snapshot.reset,
                    snapshot.ready,
                    snapshot.enq,
                    snapshot.extras,
                ),
            )
            if idle_payload is not None:
                self.compare(
                    f"cycle {cycle} {phase} idle input",
                    expected=idle_payload,
                    actual=snapshot.raw_enq,
                )
            self.compare(
                f"cycle {cycle} {phase} head",
                expected=payload(head),
                actual=snapshot.head,
            )
        self.compare(
            f"cycle {cycle} dequeue",
            expected=payload(expected.completed),
            actual=before.transfer,
        )
        self._record(command, expected)
        if actual_transfer:
            self.actual_transfers += 1

    def _record(self, offer: Offer | None, expected: ExpectedEdge) -> None:
        """Validate one UID transition atomically, then update the ledger."""
        accepted = expected.accepted
        rejected = expected.rejected
        completed = expected.completed
        launched = accepted if accepted is not None else rejected

        if offer is None:
            if launched is not None:
                raise QueueMismatch(
                    "Queue classification requires a launched proposal"
                )
        else:
            if (accepted is None) == (rejected is None):
                raise QueueMismatch(
                    "Queue edge must accept or reject exactly the launched proposal"
                )
            if offer.uid in self.offered:
                raise QueueMismatch(f"duplicate Queue proposal UID {offer.uid}")
            if (accepted is not None and accepted != offer) or (
                rejected is not None and rejected != offer
            ):
                raise QueueMismatch(
                    f"Queue classification UID/payload disagrees with proposal {offer.uid}"
                )
            if accepted is offer and expected.before == offer:
                raise QueueMismatch(
                    "a just-launched proposal cannot also be completed "
                    "on the same edge"
                )

        if completed is not None:
            if expected.before is None or completed != expected.before:
                raise QueueMismatch(
                    f"Queue completion {completed.uid} is not the pre-edge head"
                )
            pending = self._pending.get(completed.uid)
            if pending is None:
                raise QueueMismatch(
                    f"unexpected or duplicate Queue completion for UID {completed.uid}"
                )
            if pending != completed:
                raise QueueMismatch(
                    f"Queue completion payload disagrees with accepted UID {completed.uid}"
                )

        if type(expected.occupancy) is not int or not 0 <= expected.occupancy <= CAPACITY:
            raise QueueMismatch(
                f"Queue expected occupancy is outside 0..{CAPACITY}: "
                f"{expected.occupancy!r}"
            )
        if expected.occupancy != len(self._pending):
            raise QueueMismatch(
                "stale expected occupancy: "
                f"{expected.occupancy} versus checker pending {len(self._pending)}"
            )
        pending_head = next(iter(self._pending.values()), None)
        if expected.before is not pending_head:
            raise QueueMismatch(
                "stale expected pre-edge head disagrees with checker pending order"
            )

        pending_after = dict(self._pending)
        if completed is not None:
            del pending_after[completed.uid]
        if accepted is not None:
            pending_after[accepted.uid] = accepted
        expected_after_occupancy = (
            expected.occupancy
            - (1 if completed is not None else 0)
            + (1 if accepted is not None else 0)
        )
        if not 0 <= expected_after_occupancy <= CAPACITY:
            raise QueueMismatch(
                f"Queue post-edge occupancy is outside 0..{CAPACITY}: "
                f"{expected_after_occupancy}"
            )
        if len(pending_after) != expected_after_occupancy:
            raise QueueMismatch(
                "Queue expected post-edge occupancy disagrees with pending ledger"
            )
        expected_after_head = next(iter(pending_after.values()), None)
        if expected.after != expected_after_head:
            raise QueueMismatch(
                "Queue expected post-edge head disagrees with pending ledger"
            )

        if offer is not None:
            self.offered.add(offer.uid)
        if rejected is not None:
            self.rejected.add(rejected.uid)
        if completed is not None:
            del self._pending[completed.uid]
            self.delivered.append(completed.uid)
        if accepted is not None:
            self.accepted.add(accepted.uid)
            self._pending[accepted.uid] = accepted

    def check_reset(
        self, before: QueueSnapshot, after: QueueSnapshot, *, asserted, head
    ):
        self.compare(
            "before reset transition",
            expected=(not asserted, payload(head)),
            actual=(before.reset, before.head),
        )
        self.compare(
            "after reset transition",
            expected=(asserted, None, False, None),
            actual=(after.reset, after.head, after.ready, after.enq),
        )

    def cancel(self, uids: tuple[int, ...]) -> None:
        self.compare(
            "reset cancellation UID uniqueness",
            expected=len(uids),
            actual=len(set(uids)),
        )
        self.compare(
            "repeated reset cancellation UIDs",
            expected=set(),
            actual=set(uids) & self.cancelled,
        )
        self.compare(
            "reset cancellation UIDs",
            expected=set(self._pending),
            actual=set(uids),
        )
        self.cancelled.update(uids)
        self._pending.clear()

    def finish(self, outstanding: tuple[int, ...]) -> None:
        self.compare(
            "model/checker outstanding UIDs",
            expected=set(outstanding),
            actual=set(self._pending),
        )
        if self._pending:
            raise QueueMismatch(
                f"unsettled Queue UIDs: {sorted(self._pending)}"
            )
        self.compare(
            "accepted/rejected UID disjointness",
            expected=set(),
            actual=self.accepted & self.rejected,
        )
        self.compare(
            "classified proposal UIDs",
            expected=self.offered,
            actual=self.accepted | self.rejected,
        )
        self.compare(
            "delivered/cancelled UID disjointness",
            expected=set(),
            actual=set(self.delivered) & self.cancelled,
        )
        self.compare(
            "rejected/terminal UID disjointness",
            expected=set(),
            actual=self.rejected & (set(self.delivered) | self.cancelled),
        )
        self.compare(
            "terminal accepted UIDs",
            expected=self.accepted,
            actual=set(self.delivered) | self.cancelled,
        )
        self.compare(
            "unique completed UIDs",
            expected=len(self.delivered),
            actual=len(set(self.delivered)),
        )
        self.compare(
            "public transfer count",
            expected=len(self.delivered),
            actual=self.actual_transfers,
        )
