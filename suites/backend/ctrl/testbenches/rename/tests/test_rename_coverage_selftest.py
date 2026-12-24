"""Self-check of the Rename functional coverage model (no DUT functional credit).

Run with:  pytest tests/test_coverage_selftest.py  (marker: selftest)

This test validates the *declaration* layer only:

* the eight COV-* targets, eight formal groups and the one-to-one
  cover point <-> PointSpec mapping agree;
* every C-*/R-* identifier is defined and present in the corresponding Toffee
  description so the requirement -> checkpoint -> coverage item -> sampling
  chain is machine checkable;
* formal points contain only explicit normal bins: no Bin.default()/ignore()
  fallback and no default/ignore bin names;
* build_sample() rejects missing, unknown and non-int keys instead of letting a
  sample fall into a catch-all;
* GAPS keeps the inferred residual items (OPEN-PERF-01, OPEN-RAT-VL-01,
  OPEN-CAP-01) and COV-PERF only models the four documented occupancy intervals;
* the auxiliary capture=False SELFTEST_GROUP really samples and reports,
  including the unmatched negative control.

It never samples a formal group and never claims functional coverage or DUT
correctness.  Real sampling is the job of the later environment/case stages.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_MODULE_PATH = pathlib.Path(__file__).resolve().parents[1] / "coverage.py"


def _load_coverage_model():
    spec = importlib.util.spec_from_file_location("rename_coverage_model", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    # The module uses @dataclass with postponed annotations; dataclasses looks
    # the module up by cls.__module__, so register it before execution.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cov = _load_coverage_model()

# Auxiliary model self-check only: never DUT functional credit.
pytestmark = pytest.mark.selftest

EXPECTED_TARGETS = {
    "COV-NORMAL",
    "COV-MOVE",
    "COV-FUSION",
    "COV-BOUNDARY",
    "COV-PERF",
    "COV-CONFIG",
    "COV-RECOVERY",
    "COV-STALL",
}


def _definition_points():
    for group_name, definition in cov.FORMAL_GROUPS_BY_NAME.items():
        for point in definition.points:
            yield group_name, point


def _spec_by_pair():
    return {(spec.group, spec.point): spec for spec in cov.POINT_SPECS}


def _point_names(group_name):
    return [spec.point for spec in cov._POINTS_BY_GROUP[group_name]]


def test_targets_groups_and_points_line_up():
    assert _MODULE_PATH.is_file()
    assert set(cov.COV_TARGETS) == EXPECTED_TARGETS
    assert set(cov.FORMAL_GROUPS_BY_NAME) == set(cov.GROUP_SPECS_BY_NAME)
    assert len(cov.FORMAL_GROUPS) == 8
    assert len(cov.GROUP_SPECS) == 8
    assert {spec.cover for spec in cov.GROUP_SPECS} == EXPECTED_TARGETS

    spec_pairs = [(spec.group, spec.point) for spec in cov.POINT_SPECS]
    def_pairs = [(group, point.name) for group, point in _definition_points()]
    assert len(spec_pairs) == len(set(spec_pairs)), "duplicate PointSpec row"
    assert len(def_pairs) == len(set(def_pairs)), "duplicate point name in a group"
    assert set(spec_pairs) == set(def_pairs), (
        "PointSpec rows and CoverPointDef definitions differ: "
        f"only-spec={sorted(set(spec_pairs) - set(def_pairs))} "
        f"only-def={sorted(set(def_pairs) - set(spec_pairs))}"
    )

    for group_name in cov.FORMAL_GROUPS_BY_NAME:
        assert _point_names(group_name), f"group {group_name!r} has no point"

    assert {spec.cover for spec in cov.POINT_SPECS} == EXPECTED_TARGETS
    referenced = {target for targets in cov.BEHAVIOR_GROUPS.values() for target in targets}
    assert referenced <= EXPECTED_TARGETS
    assert referenced == EXPECTED_TARGETS


def test_identifiers_and_descriptions_are_traceable():
    for checkpoint, requirement in cov.CHECKPOINTS.items():
        assert checkpoint.startswith("C-"), checkpoint
        assert requirement in cov.REQUIREMENTS, requirement

    for spec in cov.POINT_SPECS:
        assert spec.cover in cov.COV_TARGETS, spec.cover
        assert spec.checkpoints, spec
        for checkpoint in spec.checkpoints:
            assert checkpoint in cov.CHECKPOINTS, (spec.point, checkpoint)
        assert set(spec.requirements) == {
            cov.CHECKPOINTS[checkpoint] for checkpoint in spec.checkpoints
        }
        assert spec.observation.strip(), spec.point
        assert spec.encoding.strip(), spec.point

    by_pair = _spec_by_pair()
    for group_name, point in _definition_points():
        spec = by_pair[(group_name, point.name)]
        assert point.description.strip(), point.name
        assert spec.cover in point.description, (point.name, spec.cover)
        for checkpoint in spec.checkpoints:
            assert checkpoint in point.description, (point.name, checkpoint)

    for group_name, definition in cov.FORMAL_GROUPS_BY_NAME.items():
        group_spec = cov.GROUP_SPECS_BY_NAME[group_name]
        assert definition.description.strip(), group_name
        assert group_spec.cover in definition.description, (group_name, group_spec.cover)
        for checkpoint in group_spec.checkpoints:
            assert checkpoint in definition.description, (group_name, checkpoint)

    rows = cov.traceability_rows()
    assert len(rows) == len(cov.POINT_SPECS)
    for row, spec in zip(rows, cov.POINT_SPECS):
        assert row["group"] == spec.group
        assert row["point"] == spec.point
        assert row["cover"] == spec.cover
        assert tuple(row["checkpoints"]) == tuple(spec.checkpoints)
        assert tuple(row["requirements"]) == tuple(spec.requirements)
        assert row["instance"] == "rename." + spec.group
        assert row["observation"] == spec.observation
        assert row["status"] == spec.status


def test_formal_bins_are_explicit_without_fallbacks():
    for group_name, point in _definition_points():
        bins = point.bins
        assert len(bins) >= 1, point.name
        names = list(bins)
        assert len(names) == len(set(names)), (group_name, point.name)
        for bin_name, bin_spec in bins.items():
            kind = getattr(bin_spec, "kind", None)
            kind_value = getattr(kind, "value", kind)
            assert kind_value == "normal", (group_name, point.name, bin_name, kind_value)
            assert bin_spec.at_least >= 1
        assert tuple(getattr(point, "_default_bins", ())) == (), point.name
        assert tuple(getattr(point, "_ignore_bins", ())) == (), point.name
        assert tuple(getattr(point, "_illegal_bins", ())) == (), point.name
        lowered = {name.lower() for name in names}
        assert "default" not in lowered, point.name
        assert "ignore" not in lowered, point.name


def test_build_sample_validates_exact_schema():
    for group_name in cov.FORMAL_GROUPS_BY_NAME:
        point_names = _point_names(group_name)
        valid = {name: 0 for name in point_names}
        assert cov.build_sample(group_name, **valid) == valid

        if len(point_names) > 1:
            missing = dict(valid)
            missing.pop(point_names[-1])
            with pytest.raises(cov.CoverageModelError):
                cov.build_sample(group_name, **missing)

        extra = dict(valid)
        extra["__unknown_key__"] = 0
        with pytest.raises(cov.CoverageModelError):
            cov.build_sample(group_name, **extra)

        for bad_value in (True, 1.0, "0"):
            mutated = dict(valid)
            mutated[point_names[0]] = bad_value
            with pytest.raises(cov.CoverageModelError):
                cov.build_sample(group_name, **mutated)

    with pytest.raises(cov.CoverageModelError):
        cov.build_sample("__no_such_group__", x=0)


def test_inferred_items_stay_inferred_and_gaps_documented():
    gaps = {gap["id"]: gap for gap in cov.GAPS}
    for gap_id in ("OPEN-PERF-01", "OPEN-RAT-VL-01", "OPEN-CAP-01"):
        assert gap_id in gaps, gap_id
        assert gaps[gap_id]["status"] == "inferred"
        assert gaps[gap_id]["detail"].strip()
        assert gaps[gap_id]["next_action"].strip()
    assert "COV-PERF" in gaps["OPEN-PERF-01"]["scope"]

    # COV-PERF must model exactly the four documented occupancy intervals.
    perf_points = cov.FORMAL_GROUPS_BY_NAME["perf"].points
    assert perf_points
    perf_bins = [bin_name for point in perf_points for bin_name in point.bins]
    assert len(perf_bins) == 4, perf_bins
    assert any("OPEN-PERF-01" in spec.note for spec in cov._POINTS_BY_GROUP["perf"])

    # VL bypass and non-integer capacities are inferred, never confirmed.
    by_pair = _spec_by_pair()
    assert by_pair[("normal", "vl_bypass_class")].status == "inferred"
    assert by_pair[("boundary", "alloc_table_threshold")].status == "inferred"


def test_sampling_specs_cover_groups_and_match_declared_semantics():
    by_group = {spec.group: spec for spec in cov.SAMPLING_SPECS}
    assert set(by_group) == set(cov.FORMAL_GROUPS_BY_NAME)
    assert len(cov.SAMPLING_SPECS) == 8
    for name, spec in by_group.items():
        for field in ("stimulus", "trigger", "valid", "sampling_entry", "comparison"):
            assert getattr(spec, field).strip(), (name, field)
        entry = spec.sampling_entry.lower()
        assert "sample" in entry or "bind" in entry, (name, entry)
    assert by_group["normal"].cross_scope
    assert by_group["fusion"].cross_scope
    assert len(cov.sampling_rows()) == 8

    for group in cov.FORMAL_GROUPS:
        assert group.goal == 100.0, group.name
        assert group.crosses == (), group.name
        for point in group.points:
            assert point.weight == 1, point.name
            assert point.goal == 100.0, point.name
            assert point.overlap.value == "warn", point.name
            assert tuple(point._ignore_bins) == (), point.name
            assert tuple(point._default_bins) == (), point.name

    pairs = {(spec.group, spec.point) for spec in cov.POINT_SPECS}
    assert ("normal", "normal_cross_class") in pairs
    assert ("fusion", "fusion_cross_class") in pairs
    for name, point in (("normal", "normal_cross_class"), ("fusion", "fusion_cross_class")):
        bins = cov.FORMAL_GROUPS_BY_NAME[name].points[
            [p.name for p in cov.FORMAL_GROUPS_BY_NAME[name].points].index(point)
        ].bins
        assert len(bins) >= 2, (name, point)


def test_every_checkpoint_has_point_or_documented_gap():
    referenced = {checkpoint for spec in cov.POINT_SPECS for checkpoint in spec.checkpoints}
    missing = set(cov.CHECKPOINTS) - referenced
    gap_checkpoints = set()
    for gap in cov.GAPS:
        for token in gap["scope"].replace("/", " ").replace(",", " ").split():
            if token.startswith("C-"):
                gap_checkpoints.add(token)
    assert missing == {"C-DIFF-RAT-VL", "C-OLD-VEC-PDEST", "C-PERF-EXPORT"}, missing
    assert missing <= gap_checkpoints, missing - gap_checkpoints
    for checkpoint in missing:
        assert checkpoint in cov.CHECKPOINTS


def test_aux_selftest_group_samples_without_run_capture():
    instance = cov.instantiate_selftest_group()
    assert instance.instance == "rename.selftest.aux"

    for value in (0, 1, 2):
        instance.sample({"probe_value": value})

    report = instance.report()
    assert report["samples"] == 3
    assert len(report["points"]) == 1
    point = report["points"][0]
    assert point["name"] == "probe_value"
    assert point["counts"] == {"zero": 1, "one": 1, "two_to_three": 1}
    assert point["samples"] == 3
    assert cov.unmatched_total(report) == 0

    # Negative control: 7 matches no documented bin, so it must be reported as
    # unmatched and must not change any bin counter.
    instance.sample({"probe_value": 7})
    after = instance.report()
    assert after["samples"] == 4
    assert cov.unmatched_total(after) == 1
    assert after["points"][0]["counts"] == point["counts"]
    assert after["points"][0]["samples"] == 4


def test_formal_groups_instantiate_but_are_never_sampled():
    groups = cov.instantiate_formal_groups(run_id="selftest", capture=False)
    assert len(groups) == 8
    assert {group.report()["instance"] for group in groups} == {
        "rename." + name for name in cov.FORMAL_GROUPS_BY_NAME
    }
    for group in groups:
        report = group.report()
        assert report["samples"] == 0
        assert cov.unmatched_total(report) == 0
