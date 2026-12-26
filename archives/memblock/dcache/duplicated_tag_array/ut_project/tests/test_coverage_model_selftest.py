"""Local self-check for the coverage model definitions and sampling API.

This is an auxiliary coverage self-check (capture=False group); it is not DUT
functional credit and does not claim any hardware scenario passed.
"""

from __future__ import annotations

import pytest

from coverage import (
    COVERAGE_CHECKS,
    CoverageRecorder,
    FORMAL_GROUP_DEFS,
    instantiate_formal_groups,
)


@pytest.mark.selftest
def test_coverage_model_definitions_and_selftest_group():
    recorder = CoverageRecorder()
    assert set(recorder.groups) == set(FORMAL_GROUP_DEFS)
    assert set(instantiate_formal_groups()) == set(FORMAL_GROUP_DEFS)

    # Every design checkpoint is mapped to a group, cover points and sampler.
    expected_checkpoints = {
        "C-CLK-RST",
        "C-RESET-SWEEP",
        "C-RESET-INFLIGHT",
        "C-READ-REP",
        "C-SET-ADDR",
        "C-WAY-MASK",
        "C-WAR-VIS",
        "C-ECC",
        "C-RW-MUTEX",
        "C-MBIST-ACCESS",
        "C-MBIST-VIS",
        "C-MBIST-CONFLICT",
    }
    assert set(COVERAGE_CHECKS) == expected_checkpoints
    for checkpoint, record in COVERAGE_CHECKS.items():
        assert record["group"] in FORMAL_GROUP_DEFS, checkpoint
        assert record["points"], checkpoint
        assert record["sampler"].startswith("CoverageRecorder."), checkpoint

    # Key crosses are declared as real CrossDef objects.
    read_report = recorder.groups["dta.read"].report()
    mbist_report = recorder.groups["dta.mbist"].report()
    assert {c["name"] for c in read_report["crosses"]} == {"port_way_cross"}
    assert {c["name"] for c in mbist_report["crosses"]} == {"array_operation_cross"}

    # Auxiliary capture=False group samples locally and reports hits.
    recorder.sample_selftest(sample="legal_control")
    report = recorder.selftest_group.report()
    assert report["samples"] == 1
    assert report["gated"] == 0
    assert report["points"][0]["counts"]["legal_control"] == 1

    # Formal capture=True groups are paused/gated during a selftest; sampling
    # attempts must not create functional hits in selftest runs.
    recorder.sample_reset(checked=True, phase="post_scan_idle", ready=1)
    formal_report = recorder.groups["dta.reset"].report()
    assert formal_report["samples"] == 0
    assert formal_report["coverage"] == 0.0
    assert all(
        count == 0
        for point in formal_report["points"]
        for count in point["counts"].values()
    )
