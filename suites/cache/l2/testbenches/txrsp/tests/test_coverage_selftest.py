"""Local checks of TXRSP coverage sampling gates."""

from dataclasses import replace
from pathlib import Path
from runpy import run_path

import pytest


coverage = run_path(str(Path(__file__).resolve().parents[1] / "coverage.py"))
Snapshot = coverage["Snapshot"]
Delivery = coverage["Delivery"]
TxrspCoverage = coverage["TxrspCoverage"]
OUTPUT_FIELDS = coverage["OUTPUT_FIELDS"]

pytestmark = pytest.mark.selftest


def _edge(**changes):
    return replace(
        Snapshot(
            cycle=1, epoch=0, phase="pre", occupancy=0,
            pipe_uid=None, mshr_uid=None, pipe_valid=False, mshr_valid=False,
            mshr_ready=True, out_valid=False, out_ready=True,
        ),
        **changes,
    )


def test_coverage_requires_real_phase_and_valid():
    sampler = TxrspCoverage(capture=False)
    group = sampler.groups["G-TXRSP-MSHR"]
    initial = group.report()
    sampler.sample_edge(_edge(mshr_uid="queued-intent"))
    sampler.sample_edge(_edge(phase="post", mshr_valid=True, mshr_uid="waiter"))
    sampler.sample_edge(_edge(reset=True, mshr_valid=True, mshr_uid="waiter"))
    assert group.report() == initial

    sampler.sample_edge(_edge(mshr_valid=True, mshr_uid="waiter", mshr_ready=False))
    waiting = group.report()
    assert waiting != initial
    sampler.sample_edge(_edge(mshr_valid=True, mshr_uid="waiter"))
    assert group.report() != waiting


def test_checked_payload_requires_matched_valid_consumption():
    sampler = TxrspCoverage(capture=False)
    group = sampler.groups["G-TXRSP-PAYLOAD"]
    offer = _edge(pipe_valid=True, pipe_uid="pipe-uid")
    edge = _edge(cycle=2, occupancy=1, out_valid=True,
                 out_payload=tuple((field, 0) for field in OUTPUT_FIELDS))
    compared = frozenset({"CP-TXRSP-PIPE-FIELDS"})
    delivery = Delivery(edge, offer, "pipe-uid", compared, OUTPUT_FIELDS)
    initial = group.report()
    sampler.sample_consumption(replace(delivery, fields=OUTPUT_FIELDS - {"txnID"}))
    sampler.sample_consumption(replace(delivery, edge=replace(edge, out_ready=False)))
    sampler.sample_consumption(replace(delivery, edge=replace(edge, epoch=1)))
    sampler.sample_consumption(replace(delivery, uid="unexpected"))
    assert group.report() == initial

    sampler.sample_consumption(delivery)
    assert group.report() != initial


def test_full_capacity_reuse_requires_pipe_at_next_edge():
    sampler = TxrspCoverage(capture=False)
    group = sampler.groups["G-TXRSP-STORAGE"]
    full_pop = _edge(cycle=4, occupancy=16, out_valid=True)
    offer = _edge(cycle=5, occupancy=15, pipe_valid=True, pipe_uid="new-tail",
                  out_valid=True, out_ready=False)
    edge = _edge(cycle=21, occupancy=1, out_valid=True,
                 out_payload=tuple((field, 0) for field in sorted(OUTPUT_FIELDS)))
    delivery = Delivery(edge, offer, "new-tail", frozenset({"CP-TXRSP-FULL"}), OUTPUT_FIELDS)
    mshr_offer = replace(offer, pipe_valid=False, pipe_uid=None,
                         mshr_valid=True, mshr_uid=delivery.uid)
    mshr_delivery = replace(delivery, offer=mshr_offer)
    assert delivery.matched and delivery.source == "pipe"
    assert mshr_delivery.matched and mshr_delivery.source == "mshr"

    initial = group.report()
    sampler.sample_consumption(mshr_delivery, full_pop=full_pop)
    assert group.report() == initial

    sampler.sample_consumption(replace(delivery, fields=OUTPUT_FIELDS - {"resp"}), full_pop=full_pop)
    sampler.sample_consumption(delivery, full_pop=replace(full_pop, phase="post"))
    sampler.sample_consumption(delivery, full_pop=replace(full_pop, cycle=offer.cycle - 4))
    assert group.report() == initial

    sampler.sample_consumption(delivery, full_pop=full_pop)
    assert group.report() != initial


def test_dual_offer_changes_only_local_diagnostic():
    sampler = TxrspCoverage(capture=False)
    group = sampler.groups["G-TXRSP-SELECT"]
    diagnostic = sampler.diagnostics["G-TXRSP-SELECT"]
    before_group, before_diagnostic = group.report(), diagnostic.report()
    sampler.sample_edge(_edge(pipe_valid=True, mshr_valid=True,
                              pipe_uid="pipe", mshr_uid="mshr", mshr_ready=False))
    assert group.report() == before_group
    assert diagnostic.report() != before_diagnostic


def test_recovery_cross_requires_next_edge_acceptance():
    sampler = TxrspCoverage(capture=False)
    group = sampler.groups["G-TXRSP-FLOW"]
    wait = _edge(occupancy=14, mshr_valid=True, mshr_uid="waiter",
                 mshr_ready=False, out_valid=True, out_ready=False, block_mshr=True)
    release = replace(wait, cycle=2, out_ready=True)
    post = replace(release, phase="post", occupancy=13, mshr_ready=True, block_mshr=False)
    next_edge = replace(post, phase="pre", cycle=3)
    handshake = frozenset({"CP-TXRSP-MSHR-HANDSHAKE"})
    both_checks = handshake | {"CP-TXRSP-THRESHOLDS"}
    mshr_group = sampler.groups["G-TXRSP-MSHR"]
    initial_flow = group.report()
    initial_mshr = mshr_group.report()
    sampler.sample_wait_recovery(wait, release, post, replace(next_edge, cycle=2),
                                 compared=both_checks)
    sampler.sample_wait_recovery(wait, release, post, replace(next_edge, mshr_valid=False),
                                 compared=both_checks)
    sampler.sample_wait_recovery(wait, release, post, replace(next_edge, mshr_uid="other"),
                                 compared=both_checks)
    assert group.report() == initial_flow
    assert mshr_group.report() == initial_mshr

    sampler.sample_wait_recovery(wait, release, post, next_edge, compared=handshake)
    assert mshr_group.report() != initial_mshr
    assert group.report() == initial_flow

    sampler.sample_wait_recovery(wait, release, post, next_edge, compared=both_checks)
    assert group.report() != initial_flow


def test_scenario_routes_resolve_to_defined_coverage_points():
    scenarios = coverage["SCENARIO_COVERAGE"]
    formal = coverage["COVERAGE_GROUPS"]
    diagnostics = coverage["DIAGNOSTIC_GROUPS"]
    routes = {
        f"{prefix}{group.name.removeprefix('G-TXRSP-')}.{point.name}"
        for prefix, groups in (("", formal), ("diagnostic.", diagnostics))
        for group in groups for point in group.points
    }
    covered = set()
    assert len(formal) == 8
    assert len(scenarios) == 33
    assert len({checkpoint for checkpoint, _, _ in scenarios.values()}) == 25
    assert sum(status == "out-of-domain" for _, status, _ in scenarios.values()) == 1
    for _, status, reference in scenarios.values():
        if status == "active":
            covered.update(reference.split(", "))
        else:
            assert status in ("deferred", "out-of-domain")
            assert reference
    assert covered == routes
