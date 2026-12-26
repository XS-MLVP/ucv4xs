"""Coverage catalog consistency self-check (no functional or DUT credit).

This test verifies the mechanical traceability between the structured design
and verification specs and `coverage.py`: every behavior group, requirement,
checkpoint and active scenario is represented, no scenario is double-mapped,
and the auxiliary group is isolated with `capture=False`.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - environment fallback
    yaml = None


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DESIGN_SPEC = PROJECT_ROOT / "docs" / "spec" / "design" / "LoadQueueRAW.md"
VERIFICATION_SPEC = PROJECT_ROOT / "docs" / "spec" / "verification" / "LoadQueueRAW.md"
COVERAGE_PATH = PROJECT_ROOT / "coverage.py"


def _load_coverage_module():
    spec = importlib.util.spec_from_file_location("loadqueueraw_coverage", COVERAGE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _yaml_blocks(text: str):
    blocks = re.findall(r"```yaml\n(.*?)```", text, flags=re.S)
    assert blocks, "no yaml contract blocks found"
    if yaml is not None:
        return [yaml.safe_load(block) for block in blocks]
    # Simple fallback for the id-only fields needed by this consistency check.
    parsed = []
    for block in blocks:
        kind = re.search(r"^kind:\s*(\S+)", block, flags=re.M)
        ids = re.findall(r"^\s*- id:\s*(\S+)", block, flags=re.M)
        parsed.append({"kind": kind.group(1) if kind else None, "_ids": ids, "_raw": block})
    return parsed


def _design_contract():
    for block in _yaml_blocks(DESIGN_SPEC.read_text(encoding="utf-8")):
        if block.get("kind") == "design":
            return block
    raise AssertionError("design yaml block not found")


def _verification_contract():
    for block in _yaml_blocks(VERIFICATION_SPEC.read_text(encoding="utf-8")):
        if block.get("kind") == "verification":
            return block
    raise AssertionError("verification yaml block not found")


def _scenario_records(verification):
    if yaml is not None:
        return list(verification.get("scenarios", []))
    # Fallback: parse each scenario list item's id/requirement/status from text.
    raw = verification.get("_raw", "")
    records = []
    for item in re.split(r"\n- id: ", raw):
        if not item.strip():
            continue
        scenario = item.splitlines()[0].strip()
        req = re.search(r"requirement:\s*(\S+)", item)
        status = re.search(r"status:\s*(\S+)", item)
        records.append({
            "id": scenario,
            "requirement": req.group(1) if req else "",
            "status": status.group(1) if status else "",
        })
    return records


@pytest.mark.selftest
def test_coverage_catalog_matches_specs_and_is_consistent():
    cov = _load_coverage_module()
    errors = cov.validate_coverage_catalog()
    assert errors == [], "coverage catalog errors: " + "; ".join(errors)

    design = _design_contract()
    behavior_groups = {item["id"] for item in design["behavior_groups"]}
    requirements = {item["id"] for item in design["requirements"]}
    checkpoints = {item["id"] for item in design["checkpoints"]}
    assert set(cov.FORMAL_GROUP_DEFS) == behavior_groups
    assert set(cov.ALL_REQUIREMENTS) == requirements
    assert set(cov.ALL_CHECKPOINTS) == checkpoints

    # Every behavior group's requirements in the design match traceability.
    for group in design["behavior_groups"]:
        expected = set(group["requirements"])
        declared = set(cov.TRACEABILITY[group["id"]]["requirements"])
        assert declared == expected, f"{group['id']} requirements mismatch"
    # Every checkpoint's requirement matches the coverage catalog map and the
    # planned sampler entry is implemented for every checkpoint point.
    assert set(cov.CHECKPOINT_SAMPLE_ENTRY) == checkpoints
    for checkpoint in design["checkpoints"]:
        cid = checkpoint["id"]
        assert cov.CHECKPOINT_REQUIREMENT[cid] == checkpoint["requirement"]
        entry = cov.CHECKPOINT_SAMPLE_ENTRY[cid]
        assert hasattr(cov.LoadQueueRAWCoverage, entry["entry"]), cid
        group_points = {point.name for point in cov.FORMAL_GROUP_DEFS[entry["group"]].points}
        assert set(entry["points"]) <= group_points, cid
        for point_name in entry["points"]:
            mapped_group, mapped_checkpoint = cov.POINT_CHECKPOINTS[point_name]
            assert mapped_group == entry["group"] and mapped_checkpoint == cid

    verification = _verification_contract()
    scenarios = _scenario_records(verification)
    scenario_ids = {item["id"] for item in scenarios}
    active = {item["id"] for item in scenarios if item["status"] == "active"}
    inactive = {item["id"] for item in scenarios if item["status"] != "active"}

    mapped = {}
    for group_id, spec in cov.TRACEABILITY.items():
        for scenario in spec["scenarios"]:
            mapped[scenario] = group_id
    assert set(mapped) == active, (
        f"active scenario mapping mismatch: missing={sorted(active - set(mapped))}, "
        f"extra={sorted(set(mapped) - active)}"
    )
    assert set(cov.EXCLUDED_SCENARIOS) == inactive, (
        f"excluded scenario mapping mismatch: missing={sorted(inactive - set(cov.EXCLUDED_SCENARIOS))}, "
        f"extra={sorted(set(cov.EXCLUDED_SCENARIOS) - inactive)}"
    )
    assert scenario_ids >= active | inactive

    # Every active scenario's requirement belongs to its mapped group and
    # every requirement has at least one active scenario.
    requirement_scenarios = {req: 0 for req in requirements}
    for item in scenarios:
        assert item["id"] in scenario_ids
        assert item["requirement"] in requirements, f"{item['id']} unknown requirement"
        if item["status"] == "active":
            group_id = mapped[item["id"]]
            assert item["requirement"] in cov.TRACEABILITY[group_id]["requirements"], (
                f"{item['id']} requirement {item['requirement']} not in {group_id}"
            )
            requirement_scenarios[item["requirement"]] += 1
    missing_req = [req for req, count in requirement_scenarios.items() if count == 0]
    assert not missing_req, f"requirements without active scenarios: {missing_req}"


@pytest.mark.selftest
def test_auxiliary_group_is_isolated_from_formal_capture():
    cov = _load_coverage_module()
    aux = cov.AUX_CATALOG_DEF.instantiate("selftest.aux", capture=False)
    fail_sample = aux.sample({"catalog_check": 0})
    pass_sample = aux.sample({"catalog_check": 1})
    assert fail_sample is not None and pass_sample is not None
    assert fail_sample.point_bins["catalog_check"] == ("fail",)
    assert pass_sample.point_bins["catalog_check"] == ("pass",)
    report = aux.report()
    assert report["samples"] == 2
    assert report["coverage"] == 100.0
    # Formal groups are defined but not instantiated or sampled here: this
    # self-check must not manufacture formal functional-coverage hits.
    assert set(cov.FORMAL_GROUP_DEFS) == set(cov.TRACEABILITY)
    assert cov.AUX_CATALOG_DEF.name == "AUX-COVERAGE-SELFCHECK"

@pytest.mark.selftest
def test_coverage_goals_weights_ignore_and_cross_scope():
    cov = _load_coverage_module()
    formal_names = set(cov.FORMAL_GROUP_DEFS)
    assert len(formal_names) == 6
    cross_groups = []
    for group_id, definition in cov.FORMAL_GROUP_DEFS.items():
        schema = definition.to_dict()
        assert schema["name"] == group_id
        assert schema["goal"] == 100.0, f"{group_id} goal changed"
        assert schema.get("description", ""), f"{group_id} missing description"
        for point in schema["points"]:
            assert point["goal"] == 100.0, f"{group_id}.{point['name']} goal changed"
            assert point["weight"] == 1, f"{group_id}.{point['name']} weight changed"
            normal_bins = [b for b in point["bins"] if b["kind"] == "normal"]
            ignore_bins = [b for b in point["bins"] if b["kind"] == "ignore"]
            illegal_bins = [b for b in point["bins"] if b["kind"] == "illegal"]
            assert normal_bins, f"{group_id}.{point['name']} has no normal bins"
            assert not illegal_bins, f"{group_id}.{point['name']} has illegal bins"
            assert ignore_bins, f"{group_id}.{point['name']} lacks NA ignore bin"
            assert len(ignore_bins) == 1, f"{group_id}.{point['name']} extra ignore bins"
            assert ignore_bins[0]["matcher"] == {"type": "values", "values": [cov.NA]}
            assert all(b["at_least"] == 1 for b in point["bins"])
            names = [b["name"] for b in point["bins"]]
            assert len(names) == len(set(names)), f"{group_id}.{point['name']} duplicate bins"
        for cross in schema.get("crosses", []):
            cross_groups.append((group_id, cross["name"]))
            assert cross["goal"] == 100.0
            assert cross["at_least"] == 1
            assert cross["points"] == ["addr_match", "mask_overlap"]
            point_names = {p["name"] for p in schema["points"]}
            assert set(cross["points"]) <= point_names
    assert cross_groups == [("G-CONFLICT", "addr_mask_term")]


@pytest.mark.selftest
def test_na_ignore_and_cross_sampling_without_formal_capture():
    cov = _load_coverage_module()
    group = cov.G_CONFLICT_DEF.instantiate("selftest.conflict", capture=False)
    # NA-only sample: every point matches its ignored bin and scores no normal
    # coverage; the cross must not invent a hit from sentinel values.
    na_sample = group.sample(
        {
            "addr_match": cov.NA,
            "addr_kind": cov.NA,
            "mask_overlap": cov.NA,
            "mask_kind": cov.NA,
            "data_outcome": cov.NA,
        }
    )
    assert na_sample is not None
    assert all(bins == () for bins in na_sample.point_bins.values())
    report = group.report()
    assert report["coverage"] == 0.0
    assert report["samples"] == 1
    # One real-cross sample hits exactly one of the four traceable cross bins.
    sample = group.sample(
        {
            "addr_match": 1,
            "addr_kind": 0,
            "mask_overlap": 1,
            "mask_kind": 2,
            "data_outcome": 0,
        }
    )
    assert sample is not None
    assert ("match", "overlap") in sample.cross_bins["addr_mask_term"]
    report = group.report()
    cross = next(item for item in report["crosses"] if item["name"] == "addr_mask_term")
    hit_key = '["match","overlap"]'
    assert cross["counts"][hit_key] == 1
    assert cross["coverage"] == 25.0
    assert report["samples"] == 2

