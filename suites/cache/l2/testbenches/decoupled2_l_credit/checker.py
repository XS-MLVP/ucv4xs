"""Compare observed windows with caller expectations and the reference model.

The caller-supplied ``WindowExpectation`` controls what gets compared (for
example, an invalid-window raw flit may be omitted). The stateful model is an
additional independent check: it derives controls and send classification from
the frozen input history and never reads the observation.
"""

from toffee import Scoreboard

from suites.cache.l2.testbenches.decoupled2_l_credit.model import CreditReferenceModel, ModelResult
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import CycleStimulus, Observation, Request, RequestLedger, WindowExpectation


class CreditChecker:
    """Track local producer obligations and reject observations that break the model."""

    def __init__(self):
        self._scoreboard = Scoreboard("decoupled2_l_credit.window")
        self._model = CreditReferenceModel()
        self._pending: Request | None = None
        self.offered: set[int] = set()
        self.accepted: set[int] = set()
        self.completed: set[int] = set()
        self.cancelled: set[int] = set()

    @property
    def model_state(self):
        """Current software state after the last compared window."""
        return self._model.state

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

    def _predict(
        self,
        actual: Observation,
        stimulus: CycleStimulus,
        *,
        reset: bool,
    ) -> ModelResult:
        if actual.phase == "assert":
            if reset is not True:
                raise AssertionError("reset assertion window requires reset=True")
            return self._model.reset_transition(True)
        if actual.phase == "release":
            if reset is not False:
                raise AssertionError("reset release window requires reset=False")
            return self._model.reset_transition(False)
        return self._model.step(stimulus)

    def _check_declared_against_model(
        self,
        actual: Observation,
        expected: WindowExpectation,
        predicted: WindowExpectation,
    ) -> None:
        where = f"{actual.phase} at edge {actual.edge}"
        if expected.ready != predicted.ready:
            raise AssertionError(
                f"{where}: declared ready {expected.ready} disagrees with reference model {predicted.ready}"
            )
        if expected.pending != predicted.pending:
            raise AssertionError(
                f"{where}: declared flitpend {expected.pending} disagrees with reference model "
                f"{predicted.pending}"
            )
        if expected.valid != predicted.valid:
            raise AssertionError(
                f"{where}: declared flitv {expected.valid} disagrees with reference model {predicted.valid}"
            )
        if expected.flit is not None:
            if predicted.flit is None:
                raise AssertionError(f"{where}: reference model has no known flit for declared comparison")
            if expected.flit != predicted.flit:
                raise AssertionError(
                    f"{where}: declared flit {expected.flit:#x} disagrees with reference model "
                    f"{predicted.flit:#x}"
                )

    def _check_observation_against_model(
        self,
        actual: Observation,
        prediction: ModelResult,
    ) -> None:
        pre, post = actual.before, actual.after
        where = f"{actual.phase} at edge {actual.edge}"
        ready = pre.ready if actual.phase == "edge" else post.ready
        if ready != prediction.expectation.ready:
            raise AssertionError(
                f"{where}: observed ready {ready} disagrees with reference model "
                f"{prediction.expectation.ready}"
            )
        if post.flitpend != prediction.expectation.pending:
            raise AssertionError(
                f"{where}: observed flitpend {post.flitpend} disagrees with reference model "
                f"{prediction.expectation.pending}"
            )
        if post.flitv != prediction.expectation.valid:
            raise AssertionError(
                f"{where}: observed flitv {post.flitv} disagrees with reference model "
                f"{prediction.expectation.valid}"
            )
        if actual.accepted != prediction.accepted:
            raise AssertionError(
                f"{where}: observed acceptance {actual.accepted} disagrees with reference model "
                f"{prediction.accepted}"
            )
        if actual.send != prediction.send:
            raise AssertionError(
                f"{where}: observed send {actual.send} disagrees with reference model {prediction.send}"
            )

    def compare(
        self,
        actual: Observation,
        stimulus: CycleStimulus,
        expected: WindowExpectation,
        *,
        reset: bool,
    ) -> set[str]:
        if not isinstance(actual, Observation):
            raise TypeError("actual must be an Observation")
        if not isinstance(stimulus, CycleStimulus):
            raise TypeError("stimulus must be a CycleStimulus")
        if not isinstance(expected, WindowExpectation):
            raise TypeError("expected must be a WindowExpectation")

        prediction = self._predict(actual, stimulus, reset=reset)
        if actual.edge != prediction.edge:
            raise AssertionError(
                f"{actual.phase}: observed edge {actual.edge} disagrees with reference model "
                f"{prediction.edge}"
            )

        pre, post = actual.before, actual.after
        request = stimulus.request
        uid = request.uid if request else None
        fields = request.fields if request else ()
        for sample in (pre, post):
            self._scoreboard.check(
                expected=(stimulus.state, stimulus.credit, request is not None, fields, uid),
                actual=(sample.state, sample.lcrdv, sample.valid, sample.fields, actual.request_uid),
            )

        if actual.phase == "edge":
            self._scoreboard.check(expected=reset, actual=pre.reset)
            self._scoreboard.check(expected=reset, actual=post.reset)
        elif actual.phase == "assert":
            self._scoreboard.check(expected=False, actual=pre.reset)
            self._scoreboard.check(expected=True, actual=post.reset)
        else:
            self._scoreboard.check(expected=True, actual=pre.reset)
            self._scoreboard.check(expected=False, actual=post.reset)

        ready = pre.ready if actual.phase == "edge" else post.ready
        self._scoreboard.check(
            expected={"ready": expected.ready, "flitpend": expected.pending, "flitv": expected.valid},
            actual={"ready": ready, "flitpend": post.flitpend, "flitv": post.flitv},
        )
        if expected.flit is not None:
            self._scoreboard.check(expected={"flit": expected.flit}, actual={"flit": post.flit})

        # If actual and declared expectations are wrong in the same way, the
        # stateful model check below still rejects them.
        self._check_declared_against_model(actual, expected, prediction.expectation)
        self._check_observation_against_model(actual, prediction)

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
