"""Candidate leaf comparisons and actual-event completion accounting."""

from dataclasses import dataclass

from toffee import Scoreboard

from suites.cache.l2.testbenches.l_credit2_decoupled.coverage import Snapshot
from suites.cache.l2.testbenches.l_credit2_decoupled.model import CAPACITY, Offer, Prediction, ResourceModel, UID
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import FIELD_WIDTHS, OUTPUT_FIELDS


@dataclass(frozen=True)
class CycleResult:
    """One checked rising edge with observed events attributed to source UIDs."""

    cycle: int
    before: Snapshot
    after: Snapshot
    accepted: UID | None = None
    completed: UID | None = None
    zero_removed: UID | None = None
    rejected: UID | None = None
    offered: UID | None = None

    @property
    def flit_driven(self) -> bool:
        return self.before.flit_valid

    @property
    def ingress_eligible(self) -> bool | None:
        inflight = self.before.queue.inflight
        if not self.flit_driven or inflight is None:
            return None
        return not self.before.reset and inflight > 0


class OutstandingTransactions(AssertionError):
    """An offered identity, credit, or unobserved event has no terminal state."""


class CreditChecker:
    """Compare one same-edge image against an input-only model prediction."""

    def __init__(self):
        self.model = ResourceModel()
        self._scoreboard = Scoreboard("lc2d.leaf")
        self.cycle = 0
        self._ledger = {}
        self._pending = set()
        self._unresolved = set()
        self.last_edge = None

    @property
    def ledger(self):
        return tuple(self._ledger.items())

    @property
    def pending(self):
        return tuple(sorted(self._pending))

    def _record(self, uid: UID, status: str):
        self._ledger[uid] = status
        if status in ("offered", "accepted"):
            self._pending.add(uid)
        else:
            self._pending.discard(uid)

    def offer(self, flit, *, probe: bool) -> Offer:
        offer = self.model.offer(flit, probe=probe)
        self._record(offer.uid, "offered")
        return offer

    def _compare(self, label, expected, actual):
        key = f"cycle {self.cycle} {label}"
        self._scoreboard.check(expected={key: expected}, actual={key: actual})

    def check_input(self, snapshot, *, reset, link_state, ready, offer):
        expected = (reset, link_state, ready, offer is not None, 0 if offer is None else offer.flit.word)
        actual = (snapshot.reset, snapshot.link_state, snapshot.ready, snapshot.flit_valid, snapshot.flit_word)
        self._compare("input image (reset, link, ready, flit_valid, word)", expected, actual)

    def _presentation(self, snapshot, state: Prediction, phase):
        head = state.head
        valid = head is not None and head.flit.opcode != 0
        self._compare(f"{phase} CK-DELIVER valid", valid, snapshot.valid)
        if valid:
            label = f"{phase} CK-DELIVER uid={head.uid} fields"
            expected = dict(zip(OUTPUT_FIELDS, head.flit.fields, strict=True))
            actual = None if snapshot.fields is None else dict(
                zip(OUTPUT_FIELDS, snapshot.fields, strict=True)
            )
            self._compare(label, expected, actual)
        elif head is not None:
            self._compare(f"{phase} CK-ZERO head opcode", 0, snapshot.raw_opcode)
        self._compare(f"{phase} CK-GRANT registered", state.issued, snapshot.grant)
        self._compare(f"{phase} CK-RECLAIM credit settled", state.credits == 0, snapshot.reclaim)
        internal = snapshot.queue
        for name, expected in (
            ("count", len(state.queue)),
            ("head_valid", head is not None),
            ("inflight", state.credits),
            ("pool", CAPACITY - state.credits),
        ):
            observed = getattr(internal, name)
            if observed is not None:
                self._compare(f"{phase} CK-CAPACITY {name}", expected, observed)

    def asynchronous(self, snapshot, *, assertion: bool):
        if assertion:
            self._presentation(snapshot, Prediction(0, (), False), "async reset")
            for entry in self.model.state.queue:
                if entry.uid in self._pending:
                    self._record(entry.uid, "cancelled")
            self.model.reset()
        else:
            self._presentation(snapshot, self.model.state, "settled without edge")

    @staticmethod
    def _ram_word(offer):
        """Pack frozen fields in the separate RAM concatenation order."""
        word = 0
        for (_, width), value in zip(FIELD_WIDTHS, offer.flit.fields, strict=True):
            word = (word << width) | value
        return word

    def _events(self, before, after, expected):
        at, updated = before.queue, after.queue
        write_expected = expected.accepted is not None
        read_expected = expected.removed is not None
        for name, occurs in (
            ("accept", write_expected),
            ("request", write_expected),
            ("write", write_expected),
            ("read", read_expected),
        ):
            observed = getattr(at, name)
            if observed is not None:
                self._compare(f"pre-edge CK-FIFO {name}", occurs, observed)
        if expected.accepted is not None and at.write_data is not None:
            self._compare(
                "pre-edge CK-ACCEPT RAM write data",
                self._ram_word(expected.accepted),
                at.write_data,
            )
        for address, advances in (("write_address", write_expected), ("read_address", read_expected)):
            old, new = getattr(at, address), getattr(updated, address)
            if old is not None and new is not None:
                self._compare(
                    f"CK-FIFO {address} advance",
                    (old + int(advances)) % CAPACITY,
                    new,
                )

    def edge(self, before, after, offer, *, reset, ready, link_state):
        self.cycle += 1
        offered = None if offer is None else offer.uid
        self.last_edge = CycleResult(self.cycle, before, after, offered=offered)
        self._presentation(before, self.model.state, "pre-edge")
        if reset:
            self._presentation(after, self.model.state, "reset hold")
            self._events(before, after, self.model.state)
            return self.last_edge

        expected = self.model.predict(offer, ready=ready, link_state=link_state)
        at = before.queue
        accepted = completed = zero_removed = rejected = None
        if offer is not None:
            uid = offer.uid
            if expected.accepted is not None:
                if at.accept == at.request == at.write == 1:
                    accepted = uid
                    self._record(uid, "accepted")
                if accepted is None or at.write_data is None:
                    self._unresolved.add((uid, "accept/write/data"))
            elif at.accept == at.request == at.write == 0:
                rejected = uid
                self._record(uid, "rejected")
            else:
                self._unresolved.add((uid, "rejected offer"))

        # Record independent acceptance before output comparison.  A presentation
        # mismatch raises, but the accepted identity remains outstanding.
        self._presentation(after, expected, "post-edge")
        self._events(before, after, expected)
        if expected.removed is not None:
            uid = expected.removed.uid
            if before.valid and before.ready:
                completed = uid
                self._record(uid, "completed")
            elif at.head_valid == at.read == 1 and before.raw_opcode == 0:
                zero_removed = uid
                self._record(uid, "zero-removed")
            else:
                self._unresolved.add((uid, "zero removal"))
        self.model.state = expected
        self.last_edge = CycleResult(
            self.cycle,
            before,
            after,
            accepted=accepted,
            completed=completed,
            zero_removed=zero_removed,
            rejected=rejected,
            offered=offered,
        )
        return self.last_edge

    def require_drained(self):
        if self._pending or self._unresolved or self.model.state.queue:
            raise OutstandingTransactions(
                f"cycle {self.cycle} data outstanding {self.pending}, "
                f"unresolved observations {sorted(self._unresolved)}, "
                f"predicted queue {[entry.uid for entry in self.model.state.queue]}"
            )

    def require_finished(self):
        self.require_drained()
        if self.model.state.credits:
            raise OutstandingTransactions(
                f"cycle {self.cycle} has {self.model.state.credits} unused source credits"
            )
