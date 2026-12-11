"""Minimal native transaction entry for the public leaf API."""

import pytest

from suites.cache.l2.testbenches.decoupled2_l_credit.checker import CreditChecker
from suites.cache.l2.testbenches.decoupled2_l_credit.model import PlannedWindow, WindowEvents
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import REQUEST_FIELDS, CycleStimulus, Request, WindowExpectation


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
# Candidate output from the verification contract's fixed request vector.
# The physical field positions and fixed controls are leaf characterization.
EXPECTED_FLIT = (9 << 158) | (1 << 119) | (1 << 72) | 5


def one_credit_windows():
    held = CycleStimulus(state=2, request=REQUEST)
    first_grant = CycleStimulus(state=2, credit=True, request=REQUEST)
    quiet = CycleStimulus(state=2)
    register = WindowExpectation(True, True, True, EXPECTED_FLIT)
    # Fixed producer history and finite local obligations for this
    # characterization, with one credit sampled on edge 3.
    return (
        PlannedWindow("assert", 0, RESET),
        PlannedWindow("edge", 1, RESET, CycleStimulus()),
        PlannedWindow("release", 1, RESET),
        PlannedWindow("edge", 2, WAIT, held, offer="hold"),
        PlannedWindow("edge", 3, WAIT, first_grant, offer="hold"),
        PlannedWindow("edge", 4, register, held, offer="accept"),
        PlannedWindow("edge", 5, WAIT, quiet),
        PlannedWindow("edge", 6, WAIT, quiet),
    )


@pytest.mark.scenario("SC-WAIT-FIRST-CREDIT")
@pytest.mark.reference_windows(one_credit_windows())
async def test_public_api_one_credit_transaction(decoupled2_l_credit_planned_env):
    plan, env = decoupled2_l_credit_planned_env
    observations = []
    async with env:
        for window in plan.windows:
            if window.phase == "edge":
                observed = await env.cycle(window.stimulus, expected=window.characterization)
            else:
                observed = await env.set_reset(
                    window.phase == "assert", expected=window.characterization,
                )
            observations.append(observed)

        ledger = env.finish()
        reports = env.coverage_reports()

    _, _, _, waiting, first_credit, sent, *tail = observations
    assert not waiting.before.ready and not waiting.registered
    assert not first_credit.before.ready and first_credit.after.ready
    assert not first_credit.registered and not sent.before.flitv
    assert sent.same_request(first_credit) and first_credit.same_request(waiting)
    assert sent.accepted and sent.registered
    assert not any(sample.accepted or sample.registered for sample in tail)
    assert ledger.offered == ledger.accepted == ledger.completed == {REQUEST.uid}
    assert not ledger.cancelled

    receipts = []
    for observed in observations:
        uid = observed.request_uid
        completed_uid = None
        # A returned acceptance has passed the agent's full-width comparison.
        # Require both the same-edge registration and the checker's actual ledger.
        if observed.accepted and observed.registered and uid in ledger.completed:
            completed_uid = uid
        receipts.append(WindowEvents(
            phase=observed.phase,
            edge=observed.edge,
            credit_pulse=observed.before.lcrdv if observed.phase == "edge" else None,
            offered_uid=uid if observed.offered else None,
            accepted_uid=uid if observed.accepted else None,
            completed_uid=completed_uid,
        ))
    plan.reconcile(receipts)

    ready = {point["name"]: point for point in reports["ready"]["points"]}
    assert ready["first_credit"]["counts"] == {
        "waiting": 1,
        "first_credit_without_accept_or_send": 1,
        "same_request_accepted_on_next_edge": 1,
    }
    pool = {point["name"]: point for point in reports["pool"]["points"]}
    assert pool["credit_events"]["counts"]["ordinary_only"] == 1
    assert sum(pool["masked_ingress"]["counts"].values()) == 0
    assert sum(pool["wrap_probe"]["counts"].values()) == 0
    assert sum(reports["recovery"]["points"][0]["counts"].values()) == 0

    for observed, receipt in zip(observations, receipts, strict=True):
        print(
            f"{receipt!r} ready={int(observed.before.ready)}->{int(observed.after.ready)} "
            f"flitv={int(observed.before.flitv)}->{int(observed.after.flitv)}"
        )
    print(f"first checked 162-bit flit={sent.after.flit:#043x}; local {ledger!r}")


@pytest.mark.selftest
def test_request_mapping_validates_complete_named_fields():
    names = [name for name, _ in REQUEST_FIELDS]
    fields = {name: 0 for name in names}
    request = Request.from_mapping(1, fields)
    assert request.uid == 1 and len(request.fields) == 29

    with pytest.raises(ValueError, match="unknown fields"):
        Request.from_mapping(2, fields | {"unexpected": 0})
    with pytest.raises(ValueError, match="missing fields"):
        Request.from_mapping(3, {name: value for name, value in fields.items() if name != "qos"})
    with pytest.raises(ValueError, match="qos must fit 4 unsigned bits"):
        Request.from_mapping(4, fields | {"qos": 16})


@pytest.mark.selftest
def test_cycle_stimulus_validates_state_and_credit_domains():
    with pytest.raises(ValueError, match="two-bit encoding"):
        CycleStimulus(state=4)
    with pytest.raises(ValueError, match="credit must be boolean"):
        CycleStimulus(credit=1)


@pytest.mark.selftest
def test_checker_tracks_uid_history_without_reoffering():
    checker = CreditChecker()
    checker.validate_offer(REQUEST, reset=False)
    checker.offered.add(REQUEST.uid)
    with pytest.raises(ValueError, match="already offered"):
        checker.validate_offer(REQUEST, reset=False)
    with pytest.raises(ValueError, match="outside reset"):
        CreditChecker().validate_offer(REQUEST, reset=True)
