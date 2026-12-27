"""SinkA window comparisons and per-identity obligations.

The control truth cells and payload projections below are current-RTL-derived
characterization for this workspace, not a confirmed independent protocol or
semantic oracle. The current input inventory contains no independent document,
so these checks carry same-source risk.

The ABeatAcceptanceModel adds only an abstract valid-and-ready acceptance and
pre-registered-identity ledger check. It does not validate producer legality,
predict ready, select a source, or establish field semantics. A address[7:6],
prefetch set[1:0], protocol/reachability, encoding semantics, four-state
behavior, and parent consumption remain open or out of domain as recorded in
the verification specification.
"""

from dataclasses import dataclass

from toffee import Scoreboard, ScoreboardMismatch

from suites.cache.l2.testbenches.sink_a.transactions import TaskPayload, Window, WindowSample
from suites.cache.l2.testbenches.sink_a.model import ABeatAcceptanceModel, ABeatObservation, AProtocolModelError


# Current-RTL-derived structural characterization, not an independent priority
# contract: (A valid, prefetch valid, task ready) ->
# (A ready, prefetch ready, task valid), (A fire, prefetch fire, task fire),
# selected candidate.
_CONTROL = {
    (0, 0, 0): ((0, 0, 0), (0, 0, 0), None),
    (0, 0, 1): ((1, 1, 0), (0, 0, 0), None),
    (0, 1, 0): ((0, 0, 1), (0, 0, 0), "prefetch"),
    (0, 1, 1): ((1, 1, 1), (0, 1, 1), "prefetch"),
    (1, 0, 0): ((0, 0, 1), (0, 0, 0), "a"),
    (1, 0, 1): ((1, 0, 1), (1, 0, 1), "a"),
    (1, 1, 0): ((0, 0, 1), (0, 0, 0), "a"),
    (1, 1, 1): ((1, 0, 1), (1, 0, 1), "a"),
}


# Current-RTL-derived structural projections. The `echo_isKeyword -> isKeyword`
# link is checked only as a field mapping, not as field semantics.
def _a_projection(a):
    tag, local_address = divmod(a.address, 2**18)
    return TaskPayload(
        set=local_address // 256, tag=tag, off=local_address % 64,
        alias=a.user_alias, vaddr=a.user_vaddr, isKeyword=a.echo_isKeyword,
        opcode=a.opcode, param=a.param, size=a.size, sourceId=a.source,
        corrupt=a.corrupt, fromL2pft=0, needHint=a.user_needHint,
        cdpPfDepth=0, reqSource=a.user_reqSource,
    )


# Prefetch projection is likewise a same-source structural characterization.
def _prefetch_projection(p):
    tag, set_bank = divmod(p.tag, 4)
    return TaskPayload(
        set=set_bank * 256 + p.set // 4, tag=tag, off=0, alias=0,
        vaddr=p.vaddr, isKeyword=0, opcode=5, param=p.needT, size=6,
        sourceId=p.source, corrupt=0, fromL2pft=int(p.pfSource in (8, 9)),
        needHint=0, cdpPfDepth=p.cdpPfDepth, reqSource=p.pfSource,
    )


class SinkACheckError(AssertionError):
    """The first failed comparison or completion obligation."""


@dataclass(frozen=True)
class ComparedWindow:
    plan: Window
    sample: WindowSample
    candidate: str | None
    delivered: tuple[str, str] | None


@dataclass(frozen=True)
class _ExpectedWindow:
    plan: Window
    controls: tuple[int, int, int]
    handshakes: tuple[int, int, int]
    candidate: str | None
    task: TaskPayload | None


class SinkAChecker:
    """Check the first sample of each pre-registered window and settle once."""

    def __init__(self):
        self._scoreboard = Scoreboard("sink_a stable window")
        self._a_protocol = ABeatAcceptanceModel()
        self._expected = ()
        self._compared = []
        self._offered = {}
        self._accepted = set()
        self._delivered = set()
        self._withdrawn_a = set()
        self._previous_a = None
        self._waiting_prefetch = None

    def register(self, windows):
        """Register the complete finite history before any write or observation."""
        if self._expected:
            raise RuntimeError("SinkA fixture already has a registered history")
        windows = tuple(windows)
        for number, plan in enumerate(windows, 1):
            if type(plan) is not Window:
                raise TypeError(f"window {number} must be a Window")
        if len(windows) < 2 or not windows[-1].empty:
            raise ValueError("SinkA history requires an explicit final empty observation window")

        expected = []
        prior_a = None
        prior_a_accepted = False
        for number, plan in enumerate(windows, 1):
            key = (plan.a is not None, plan.prefetch is not None, plan.task_ready)
            controls, handshakes, candidate = _CONTROL[key]
            a_task = _a_projection(plan.a.payload) if plan.a else None
            pf_task = _prefetch_projection(plan.prefetch.payload) if plan.prefetch else None
            if a_task and pf_task and a_task.signature == pf_task.signature:
                raise ValueError(f"window {number}: A and prefetch signatures must be distinguishable")
            if (prior_a and plan.a and prior_a.uid != plan.a.uid and not prior_a_accepted
                    and _a_projection(prior_a.payload).signature == a_task.signature):
                raise ValueError(f"window {number}: replacement A signatures must be distinguishable")
            task = a_task if candidate == "a" else pf_task
            expected.append(_ExpectedWindow(plan, controls, handshakes, candidate, task))
            prior_a = plan.a
            prior_a_accepted = bool(handshakes[0])
        self._expected = tuple(expected)
        return windows

    def _check(self, number, label, expected, actual):
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except ScoreboardMismatch as error:
            raise SinkACheckError(f"window {number} {label}: {error}") from error

    def observe(self, sample):
        number = len(self._compared) + 1
        self._check(number, "monitor window number", number, sample.number)
        if number > len(self._expected):
            raise SinkACheckError(f"window {number}: unexpected extra observation")
        registered = self._expected[number - 1]
        plan = registered.plan
        self._check(number, "presented inputs",
                    (plan.a is not None, plan.prefetch is not None, plan.task_ready),
                    (sample.a.valid, sample.prefetch.valid, sample.task.ready))

        if plan.inactive_prefetch is not None:
            self._check(number, "inactive prefetch pins",
                        plan.inactive_prefetch, sample.prefetch.payload)

        if self._waiting_prefetch is not None:
            pending = self._waiting_prefetch
            if plan.prefetch is None or pending.uid != plan.prefetch.uid:
                raise SinkACheckError(f"window {number}: waiting prefetch {pending.uid} was replaced")
            self._check(number, f"prefetch hold {pending.uid} (seven fields, 102 bits)",
                        pending.payload, sample.prefetch.payload)

        if self._previous_a is not None and (
            plan.a is None or plan.a.uid != self._previous_a.uid
        ):
            prior_uid = self._previous_a.uid
            if ("a", prior_uid) not in self._accepted:
                # An unaccepted projected single or first beat may disappear.
                self._withdrawn_a.add(prior_uid)

        for channel, offer, observed in (
            ("a", plan.a, sample.a), ("prefetch", plan.prefetch, sample.prefetch)
        ):
            if offer is None:
                continue
            identity = (channel, offer.uid)
            if identity in self._accepted or (channel == "a" and offer.uid in self._withdrawn_a):
                raise SinkACheckError(f"window {number}: retired {channel} UID {offer.uid} offered again")
            first_payload = self._offered.setdefault(identity, offer.payload)
            self._check(number, f"{channel} registered offer {offer.uid}", first_payload, offer.payload)
            self._check(number, f"{channel} input {offer.uid}", offer.payload, observed.payload)

        self._check(number, "leaf control truth cell", registered.controls,
                    (int(sample.a.ready), int(sample.prefetch.ready), int(sample.task.valid)))
        self._check(number, "A/prefetch/task handshakes", registered.handshakes,
                    tuple(int(fire) for fire in sample.handshakes))

        # Independent ledger property: derive acceptance from same-window
        # valid/ready and reconcile only with UIDs preregistered in the input
        # history. This is not a confirmed producer-legality check.
        try:
            a_identity = self._a_protocol.observe(ABeatObservation(
                valid=sample.a.valid,
                ready=sample.a.ready,
                identity=plan.a.uid if plan.a is not None else None,
                observed_fire=sample.a.fire,
                observed_identity=plan.a.uid if sample.a.fire else None,
            ))
        except AProtocolModelError as error:
            raise SinkACheckError(f"window {number} A acceptance model: {error}") from error
        # Cross-check against preregistered input history. This expected UID is
        # computed from plan.task_ready, never from observed DUT task output.
        expected_identity = plan.a.uid if plan.a and plan.task_ready else None
        self._check(number, "A acceptance against registered history",
                    expected_identity, a_identity)

        if sample.task.valid:
            offer = plan.a if registered.candidate == "a" else plan.prefetch
            phase = "delivery" if sample.task.fire else "waiting candidate"
            self._check(number, f"task {phase} identity {registered.candidate}/{offer.uid}",
                        registered.task.signature, sample.task.payload.signature)
            self._check(number, f"task {phase} fields {registered.candidate}/{offer.uid}",
                        registered.task, sample.task.payload)

        accepted = tuple(
            (channel, offer.uid)
            for channel, offer, fire in (
                ("a", plan.a, sample.a.fire), ("prefetch", plan.prefetch, sample.prefetch.fire)
            )
            if fire
        )
        delivered = None
        self._check(number, "same-window delivery count", len(accepted), int(sample.task.fire))
        if sample.task.fire:
            delivered = (registered.candidate, offer.uid)
            self._check(number, "same-window delivery identity", accepted, (delivered,))
            if delivered in self._delivered:
                raise SinkACheckError(f"window {number}: duplicate delivery {delivered}")
            self._delivered.add(delivered)
        self._accepted.update(accepted)
        self._previous_a = plan.a
        self._waiting_prefetch = plan.prefetch if sample.prefetch.valid and not sample.prefetch.fire else None
        self._compared.append(ComparedWindow(plan, sample, registered.candidate, delivered))

    def finish(self):
        """Check exact observed length, tail silence, and outstanding identities."""
        if not self._expected:
            raise SinkACheckError("no SinkA history was registered")
        if len(self._compared) != len(self._expected):
            raise SinkACheckError(
                f"history incomplete: {len(self._compared)} of {len(self._expected)} windows compared"
            )
        if self._waiting_prefetch is not None:
            raise SinkACheckError(f"prefetch {self._waiting_prefetch.uid} is still waiting")
        if self._accepted != self._delivered:
            raise SinkACheckError(f"outstanding leaf deliveries: {self._accepted - self._delivered}")
        tail = self._compared[-1].sample
        expected_a = tuple(
            window.plan.a.uid for window in self._expected
            if window.plan.a and window.plan.task_ready
        )
        self._check(tail.number, "ordered A acceptance ledger",
                    expected_a, self._a_protocol.accepted_identities)
        self._check(tail.number, "tail silence", (False, False, False), tail.handshakes)
        return tuple(self._compared)
