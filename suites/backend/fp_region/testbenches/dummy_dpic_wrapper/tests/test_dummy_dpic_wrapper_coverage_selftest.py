"""Self-check for the functional coverage model of DummyDPICWrapper_PhyFpRegState.

This is an auxiliary selftest: it validates the coverage bookkeeping and the
``EdgeSample`` -> bin sampling path with synthetic, observable edge records
(``capture=False``).  It deliberately does **not** claim any DPI behaviour: the
registered build defines no ``DIFFTEST`` call body and links no approved endpoint
(Q-CONFIG/Q-ENV), so DPI call count / argument equality / endpoint linkage are
gaps and are not modelled as runtime bins.  The formal groups (``capture=True``)
are built so the run's functional-coverage JSON lists ``dut.*`` groups with real
counts from the non-selftest environment cases.
"""

import pytest

import suites.backend.fp_region.testbenches.dummy_dpic_wrapper.coverage as cov


def _point_counts(group, point_name):
    report = group.report()
    for point in report["points"]:
        if point["name"] == point_name:
            return point["counts"]
    raise AssertionError(f"missing point {point_name!r} in {report}")


def _sample(cycle, *, reset=0, value_pattern=cov.PATTERN_UNIQUE_INCREMENT,
            coreid=0x00, recover_phase=cov.RECOVER_LATER):
    return cov.EdgeSample(
        cycle=cycle,
        reset=reset,
        enable=1 - reset,
        value_pattern=value_pattern,
        coreid=coreid,
        recover_phase=recover_phase,
    )


@pytest.mark.selftest
def test_coverage_checkpoint_traceability_is_complete():
    assert cov.traceability_errors() == []
    assert set(cov.FORMAL_GROUP_DEFS) == {
        "accept",
        "value_classes",
        "coreid_classes",
        "reset_sequence",
        "reset_recover",
    }


@pytest.mark.selftest
def test_coverage_policy_goal_threshold_weight_and_cross():
    assert cov.coverage_policy_errors() == []
    assert cov.COVERAGE_POLICY["group_goal"] == 100.0
    assert cov.COVERAGE_POLICY["bin_at_least"] == 1
    assert cov.CROSS_RATIONALE
    for definition in cov.FORMAL_GROUP_DEFS.values():
        assert definition.crosses == ()


@pytest.mark.selftest
def test_checkpoint_bindings_link_stimulus_sampling_and_comparison():
    assert set(cov.CHECKPOINT_BINDINGS) == set(cov.CHECKPOINT_TRACEABILITY)
    for checkpoint, binding in cov.CHECKPOINT_BINDINGS.items():
        assert binding.checkpoint == checkpoint
        assert binding.requirement.startswith("R-")
        assert binding.scenarios
        assert set(binding.scenarios) <= cov.DECLARED_SCENARIOS
        assert binding.legal_stimulus
        assert binding.sampling_phase
        assert binding.valid_condition
        assert binding.comparison_location
        if binding.status == "runtime":
            definition = cov.FORMAL_GROUP_DEFS[binding.group]
            names = {point.name for point in definition.points}
            assert set(binding.points) <= names
        else:
            assert binding.group is None


@pytest.mark.selftest
def test_coverage_pattern_and_coreid_classifiers():
    assert cov.classify_value_pattern([0] * 256) == cov.PATTERN_ALL_ZERO
    assert cov.classify_value_pattern([(1 << 64) - 1] * 256) == cov.PATTERN_ALL_ONE
    assert cov.classify_value_pattern(list(range(256))) == cov.PATTERN_UNIQUE_INCREMENT
    walk = [1 << (index % 64) for index in range(256)]
    assert cov.classify_value_pattern(walk) == cov.PATTERN_SINGLE_BIT_WALK
    adjacent = [index ^ (index >> 1) for index in range(256)]
    assert cov.classify_value_pattern(adjacent) == cov.PATTERN_ADJACENT_DIFF
    assert cov.classify_value_pattern([0xDEADBEEF] * 256) == cov.PATTERN_MIXED
    assert cov.classify_coreid(0x00) == cov.COREID_ZERO
    assert cov.classify_coreid(0x01) == cov.COREID_ONE
    assert cov.classify_coreid(0x55) == cov.COREID_55
    assert cov.classify_coreid(0xAA) == cov.COREID_AA
    assert cov.classify_coreid(0xFF) == cov.COREID_ALL_ONE
    assert cov.classify_coreid(0x80) == cov.COREID_HIGH_BIT
    assert cov.classify_coreid(0x10) == cov.COREID_OTHER


@pytest.mark.selftest
def test_auxiliary_selftest_group_samples_and_asserts():
    model = cov.build_coverage_model(prefix="selftest", capture=False)

    model.sample_edge(_sample(0, coreid=0x00))
    model.sample_edge(
        _sample(
            1,
            value_pattern=cov.PATTERN_MIXED,
            coreid=0xFF,
            recover_phase=cov.RECOVER_FIRST_AFTER_RELEASE,
        )
    )
    model.sample_edge(
        _sample(
            2,
            reset=1,
            value_pattern=cov.PATTERN_MIXED,
            coreid=0x55,
            recover_phase=cov.RECOVER_SUPPRESSED_WINDOW,
        )
    )

    assert _point_counts(model.groups["accept"], "edge")["accepted"] >= 2
    assert _point_counts(model.groups["accept"], "edge")["suppressed"] == 1
    assert _point_counts(model.groups["value_classes"], "pattern")["unique_increment"] >= 1
    assert _point_counts(model.groups["value_classes"], "pattern")["mixed"] == 2
    assert _point_counts(model.groups["coreid_classes"], "pattern")["zero_00"] >= 1
    assert _point_counts(model.groups["coreid_classes"], "pattern")["all_ff"] >= 1
    assert _point_counts(model.groups["coreid_classes"], "pattern")["alt_55"] >= 1
    assert _point_counts(model.groups["reset_sequence"], "reset_state")["asserted"] == 1
    assert _point_counts(model.groups["reset_sequence"], "reset_state")["released"] >= 2
    recover = _point_counts(model.groups["reset_recover"], "phase")
    assert recover["suppressed_window"] == 1
    assert recover["first_edge_after_release"] == 1
    assert recover["later_edge"] >= 1

    # An auxiliary model must never leak into the formal functional report.
    assert model.capture is False


@pytest.mark.selftest
def test_every_formal_bin_is_reachable_from_observable_samples():
    """Every formal bin must be reachable from a legal observable edge class."""

    model = cov.build_coverage_model(prefix="reachable", capture=False)
    cycle = 0
    model.sample_edge(_sample(cycle, value_pattern=cov.PATTERN_ALL_ZERO))
    model.sample_edge(_sample(cycle, value_pattern=cov.PATTERN_ALL_ONE))
    model.sample_edge(_sample(cycle, value_pattern=cov.PATTERN_UNIQUE_INCREMENT))
    model.sample_edge(_sample(cycle, value_pattern=cov.PATTERN_SINGLE_BIT_WALK))
    model.sample_edge(_sample(cycle, value_pattern=cov.PATTERN_ADJACENT_DIFF))
    model.sample_edge(_sample(cycle, value_pattern=cov.PATTERN_MIXED))
    for index, coreid in enumerate((0x00, 0x01, 0x55, 0xAA, 0x80, 0xFF, 0x10)):
        model.sample_edge(_sample(index, coreid=coreid))
    model.sample_edge(
        _sample(10, reset=1, recover_phase=cov.RECOVER_SUPPRESSED_WINDOW)
    )
    model.sample_edge(
        _sample(11, reset=0, recover_phase=cov.RECOVER_FIRST_AFTER_RELEASE)
    )
    model.sample_edge(_sample(12, reset=0, recover_phase=cov.RECOVER_LATER))

    for name, report in model.reports().items():
        for point in report["points"]:
            for bin_name, count in point["counts"].items():
                assert count >= 1, f"{name}.{point['name']}.{bin_name} was not reachable"


@pytest.mark.selftest
def test_formal_group_reports_have_expected_shape():
    # The runner pauses managed functional sampling for ``selftest`` tests, so
    # a capture=True model built here is intentionally not counted as formal
    # coverage credit.  Non-selftest environment cases build the same model in
    # the ``env`` fixture and are the ones that populate the functional JSON.
    formal = cov.build_coverage_model(prefix="formal", capture=True)
    reports = formal.reports()
    assert set(reports) == set(cov.FORMAL_GROUP_DEFS)
    for name, report in reports.items():
        assert report["instance"] == f"formal.{name}"
        assert report["samples"] == 0
        assert report["coverage"] == 0.0
        assert report["schema"]["name"] == cov.FORMAL_GROUP_DEFS[name].name
        assert report["points"]
