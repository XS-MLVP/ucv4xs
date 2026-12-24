"""Coverage-model consistency and sampling-interface self-check.

Infrastructure only: it checks that every active checkpoint has a traceable
coverage group, that deferred/open families keep their reasons, and that the
direct/derived sampling interfaces are callable.  It does not compare DUT
outputs and does not count as functional coverage credit.
"""

import pytest

from suites.backend.ctrl.testbenches.trace import coverage


@pytest.mark.selftest
def test_formal_groups_are_unique_and_traceable():
    definitions = coverage.FORMAL_GROUP_DEFINITIONS
    names = [definition.name for definition in definitions.values()]
    assert len(names) == len(set(names))

    for definition in definitions.values():
        assert definition.goal == 100.0, definition.name
        entry = coverage.COVERAGE_TRACEABILITY.get(definition.name)
        assert entry is not None, definition.name
        assert entry["sampling"] in {"bind", "monitor"}, definition.name
        assert entry["checkpoint"] in definition.description, definition.name
        assert entry["scenarios"], definition.name
        assert entry["observation"], definition.name
        assert entry["stimulus"], definition.name
        assert entry["comparator"], definition.name
        for point in definition.points:
            assert point.bins, (definition.name, point.name)
            assert point.description, (definition.name, point.name)
            assert point.source, (definition.name, point.name)
            assert point.goal == 100.0, (definition.name, point.name)
            assert point.weight == 1, (definition.name, point.name)
            for bin_name, spec in point.bins.items():
                assert bin_name, (definition.name, point.name)
                assert spec.at_least >= 1, (definition.name, point.name, bin_name)


@pytest.mark.selftest
def test_cross_point_families_are_declared():
    definitions_by_name = {
        definition.name: definition
        for definition in coverage.FORMAL_GROUP_DEFINITIONS.values()
    }
    for group_name, point_names in coverage.COVERAGE_CROSSES.items():
        definition = definitions_by_name[group_name]
        actual = {point.name for point in definition.points}
        assert set(point_names) <= actual, group_name


@pytest.mark.selftest
def test_active_checkpoints_have_formal_or_selftest_coverage():
    covered = {
        entry["checkpoint"] for entry in coverage.COVERAGE_TRACEABILITY.values()
    }
    assert coverage.ACTIVE_CHECKPOINTS <= covered

    for name, entry in coverage.DEFERRED_COVERAGE.items():
        assert entry["status"] == "deferred", name
        assert entry["reason"], name
        assert entry["source"].startswith("docs/spec/verification/Trace.md"), name

    deferred_checkpoints = {
        entry["checkpoint"] for entry in coverage.DEFERRED_COVERAGE.values()
    }
    assert not (deferred_checkpoints & covered)

    selftest_entry = coverage.COVERAGE_TRACEABILITY[
        "Trace.interface.no_handshake.selftest"
    ]
    assert selftest_entry["sampling"] == "capture=False selftest"
    assert "Trace.interface.no_handshake.selftest" not in coverage.FORMAL_GROUP_DEFINITIONS


@pytest.mark.selftest
def test_category_helpers_are_total():
    assert coverage.iretire_sum_class(0) == 0
    assert coverage.iretire_sum_class(1) == 1
    assert coverage.iretire_sum_class(31) == 1
    assert coverage.iretire_sum_class(32) == 2
    assert coverage.iretire_sum_class(247) == 2
    assert coverage.iretire_sum_class(248) == 3
    assert coverage.iretire_sum_class(249) == 4

    codes = {
        coverage.bp_condition_code(enable, stall, occupancy)
        for enable in (0, 1)
        for stall in (0, 1)
        for occupancy in (0, 1)
    }
    assert codes == set(range(8))


@pytest.mark.selftest
def test_direct_signal_groups_bind(trace__native_dut):
    native_dut = trace__native_dut
    groups = coverage.bind_direct_coverage(native_dut.clock, native_dut)
    assert [group.instance for group in groups] == [
        "Trace.ingress.valid",
        "Trace.output.valid",
        "Trace.backpressure.control",
        "Trace.reset.control",
    ]
    for group in groups:
        report = group.report()
        assert report["schema"]["points"], group.instance
        assert report["schema"]["description"], group.instance


@pytest.mark.selftest
def test_derived_sampling_helpers(trace__native_dut):
    native_dut = trace__native_dut
    groups = coverage.create_manual_groups()
    assert set(groups) == set(coverage.MANUAL_GROUP_DEFINITIONS)

    samples = [
        coverage.sample_ingress_capture(
            groups["ingress_capture"],
            valid_prefix_len=8,
            commit_hold=0,
            hold_transition=coverage.HOLD_NEW_ACCEPT,
        ),
        coverage.sample_group_form_cycle(groups["group_form_cycle"], groups_per_cycle=0),
        coverage.sample_group_form_group(
            groups["group_form_group"],
            group_block_count=8,
            boundary_reason=coverage.BOUNDARY_TAIL_VALID_END,
            group_itype=1,
            group_ilastsize=1,
            iretire_sum=248,
        ),
        coverage.sample_buffer(
            groups["buffer"],
            occupancy_after=8,
            enqueue_count=8,
            dequeue_count=0,
            same_cycle=coverage.SAME_CYCLE_ENQUEUE_ONLY,
            wrap=1,
        ),
        coverage.sample_dequeue(
            groups["dequeue"], valid_slots=3, compete_class=1
        ),
        coverage.sample_output_mapping(
            groups["output_mapping"], pc_slot_class=3, encoder_slot_class=2
        ),
        coverage.sample_backpressure(
            groups["backpressure"],
            enable=1,
            stall=0,
            occupancy_nonempty=1,
            enable_fall=1,
        ),
        coverage.sample_reset_recovery(
            groups["reset_recovery"], reset_phase=coverage.RESET_RELEASE_FIRST_EDGE
        ),
    ]

    for sample in samples:
        assert sample is not None
        assert sample.gated is True

    for key, group in groups.items():
        report = group.report()
        assert report["sampling_backend"] == "manual", key
        assert report["schema"]["points"], key


@pytest.mark.selftest
def test_interface_selftest_group_is_isolated(trace__native_dut):
    native_dut = trace__native_dut
    port_names = [name for name in dir(native_dut) if name.startswith("io_")]
    assert not any("ready" in name for name in port_names)
    assert not any(
        token in name for name in port_names for token in ("flush", "replay", "cancel")
    )
    assert hasattr(native_dut, "io_out_blockRobCommit")

    group = coverage.build_interface_selftest_group()
    sample = group.sample(
        {
            "ready_ports": 0,
            "flush_replay_cancel_ports": 0,
            "commit_is_registered": 1,
        }
    )
    assert sample is not None
    assert sample.gated is False
    assert sample.point_bins["ready_ports"] == ("absent",)
    assert sample.point_bins["flush_replay_cancel_ports"] == ("absent",)
    assert sample.point_bins["commit_is_registered"] == ("yes",)
    report = group.report()
    assert report["schema"]["description"].startswith("G-OUTPUT CK-NO-HANDSHAKE")
    assert report["sampling_backend"] == "manual"
    assert report["samples"] == 1
    assert report["coverage"] > 0.0
