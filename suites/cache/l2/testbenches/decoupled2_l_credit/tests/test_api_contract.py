"""Pure contract self-checks for the leaf transaction API.

These checks define the minimal predeclared request/expected pair used by later
API tests and validate local lifecycle boundaries.  They do not run a DUT
functional scenario and earn no DUT functional or coverage credit.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.decoupled2_l_credit.checker import CreditChecker
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import (
    REQUEST_FIELDS,
    CycleStimulus,
    Observation,
    PortSnapshot,
    Request,
    RequestLedger,
    WindowExpectation,
)


pytestmark = pytest.mark.selftest

MINIMAL_FIELDS = {
    "qos": 5,
    "tgtID": 0,
    "srcID": 0,
    "txnID": 0,
    "returnNID": 0,
    "stashNIDValid": 0,
    "returnTxnID": 0,
    "opcode": 0,
    "size": 0,
    "addr": (1 << 47) | 1,
    "ns": 0,
    "likelyshared": 0,
    "allowRetry": 0,
    "order": 0,
    "pCrdType": 0,
    "memAttr_allocate": 0,
    "memAttr_cacheable": 0,
    "memAttr_device": 0,
    "memAttr_ewa": 0,
    "snpAttr": 0,
    "lpIDWithPadding": 0,
    "snoopMe": 0,
    "expCompAck": 0,
    "tagOp": 0,
    "traceTag": 0,
    "mpam_perfMonGroup": 0,
    "mpam_partID": 0,
    "mpam_mpamNS": 0,
    "rsvdc": 9,
}
MINIMAL_REQUEST = Request.from_mapping(23, MINIMAL_FIELDS)

# Fixed characterization answer from the verification spec's inferred field
# table: qos [3:0], addr [119:72], rsvdc [161:158].  It is declared before
# execution and never read from a DUT result.
MINIMAL_EXPECTED_FLIT = (9 << 158) | (1 << 119) | (1 << 72) | 5


def _snapshot(**changes):
    values = {
        "reset": False,
        "state": 2,
        "valid": True,
        "ready": True,
        "lcrdv": False,
        "flitpend": True,
        "flitv": True,
        "flit": MINIMAL_EXPECTED_FLIT,
        "fields": MINIMAL_REQUEST.fields,
    }
    values.update(changes)
    return PortSnapshot(**values)


def test_minimal_expected_is_predeclared_and_full_width():
    assert MINIMAL_REQUEST.uid == 23
    assert tuple(name for name, _ in REQUEST_FIELDS) == tuple(MINIMAL_FIELDS)
    assert len(MINIMAL_REQUEST.fields) == 29
    assert (MINIMAL_EXPECTED_FLIT & 0xF) == 5
    assert ((MINIMAL_EXPECTED_FLIT >> 72) & ((1 << 48) - 1)) == (1 << 47) | 1
    assert ((MINIMAL_EXPECTED_FLIT >> 158) & 0xF) == 9

    expected = WindowExpectation(True, True, True, MINIMAL_EXPECTED_FLIT)
    assert expected.valid and expected.flit == MINIMAL_EXPECTED_FLIT
    with pytest.raises(ValueError, match="valid observation requires"):
        WindowExpectation(True, True, True)
    with pytest.raises(ValueError, match="162 unsigned bits"):
        replace(expected, flit=1 << 162)


def test_request_mapping_validates_complete_named_fields():
    with pytest.raises(ValueError, match="unknown fields"):
        Request.from_mapping(24, MINIMAL_FIELDS | {"unexpected": 0})
    with pytest.raises(ValueError, match="missing fields"):
        Request.from_mapping(25, {name: value for name, value in MINIMAL_FIELDS.items() if name != "qos"})
    with pytest.raises(ValueError, match="qos must fit 4 unsigned bits"):
        Request.from_mapping(26, MINIMAL_FIELDS | {"qos": 16})
    with pytest.raises(ValueError, match="nonnegative integer"):
        Request.from_mapping(-1, MINIMAL_FIELDS)


def test_cycle_stimulus_validates_legal_encodings():
    assert CycleStimulus(state=2, credit=True, request=MINIMAL_REQUEST).state == 2
    with pytest.raises(ValueError, match="two-bit encoding"):
        CycleStimulus(state=4)
    with pytest.raises(ValueError, match="credit must be boolean"):
        CycleStimulus(credit=1)
    with pytest.raises(TypeError, match="request must be a Request"):
        CycleStimulus(request=MINIMAL_REQUEST.fields)


def test_observation_separates_issue_acceptance_and_local_registration():
    waiting = Observation(
        "edge", 1, _snapshot(ready=False, flitv=False, flit=0, fields=MINIMAL_REQUEST.fields),
        _snapshot(ready=True, flitv=False, flit=0, fields=MINIMAL_REQUEST.fields),
        MINIMAL_REQUEST.uid,
    )
    assert waiting.offered and not waiting.accepted and not waiting.registered
    assert waiting.send == "none"

    sent = Observation(
        "edge", 2, _snapshot(),
        _snapshot(ready=False, flitv=True),
        MINIMAL_REQUEST.uid,
    )
    assert sent.offered and sent.accepted and sent.registered
    assert sent.send == "ordinary"

    empty = Observation(
        "edge", 3, _snapshot(state=3, valid=False, ready=True, fields=()),
        _snapshot(state=3, valid=False, ready=False, flitv=True, flit=0, fields=()),
        None,
    )
    assert not empty.offered and not empty.accepted and empty.registered
    assert empty.send == "empty"

    with pytest.raises(ValueError, match="phase must be"):
        Observation("response", 4, _snapshot(), _snapshot(), None)
    with pytest.raises(ValueError, match="edge must be"):
        Observation("edge", -1, _snapshot(), _snapshot(), None)


def test_request_ledger_tracks_local_completion_and_outstanding():
    partial = RequestLedger(
        offered=frozenset({1, 2}),
        accepted=frozenset({1}),
        completed=frozenset(),
        cancelled=frozenset(),
    )
    assert partial.outstanding == frozenset({1, 2})
    settled = RequestLedger(
        offered=frozenset({1, 2}),
        accepted=frozenset({1}),
        completed=frozenset({1}),
        cancelled=frozenset({2}),
    )
    assert settled.outstanding == frozenset()
    with pytest.raises(ValueError, match="completed UIDs must have been accepted"):
        RequestLedger(frozenset({1}), frozenset(), frozenset({1}), frozenset())
    with pytest.raises(ValueError, match="accepted UID cannot also be cancelled"):
        RequestLedger(frozenset({1}), frozenset({1}), frozenset(), frozenset({1}))


def test_checker_tracks_uid_history_without_reoffering():
    checker = CreditChecker()
    checker.validate_offer(MINIMAL_REQUEST, reset=False)
    checker.offered.add(MINIMAL_REQUEST.uid)
    with pytest.raises(ValueError, match="already offered"):
        checker.validate_offer(MINIMAL_REQUEST, reset=False)
    with pytest.raises(ValueError, match="outside reset"):
        CreditChecker().validate_offer(MINIMAL_REQUEST, reset=True)
