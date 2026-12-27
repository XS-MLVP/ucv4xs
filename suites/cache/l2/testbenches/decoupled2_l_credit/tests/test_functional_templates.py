"""Executable functional scenarios for Decoupled2LCredit.

``SC-WAIT-FIRST-CREDIT`` remains in ``tests/test_api.py``.  The scenarios in
this module freeze a finite input history before native setup, drive only the
public CreditAgent API, compare every window against the inferred
characterization model, and close every producer UID through ``finish``.

The expected 162-bit words below are packed from the design specification's
port table rather than read from a DUT observation.  The model and protocol
rules are still marked inferred; these tests do not turn the characterization
into an independent protocol oracle.
"""

from dataclasses import dataclass

import pytest

from suites.cache.l2.testbenches.decoupled2_l_credit.model import PlannedWindow, WindowEvents
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import (
    REQUEST_FIELDS,
    CycleStimulus,
    Request,
    RequestLedger,
    WindowExpectation,
)


# Fixed physical mapping from the design specification's port table.
FLIT_LSB = {
    "qos": 0,
    "tgtID": 4,
    "srcID": 15,
    "txnID": 26,
    "returnNID": 38,
    "stashNIDValid": 49,
    "returnTxnID": 50,
    "opcode": 62,
    "size": 69,
    "addr": 72,
    "ns": 120,
    "likelyshared": 121,
    "allowRetry": 122,
    "order": 123,
    "pCrdType": 125,
    "memAttr_allocate": 132,
    "memAttr_cacheable": 131,
    "memAttr_device": 130,
    "memAttr_ewa": 129,
    "snpAttr": 133,
    "lpIDWithPadding": 134,
    "snoopMe": 142,
    "expCompAck": 143,
    "tagOp": 144,
    "traceTag": 146,
    "mpam_perfMonGroup": 157,
    "mpam_partID": 148,
    "mpam_mpamNS": 147,
    "rsvdc": 158,
}
FIELD_NAMES = tuple(name for name, _ in REQUEST_FIELDS)
FIELD_WIDTHS = dict(REQUEST_FIELDS)
CLEARED = (False, False, False)


def packet(uid, **fields):
    """Build one complete request and its explicit 162-bit expected word."""
    mapping = dict.fromkeys(FLIT_LSB, 0) | fields
    request = Request.from_mapping(uid, mapping)
    word = 0
    for (name, _), value in zip(REQUEST_FIELDS, request.fields, strict=True):
        word |= value << FLIT_LSB[name]
    return request, word


def all_field_values(fill):
    """Return zero or maximum legal values for every request field."""
    return {
        name: ((1 << width) - 1 if fill else 0)
        for name, width in REQUEST_FIELDS
    }


def isolated_field_values(name):
    """Return an all-zero request with exactly one field at its maximum."""
    values = dict.fromkeys(FIELD_NAMES, 0)
    values[name] = (1 << FIELD_WIDTHS[name]) - 1
    return values


@dataclass(frozen=True)
class Characterization(WindowExpectation):
    """Explicit window answer plus independent pre/post control assertions."""

    before_controls: tuple[bool, bool, bool] | None = None
    after_ready: bool | None = None


class Windows:
    """Index an explicit scenario without reading any DUT observation."""

    def __init__(self):
        self.edge = 0
        self.windows = []

    def reset(self, asserted, *, raw=None, before=None, cancel=None):
        self.windows.append(PlannedWindow(
            "assert" if asserted else "release",
            self.edge,
            Characterization(
                False,
                False,
                False,
                raw,
                before_controls=before,
            ),
            cancel_uid=cancel,
        ))

    def start(self, *, state=2):
        self.reset(True)
        self.cycle(
            state=state,
            pending=False,
            before=CLEARED,
            after_ready=False,
        )
        self.reset(False, before=CLEARED)

    def cycle(
        self,
        *,
        state=2,
        credit=False,
        ready=False,
        pending=True,
        request=None,
        registered=False,
        raw=None,
        before=None,
        after_ready=None,
    ):
        self.edge += 1
        stimulus = CycleStimulus(state, credit, request)
        expected = Characterization(
            ready,
            pending,
            registered,
            raw,
            before_controls=before,
            after_ready=after_ready,
        )
        disposition = (
            "none" if request is None else "accept" if ready else "hold"
        )
        self.windows.append(PlannedWindow(
            "edge",
            self.edge,
            expected,
            stimulus,
            disposition,
        ))

    def send(self, request_word, *, state=2, credit=False, after_ready=None):
        request, word = request_word
        self.cycle(
            state=state,
            credit=credit,
            ready=True,
            request=request,
            registered=True,
            raw=word,
            after_ready=after_ready,
        )

    def empty(self, *, credit=False, after_ready=None):
        self.cycle(
            state=3,
            credit=credit,
            ready=True,
            registered=True,
            raw=0,
            after_ready=after_ready,
        )

    def preload(self, count):
        for index in range(count):
            self.cycle(credit=True, ready=index > 0)

    def freeze(self):
        return tuple(self.windows)


def controls(sample):
    """Project a snapshot to the three externally visible controls."""
    return sample.ready, sample.flitpend, sample.flitv


async def run_windows(decoupled2_l_credit_planned_env):
    """Execute a frozen plan, reconcile receipts and return actual observations."""
    plan, decoupled2_l_credit_env = decoupled2_l_credit_planned_env
    observations = []

    async with decoupled2_l_credit_env:
        for window in plan.windows:
            expected = window.characterization
            try:
                if window.phase == "edge":
                    actual = await decoupled2_l_credit_env.cycle(
                        window.stimulus,
                        expected=expected,
                    )
                else:
                    actual = await decoupled2_l_credit_env.set_reset(
                        window.phase == "assert",
                        expected=expected,
                    )
            except AssertionError as error:
                error.add_note(
                    f"First failed comparison: {window.phase} "
                    f"at edge {window.edge}"
                )
                raise

            where = (
                f"{actual.phase} at edge {actual.edge}, "
                f"UID {actual.request_uid}"
            )
            if expected.before_controls is not None:
                assert controls(actual.before) == expected.before_controls, where
            if window.phase != "edge" and expected.flit is not None:
                assert actual.before.flit == expected.flit, where
            if expected.after_ready is not None:
                assert actual.after.ready == expected.after_ready, where

            expected_send = "none"
            if expected.valid:
                expected_send = (
                    "ordinary" if window.offer == "accept" else "empty"
                )
            assert actual.send == expected_send, where
            observations.append(actual)

        ledger = decoupled2_l_credit_env.finish()

    receipts = []
    pending = None
    for actual in observations:
        uid = actual.request_uid
        cancelled = None
        if actual.offered:
            pending = None if actual.accepted else uid
        if actual.phase == "assert" and pending is not None:
            if (
                actual.before.valid
                and uid == pending
                and pending in ledger.cancelled
            ):
                cancelled = pending
            pending = None
        completed = (
            actual.accepted
            and actual.registered
            and uid in ledger.completed
        )
        receipts.append(WindowEvents(
            phase=actual.phase,
            edge=actual.edge,
            credit_pulse=(
                actual.before.lcrdv if actual.phase == "edge" else None
            ),
            offered_uid=uid if actual.offered else None,
            accepted_uid=uid if actual.accepted else None,
            completed_uid=uid if completed else None,
            cancelled_uid=cancelled,
        ))

    plan.reconcile(receipts)

    def uids(event_field):
        return frozenset(
            uid
            for event in plan.expected_events
            if (uid := getattr(event, event_field)) is not None
        )

    assert ledger == RequestLedger(
        uids("offered_uid"),
        uids("accepted_uid"),
        uids("completed_uid"),
        uids("cancelled_uid"),
    )

    print(
        "phase:edge rdy/pend/flitv pre>post state:credit "
        "offered/accepted/completed/cancelled send"
    )
    for actual, receipt in zip(observations, receipts, strict=True):
        pre = "".join(str(int(bit)) for bit in controls(actual.before))
        post = "".join(str(int(bit)) for bit in controls(actual.after))
        credit = (
            "-"
            if receipt.credit_pulse is None
            else str(int(receipt.credit_pulse))
        )
        ids = "/".join(
            "-" if uid is None else str(uid)
            for uid in (
                receipt.offered_uid,
                receipt.accepted_uid,
                receipt.completed_uid,
                receipt.cancelled_uid,
            )
        )
        word = f" {actual.after.flit:#043x}" if actual.registered else ""
        print(
            f"{actual.phase}:{actual.edge} {pre}>{post} "
            f"{actual.before.state}:{credit} {ids} {actual.send}{word}"
        )
    print(f"local {ledger!r}")
    return tuple(observations)


def exhaust(history, uid, drain_count):
    """Drain a fixed balance, block one extra offer and close it by reset."""
    for index in range(drain_count):
        history.send(
            packet(uid + index, qos=index + 1, addr=uid + index),
            after_ready=index + 1 < drain_count,
        )
    probe, _ = packet(
        uid + drain_count,
        qos=15,
        addr=uid + drain_count,
    )
    history.cycle(request=probe, after_ready=False)
    history.reset(
        True,
        before=(False, True, False),
        cancel=probe.uid,
    )
    history.cycle(
        pending=False,
        before=CLEARED,
        after_ready=False,
    )
    history.reset(False, before=CLEARED)
    history.cycle()


def ready_windows():
    history = Windows()
    for old_credit in (False, True):
        for state in range(4):
            history.start()
            if old_credit:
                history.preload(1)
            uid = 100 + 4 * int(old_credit) + state
            offered = packet(
                uid,
                qos=state + 1,
                addr=uid,
            )
            if old_credit and state in (2, 3):
                history.send(offered, state=state, after_ready=False)
            else:
                history.cycle(
                    state=state,
                    request=offered[0],
                    after_ready=False,
                )
                if not old_credit:
                    history.cycle(
                        credit=True,
                        request=offered[0],
                        after_ready=True,
                    )
                history.send(offered, after_ready=False)
            history.cycle(raw=offered[1], after_ready=False)
            history.cycle(raw=offered[1], after_ready=False)
    return history.freeze()


@pytest.mark.scenario("SC-READY")
@pytest.mark.reference_windows(ready_windows())
async def test_ready_old_credit_and_state_encodings(decoupled2_l_credit_planned_env):
    """Compare all state/old-credit combinations and close each held offer."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    accepted = [item for item in observations if item.accepted]
    assert len(accepted) == 8
    assert {item.request_uid for item in accepted} == set(range(100, 108))
    assert all(item.after.flitv for item in accepted)


def small_pool_windows():
    history = Windows()
    for arm, (ingress, send, drains) in enumerate((
        (False, False, 1),
        (True, False, 2),
        (False, True, 0),
        (True, True, 1),
    )):
        history.start()
        history.preload(1)
        uid = 200 + 20 * arm
        if send:
            history.send(
                packet(uid, qos=9, addr=uid),
                credit=ingress,
                after_ready=ingress,
            )
        else:
            history.cycle(
                credit=ingress,
                ready=True,
                after_ready=True,
            )
        exhaust(history, uid + 1, drains)
    return history.freeze()


@pytest.mark.scenario("SC-POOL-NET-LAST")
@pytest.mark.reference_windows(small_pool_windows())
async def test_credit_pool_net_change_and_last_credit(decoupled2_l_credit_planned_env):
    """Check ingress-only, send-only, no-event and simultaneous net changes."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    blocked = [
        item for item in observations
        if item.phase == "edge"
        and item.before.valid
        and not item.before.ready
    ]
    assert len(blocked) == 4
    assert all(not item.accepted and not item.registered for item in blocked)


def state_mask_windows():
    history = Windows()

    # Known one-credit balance: state 0 preserves it and ignores ingress;
    # state 1 masks admission but adds the second credit.
    history.start()
    history.preload(1)
    history.cycle(state=0, credit=True, after_ready=False)
    history.cycle(state=1, credit=True, after_ready=False)
    exhaust(history, 280, 2)

    # Zero-balance paired controls expose the two mask boundaries directly.
    history.start()
    history.cycle(state=0, credit=True, after_ready=False)
    exhaust(history, 290, 0)

    history.start()
    history.cycle(state=1, credit=True, after_ready=False)
    exhaust(history, 300, 1)
    return history.freeze()


@pytest.mark.scenario("SC-POOL-STATE-MASK")
@pytest.mark.reference_windows(state_mask_windows())
async def test_credit_pool_state_zero_and_one_masks(decoupled2_l_credit_planned_env):
    """Check state-0 retention, state-1 accumulation and blocked admission."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    masked = [
        item for item in observations
        if item.phase == "edge"
        and item.before.state in (0, 1)
    ]
    assert len(masked) == 4
    assert all(not item.before.ready and not item.registered for item in masked)


def wrap_windows():
    history = Windows()

    # Ingress only at the four-bit boundary wraps to zero; the held probe
    # stays blocked until a later credit and then completes exactly once.
    history.start()
    history.preload(15)
    history.cycle(credit=True, ready=True, after_ready=False)
    recovery = packet(320, qos=15, addr=320)
    history.cycle(request=recovery[0], after_ready=False)
    history.cycle(credit=True, request=recovery[0], after_ready=True)
    history.send(recovery, after_ready=False)
    history.cycle(raw=recovery[1], after_ready=False)
    history.cycle(raw=recovery[1], after_ready=False)

    # A simultaneous ingress and send keeps the old 15-credit level, which is
    # then drained to exhaustion before one extra blocked probe.
    history.start()
    history.preload(15)
    history.send(
        packet(330, qos=9, addr=330),
        credit=True,
        after_ready=True,
    )
    exhaust(history, 331, 15)
    return history.freeze()


@pytest.mark.scenario("SC-POOL-WRAP-DIAG")
@pytest.mark.reference_windows(wrap_windows())
async def test_credit_pool_four_bit_wrap_diagnostic(decoupled2_l_credit_planned_env):
    """Discriminate wrap, saturation and lost simultaneous ingress."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    accepted = [item.request_uid for item in observations if item.accepted]
    assert accepted[0] == 320
    assert accepted[1:] == list(range(330, 346))
    assert len(accepted) == 17


def field_windows():
    history = Windows()

    # Adjacent boundary vectors include zero, every-bit-one, and the
    # non-monotonic MemAttr/MPAM patterns called out by the design table.
    history.start()
    history.preload(4)
    zero = packet(400)
    full = packet(401, **all_field_values(True))
    mixed_fields = dict.fromkeys(FIELD_NAMES, 0)
    mixed_fields.update(
        qos=0x9,
        addr=0x1234,
        memAttr_allocate=1,
        memAttr_cacheable=0,
        memAttr_device=0,
        memAttr_ewa=0,
        traceTag=0,
        mpam_perfMonGroup=1,
        mpam_partID=0x155,
        mpam_mpamNS=0,
        rsvdc=0xA,
    )
    mixed = packet(402, **mixed_fields)
    alternating_fields = {}
    for index, (name, width) in enumerate(REQUEST_FIELDS):
        mask = (1 << width) - 1
        value = (0xA5A5A5A5A5A5 >> (index % 8)) & mask
        alternating_fields[name] = value or 1
    alternating = packet(403, **alternating_fields)
    history.send(zero, after_ready=True)
    history.send(full, after_ready=True)
    history.send(mixed, after_ready=True)
    history.send(alternating, after_ready=False)
    history.cycle(raw=alternating[1], after_ready=False)
    history.cycle(raw=alternating[1], after_ready=False)

    # Every producer field is isolated at its maximum legal value against an
    # all-zero adjacent control.  Alternating the order catches stale words in
    # both directions and preserves an independently checkable mask per field.
    for index, (name, _) in enumerate(REQUEST_FIELDS):
        history.start()
        history.preload(2)
        uid = 420 + 2 * index
        zero_request = packet(uid)
        field_request = packet(
            uid + 1,
            **isolated_field_values(name),
        )
        if index % 2 == 0:
            history.send(zero_request, after_ready=True)
            history.send(field_request, after_ready=False)
            last = field_request
        else:
            history.send(field_request, after_ready=True)
            history.send(zero_request, after_ready=False)
            last = zero_request
        history.cycle(raw=last[1], after_ready=False)
    return history.freeze()


@pytest.mark.scenario("SC-FLIT-FIELDS-SEQUENCE")
@pytest.mark.reference_windows(field_windows())
async def test_consecutive_ordinary_flits_preserve_all_fields(decoupled2_l_credit_planned_env):
    """Compare adjacent full-width words and isolate every one of 29 fields."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    accepted = [item for item in observations if item.accepted]
    by_uid = {item.request_uid: item for item in accepted}

    assert len(accepted) == 62
    assert len(by_uid) == len(accepted)
    assert [item.request_uid for item in accepted[:4]] == [400, 401, 402, 403]
    assert by_uid[400].after.flit == 0
    assert by_uid[401].after.flit == (1 << 162) - 1
    assert by_uid[402].after.flit != by_uid[400].after.flit
    assert by_uid[403].after.flit != by_uid[401].after.flit

    field_words = []
    for index, (name, width) in enumerate(REQUEST_FIELDS):
        uid = 420 + 2 * index
        zero_uid = uid
        field_uid = uid + 1
        zero_word = by_uid[zero_uid].after.flit
        field_word = by_uid[field_uid].after.flit
        expected_mask = ((1 << width) - 1) << FLIT_LSB[name]
        assert zero_word == 0, f"UID {zero_uid} zero vector became {zero_word:#x}"
        assert field_word == expected_mask, (
            f"{name}[{width}] at bit {FLIT_LSB[name]} gave {field_word:#x}, "
            f"expected {expected_mask:#x}"
        )
        assert (field_word ^ zero_word).bit_count() == width
        field_words.append(field_word)

    assert len(set(field_words)) == len(REQUEST_FIELDS)
    print(
        f"verified {len(field_words)} isolated field masks across "
        f"{len(accepted)} accepted requests"
    )


def empty_ordinary_windows():
    history = Windows()

    # State 3 ordinary zero payload with a producer UID.
    history.start()
    history.preload(1)
    history.send(
        packet(480),
        state=3,
        after_ready=False,
    )
    history.cycle(state=3, raw=0, after_ready=False)
    history.cycle(state=3, raw=0, after_ready=False)

    # State 3 invalid event produces an empty zero flit with no UID.
    history.start()
    history.preload(1)
    history.empty(after_ready=False)
    history.cycle(state=3, raw=0, after_ready=False)
    history.cycle(state=3, raw=0, after_ready=False)

    # First credit from zero is not bypassed; the next edge sends empty.
    history.start()
    history.cycle(state=3, credit=True, after_ready=True)
    history.empty(after_ready=False)
    history.cycle(state=3, raw=0, after_ready=False)
    history.cycle(state=3, raw=0, after_ready=False)

    # Empty send concurrent with ingress keeps one credit for one more send.
    history.start()
    history.preload(1)
    history.empty(credit=True, after_ready=True)
    history.empty(after_ready=False)
    history.cycle(state=3, raw=0, after_ready=False)
    history.cycle(state=3, raw=0, after_ready=False)

    # State encodings 0/1/2 stay quiet without a request and preserve credit
    # for the later ordinary recovery request.
    history.start()
    history.preload(1)
    history.cycle(state=0, after_ready=False)
    history.cycle(state=1, after_ready=False)
    history.cycle(ready=True, after_ready=True)
    recovery = packet(484)
    history.send(recovery, after_ready=False)
    history.cycle(raw=recovery[1], after_ready=False)
    history.cycle(raw=recovery[1], after_ready=False)
    return history.freeze()


@pytest.mark.scenario("SC-FLIT-EMPTY-ORDINARY")
@pytest.mark.reference_windows(empty_ordinary_windows())
async def test_state_three_empty_and_zero_payload_request(decoupled2_l_credit_planned_env):
    """Separate zero-word ordinary requests from UID-less empty flits."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    ordinary = [item for item in observations if item.send == "ordinary"]
    empty = [item for item in observations if item.send == "empty"]

    assert [item.request_uid for item in ordinary] == [480, 484]
    assert all(item.after.flit == 0 for item in ordinary)
    assert len(empty) == 4
    assert all(item.request_uid is None and item.after.flit == 0 for item in empty)


def quiet_windows():
    history = Windows()
    history.start()
    history.preload(2)
    first = packet(
        490,
        qos=10,
        addr=(1 << 47) | 5,
        rsvdc=8,
    )
    second = packet(
        491,
        qos=3,
        addr=6,
        rsvdc=1,
    )
    history.send(first, after_ready=True)
    for _ in range(3):
        history.cycle(
            ready=True,
            raw=first[1],
            after_ready=True,
        )
    history.send(second, after_ready=False)
    history.cycle(raw=second[1], after_ready=False)
    history.cycle(raw=second[1], after_ready=False)
    return history.freeze()


@pytest.mark.scenario("SC-FLIT-QUIET")
@pytest.mark.reference_windows(quiet_windows())
async def test_quiet_edges_preserve_then_recover(decoupled2_l_credit_planned_env):
    """Check quiet flitv/pending windows and both known raw payloads."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    first_index = next(
        index
        for index, item in enumerate(observations)
        if item.request_uid == 490 and item.accepted
    )
    second_index = next(
        index
        for index, item in enumerate(observations)
        if item.request_uid == 491 and item.accepted
    )
    first_word = observations[first_index].after.flit
    second_word = observations[second_index].after.flit

    between = observations[first_index + 1:second_index]
    assert len(between) == 3
    for item in between:
        assert item.phase == "edge"
        assert not item.accepted and not item.registered
        assert item.before.flitpend and item.after.flitpend
        assert item.before.flit == item.after.flit == first_word

    tail = observations[second_index + 1:]
    assert len(tail) == 2
    for item in tail:
        assert not item.accepted and not item.registered
        assert item.before.flitpend and item.after.flitpend
        assert item.before.flit == item.after.flit == second_word
    assert first_word != second_word


def credited_setup(history, uid):
    """Build one remaining credit, one completed UID and a known raw word."""
    history.preload(2)
    known = packet(
        uid,
        qos=5,
        addr=(1 << 47) | uid,
        rsvdc=9,
    )
    history.send(known, after_ready=True)
    history.cycle(
        ready=True,
        raw=known[1],
        after_ready=True,
    )
    return known[1]


def reset_and_release(history, before, *, raw=None):
    history.reset(True, before=before, raw=raw)
    history.cycle(
        pending=False,
        before=CLEARED,
        raw=raw,
        after_ready=False,
    )
    history.reset(False, before=CLEARED, raw=raw)


def async_reset_windows():
    history = Windows()

    history.start()
    history.cycle(after_ready=False)
    reset_and_release(history, (False, True, False))
    history.cycle(after_ready=False)

    history.start()
    word = credited_setup(history, 500)
    reset_and_release(history, (True, True, False), raw=word)
    history.cycle(raw=word, after_ready=False)
    return history.freeze()


@pytest.mark.scenario("SC-RESET-ASYNC")
@pytest.mark.reference_windows(async_reset_windows())
async def test_asynchronous_reset_idle_and_credited(decoupled2_l_credit_planned_env):
    """Compare idle/nonempty assert, held-edge and release snapshots."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    assertions = [
        item for item in observations if item.phase == "assert"
    ]
    held = [
        item
        for item in observations
        if item.phase == "edge" and item.before.reset
    ]
    releases = [
        item for item in observations if item.phase == "release"
    ]

    assert len(assertions) == 4
    assert [item.before.ready for item in assertions] == [
        False,
        False,
        False,
        True,
    ]
    assert assertions[-1].after.flit == assertions[-1].before.flit
    assert len(held) == 4
    assert len(releases) == 4
    for item in assertions + held + releases:
        assert not item.accepted and not item.registered
        assert not item.after.ready
        assert not item.after.flitpend
        assert not item.after.flitv


def recovery_windows():
    history = Windows()

    # No-credit arm: the released request remains blocked across two edges.
    history.start()
    old_word = credited_setup(history, 510)
    fresh = packet(511, qos=6, addr=511, rsvdc=6)
    reset_and_release(history, (True, True, False), raw=old_word)
    history.cycle(
        request=fresh[0],
        before=CLEARED,
        after_ready=False,
    )
    history.cycle(request=fresh[0], after_ready=False)
    history.reset(
        True,
        before=(False, True, False),
        raw=old_word,
        cancel=fresh[0].uid,
    )
    history.cycle(
        pending=False,
        before=CLEARED,
        raw=old_word,
        after_ready=False,
    )
    history.reset(False, before=CLEARED, raw=old_word)
    history.cycle(raw=old_word, after_ready=False)

    # Credit arm: credit on the first non-reset edge does not bypass; the
    # following edge accepts and registers the held request once.
    history.start()
    old_word = credited_setup(history, 512)
    fresh = packet(513, qos=7, addr=513, rsvdc=7)
    reset_and_release(history, (True, True, False), raw=old_word)
    history.cycle(
        credit=True,
        request=fresh[0],
        before=CLEARED,
        after_ready=True,
    )
    history.send(fresh, after_ready=False)
    history.cycle(raw=fresh[1], after_ready=False)
    history.cycle(raw=fresh[1], after_ready=False)

    # Control arm: no second reset; the retained credit sends a new identity.
    history.start()
    credited_setup(history, 514)
    fresh = packet(515, qos=8, addr=515, rsvdc=8)
    history.send(fresh, after_ready=False)
    history.cycle(raw=fresh[1], after_ready=False)
    history.cycle(raw=fresh[1], after_ready=False)
    return history.freeze()


@pytest.mark.scenario("SC-RESET-RECOVER")
@pytest.mark.reference_windows(recovery_windows())
async def test_reset_release_credit_and_recovery(decoupled2_l_credit_planned_env):
    """Check no-credit, first-credit and unreset control histories."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    accepted = [item.request_uid for item in observations if item.accepted]
    blocked = [
        item
        for item in observations
        if item.phase == "edge"
        and item.before.valid
        and not item.before.ready
    ]

    assert 511 not in accepted
    assert [uid for uid in accepted if uid in (513, 515)] == [513, 515]
    assert [item.request_uid for item in blocked].count(511) == 2
    credit_edge = next(
        item
        for item in observations
        if item.phase == "edge"
        and item.request_uid == 513
        and item.before.lcrdv
    )
    sent = next(
        item
        for item in observations
        if item.phase == "edge"
        and item.request_uid == 513
        and item.accepted
    )
    assert not credit_edge.accepted and not credit_edge.registered
    assert credit_edge.after.ready and not credit_edge.after.flitv
    assert sent.edge == credit_edge.edge + 1


def reset_ingress_windows():
    history = Windows()
    for pulse in (False, True):
        history.reset(True)
        history.cycle(
            credit=pulse,
            pending=False,
            before=CLEARED,
            after_ready=False,
        )
        history.cycle(
            pending=False,
            before=CLEARED,
            after_ready=False,
        )
        history.reset(False, before=CLEARED)

        probe, _ = packet(
            520 + int(pulse),
            qos=3,
            addr=0x201,
        )
        history.cycle(
            request=probe,
            before=CLEARED,
            after_ready=False,
        )
        history.cycle(request=probe, after_ready=False)
        history.cycle(request=probe, after_ready=False)
        history.reset(
            True,
            before=(False, True, False),
            cancel=probe.uid,
        )
        history.cycle(
            pending=False,
            before=CLEARED,
            after_ready=False,
        )
        history.reset(False, before=CLEARED)
        history.cycle()
    return history.freeze()


@pytest.mark.scenario("SC-RESET-INGRESS-DIAGNOSTIC")
@pytest.mark.reference_windows(reset_ingress_windows())
async def test_reset_held_credit_ingress_diagnostic(decoupled2_l_credit_planned_env):
    """Confirm a reset-held ingress pulse cannot fund a post-reset send."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    reset_edges = [
        item
        for item in observations
        if item.phase == "edge"
        and item.before.reset
        and item.before.state == 2
        and not item.before.valid
    ]
    assert any(item.before.lcrdv for item in reset_edges)
    assert all(not item.after.flitv and not item.after.ready for item in reset_edges)

    probes = [
        item
        for item in observations
        if item.phase == "edge"
        and item.request_uid in (520, 521)
    ]
    assert len(probes) == 6
    assert all(
        not item.accepted
        and not item.registered
        and not item.before.ready
        for item in probes
    )
