"""Check the RXREQ identity oracle against synthetic, fixed edge observations."""

from dataclasses import replace
from unittest.mock import patch

import pytest

from suites.cache.llc.testbenches.rxreq.checker import IsolatedLedger
from suites.cache.llc.testbenches.rxreq.transactions import (
    IsolatedOffer, LeafDrive, LeafEdge, PortSnapshot, ReadNotSharedDirtyWitness, Request, RequestPayload,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Fixed samples from docs/spec/verification/rxreq.md, based on the leaf identity
# contract in inputs/docs/rxreq-chi-identity.md:7–14. The qualification and
# handshakes below are synthetic. They provide no product-domain evidence.
FIRST = RequestPayload(
    tgtID=0x405, srcID=0x627, txnID=0x833, opcode=0x35, size=2, addr=0x110,
    allowRetry=1, order=2, pCrdType=9, memAttr_allocate=1,
    memAttr_cacheable=0, memAttr_device=1, memAttr_ewa=0, snpAttr=0, expCompAck=1,
)
SECOND = replace(FIRST, tgtID=0x18A, srcID=0x294, txnID=0x033)
FIRST_IDENTITY = {"tgtID": 0x405, "srcID": 0x627, "txnID": 0x833}
SECOND_IDENTITY = {"tgtID": 0x18A, "srcID": 0x294, "txnID": 0x033}
FIRST_DRIVE = LeafDrive(Request(41, FIRST, production_supported=True, txn_id_applicable=True),
                        ready=True, reset=False)
SECOND_DRIVE = LeafDrive(Request(42, SECOND, production_supported=True, txn_id_applicable=True),
                         ready=True, reset=False)


# Fixed ancillary snapshot for the synthetic bank 0, address 0x110 controls.
SYNTHETIC_TASK_FIELDS = {
    "chiOpcode": 0x35, "size": 2, "tag": 0, "set": 1, "bank": 0, "off": 16,
    "allowRetry": 1, "order": 2, "pCrdType": 9, "memAttr_allocate": 1,
    "memAttr_cacheable": 0, "memAttr_device": 1, "memAttr_ewa": 0,
    "snpAttr": 0, "expCompAck": 1,
}

# First two source inputs from ordinary-chi-stream-20261211/stream.json,
# with TgtID 2 from the locked XSTop route. These snapshots are synthetic.
STREAM_FIRST = RequestPayload(
    tgtID=2, srcID=0, txnID=0, opcode=0x26, size=6, addr=0x80000000,
    allowRetry=1, order=0, pCrdType=0, memAttr_allocate=1,
    memAttr_cacheable=1, memAttr_device=0, memAttr_ewa=1, snpAttr=1, expCompAck=1,
)
STREAM_SECOND = replace(STREAM_FIRST, addr=0x80000100, txnID=1)
STREAM_FIRST_IDENTITY = {"tgtID": 2, "srcID": 0, "txnID": 0}
STREAM_SECOND_IDENTITY = {"tgtID": 2, "srcID": 0, "txnID": 1}
STREAM_FIRST_TASK_FIELDS = {
    "chiOpcode": 0x26, "size": 6, "tag": 0x400, "set": 0, "bank": 0, "off": 0,
    "allowRetry": 1, "order": 0, "pCrdType": 0, "memAttr_allocate": 1,
    "memAttr_cacheable": 1, "memAttr_device": 0, "memAttr_ewa": 1,
    "snpAttr": 1, "expCompAck": 1,
}
STREAM_SECOND_TASK_FIELDS = {**STREAM_FIRST_TASK_FIELDS, "set": 1}


def _snapshot(drive, identity, *, low_id, task_fields=SYNTHETIC_TASK_FIELDS):
    # Keep the observation independent of model output.
    return PortSnapshot(
        clock=0, reset=drive.reset, req_valid=True, req_ready=drive.ready,
        task_valid=True, task_ready=drive.ready, request=drive.payload,
        task={**task_fields, **identity, "reqID": low_id},
    )


def _check_edge(
    checker, drive, identity, *, cycle, before, after, expected,
    task_fields=SYNTHETIC_TASK_FIELDS,
):
    checker.validate_drive(drive)
    pre = _snapshot(drive, identity, low_id=before, task_fields=task_fields)
    post = replace(pre, clock=1, task={**pre.task, "reqID": after})
    return checker.check_edge(cycle, pre, post, drive, expected_identity=expected)


def _identity_checks(comparisons):
    return [
        call.args for call in comparisons.call_args_list
        if call.args[0].startswith("accepted CHI identity")
    ]


def test_fixed_identities_follow_the_accepted_uid(rxreq_reference_model, rxreq_model_checker):
    first_answer = rxreq_reference_model(FIRST)
    assert first_answer == FIRST_IDENTITY
    first_answer["txnID"] = 0
    assert rxreq_reference_model(FIRST) == FIRST_IDENTITY
    assert rxreq_reference_model(SECOND) == SECOND_IDENTITY

    with patch.object(rxreq_model_checker, "_check", wraps=rxreq_model_checker._check) as comparisons:
        for cycle, (drive, identity) in enumerate(
            [(FIRST_DRIVE, FIRST_IDENTITY), (SECOND_DRIVE, SECOND_IDENTITY)], start=1,
        ):
            expected = rxreq_model_checker.prepare_chi_identity(drive)
            assert expected == identity
            handoff = _check_edge(
                rxreq_model_checker, drive, identity, cycle=cycle,
                before=cycle - 1, after=cycle, expected=expected,
            )
            assert (handoff.uid, handoff.cycle) == (drive.request.uid, cycle)
            assert {field: handoff.task[field] for field in identity} == identity

    assert _identity_checks(comparisons) == [
        ("accepted CHI identity for UID 41", FIRST_IDENTITY, FIRST_IDENTITY),
        ("accepted CHI identity for UID 42", SECOND_IDENTITY, SECOND_IDENTITY),
    ]
    rxreq_model_checker.finish()


@pytest.mark.parametrize("wrong_expected", [
    pytest.param({"tgtID": 0x627, "srcID": 0x405, "txnID": 0x833}, id="swapped-node-ids"),
    pytest.param({"tgtID": 0x005, "srcID": 0x627, "txnID": 0x833}, id="truncated-tgt-id"),
    pytest.param({"tgtID": 0x405, "srcID": 0x227, "txnID": 0x833}, id="truncated-src-id"),
    pytest.param({"tgtID": 0x405, "srcID": 0x627, "txnID": 0x033}, id="truncated-txn-id"),
])
def test_wrong_identity_rule_is_rejected(rxreq_model_checker, wrong_expected):
    assert rxreq_model_checker.prepare_chi_identity(FIRST_DRIVE) == FIRST_IDENTITY
    chi_coverage = rxreq_model_checker.coverage.chi_identity
    initial = chi_coverage.report()
    with pytest.raises(AssertionError, match="accepted CHI identity for UID 41"):
        _check_edge(
            rxreq_model_checker, FIRST_DRIVE, FIRST_IDENTITY,
            cycle=1, before=0, after=1, expected=wrong_expected,
        )
    assert chi_coverage.report() == initial
    handoff = _check_edge(
        rxreq_model_checker, FIRST_DRIVE, FIRST_IDENTITY,
        cycle=1, before=0, after=1, expected=FIRST_IDENTITY,
    )
    assert handoff.uid == 41
    rxreq_model_checker.finish()


def test_identity_from_previous_uid_is_rejected(rxreq_model_checker):
    prior = rxreq_model_checker.prepare_chi_identity(FIRST_DRIVE)
    assert prior == FIRST_IDENTITY
    handoff = _check_edge(
        rxreq_model_checker, FIRST_DRIVE, FIRST_IDENTITY, cycle=1, before=0, after=1, expected=prior,
    )
    assert handoff.uid == 41
    chi_coverage = rxreq_model_checker.coverage.chi_identity
    after_first = chi_coverage.report()
    assert rxreq_model_checker.prepare_chi_identity(SECOND_DRIVE) == SECOND_IDENTITY
    with pytest.raises(AssertionError, match="accepted CHI identity for UID 42"):
        _check_edge(
            rxreq_model_checker, SECOND_DRIVE, SECOND_IDENTITY, cycle=2, before=1, after=2, expected=prior,
        )
    assert chi_coverage.report() == after_first
    handoff = _check_edge(
        rxreq_model_checker, SECOND_DRIVE, SECOND_IDENTITY,
        cycle=2, before=1, after=2, expected=SECOND_IDENTITY,
    )
    assert handoff.uid == 42
    rxreq_model_checker.finish()


def test_stream_second_txn_id_cannot_come_from_previous_request(rxreq_reference_model, rxreq_model_checker):
    first = LeafDrive(Request(51, STREAM_FIRST, production_supported=True, txn_id_applicable=True),
                      ready=True, reset=False)
    second = LeafDrive(Request(52, STREAM_SECOND, production_supported=True, txn_id_applicable=True),
                       ready=True, reset=False)
    assert rxreq_reference_model(STREAM_FIRST) == STREAM_FIRST_IDENTITY
    assert rxreq_reference_model(STREAM_SECOND) == STREAM_SECOND_IDENTITY

    expected_first = rxreq_model_checker.prepare_chi_identity(first)
    assert expected_first == STREAM_FIRST_IDENTITY
    first_handoff = _check_edge(
        rxreq_model_checker, first, STREAM_FIRST_IDENTITY, cycle=1, before=0, after=1,
        expected=expected_first, task_fields=STREAM_FIRST_TASK_FIELDS,
    )
    assert (first_handoff.uid, first_handoff.cycle) == (51, 1)
    assert first_handoff.task["txnID"] == 0

    expected_second = rxreq_model_checker.prepare_chi_identity(second)
    assert expected_second == STREAM_SECOND_IDENTITY
    stale_expected = {**expected_second, "txnID": first.payload.txnID}
    coverage = rxreq_model_checker.coverage
    after_first = coverage.chi_identity.report()
    with patch.object(
        coverage, "record_handoff_checked", wraps=coverage.record_handoff_checked,
    ) as handoff_credit:
        with pytest.raises(AssertionError, match="accepted CHI identity for UID 52"):
            _check_edge(
                rxreq_model_checker, second, STREAM_SECOND_IDENTITY, cycle=2, before=1, after=2,
                expected=stale_expected, task_fields=STREAM_SECOND_TASK_FIELDS,
            )
    handoff_credit.assert_not_called()
    assert coverage.chi_identity.report() == after_first

    second_handoff = _check_edge(
        rxreq_model_checker, second, STREAM_SECOND_IDENTITY, cycle=2, before=1, after=2,
        expected=expected_second, task_fields=STREAM_SECOND_TASK_FIELDS,
    )
    assert (second_handoff.uid, second_handoff.cycle) == (52, 2)
    rxreq_model_checker.finish()


@pytest.mark.parametrize("production_supported", [
    pytest.param(False, id="no-producer-support"),
    pytest.param(True, id="txn-id-inapplicable"),
])
def test_acceptance_without_qualification_skips_identity(rxreq_model_checker, production_supported):
    request = replace(
        FIRST_DRIVE.request, production_supported=production_supported, txn_id_applicable=False,
    )
    drive = replace(FIRST_DRIVE, request=request)
    expected = rxreq_model_checker.prepare_chi_identity(drive)
    assert expected is None
    chi_coverage = rxreq_model_checker.coverage.chi_identity
    initial = chi_coverage.report()
    with patch.object(rxreq_model_checker, "_check", wraps=rxreq_model_checker._check) as comparisons:
        handoff = _check_edge(
            rxreq_model_checker, drive, FIRST_IDENTITY, cycle=1, before=0, after=1, expected=expected,
        )
    assert handoff.uid == 41
    assert _identity_checks(comparisons) == []
    assert chi_coverage.report() == initial
    rxreq_model_checker.finish()


def test_qualified_offer_waits_for_actual_acceptance(rxreq_model_checker):
    stalled = replace(FIRST_DRIVE, ready=False)
    expected = rxreq_model_checker.prepare_chi_identity(stalled)
    assert expected == FIRST_IDENTITY
    chi_coverage = rxreq_model_checker.coverage.chi_identity
    initial = chi_coverage.report()
    with patch.object(rxreq_model_checker, "_check", wraps=rxreq_model_checker._check) as comparisons:
        assert _check_edge(
            rxreq_model_checker, stalled, FIRST_IDENTITY,
            cycle=1, before=0, after=0, expected=expected,
        ) is None
        assert _identity_checks(comparisons) == []
        assert chi_coverage.report() == initial
        with pytest.raises(AssertionError, match="UID 41 was never accepted"):
            rxreq_model_checker.finish()

        handoff = _check_edge(
            rxreq_model_checker, FIRST_DRIVE, FIRST_IDENTITY,
            cycle=2, before=0, after=1, expected=rxreq_model_checker.prepare_chi_identity(FIRST_DRIVE),
        )
    assert (handoff.uid, handoff.cycle) == (41, 2)
    assert _identity_checks(comparisons) == [
        ("accepted CHI identity for UID 41", FIRST_IDENTITY, FIRST_IDENTITY),
    ]
    assert chi_coverage.report() != initial
    rxreq_model_checker.finish()


@pytest.mark.parametrize('witnessed,address,tag,offset', [
    pytest.param(True, 0x80000000, 0x400, 0, id="witness"),
    pytest.param(False, 0x80000000, 0x400, 0, id="same-bits"),
    pytest.param(False, 0x80000020, 0x400, 32, id="unqualified-bit5"),
    pytest.param(False, 0x800080000000, 0x4000400, 0, id="unqualified-bit47"),
])
def test_address_credit_requires_checked_source(rxreq_model_checker, witnessed, address, tag, offset):
    """Keep structural checks on every edge. All reports here are local."""
    request = ReadNotSharedDirtyWitness(uid=41) if witnessed else Request(
        41, replace(STREAM_FIRST, addr=address),
    )
    assert request.payload == replace(STREAM_FIRST, addr=address)
    drive = LeafDrive(request, ready=True, reset=False)
    fields = {**STREAM_FIRST_TASK_FIELDS, "tag": tag, "off": offset}
    expected = rxreq_model_checker.prepare_chi_identity(drive)
    coverage = rxreq_model_checker.coverage
    groups = (coverage.address, coverage.local_id, coverage.chi_identity, coverage.payload)
    baseline = [group.report() for group in groups]

    # Flip only the observed set bit. Both traffic classes must reject it
    # before ID retirement, address sampling or UID completion.
    with pytest.raises(AssertionError, match="candidate task fields"):
        _check_edge(
            rxreq_model_checker, drive, STREAM_FIRST_IDENTITY, cycle=1, before=0, after=1,
            expected=expected, task_fields={**fields, "set": 1},
        )
    assert rxreq_model_checker.delivered_uids == rxreq_model_checker.identity_checked_uids == ()
    assert [group.report() for group in groups] == baseline

    handoff = _check_edge(
        rxreq_model_checker, drive, STREAM_FIRST_IDENTITY, cycle=1, before=0, after=1,
        expected=expected, task_fields=fields,
    )
    assert (handoff.uid, handoff.cycle, handoff.task["reqID"]) == (41, 1, 0)
    assert rxreq_model_checker.delivered_uids == (41,)
    assert rxreq_model_checker.identity_checked_uids == ((41,) if witnessed else ())
    rxreq_model_checker.finish()
    ordinals = next(p for p in coverage.local_id.report()["points"] if p["name"] == "accepted_ordinal")
    assert ordinals["counts"]["first"] == 1
    report = coverage.address.report()
    if witnessed:
        assert report["samples"] == 1
        assert {p["name"]: p["counts"] for p in report["points"]} == {
            **{f"addr_bit_{bit}": {"clear": 1, "set": 0} for bit in (5, 8, 20, 21, 47)},
            "same_request_bank": {"compared": 1},
        }
    else:
        assert report == baseline[0]
        assert coverage.chi_identity.report() == baseline[2]
        assert coverage.payload.report() == baseline[3]


def test_miswired_payload_observations_are_rejected(rxreq_model_checker):
    """Only the synthetic observed task changes. No capture or DUT credit."""
    isolated = LeafDrive(None, ready=True, reset=False, diagnostic=True, diagnostic_payload=FIRST)
    correct = _snapshot(isolated, FIRST_IDENTITY, low_id=0)
    rxreq_model_checker.check_stable(0, correct, isolated)
    coverage = rxreq_model_checker.coverage
    groups = (coverage.address, coverage.payload, coverage.chi_identity, coverage.bitpattern)
    baseline = [group.report() for group in groups]

    # FIRST carries size=2, off=16, order=2 and PCrdType=9. Keep each
    # erroneous observation within the affected output's declared width.
    faults = [
        {"chiOpcode": 0x15}, {"size": FIRST.addr & 7}, {"off": FIRST.size},
        {"order": 0}, {"pCrdType": 1},
        {"memAttr_allocate": 0, "memAttr_cacheable": 1},
        {"memAttr_device": 0, "memAttr_ewa": 1},
        {"snpAttr": 1, "expCompAck": 0}, {"allowRetry": 0},
    ]
    for fault in faults:
        wrong = {**SYNTHETIC_TASK_FIELDS, **fault}
        assert wrong != SYNTHETIC_TASK_FIELDS
        with pytest.raises(AssertionError, match="candidate task fields"):
            rxreq_model_checker.check_stable(
                0, _snapshot(isolated, FIRST_IDENTITY, low_id=0, task_fields=wrong), isolated,
            )
        with pytest.raises(AssertionError, match="candidate task fields"):
            _check_edge(
                rxreq_model_checker, FIRST_DRIVE, FIRST_IDENTITY, cycle=1, before=0, after=1,
                expected=FIRST_IDENTITY, task_fields=wrong,
            )
        assert [group.report() for group in groups] == baseline
        assert rxreq_model_checker.delivered_uids == rxreq_model_checker.identity_checked_uids == ()

    handoff = _check_edge(
        rxreq_model_checker, FIRST_DRIVE, FIRST_IDENTITY, cycle=1, before=0, after=1,
        expected=FIRST_IDENTITY,
    )
    assert handoff.uid == 41
    assert rxreq_model_checker.delivered_uids == rxreq_model_checker.identity_checked_uids == (41,)
    rxreq_model_checker.finish()


def test_isolated_and_reset_high_observations_skip_identity(rxreq_model_checker):
    isolated = LeafDrive(None, ready=True, reset=False, diagnostic=True, diagnostic_payload=FIRST)
    reset_high = replace(isolated, reset=True)
    chi_coverage = rxreq_model_checker.coverage.chi_identity
    initial = chi_coverage.report()
    with patch.object(rxreq_model_checker, "_check", wraps=rxreq_model_checker._check) as comparisons:
        assert rxreq_model_checker.prepare_chi_identity(isolated) is None
        rxreq_model_checker.check_stable(0, _snapshot(isolated, FIRST_IDENTITY, low_id=0), isolated)
        expected = rxreq_model_checker.prepare_chi_identity(reset_high)
        assert expected is None
        assert _check_edge(
            rxreq_model_checker, reset_high, FIRST_IDENTITY,
            cycle=1, before=0, after=0, expected=expected,
        ) is None
    assert _identity_checks(comparisons) == []
    assert chi_coverage.report() == initial
    rxreq_model_checker.finish()


def test_isolated_edge_faults_do_not_retire(rxreq_model_checker):
    """Perturb observed fields only, with a fixed bank change after the first accept."""
    offers = (IsolatedOffer(FIRST), IsolatedOffer(replace(FIRST, addr=0x150)))
    ledger = IsolatedLedger(rxreq_model_checker, offers, first_cycle=1, reset_window=1)
    drive = LeafDrive(None, True, False, diagnostic=True, diagnostic_payload=FIRST)
    pre = _snapshot(drive, FIRST_IDENTITY, low_id=0)
    post = replace(pre, clock=1, task={**pre.task, "reqID": 1})
    edge = LeafEdge(1, 1, pre, post)
    for fault in ({"off": 32}, {"bank": 1, "set": 0}, {"tag": 1, "set": 0},
                  {"size": 0}, {"off": 2}, {"chiOpcode": 0x15},
                  {"memAttr_allocate": 0, "memAttr_cacheable": 1},
                  {"srcID": FIRST.tgtID, "tgtID": FIRST.srcID}, {"txnID": 0x33}):
        wrong = replace(pre, task={**pre.task, **fault})
        with pytest.raises(AssertionError, match="candidate task fields"):
            ledger.observe(replace(edge, pre=wrong), drive)
    with pytest.raises(AssertionError, match="isolated post low ID"):
        ledger.observe(replace(edge, post=replace(post, task=pre.task)), drive)
    with pytest.raises(AssertionError, match="candidate task valid"):
        ledger.observe(replace(edge, pre=replace(pre, task_valid=False)), drive)
    assert ledger.accepted == []
    ledger.observe(edge, drive)
    with pytest.raises(AssertionError, match="isolated accepted count"):
        ledger.finish()

    # An erroneous bank-local counter restarts at zero instead of one.
    second = replace(drive, diagnostic_payload=offers[1].payload)
    start = replace(pre, request=second.payload, task={**pre.task, "bank": 1, "reqID": 513})
    end = replace(start, clock=1, task={**start.task, "reqID": 514})
    changed = LeafEdge(2, 1, start, end)
    for wrong_id, label in ((512, "isolated pre low ID"), (1, "candidate task fields")):
        with pytest.raises(AssertionError, match=label):
            ledger.observe(replace(changed, pre=replace(start, task={**start.task, "reqID": wrong_id})), second)
    assert ledger.accepted == [edge]
    ledger.observe(changed, second)
    with pytest.raises(AssertionError, match="extra isolated offer"):
        ledger.observe(replace(changed, cycle=3), second)
    ledger.finish()
    assert ledger.accepted == [edge, changed]
    assert rxreq_model_checker.delivered_uids == rxreq_model_checker.identity_checked_uids == ()
