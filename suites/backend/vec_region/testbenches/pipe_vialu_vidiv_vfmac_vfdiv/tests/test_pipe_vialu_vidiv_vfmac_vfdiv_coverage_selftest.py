"""Bookkeeping self-check for the functional coverage model.

This only verifies that the declarative coverage module imports, that every
checkpoint/scenario maps to a declared group, that the declared points and
crosses belong to their groups, and that the groups can bind to the real DUT
pins. It does not advance the clock, sample real pin values or claim any
functional pass.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv import coverage


@pytest.mark.selftest
def test_coverage_accounting():
    summary = coverage.assert_coverage_accounting()
    assert summary["groups"] == len(coverage.GROUP_DEFS)
    assert summary["groups"] == len(coverage.GROUP_POINTS)
    assert summary["checkpoints"] == 17
    assert summary["points"] == sum(len(names) for names in coverage.GROUP_POINTS.values())
    assert summary["crosses"] == len(coverage.COVERAGE_CROSSES)
    assert summary["active_scenarios"] > 0
    assert summary["gap_scenarios"] == len(coverage.SCENARIO_GAP_REASONS)


@pytest.mark.selftest
def test_coverage_point_declarations():
    summary = coverage.assert_coverage_points()
    assert summary["points"] > 0
    assert summary["bins"] > 0
    assert summary["crosses"] == len(coverage.COVERAGE_CROSSES)
    for checkpoint, entry in coverage.COVERAGE_CHECKPOINTS.items():
        assert entry["goal"] == 100
        assert entry["weight"] == 1
        assert entry["ignore"] is False
        assert entry["status"] in {"implemented", "observed_gap"}


@pytest.mark.selftest
def test_coverage_groups_bind_to_real_dut(pipe_vialu_vidiv_vfmac_vfdiv__native_dut):
    native_dut = pipe_vialu_vidiv_vfmac_vfdiv__native_dut
    groups = coverage.build_coverage_groups(native_dut)
    assert len(groups) == len(coverage.GROUP_DEFS)
    assert all(group is not None for group in groups)
    selfcheck = coverage.build_selfcheck_group(native_dut)
    assert selfcheck is not None
