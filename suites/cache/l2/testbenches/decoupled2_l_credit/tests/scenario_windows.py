"""Finite scenario construction and receipt checks over the public CreditAgent API."""

from dataclasses import dataclass

from suites.cache.l2.testbenches.decoupled2_l_credit.model import PlannedWindow, WindowEvents
from suites.cache.l2.testbenches.decoupled2_l_credit.transactions import CycleStimulus, Request, RequestLedger, WindowExpectation


# Physical offsets from the design specification's port table. Only the
# producer field values and UIDs are independent of the RTL-derived mapping.
FLIT_LSB = {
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


def packet(uid, **fields):
    """Freeze a fully specified port vector and its candidate 162-bit word."""
    mapping = dict.fromkeys(FLIT_LSB, 0) | fields
    request = Request.from_mapping(uid, mapping)
    word = sum(value << FLIT_LSB[name] for name, value in mapping.items())
    return request, word


@dataclass(frozen=True)
class Characterization(WindowExpectation):
    before_controls: tuple[bool, bool, bool] | None = None
    after_ready: bool | None = None


class Windows:
    """Index explicit scenarios without computing credit or send permission."""

    def __init__(self):
        self.edge = 0
        self.windows = []

    def reset(self, asserted, *, raw=None, before=None, cancel=None):
        self.windows.append(PlannedWindow(
            "assert" if asserted else "release", self.edge,
            Characterization(False, False, False, raw, before_controls=before),
            cancel_uid=cancel,
        ))

    def start(self, *, state=2, reset_credit=False):
        self.reset(True)
        self.cycle(state=state, credit=reset_credit, pending=False, after_ready=False)
        self.reset(False, before=(False, False, False))

    def cycle(
        self, *, state=2, credit=False, ready=False, pending=True,
        request=None, registered=False, raw=None, before=None, after_ready=None,
    ):
        self.edge += 1
        stimulus = CycleStimulus(state, credit, request)
        expected = Characterization(ready, pending, registered, raw, before, after_ready)
        disposition = "none" if request is None else "accept" if ready else "hold"
        self.windows.append(PlannedWindow("edge", self.edge, expected, stimulus, disposition))

    def send(self, request_word, *, state=2, credit=False, after_ready=None):
        request, word = request_word
        self.cycle(
            state=state, credit=credit, ready=True, request=request,
            registered=True, raw=word, after_ready=after_ready,
        )

    def empty(self, *, credit=False, after_ready=None):
        self.cycle(state=3, credit=credit, ready=True, registered=True, raw=0, after_ready=after_ready)

    def preload(self, count):
        for index in range(count):
            self.cycle(credit=True, ready=index > 0)

    def freeze(self):
        return tuple(self.windows)


def controls(sample):
    return sample.ready, sample.flitpend, sample.flitv


async def run_windows(planned_env, *, observe_startup=False):
    """Check each first window, then reconcile sampled receipts and actual completions."""
    plan, env = planned_env
    observations = []
    async with env:
        if observe_startup:
            startup = await env.sample_idle_before_reset()
            assert (startup.reset, startup.state, startup.lcrdv, startup.valid) == (False, 0, False, False)
            print("Startup rising edge sampled with reset, state, lcrdv and valid low")
        for window in plan.windows:
            expected = window.characterization
            try:
                if window.phase == "edge":
                    actual = await env.cycle(window.stimulus, expected=expected)
                else:
                    actual = await env.set_reset(window.phase == "assert", expected=expected)
            except AssertionError as error:
                error.add_note(f"First failed comparison: {window.phase} at edge {window.edge}")
                raise
            where = f"{actual.phase} at edge {actual.edge}, UID {actual.request_uid}"
            if expected.before_controls is not None:
                assert controls(actual.before) == expected.before_controls, where
            if window.phase != "edge" and expected.flit is not None:
                assert actual.before.flit == expected.flit, where
            if expected.after_ready is not None:
                assert actual.after.ready == expected.after_ready, where
            expected_send = "none"
            if expected.valid:
                expected_send = "ordinary" if window.offer == "accept" else "empty"
            assert actual.send == expected_send, where
            observations.append(actual)
        ledger = env.finish()

    receipts = []
    pending = None
    for actual in observations:
        uid = actual.request_uid
        cancelled = None
        if actual.offered:
            pending = None if actual.accepted else uid
        if actual.phase == "assert" and pending is not None:
            if actual.before.valid and uid == pending and pending in ledger.cancelled:
                cancelled = pending
            pending = None
        completed = actual.accepted and actual.registered and uid in ledger.completed
        receipts.append(WindowEvents(
            phase=actual.phase,
            edge=actual.edge,
            credit_pulse=actual.before.lcrdv if actual.phase == "edge" else None,
            offered_uid=uid if actual.offered else None,
            accepted_uid=uid if actual.accepted else None,
            completed_uid=uid if completed else None,
            cancelled_uid=cancelled,
        ))
    plan.reconcile(receipts)

    def uids(event_field):
        return frozenset(
            uid for event in plan.expected_events
            if (uid := getattr(event, event_field)) is not None
        )

    assert ledger == RequestLedger(
        uids("offered_uid"), uids("accepted_uid"), uids("completed_uid"), uids("cancelled_uid"),
    )
    print("phase:edge rdy/pend/flitv pre>post state:credit offered/accepted/completed/cancelled send")
    for actual, receipt in zip(observations, receipts, strict=True):
        pre = "".join(str(int(bit)) for bit in controls(actual.before))
        post = "".join(str(int(bit)) for bit in controls(actual.after))
        credit = "-" if receipt.credit_pulse is None else str(int(receipt.credit_pulse))
        ids = "/".join(
            "-" if uid is None else str(uid)
            for uid in (receipt.offered_uid, receipt.accepted_uid, receipt.completed_uid, receipt.cancelled_uid)
        )
        word = f" {actual.after.flit:#043x}" if actual.registered else ""
        print(f"{actual.phase}:{actual.edge} {pre}>{post} {actual.before.state}:{credit} {ids} {actual.send}{word}")
    print(f"local {ledger!r}")
    return tuple(observations)
