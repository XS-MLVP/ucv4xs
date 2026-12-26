"""Self-checks for the LoadUnitS0 functional coverage model (not DUT functional credit)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

import coverage as cov


def _yaml_block(path: Path, kind: str) -> dict:
    text = path.read_text(encoding="utf-8")
    for chunk in re.findall(r"```yaml\s*\n(.*?)```", text, re.S):
        try:
            data = yaml.safe_load(chunk)
        except yaml.YAMLError:
            continue
        if isinstance(data, dict) and data.get("kind") == kind:
            return data
    raise AssertionError(f"missing kind: {kind} YAML block in {path}")


def _design() -> dict:
    return _yaml_block(Path("docs/spec/design/LoadUnitS0.md"), "design")


def _verification() -> dict:
    return _yaml_block(Path("docs/spec/verification/LoadUnitS0.md"), "verification")


@pytest.mark.selftest
def test_coverage_schema_matches_design_and_verification_specs():
    design = _design()
    verification = _verification()
    design_groups = {row["id"]: row for row in design["behavior_groups"]}
    design_requirements = {row["id"] for row in design["requirements"]}
    design_checkpoints = {row["id"] for row in design["checkpoints"]}
    verification_scenarios = {row["id"] for row in verification["scenarios"]}

    assert tuple(design_groups) == cov.BEHAVIOR_GROUP_IDS
    assert set(cov.REQUIREMENT_IDS) == design_requirements
    assert set(cov.CHECKPOINT_IDS) == design_checkpoints
    assert set(cov.SCENARIO_IDS) == verification_scenarios
    assert len(cov.CHECKPOINT_IDS) == len(set(cov.CHECKPOINT_IDS)) == 25

    seen_requirements, seen_checkpoints = set(), set()
    for group_id, row in cov.BEHAVIOR_TRACEABILITY.items():
        assert group_id in design_groups
        assert group_id == group_id.upper()
        expected_reqs = set(design_groups[group_id]["requirements"])
        assert set(row["requirements"]) == expected_reqs
        assert set(row["requirements"]) <= design_requirements
        assert set(row["checkpoints"]) <= design_checkpoints
        assert set(row["scenarios"]) <= verification_scenarios
        group_def = cov.FORMAL_GROUP_DEFS[row["coverage_group"]]
        assert group_def.name == row["coverage_group"]
        assert group_def.goal == 100.0
        assert group_def.description.strip()
        assert row["observation"].strip()
        # All checkpoint IDs belonging to this behavior family are named in the group description.
        for checkpoint in row["checkpoints"]:
            assert checkpoint in group_def.description
        # Cross-links between checkpoints and requirements are recorded in the design spec.
        checkpoint_rows = {item["id"]: item for item in design["checkpoints"]}
        for checkpoint in row["checkpoints"]:
            assert checkpoint_rows[checkpoint]["requirement"] in row["requirements"]
        seen_requirements.update(row["requirements"])
        seen_checkpoints.update(row["checkpoints"])

    assert seen_requirements == design_requirements
    assert seen_checkpoints == design_checkpoints
    assert set(cov.FORMAL_GROUP_DEFS) == {row["coverage_group"] for row in cov.BEHAVIOR_TRACEABILITY.values()}
    assert len(cov.FORMAL_GROUP_DEFS) == 12

    for name, definition in cov.FORMAL_GROUP_DEFS.items():
        schema = definition.to_dict()
        assert schema["points"], f"{name} has no coverage points"
        for point in schema["points"]:
            assert point["description"].strip(), f"{name}.{point['name']} lacks a checkpoint description"
            normal = [b for b in point["bins"] if b["kind"] == "normal"]
            assert normal, f"{name}.{point['name']} has no normal bins"
            assert len(cov.CHECKPOINT_IDS) == 25


@pytest.mark.selftest
def test_auxiliary_selftest_group_is_capture_false_and_locally_assertable():
    group = cov.auxiliary_selftest_group()
    assert getattr(group, "_capture", True) is False
    assert group.report()["samples"] == 0
    group.sample({"probe": 0, "stage": "seen"})
    report = group.report()
    assert report["samples"] == 1
    points = {item["name"]: item for item in report["points"]}
    assert points["probe"]["counts"]["low"] == 1
    assert points["probe"]["counts"].get("high", 0) == 0
    assert points["probe"]["coverage"] == 50.0
    assert not report["goal_met"]
    group.sample({"probe": 1, "stage": "done"})
    report = group.report()
    assert report["samples"] == 2
    assert report["goal_met"] is True
    assert report["covered"] is True
    assert report["coverage"] == 100.0


@pytest.mark.selftest
def test_coverage_classification_helpers_match_declared_bins():
    bins = set(cov.REQUEST_VECTOR_BINS)
    assert len(bins) == 24
    assert "none" in bins
    for u in (0, 1):
        for r in (0, 1):
            for h in ((0, 1) if r else (0,)):
                for f in (0, 1):
                    for l in (0, 1):
                        assert cov.request_vector_label(u, r, h, f, l) in bins

    assert cov.ldin_addr_class(0, 0) == "imm_zero"
    assert cov.ldin_addr_class(1, 1) == "plain"
    assert cov.ldin_addr_class(1 << 50, 0) == "src0_high_nonzero"
    assert cov.ldin_addr_class((1 << 50) - 1, 1) == "low50_carry_out"
    assert cov.ldin_addr_class(0, 0x1000) == "imm_high_nonzero"
    assert cov.ldin_addr_class(0, 0x800) == "imm_negative"

    assert cov.ldin_opcode_class(0) == "op_0"
    assert cov.ldin_opcode_class(1) == "op_1"
    assert cov.ldin_opcode_class(5) == "op_5"
    assert cov.ldin_opcode_class(3) == "prefetch_other"
    assert cov.ldin_opcode_class(2) == "scalar_other"

    assert cov.ring_relation_class(0, 0, 1, 0, 2) == "ldin_absent"
    assert cov.ring_relation_class(1, 0, 3, 0, 3) == "equal_same_flag"
    assert cov.ring_relation_class(1, 0, 5, 0, 4) == "greater_same_flag"
    assert cov.ring_relation_class(1, 0, 4, 0, 5) == "less_same_flag"
    assert cov.ring_relation_class(1, 1, 0, 0, 1) == "flag_diff_greater"
    assert cov.ring_relation_class(1, 1, 1, 0, 0) == "flag_diff_less"
    assert cov.align_offset_class(0) == "offset_zero"
    assert cov.align_offset_class(3) == "offset_bit0_lowest"
    assert cov.align_offset_class(6) == "offset_bit1_lowest"
    assert cov.align_offset_class(4) == "offset_bit2_lowest"
    assert cov.align_offset_class(8) == "offset_bit3_lowest"
    assert cov.cross_bank_class(1, 20) == "no_align_check"
    assert cov.cross_bank_class(0, 20) == "cross_16b"
    assert cov.cross_bank_class(0, 15) == "boundary_15"
    assert cov.cross_bank_class(0, 7) == "within_bank"
    assert cov.priority_winner_label(["replayLo", "ldin"]) == "replayLo"
    assert cov.blocked_source_class(["unalignTail", "ldin"]) == "ldin"
    assert cov.blocked_source_class(["ldin"]) == "none"
    assert cov.tlb_hyper_class(0x40) == "hyperinst_only"
    assert cov.tlb_hyper_class(0x60) == "hlvx"
    assert cov.tlb_hyper_class(0x01) == "none"
    assert cov.tlb_prefetch_class(0, 0, 0) == "no_prefetch"
    assert cov.tlb_prefetch_class(1, 1, 0) == "prefetch_pft1_no_hwp"
    assert cov.tlb_prefetch_class(1, 0, 0) == "hwp_read_cmd2"
    assert cov.tlb_prefetch_class(1, 0, 1) == "hwp_write_cmd3"
    assert cov.dcache_outcome_class(1, 1, 1, 0) == "suppressed_prefetch_i"
    assert cov.dcache_outcome_class(1, 0, 0, 1) == "suppressed_uncache_replay"
    assert cov.dcache_outcome_class(1, 0, 0, 0) == "issued"
    assert cov.dcache_cmd_class(0, 1) == "cmd_0"
    assert cov.dcache_cmd_class(1, 0) == "cmd_2"
    assert cov.dcache_cmd_class(1, 1) == "cmd_3"
    assert cov.pipeout_event_class(1, 1, 1) == "reset_clear"
    assert cov.pipeout_event_class(0, 1, 1) == "accepted_update"
    assert cov.pipeout_event_class(0, 1, 0) == "backpressure_hold"
    assert cov.pipeout_event_class(0, 0, 1) == "idle_deassert"
    assert cov.lrqalloc_class(0, 0, 0, 1) == "no_ldin"
    assert cov.lrqalloc_class(1, 0, 1, 1) == "blocked_by_higher"
    assert cov.lrqalloc_class(1, 0, 0, 0) == "ready0_blocked"
    assert cov.lrqalloc_class(1, 0, 0, 1) == "scalar_alloc"
    assert cov.lrqalloc_class(1, 1, 0, 1) == "prefetch_no_alloc"
    assert cov.wakeup_class(1, 1, 0, 0) == "valid_normal"
    assert cov.wakeup_class(0, 1, 1, 0) == "crossbank_suppressed"
    assert cov.wakeup_class(0, 0, 0, 1) == "nonscalar_no_need"
    assert cov.wakeup_class(0, 0, 0, 0) == "idle"
    assert cov.handshake_state_class(1, 1) == "ready1_active"
    assert cov.handshake_state_class(1, 0) == "dcache_ready0_backpressure"
    assert cov.handshake_state_class(0, 1) == "ready1_idle"
    assert cov.handshake_state_class(0, 0) == "ready0_idle"


@pytest.mark.selftest
def test_formal_sampling_interface_records_expected_bins():
    recorder = cov.LoadUnitS0Coverage(capture=False)
    assert set(recorder.groups) == set(cov.FORMAL_GROUP_DEFS)

    recorder.sample_lane(
        selected_source="ldin",
        ldin_addr_class="plain",
        ldin_size=3,
        ldin_opcode_class="op_1",
        lane_contention="single_lane",
    )
    recorder.sample_order(
        replay_entrance_class="hi",
        ring_relation="ldin_absent",
        replay_outcome="hi_accepted",
        ready_care_class="valid_ready_high",
    )
    recorder.sample_arb(
        request_vector=cov.request_vector_label(1, 1, 0, 0, 1),
        priority_winner="unalignTail",
        arb_outcome="accepted_winner",
        blocked_source=cov.blocked_source_class(["unalignTail", "replayLo", "ldin"]),
    )
    recorder.sample_align(
        align_result="aligned",
        align_size=4,
        align_offset_class="offset_zero",
        no_align_check_kind="normal_check",
        cross_bank_class="within_bank",
    )
    recorder.sample_is128(is128_value="is128_0", is128_branch="idle", is128_ready_phase="nontail_ready1")
    recorder.sample_tlb(
        tlb_valid_source="ldin",
        tlb_vaddr_chain="ldin",
        tlb_outcome="tlb_valid",
        tlb_hyper_class="none",
        tlb_prefetch_class="prefetch_pft1_no_hwp",
        tlb_cross_lane_class="single_source",
    )
    recorder.sample_dcache(
        dcache_outcome="issued",
        dcache_cmd_class="cmd_0",
        dcache_instrtype_class="instrtype_0",
        dcache_lane_source="ldin",
        dcache_ready_phase="ready1_issued",
    )
    recorder.sample_fwd(
        sqsb_source="ldin",
        sqsb_valid_class="sqsb_valid_1",
        uncache_forward_outcome="not_requested",
        dchannel_forward_outcome="not_requested",
        bypass_kind="none",
        forward_gate_source="no_field_set",
    )
    recorder.sample_wakeup(wakeup_class="valid_normal", wakeup_winner="needScalar")
    recorder.sample_reg(
        pipeout_event="accepted_update",
        perf0_level="level_1",
        perf1_level="level_0",
        lrqalloc_class="scalar_alloc",
    )
    recorder.sample_legal(
        accepted_lane="ldin",
        handshake_state="ready1_active",
        reset_context="no_reset",
        lane_valid_count="single",
    )
    recorder.sample_obs(observed_output_group="pipeout", observation_mode="pipeout_valid_gated")

    reports = recorder.report()
    for group_name, report in reports.items():
        assert report["samples"] == 1, f"{group_name} did not record its sample"
        assert report["instance"] == f"LoadUnitS0.{group_name}"

    lane_points = {item["name"]: item for item in reports["lane"]["points"]}
    assert lane_points["selected_source"]["counts"]["ldin"] == 1
    assert lane_points["ldin_size"]["counts"]["size_3"] == 1
    assert lane_points["ldin_addr_class"]["counts"]["plain"] == 1
    arb_points = {item["name"]: item for item in reports["arb"]["points"]}
    assert arb_points["request_vector"]["counts"]["U_RL_L"] == 1
    assert arb_points["blocked_source"]["counts"]["ldin"] == 1
    reg_points = {item["name"]: item for item in reports["reg"]["points"]}
    assert reg_points["perf0_level"]["counts"]["level_1"] == 1
    assert reg_points["perf1_level"]["counts"]["level_0"] == 1

    # Non-applicable sentinel values must not hit normal bins of ldin-only points.
    recorder.sample_lane(selected_source="unalignTail", lane_contention="multi_lane")
    lane_points = {item["name"]: item for item in recorder.report()["lane"]["points"]}
    assert lane_points["selected_source"]["counts"]["unalignTail"] == 1
    assert lane_points["ldin_size"]["counts"]["size_3"] == 1  # sentinel -1 did not match
    assert lane_points["ldin_addr_class"]["unmatched"] == 1


@pytest.mark.selftest
def test_checkpoint_to_coverage_and_planned_sampling_entry_map():
    assert set(cov.CHECKPOINT_COVERAGE) == set(cov.CHECKPOINT_IDS)
    points_by_group = {
        name: {item["name"] for item in definition.to_dict()["points"]}
        for name, definition in cov.FORMAL_GROUP_DEFS.items()
    }
    referenced = {name: set() for name in cov.FORMAL_GROUP_DEFS}
    group_to_behavior = {
        row["coverage_group"]: behavior_id
        for behavior_id, row in cov.BEHAVIOR_TRACEABILITY.items()
    }
    for checkpoint, row in cov.CHECKPOINT_COVERAGE.items():
        group = row["group"]
        assert group in cov.FORMAL_GROUP_DEFS, checkpoint
        behavior_id = group_to_behavior[group]
        assert checkpoint in cov.BEHAVIOR_TRACEABILITY[behavior_id]["checkpoints"], checkpoint
        assert checkpoint in cov.FORMAL_GROUP_DEFS[group].description, checkpoint
        if row["status"] == "active":
            assert row["points"], checkpoint
            assert set(row["points"]) <= points_by_group[group], checkpoint
            assert callable(getattr(cov.LoadUnitS0Coverage, row["sampling"])), checkpoint
            referenced[group].update(row["points"])
        else:
            assert row["status"] == "deferred-open", checkpoint
            assert row["points"] == () and row["sampling"] is None, checkpoint
            assert isinstance(row["reason"], str) and row["reason"].strip(), checkpoint
    for group, points in points_by_group.items():
        assert points == referenced[group], (
            f"{group} has cover points not mapped to any active checkpoint: {sorted(points - referenced[group])}"
        )


@pytest.mark.selftest
def test_coverage_goal_weight_ignore_and_cross_semantics():
    """Every formal group keeps goal=100, default weight/at_least and no ignored bins.

    No automatic cross is declared: high-risk same-cycle combinations (for
    example fastReplay+ldin in the TLB group, and the 24 legal request vectors
    in the ARB group) are represented by explicit, reachable bins so that no
    unreachable cross tuple or excluded bin can silently lower the target.
    """
    for name, definition in cov.FORMAL_GROUP_DEFS.items():
        schema = definition.to_dict()
        assert schema["goal"] == 100.0, name
        assert schema["crosses"] == [], name
        for point in schema["points"]:
            key = (name, point["name"])
            assert point["goal"] == 100.0, key
            assert point["weight"] == 1, key
            assert point["iff"] is None, key
            kinds = {item["kind"] for item in point["bins"]}
            assert kinds == {"normal"}, (key, kinds)
            assert all(item["at_least"] == 1 for item in point["bins"]), key
        for point in schema["points"]:
            assert point["name"] not in {"", None}
            names = [item["name"] for item in point["bins"]]
            assert len(names) == len(set(names)), (name, point["name"])
