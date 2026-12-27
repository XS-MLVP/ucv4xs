"""Functional coverage for the int_buffer leaf-level contract.

The monitor is the only production caller of :class:`IntBufferCoverage`.
It passes a stable snapshot after the corresponding event or quiet-window
comparison has completed. Coverage definitions describe candidate behavior
from the verification contract. They do not close the four deferred
production-domain and integration obligations.

Current target: public-9b0eeb0a5 DefaultConfig, plic/int_buffer (IntBuffer).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bin, CrossDef, CoverGroupDef, CoverPointDef


# The SDK declares cross membership using cover-point bin names, not raw
# values. Preserve all the contract's explicitly selected combinations.
_SPECIAL_BIN_NAMES = {
    "IB-C-RESET-ASSERT": {
        "pre_output": {1: "high_prestate"},
        "assert_input": {1: "high_input"},
        "post_output": {0: "cleared"},
    },
    "IB-C-RESET-PRIORITY": {
        "edge_output": {0: "reset_kept_output_low"},
    },
    "IB-C-RESET-RELEASE": {
        "pre_output": {0: "reset_cleared_prestate"},
        "release_input": {1: "high_input"},
        "post_output": {0: "zero_retained_after_release"},
    },
    "IB-C-RESET-FIRST-SAMPLE": {
        "pre_edge_output": {0: "zero_before_first_edge"},
    },
}


def CoverCrossDef(name, points, *, bins, description):
    """Adapt named value tuples to the SDK's CrossDef.include API."""
    special = _SPECIAL_BIN_NAMES.get(description, {})
    include = tuple(
        tuple(
            special[point][value] if point in special
            else {0: "zero", 1: "one"}[value] if isinstance(value, int)
            else value
            for point, value in zip(points, values, strict=True)
        )
        for values in bins.values()
    )
    return CrossDef(name, points, include=include, description=description)


def _binary_point(name: str, description: str) -> CoverPointDef:
    return CoverPointDef(
        name,
        {"zero": Bin.values(0), "one": Bin.values(1)},
        description=description,
    )


SAMPLE_GROUP = CoverGroupDef(
    "int_buffer.sample",
    (
        _binary_point("input_value", "IB-C-SAMPLE"),
        _binary_point("previous_output", "IB-C-SAMPLE"),
        _binary_point("sampled_output", "IB-C-SAMPLE"),
        CoverPointDef(
            "transition",
            {
                "zero_to_one": Bin.values("0->1"),
                "one_to_zero": Bin.values("1->0"),
            },
            description="IB-C-SAMPLE",
        ),
    ),
    crosses=(
        CoverCrossDef(
            "input_to_sampled_output",
            ("input_value", "sampled_output"),
            bins={
                "sample_zero": (0, 0),
                "sample_one": (1, 1),
            },
            description="IB-C-SAMPLE",
        ),
        CoverCrossDef(
            "transition_by_prior_output",
            ("previous_output", "input_value", "sampled_output"),
            bins={
                "zero_to_one": (0, 1, 1),
                "one_to_zero": (1, 0, 0),
            },
            description="IB-C-SAMPLE",
        ),
    ),
)

HOLD_GROUP = CoverGroupDef(
    "int_buffer.hold",
    (
        CoverPointDef(
            "clock_phase",
            {"low": Bin.values("low"), "high": Bin.values("high")},
            description="IB-C-HOLD",
        ),
        _binary_point("held_output", "IB-C-HOLD"),
        _binary_point("opposite_input", "IB-C-HOLD"),
        CoverPointDef(
            "input_polarity",
            {
                "input_low": Bin.values("input_low"),
                "input_high": Bin.values("input_high"),
            },
            description="IB-C-HOLD",
        ),
    ),
    crosses=(
        CoverCrossDef(
            "phase_held_value_input_polarity",
            ("clock_phase", "held_output", "opposite_input"),
            bins={
                "low_hold_zero_against_one": ("low", 0, 1),
                "low_hold_one_against_zero": ("low", 1, 0),
                "high_hold_zero_against_one": ("high", 0, 1),
                "high_hold_one_against_zero": ("high", 1, 0),
            },
            description="IB-C-HOLD",
        ),
    ),
)

RESET_ASSERT_GROUP = CoverGroupDef(
    "int_buffer.reset_assert",
    (
        CoverPointDef(
            "clock_phase",
            {"low": Bin.values("low"), "high": Bin.values("high")},
            description="IB-C-RESET-ASSERT",
        ),
        CoverPointDef(
            "pre_output",
            {"high_prestate": Bin.values(1)},
            description="IB-C-RESET-ASSERT",
        ),
        CoverPointDef(
            "assert_input",
            {"high_input": Bin.values(1)},
            description="IB-C-RESET-ASSERT",
        ),
        CoverPointDef(
            "post_output",
            {"cleared": Bin.values(0)},
            description="IB-C-RESET-ASSERT",
        ),
    ),
    crosses=(
        CoverCrossDef(
            "independent_assert_from_high_prestate",
            ("pre_output", "clock_phase", "assert_input", "post_output"),
            bins={
                "high_prestate_high_input_clears_low_phase": (1, "low", 1, 0),
                "high_prestate_high_input_clears_high_phase": (1, "high", 1, 0),
            },
            description="IB-C-RESET-ASSERT",
        ),
    ),
)

RESET_PRIORITY_GROUP = CoverGroupDef(
    "int_buffer.reset_priority",
    (
        CoverPointDef(
            "edge_order",
            {
                "reset_asserted_before_rising_edge": Bin.values(
                    "reset_asserted_before_rising_edge"
                )
            },
            description="IB-C-RESET-PRIORITY",
        ),
        _binary_point("edge_input", "IB-C-RESET-PRIORITY"),
        CoverPointDef(
            "edge_output",
            {"reset_kept_output_low": Bin.values(0)},
            description="IB-C-RESET-PRIORITY",
        ),
    ),
    crosses=(
        CoverCrossDef(
            "rising_edge_input_while_reset_high",
            ("edge_order", "edge_input", "edge_output"),
            bins={
                "low_input_keeps_zero": (
                    "reset_asserted_before_rising_edge",
                    0,
                    0,
                ),
                "high_input_keeps_zero": (
                    "reset_asserted_before_rising_edge",
                    1,
                    0,
                ),
            },
            description="IB-C-RESET-PRIORITY",
        ),
    ),
)

RESET_RELEASE_GROUP = CoverGroupDef(
    "int_buffer.reset_release",
    (
        CoverPointDef(
            "clock_phase",
            {"low": Bin.values("low"), "high": Bin.values("high")},
            description="IB-C-RESET-RELEASE",
        ),
        CoverPointDef(
            "pre_output",
            {"reset_cleared_prestate": Bin.values(0)},
            description="IB-C-RESET-RELEASE",
        ),
        CoverPointDef(
            "release_input",
            {"high_input": Bin.values(1)},
            description="IB-C-RESET-RELEASE",
        ),
        CoverPointDef(
            "post_output",
            {"zero_retained_after_release": Bin.values(0)},
            description="IB-C-RESET-RELEASE",
        ),
    ),
    crosses=(
        CoverCrossDef(
            "release_without_clock_edge",
            ("clock_phase", "pre_output", "release_input", "post_output"),
            bins={
                "low_phase_zero_retained_with_high_input": ("low", 0, 1, 0),
                "high_phase_zero_retained_with_high_input": ("high", 0, 1, 0),
            },
            description="IB-C-RESET-RELEASE",
        ),
    ),
)

RESET_FIRST_SAMPLE_GROUP = CoverGroupDef(
    "int_buffer.reset_first_sample",
    (
        _binary_point("first_edge_input", "IB-C-RESET-FIRST-SAMPLE"),
        CoverPointDef(
            "pre_edge_output",
            {"zero_before_first_edge": Bin.values(0)},
            description="IB-C-RESET-FIRST-SAMPLE",
        ),
        _binary_point("post_edge_output", "IB-C-RESET-FIRST-SAMPLE"),
    ),
    crosses=(
        CoverCrossDef(
            "first_rising_edge_samples_both_values",
            ("first_edge_input", "pre_edge_output", "post_edge_output"),
            bins={
                "first_edge_samples_zero": (0, 0, 0),
                "first_edge_samples_one": (1, 0, 1),
            },
            description="IB-C-RESET-FIRST-SAMPLE",
        ),
    ),
)

FORMAL_GROUPS = (
    SAMPLE_GROUP,
    HOLD_GROUP,
    RESET_ASSERT_GROUP,
    RESET_PRIORITY_GROUP,
    RESET_RELEASE_GROUP,
    RESET_FIRST_SAMPLE_GROUP,
)

FORMAL_CHECKPOINTS = {
    "IB-SC-SAMPLE": "IB-C-SAMPLE",
    "IB-SC-HOLD": "IB-C-HOLD",
    "IB-SC-RESET-ASSERT": "IB-C-RESET-ASSERT",
    "IB-SC-RESET-PRIORITY": "IB-C-RESET-PRIORITY",
    "IB-SC-RESET-RELEASE": "IB-C-RESET-RELEASE",
    "IB-SC-RESET-FIRST-SAMPLE": "IB-C-RESET-FIRST-SAMPLE",
}

FUNCTIONAL_COVERAGE_POLICY = {
    "default_goal_percent": 100,
    "positive_weight": 1,
    "ignored_bins": (),
    "excluded_cross_combinations": (
        "Only verification-contract tuples are declared in each cross. "
        "Unreachable Cartesian combinations are outside that cross definition."
    ),
    "credit_rule": (
        "A bin is sampled only from an actual monitor snapshot after its "
        "fields have been compared. Coverage reach does not imply PASS."
    ),
}

SCENARIO_TRACE = {
    "IB-SC-SAMPLE": {
        "requirement": "IB-SAMPLE",
        "checkpoint": "IB-C-SAMPLE",
        "stimulus": "Adjacent rising edges sample 0->1 and 1->0 with stable input.",
        "event": "rising_edge_after_settle",
        "phase": "post-edge settled snapshot, before the next driver action",
        "fields": ("clock", "reset", "auto_in_0", "auto_out_0", "previous_output"),
        "comparison": "actual output against the current stable input sample",
        "completion": "data-change, pre-edge, and post-edge snapshots for both edges",
    },
    "IB-SC-HOLD": {
        "requirement": "IB-HOLD",
        "checkpoint": "IB-C-HOLD",
        "stimulus": "Known 0/1 sample with opposite input in low/high quiet windows.",
        "event": ("input_change_after_settle", "falling_edge_after_settle"),
        "phase": "stable low or high clock phase",
        "fields": ("clock", "reset", "auto_in_0", "auto_out_0", "previous_output"),
        "comparison": "actual output against the prior rising-edge sample",
        "completion": "both held values in both phases, plus high-phase falling edge",
    },
    "IB-SC-RESET-ASSERT": {
        "requirement": "IB-RESET-ASSERT",
        "checkpoint": "IB-C-RESET-ASSERT",
        "stimulus": "Known high output and high input; assert reset with clock fixed.",
        "event": "reset_assert_after_settle",
        "phase": "stable low or high clock phase",
        "fields": ("clock", "reset", "auto_in_0", "auto_out_0", "previous_output"),
        "comparison": "high prestate before assertion and zero after assertion",
        "completion": "assertion settles before any clock edge",
    },
    "IB-SC-RESET-PRIORITY": {
        "requirement": "IB-RESET-PRIORITY",
        "checkpoint": "IB-C-RESET-PRIORITY",
        "stimulus": "Assert reset independently, then apply 0 and 1 over rising edges.",
        "event": "rising_edge_after_settle",
        "phase": "reset already high before the rising edge",
        "fields": ("clock", "reset", "auto_in_0", "auto_out_0"),
        "comparison": "actual output remains zero for both edge input values",
        "completion": "input-change snapshot and both pre/post-edge comparisons",
    },
    "IB-SC-RESET-RELEASE": {
        "requirement": "IB-RESET-RELEASE",
        "checkpoint": "IB-C-RESET-RELEASE",
        "stimulus": "Release reset with high input and fixed clock after zero prestate.",
        "event": "reset_release_after_settle",
        "phase": "stable low or high clock phase",
        "fields": ("clock", "reset", "auto_in_0", "auto_out_0", "previous_output"),
        "comparison": "zero before, just after, and during the settled release window",
        "completion": "release and following quiet-window comparisons before any edge",
    },
    "IB-SC-RESET-FIRST-SAMPLE": {
        "requirement": "IB-RESET-FIRST-SAMPLE",
        "checkpoint": "IB-C-RESET-FIRST-SAMPLE",
        "stimulus": "After separate release, first rising edge carries input 0 or 1.",
        "event": "first_rising_edge_after_release",
        "phase": "first rising edge after release, before any later edge",
        "fields": ("clock", "reset", "auto_in_0", "auto_out_0", "previous_output"),
        "comparison": "zero before edge and output equal to first-edge input after settle",
        "completion": "release, stable input, pre-edge, and first post-edge snapshots",
    },
}

DEFERRED_OBLIGATIONS = {
    "IB-SC-INPUT-DOMAIN": {
        "requirement": "IB-OPEN-INPUT-DOMAIN",
        "owner": "interface/design owner",
        "reason": (
            "The baseline producer connection, data meaning, encoding, "
            "and legal stability window are not supplied."
        ),
    },
    "IB-SC-RESET-TIMING": {
        "requirement": "IB-OPEN-RESET-TIMING",
        "owner": "reset/parent owner",
        "reason": (
            "The baseline reset topology, pulse width, recovery constraints, "
            "and exact simultaneous-event rules are not supplied."
        ),
    },
    "IB-SC-STARTUP": {
        "requirement": "IB-OPEN-STARTUP",
        "owner": "reset and consumer owners",
        "reason": (
            "The startup sequence, first valid output point, and consumer "
            "permission for the first read are not supplied."
        ),
    },
    "IB-SC-INTEGRATION": {
        "requirement": "IB-OPEN-INTEGRATION",
        "owner": "integration owner",
        "reason": (
            "The baseline parent instance, receiving contract, field mapping, "
            "clock domain, and consumer read point are not supplied."
        ),
    },
}


# Deferred checkpoints stay visible for traceability but have no cover group,
# bins, crosses, or sampling route. Their OPEN requirements receive no coverage
# credit until their owners provide the missing independent input.
DEFERRED_CHECKPOINTS = {
    "IB-C-INPUT-DOMAIN": {
        "scenario": "IB-SC-INPUT-DOMAIN",
        "requirement": "IB-OPEN-INPUT-DOMAIN",
        "owner": DEFERRED_OBLIGATIONS["IB-SC-INPUT-DOMAIN"]["owner"],
        "reason": DEFERRED_OBLIGATIONS["IB-SC-INPUT-DOMAIN"]["reason"],
        "coverage_credit": False,
    },
    "IB-C-RESET-TIMING": {
        "scenario": "IB-SC-RESET-TIMING",
        "requirement": "IB-OPEN-RESET-TIMING",
        "owner": DEFERRED_OBLIGATIONS["IB-SC-RESET-TIMING"]["owner"],
        "reason": DEFERRED_OBLIGATIONS["IB-SC-RESET-TIMING"]["reason"],
        "coverage_credit": False,
    },
    "IB-C-STARTUP": {
        "scenario": "IB-SC-STARTUP",
        "requirement": "IB-OPEN-STARTUP",
        "owner": DEFERRED_OBLIGATIONS["IB-SC-STARTUP"]["owner"],
        "reason": DEFERRED_OBLIGATIONS["IB-SC-STARTUP"]["reason"],
        "coverage_credit": False,
    },
    "IB-C-INTEGRATION": {
        "scenario": "IB-SC-INTEGRATION",
        "requirement": "IB-OPEN-INTEGRATION",
        "owner": DEFERRED_OBLIGATIONS["IB-SC-INTEGRATION"]["owner"],
        "reason": DEFERRED_OBLIGATIONS["IB-SC-INTEGRATION"]["reason"],
        "coverage_credit": False,
    },
}


@dataclass(frozen=True)
class MonitorSnapshot:
    """One copied pin snapshot tied to an observed monitor event."""

    event_id: str
    scenario: str
    checkpoint: str
    phase: str
    event: str
    clock: int
    reset: int
    auto_in_0: int
    auto_out_0: int
    previous_output: int | None = None
    comparison_checked: bool = False

    def __post_init__(self) -> None:
        _bit(self.clock, "clock")
        _bit(self.reset, "reset")
        _bit(self.auto_in_0, "auto_in_0")
        _bit(self.auto_out_0, "auto_out_0")
        if self.phase not in {"low", "high"}:
            raise ValueError("monitor snapshots require a stable low or high phase")
        actual_phase = "high" if self.clock else "low"
        if self.phase != actual_phase:
            raise ValueError("snapshot phase must match the captured clock value")


class IntBufferCoverage:
    """Consume each checked monitor snapshot once and sample applicable bins."""

    def __init__(self, *, capture: bool = True) -> None:
        self.capture = capture
        self.groups = {
            definition.name: definition.instantiate(
                definition.name,
                capture=capture,
            )
            for definition in FORMAL_GROUPS
        }
        self._seen_event_ids: set[str] = set()

    def sample_snapshot(self, snapshot: MonitorSnapshot) -> bool:
        """Sample a checked event snapshot, returning whether it was consumed.

        A monitor must call this once from its actual snapshot-consumer path,
        after comparing the observed output against an independent expected
        value. Setup writes, fixture reset, planned events, and duplicate
        monitor delivery are ignored or rejected.
        """
        if not self.capture:
            return False
        if snapshot.scenario not in FORMAL_CHECKPOINTS:
            return False
        if snapshot.checkpoint != FORMAL_CHECKPOINTS[snapshot.scenario]:
            raise ValueError("snapshot scenario/checkpoint mapping is inconsistent")
        if not snapshot.comparison_checked:
            return False
        if not snapshot.event_id:
            raise ValueError("a sampled monitor snapshot requires an event_id")
        if snapshot.event_id in self._seen_event_ids:
            raise ValueError(f"duplicate monitor event_id: {snapshot.event_id}")
        self._seen_event_ids.add(snapshot.event_id)

        if snapshot.scenario == "IB-SC-SAMPLE":
            self._sample_sample(snapshot)
        elif snapshot.scenario == "IB-SC-HOLD":
            self._sample_hold(snapshot)
        elif snapshot.scenario == "IB-SC-RESET-ASSERT":
            self._sample_reset_assert(snapshot)
        elif snapshot.scenario == "IB-SC-RESET-PRIORITY":
            self._sample_reset_priority(snapshot)
        elif snapshot.scenario == "IB-SC-RESET-RELEASE":
            self._sample_reset_release(snapshot)
        elif snapshot.scenario == "IB-SC-RESET-FIRST-SAMPLE":
            self._sample_first_sample(snapshot)
        return True

    def report(self) -> Mapping[str, Any]:
        """Return local Toffee reports for auxiliary self-check assertions."""
        return {
            name: group.report()
            for name, group in self.groups.items()
        }

    def _sample_sample(self, snapshot: MonitorSnapshot) -> None:
        if snapshot.event != "rising_edge_after_settle":
            return
        if snapshot.reset != 0 or snapshot.previous_output is None:
            return
        previous = _bit(snapshot.previous_output, "previous_output")
        sampled_input = _bit(snapshot.auto_in_0, "auto_in_0")
        sampled_output = _bit(snapshot.auto_out_0, "auto_out_0")
        self.groups["int_buffer.sample"].sample({
            "input_value": sampled_input,
            "previous_output": previous,
            "sampled_output": sampled_output,
            "transition": f"{previous}->{sampled_input}",
        })

    def _sample_hold(self, snapshot: MonitorSnapshot) -> None:
        if snapshot.event not in {
            "input_change_after_settle",
            "falling_edge_after_settle",
        }:
            return
        if snapshot.reset != 0 or snapshot.previous_output is None:
            return
        held_output = _bit(snapshot.previous_output, "previous_output")
        input_value = _bit(snapshot.auto_in_0, "auto_in_0")
        if _bit(snapshot.auto_out_0, "auto_out_0") != held_output:
            return
        if input_value == held_output:
            return
        if snapshot.phase not in {"low", "high"}:
            raise ValueError("hold snapshots require a stable low or high phase")
        self.groups["int_buffer.hold"].sample({
            "clock_phase": snapshot.phase,
            "held_output": held_output,
            "opposite_input": input_value,
            "input_polarity": f"input_{'high' if input_value else 'low'}",
        })

    def _sample_reset_assert(self, snapshot: MonitorSnapshot) -> None:
        if snapshot.event != "reset_assert_after_settle":
            return
        if snapshot.reset != 1 or snapshot.previous_output is None:
            return
        pre_output = _bit(snapshot.previous_output, "previous_output")
        post_output = _bit(snapshot.auto_out_0, "auto_out_0")
        input_value = _bit(snapshot.auto_in_0, "auto_in_0")
        if snapshot.phase not in {"low", "high"}:
            raise ValueError("reset assertion requires a stable low or high phase")
        self.groups["int_buffer.reset_assert"].sample({
            "clock_phase": snapshot.phase,
            "pre_output": pre_output,
            "assert_input": input_value,
            "post_output": post_output,
        })

    def _sample_reset_priority(self, snapshot: MonitorSnapshot) -> None:
        if snapshot.event != "rising_edge_after_settle":
            return
        if snapshot.reset != 1:
            return
        self.groups["int_buffer.reset_priority"].sample({
            "edge_order": "reset_asserted_before_rising_edge",
            "edge_input": _bit(snapshot.auto_in_0, "auto_in_0"),
            "edge_output": _bit(snapshot.auto_out_0, "auto_out_0"),
        })

    def _sample_reset_release(self, snapshot: MonitorSnapshot) -> None:
        if snapshot.event != "reset_release_after_settle":
            return
        if snapshot.reset != 0 or snapshot.previous_output is None:
            return
        if snapshot.phase not in {"low", "high"}:
            raise ValueError("reset release requires a stable low or high phase")
        self.groups["int_buffer.reset_release"].sample({
            "clock_phase": snapshot.phase,
            "pre_output": _bit(snapshot.previous_output, "previous_output"),
            "release_input": _bit(snapshot.auto_in_0, "auto_in_0"),
            "post_output": _bit(snapshot.auto_out_0, "auto_out_0"),
        })

    def _sample_first_sample(self, snapshot: MonitorSnapshot) -> None:
        if snapshot.event != "first_rising_edge_after_release":
            return
        if snapshot.reset != 0 or snapshot.previous_output is None:
            return
        self.groups["int_buffer.reset_first_sample"].sample({
            "first_edge_input": _bit(snapshot.auto_in_0, "auto_in_0"),
            "pre_edge_output": _bit(snapshot.previous_output, "previous_output"),
            "post_edge_output": _bit(snapshot.auto_out_0, "auto_out_0"),
        })


def new_coverage_selfcheck(
    definition: CoverGroupDef,
    instance_name: str,
) -> Any:
    """Create an isolated capture=False group for local coverage assertions."""
    return definition.instantiate(instance_name, capture=False)


def _bit(value: int, field_name: str) -> int:
    if value not in (0, 1, False, True):
        raise ValueError(f"{field_name} must be a single binary value")
    return int(value)
