"""Functional coverage model self-checks (accounting only; not DUT credit)."""

import pytest

import coverage as cov


def _obs(**overrides):
    from transactions import InputEdgeObservation

    values = {
        "tick": 1,
        "phase": "RISING_STABLE",
        "clock": 1,
        "reset": 0,
        "io_valid": 1,
        "io_bits_valid": 1,
        "io_bits_success": 1,
        "io_bits_coreid": 0x01,
    }
    values.update(overrides)
    return InputEdgeObservation(**values)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_consistency_report_ok():
    report = cov.consistency_report()
    assert report["ok"] is True, report["failures"]
    assert report["checkpoints"] == list(cov.CHECKPOINTS)
    assert report["active_scenarios"] == list(cov.ACTIVE_SCENARIOS)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_edge_classification_and_sampling_rules():
    groups = cov.instantiate_coverage_groups(include_selftest=True)
    assert set(groups) == {
        "call_on",
        "no_call",
        "reset_gate",
        "payload",
        "valid_field",
        "selfcheck",
    }

    enabled = cov.make_edge_snapshot(
        _obs(io_bits_coreid=0x80),
        expected_enable=1,
        phase_ok=True,
        pins_match=True,
        consecutive_run_len=1,
    )
    cls = cov.derive_edge_classification(enabled)
    assert cls["classified_enable"] == 1 and cls["enabled_ok"] == 1
    assert cls["observed_success"] == 1 and cls["observed_coreid"] == 0x80
    sampled = cov.sample_edge(groups, enabled)
    assert sampled["call_on"]["cp_call_enable"] == 1
    assert sampled["call_on"]["cp_args"] == 1
    assert sampled["payload"]["cp_args_type_boundary"] == 0x80
    assert sampled["payload"]["cp_args_cross"] == 0x180
    assert sampled["no_call"]["cp_gate_valid0"] == 0

    valid0 = cov.make_edge_snapshot(
        _obs(io_valid=0),
        expected_enable=0,
        phase_ok=True,
        pins_match=True,
    )
    c_v0 = cov.derive_edge_classification(valid0)
    assert c_v0["classified_enable"] == 0 and c_v0["valid0_edge_clean"] == 1
    assert c_v0["reset1_edge_clean"] == 0

    reset1 = cov.make_edge_snapshot(
        _obs(reset=1),
        expected_enable=0,
        phase_ok=True,
        pins_match=True,
    )
    c_r1 = cov.derive_edge_classification(reset1)
    assert c_r1["reset1_edge_clean"] == 1 and c_r1["valid0_edge_clean"] == 0

    withdrawn = cov.make_edge_snapshot(
        _obs(io_valid=0),
        expected_enable=0,
        phase_ok=True,
        pins_match=True,
        withdrawn_after_run4=True,
    )
    assert cov.sample_edge(groups, withdrawn)["call_on"]["cp_call_withdraw_after_run"] == 1

    valid_pair = cov.make_edge_snapshot(
        _obs(io_bits_valid=0),
        expected_enable=1,
        phase_ok=True,
        pins_match=True,
        valid_pair_same_args=True,
        reset_recovery_clean=True,
    )
    out_pair = cov.sample_edge(groups, valid_pair)
    assert out_pair["valid_field"]["cp_valid_field0"] == 1
    assert out_pair["valid_field"]["cp_valid_pair"] == 1
    assert out_pair["reset_gate"]["cp_reset_recovery"] == 1

    mismatch = cov.make_edge_snapshot(
        _obs(),
        expected_enable=1,
        phase_ok=True,
        pins_match=False,
    )
    assert cov.derive_edge_classification(mismatch)["enabled_ok"] == 0
    bad_phase = cov.make_edge_snapshot(
        _obs(),
        expected_enable=1,
        phase_ok=False,
        pins_match=True,
    )
    assert cov.derive_edge_classification(bad_phase)["enabled_ok"] == 0

    deferred = cov.instantiate_coverage_groups(include_deferred=True)
    assert {"macro_branch", "macro_config"} <= set(deferred)
    sampled_build = cov.sample_build_record(deferred, branch_outcome=3, config_status=2)
    assert sampled_build["macro_branch"]["cp_macro_branch"] == 3
    assert sampled_build["macro_config"]["cp_macro_config"] == 2
    with pytest.raises(ValueError):
        cov.sample_build_record(deferred, branch_outcome=5)
