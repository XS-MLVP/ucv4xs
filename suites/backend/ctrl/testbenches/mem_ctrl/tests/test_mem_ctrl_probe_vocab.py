"""Real selftest: the top_reg snapshot vocabulary is accepted by the sampler."""

import pytest

import suites.backend.ctrl.testbenches.mem_ctrl.coverage as cov


@pytest.mark.selftest
def test_top_reg_vocabulary_round_trips():
    groups = cov.instantiate_formal_groups()
    group = groups["memctrl.top_reg"]
    payload = {
        "delay_class": "registered_1_cycle",
        "field_class": "csr",
        "first_cycle": "defined_sample",
        "config_effect": "no_spec_load",
    }
    cov.sample_group_snapshot("memctrl.top_reg", group, payload)
    assert group.report() is not None
