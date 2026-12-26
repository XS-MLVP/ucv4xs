"""Self-check for the functional coverage model (selftest only).

This test exercises the coverage definitions with synthetic snapshots using
capture=False.  It proves the model's bins and sampling helpers are internally
consistent; it does not drive the DUT and grants no functional verification
credit.
"""

import pytest

from coverage import (
    COVERAGE_GROUPS,
    DCacheEccCorrectCoverage,
    classify_data_control,
    classify_mask,
    classify_pattern,
    classify_tag_event,
    selftest_coverage_model,
)


@pytest.mark.selftest
def test_coverage_groups_are_declared():
    names = [group.name for group in COVERAGE_GROUPS]
    assert names == ["tag_correct", "data_correct", "mask_boundary"]
    for group in COVERAGE_GROUPS:
        assert group.points
        assert group.description


@pytest.mark.selftest
def test_classification_helpers():
    assert classify_mask(0, 36) == ("zero", -1)
    assert classify_mask(1 << 35, 36) == ("single_bit", 35)
    assert classify_mask(0b101, 16) == ("multi_bit", -1)
    assert classify_pattern(0, 36) == "zero"
    assert classify_pattern((1 << 36) - 1, 36) == "all_ones"
    assert classify_pattern(1 << 17, 36) == "single_bit"
    assert classify_pattern(sum(1 << b for b in range(0, 36, 2)), 36) == "alternating"
    assert classify_pattern(0b11, 36) == "other"
    assert classify_tag_event(
        reset=0, tag_enable=1, captured_valid=False, prev_enable=0, reset_prev=0
    ) == "enable_capture"
    assert classify_tag_event(
        reset=0, tag_enable=0, captured_valid=True, prev_enable=1, reset_prev=0
    ) == "hold_cycle"
    assert classify_tag_event(
        reset=0, tag_enable=1, captured_valid=True, prev_enable=0, reset_prev=0
    ) == "reenable"
    assert classify_tag_event(
        reset=1, tag_enable=1, captured_valid=True, prev_enable=0, reset_prev=0
    ) == "reset_assert_enable1"
    assert classify_tag_event(
        reset=0, tag_enable=0, captured_valid=False, prev_enable=0, reset_prev=1
    ) == "reset_release_idle"
    assert classify_data_control(reset=0, tag_enable=0) == "run_enable0"
    assert classify_data_control(reset=1, tag_enable=1) == "reset_enable1"


@pytest.mark.selftest
def test_coverage_model_selftest_is_complete():
    reports = selftest_coverage_model()
    for name, report in reports.items():
        assert report["goal_met"], name
        assert report["coverage"] == 100.0, name
        assert report["samples"] > 0, name
        assert report["collection_complete"] is True, name


@pytest.mark.selftest
def test_auxiliary_group_capture_false_is_isolated():
    cov = DCacheEccCorrectCoverage(prefix="selftest.aux", capture=False)
    sample = cov.sample_tag_way(
        way=0,
        reset=0,
        tag_enable=1,
        captured_valid=True,
        prev_enable=1,
        reset_prev=0,
        tag_value=1,
        mask_value=1,
    )
    assert sample is not None
    assert sample.gated is False
    report = cov.tag_correct.report()
    assert report["samples"] == 1
    assert report["points"]
