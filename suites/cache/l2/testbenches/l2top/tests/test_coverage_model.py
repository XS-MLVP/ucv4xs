"""Contract and sampling checks for the current L2Top functional coverage model."""

from suites.cache.l2 import ROOT as SUITE_ROOT

import re
from pathlib import Path

import pytest
import yaml

from suites.cache.l2.testbenches.l2top.coverage import (
    CHECKPOINT_BINDINGS,
    DEFERRED_GROUP_SPECS,
    FORMAL_GROUP_DEFS,
    SAMPLE_CASES,
    L2TopCoverage,
)


pytestmark = pytest.mark.selftest

_ASSOCIATION = re.compile(r"^\[([^\]]+)\]")
_CK_ID = re.compile(r"CK-[A-Z0-9-]+")


def _contract(relative_path):
    project = SUITE_ROOT
    markdown = (project / relative_path).read_text(encoding="utf-8")
    return yaml.safe_load(markdown.split("```yaml\n", 1)[1].split("```", 1)[0])


def _contracts():
    design = _contract("docs/spec/design/l2top.md")
    verification = _contract("docs/spec/verification/l2top.md")
    return design, verification


def _checkpoint_ids_in(description):
    match = _ASSOCIATION.match(description)
    if match is None:
        return set()
    return set(_CK_ID.findall(match.group(1)))


def test_contract_traceability_and_group_identity():
    design, verification = _contracts()
    groups = {row["id"]: tuple(row["requirements"])
              for row in design["behavior_groups"]}
    requirements = {row["id"] for row in design["requirements"]}
    checkpoints = {row["id"]: row["requirement"] for row in design["checkpoints"]}
    scenarios = {row["id"]: row for row in verification["scenarios"]}

    assert set(FORMAL_GROUP_DEFS) | set(DEFERRED_GROUP_SPECS) == set(groups)
    assert not (set(FORMAL_GROUP_DEFS) & set(DEFERRED_GROUP_SPECS))
    assigned = [item for items in groups.values() for item in items]
    assert len(assigned) == len(requirements)
    assert set(assigned) == requirements
    assert set(CHECKPOINT_BINDINGS) == set(checkpoints)
    assert {row["checkpoint"] for row in verification["behavior_matrix"]} == set(checkpoints)
    assert {row["scenario"] for row in verification["behavior_matrix"]} == set(scenarios)

    requirement_group = {
        requirement: group
        for group, items in groups.items()
        for requirement in items
    }
    for checkpoint, binding in CHECKPOINT_BINDINGS.items():
        scenario = scenarios[binding.scenario]
        assert binding.requirement == checkpoints[checkpoint]
        assert binding.requirement == scenario["requirement"]
        assert binding.group == requirement_group[binding.requirement]
        assert binding.scope == scenario["status"]
        assert bool(binding.comparison)
        if binding.scope == "deferred":
            assert checkpoint not in SAMPLE_CASES
        else:
            assert checkpoint in SAMPLE_CASES
            assert SAMPLE_CASES[checkpoint]


def test_defined_points_and_crosses_are_associated_and_reachable():
    design, verification = _contracts()
    checkpoint_ids = {row["id"] for row in design["checkpoints"]}
    checkpoint_by_requirement = {
        row["requirement"]: row["id"] for row in design["checkpoints"]
    }
    active_checkpoints = {
        checkpoint_by_requirement[scenario["requirement"]]
        for scenario in verification["scenarios"]
        if scenario["status"] == "active"
    }
    coverage = L2TopCoverage(capture=False)
    assert tuple(coverage.formal_groups) == tuple(FORMAL_GROUP_DEFS)
    assert len(coverage.execution_groups) == len(FORMAL_GROUP_DEFS)

    observed_associations = set()
    deferred_checkpoints = {
        checkpoint
        for spec in DEFERRED_GROUP_SPECS.values()
        for checkpoint in spec.checkpoints
    }
    for group_id, group in coverage.formal_groups.items():
        report = group.report()
        schema_points = report["schema"]["points"]
        schema_crosses = report["schema"]["crosses"]
        assert schema_points or schema_crosses
        for point in schema_points:
            linked = _checkpoint_ids_in(point["description"])
            assert linked
            assert linked <= checkpoint_ids
            if linked & (checkpoint_ids - active_checkpoints):
                assert point["weight"] == 0
            assert point["goal"] == 100
            assert point["bins"]
            assert all(item["kind"] == "normal" and item["at_least"] == 1
                       for item in point["bins"])
            observed_associations |= linked
        for cross in schema_crosses:
            linked = _checkpoint_ids_in(cross["description"])
            assert linked
            assert linked <= checkpoint_ids
            assert linked <= observed_associations
            assert cross["goal"] == 100
            assert not cross["ignore"]
            observed_associations |= linked

    assert active_checkpoints <= observed_associations
    assert observed_associations <= checkpoint_ids
    assert checkpoint_ids - observed_associations == deferred_checkpoints

    assert deferred_checkpoints == checkpoint_ids - active_checkpoints - {"CK-PERF-EVENTS"}
    for group_id, spec in DEFERRED_GROUP_SPECS.items():
        group = next(row for row in design["behavior_groups"] if row["id"] == group_id)
        assert set(spec.requirements) == set(group["requirements"])
        assert spec.reason.startswith("Deferred:")
        assert spec.candidates

    # Every positive-weight definition is reached by real-case sampling, but
    # this synthetic capture=False pass is only a definition consistency check.
    for checkpoint, cases in SAMPLE_CASES.items():
        for case in cases:
            coverage.record_comparison(checkpoint, case, metadata={"selftest": True})

    for group_id, group in coverage.formal_groups.items():
        report = group.report()
        schema_points = {point["name"]: point
                         for point in report["schema"]["points"]}
        schema_crosses = {cross["name"]: cross
                          for cross in report["schema"]["crosses"]}
        positive_points = [point for point in report["points"]
                           if schema_points[point["name"]]["weight"] > 0]
        positive_crosses = [cross for cross in report["crosses"]
                            if schema_crosses[cross["name"]].get("weight", 1) > 0]
        if positive_points or positive_crosses:
            assert report["goal"] == 100, group_id
            assert report["goal_met"], group_id
            assert report["items_goal_met"], group_id
            assert not report["has_illegal"], group_id
            for point in positive_points:
                assert point["goal"] == 100
                assert point["goal_met"], f"{group_id}.{point['name']}"
            for cross in positive_crosses:
                assert cross["goal"] == 100
                assert cross["goal_met"], f"{group_id}.{cross['name']}"

    perf = coverage.formal_groups["FG-PERF"].report()
    perf_schema = {point["name"]: point for point in perf["schema"]["points"]}
    perf_report = {point["name"]: point for point in perf["points"]}
    assert perf_schema["perf_events_open"]["weight"] == 0
    assert len(perf_report["perf_events_open"]["counts"]) == 64
    assert all(count == 0
               for count in perf_report["perf_events_open"]["counts"].values())

    for group_id in ("FG-CHI", "FG-L1L2", "FG-SPECSINK",
                     "FG-L2CORE", "FG-PREFETCH", "FG-DFT"):
        assert group_id not in coverage.formal_groups
        assert group_id in DEFERRED_GROUP_SPECS


def test_compare_records_actual_case_before_reporting_failure():
    coverage = L2TopCoverage(capture=False)
    with pytest.raises(AssertionError, match="CK-WFI-STAGE/wfi_rise"):
        coverage.compare_and_record(
            "CK-WFI-STAGE", "wfi_rise", expected=1, actual=0,
            metadata={"nodeid": "M-WFI-DELAY"},
        )

    point = next(
        point for point in coverage.formal_groups["FG-CORE-STAGE"].report()["points"]
        if point["name"] == "wfi_action"
    )
    assert point["counts"]["rise"] == 1


def test_open_checkpoint_cannot_receive_a_formal_hit():
    coverage = L2TopCoverage(capture=False)
    with pytest.raises(ValueError, match="OPEN/deferred"):
        coverage.record_comparison("CK-CHI-FLIT", "fabricated")
