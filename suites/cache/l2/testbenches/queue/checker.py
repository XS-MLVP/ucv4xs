"""Compare coherent Queue snapshots and settle each verification UID."""

from toffee import Scoreboard

from suites.cache.l2.testbenches.queue.model import ExpectedEdge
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
        self._pending: set[int] = set()
        self.actual_transfers = 0

    def require_fresh(self, offer: Offer | None) -> None:
        if offer is not None and offer.uid in self.offered:
            raise ValueError(f"Queue proposal UID already used: {offer.uid}")

    def compare(self, point, *, expected, actual) -> None:
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except AssertionError as exc:
            raise QueueMismatch(f"{point}: expected {expected!r}, observed {actual!r}") from exc

    def check_edge(self, cycle, command, ready, reset, before, after, expected, *, idle_payload=None):
        """Check the old head, real transfer and first settled next head."""
        if before.transfer is not None:
            self.actual_transfers += 1
        inputs = (reset, ready, payload(command), command.extras if command else None)
        for phase, snapshot, head in (
            ("pre-edge", before, expected.before),
            ("post-edge", after, expected.after),
        ):
            self.compare(f"cycle {cycle} {phase} controls/payload", expected=inputs,
                         actual=(snapshot.reset, snapshot.ready, snapshot.enq, snapshot.extras))
            if idle_payload is not None:
                self.compare(f"cycle {cycle} {phase} idle input", expected=idle_payload,
                             actual=snapshot.raw_enq)
            self.compare(f"cycle {cycle} {phase} head", expected=payload(head),
                         actual=snapshot.head)
        self.compare(f"cycle {cycle} dequeue", expected=payload(expected.completed),
                     actual=before.transfer)
        self._record(command, expected)

    def _record(self, offer: Offer | None, expected: ExpectedEdge) -> None:
        if offer is not None:
            self.offered.add(offer.uid)
        if expected.rejected is not None:
            self.rejected.add(expected.rejected.uid)
        if expected.completed is not None:
            uid = expected.completed.uid
            if uid not in self._pending:
                raise QueueMismatch(f"unexpected or duplicate Queue completion for UID {uid}")
            self._pending.remove(uid)
            self.delivered.append(uid)
        if expected.accepted is not None:
            uid = expected.accepted.uid
            self.accepted.add(uid)
            self._pending.add(uid)

    def check_reset(self, before: QueueSnapshot, after: QueueSnapshot, *, asserted, head):
        self.compare("before reset transition", expected=(not asserted, payload(head)),
                     actual=(before.reset, before.head))
        self.compare("after reset transition", expected=(asserted, None, False, None),
                     actual=(after.reset, after.head, after.ready, after.enq))

    def cancel(self, uids: tuple[int, ...]) -> None:
        self.compare("reset cancellation UIDs", expected=self._pending, actual=set(uids))
        self.cancelled.update(uids)
        self._pending.clear()

    def finish(self, outstanding: tuple[int, ...]) -> None:
        self.compare("model/checker outstanding UIDs", expected=set(outstanding),
                     actual=self._pending)
        if self._pending:
            raise QueueMismatch(f"unsettled Queue UIDs: {sorted(self._pending)}")
        self.compare("classified proposal UIDs", expected=self.offered,
                     actual=self.accepted | self.rejected)
        self.compare("terminal accepted UIDs", expected=self.accepted,
                     actual=set(self.delivered) | self.cancelled)
        self.compare("public transfer count", expected=len(self.delivered),
                     actual=self.actual_transfers)
