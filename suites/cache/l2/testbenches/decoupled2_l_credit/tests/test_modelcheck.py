"""Independent software self-checks for the Decoupled2LCredit model.

These tests use fixed known answers and deliberately wrong rules. They prove
that the model/checker distinguish selected cases; they do not run the DUT and
do not turn RTL-derived characterization into protocol correctness.
"""

from dataclasses import FrozenInstanceError, replace

import pytest

from suites.cache.l2.testbenches.decoupled2_l_credit.checker import CreditChecker
from suites.cache.l2.testbenches.decoupled2_l_credit.model import (
    FLIT_LAYOUT,
    MODEL_CONFIGURATION,
    CreditReferenceModel,
    PlannedWindow,
    ReferencePlan,
    WindowEvents,
    pack_fields,
    pack_flit,
)
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import (
    REQUEST_FIELDS,
    CycleStimulus,
    Observation,
    PortSnapshot,
    Request,
    WindowExpectation,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


FIELD_NAMES = tuple(name for name, _ in REQUEST_FIELDS)
FIELD_OFFSETS = {
    "qos": 0, "tgtID": 4, "srcID": 15, "txnID": 26, "returnNID": 38,
    "stashNIDValid": 49, "returnTxnID": 50, "opcode": 62, "size": 69,
    "addr": 72, "ns": 120, "likelyshared": 121, "allowRetry": 122,
    "order": 123, "pCrdType": 125, "memAttr_allocate": 132,
    "memAttr_cacheable": 131, "memAttr_device": 130, "memAttr_ewa": 129,
    "snpAttr": 133, "lpIDWithPadding": 134, "snoopMe": 142,
    "expCompAck": 143, "tagOp": 144, "traceTag": 146,
    "mpam_perfMonGroup": 157, "mpam_partID": 148, "mpam_mpamNS": 147,
    "rsvdc": 158,
}


def mapping(**overrides):
    values = dict.fromkeys(FIELD_NAMES, 0)
    values.update(overrides)
    return values


def make_request(uid, **overrides):
    return Request.from_mapping(uid, mapping(**overrides))


def explicit_word(request):
    values = dict(zip(FIELD_NAMES, request.fields, strict=True))
    return sum(value << FIELD_OFFSETS[name] for name, value in values.items())


REQUEST_A = make_request(23, qos=5, txnID=0, addr=(1 << 47) | 1, rsvdc=9)
REQUEST_B = make_request(24, qos=6, txnID=0, addr=(1 << 47) | 1, rsvdc=9)
REQUEST_C = make_request(25, qos=7, txnID=0)
REQUEST_D = make_request(26, qos=8, txnID=0)
REQUEST_E = make_request(27, qos=9, txnID=0)
REQUEST_ZERO = make_request(28, txnID=0)

WORD_A = (9 << 158) | (1 << 119) | (1 << 72) | 5
WORD_B = (9 << 158) | (1 << 119) | (1 << 72) | 6

RESET = WindowExpectation(False, False, False)
WAIT = WindowExpectation(False, True, False)
SEND_A = WindowExpectation(True, True, True, WORD_A)
SEND_B = WindowExpectation(True, True, True, WORD_B)


def fresh_model():
    model = CreditReferenceModel()
    assert model.reset_transition(True).expectation == RESET
    assert model.reset_transition(False).expectation == RESET
    return model


def preload(model, count):
    for _ in range(count):
        result = model.step(CycleStimulus(state=2, credit=True))
        assert result.send == "none"
        assert result.accepted is False


def snapshot(**changes):
    values = {
        "reset": False,
        "state": 2,
        "valid": False,
        "ready": False,
        "lcrdv": False,
        "flitpend": False,
        "flitv": False,
        "flit": 0,
        "fields": (),
    }
    values.update(changes)
    return PortSnapshot(**values)


def released_reset_checker():
    checker = CreditChecker()
    assert checker.compare(
        Observation("assert", 0, snapshot(state=0), snapshot(reset=True, state=0)),
        CycleStimulus(),
        RESET,
        reset=True,
    ) == {"CK-RESET"}
    assert checker.compare(
        Observation("edge", 1, snapshot(reset=True, state=0), snapshot(reset=True, state=0)),
        CycleStimulus(),
        RESET,
        reset=True,
    ) == {"CK-RESET"}
    assert checker.compare(
        Observation("release", 1, snapshot(reset=True, state=0), snapshot(state=0)),
        CycleStimulus(),
        RESET,
        reset=False,
    ) == {"CK-RESET"}
    return checker


PLANNED_WINDOWS = (
    PlannedWindow("assert", 0, RESET),
    PlannedWindow("edge", 1, RESET, CycleStimulus()),
    PlannedWindow("release", 1, RESET),
    PlannedWindow(
        "edge", 2, WAIT,
        CycleStimulus(state=2, credit=True, request=REQUEST_A),
        offer="hold",
    ),
    PlannedWindow(
        "edge", 3, SEND_A,
        CycleStimulus(state=2, credit=True, request=REQUEST_A),
        offer="accept",
    ),
    PlannedWindow(
        "edge", 4, SEND_B,
        CycleStimulus(state=2, request=REQUEST_B),
        offer="accept",
    ),
    PlannedWindow("edge", 5, WAIT, CycleStimulus(state=2)),
)

REPORTED_WINDOWS = (
    WindowEvents("assert", 0),
    WindowEvents("edge", 1, credit_pulse=False),
    WindowEvents("release", 1),
    WindowEvents("edge", 2, credit_pulse=True, offered_uid=23),
    WindowEvents(
        "edge", 3, credit_pulse=True,
        offered_uid=23, accepted_uid=23, completed_uid=23,
    ),
    WindowEvents(
        "edge", 4, credit_pulse=False,
        offered_uid=24, accepted_uid=24, completed_uid=24,
    ),
    WindowEvents("edge", 5, credit_pulse=False),
)

CANCELLATION_WINDOWS = PLANNED_WINDOWS[:4] + (
    PlannedWindow("assert", 2, RESET, cancel_uid=23),
    PlannedWindow("edge", 3, RESET, CycleStimulus(credit=True)),
    PlannedWindow("release", 3, RESET),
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


def test_model_scope_and_full_field_layout_are_explicit():
    assert MODEL_CONFIGURATION.dut == "decoupled2_l_credit"
    assert MODEL_CONFIGURATION.baseline == "public-9b0eeb0a5"
    assert MODEL_CONFIGURATION.configuration == "DefaultConfig"
    assert MODEL_CONFIGURATION.basis == "inferred"
    assert MODEL_CONFIGURATION.state_bits == 2
    assert MODEL_CONFIGURATION.credit_bits == 4
    assert MODEL_CONFIGURATION.flit_bits == 162

    assert tuple(item.name for item in FLIT_LAYOUT) == FIELD_NAMES
    assert {item.name: (item.width, item.lsb) for item in FLIT_LAYOUT} == {
        name: (width, FIELD_OFFSETS[name]) for name, width in REQUEST_FIELDS
    }
    covered = 0
    for item in FLIT_LAYOUT:
        assert covered & item.mask == 0
        covered |= item.mask
    assert covered == (1 << 162) - 1

    full = make_request(
        77,
        qos=0xA,
        tgtID=0x123,
        srcID=0x456,
        txnID=0x789,
        returnNID=0x2AA,
        stashNIDValid=1,
        returnTxnID=0xABC,
        opcode=0x55,
        size=5,
        addr=0x0123456789AB,
        ns=1,
        likelyshared=0,
        allowRetry=1,
        order=2,
        pCrdType=0xD,
        memAttr_allocate=1,
        memAttr_cacheable=0,
        memAttr_device=1,
        memAttr_ewa=0,
        snpAttr=1,
        lpIDWithPadding=0xA5,
        snoopMe=1,
        expCompAck=0,
        tagOp=3,
        traceTag=1,
        mpam_perfMonGroup=1,
        mpam_partID=0x1AA,
        mpam_mpamNS=1,
        rsvdc=0xC,
    )
    expected = explicit_word(full)
    assert pack_flit(full) == expected
    assert pack_fields(full.fields) == expected
    assert (expected >> 129) & 0xF == 0xA


def test_reset_identity_units_and_first_credit_known_answer():
    assert REQUEST_A.fields[3] == REQUEST_B.fields[3] == 0
    assert REQUEST_A.uid != REQUEST_B.uid

    model = CreditReferenceModel()
    assert model.state.credit == 0
    assert model.state.flitpend is False
    assert model.state.raw_flit is None

    asserted = model.reset_transition(True)
    assert asserted.expectation == RESET
    assert asserted.credit_after == 0
    assert asserted.phase == "assert"

    held = model.step(CycleStimulus(state=2, credit=True, request=REQUEST_A))
    assert held.expectation == RESET
    assert held.credit_after == 0
    assert held.offered_uid is None
    assert held.accepted is False
    assert held.send == "none"

    released = model.reset_transition(False)
    assert released.expectation == RESET

    waiting = model.step(CycleStimulus(state=2, request=REQUEST_A))
    assert waiting.expectation == WAIT
    assert waiting.credit_after == 0
    assert waiting.offered_uid == 23
    assert waiting.accepted is False

    first = model.step(CycleStimulus(state=2, credit=True, request=REQUEST_A))
    assert first.expectation == WAIT
    assert first.credit_after == 1
    assert first.accepted is False
    assert first.offered_uid == 23

    sent = model.step(CycleStimulus(state=2, request=REQUEST_A))
    assert sent.expectation == SEND_A
    assert sent.credit_before == 1
    assert sent.credit_after == 0
    assert sent.accepted is True
    assert sent.send == "ordinary"
    assert sent.offered_uid == 23

    quiet = model.step(CycleStimulus(state=2))
    assert quiet.expectation == WindowExpectation(False, True, False, WORD_A)
    assert quiet.send == "none"
    assert quiet.state_after.raw_flit == WORD_A
    assert model.state.flitpend is True
    assert model.state.edge == 5


def test_pool_net_last_state_mask_and_wrap_known_answers():
    model = fresh_model()
    preload(model, 2)
    assert model.state.credit == 2

    masked0 = model.step(CycleStimulus(state=0, credit=True, request=REQUEST_A))
    assert masked0.expectation == WAIT
    assert masked0.credit_after == 2
    assert masked0.send == "none"

    masked1 = model.step(CycleStimulus(state=1, credit=True, request=REQUEST_A))
    assert masked1.expectation.ready is False
    assert masked1.expectation.valid is False
    assert masked1.credit_after == 3

    for expected_credit, request in zip((2, 1, 0), (REQUEST_B, REQUEST_C, REQUEST_D), strict=True):
        sent = model.step(CycleStimulus(state=2, request=request))
        assert sent.accepted is True
        assert sent.send == "ordinary"
        assert sent.credit_after == expected_credit

    blocked = model.step(CycleStimulus(state=2, request=REQUEST_E))
    assert blocked.expectation.ready is False
    assert blocked.expectation.valid is False
    assert blocked.credit_after == 0
    assert blocked.accepted is False

    simultaneous = fresh_model()
    preload(simultaneous, 1)
    net = simultaneous.step(CycleStimulus(state=2, credit=True, request=REQUEST_A))
    assert net.accepted is True
    assert net.send == "ordinary"
    assert net.credit_after == 1
    after_net = simultaneous.step(CycleStimulus(state=2, request=REQUEST_B))
    assert after_net.credit_after == 0

    empty_model = fresh_model()
    preload(empty_model, 1)
    empty = empty_model.step(CycleStimulus(state=3))
    assert empty.send == "empty"
    assert empty.offered_uid is None
    assert empty.accepted is False
    assert empty.credit_after == 0
    assert empty.expectation.valid is True
    assert empty.expectation.flit == 0

    zero_credit = fresh_model()
    no_bypass = zero_credit.step(CycleStimulus(state=3, credit=True))
    assert no_bypass.expectation.valid is False
    assert no_bypass.credit_after == 1

    wrap_model = fresh_model()
    preload(wrap_model, 15)
    assert wrap_model.state.credit == 15
    wrapped = wrap_model.step(CycleStimulus(state=1, credit=True))
    assert wrapped.send == "none"
    assert wrapped.credit_after == 0

    net_wrap = fresh_model()
    preload(net_wrap, 15)
    net_at_boundary = net_wrap.step(CycleStimulus(state=2, credit=True, request=REQUEST_A))
    assert net_at_boundary.send == "ordinary"
    assert net_at_boundary.credit_after == 15


def test_representative_wrong_rules_are_distinguishable():
    def wrong_first_credit_rule(old_credit, credit, state, has_request):
        return has_request and state in (2, 3) and (old_credit > 0 or credit)

    first = fresh_model().step(CycleStimulus(state=2, credit=True, request=REQUEST_A))
    assert first.accepted is False
    assert first.send == "none"
    assert first.credit_after == 1
    assert first.accepted != wrong_first_credit_rule(
        first.credit_before, True, 2, has_request=True,
    )

    def wrong_simultaneous_credit(old_credit, credit_event, send):
        if send:
            return old_credit - 1
        return old_credit + int(credit_event)

    simultaneous = fresh_model()
    preload(simultaneous, 1)
    net = simultaneous.step(CycleStimulus(state=2, credit=True, request=REQUEST_A))
    assert net.credit_after == net.credit_before == 1
    assert net.credit_after != wrong_simultaneous_credit(
        net.credit_before, True, net.send != "none",
    )

    def wrong_state0_credit(old_credit, credit_event, state):
        return 0 if state == 0 and credit_event else old_credit

    masked = fresh_model()
    preload(masked, 2)
    state0 = masked.step(CycleStimulus(state=0, credit=True))
    assert state0.credit_after == 2
    assert state0.credit_after != wrong_state0_credit(
        state0.credit_before, True, 0,
    )

    def wrong_payload_classifier(payload, valid, credit):
        if credit and payload == 0:
            return "empty"
        return "ordinary" if valid and credit else "none"

    zero_ordinary = fresh_model()
    preload(zero_ordinary, 1)
    ordinary = zero_ordinary.step(CycleStimulus(state=3, request=REQUEST_ZERO))
    assert ordinary.send == "ordinary"
    assert ordinary.accepted is True
    assert ordinary.expectation.flit == 0
    assert ordinary.send != wrong_payload_classifier(
        ordinary.expectation.flit, valid=True, credit=True,
    )

    full = make_request(
        78,
        qos=0xA,
        memAttr_allocate=1,
        memAttr_cacheable=0,
        memAttr_device=1,
        memAttr_ewa=0,
    )
    sequential = 0
    offset = 0
    for (_, width), value in zip(REQUEST_FIELDS, full.fields, strict=True):
        sequential |= value << offset
        offset += width
    assert pack_flit(full) == explicit_word(full)
    assert pack_flit(full) != sequential


def test_reference_plan_freezes_inputs_computes_answers_and_reconciles(decoupled2_l_credit_reference_plan):
    caller_windows = list(PLANNED_WINDOWS)
    plan = decoupled2_l_credit_reference_plan(caller_windows)
    assert type(plan) is ReferencePlan
    caller_windows.clear()

    assert plan.windows == PLANNED_WINDOWS
    assert plan.expected_events == REPORTED_WINDOWS
    assert plan.predictions[4] == SEND_A
    assert plan.predictions[5] == SEND_B
    assert plan.predictions[-1] == WindowExpectation(False, True, False, WORD_B)
    assert [result.credit_after for result in plan.predicted_results] == [0, 0, 0, 1, 1, 0, 0]
    assert plan.windows[-1].characterization.flit is None

    with pytest.raises(FrozenInstanceError):
        plan.windows = ()
    with pytest.raises(FrozenInstanceError):
        plan.windows[3].stimulus.credit = False

    plan.reconcile(iter(REPORTED_WINDOWS))
    separate_plan = decoupled2_l_credit_reference_plan(CANCELLATION_WINDOWS)
    assert separate_plan is not plan
    assert separate_plan.expected_events == CANCELLATION_RECEIPTS
    separate_plan.reconcile(iter(CANCELLATION_RECEIPTS))


def test_reference_plan_rejects_declared_expectation_disagreement(decoupled2_l_credit_reference_plan):
    altered = list(PLANNED_WINDOWS)
    altered[3] = replace(altered[3], characterization=WindowExpectation(True, True, False))
    with pytest.raises(ValueError, match="declared ready"):
        decoupled2_l_credit_reference_plan(altered)

    altered = list(PLANNED_WINDOWS)
    altered[4] = replace(
        altered[4],
        characterization=replace(SEND_A, flit=SEND_A.flit ^ (1 << 158)),
    )
    with pytest.raises(ValueError, match="declared flit"):
        decoupled2_l_credit_reference_plan(altered)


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
        pytest.param(REPORTED_WINDOWS[:-1], "^expected 7 window receipts, got 6$", id="missing-receipt"),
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
    changed_qos = replace(REQUEST_A, fields=(6,) + REQUEST_A.fields[1:])
    changed_stimulus = replace(PLANNED_WINDOWS[4].stimulus, request=changed_qos)
    altered = list(PLANNED_WINDOWS)
    altered[4] = replace(altered[4], stimulus=changed_stimulus)

    with pytest.raises(ValueError, match=r"^edge 3: held UID 23 or its fields changed$"):
        decoupled2_l_credit_reference_plan(altered)


def test_plan_requires_explicit_cancellation_of_held_uid(decoupled2_l_credit_reference_plan):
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


def test_reset_transition_receipt_rejects_credit_sample():
    with pytest.raises(ValueError, match=r"^a reset transition cannot contribute a credit sample$"):
        replace(CANCELLATION_RECEIPTS[4], credit_pulse=True)


def test_checker_accepts_known_answer_sequence_and_optional_invalid_raw_flit():
    checker = released_reset_checker()

    first_stimulus = CycleStimulus(state=2, credit=True, request=REQUEST_A)
    first_before = snapshot(state=2, valid=True, ready=False, lcrdv=True, fields=REQUEST_A.fields)
    first_after = snapshot(
        state=2, valid=True, ready=True, lcrdv=True,
        flitpend=True, fields=REQUEST_A.fields,
    )
    first = Observation("edge", 2, first_before, first_after, REQUEST_A.uid)
    checker.validate_offer(REQUEST_A, reset=False)
    assert checker.compare(first, first_stimulus, WAIT, reset=False) == {"CK-READY"}

    send_stimulus = CycleStimulus(state=2, request=REQUEST_A)
    send_before = snapshot(
        state=2, valid=True, ready=True, flitpend=True,
        fields=REQUEST_A.fields,
    )
    send_after = snapshot(
        state=2, valid=True, ready=False, flitpend=True, flitv=True,
        flit=WORD_A, fields=REQUEST_A.fields,
    )
    sent = Observation("edge", 3, send_before, send_after, REQUEST_A.uid)
    checker.validate_offer(REQUEST_A, reset=False)
    assert checker.compare(sent, send_stimulus, SEND_A, reset=False) == {"CK-READY", "CK-FLIT"}

    quiet_stimulus = CycleStimulus(state=2)
    quiet_before = snapshot(
        state=2, flitpend=True, flitv=True, flit=WORD_A,
    )
    quiet_after = snapshot(
        state=2, flitpend=True, flitv=False, flit=WORD_A,
    )
    quiet = Observation("edge", 4, quiet_before, quiet_after, None)
    assert checker.compare(quiet, quiet_stimulus, WAIT, reset=False) == set()
    assert checker.model_state.raw_flit == WORD_A

    ledger = checker.finish()
    assert ledger.offered == ledger.accepted == ledger.completed == frozenset({23})
    assert ledger.cancelled == frozenset()
    assert ledger.outstanding == frozenset()


def test_checker_rejects_actual_and_declared_expectation_wrong_together():
    checker = released_reset_checker()
    stimulus = CycleStimulus(state=2, credit=True, request=REQUEST_A)
    wrong_before = snapshot(state=2, valid=True, ready=True, lcrdv=True, fields=REQUEST_A.fields)
    wrong_after = snapshot(
        state=2, valid=True, ready=False, lcrdv=True,
        flitpend=True, flitv=True, flit=WORD_A, fields=REQUEST_A.fields,
    )
    wrong_actual = Observation("edge", 2, wrong_before, wrong_after, REQUEST_A.uid)

    with pytest.raises(AssertionError, match="reference model"):
        checker.compare(wrong_actual, stimulus, SEND_A, reset=False)
