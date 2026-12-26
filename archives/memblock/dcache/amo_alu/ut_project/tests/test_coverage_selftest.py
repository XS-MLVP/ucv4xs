"""Self-checks for the AMOALU functional coverage model (not DUT functional credit)."""

import importlib.util
from pathlib import Path
import sys

import pytest


def _load_coverage_module():
    name = "amoalu_coverage_model"
    if name in sys.modules:
        return sys.modules[name]
    module_path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location(name, module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_traceability_and_definitions():
    cov = _load_coverage_module()
    issues = cov.traceability_issues()
    assert issues == [], issues
    cov.assert_traceability()
    # formal groups: 5 definitions, all have checkpoints and scenarios in descriptions
    assert set(cov.FORMAL_GROUP_DEFS) == {
        "amoalu_interface_mask",
        "amoalu_add",
        "amoalu_logic",
        "amoalu_cmp",
        "amoalu_default",
    }
    for name, definition in cov.FORMAL_GROUP_DEFS.items():
        schema = definition.to_dict()
        assert schema["points"], name
        assert "C-" in definition.description, name
        assert "A-" in definition.description, name
        assert "S-" in definition.description, name
    assert cov.SELFTEST_GROUP.name == "amoalu_coverage_selftest"


@pytest.mark.selftest
def test_auxiliary_capture_false_group_local_assertions():
    cov = _load_coverage_module()
    group = cov.instantiate_selftest_group()
    assert group._capture is False
    combos = [
        (0x8, 0),
        (0x8, 1),
        (0x8, 2),
        (0x8, 3),
        (0xA, 0),
        (0xA, 1),
        (0xA, 2),
        (0xA, 3),
        (0x5, 0),
        (0x5, 1),
        (0x5, 2),
        (0x5, 3),
    ]
    for cmd, pop in combos:
        sample = cov.sample_selftest(group, cmd=cmd, mask_pop=pop)
        assert sample is not None
        assert sample.gated is False
    report = group.report()
    assert report["samples"] == 12
    assert report["goal_met"] is True
    assert report["coverage"] == 100.0
    assert report["sampling_backend"] == "manual"
    assert report["sampling_contract"]["kind"] == "transaction"
    assert report["crosses"][0]["coverage"] == 100.0


@pytest.mark.selftest
def test_formal_group_sampling_requires_comparison_and_derives_fields():
    cov = _load_coverage_module()
    groups = cov.instantiate_amoalu_groups(capture=False)
    snapshot = cov.AmoaluPortSnapshot(
        io_mask=0x01,
        io_cmd=0x8,
        io_lhs=0x00000000000000FF,
        io_rhs=0x0000000000000001,
        io_out=0x0000000000000000,
    )
    with pytest.raises(ValueError):
        cov.sample_amoalu_transaction(groups, snapshot, compared=False)
    results = cov.sample_amoalu_transaction(groups, snapshot, compared=True)
    assert set(results) == set(groups)
    iface_report = groups["amoalu_interface_mask"].report()
    assert iface_report["samples"] == 1
    assert iface_report["sampling_backend"] == "manual"
    assert iface_report["sampling_contract"]["kind"] == "transaction"
    add_report = groups["amoalu_add"].report()
    point_counts = {p["name"]: p["counts"] for p in add_report["points"]}
    assert point_counts["add_narrow_lane"]["byte_lane_0"] == 1
    assert point_counts["add_carry_class"]["lane_wrap_carry"] == 1
    assert point_counts["add_operand_boundary"]["single_bit"] == 1
    # cross bin for byte_lane_0 x lane_wrap_carry must hit
    add_cross = add_report["crosses"][0]
    cross_bin_ids = {tuple(b["tuple"]): b["id"] for b in add_cross["bins"]}
    assert add_cross["counts"][cross_bin_ids[("byte_lane_0", "lane_wrap_carry")]] == 1


@pytest.mark.selftest
def test_formal_group_ignore_bins_are_recorded_not_counted():
    cov = _load_coverage_module()
    groups = cov.instantiate_amoalu_groups(capture=False)
    snapshot = cov.AmoaluPortSnapshot(
        io_mask=0x05,
        io_cmd=0x8,
        io_lhs=0x0000000000000001,
        io_rhs=0x0000000000000002,
        io_out=0x0000000000000000,
    )
    cov.sample_amoalu_transaction(groups, snapshot, compared=True)
    add_report = groups["amoalu_add"].report()
    lane_point = [p for p in add_report["points"] if p["name"] == "add_narrow_lane"][0]
    assert lane_point["ignored"] == 1
    assert lane_point["counts"]["non_contiguous_p2"] == 1
    # the ignored bin is excluded from the point coverage denominator
    assert lane_point["coverage"] == 0.0


@pytest.mark.selftest
def test_formal_group_unclassified_cmd_recorded_as_ignore():
    cov = _load_coverage_module()
    groups = cov.instantiate_amoalu_groups(capture=False)
    snapshot = cov.AmoaluPortSnapshot(
        io_mask=0xFF,
        io_cmd=0x15,
        io_lhs=0x1,
        io_rhs=0x2,
        io_out=0x0,
    )
    cov.sample_amoalu_transaction(groups, snapshot, compared=True)
    iface_report = groups["amoalu_interface_mask"].report()
    cmd_point = [p for p in iface_report["points"] if p["name"] == "cmd_code"][0]
    assert cmd_point["ignored"] == 1
    assert cmd_point["counts"]["unclassified_high"] == 1


@pytest.mark.selftest
def test_formal_group_default_cmd_sampling_hits_integer_bins_and_cross():
    cov = _load_coverage_module()
    groups = cov.instantiate_amoalu_groups(capture=False)
    mask_modes = (0x00, 0xFF, 0x01, 0x5A)
    for cmd in range(8):
        for mask in mask_modes:
            snapshot = cov.AmoaluPortSnapshot(
                io_mask=mask,
                io_cmd=cmd,
                io_lhs=0x1122334455667788,
                io_rhs=0x99AABBCCDDEEFF00,
                io_out=0x0,
            )
            cov.sample_amoalu_transaction(groups, snapshot, compared=True)
        equal_snapshot = cov.AmoaluPortSnapshot(
            io_mask=0xF0,
            io_cmd=cmd,
            io_lhs=0xA5A5A5A5A5A5A5A5,
            io_rhs=0xA5A5A5A5A5A5A5A5,
            io_out=0x0,
        )
        cov.sample_amoalu_transaction(groups, equal_snapshot, compared=True)
    report = groups["amoalu_default"].report()
    assert report["coverage"] == 100.0, report
    assert report["goal_met"] is True
    point_counts = {p["name"]: p["counts"] for p in report["points"]}
    for cmd in range(8):
        assert point_counts["default_cmd"]["cmd_%d" % cmd] == len(mask_modes) + 1
    cross = report["crosses"][0]
    assert cross["coverage"] == 100.0, cross
    assert all(count >= 1 for count in cross["counts"].values())
