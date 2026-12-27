"""Local coverage adapter checks with no RTL execution or formal sampling."""

from dataclasses import replace
from unittest.mock import patch

import pytest

from suites.cache.llc.testbenches.rxreq import coverage as coverage_module
from suites.cache.llc.testbenches.rxreq.coverage import EdgeSnapshot, RxreqCoverage
from suites.cache.llc.testbenches.rxreq.transactions import ReadNotSharedDirtyWitness, Request


pytestmark = pytest.mark.selftest


def test_ordinary_observation_uses_each_ports_handshake():
    coverage = RxreqCoverage(bank=0, capture=False)
    idle = EdgeSnapshot(
        cycle=1, reset=False, req_valid=False, req_ready=False,
        task_valid=False, task_ready=False,
    )
    offered = replace(idle, req_valid=True, task_valid=True, task_ready=True)
    initial = coverage.handoff.report()
    coverage.observe_ordinary_edge(replace(offered, diagnostic=True))
    coverage.observe_ordinary_edge(replace(offered, reset=True))
    assert coverage.handoff.report() == initial

    assert not offered.request_fire and offered.task_fire
    with patch.object(
        coverage_module, "_sample_fields", wraps=coverage_module._sample_fields,
    ) as sample:
        coverage.observe_ordinary_edge(offered)
        sample.assert_called_once_with(
            coverage.handoff, {"valid_ready": 3, "drive_and_actual_fires": 0b1101},
        )
        mismatched = coverage.handoff.report()
        assert mismatched != initial

        sample.reset_mock()
        coverage.observe_ordinary_edge(replace(offered, cycle=2, req_ready=True))
        sample.assert_called_once_with(
            coverage.handoff, {"valid_ready": 3, "drive_and_actual_fires": 0b1111},
        )
        assert coverage.handoff.report() != mismatched


def test_address_rejects_manual_flags_and_unaccepted_witnesses():
    coverage = RxreqCoverage(bank=0, capture=False)
    edge = EdgeSnapshot(
        cycle=1, reset=False, req_valid=True, req_ready=True,
        task_valid=True, task_ready=True,
    )
    witness = ReadNotSharedDirtyWitness(uid=41)
    manual = Request(41, witness.payload, production_supported=True, txn_id_applicable=True)
    initial = coverage.address.report()
    coverage.record_address_checked(edge, request=manual)
    for excluded in (
        replace(edge, diagnostic=True), replace(edge, reset=True),
        replace(edge, task_ready=False), replace(edge, req_ready=False),
    ):
        coverage.record_address_checked(excluded, request=witness)
    assert coverage.address.report() == initial

    other = RxreqCoverage(bank=1, capture=False)
    other.record_address_checked(edge, request=witness)
    assert other.address.report()["samples"] == 0
    coverage.record_address_checked(edge, request=witness)
    assert coverage.address.report()["samples"] == 1


def test_identity_samples_require_a_routed_eligible_transaction():
    coverage = RxreqCoverage(bank=0, capture=False)
    edge = EdgeSnapshot(
        cycle=1, reset=False, req_valid=True, req_ready=True,
        task_valid=True, task_ready=True,
    )
    # The witness values exercise bin selection locally. The managed API must
    # establish actual acceptance and independent comparison before formal sampling.
    address = 0x80000000
    identity = {"tgtID": 2, "srcID": 0, "txnID": 0}
    initial = coverage.chi_identity.report()
    rejected = (
        (edge, address, True, False),
        (edge, address, False, True),
        (edge, address + 64, True, True),
        (replace(edge, diagnostic=True), address, True, True),
        (replace(edge, reset=True), address, True, True),
        (replace(edge, task_ready=False), address, True, True),
    )
    for snapshot, routed_address, supported, applicable in rejected:
        coverage.record_chi_identity_checked(
            snapshot, address=routed_address, identity=identity,
            production_supported=supported, txn_id_applicable=applicable,
        )
        assert coverage.chi_identity.report() == initial

    with patch.object(
        coverage_module, "_sample_fields", wraps=coverage_module._sample_fields,
    ) as sample:
        coverage.record_chi_identity_checked(
            edge, address=address, identity=identity,
            production_supported=True, txn_id_applicable=True,
        )
        sample.assert_called_once_with(
            coverage.chi_identity, {"tgtID_msb": 0, "srcID_msb": 0, "txnID_msb": 0},
        )
        witness_report = coverage.chi_identity.report()
        assert witness_report != initial

        sample.reset_mock()
        coverage.record_chi_identity_checked(
            replace(edge, cycle=2), address=address,
            identity={"tgtID": 0x405, "srcID": 0x627, "txnID": 0x833},
            production_supported=True, txn_id_applicable=True,
        )
        assert [invocation.args for invocation in sample.call_args_list] == [
            (coverage.chi_identity, {"tgtID_msb": 1, "srcID_msb": 1, "txnID_msb": 1}),
            (coverage.chi_identity, {"distinct_identity_fields": 1}),
        ]
        assert coverage.chi_identity.report() != witness_report


@pytest.mark.parametrize("excluded", ["unchecked", "wrong-transition", "cross-bank", "cross-reset"])
def test_wrap_requires_two_checked_same_bank_events_in_one_reset_window(excluded):
    adapter = RxreqCoverage(bank=0, capture=False)
    older = EdgeSnapshot(
        cycle=512, reset=False, req_valid=True, req_ready=True,
        task_valid=True, task_ready=True,
    )
    newer = replace(older, cycle=513)
    address = 0x80000000
    if excluded == "unchecked":
        adapter.observe_ordinary_edge(older)
    else:
        earlier_address = address + 64 if excluded == "cross-bank" else address
        earlier_id = 1023 if excluded == "cross-bank" else 511
        adapter.record_local_id_checked(
            older, uid=511, ordinal=512, address=earlier_address, req_id_before=earlier_id,
            low_after=int(excluded == "wrong-transition"),
        )
    if excluded == "cross-reset":
        adapter.observe_reset_asserted()
    adapter.record_local_id_checked(
        newer, uid=512, ordinal=513, address=address, req_id_before=0, low_after=1,
    )
    assert adapter.wrap_counts() == {"adjacent": 0, "with_no_fire_gap": 0}
