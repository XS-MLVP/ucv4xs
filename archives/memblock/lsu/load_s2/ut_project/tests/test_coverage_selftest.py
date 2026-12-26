"""Coverage-model self-check: capture=False local sampling, schema consistency and error controls."""

import pytest

from coverage import (
    CHECKPOINT_IDS,
    FORMAL_GROUP_DEFS,
    SELFTEST_PROBE,
    checkpoint_point_map,
    create_selftest_probe,
    create_selftest_recorder,
    derive_observation,
    missing_checkpoints,
    read_dut_snapshot,
    traceability_problems,
)


@pytest.mark.selftest
def test_coverage_schema_traceability():
    """Every design checkpoint is linked to a coverage point or static record."""
    assert len(CHECKPOINT_IDS) == 33
    assert set(FORMAL_GROUP_DEFS) == {
        "G-PIPE", "G-PAYLOAD", "G-RESET", "G-FWD", "G-CLASS", "G-EXC", "G-CAUSE",
        "G-FAST", "G-QUERY", "G-STATUS", "G-TRAIN", "G-COMB", "G-PERF",
    }
    assert missing_checkpoints() == []
    mapping = checkpoint_point_map()
    assert len(mapping) == len(CHECKPOINT_IDS)
    for checkpoint in ("C-PIPE-ADVANCE", "C-CAUSE-NUKE", "C-PERF"):
        assert any(ref.startswith("G-") for ref in mapping[checkpoint])
    for checkpoint in ("C-LEGAL-DOMAIN", "C-OBS-GAP", "C-VERSION-PARAM"):
        assert mapping[checkpoint][0].startswith("static:")
    assert traceability_problems() == []


@pytest.mark.selftest
def test_observation_fields_cover_every_point(native_dut):
    """A real DUT snapshot yields every field a formal cover point declares."""
    snapshot = read_dut_snapshot(native_dut)
    fields = derive_observation((), snapshot)
    for group_name, definition in FORMAL_GROUP_DEFS.items():
        assert group_name in fields, group_name
        declared = {point.name for point in definition.points}
        missing = declared - set(fields[group_name])
        assert missing == set(), (group_name, missing)
        for point in definition.points:
            assert point.description


@pytest.mark.selftest
def test_selftest_recorder_samples_real_snapshot(native_dut):
    """capture=False instances sample a real post-edge snapshot and report them locally."""
    recorder = create_selftest_recorder()
    snapshot = read_dut_snapshot(native_dut)
    fields = recorder.sample_cycle(snapshot)
    assert all(group_name in fields for group_name in FORMAL_GROUP_DEFS)
    summary = recorder.summary()
    assert set(summary) == set(FORMAL_GROUP_DEFS)
    for group_name, row in summary.items():
        assert row["samples"] == 1, group_name
        assert row["collection_complete"] is True, group_name
        assert row["has_illegal"] is False, group_name
        report = recorder.groups[group_name].report()
        assert report["instance"] == f"LoadUnitS2.selftest.{group_name}"
        assert report["sampling_backend"] == "manual"


@pytest.mark.selftest
def test_auxiliary_probe_capture_false_report_and_error_control():
    """capture=False helper reports local bins and rejects a malformed sample at sample()."""
    probe = SELFTEST_PROBE.instantiate("LoadUnitS2.selftest_probe", capture=False)
    probe.sample({"probe_value": 0})
    probe.sample({"probe_value": 1})
    report = probe.report()
    assert report["samples"] == 2
    assert report["coverage"] == 100.0
    assert report["covered"] is True
    assert report["sampling_backend"] == "manual"
    assert probe.uncovered() == ()
    with pytest.raises(KeyError):
        probe.sample({})


@pytest.mark.selftest
def test_formal_capture_registration_and_manual_sampling_are_opted_in():
    """The process-level recorder instantiates each formal group once with capture=True."""
    from coverage import get_coverage

    formal = get_coverage()
    assert formal.capture is True
    assert formal is get_coverage()
    assert set(formal.groups) == set(FORMAL_GROUP_DEFS)
    for name, group in formal.groups.items():
        assert group.instance == f"LoadUnitS2.{name}"
