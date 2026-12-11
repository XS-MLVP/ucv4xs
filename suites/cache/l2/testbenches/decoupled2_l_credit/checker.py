"""Compare both phases and settle each leaf request at its acceptance edge."""

from toffee import Scoreboard

from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import CycleStimulus, Observation, Request, RequestLedger, WindowExpectation


class CreditChecker:
    """Caller expectations come from the planned history, outside this checker."""

    def __init__(self):
        self._scoreboard = Scoreboard("decoupled2_l_credit.window")
        self._pending: Request | None = None
        self.offered: set[int] = set()
        self.accepted: set[int] = set()
        self.completed: set[int] = set()
        self.cancelled: set[int] = set()

    def validate_offer(self, request: Request | None, *, reset: bool) -> None:
        if reset and request is not None:
            raise ValueError("a request must be offered outside reset")
        if request is None:
            if self._pending is not None:
                raise ValueError(f"held request UID {self._pending.uid} disappeared")
        elif self._pending is not None:
            if request != self._pending:
                raise ValueError(f"held request UID {self._pending.uid} changed")
        elif request.uid in self.offered:
            raise ValueError(f"request UID {request.uid} was already offered")

    def compare(
        self,
        actual: Observation,
        stimulus: CycleStimulus,
        expected: WindowExpectation,
        *,
        reset: bool,
    ) -> set[str]:
        pre, post = actual.before, actual.after
        request = stimulus.request
        uid = request.uid if request else None
        fields = request.fields if request else ()
        for sample in (pre, post):
            self._scoreboard.check(
                expected=(stimulus.state, stimulus.credit, request is not None, fields, uid),
                actual=(sample.state, sample.lcrdv, sample.valid, sample.fields, actual.request_uid),
            )
        self._scoreboard.check(expected=reset, actual=post.reset)
        if actual.phase == "edge":
            self._scoreboard.check(expected=reset, actual=pre.reset)

        ready = pre.ready if actual.phase == "edge" else post.ready
        self._scoreboard.check(
            expected={"ready": expected.ready, "flitpend": expected.pending, "flitv": expected.valid},
            actual={"ready": ready, "flitpend": post.flitpend, "flitv": post.flitv},
        )
        if expected.flit is not None:
            self._scoreboard.check(expected={"flit": expected.flit}, actual={"flit": post.flit})

        if actual.phase == "assert":
            if self._pending is not None:
                self.cancelled.add(self._pending.uid)
                self._pending = None
            return {"CK-RESET"}
        if actual.phase == "release" or reset:
            return {"CK-RESET"}

        if request is not None and self._pending is None:
            self.offered.add(request.uid)
            self._pending = request
        if actual.accepted:
            if not post.flitv or expected.flit is None:
                raise AssertionError(f"accepted UID {uid} needs a checked flit on edge {actual.edge}")
            self.accepted.add(uid)
            self.completed.add(uid)
            self._pending = None
            return {"CK-READY", "CK-FLIT"}
        return {"CK-READY"} if request is not None else set()

    def finish(self) -> RequestLedger:
        """Settle the finite plan and freeze the actual producer UID records."""
        outstanding = self.offered - self.completed - self.cancelled
        if outstanding:
            raise AssertionError(f"unfinished request UIDs: {sorted(outstanding)}")
        self._scoreboard.check(expected=self.accepted, actual=self.completed)
        return RequestLedger(
            offered=frozenset(self.offered),
            accepted=frozenset(self.accepted),
            completed=frozenset(self.completed),
            cancelled=frozenset(self.cancelled),
        )
