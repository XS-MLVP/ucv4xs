"""Functional coverage for the Queue4_PrefetchTrain leaf interface.

Groups sample monitor snapshots manually. The input-history occupancy selects
a precondition; the DUT pins supply the observed outcome. Coverage records
reachability only. Field comparisons, per-item accounting, and completion stay
checker obligations. The nine active leaf requirements use inferred rules;
the six open contract checkpoints are listed separately and have no bins.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from toffee import Bin, CoverGroupDef, CoverPointDef


PAYLOAD_WIDTHS = (32, 10, 1, 8, 44)
PAYLOAD_FIELDS = ("tag", "set", "needT", "source", "vaddr")
EXTRA_FIELDS = (
    "hit", "prefetched", "pfsource", "reqsource", "evict_tag", "evict_set",
    "cdp_vpn_train_valid", "cdp_filter_train_hit", "cdp_filter_train_evict",
    "is_cdp_train", "is_other_train",
)
EXTRA_WIDTHS = (1, 1, 4, 5, 32, 10, 1, 1, 1, 1, 1)

# Each formal point is traceable to the current behavior group, requirement,
# scenarios, and checkpoint. Deferred checkpoints below deliberately have no
# point or bin until both their independent contract and observation exist.
FORMAL_TRACEABILITY = {
    "sample": {
        "phase": ("G-SAMPLE", "Q-SAMPLE", ("S-Q-SAMPLE",), "C-SAMPLE"),
    },
    "fields": {
        "payload": ("G-FIELDS", "Q-FIELDS", ("S-Q-FIELDS",), "C-FIELDS"),
        "isolation": (
            "G-FIELDS", "Q-FIELDS-ISOLATION", ("S-Q-ISOLATION",), "C-ISOLATION"
        ),
    },
    "empty": {
        "origin": ("G-EMPTY", "Q-EMPTY", ("S-Q-EMPTY",), "C-EMPTY"),
    },
    "full": {
        "pressure": ("G-FULL", "Q-FULL", ("S-Q-FULL",), "C-FULL"),
    },
    "middle": {
        "occupancy_x_operation": (
            "G-MIDDLE", "Q-MIDDLE", ("S-Q-MIDDLE",), "C-MIDDLE"
        ),
    },
    "stall": {
        "duration_x_append": ("G-STALL", "Q-STALL", ("S-Q-STALL",), "C-STALL"),
    },
    "fifo": {
        "history": ("G-FIFO", "Q-FIFO", ("S-Q-FIFO",), "C-FIFO"),
    },
    "reset": {
        "async_assert": ("G-RESET", "Q-RESET", ("S-Q-RESET",), "C-RESET"),
        "recovery": ("G-RESET", "Q-RESET", ("S-Q-RESET",), "C-RESET"),
        "held_offer": (
            "G-RESET", "Q-RESET", ("S-Q-RESET", "S-Q-RESET-HELD"), "C-RESET"
        ),
    },
}


def _point(group, point, bins, observation):
    trace = FORMAL_TRACEABILITY[group][point]
    behavior_group, requirement, scenarios, checkpoint = trace
    scenario_text = ", ".join(scenarios)
    labels = tuple(bins)
    if not labels or len(set(labels)) != len(labels):
        raise ValueError(f"Coverage point {group}.{point} needs unique bins")
    return CoverPointDef(
        point,
        {label: Bin.values(label) for label in labels},
        description=(
            f"{behavior_group} / {requirement} / {scenario_text} / "
            f"{checkpoint}: {observation}"
        ),
    )


COVER_GROUPS = {
    "sample": CoverGroupDef("sample", (
        _point(
            "sample", "phase", ("idle_ready", "offer_then_visible", "stalled", "transfer"),
            "Pre-edge V/R/EV and settled V; C-SAMPLE comparison is not coverage proof.",
        ),
    )),
    "fields": CoverGroupDef("fields", (
        _point(
            "fields", "payload",
            ("zero", *(f"{field}_low" for field in PAYLOAD_FIELDS),
             "tag_high", "set_high", "source_high", "vaddr_high", "mixed"),
            "Effective input bits and full-width observations for S-Q-FIELDS.",
        ),
        _point(
            "fields", "isolation", EXTRA_FIELDS,
            "Aligned baseline/perturbed input and effective output trajectories.",
        ),
    )),
    "empty": CoverGroupDef("empty", (
        _point(
            "empty", "origin", ("after_reset", "after_drain"),
            "Empty origin, idle edge, offer, post-edge visibility, next-edge transfer, "
            "and trailing idle.",
        ),
    )),
    "full": CoverGroupDef("full", (
        _point(
            "full", "pressure", ("blocked_full", "pop_while_full", "reuse_next_edge"),
            "Pre-edge occupancy four or three, actual offer, and effective dequeue/head "
            "at the specified phase.",
        ),
    )),
    "middle": CoverGroupDef("middle", (
        _point(
            "middle", "occupancy_x_operation",
            tuple(
                f"{n}_{op}" for n in (1, 2, 3)
                for op in ("push", "pop", "push_pop")
            ),
            "Pre-edge occupancy crossed with actual offer and dequeue; observe the "
            "settled head or empty state.",
        ),
    )),
    "stall": CoverGroupDef("stall", (
        _point(
            "stall", "duration_x_append",
            ("one_no_append", "many_no_append", "one_to_full", "many_to_full"),
            "Consecutive stable waits and the first ready edge, with and without "
            "filling the queue.",
        ),
    )),
    "fifo": CoverGroupDef("fifo", (
        _point(
            "fifo", "history", ("first_round", "wrap_boundary", "second_round"),
            "Two distinct fill/drain rounds in one epoch, including the fourth/fifth "
            "transfers and trailing idle.",
        ),
    )),
    "reset": CoverGroupDef("reset", (
        _point(
            "reset", "async_assert", ("empty", "partial", "full"),
            "V before assertion and after settling, between the same two rising edges.",
        ),
        _point(
            "reset", "recovery", ("new_epoch_transfer",),
            "Release, idle, new offer, settled new head, unique transfer, and trailing idle.",
        ),
        _point(
            "reset", "held_offer", ("quiet", "proposal"),
            "Clock edge while reset is held, followed by matched release/recovery histories.",
        ),
    )),
}

# Deferred checkpoints retain their owners and closure conditions in the specs.
# They contribute no leaf-cover bins or observed outcomes.
DEFERRED_CHECKPOINTS = {
    "C-ORACLE": (
        "Q-OPEN-ORACLE",
        "S-Q-ORACLE",
        "independent interface and per-cycle behavior contract",
    ),
    "C-DOMAIN": (
        "Q-OPEN-DOMAIN",
        "S-Q-DOMAIN",
        "producer encoding, permission, stability, and reset-domain contract",
    ),
    "C-FIELD-CONTRACT": (
        "Q-OPEN-FIELDS",
        "S-Q-FIELD-CONTRACT",
        "field semantics, precision, and parent consumers",
    ),
    "C-FLOW-CONTRACT": (
        "Q-OPEN-FLOW",
        "S-Q-FLOW-CONTRACT",
        "parent producer flow-control and rejection contract",
    ),
    "C-PARENT": (
        "Q-OPEN-PARENT",
        "S-Q-PARENT, S-Q-PARENT-POLICY",
        "both parent instance bindings and system-result handoffs",
    ),
    "C-RAM": (
        "Q-OPEN-RAM",
        "S-Q-RAM",
        "physical RAM reset, write, retention, and coincident-edge obligations",
    ),
}

DEFERRED_BEHAVIOR_GROUPS = {
    "C-ORACLE": ("G-RESPONSIBILITY",),
    "C-DOMAIN": ("G-FIELDS", "G-FULL"),
    "C-FIELD-CONTRACT": ("G-FIELDS", "G-RESPONSIBILITY"),
    "C-FLOW-CONTRACT": ("G-FULL", "G-RESPONSIBILITY"),
    "C-PARENT": ("G-RESPONSIBILITY",),
    "C-RAM": ("G-RESET",),
}

EXPECTED_FORMAL_GROUPS = frozenset({
    "sample", "fields", "empty", "full", "middle", "stall", "fifo", "reset",
})
EXPECTED_BEHAVIOR_GROUPS = frozenset({
    "G-SAMPLE", "G-FIELDS", "G-EMPTY", "G-FULL", "G-MIDDLE", "G-STALL",
    "G-FIFO", "G-RESET", "G-RESPONSIBILITY",
})
EXPECTED_REQUIREMENTS = frozenset({
    "Q-SAMPLE", "Q-FIELDS", "Q-FIELDS-ISOLATION", "Q-EMPTY", "Q-FULL",
    "Q-MIDDLE", "Q-STALL", "Q-FIFO", "Q-RESET", "Q-OPEN-ORACLE",
    "Q-OPEN-DOMAIN", "Q-OPEN-FIELDS", "Q-OPEN-FLOW", "Q-OPEN-PARENT",
    "Q-OPEN-RAM",
})
EXPECTED_CHECKPOINTS = frozenset({
    "C-SAMPLE", "C-FIELDS", "C-ISOLATION", "C-EMPTY", "C-FULL", "C-MIDDLE",
    "C-STALL", "C-FIFO", "C-RESET", "C-ORACLE", "C-DOMAIN",
    "C-FIELD-CONTRACT", "C-FLOW-CONTRACT", "C-PARENT", "C-RAM",
})
EXPECTED_SCENARIOS = frozenset({
    "S-Q-SAMPLE", "S-Q-FIELDS", "S-Q-ISOLATION", "S-Q-EMPTY", "S-Q-FULL",
    "S-Q-MIDDLE", "S-Q-STALL", "S-Q-FIFO", "S-Q-RESET", "S-Q-RESET-HELD",
    "S-Q-ORACLE", "S-Q-DOMAIN", "S-Q-FIELD-CONTRACT", "S-Q-FLOW-CONTRACT",
    "S-Q-PARENT", "S-Q-PARENT-POLICY", "S-Q-RAM",
})


def _validate_coverage_model():
    """Check local traceability bookkeeping; this proves no DUT behavior."""
    if set(COVER_GROUPS) != set(FORMAL_TRACEABILITY):
        raise AssertionError("Formal coverage groups and traceability keys diverge")
    if set(COVER_GROUPS) != set(EXPECTED_FORMAL_GROUPS):
        raise AssertionError("Formal coverage group set differs from the contract")
    if set(DEFERRED_BEHAVIOR_GROUPS) != set(DEFERRED_CHECKPOINTS):
        raise AssertionError("Deferred checkpoint and behavior-group maps diverge")

    formal_behavior_groups = set()
    formal_checkpoints = set()
    formal_scenarios = set()
    requirements = set()
    for group_name, points in FORMAL_TRACEABILITY.items():
        actual = {point.name for point in COVER_GROUPS[group_name].points}
        if actual != set(points):
            raise AssertionError(
                f"Coverage points for {group_name} diverge from traceability"
            )
        for trace in points.values():
            behavior_group, requirement, scenarios, checkpoint = trace
            if not scenarios or len(scenarios) != len(set(scenarios)):
                raise AssertionError(
                    f"Coverage point in {group_name} has missing or repeated scenarios"
                )
            formal_behavior_groups.add(behavior_group)
            requirements.add(requirement)
            formal_checkpoints.add(checkpoint)
            formal_scenarios.update(scenarios)

    if formal_checkpoints & set(DEFERRED_CHECKPOINTS):
        raise AssertionError("Deferred checkpoints cannot create formal bins")

    deferred_behavior_groups = {
        group for groups in DEFERRED_BEHAVIOR_GROUPS.values() for group in groups
    }
    deferred_scenarios = set()
    for checkpoint, entry in DEFERRED_CHECKPOINTS.items():
        requirement, scenario_text, reason = entry
        scenarios = tuple(
            part.strip() for part in scenario_text.split(",") if part.strip()
        )
        if not scenarios or len(scenarios) != len(set(scenarios)) or not reason:
            raise AssertionError(
                f"Deferred checkpoint {checkpoint} needs unique scenarios and a reason"
            )
        requirements.add(requirement)
        deferred_scenarios.update(scenarios)

    all_checkpoints = formal_checkpoints | set(DEFERRED_CHECKPOINTS)
    all_scenarios = formal_scenarios | deferred_scenarios
    if (
        formal_behavior_groups | deferred_behavior_groups
        != EXPECTED_BEHAVIOR_GROUPS
    ):
        raise AssertionError("Behavior-group traceability is inconsistent")
    if requirements != EXPECTED_REQUIREMENTS:
        raise AssertionError("Requirement traceability is inconsistent")
    if all_checkpoints != EXPECTED_CHECKPOINTS:
        raise AssertionError("Checkpoint traceability is inconsistent")
    if all_scenarios != EXPECTED_SCENARIOS:
        raise AssertionError("Scenario traceability is inconsistent")


_validate_coverage_model()


Payload = tuple[int, int, int, int, int]


def _validate_bits(values, widths):
    if values is not None and (
        len(values) != len(widths)
        or any(
            not isinstance(value, int) or not 0 <= value < (1 << width)
            for value, width in zip(values, widths)
        )
    ):
        raise ValueError("Queue monitor sample has an out-of-range or missing field")


@dataclass(frozen=True, kw_only=True)
class QueueEdge:
    """Monitor snapshots of one rising edge and its post-edge settled head.

    The monitor converts actual valid-low payloads to None. Use the input-only
    ledger for epoch and pre-edge occupancy; these are never read from the DUT.
    extras, when supplied, are the 11 actual input fields in EXTRA_FIELDS order.
    """

    cycle: int
    epoch: int
    occupancy: int
    ready: bool
    enq: Payload | None
    before: Payload | None
    after: Payload | None
    reset: bool = False
    extras: tuple[int, ...] | None = None

    def __post_init__(self):
        if self.reset not in (0, 1) or self.ready not in (0, 1):
            raise ValueError("Queue controls need a known 0 or 1")
        if self.cycle < 0 or self.epoch < 0 or not 0 <= self.occupancy <= 4:
            raise ValueError("Queue observation needs a known cycle, epoch and occupancy")
        for payload in (self.enq, self.before, self.after):
            _validate_bits(payload, PAYLOAD_WIDTHS)
        _validate_bits(self.extras, EXTRA_WIDTHS)

    @property
    def transfer(self) -> Payload | None:
        """The real dequeue, using pre-edge V/R and excluding reset edges."""
        return self.before if self.ready and not self.reset else None


@dataclass(frozen=True, kw_only=True)
class ResetTransition:
    """Settled observations of a reset transition between rising edges.

    The monitor records the last rising-edge number at each observation. V
    protects both heads. Epoch and occupancy describe the input history.
    """

    before_cycle: int
    after_cycle: int
    epoch: int
    occupancy: int
    reset_before: bool
    reset_after: bool
    before: Payload | None
    after: Payload | None

    def __post_init__(self):
        if self.reset_before not in (0, 1) or self.reset_after not in (0, 1):
            raise ValueError("Queue reset transition needs known control samples")
        if self.before_cycle < 0 or self.after_cycle < self.before_cycle:
            raise ValueError("Queue reset transition needs ordered cycle numbers")
        if self.epoch < 0 or not 0 <= self.occupancy <= 4:
            raise ValueError("Queue reset transition needs a known input history")
        for payload in (self.before, self.after):
            _validate_bits(payload, PAYLOAD_WIDTHS)


@dataclass(frozen=True, kw_only=True)
class ResetTrial:
    assertion: ResetTransition
    held: QueueEdge
    release: ResetTransition
    recovery: tuple[QueueEdge, QueueEdge, QueueEdge, QueueEdge]


def _consecutive(edges: Sequence[QueueEdge]) -> bool:
    return all(
        second.cycle == first.cycle + 1 and first.epoch == second.epoch
        for first, second in zip(edges, edges[1:])
    )


def _idle_ready(edge: QueueEdge) -> bool:
    return (
        not edge.reset and edge.occupancy == 0 and edge.ready
        and edge.enq is None and edge.before is None and edge.after is None
    )


def _offer_from_empty(edge: QueueEdge, *, ready: bool) -> bool:
    return (
        not edge.reset and edge.occupancy == 0 and edge.ready == ready
        and edge.enq is not None and edge.before is None and edge.after == edge.enq
    )


def _empty_window(edges: Sequence[QueueEdge]) -> bool:
    """Leaf idle, no same-edge bypass, immediate next transfer, and quiet tail."""
    if len(edges) != 4 or not _consecutive(edges):
        return False
    idle, offer, pop, tail = edges
    return (
        _idle_ready(idle) and _offer_from_empty(offer, ready=True)
        and pop.occupancy == 1 and pop.enq is None and pop.transfer == offer.enq
        and pop.after is None and _idle_ready(tail)
    )


_FIELD_PATTERNS = {
    (0, 0, 0, 0, 0): "zero",
    (0xA5C35A81, 0x2D3, 1, 0x96, 0xA123456789B): "mixed",
}
for _index, (_field, _width) in enumerate(zip(PAYLOAD_FIELDS, PAYLOAD_WIDTHS)):
    _FIELD_PATTERNS[
        tuple(int(i == _index) for i in range(5))
    ] = f"{_field}_low"
    if _width > 1:
        _FIELD_PATTERNS[
            tuple((1 << (_width - 1)) if i == _index else 0 for i in range(5))
        ] = f"{_field}_high"


def _assertion_label(window: ResetTransition) -> str | None:
    if (
        window.before_cycle != window.after_cycle or window.reset_before
        or not window.reset_after or window.after is not None
        or (window.before is None) != (window.occupancy == 0)
    ):
        return None
    if window.occupancy == 0:
        return "empty"
    return "full" if window.occupancy == 4 else "partial"


def _reset_recovered(trial: ResetTrial) -> bool:
    assertion, held, release, recovery = (
        trial.assertion,
        trial.held,
        trial.release,
        trial.recovery,
    )
    if _assertion_label(assertion) is None or not _empty_window(recovery):
        return False
    return (
        held.cycle == assertion.after_cycle + 1
        and held.epoch == assertion.epoch + 1
        and held.reset
        and held.occupancy == 0
        and not held.ready
        and held.before is None
        and held.after is None
        and release.before_cycle == release.after_cycle == held.cycle
        and release.epoch == held.epoch
        and release.occupancy == 0
        and release.reset_before
        and not release.reset_after
        and release.before is None
        and release.after is None
        and recovery[0].cycle == release.after_cycle + 1
        and recovery[0].epoch == held.epoch
        and recovery[1].enq != assertion.before
        and recovery[1].enq != held.enq
    )


def _fifo_round(edges: Sequence[QueueEdge]) -> bool:
    fill, drain = edges[:4], edges[4:]
    offered = tuple(edge.enq for edge in fill)
    if len(set(offered)) != 4 or None in offered:
        return False
    return (
        all(
            not edge.reset
            and not edge.ready
            and edge.occupancy == i
            and edge.before == (None if i == 0 else offered[0])
            and edge.after == offered[0]
            for i, edge in enumerate(fill)
        )
        and all(
            edge.enq is None
            and edge.occupancy == 4 - i
            and edge.transfer == offered[i]
            and edge.after == (offered[i + 1] if i < 3 else None)
            for i, edge in enumerate(drain)
        )
    )


class QueueCoverage:
    """Monitor-side sampler. Only capture=True instances publish formal counts."""

    def __init__(self, *, capture: bool = True):
        self._groups = {
            name: definition.instantiate(f"queue.{name}", capture=capture)
            for name, definition in COVER_GROUPS.items()
        }

    def _hit(self, group: str, point: str, label: str) -> str:
        # The SDK reads every point in a group from each sample. The other
        # points have no applicable value during this particular observation.
        sample = {definition.name: None for definition in COVER_GROUPS[group].points}
        sample[point] = label
        self._groups[group].sample(sample)
        return label

    def report(self):
        """Return local Toffee reports, including for capture=False self-checks."""
        return {name: group.report() for name, group in self._groups.items()}

    def sample_edge(
        self, edge: QueueEdge, *, previous: QueueEdge | None = None
    ) -> None:
        """Sample C-SAMPLE, C-FIELDS, C-FULL, and C-MIDDLE on a settled cycle.

        Supply previous from the same monitor stream for the full-boundary reuse
        case. C-FULL's rejection/acceptance is checked by the downstream drain,
        and C-MIDDLE's tail is checked by the corresponding per-item obligation.
        """
        if edge.reset:
            return

        if _idle_ready(edge):
            self._hit("sample", "phase", "idle_ready")
        if _offer_from_empty(edge, ready=True):
            self._hit("sample", "phase", "offer_then_visible")
        if (
            not edge.ready
            and edge.before is not None
            and edge.after == edge.before
        ):
            self._hit("sample", "phase", "stalled")
        if edge.transfer is not None:
            self._hit("sample", "phase", "transfer")

        if _offer_from_empty(edge, ready=False):
            label = _FIELD_PATTERNS.get(edge.enq)
            if label is not None:
                self._hit("fields", "payload", label)

        if (
            edge.occupancy == 4
            and edge.enq is not None
            and edge.before is not None
        ):
            if not edge.ready and edge.after == edge.before:
                self._hit("full", "pressure", "blocked_full")
            if edge.transfer is not None and edge.after is not None:
                self._hit("full", "pressure", "pop_while_full")
        if (
            previous is not None
            and _consecutive((previous, edge))
            and previous.occupancy == 4
            and previous.transfer is not None
            and previous.enq is not None
            and previous.after == edge.before
            and edge.occupancy == 3
            and edge.enq is not None
            and edge.enq != previous.enq
            and edge.transfer is not None
            and edge.after is not None
        ):
            self._hit("full", "pressure", "reuse_next_edge")

        if 1 <= edge.occupancy <= 3 and edge.before is not None:
            if (
                edge.enq is not None
                and not edge.ready
                and edge.after == edge.before
            ):
                op = "push"
            elif (
                edge.enq is None
                and edge.ready
                and (edge.after is None) == (edge.occupancy == 1)
            ):
                op = "pop"
            elif (
                edge.enq is not None
                and edge.ready
                and edge.after is not None
            ):
                if edge.occupancy == 1 and edge.after != edge.enq:
                    return
                op = "push_pop"
            else:
                return
            self._hit(
                "middle", "occupancy_x_operation", f"{edge.occupancy}_{op}"
            )

    def sample_empty(
        self, edges: Sequence[QueueEdge], *, origin: str
    ) -> str | None:
        """Sample C-EMPTY using the model's reset/drain origin for this window."""
        if origin not in ("after_reset", "after_drain"):
            raise ValueError("C-EMPTY needs the input ledger's reset or drain origin")
        if _empty_window(edges):
            return self._hit("empty", "origin", origin)
        return None

    def sample_isolation(
        self, baseline: Sequence[QueueEdge], perturbed: Sequence[QueueEdge]
    ) -> str | None:
        """Sample C-ISOLATION from aligned submit, wait, dequeue, and idle snapshots."""
        if (
            len(baseline) != 4
            or len(perturbed) != 4
            or not _consecutive(baseline)
            or not _consecutive(perturbed)
        ):
            return None
        offer, wait, pop, tail = baseline
        item = offer.enq
        if not (
            _offer_from_empty(offer, ready=False)
            and not wait.reset
            and not wait.ready
            and wait.occupancy == 1
            and wait.enq is None
            and wait.before == wait.after == item
            and pop.enq is None
            and pop.occupancy == 1
            and pop.transfer == item
            and pop.after is None
            and _idle_ready(tail)
        ):
            return None

        def observed(edge):
            return (
                edge.reset,
                edge.occupancy,
                edge.ready,
                edge.enq,
                edge.before,
                edge.after,
            )

        if any(
            observed(left) != observed(right)
            for left, right in zip(baseline, perturbed)
        ):
            return None
        reference, changed = offer.extras, perturbed[0].extras
        if reference != (0,) * len(EXTRA_FIELDS) or changed is None:
            return None
        changed_fields = [i for i, value in enumerate(changed) if value]
        if len(changed_fields) == 1:
            index = changed_fields[0]
            if changed[index] == (1 << EXTRA_WIDTHS[index]) - 1:
                return self._hit("fields", "isolation", EXTRA_FIELDS[index])
        return None

    def sample_stall(self, edges: Sequence[QueueEdge]) -> str | None:
        """Sample C-STALL after the whole wait and its first real ready edge."""
        if len(edges) < 2 or not _consecutive(edges):
            return None
        waits, resume = edges[:-1], edges[-1]
        first = waits[0]
        head = first.before
        if (
            head is None
            or resume.transfer != head
            or resume.enq is not None
            or any(
                edge.reset
                or edge.ready
                or edge.before != head
                or edge.after != head
                for edge in waits
            )
        ):
            return None
        duration = "one" if len(waits) == 1 else "many"
        if (
            first.occupancy == resume.occupancy == 1
            and resume.after is None
            and all(
                edge.enq is None and edge.occupancy == 1 for edge in waits
            )
        ):
            label = f"{duration}_no_append"
        elif (
            resume.occupancy == 4
            and resume.after is not None
            and len(waits) < 4
            and all(
                edge.enq is not None
                and edge.occupancy == 4 - len(waits) + i
                for i, edge in enumerate(waits)
            )
        ):
            label = f"{duration}_to_full"
        else:
            return None
        return self._hit("stall", "duration_x_append", label)

    def sample_fifo(self, edges: Sequence[QueueEdge]) -> tuple[str, ...]:
        """Sample C-FIFO from the monitor's contiguous, same-epoch two-round trace."""
        if len(edges) < 8 or not _consecutive(edges) or not _fifo_round(edges[:8]):
            return ()
        bins = [self._hit("fifo", "history", "first_round")]
        second_start = 8
        while second_start < len(edges) and _idle_ready(edges[second_start]):
            second_start += 1
        second = edges[second_start:]
        if len(second) < 5:
            return tuple(bins)
        first_items = {edge.enq for edge in edges[:4]}
        second_items = {edge.enq for edge in second[:4]}
        if (
            len(second_items) != 4
            or None in second_items
            or first_items & second_items
            or any(
                edge.reset
                or edge.ready
                or edge.occupancy != i
                or edge.after != second[0].enq
                or edge.before != (None if i == 0 else second[0].enq)
                for i, edge in enumerate(second[:4])
            )
            or second[4].occupancy != 4
            or second[4].enq is not None
            or second[4].transfer != second[0].enq
        ):
            return tuple(bins)
        bins.append(self._hit("fifo", "history", "wrap_boundary"))
        if (
            len(second) >= 9
            and _fifo_round(second[:8])
            and all(_idle_ready(edge) for edge in second[8:])
        ):
            bins.append(self._hit("fifo", "history", "second_round"))
        return tuple(bins)

    def sample_reset_assertion(
        self, window: ResetTransition
    ) -> str | None:
        """Sample C-RESET only after monitoring the asynchronous settled window."""
        label = _assertion_label(window)
        if label is not None:
            return self._hit("reset", "async_assert", label)
        return None

    def sample_reset_recovery(
        self, trial: ResetTrial
    ) -> str | None:
        """Sample C-RESET recovery with a quiet held edge and a new-epoch item."""
        if trial.held.enq is None and _reset_recovered(trial):
            return self._hit("reset", "recovery", "new_epoch_transfer")
        return None

    def sample_held_offers(
        self, quiet: ResetTrial, proposal: ResetTrial
    ) -> tuple[str, ...]:
        """Sample the C-RESET held pair once both observed recovery traces exist."""
        if (
            quiet.held.enq is not None
            or proposal.held.enq is None
            or quiet.assertion.occupancy != 2
            or proposal.assertion.occupancy != 2
            or quiet.assertion.before != proposal.assertion.before
            or proposal.held.enq == proposal.assertion.before
            or not _reset_recovered(quiet)
            or not _reset_recovered(proposal)
            or quiet.recovery[1].enq != proposal.recovery[1].enq
        ):
            return ()
        return tuple(
            self._hit("reset", "held_offer", label)
            for label in ("quiet", "proposal")
        )


def check_local_sampling() -> None:
    """Check phase-sensitive classification with synthetic snapshots, locally.

    A subsequent environment self-test can call this without adding formal
    coverage. These samples exercise the sampler only; the DUT and checker
    use their own positive and negative controls.
    """
    from dataclasses import replace

    local = QueueCoverage(capture=False)
    item = (0x101, 0x21, 1, 0x41, 0x801)
    idle = QueueEdge(
        cycle=1, epoch=0, occupancy=0, ready=True,
        enq=None, before=None, after=None,
    )
    offer = replace(idle, cycle=2, enq=item, after=item)
    pop = replace(idle, cycle=3, occupancy=1, before=item)
    tail = replace(idle, cycle=4)
    empty_windows = (
        (idle, replace(offer, before=item), pop, tail),  # Same-edge bypass.
        (idle, offer, replace(pop, ready=False), tail),  # No actual transfer.
        (idle, offer, pop, replace(tail, before=item)),  # Duplicate transfer.
    )
    empty_before = local.report()["empty"]
    for invalid in empty_windows:
        assert local.sample_empty(invalid, origin="after_reset") is None
    assert local.report()["empty"] == empty_before
    assert local.sample_empty((idle, offer, pop, tail), origin="after_reset") == "after_reset"
    assert local.report()["empty"] != empty_before

    assertion = ResetTransition(
        before_cycle=8, after_cycle=8, epoch=0, occupancy=1,
        reset_before=False, reset_after=True,
        before=item, after=None,
    )
    reset_before = local.report()["reset"]
    assert local.sample_reset_assertion(replace(assertion, after_cycle=9)) is None
    assert local.sample_reset_assertion(replace(assertion, after=item)) is None
    assert local.report()["reset"] == reset_before
    assert local.sample_reset_assertion(assertion) == "partial"
    assert local.report()["reset"] != reset_before
