"""Self-checks for the LoadUnitDataPath functional coverage model."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

import coverage as cov


def _load_yaml_block(path: Path, kind: str) -> dict:
    text = path.read_text(encoding="utf-8")
    for match in re.finditer(r"```yaml\s*\n(.*?)\n```", text, re.S):
        data = yaml.safe_load(match.group(1))
        if isinstance(data, dict) and data.get("kind") == kind:
            return data
    raise AssertionError(f"no kind: {kind} YAML block in {path}")


def _spec_paths() -> tuple[Path, Path]:
    root = Path(__file__).resolve().parents[1]
    return (
        root / "docs/spec/design/LoadUnitDataPath.md",
        root / "docs/spec/verification/LoadUnitDataPath.md",
    )


@pytest.mark.selftest
def test_coverage_contract_matches_design_and_verification_specs():
    """Coverage groups/IDs must close against the declared specs without gaps."""
    design_path, verification_path = _spec_paths()
    design = _load_yaml_block(design_path, "design")
    verification = _load_yaml_block(verification_path, "verification")

    design_groups = {item["id"]: item for item in design["behavior_groups"]}
    assert set(design_groups) == set(cov.BEHAVIOR_REQUIREMENTS)

    design_requirements = {item["id"]: item for item in design["requirements"]}
    design_checkpoints = {item["id"]: item for item in design["checkpoints"]}
    assert set(design_checkpoints) == set(cov.BEHAVIOR_CHECKPOINTS.values())
    assert set(design_requirements) == set(cov.BEHAVIOR_REQUIREMENTS.values())

    for behavior_group, requirement in cov.BEHAVIOR_REQUIREMENTS.items():
        assert design_groups[behavior_group]["requirements"] == [requirement]
        checkpoint = cov.BEHAVIOR_CHECKPOINTS[behavior_group]
        assert design_checkpoints[checkpoint]["requirement"] == requirement

    scenarios = {item["id"]: item for item in verification["scenarios"]}
    active = {
        scenario
        for scenario, item in scenarios.items()
        if item.get("status") == "active"
    }
    declared_active = {
        scenario for group in cov.ACTIVE_SCENARIOS.values() for scenario in group
    }
    assert declared_active == active

    scenario_to_group = {
        scenario: group
        for group, group_scenarios in cov.ACTIVE_SCENARIOS.items()
        for scenario in group_scenarios
    }
    for scenario in active:
        requirement = scenarios[scenario]["requirement"]
        group = scenario_to_group[scenario]
        assert requirement == cov.BEHAVIOR_REQUIREMENTS[group]

    matrix = verification["behavior_matrix"]
    planned = {
        item["scenario"]
        for item in matrix
        if item.get("status") == "planned"
    }
    assert active <= planned
    assert set(scenarios) == {item["scenario"] for item in matrix}

    summary = cov.validate_coverage_contract()
    assert summary["ok"] is True
    assert summary["behavior_groups"] == 8
    assert summary["active_scenarios"] == len(active)


@pytest.mark.selftest
def test_auxiliary_capture_false_group_local_sampling_and_report():
    """Auxiliary group samples locally with capture=False and reports hits."""
    group = cov.instantiate_selftest_group()
    assert getattr(group, "_capture", None) is False

    for value in (0, 1, 2):
        sample = group.sample({"check": value})
        assert sample is not None
        assert sample.point_bins["check"]

    report = group.report()
    assert report["instance"] == "selftest.coverage"
    assert report["samples"] == 3
    assert report["coverage"] == 100.0
    assert report["goal_met"] is True
    assert report["covered"] is True
    counts = report["points"][0]["counts"]
    assert counts == {
        "schema_contract": 1,
        "sampling_helper": 1,
        "capture_isolation": 1,
    }

    # Error control: an out-of-contract value must not hit a normal bin.
    unmatched = cov.SELFTEST_COVERAGE_DEF.instantiate("selftest.unmatched", capture=False)
    sample = unmatched.sample({"check": 99})
    assert sample is not None
    assert not sample.point_bins["check"]
    assert unmatched.report()["points"][0]["counts"] == {
        "schema_contract": 0,
        "sampling_helper": 0,
        "capture_isolation": 0,
    }


@pytest.mark.selftest
def test_formal_groups_instantiate_with_capture_false_and_sampling_helpers():
    """Each formal group can be locally sampled through its traceable helper."""
    groups = cov.instantiate_formal_groups(capture=False)
    assert set(groups) == set(cov.BEHAVIOR_REQUIREMENTS)
    for behavior_group, group in groups.items():
        assert getattr(group, "_capture", None) is False
        assert group.instance == cov.FORMAL_GROUPS_BY_BEHAVIOR[behavior_group].instance

    cov.sample_clk_rst(
        groups["G-CLK-RST"],
        scenario="S-RST-INFLIGHT",
        reset_context="inflight",
        reset_recovery="shadow_valid_cleared",
    )
    cov.sample_pipe(
        groups["G-PIPE"],
        scenario="S-PIPE-B2B",
        traffic_pattern="back_to_back",
        beat_kind="valid_compared",
    )
    cov.sample_merge(
        groups["G-MERGE"],
        scenario="S-MERGE-PRIO",
        merge_case="sq_over_nc",
        byte_boundary="byte_0",
        replay_combo="nc1_mmio0",
        raw_select="uncache_bypass",
        tld_case="tld_valid0_negative",
        no_resp_raw="not_raw_only",
    )
    cov.sample_shift(
        groups["G-SHIFT"],
        scenario="S-SHIFT-OFFSETS",
        bank_offset=15,
        data_pattern="unique_bytes",
    )
    cov.sample_tail(
        groups["G-TAIL"],
        scenario="S-TAIL-PAIR",
        head_offset=8,
        pair_phase="tail",
        merge_mode="tail_offset1_15_shift",
    )
    cov.sample_ext(
        groups["G-EXT"],
        scenario="S-EXT-FPWEN-PAIR",
        ext_class="nanbox16",
        fu_op_type=0x02,
        fpwen=1,
        sign_bit="negative",
        high64_zero=True,
    )
    cov.sample_unknown(
        groups["G-UNKNOWN"],
        scenario="S-UNKNOWN-OBS",
        fu_op_type=0x0A,
        ext_result_all_zero=True,
        shift_compared=True,
    )
    cov.sample_domain(
        groups["G-DOMAIN"],
        scenario="S-DOMAIN-LEGAL",
        txn_kind="mixed_response",
        mask_zero=True,
        s2_aligned=True,
        rawdata_same_cycle=True,
    )

    for behavior_group, group in groups.items():
        report = group.report()
        assert report["samples"] == 1, behavior_group
        scenario_point = next(p for p in report["points"] if p["name"] == "scenario")
        assert sum(scenario_point["counts"].values()) == 1, behavior_group
        assert report["coverage"] > 0.0, behavior_group

    # Error control: out-of-range shift offset is rejected before sampling.
    with pytest.raises(ValueError):
        cov.sample_shift(
            groups["G-SHIFT"],
            scenario="S-SHIFT-OFFSETS",
            bank_offset=16,
            data_pattern="unique_bytes",
        )


@pytest.mark.selftest
def test_design_checkpoints_map_to_coverage_groups_and_sampling_entries():
    """Every design checkpoint maps to a coverage group, points and sample_* entry."""
    design_path, _ = _spec_paths()
    design = _load_yaml_block(design_path, "design")
    design_checkpoints = {item["id"]: item for item in design["checkpoints"]}

    mapping = cov.checkpoint_sampling_map()
    assert set(mapping) == set(design_checkpoints)

    for checkpoint, entry in mapping.items():
        assert entry["requirement"] == design_checkpoints[checkpoint]["requirement"]
        assert entry["points"], checkpoint
        assert "scenario" in entry["points"], checkpoint
        function_name = entry["sample_function"].split(".", 1)[1]
        function = getattr(cov, function_name)
        assert callable(function), checkpoint
        spec = cov.FORMAL_GROUPS_BY_BEHAVIOR[entry["behavior_group"]]
        assert spec.checkpoint == checkpoint
        assert spec.definition.description.find(checkpoint) >= 0
        for point in spec.definition.points:
            assert checkpoint in point.description, f"{checkpoint}.{point.name}"
        assert entry["scenarios"] == list(spec.scenarios)


@pytest.mark.selftest
def test_coverage_goals_weights_cross_scope_and_traceability_fields():
    """Coverage goals, weights, cross ranges and traceability fields stay explicit."""
    summary = cov.validate_coverage_contract()
    assert summary["ok"] is True

    traceability = cov.coverage_traceability()
    assert set(traceability) == set(cov.BEHAVIOR_REQUIREMENTS)
    for behavior_group, fields in traceability.items():
        for key in (
            "legal_stimulus",
            "sampling_phase",
            "valid_condition",
            "comparison_location",
        ):
            assert isinstance(fields[key], str) and fields[key].strip(), (behavior_group, key)
        assert f"coverage.{cov.SAMPLE_FUNCTIONS[behavior_group].__name__}" in fields[
            "comparison_location"
        ]

    manifest = cov.coverage_manifest()
    assert manifest["dut"] == "LoadUnitDataPath"
    assert len(manifest["behavior_groups"]) == 8
    assert manifest["auxiliary_groups"][0]["capture"] is False

    for spec in cov.COVERAGE_SPECS:
        definition = spec.definition
        assert definition.goal == 100.0
        assert any(point.weight > 0 for point in definition.points)
        for point in definition.points:
            assert point.goal == 100.0
            assert point.weight >= 0
            assert point.normal_bins
            assert all(item.spec.at_least >= 1 for item in point.normal_bins)
        for cross in definition.crosses:
            assert cross.goal == 100.0
            assert cross.weight >= 0
            assert cross.at_least >= 1
            if cross.include is not None:
                assert not (set(cross.include) & set(cross.ignore))
                assert not (set(cross.include) & set(cross.illegal))
                assert not (set(cross.ignore) & set(cross.illegal))


@pytest.mark.selftest
def test_formal_groups_capture_registration_and_auxiliary_isolation():
    """Formal groups register for run coverage JSON while auxiliary stays isolated."""
    formal = cov.instantiate_formal_groups(capture=True)
    assert set(formal) == set(cov.BEHAVIOR_REQUIREMENTS)
    for behavior_group, group in formal.items():
        assert getattr(group, "_capture", None) is True
        report = group.report()
        assert report["instance"] == cov.FORMAL_GROUPS_BY_BEHAVIOR[behavior_group].instance
        assert report["samples"] == 0
        assert report["goal"] == 100.0
        assert report["points"]

    auxiliary = cov.instantiate_selftest_group()
    assert getattr(auxiliary, "_capture", None) is False
    auxiliary.sample({"check": 2})
    assert auxiliary.report()["samples"] == 1
