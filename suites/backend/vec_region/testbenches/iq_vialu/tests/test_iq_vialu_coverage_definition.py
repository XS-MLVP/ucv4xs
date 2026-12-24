"""Coverage-definition consistency self-check (not DUT functional credit)."""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu.coverage import (
    CHECKPOINT_TO_GROUP,
    FORMAL_COVERAGE_GROUPS,
    FORMAL_GROUP_BUILDERS,
    SELFTEST_GROUP,
    build_selftest_group,
    check_coverage_consistency,
    get_coverage_groups,
    get_selftest_group,
)


@pytest.mark.selftest
def test_coverage_definition_matches_checkpoints():
    report = check_coverage_consistency()
    assert set(report["checkpoints"]) == set(CHECKPOINT_TO_GROUP)
    assert len(report["formal_groups"]) == len(FORMAL_COVERAGE_GROUPS)
    assert "enq_port_pair" in report["crosses"]
    assert report["formal_selftest_isolated"] is True


@pytest.mark.selftest
def test_selftest_group_is_isolated_from_formal_coverage():
    formal = get_coverage_groups()
    selftest = get_selftest_group()
    assert selftest is SELFTEST_GROUP
    assert selftest not in formal


@pytest.mark.selftest
def test_formal_groups_bind_real_dut_pins(iq_vialu__native_dut):
    native_dut = iq_vialu__native_dut
    groups = {
        name: builder(native_dut) for name, builder in FORMAL_GROUP_BUILDERS.items()
    }
    assert set(groups) == {group.name for group in FORMAL_COVERAGE_GROUPS}
    for name, group in groups.items():
        report = group.report()
        assert report["schema"]["name"] == name
        assert report["sampling_backend"]


@pytest.mark.selftest
def test_selftest_group_samples_real_dut_pin(iq_vialu__native_dut):
    native_dut = iq_vialu__native_dut
    group = build_selftest_group(native_dut)
    native_dut.Step(2)
    group.sample({"issue_valid": int(native_dut.out_deq_0_valid.value)})
    report = group.report()
    assert report["samples"] >= 1
    assert report["schema"]["name"] == "selftest_issue_valid"
    assert report["sampling_backend"]
