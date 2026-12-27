"""Structural and routing selfchecks for the LCredit2Decoupled coverage model."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.coverage import (
    COVERAGE_DEFINITIONS,
    COVERAGE_POLICY,
    COVERAGE_TRACE,
    DEFERRED_OBLIGATIONS,
    OUTPUT_FIELDS,
    CoverageSampler,
    QueueObservation,
    Snapshot,
    coverage_groups,
)


REQUIREMENTS = {
    "LC2D-CREDIT",
    "LC2D-ACCEPT",
    "LC2D-FIFO",
    "LC2D-CAPACITY",
    "LC2D-DELIVERY",
    "LC2D-ZERO",
    "LC2D-RECLAIM",
    "LC2D-RESET",
    "LC2D-LINK-STATE",
    "LC2D-SOURCE-CREDIT",
    "LC2D-FLIT-SEMANTICS",
    "LC2D-PARENT-RECLAIM",
    "LC2D-RESET-COORDINATION",
    "LC2D-SINK-PROGRESS",
}
BEHAVIOR_GROUPS = {
    "G-CREDIT-DISBURSEMENT",
    "G-CREDIT-SOURCE-BOUNDARY",
    "G-INPUT-ADMISSION",
    "G-FIFO-STORAGE",
    "G-CAPACITY-INVARIANT",
    "G-NONZERO-DELIVERY",
    "G-FLIT-PROTOCOL",
    "G-ZERO-CONSUME",
    "G-RECLAIM-BOUNDARY",
    "G-RESET-BOUNDARY",
    "G-SINK-PROGRESS",
}
CHECKPOINTS = {
    "CK-CREDIT",
    "CK-ACCEPT",
    "CK-FIFO",
    "CK-CAPACITY",
    "CK-DELIVERY",
    "CK-ZERO",
    "CK-RECLAIM",
    "CK-RESET",
    "CK-LINK-STATE",
    "CK-SOURCE-CREDIT",
    "CK-FLIT-SEMANTICS",
    "CK-PARENT-RECLAIM",
    "CK-RESET-COORDINATION",
    "CK-SINK-PROGRESS",
}
OPEN_CHECKPOINTS = {
    "CK-LINK-STATE",
    "CK-SOURCE-CREDIT",
    "CK-FLIT-SEMANTICS",
    "CK-PARENT-RECLAIM",
    "CK-RESET-COORDINATION",
    "CK-SINK-PROGRESS",
}


@pytest.mark.selftest
def test_formal_and_deferred_coverage_trace_is_complete():
    assert COVERAGE_POLICY == {
        "policy_id": "ucagent-default-coverage-v1",
        "default_goal": 100,
        "weight": 1,
        "ignore": False,
        "cross_scope": "explicit_named_sparse_bins",
    }
    assert set(COVERAGE_DEFINITIONS) == set(COVERAGE_TRACE)

    traced_requirements = {
        value
        for trace in COVERAGE_TRACE.values()
        for value in trace["requirements"]
    }
    traced_behavior_groups = {
        value
        for trace in COVERAGE_TRACE.values()
        for value in trace["behavior_groups"]
    }
    traced_checkpoints = {
        value
        for trace in COVERAGE_TRACE.values()
        for value in trace["checkpoints"]
    }
    deferred_requirements = {
        entry["requirement"] for entry in DEFERRED_OBLIGATIONS.values()
    }
    deferred_behavior_groups = {
        entry["behavior_group"] for entry in DEFERRED_OBLIGATIONS.values()
    }
    deferred_checkpoints = set(DEFERRED_OBLIGATIONS)

    assert traced_requirements | deferred_requirements == REQUIREMENTS
    assert traced_behavior_groups | deferred_behavior_groups == BEHAVIOR_GROUPS
    assert traced_checkpoints | deferred_checkpoints == CHECKPOINTS
    assert OPEN_CHECKPOINTS <= deferred_checkpoints

    for group, trace in COVERAGE_TRACE.items():
        assert group.startswith("COV-")
        assert trace["requirements"]
        assert trace["behavior_groups"]
        assert trace["checkpoints"]
        assert trace["scenarios"]
        assert trace["observation"]


@pytest.mark.selftest
def test_capture_false_groups_expose_all_points_without_sampling():
    groups = coverage_groups(capture=False)
    assert set(groups) == set(COVERAGE_DEFINITIONS)
    for name, group in groups.items():
        report = group.report()
        assert report["samples"] == 0
        reported_points = {point["name"] for point in report["points"]}
        expected_points = {
            point for point in _point_names_for_group(name)
        }
        assert reported_points == expected_points


def _point_names_for_group(group_name):
    # The report is authoritative for the instantiated declaration.  Derive the
    # expected names from the same declaration without reaching into Toffee's
    # private implementation.
    from suites.cache.l2.testbenches.l_credit2_decoupled.coverage import _POINTS

    return tuple(_POINTS[group_name])


@pytest.mark.selftest
def test_public_samples_do_not_imply_internal_events():
    sampler = CoverageSampler(capture=False)
    before = Snapshot(
        reset=False,
        link_state=2,
        flit_valid=True,
        ready=True,
        valid=False,
        grant=False,
        reclaim=True,
        raw_opcode=0,
    )

    grant = sampler.groups["COV-GRANT"]
    accept = sampler.groups["COV-ACCEPT"]
    zero = sampler.groups["COV-ZERO"]
    delivery = sampler.groups["COV-DELIVER"]
    original_grant = grant.report()
    original_accept = accept.report()
    original_zero = zero.report()
    original_delivery = delivery.report()

    # The rising edge can register a grant and make an output visible.  Only an
    # output that was valid before this edge can be delivered on it.
    after = replace(before, valid=True, grant=True, reclaim=False, raw_opcode=1)
    sampler.sample_edge(before, after)
    assert grant.report() != original_grant
    assert accept.report() == original_accept
    assert zero.report() == original_zero
    assert delivery.report() == original_delivery

    sampler.sample_edge(after, replace(after, valid=False))
    assert delivery.report() != original_delivery


@pytest.mark.selftest
def test_reset_sampling_requires_real_transition_snapshots():
    sampler = CoverageSampler(capture=False)
    quiet = Snapshot(
        reset=False,
        link_state=2,
        flit_valid=False,
        ready=False,
        valid=False,
        grant=False,
        reclaim=True,
        queue=QueueObservation(count=0, inflight=0, pool=4),
    )
    reset_group = sampler.groups["COV-RESET"]
    original = reset_group.report()

    sampler.sample_reset_assertion(quiet, replace(quiet, reset=True))
    assert reset_group.report() != original

    held = replace(quiet, reset=True)
    sampler.sample_edge(held, held)
    sampler.sample_reset_release(held, quiet)
    assert reset_group.report() != original

    with pytest.raises(ValueError):
        sampler.sample_reset_assertion(held, held)


@pytest.mark.selftest
def test_snapshot_requires_the_complete_physical_field_vector():
    assert len(OUTPUT_FIELDS) == 14
    with pytest.raises(ValueError):
        Snapshot(
            reset=False,
            link_state=2,
            flit_valid=False,
            ready=False,
            valid=True,
            grant=False,
            reclaim=True,
            fields=(0,) * 13,
        )
