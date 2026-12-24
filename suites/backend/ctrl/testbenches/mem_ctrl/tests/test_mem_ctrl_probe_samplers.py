"""Real selftest: every formal group has a callable transaction-snapshot sampler."""

import pytest

import suites.backend.ctrl.testbenches.mem_ctrl.coverage as cov


@pytest.mark.selftest
def test_every_formal_group_has_a_snapshot_sampler():
    groups = cov.instantiate_formal_groups()
    for name in groups:
        assert name in cov.SNAPSHOT_SAMPLERS
        assert callable(cov.SNAPSHOT_SAMPLERS[name])

    group = groups["memctrl.top_reg"]
    payload = {
        "delay_class": "registered_1_cycle",
        "field_class": "csr",
        "first_cycle": "defined_sample",
        "config_effect": "no_spec_load",
    }
    cov.sample_group_snapshot("memctrl.top_reg", group, payload)
    cov.sample_group_snapshot("memctrl.top_reg", group, payload)
    assert group.report() is not None
