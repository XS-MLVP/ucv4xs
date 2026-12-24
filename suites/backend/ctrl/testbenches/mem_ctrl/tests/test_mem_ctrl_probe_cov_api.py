"""Real selftest: the coverage API surface used by the environment is consistent."""

import pytest

import suites.backend.ctrl.testbenches.mem_ctrl.coverage as cov


@pytest.mark.selftest
def test_coverage_api_surface_is_consistent():
    groups = cov.instantiate_formal_groups()
    assert "memctrl.top_reg" in groups
    assert set(cov.SNAPSHOT_SAMPLERS) == set(groups)
    assert callable(cov.sample_group_snapshot)
    assert callable(cov.coverage_execution)

    # The local traceability bookkeeping must be self-consistent.
    cov.verify_catalog()
