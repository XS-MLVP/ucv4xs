"""Self-checks for the functional coverage model.

These are auxiliary checks only: the coverage groups used here are
``capture=False``, they assert local bind/sample behaviour, and their hits never
enter the formal functional coverage JSON.  They do not claim any DUT
functional pass; real sampling and comparison run in the environment/test
stages.
"""

import pytest

import suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.coverage as cov_model


@pytest.mark.selftest
def test_definition_traceability_is_consistent():
    errors = cov_model.definition_consistency_errors()
    assert errors == [], errors
    goals = {entry["goal"] for entry in cov_model.GROUP_TRACEABILITY}
    assert {"COV-NORMAL", "COV-CAPACITY", "COV-BYPASS", "COV-FLUSH", "COV-RESET"} <= goals
    assert cov_model.VARIANT == "FltRegionModule/fp_region/iq_falu_fmul_fdiv_1"
    assert cov_model.COV_EVENTS.points
    cross = [
        cp.name
        for group in list(cov_model.SIGNAL_GROUPS.values()) + [cov_model.COV_EVENTS]
        for cp in group.points
        if "cross:" in cp.description
    ]
    assert {"priority_conflict", "resp_flush_same", "reset_with_event"} <= set(cross)


@pytest.mark.selftest
def test_formal_groups_bind_to_real_ports(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    dut = native_dut
    groups = cov_model.instantiate_signal_groups(
        dut, dut.clock, suffix="bindcheck", capture=False
    )
    assert set(groups) == set(cov_model.SIGNAL_GROUPS)
    for name, group in groups.items():
        report = group.report()
        assert report["instance"].startswith(name + "."), report["instance"]
        assert report["samples"] == 0, (name, report["samples"])
        assert report["points"], name
        assert all(point["coverage"] == 0.0 for point in report["points"]), name


@pytest.mark.selftest
def test_selftest_group_samples_and_asserts_locally(iq_falu_fmul_fdiv_1__native_dut):
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    dut = native_dut
    group = cov_model.make_selftest_group(dut, dut.clock, suffix="selftest")
    for _ in range(3):
        dut.Step(1)

    group.sample({"valid_num": 0, "can_accept": 1, "deq_valid": 0})
    counts = {point["name"]: point["counts"] for point in group.report()["points"]}
    assert counts["valid_num"]["empty"] == 1
    assert counts["can_accept"]["ready"] == 1
    assert counts["deq_valid"]["idle"] == 1

    # Negative control: a different value must land in a different bin.
    group.sample({"valid_num": 5, "can_accept": 1, "deq_valid": 0})
    counts = {point["name"]: point["counts"] for point in group.report()["points"]}
    assert counts["valid_num"]["empty"] == 1
    assert counts["valid_num"]["high"] == 1
