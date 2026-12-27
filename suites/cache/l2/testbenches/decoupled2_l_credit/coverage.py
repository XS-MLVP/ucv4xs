"""Functional coverage groups for the Decoupled2LCredit leaf interface.

The groups mirror the behavior families and active scenarios in
``docs/spec/verification/decoupled2_l_credit.md``.  They measure local
observations only: a bin hit never substitutes for the independent comparison
and completion checks owned by the checker.  The candidate credit, packing,
state and reset rules remain inferred until an independent protocol contract is
available.

The four OPEN-* requirements have no formal bins.  They are recorded in
``EVIDENCE_GAPS`` so deferred work cannot inflate functional coverage.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import TYPE_CHECKING

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff

if TYPE_CHECKING:
    from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import Observation


READY = CoverGroupDef("ready", (
    # CK-READY | SC-READY
    # Observe pre-edge state, old-credit history, valid, ready and post-edge
    # flitv; admission is accepted only when the prior credit is nonzero.
    CoverPointDef("admission", {
        "state_0_blocked_with_credit": Bin.values(0),
        "state_1_blocked_with_credit": Bin.values(1),
        "state_2_accepted": Bin.values(2),
        "state_3_accepted": Bin.values(3),
        "state_2_blocked_without_credit": Bin.values(4),
        "state_3_blocked_without_credit": Bin.values(5),
    }, iff=Iff("admission_observed"),
       description="CK-READY"),
    # CK-READY | SC-WAIT-FIRST-CREDIT
    # Observe a held request across the wait edge, first-credit edge and the
    # next allowed edge; a newly received credit is not visible as old credit
    # on the same edge.
    CoverPointDef("first_credit", {
        "waiting": Bin.values(0),
        "first_credit_without_accept_or_send": Bin.values(1),
        "same_request_accepted_on_next_edge": Bin.values(2),
    }, iff=Iff("first_credit_observed"),
       description="CK-READY / SC-WAIT-FIRST-CREDIT"),
))


POOL = CoverGroupDef("pool", (
    # CK-POOL | SC-POOL-NET-LAST, SC-FLIT-EMPTY-ORDINARY
    # Observe ingress and the post-edge send class to distinguish no event,
    # ingress only, send only, simultaneous ingress and send, and the empty
    # flit variants.
    CoverPointDef("credit_events", {
        "no_event": Bin.values(0),
        "ingress_only": Bin.values(1),
        "ordinary_only": Bin.values(2),
        "ordinary_with_ingress": Bin.values(3),
        "empty_only": Bin.values(4),
        "empty_with_ingress": Bin.values(5),
    }, iff=Iff("credit_events_observed"),
       description="CK-POOL / SC-POOL-NET-LAST, SC-FLIT-EMPTY-ORDINARY"),
    # CK-POOL | SC-POOL-STATE-MASK
    # Observe state 0 and state 1 ingress followed by a state 2 request probe;
    # state 0 preserves and ignores credit, while state 1 may accumulate it.
    CoverPointDef("masked_ingress", {
        "state_0_pulse_then_blocked": Bin.values(0),
        "state_1_pulse_then_sent": Bin.values(1),
    }, iff=Iff("masked_ingress_observed"),
       description="CK-POOL / SC-POOL-STATE-MASK"),
    # CK-POOL | SC-POOL-NET-LAST, SC-FLIT-EMPTY-ORDINARY
    # Observe ordinary and empty sends at the last old credit, with and
    # without concurrent ingress, plus the following blocked request probe.
    CoverPointDef("last_credit", {
        "ordinary_consumes_last": Bin.values(0),
        "empty_consumes_last": Bin.values(1),
        "blocked_request_after_last": Bin.values(2),
        "ordinary_last_with_ingress": Bin.values(3),
        "empty_last_with_ingress": Bin.values(4),
    }, iff=Iff("last_credit_observed"),
       description="CK-POOL / SC-POOL-NET-LAST, SC-FLIT-EMPTY-ORDINARY"),
    # CK-POOL | SC-POOL-WRAP-DIAG
    # Observe the four-bit representation boundary at 15, then count physical
    # sends until an extra request is blocked.  This is a port diagnostic, not
    # an assertion that the protocol permits wrap-around.
    CoverPointDef("wrap_probe", {
        "ingress_only_then_exhausted": Bin.values(0),
        "concurrent_send_then_fifteen_drained": Bin.values(1),
    }, iff=Iff("wrap_probe_observed"),
       description="CK-POOL / SC-POOL-WRAP-DIAG"),
))


FLIT = CoverGroupDef("flit", (
    # CK-FLIT | SC-FLIT-FIELDS-SEQUENCE
    # Observe accepted input fields and the complete registered 162-bit flit.
    CoverPointDef("ordinary_fields", {
        "zero_vector": Bin.values(0),
        "nonzero_vector": Bin.values(1),
        "consecutive_distinct_vectors": Bin.values(2),
    }, iff=Iff("ordinary_fields_observed"),
       description="CK-FLIT / SC-FLIT-FIELDS-SEQUENCE"),
    # CK-FLIT | SC-FLIT-FIELDS-SEQUENCE
    # Observe independent field patterns while the checker verifies the fixed
    # 29-field to 162-bit mapping; these are port diagnostics.
    CoverPointDef("field_patterns", {
        "address_msb_and_upper_field": Bin.values(0),
        "distinct_memattr_and_mpam_subfields": Bin.values(1),
    }, iff=Iff("field_patterns_observed"),
       description="CK-FLIT / SC-FLIT-FIELDS-SEQUENCE"),
    # CK-FLIT | SC-FLIT-EMPTY-ORDINARY
    # Observe state 3 valid/zero-word combinations and the zero-credit first
    # credit edge to separate ordinary zero payloads from empty flits.
    CoverPointDef("state_3_send", {
        "ordinary_zero_word": Bin.values(0),
        "empty_zero_word": Bin.values(1),
        "first_credit_without_send": Bin.values(2),
        "empty_on_next_edge": Bin.values(3),
    }, iff=Iff("state_3_send_observed"),
       description="CK-FLIT / SC-FLIT-EMPTY-ORDINARY"),
    # CK-FLIT | SC-FLIT-QUIET
    # Observe a quiet state-2 window bounded by ordinary flits: flitv stays
    # low, the raw word is retained, and the next new identity is registered.
    CoverPointDef("quiet", {
        "retains_known_word_without_valid": Bin.values(0),
        "new_word_after_quiet": Bin.values(1),
    }, iff=Iff("quiet_observed"),
       description="CK-FLIT / SC-FLIT-QUIET"),
))


RESET = CoverGroupDef("reset", (
    # CK-RESET | SC-RESET-ASYNC, SC-RESET-INGRESS-DIAGNOSTIC
    # Observe stable asynchronous assert/release snapshots, held reset edges
    # and ingress during reset; the raw payload retention check is diagnostic.
    CoverPointDef("reset_window", {
        "idle_async_assertion": Bin.values(0),
        "credited_async_assertion": Bin.values(1),
        "held_reset_edge": Bin.values(2),
        "held_reset_with_ingress": Bin.values(3),
        "async_release": Bin.values(4),
        "blocked_after_reset_ingress": Bin.values(5),
    }, iff=Iff("reset_window_observed"),
       description="CK-RESET / SC-RESET-ASYNC, SC-RESET-INGRESS-DIAGNOSTIC"),
))


RECOVERY = CoverGroupDef("recovery", (
    # CK-RESET | SC-RESET-RECOVER
    # Observe the first released edge, first post-reset credit edge and the
    # next allowed request edge, plus the unreset credited control history.
    CoverPointDef("recovery", {
        "first_released_edge_pending_without_send": Bin.values(0),
        "first_credit_without_send": Bin.values(1),
        "new_request_sent_with_old_credit": Bin.values(2),
        "credited_control_without_second_reset": Bin.values(3),
    }, iff=Iff("recovery_observed"),
       description="CK-RESET / SC-RESET-RECOVER"),
))


GROUPS = {
    "ready": READY,
    "pool": POOL,
    "flit": FLIT,
    "reset": RESET,
    "recovery": RECOVERY,
}

GROUP_TRACE = {
    "ready": {
        "requirement": "P-READY",
        "checkpoint": "CK-READY",
        "scenarios": ("SC-READY", "SC-WAIT-FIRST-CREDIT"),
        "observation": (
            "pre-edge reset/state/valid/ready/lcrdv, post-edge flitv, "
            "held-request identity across waiting and first-credit edges"
        ),
    },
    "pool": {
        "requirement": "P-POOL",
        "checkpoint": "CK-POOL",
        "scenarios": (
            "SC-POOL-NET-LAST",
            "SC-POOL-STATE-MASK",
            "SC-POOL-WRAP-DIAG",
            "SC-FLIT-EMPTY-ORDINARY",
        ),
        "observation": (
            "pre-edge state/valid/ready/lcrdv and post-edge flitv/flitpend "
            "with a finite event and drain ledger"
        ),
    },
    "flit": {
        "requirement": "P-FLIT",
        "checkpoint": "CK-FLIT",
        "scenarios": (
            "SC-FLIT-FIELDS-SEQUENCE",
            "SC-FLIT-EMPTY-ORDINARY",
            "SC-FLIT-QUIET",
        ),
        "observation": (
            "frozen pre-edge request identity and all 29 fields, post-edge "
            "flitv/flitpend and complete raw io_out_flit[161:0]"
        ),
    },
    "reset": {
        "requirement": "P-RESET",
        "checkpoint": "CK-RESET",
        "scenarios": (
            "SC-RESET-ASYNC",
            "SC-RESET-INGRESS-DIAGNOSTIC",
        ),
        "observation": (
            "stable snapshots before and after asynchronous assert/release, "
            "held reset edges and the raw payload retention diagnostic"
        ),
    },
    "recovery": {
        "requirement": "P-RESET",
        "checkpoint": "CK-RESET",
        "scenarios": ("SC-RESET-RECOVER",),
        "observation": (
            "first non-reset edge, first credit edge and next allowed request "
            "edge after release, with a credited unreset control history"
        ),
    },
}

LOCAL_CHECKPOINTS = frozenset({"CK-READY", "CK-POOL", "CK-FLIT", "CK-RESET"})

ACTIVE_SCENARIOS = frozenset({
    "SC-READY",
    "SC-WAIT-FIRST-CREDIT",
    "SC-POOL-NET-LAST",
    "SC-POOL-STATE-MASK",
    "SC-POOL-WRAP-DIAG",
    "SC-FLIT-FIELDS-SEQUENCE",
    "SC-FLIT-EMPTY-ORDINARY",
    "SC-FLIT-QUIET",
    "SC-RESET-ASYNC",
    "SC-RESET-RECOVER",
    "SC-RESET-INGRESS-DIAGNOSTIC",
})


@dataclass(frozen=True)
class EvidenceGap:
    """Deferred requirement and scenario that deliberately has no local bin."""

    requirement: str
    checkpoint: str
    scenario: str
    missing: str
    owner: str


EVIDENCE_GAPS = (
    EvidenceGap(
        "OPEN-PROTOCOL-01",
        "CK-OPEN-PROTOCOL",
        "SC-OPEN-PROTOCOL",
        "Versioned independent encoding, state, credit and producer legality rules",
        "Protocol and interface owners",
    ),
    EvidenceGap(
        "OPEN-PARENT-01",
        "CK-OPEN-PARENT",
        "SC-OPEN-PARENT",
        "Same-instance wiring, target acceptance, response and in-flight disposition",
        "Parent and peer owners",
    ),
    EvidenceGap(
        "OPEN-RESET-01",
        "CK-OPEN-RESET",
        "SC-OPEN-RESET",
        "System reset contract, four-state timing and consumer masking evidence",
        "Reset and integration owners",
    ),
    EvidenceGap(
        "OPEN-EXEC-01",
        "CK-OPEN-EXEC",
        "SC-OPEN-EXEC",
        "Build-bound run and node IDs, independent controls, real comparisons and completion",
        "Verification execution",
    ),
)


@dataclass(frozen=True)
class CoverageCheck:
    """Trace one design checkpoint to its formal sampling or deferred gap."""

    checkpoint: str
    requirement: str
    kind: str
    groups: tuple[str, ...]
    points: tuple[str, ...]
    scenarios: tuple[str, ...]
    sampling_entry: str
    comparison_entry: str
    evidence_boundary: str


COVERAGE_CHECKS = {
    "CK-READY": CoverageCheck(
        checkpoint="CK-READY",
        requirement="P-READY",
        kind="formal",
        groups=("ready",),
        points=("admission", "first_credit"),
        scenarios=("SC-READY", "SC-WAIT-FIRST-CREDIT"),
        sampling_entry=(
            "CreditAgent._snapshot -> CreditAgent._record -> "
            "CreditCoverage.consume -> ready.sample"
        ),
        comparison_entry=(
            "CreditChecker.compare in the same consume callback; "
            "CreditChecker.finish closes producer UID obligations"
        ),
        evidence_boundary=(
            "A bin hit records the observed pre/post rising-edge snapshot; "
            "CK-READY is reported only after the independent expected comparison."
        ),
    ),
    "CK-POOL": CoverageCheck(
        checkpoint="CK-POOL",
        requirement="P-POOL",
        kind="formal",
        groups=("pool",),
        points=("credit_events", "masked_ingress", "last_credit", "wrap_probe"),
        scenarios=(
            "SC-POOL-NET-LAST",
            "SC-POOL-STATE-MASK",
            "SC-POOL-WRAP-DIAG",
            "SC-FLIT-EMPTY-ORDINARY",
        ),
        sampling_entry=(
            "CreditAgent._snapshot -> CreditAgent._record -> "
            "CreditCoverage.consume -> pool.sample"
        ),
        comparison_entry=(
            "CreditChecker.compare in the same consume callback; "
            "finite event and drain expectations are checked by the planned window"
        ),
        evidence_boundary=(
            "The sampler derives the candidate balance from observed ingress and "
            "post-edge sends; wrap bins are port diagnostics and never protocol proof."
        ),
    ),
    "CK-FLIT": CoverageCheck(
        checkpoint="CK-FLIT",
        requirement="P-FLIT",
        kind="formal",
        groups=("flit",),
        points=("ordinary_fields", "field_patterns", "state_3_send", "quiet"),
        scenarios=(
            "SC-FLIT-FIELDS-SEQUENCE",
            "SC-FLIT-EMPTY-ORDINARY",
            "SC-FLIT-QUIET",
        ),
        sampling_entry=(
            "CreditAgent._snapshot -> CreditAgent._record -> "
            "CreditCoverage.consume -> flit.sample"
        ),
        comparison_entry=(
            "CreditChecker.compare checks flitv and the complete 162-bit flit; "
            "CreditChecker.finish reconciles accepted producer UIDs"
        ),
        evidence_boundary=(
            "Coverage classifies the frozen request history and raw word; field "
            "mapping correctness comes from the independent comparison and controls."
        ),
    ),
    "CK-RESET": CoverageCheck(
        checkpoint="CK-RESET",
        requirement="P-RESET",
        kind="formal",
        groups=("reset", "recovery"),
        points=("reset_window", "recovery"),
        scenarios=(
            "SC-RESET-ASYNC",
            "SC-RESET-RECOVER",
            "SC-RESET-INGRESS-DIAGNOSTIC",
        ),
        sampling_entry=(
            "CreditAgent.set_reset/cycle -> CreditAgent._record -> "
            "CreditCoverage.consume -> reset.sample/recovery.sample"
        ),
        comparison_entry=(
            "CreditChecker.compare checks asynchronous and held-reset windows; "
            "CreditChecker.finish closes cancelled and completed producer UIDs"
        ),
        evidence_boundary=(
            "Stable two-state snapshots characterize local reset controls and raw "
            "payload retention; four-state and system masking remain OPEN."
        ),
    ),
    "CK-OPEN-PROTOCOL": CoverageCheck(
        checkpoint="CK-OPEN-PROTOCOL",
        requirement="OPEN-PROTOCOL-01",
        kind="deferred",
        groups=(),
        points=(),
        scenarios=("SC-OPEN-PROTOCOL",),
        sampling_entry="none; recorded only in EVIDENCE_GAPS",
        comparison_entry="none until an independent versioned protocol is provided",
        evidence_boundary=(
            "No formal group, bin, or coverage credit is created for deferred work."
        ),
    ),
    "CK-OPEN-PARENT": CoverageCheck(
        checkpoint="CK-OPEN-PARENT",
        requirement="OPEN-PARENT-01",
        kind="deferred",
        groups=(),
        points=(),
        scenarios=("SC-OPEN-PARENT",),
        sampling_entry="none; recorded only in EVIDENCE_GAPS",
        comparison_entry="none until same-instance parent and consumer evidence exists",
        evidence_boundary=(
            "No leaf-only bin can prove target acceptance, response, or in-flight disposition."
        ),
    ),
    "CK-OPEN-RESET": CoverageCheck(
        checkpoint="CK-OPEN-RESET",
        requirement="OPEN-RESET-01",
        kind="deferred",
        groups=(),
        points=(),
        scenarios=("SC-OPEN-RESET",),
        sampling_entry="none; recorded only in EVIDENCE_GAPS",
        comparison_entry="none until a system reset contract and four-state observation exist",
        evidence_boundary=(
            "No formal group or bin extends the two-state reset characterization."
        ),
    ),
    "CK-OPEN-EXEC": CoverageCheck(
        checkpoint="CK-OPEN-EXEC",
        requirement="OPEN-EXEC-01",
        kind="deferred",
        groups=(),
        points=(),
        scenarios=("SC-OPEN-EXEC",),
        sampling_entry="none; recorded only in EVIDENCE_GAPS",
        comparison_entry="none until build-bound real runs and signed evidence exist",
        evidence_boundary=(
            "Definitions and auxiliary self-checks do not provide runtime verification credit."
        ),
    ),
}


def validate_group_traceability() -> None:
    """Check that formal groups, checks, and active scenarios remain traceable.

    This is an auxiliary definition self-check only.  It neither samples the
    DUT nor provides behavioral or runtime coverage credit.
    """

    if set(GROUPS) != set(GROUP_TRACE):
        raise ValueError("coverage groups and traceability records differ")
    traced_scenarios = set().union(
        *(set(record["scenarios"]) for record in GROUP_TRACE.values())
    )
    if traced_scenarios != ACTIVE_SCENARIOS:
        raise ValueError("active scenarios and coverage traceability differ")
    gap_scenarios = {gap.scenario for gap in EVIDENCE_GAPS}
    if traced_scenarios & gap_scenarios:
        raise ValueError("deferred scenarios must not have formal coverage bins")

    formal_checkpoints = {
        checkpoint
        for checkpoint, record in COVERAGE_CHECKS.items()
        if record.kind == "formal"
    }
    gap_checkpoints = {gap.checkpoint for gap in EVIDENCE_GAPS}
    deferred_checkpoints = {
        checkpoint
        for checkpoint, record in COVERAGE_CHECKS.items()
        if record.kind == "deferred"
    }
    if formal_checkpoints != LOCAL_CHECKPOINTS:
        raise ValueError("formal coverage checks and local checkpoints differ")
    if deferred_checkpoints != gap_checkpoints:
        raise ValueError("deferred coverage checks and evidence gaps differ")
    if set(COVERAGE_CHECKS) != LOCAL_CHECKPOINTS | gap_checkpoints:
        raise ValueError("coverage checks and design checkpoint inventory differ")

    for name, definition in GROUPS.items():
        if not definition.points:
            raise ValueError(f"coverage group {name!r} has no points")
        record = GROUP_TRACE[name]
        if record["requirement"] not in {"P-READY", "P-POOL", "P-FLIT", "P-RESET"}:
            raise ValueError(f"coverage group {name!r} has an unknown requirement")
        if record["checkpoint"] not in LOCAL_CHECKPOINTS:
            raise ValueError(f"coverage group {name!r} has an unknown checkpoint")
        if not record["scenarios"] or not record["observation"]:
            raise ValueError(f"coverage group {name!r} lacks observation traceability")

    for checkpoint, check in COVERAGE_CHECKS.items():
        if check.checkpoint != checkpoint:
            raise ValueError(f"coverage check key {checkpoint!r} does not match its id")
        if not check.requirement or not check.scenarios:
            raise ValueError(f"coverage check {checkpoint!r} lacks a requirement or scenario")
        if not check.sampling_entry or not check.comparison_entry:
            raise ValueError(f"coverage check {checkpoint!r} lacks a sampling or comparison entry")
        if not check.evidence_boundary:
            raise ValueError(f"coverage check {checkpoint!r} lacks an evidence boundary")
        if check.kind == "formal":
            if not check.groups or not check.points:
                raise ValueError(f"formal coverage check {checkpoint!r} lacks groups or points")
            if set(check.groups) - set(GROUPS):
                raise ValueError(f"formal coverage check {checkpoint!r} has an unknown group")
            group_points = set()
            group_scenarios = set()
            for group_name in check.groups:
                group_record = GROUP_TRACE[group_name]
                if group_record["checkpoint"] != checkpoint:
                    raise ValueError(
                        f"coverage group {group_name!r} belongs to a different checkpoint"
                    )
                group_points.update(point.name for point in GROUPS[group_name].points)
                group_scenarios.update(group_record["scenarios"])
            if set(check.points) != group_points:
                raise ValueError(f"coverage check {checkpoint!r} omits a formal point")
            if set(check.scenarios) != group_scenarios:
                raise ValueError(f"coverage check {checkpoint!r} omits a formal scenario")
        elif check.kind == "deferred":
            if check.groups or check.points:
                raise ValueError(f"deferred coverage check {checkpoint!r} must not create bins")
        else:
            raise ValueError(f"coverage check {checkpoint!r} has an unknown kind")


@dataclass(frozen=True)
class ReachedBin:
    """One coverage bin reached by a frozen transaction observation."""

    group: str
    point: str
    value: int


@dataclass(frozen=True)
class ObservationEvidence:
    """Reached bins and local comparison IDs for one observed window."""

    reached: tuple[ReachedBin, ...]
    checked: frozenset[str]


@dataclass
class BoundaryProbe:
    """Track the finite drain probe after the four-bit representation boundary."""

    simultaneous_send: bool
    drained: int = 0


class CreditCoverage:
    """One manual-sampling instance wired into the real transaction path.

    ``CreditAgent._record`` supplies the frozen pre/post snapshot after the
    monitor observes the DUT.  ``consume`` derives histories from that snapshot,
    samples the formal groups, and invokes the checker callback on the same
    record.  A bin hit therefore records a reached observation, while the
    checker callback and its UID ledger remain the behavioral comparison.
    """

    def __init__(self, *, capture: bool = True):
        self._capture = capture
        self.groups = {
            name: definition.instantiate(
                f"decoupled2_l_credit.{name}", capture=capture,
            )
            for name, definition in GROUPS.items()
        }
        # Candidate balance strata come from observed ingress and registered
        # sends. Only a reset observation establishes an initial accounting epoch.
        self._credit: int | None = None
        self._masked_ingress: int | None = None
        self._edge: int | None = None
        self._reset_level: bool | None = None
        self._previous: Observation | None = None
        self._boundary: BoundaryProbe | None = None
        self._spent_last = False
        self._last_ordinary: Observation | None = None
        self._quiet = False
        self._reset_ingress = False
        self._credited_reset = False
        self._before_reset_uid: int | None = None
        self._released = False
        self._recovering = False

    def consume(
        self,
        actual: Observation,
        compare: Callable[[Observation], Collection[str]],
    ) -> ObservationEvidence:
        """Sample and compare the same frozen input/output record."""
        self._validate(actual)
        reached: list[ReachedBin] = []

        def hit(group: str, point: str, value: int) -> None:
            reached.append(ReachedBin(group, point, value))

        if actual.phase != "edge" or actual.before.reset:
            self._observe_reset(actual, hit)
        else:
            self._observe_ready(actual, hit)
            self._observe_recovery(actual, hit)
            self._observe_flit(actual, hit)
            self._observe_pool(actual, hit)
            self._previous = actual

        samples: dict[str, dict[str, int]] = {}
        for item in reached:
            samples.setdefault(item.group, {})[item.point] = item.value
        if self._capture:
            for name, values in samples.items():
                group = self.groups[name]
                observed = {point.name for point in group.definition.points}
                if values.keys() - observed:
                    raise ValueError(
                        f"unknown coverage points in {name}: {values.keys() - observed}"
                    )
                group.sample(
                    values | {f"{point}_observed": point in values for point in observed}
                )

        checked = frozenset(compare(actual))
        if checked - LOCAL_CHECKPOINTS:
            raise ValueError(
                f"unexpected local comparison IDs: {sorted(checked - LOCAL_CHECKPOINTS)}"
            )
        return ObservationEvidence(tuple(reached), checked)

    def reports(self):
        """Return each group's Toffee report, including for capture=False."""
        return {name: group.report() for name, group in self.groups.items()}

    def _validate(self, actual: Observation):
        pre, post = actual.before, actual.after
        if self._reset_level is not None and pre.reset != self._reset_level:
            raise ValueError(
                "capture both asynchronous reset transitions before the next edge"
            )
        if actual.phase == "edge":
            if self._edge is not None and actual.edge != self._edge + 1:
                raise ValueError("capture every rising edge in the comparison window")
            if pre.reset != post.reset:
                raise ValueError("capture reset transitions between rising edges")
        else:
            if self._edge is not None and actual.edge != self._edge:
                raise ValueError("asynchronous samples cannot advance the edge counter")
            if (pre.reset, post.reset) != {
                "assert": (False, True),
                "release": (True, False),
            }[actual.phase]:
                raise ValueError("reset phase must match the observed reset transition")
        if (pre.state, pre.valid, pre.lcrdv, pre.fields) != (
            post.state,
            post.valid,
            post.lcrdv,
            post.fields,
        ):
            raise ValueError("hold stimulus until both snapshots are captured")
        if pre.valid and (actual.request_uid is None or len(pre.fields) != 29):
            raise ValueError(
                "capture the producer UID and all 29 actual request fields"
            )
        self._edge = actual.edge
        self._reset_level = post.reset

    def _observe_ready(self, actual: Observation, hit) -> None:
        pre = actual.before
        old = self._credit
        if pre.valid and not pre.lcrdv and old is not None:
            if pre.state < 2 and old > 0 and not pre.ready and actual.send == "none":
                hit("ready", "admission", pre.state)
            elif pre.state >= 2 and old > 0 and actual.send == "ordinary":
                hit("ready", "admission", pre.state)
            elif pre.state >= 2 and old == 0 and not pre.ready and actual.send == "none":
                hit("ready", "admission", pre.state + 2)

        if pre.state != 2 or not pre.valid:
            return
        previous = self._previous
        if old == 0 and not pre.ready and actual.send == "none":
            if not pre.lcrdv:
                hit("ready", "first_credit", 0)
            elif (
                previous is not None
                and not previous.before.lcrdv
                and self._held_blocked(previous, actual)
            ):
                hit("ready", "first_credit", 1)
        elif (
            old == 1
            and not pre.lcrdv
            and actual.send == "ordinary"
            and previous is not None
            and previous.before.lcrdv
            and self._held_blocked(previous, actual)
        ):
            hit("ready", "first_credit", 2)

    @staticmethod
    def _held_blocked(previous: Observation, actual: Observation) -> bool:
        return (
            previous.before.state == 2
            and previous.before.valid
            and not previous.before.ready
            and previous.send == "none"
            and actual.same_request(previous)
        )

    def _observe_pool(self, actual: Observation, hit) -> None:
        pre = actual.before
        old = self._credit
        send = actual.send
        ingress = pre.state != 0 and pre.lcrdv
        sent = actual.after.flitv

        # Restricted cross of observed ingress and local send class.
        if (
            pre.state in (2, 3)
            and old is not None
            and old < 15
            and send in ("none", "ordinary", "empty")
            and (not sent or old > 0)
        ):
            hit(
                "pool",
                "credit_events",
                {"none": 0, "ordinary": 2, "empty": 4}[send] + ingress,
            )

        request_probe = pre.state == 2 and pre.valid and not pre.lcrdv
        blocked_probe = request_probe and not pre.ready and not sent
        if self._masked_ingress == 0 and blocked_probe:
            hit("pool", "masked_ingress", 0)
        elif self._masked_ingress == 1 and request_probe and send == "ordinary":
            hit("pool", "masked_ingress", 1)
        self._masked_ingress = (
            pre.state
            if old == 0
            and pre.state < 2
            and pre.lcrdv
            and not pre.ready
            and not sent
            else None
        )

        if old == 1 and send in ("ordinary", "empty"):
            spend_bin = int(send == "empty") + (3 if ingress else 0)
            hit("pool", "last_credit", spend_bin)
            self._spent_last = not ingress
        elif self._spent_last and blocked_probe:
            hit("pool", "last_credit", 2)
            self._spent_last = False
        elif pre.lcrdv or sent or pre.valid:
            self._spent_last = False

        # At the representation boundary, count subsequent physical sends
        # until an extra request is blocked. The ledger never assumes a wrap.
        if (
            old == 15
            and pre.state == 2
            and ingress
            and ((not pre.valid and not sent) or send == "ordinary")
        ):
            self._boundary = BoundaryProbe(simultaneous_send=sent)
        elif self._boundary is not None:
            probe = self._boundary
            if pre.state == 2 and not ingress and send == "ordinary":
                probe.drained += 1
                if probe.drained > 15:
                    self._boundary = None
            elif blocked_probe:
                if probe.drained == (15 if probe.simultaneous_send else 0):
                    hit("pool", "wrap_probe", int(probe.simultaneous_send))
                self._boundary = None
            elif ingress or sent or pre.state != 2 or pre.valid:
                self._boundary = None

        if old is not None:
            net = old + int(ingress) - int(sent)
            self._credit = net if 0 <= net <= 15 and send != "unexpected" else None

    def _observe_flit(self, actual: Observation, hit) -> None:
        pre, post = actual.before, actual.after
        previous = self._previous
        send = actual.send

        if pre.state == 3:
            if (
                self._credit is not None
                and self._credit > 0
                and send == "ordinary"
                and not any(pre.fields)
                and post.flit == 0
            ):
                hit("flit", "state_3_send", 0)
            elif send == "empty" and post.flit == 0:
                follows_first = (
                    self._credit == 1
                    and previous is not None
                    and previous.before.state == 3
                    and not previous.before.valid
                    and previous.before.lcrdv
                    and previous.send == "none"
                    and not pre.lcrdv
                )
                if follows_first:
                    hit("flit", "state_3_send", 3)
                elif self._credit is not None and self._credit > 0:
                    hit("flit", "state_3_send", 1)
            elif self._credit == 0 and not pre.valid and pre.lcrdv and send == "none":
                hit("flit", "state_3_send", 2)

        if send == "ordinary":
            different_previous = (
                previous is not None
                and previous.send == "ordinary"
                and actual.request_uid != previous.request_uid
                and pre.fields != previous.before.fields
                and post.flit != previous.after.flit
            )
            hit(
                "flit",
                "ordinary_fields",
                2 if different_previous else int(any(pre.fields)),
            )
            # Indices are from the design port table. The checker owns the
            # separate all-field output comparison and the field-layout oracle.
            if pre.fields[9] & (1 << 47) and pre.fields[28]:
                hit("flit", "field_patterns", 0)
            elif (
                0 < sum(pre.fields[15:19]) < 4
                and pre.fields[26]
                and pre.fields[25] != pre.fields[27]
            ):
                hit("flit", "field_patterns", 1)
            if (
                self._quiet
                and self._last_ordinary is not None
                and actual.request_uid != self._last_ordinary.request_uid
                and post.flit != self._last_ordinary.after.flit
            ):
                hit("flit", "quiet", 1)
            self._last_ordinary = actual
            self._quiet = False
        elif send == "none" and pre.state == 2 and not pre.valid and not pre.lcrdv:
            self._quiet = (
                self._last_ordinary is not None
                and self._last_ordinary.after.flit != 0
                and post.flit == self._last_ordinary.after.flit
            )
            if self._quiet:
                hit("flit", "quiet", 0)
        else:
            self._quiet = False
            if post.flitv:
                self._last_ordinary = None

    def _observe_reset(self, actual: Observation, hit) -> None:
        pre, post = actual.before, actual.after
        controls_clear = not (post.ready or post.flitpend or post.flitv)
        if actual.phase == "assert":
            self._reset_ingress = False
            self._credited_reset = (
                self._credit == 1
                and pre.state == 2
                and pre.ready
                and not pre.valid
                and not pre.lcrdv
                and self._last_ordinary is not None
            )
            if controls_clear and pre.state == 2 and not pre.valid and not pre.lcrdv:
                if self._credit == 0 and not pre.ready:
                    hit("reset", "reset_window", 0)
                elif (
                    self._credit is not None
                    and self._credit > 0
                    and pre.ready
                    and self._last_ordinary is not None
                    and pre.flit == self._last_ordinary.after.flit
                    and post.flit == pre.flit
                ):
                    hit("reset", "reset_window", 1)
        elif actual.phase == "release":
            if controls_clear:
                hit("reset", "reset_window", 4)
            self._released = True
            self._recovering = self._credited_reset
            return
        elif pre.state == 2 and not pre.valid:
            self._reset_ingress |= pre.lcrdv
            if controls_clear:
                hit("reset", "reset_window", 3 if pre.lcrdv else 2)

        if self._last_ordinary is not None:
            self._before_reset_uid = self._last_ordinary.request_uid
        self._credit = 0
        self._masked_ingress = None
        self._previous = self._boundary = self._last_ordinary = None
        self._quiet = self._spent_last = self._released = self._recovering = False

    def _observe_recovery(self, actual: Observation, hit) -> None:
        pre, post = actual.before, actual.after
        previous = self._previous
        fresh_probe = (
            pre.state == 2
            and pre.valid
            and actual.request_uid != self._before_reset_uid
        )
        blocked = fresh_probe and not pre.ready and actual.send == "none"

        if self._reset_ingress:
            if blocked and not pre.lcrdv:
                hit("reset", "reset_window", 5)
                self._reset_ingress = False
            elif pre.lcrdv or post.flitv:
                self._reset_ingress = False

        if self._recovering and fresh_probe:
            if (
                self._released
                and blocked
                and not pre.lcrdv
                and not pre.flitpend
                and post.flitpend
            ):
                hit("recovery", "recovery", 0)
            elif self._credit == 0 and blocked and pre.lcrdv:
                hit("recovery", "recovery", 1)
            elif actual.send == "ordinary":
                if (
                    self._credit == 1
                    and not pre.lcrdv
                    and previous is not None
                    and previous.before.lcrdv
                    and self._held_blocked(previous, actual)
                ):
                    hit("recovery", "recovery", 2)
                self._recovering = False
        elif (
            not self._recovering
            and self._credit == 1
            and fresh_probe
            and not pre.lcrdv
            and actual.send == "ordinary"
            and self._last_ordinary is not None
            and actual.request_uid != self._last_ordinary.request_uid
            and pre.fields != self._last_ordinary.before.fields
        ):
            hit("recovery", "recovery", 3)
        self._released = False
