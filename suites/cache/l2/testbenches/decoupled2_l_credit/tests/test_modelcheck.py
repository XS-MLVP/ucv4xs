"""Check the plan and receipt ledger with the fixed stage-10 software samples."""

from dataclasses import FrozenInstanceError, replace

import pytest

from suites.cache.l2.testbenches.decoupled2_l_credit.model import PlannedWindow, ReferencePlan, WindowEvents
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import CycleStimulus, Request, WindowExpectation


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Producer input history. A and B deliberately share txnID=0.
REQUEST_A = Request(
    uid=23,
    fields=(5, 0, 0, 0, 0, 0, 0, 0, 0, (1 << 47) | 1) + (0,) * 18 + (9,),
)
REQUEST_B = Request(uid=24, fields=(6,) + REQUEST_A.fields[1:])
RESET_EDGE = CycleStimulus()
FIRST_OFFER = CycleStimulus(state=2, credit=True, request=REQUEST_A)
REPEATED_OFFER = CycleStimulus(state=2, credit=True, request=REQUEST_A)
SECOND_REQUEST = CycleStimulus(state=2, request=REQUEST_B)
QUIET_EDGE = CycleStimulus(state=2)

# Caller characterization from the stage-10 verification spec, public-292ba8ef6
# DefaultConfig TXREQ leaf. The model never derives the control or flit values.
RESET = WindowExpectation(ready=False, pending=False, valid=False)
WAIT = WindowExpectation(ready=False, pending=True, valid=False)
SEND_A = WindowExpectation(True, True, True, (9 << 158) | (1 << 119) | (1 << 72) | 5)
SEND_B = WindowExpectation(True, True, True, (9 << 158) | (1 << 119) | (1 << 72) | 6)

PLANNED_WINDOWS = (
    PlannedWindow("assert", 0, RESET),
    PlannedWindow("edge", 1, RESET, RESET_EDGE),
    PlannedWindow("release", 1, RESET),
    PlannedWindow("edge", 2, WAIT, FIRST_OFFER, offer="hold"),
    PlannedWindow("edge", 3, SEND_A, REPEATED_OFFER, offer="accept"),
    PlannedWindow("edge", 4, SEND_B, SECOND_REQUEST, offer="accept"),
    PlannedWindow("edge", 5, WAIT, QUIET_EDGE),
)
CANCELLATION_WINDOWS = PLANNED_WINDOWS[:4] + (
    PlannedWindow("assert", 2, RESET, cancel_uid=23),
    PlannedWindow("edge", 3, RESET, CycleStimulus(credit=True)),
    PlannedWindow("release", 3, RESET),
)

# Fixed software receipts from the documented window table and local reset
# obligation. These rows are authored directly, without model or monitor data.
REPORTED_WINDOWS = (
    WindowEvents("assert", 0),
    WindowEvents("edge", 1, credit_pulse=False),
    WindowEvents("release", 1),
    WindowEvents("edge", 2, credit_pulse=True, offered_uid=23),
    WindowEvents("edge", 3, credit_pulse=True, offered_uid=23, accepted_uid=23, completed_uid=23),
    WindowEvents("edge", 4, credit_pulse=False, offered_uid=24, accepted_uid=24, completed_uid=24),
    WindowEvents("edge", 5, credit_pulse=False),
)
CANCELLATION_RECEIPTS = (
    WindowEvents("assert", 0),
    WindowEvents("edge", 1, credit_pulse=False),
    WindowEvents("release", 1),
    WindowEvents("edge", 2, credit_pulse=True, offered_uid=23),
    WindowEvents("assert", 2, cancelled_uid=23),
    WindowEvents("edge", 3, credit_pulse=True),
    WindowEvents("release", 3),
)


def test_reference_plan_freezes_inputs_and_reconciles(decoupled2_l_credit_reference_plan):
    caller_windows = list(PLANNED_WINDOWS)
    plan = decoupled2_l_credit_reference_plan(caller_windows)
    assert type(plan) is ReferencePlan
    caller_windows.clear()

    assert plan.windows == PLANNED_WINDOWS
    assert plan.expected_events == REPORTED_WINDOWS
    with pytest.raises(FrozenInstanceError):
        plan.windows = ()
    with pytest.raises(FrozenInstanceError):
        plan.windows[3].stimulus.credit = False

    separate_plan = decoupled2_l_credit_reference_plan(CANCELLATION_WINDOWS)
    assert separate_plan is not plan
    assert separate_plan.expected_events == CANCELLATION_RECEIPTS
    separate_plan.reconcile(iter(CANCELLATION_RECEIPTS))
    plan.reconcile(iter(REPORTED_WINDOWS))


@pytest.mark.parametrize(
    ("index", "change", "error"),
    [
        pytest.param(4, {"edge": 2}, r"^window 5: .*got WindowEvents\(phase='edge', edge=2,", id="wrong-edge"),
        pytest.param(4, {"credit_pulse": False}, r"^window 5: .*got .*credit_pulse=False", id="lost-credit"),
        pytest.param(5, {"completed_uid": 23}, r"^window 6: .*got .*completed_uid=23", id="wrong-uid"),
        pytest.param(5, {"completed_uid": None}, r"^window 6: .*got .*completed_uid=None", id="missing-completion"),
    ],
)
def test_reconcile_rejects_wrong_receipt(decoupled2_l_credit_reference_plan, index, change, error):
    plan = decoupled2_l_credit_reference_plan(PLANNED_WINDOWS)
    plan.reconcile(REPORTED_WINDOWS)

    altered = list(REPORTED_WINDOWS)
    altered[index] = replace(altered[index], **change)
    with pytest.raises(AssertionError, match=error):
        plan.reconcile(altered)


@pytest.mark.parametrize(
    ("altered", "error"),
    [
        pytest.param(
            REPORTED_WINDOWS[:-1],
            "^expected 7 window receipts, got 6$",
            id="missing-receipt",
        ),
        pytest.param(
            REPORTED_WINDOWS + (REPORTED_WINDOWS[4],),
            "^expected 7 window receipts, got 8$",
            id="duplicate-receipt",
        ),
    ],
)
def test_reconcile_requires_exact_window_count(decoupled2_l_credit_reference_plan, altered, error):
    plan = decoupled2_l_credit_reference_plan(PLANNED_WINDOWS)
    plan.reconcile(REPORTED_WINDOWS)

    with pytest.raises(AssertionError, match=error):
        plan.reconcile(altered)


def test_plan_rejects_changed_held_field(decoupled2_l_credit_reference_plan):
    decoupled2_l_credit_reference_plan(PLANNED_WINDOWS).reconcile(REPORTED_WINDOWS)
    changed_qos = replace(REQUEST_A, fields=(6,) + REQUEST_A.fields[1:])
    changed_stimulus = replace(REPEATED_OFFER, request=changed_qos)
    altered = list(PLANNED_WINDOWS)
    altered[4] = replace(altered[4], stimulus=changed_stimulus)

    with pytest.raises(ValueError, match=r"^edge 3: held UID 23 or its fields changed$"):
        decoupled2_l_credit_reference_plan(altered)


def test_plan_requires_explicit_cancellation_of_held_uid(decoupled2_l_credit_reference_plan):
    decoupled2_l_credit_reference_plan(CANCELLATION_WINDOWS).reconcile(CANCELLATION_RECEIPTS)
    altered = list(CANCELLATION_WINDOWS)
    altered[4] = replace(altered[4], cancel_uid=None)

    with pytest.raises(ValueError, match=r"^edge 2: reset cancellation must name held UID 23$"):
        decoupled2_l_credit_reference_plan(altered)


def test_reconcile_rejects_missing_cancellation(decoupled2_l_credit_reference_plan):
    plan = decoupled2_l_credit_reference_plan(CANCELLATION_WINDOWS)
    plan.reconcile(CANCELLATION_RECEIPTS)
    altered = list(CANCELLATION_RECEIPTS)
    altered[4] = replace(altered[4], cancelled_uid=None)

    with pytest.raises(AssertionError, match=r"^window 5: .*got .*cancelled_uid=None"):
        plan.reconcile(altered)


def test_reset_transition_receipt_rejects_credit_sample(decoupled2_l_credit_reference_plan):
    decoupled2_l_credit_reference_plan(CANCELLATION_WINDOWS).reconcile(CANCELLATION_RECEIPTS)

    with pytest.raises(ValueError, match=r"^a reset transition cannot contribute a credit sample$"):
        replace(CANCELLATION_RECEIPTS[4], credit_pulse=True)
