"""Coverage model consistency selftest for DeqModule (local, no DUT PASS claim)."""

import re

import pytest

import coverage


CHECKPOINTS = {
    "C-RESET", "C-CACHE", "C-LANE1", "C-SPLIT", "C-BACKPRESSURE", "C-WLINE",
    "C-CREDIT", "C-RDATAMOVE", "C-UQREADY", "C-VECINACTIVE", "C-UNCACHE",
    "C-NC", "C-MMIO", "C-MMIOBUSY", "C-CBO", "C-FORCEWRITE", "C-WB",
    "C-WB-HOLD", "C-EXC", "C-IDLE", "C-DOMAIN",
}


@pytest.mark.selftest
def test_formal_group_schema_and_checkpoints():
    assert set(coverage.FORMAL_GROUPS) == {
        "G-RESET", "G-CACHE", "G-CREDIT", "G-UNCACHE", "G-CBO", "G-WB", "G-IDLE",
    }
    found = coverage.all_checkpoint_ids()
    assert CHECKPOINTS <= found, sorted(CHECKPOINTS - found)
    for gid, definition in coverage.FORMAL_GROUPS.items():
        assert definition.points, gid
        assert definition.description, gid
        assert re.search(r"C-[A-Z0-9-]+", definition.description), gid
        for point in definition.points:
            assert point.bins, (gid, point.name)
            assert re.search(r"C-[A-Z0-9-]+", point.description), (gid, point.name)
            assert "compare=" in point.description or "compare:" in point.description, (gid, point.name)
    schema = coverage.coverage_schema()
    assert set(schema) == set(coverage.FORMAL_GROUPS)
    assert coverage.FORMAL_POINT_KEYS["G-CACHE"]


@pytest.mark.selftest
def test_auxiliary_capture_false_local_sampling():
    group = coverage.create_auxiliary_group()
    raw = {key: 0 for key in coverage.RAW_PIN_SPECS}
    raw["rdata0_memoryType"] = 3
    sample = coverage.sample_auxiliary_snapshot(group, raw)
    assert sample is not None
    assert sample.point_bins["diagnostic_boundary_class"] == ("memtype_011_boundary",)
    report = group.report()
    assert report["samples"] == 1
    assert report["points"][0]["counts"]["memtype_011_boundary"] == 1


@pytest.mark.selftest
def test_snapshot_and_real_native_dut_binding(native_dut):
    raw = coverage.capture_raw_snapshot(native_dut)
    assert set(raw) == set(coverage.RAW_PIN_SPECS)
    derived = coverage.derive_snapshot(raw)
    assert "sbuf_occupancy" in derived and "deq_pair_class" in derived
    reset_group = coverage.bind_reset_group(native_dut)
    assert reset_group.instance == "DeqModule.G-RESET"
    assert reset_group.definition.name == "G-RESET"
