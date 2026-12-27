"""Basic native transaction API scenarios for Decoupled2LCredit.

The scenario windows and candidate expectations are frozen before the native
fixture is constructed.  The test drives only through CreditAgent and earns
DUT functional credit only for the public @pytest.mark.api node.
"""

import pytest

from suites.cache.l2.testbenches.decoupled2_l_credit.model import PlannedWindow
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import CycleStimulus, Request, WindowExpectation


pytestmark = pytest.mark.api

RESET = WindowExpectation(False, False, False)
WAIT = WindowExpectation(False, True, False)
REQUEST = Request.from_mapping(23, {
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
})

# Fixed candidate response from the verification specification's field table:
# qos [3:0], addr [119:72], and rsvdc [161:158].
EXPECTED_FLIT = (9 << 158) | (1 << 119) | (1 << 72) | 5
SEND = WindowExpectation(True, True, True, EXPECTED_FLIT)
HOLD_LAST_FLIT = WindowExpectation(False, True, False, EXPECTED_FLIT)


def one_credit_windows():
    """Freeze the legal producer history and first-response obligation."""
    held = CycleStimulus(state=2, request=REQUEST)
    first_grant = CycleStimulus(state=2, credit=True, request=REQUEST)
    quiet = CycleStimulus(state=2)

    return (
        PlannedWindow("assert", 0, RESET),
        PlannedWindow("edge", 1, RESET, CycleStimulus()),
        PlannedWindow("release", 1, RESET),
        PlannedWindow("edge", 2, WAIT, held, offer="hold"),
        PlannedWindow("edge", 3, WAIT, first_grant, offer="hold"),
        PlannedWindow("edge", 4, SEND, held, offer="accept"),
        PlannedWindow("edge", 5, HOLD_LAST_FLIT, quiet),
        PlannedWindow("edge", 6, HOLD_LAST_FLIT, quiet),
    )


@pytest.mark.scenario("SC-WAIT-FIRST-CREDIT")
@pytest.mark.reference_windows(one_credit_windows())
async def test_public_api_one_credit_transaction(decoupled2_l_credit_planned_env):
    """Accept one stable request on the first allowed edge and settle locally."""
    plan, decoupled2_l_credit_env = decoupled2_l_credit_planned_env
    observations = []

    async with decoupled2_l_credit_env:
        for window in plan.windows:
            if window.phase == "edge":
                observed = await decoupled2_l_credit_env.cycle(
                    window.stimulus,
                    expected=window.characterization,
                )
            else:
                observed = await decoupled2_l_credit_env.set_reset(
                    window.phase == "assert",
                    expected=window.characterization,
                )
            observations.append(observed)

        ledger = decoupled2_l_credit_env.finish()

    waiting, first_credit, sent, *tail = observations[3:]
    assert waiting.offered and not waiting.accepted and not waiting.registered
    assert not first_credit.accepted and not first_credit.registered
    assert first_credit.same_request(waiting)
    assert first_credit.after.ready and not first_credit.after.flitv
    assert sent.same_request(first_credit)
    assert sent.accepted and sent.registered
    assert sent.after.flitv and sent.after.flit == EXPECTED_FLIT
    assert all(not sample.accepted and not sample.registered for sample in tail)
    assert all(sample.after.flit == EXPECTED_FLIT for sample in tail)

    assert ledger.offered == {REQUEST.uid}
    assert ledger.accepted == {REQUEST.uid}
    assert ledger.completed == {REQUEST.uid}
    assert not ledger.cancelled
    assert not ledger.outstanding

    plan.reconcile(
        _receipts(plan, observations, ledger.completed),
    )

    print(
        f"first contract response: edge={sent.edge} uid={sent.request_uid} "
        f"flit={sent.after.flit:#043x}; local {ledger!r}"
    )


def _receipts(plan, observations, completed):
    """Project observed local events into the frozen plan's receipt form."""
    from suites.cache.l2.testbenches.decoupled2_l_credit.model import WindowEvents

    receipts = []
    for window, observed in zip(plan.windows, observations, strict=True):
        uid = observed.request_uid
        accepted_uid = uid if observed.accepted else None
        completed_uid = uid if accepted_uid is not None and uid in completed else None
        receipts.append(WindowEvents(
            phase=observed.phase,
            edge=observed.edge,
            credit_pulse=observed.before.lcrdv if observed.phase == "edge" else None,
            offered_uid=uid if observed.offered else None,
            accepted_uid=accepted_uid,
            completed_uid=completed_uid,
            cancelled_uid=None,
        ))
    return receipts
