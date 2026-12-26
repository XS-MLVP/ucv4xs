"""Structural and local-sampling self-checks for the CounterFilter coverage model.

These tests are marked `selftest`: they validate the coverage model schema,
traceability metadata and classification helpers using local `capture=False`
instances and `report()` assertions.  They do not exercise the DUT and are not
hardware functional coverage evidence.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from coverage import (
    ALL_CHECKPOINTS,
    CHECKPOINT_TRACEABILITY,
    COVERAGE_QUALITY_POLICY,
    ENQ_GROUP_DEF,
    FORMAL_INSTANCE_NAMES,
    GROUP_TRACEABILITY,
    LIFETIME_GROUP_DEF,
    QUERY_GROUP_DEF,
    REQUIRED_TRACEABILITY_FIELDS,
    QUERY_OUTCOME_BINS,
    QUERY_PHASE_BINS,
    SAME_CYCLE_BINS,
    audit_traceability,
    classify_age,
    classify_idx_region,
    classify_line_pattern,
    classify_occupancy,
    classify_ptr_transition,
    classify_query,
    classify_lifetime_scenario,
    create_coverage,
    create_selftest_group,
)


def _assert_group_fully_covered(group, label: str) -> None:
    report = group.report()
    uncovered = group.uncovered()
    assert report["goal_met"] is True, (label, report["coverage"], uncovered)
    assert report["coverage"] == 100.0, (label, report["coverage"], uncovered)
    assert report["has_illegal"] is False, (label, report["illegal_hits"])
    assert uncovered == (), (label, uncovered)


@pytest.mark.selftest
def test_coverage_schema_and_checkpoint_traceability():
    design_path = Path(__file__).resolve().parents[1] / "docs/spec/design/CounterFilter.md"
    text = design_path.read_text(encoding="utf-8")
    checkpoint_ids = re.findall(r"^\s*- id: (C-[A-Z0-9-]+)\s*$", text, re.MULTILINE)
    assert len(checkpoint_ids) == len(ALL_CHECKPOINTS)
    assert set(checkpoint_ids) == set(ALL_CHECKPOINTS)
    assert set(CHECKPOINT_TRACEABILITY) == set(ALL_CHECKPOINTS)
    issues = audit_traceability(checkpoint_ids)
    assert issues == [], issues
    assert COVERAGE_QUALITY_POLICY["goals"] == {
        "counter_filter.query": 100.0,
        "counter_filter.enq": 100.0,
        "counter_filter.lifetime": 100.0,
    }
    for group_name in FORMAL_INSTANCE_NAMES:
        missing_fields = [
            field for field in REQUIRED_TRACEABILITY_FIELDS
            if not str(GROUP_TRACEABILITY[group_name].get(field, "")).strip()
        ]
        assert missing_fields == [], (group_name, missing_fields)
    for ignore_key in COVERAGE_QUALITY_POLICY["ignore_policy"]:
        assert any(ignore_key.startswith(f"{group_name}.") for group_name in FORMAL_INSTANCE_NAMES)

    # Every formal group keeps the exact expected definition/instance identity
    # and the task-agreed 100% goal.
    assert QUERY_GROUP_DEF.name == "query"
    assert ENQ_GROUP_DEF.name == "enq"
    assert LIFETIME_GROUP_DEF.name == "lifetime"
    for definition in (QUERY_GROUP_DEF, ENQ_GROUP_DEF, LIFETIME_GROUP_DEF):
        assert definition.goal == 100.0
        assert definition.points
    model = create_coverage(capture=False)
    assert tuple(model.groups) == FORMAL_INSTANCE_NAMES
    assert model.query.report()["instance"] == "counter_filter.query"
    assert model.enq.report()["instance"] == "counter_filter.enq"
    assert model.lifetime.report()["instance"] == "counter_filter.lifetime"


@pytest.mark.selftest
def test_coverage_classification_helpers_and_negative_controls():
    assert classify_query(1, 1) == "hit"
    assert classify_query(1, 0) == "miss"
    assert classify_query(0, 0) == "invalid_zero"
    with pytest.raises(ValueError):
        classify_query(0, 1)

    assert classify_idx_region(0x00) == "idx_zero"
    assert classify_idx_region(0x01) == "idx_low"
    assert classify_idx_region(0x80) == "idx_high"
    assert classify_idx_region(0xFF) == "idx_max"

    assert classify_occupancy(0) == "occ_empty"
    assert classify_occupancy(5) == "occ_active"
    assert classify_occupancy(12) == "occ_max_legal"
    with pytest.raises(ValueError):
        classify_occupancy(13)

    assert classify_line_pattern(()) == "idle"
    assert classify_line_pattern(((1, 0),)) == "single"
    assert classify_line_pattern(((1, 0), (1, 0))) == "duplicate_same_line"
    assert classify_line_pattern(((1, 0), (2, 1))) == "distinct_lines"
    assert classify_line_pattern(((1, 0), (1, 0), (2, 1))) == "mixed_duplicate"

    assert classify_age(3) == "age3"
    assert classify_age(4) == "age4_plus"

    assert classify_ptr_transition(14, 1, 2) == "enq_wrap"
    assert classify_ptr_transition(0, 2, 2) == "no_wrap"
    with pytest.raises(ValueError):
        classify_ptr_transition(14, 0, 2)

    assert classify_lifetime_scenario(age=0, hit=1, duplicate_count=1) == "unique_active_hit"
    assert classify_lifetime_scenario(age=4, hit=0, duplicate_count=1) == "unique_expired_miss"
    assert classify_lifetime_scenario(age=0, hit=1, duplicate_count=2) == "duplicate_active_hit"
    assert classify_lifetime_scenario(age=4, hit=0, duplicate_count=2) == "duplicate_final_expire_miss"
    with pytest.raises(ValueError):
        classify_lifetime_scenario(age=0, hit=0, duplicate_count=1)


@pytest.mark.selftest
def test_query_covergroup_local_sampling_hits_all_bins_and_crosses():
    model = create_coverage(capture=False)
    idx_by_way = (0x00, 0x01, 0x80, 0xFF)
    outcome_pairs = ((1, 1), (1, 0), (0, 0))
    for port in range(3):
        for way in range(4):
            for outcome_index, (req_valid, resp) in enumerate(outcome_pairs):
                model.sample_query(
                    port=port,
                    req_valid=req_valid,
                    req_idx=idx_by_way[way],
                    req_way=way,
                    resp=resp,
                    phase=QUERY_PHASE_BINS[(port + way + outcome_index) % len(QUERY_PHASE_BINS)],
                    same_cycle=SAME_CYCLE_BINS[(port + outcome_index) % len(SAME_CYCLE_BINS)],
                    parallel_valid_count=(port + way) % 4,
                )
    _assert_group_fully_covered(model.query, "counter_filter.query")


def _enq_payloads(ports, pattern):
    if pattern == "idle":
        return {}
    if pattern == "single":
        return {ports[0]: (0x00, 0)}
    if pattern == "duplicate_same_line":
        return {port: (0x22, 1) for port in ports}
    if pattern == "distinct_lines":
        return {port: (0x30 + port, port % 4) for port in ports}
    if pattern == "mixed_duplicate":
        return {ports[0]: (0x44, 2), ports[1]: (0x44, 2), ports[2]: (0x55, 3)}
    raise AssertionError(pattern)


@pytest.mark.selftest
def test_enq_covergroup_local_sampling_hits_all_bins_and_crosses():
    model = create_coverage(capture=False)
    for mask in range(8):
        ports = [port for port in range(3) if mask & (1 << port)]
        batch = len(ports)
        if batch == 0:
            patterns = ("idle",)
        elif batch == 1:
            patterns = ("single",)
        elif batch == 2:
            patterns = ("duplicate_same_line", "distinct_lines")
        else:
            patterns = ("duplicate_same_line", "distinct_lines", "mixed_duplicate")
        for pattern_index, pattern in enumerate(patterns):
            payloads = _enq_payloads(ports, pattern)
            occupancy_before = (0, 5, 12)[(mask + pattern_index) % 3]
            enq_ptr_before = 0
            enq_ptr_after = (enq_ptr_before + batch) % 15
            model.sample_enq(
                valid_ports=ports,
                payloads=payloads,
                occupancy_before=occupancy_before,
                enq_ptr_before=enq_ptr_before,
                enq_ptr_after=enq_ptr_after,
            )

    # Explicit occupancy x bandwidth cross coverage and pointer wrap.
    for occupancy_before in (0, 5, 12):
        model.sample_enq(
            valid_ports=[0],
            payloads={0: (0x01, 0)},
            occupancy_before=occupancy_before,
            enq_ptr_before=0,
            enq_ptr_after=1,
        )
        model.sample_enq(
            valid_ports=[0, 1, 2],
            payloads={0: (0x10, 0), 1: (0x11, 1), 2: (0x12, 2)},
            occupancy_before=occupancy_before,
            enq_ptr_before=0,
            enq_ptr_after=3,
        )
    model.sample_enq(
        valid_ports=[0, 1],
        payloads={0: (0x20, 0), 1: (0x21, 1)},
        occupancy_before=5,
        enq_ptr_before=14,
        enq_ptr_after=1,
    )
    _assert_group_fully_covered(model.enq, "counter_filter.enq")


@pytest.mark.selftest
def test_lifetime_covergroup_local_sampling_hits_all_bins_and_crosses():
    model = create_coverage(capture=False)
    # Legal age x result boundary: age0..3 hit, age4+ miss.
    for age, batch_size in ((0, 1), (1, 2), (2, 3), (3, 1)):
        model.sample_lifetime(
            age=age,
            hit=1,
            batch_size=batch_size,
            duplicate_count=1,
            occupancy=5,
        )
    model.sample_lifetime(
        age=4,
        hit=0,
        batch_size=2,
        duplicate_count=1,
        occupancy=1,
    )
    # Duplicate identity classes.
    model.sample_lifetime(
        age=0,
        hit=1,
        batch_size=2,
        duplicate_count=2,
        occupancy=2,
    )
    model.sample_lifetime(
        age=2,
        hit=1,
        batch_size=3,
        duplicate_count=1,
        occupancy=5,
        scenario="duplicate_masked_hit",
    )
    model.sample_lifetime(
        age=5,
        hit=0,
        batch_size=1,
        duplicate_count=2,
        occupancy=1,
    )
    # Reset-cleared empty observation.
    model.sample_lifetime(
        age=4,
        hit=0,
        batch_size=1,
        duplicate_count=1,
        occupancy=0,
        cleared_by_reset=True,
    )
    # Legal maximum occupancy and enqueue pointer wrap.
    model.sample_lifetime(
        age=1,
        hit=1,
        batch_size=3,
        duplicate_count=1,
        occupancy=12,
        enq_ptr_before=12,
        enq_ptr_after=0,
    )
    model.sample_lifetime(
        age=1,
        hit=1,
        batch_size=2,
        duplicate_count=1,
        occupancy=5,
        enq_ptr_before=14,
        enq_ptr_after=1,
    )
    _assert_group_fully_covered(model.lifetime, "counter_filter.lifetime")


@pytest.mark.selftest
def test_auxiliary_capture_false_group_local_report():
    group = create_selftest_group()
    for req_valid, resp in ((1, 1), (1, 0), (0, 0)):
        outcome = classify_query(req_valid, resp)
        group.sample(
            {
                "outcome_domain": outcome,
                "occupancy_domain": classify_occupancy((0, 5, 12)[(req_valid + resp) % 3]),
            }
        )
    for occupancy in (0, 5, 12):
        group.sample(
            {
                "outcome_domain": "hit",
                "occupancy_domain": classify_occupancy(occupancy),
            }
        )
    _assert_group_fully_covered(group, "counter_filter.coverage_check")
