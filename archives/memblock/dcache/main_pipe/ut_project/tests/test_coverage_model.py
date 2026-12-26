"""Selftest for the MainPipe functional coverage model.

Runs capture=False auxiliary coverage groups and traceability consistency
assertions; it is not a DUT functional scenario and contributes no formal
functional coverage hits.
"""

import pytest

import coverage


@pytest.mark.selftest
def test_coverage_model_selfcheck():
    summary = coverage.run_coverage_selfcheck()
    assert set(coverage.FORMAL_GROUP_DEFS).issubset(summary)
    for name, item in summary.items():
        assert item["goal_met"] is True, name
        if name != "deferred_disposition":
            assert item["negative_control"] == "rejected", name
    assert len(coverage.ACTIVE_SCENARIOS) == 22
    assert len(coverage.DEFERRED_SCENARIOS) == 7
