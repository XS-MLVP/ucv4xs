"""M01–M09: fixed candidate answers and synthetic checker controls; no pins.

See docs/spec/verification/bus_error_unit.md, “模型与性质自检对照”.
The numerical answers come from that table, not from the model or a DUT.
"""

from dataclasses import dataclass, replace

import pytest

from ..checker import CheckFailure
from ..env.ledger import cov
from ..transactions import Event, Frame, Request, Slot

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

FULL = 0xFFFF_FFFF_FFFF_FFFF
HIGH = 0xFFFF_0000_0000_0000
LOW = 0x0000_FFFF_FFFF_FFFF
E_MINUS, E_PLUS = cov.Phase.E_MINUS, cov.Phase.E_PLUS
COMB, NO_EDGE = cov.Phase.COMB, cov.Phase.NO_EDGE
ENABLE_GET = (4, 3, 7, 0x10, 0xFF, 0)
QUIET = ((0, 0),) * 4  # I-cache, D-cache, Uncache, L2, in physical order


def get_payload(address, source=0):
    return (4, 3, source, address, 0xFF, 0)


@dataclass(frozen=True)
class Vector:
    """Hand-assembled port values (data may include masked-off actual bits)."""

    payload: tuple = (4, 3, 0, 0, 0xFF, 0)
    data: int = 0
    mask: int = FULL
    valid: int = 0
    ready: int = 0
    d_opcode: int = 1
    reset: int = 0
    reports: tuple = QUIET
    irq: tuple = (0, 0)

    def fields(self):
        opcode, size, source, address, mask, data = self.payload
        result = {
            "reset": (self.reset, 1),
            "a.valid": (self.valid, 1), "a.ready": (self.ready, 1),
            "a.opcode": (opcode, 0xF), "a.size": (size, 0x3), "a.source": (source, 0x1F),
            "a.address": (address, 0x3FFF_FFFF), "a.mask": (mask, 0xFF), "a.data": (data, FULL),
            "d.valid": (self.valid, 1), "d.ready": (self.ready, 1),
            "d.opcode": (self.d_opcode, 0xF), "d.size": (size, 0x3), "d.source": (source, 0x1F),
            "d.data": (self.data & self.mask, self.mask),
            "irq_global": (self.irq[0], 1), "irq_local": (self.irq[1], 1),
        }
        for name, (valid, bits) in zip(("icache", "dcache", "uncache", "l2"), self.reports, strict=True):
            result[f"{name}.valid"] = (valid, 1)
            result[f"{name}.bits"] = (bits, LOW)
        return result

    def snapshot(self, where, tick):
        phase, epoch, edge, request = where
        return cov.Snapshot(phase, tick, epoch, edge, self.reset,
                            cov.A(self.valid, self.ready, *self.payload),
                            cov.D(self.valid, self.ready, self.d_opcode, self.payload[1],
                                  self.payload[2], self.data),
                            tuple(cov.Report(*report) for report in self.reports),
                            *self.irq, request=request)


def compare(ledger, sample, fields, where, *, fire=False, fault=None, mismatches=(), measured=None):
    """Check the real comparison entry point, then each physical ledger independently."""
    a_before, d_before = list(ledger.accepted), list(ledger.consumed)
    checks, failure = ledger.inspect(sample, fields, where, fire=fire)
    if fault is None:
        assert failure is None, str(failure)
    else:
        assert type(failure) is CheckFailure
        assert (failure.code, failure.field) == fault
        assert failure.snapshot is sample
        if fault == ("identity", "phase"):
            assert failure.snapshot.phase is E_PLUS and where[0] is E_MINUS
        else:
            assert failure.snapshot.phase is where[0]
    if fault is not None and fault[0] in ("identity", "duplicate_sample"):
        assert checks == ()  # rejected before port comparison or ledger updates
    else:
        assert {c.field for c in checks} == {*fields, "accept", "consume"}
        assert {c.field for c in checks if not c.matched} == set(mismatches)
        for result in checks:
            assert result.snapshot is sample
            assert result.mask == fields.get(result.field, (0, 1))[1]
    _, epoch, edge, request = where
    accept, consume = (fire, fire) if measured is None else measured
    assert ledger.accepted == a_before + ([(epoch, edge, request)] if accept else [])
    assert ledger.consumed == d_before + ([(epoch, edge, request)] if consume else [])


def observe(ledger, state, frame, where, tick, vector, *, fire=False, offline=False):
    expected = state.expected(frame, offline_write=offline)
    assert expected == vector.fields(), f"fixed fields at {where}"
    sample = vector.snapshot(where, tick)
    compare(ledger, sample, expected, where, fire=fire)
    return sample, expected


def reject_field(ledger, sample, fields, where, field, wrong, *, fire=False):
    if field == "d.data":
        wrong_sample = replace(sample, d=replace(sample.d, data=wrong))
    else:
        assert field in ("irq_global", "irq_local")
        wrong_sample = replace(sample, **{field: wrong})
    compare(ledger, wrong_sample, fields, where, fire=fire,
            fault=("field_mismatch", field), mismatches=(field,))


def unsettled(ledger, code, field, request=None):
    detail = "" if request is None else f" request={request}"
    with pytest.raises(CheckFailure, match=rf"^{code} {field}{detail}$") as error:
        ledger.require_settled()
    assert (error.value.code, error.value.field, error.value.snapshot) == (code, field, None)


@pytest.mark.parametrize("fault", ("default", "high", "opcode", "size", "source", "address", "phase"))
def test_m01_default_reply(bus_error_reference_model, bus_error_model_checker, fault):
    vector = Vector(ENABLE_GET, 0xF, valid=1, ready=1)
    ledger = bus_error_model_checker()
    ledger.offer(1, 1, ENABLE_GET)
    frame = Frame(Request(Slot.ENABLE, source=7), ready=True)
    where = (E_MINUS, 1, 1, 1)
    good, fields = observe(ledger, bus_error_reference_model, frame, where, 1, vector, fire=True)
    after = bus_error_reference_model.project(frame)
    assert after == bus_error_reference_model  # Get is non-destructive.
    observe(ledger, after, frame, (E_PLUS, 1, 1, 1), 2, vector)
    ledger.require_settled()
    assert ledger.accepted == ledger.consumed == [(1, 1, 1)]

    control = bus_error_model_checker()
    assert (control.offered, control.accepted, control.consumed) == ({}, [], [])
    control.offer(1, 1, ENABLE_GET)
    if fault == "address":
        sample = replace(good, a=replace(good.a, address=0x18))
        compare(control, sample, fields, where, fire=True, fault=("held_request", "a.payload"),
                mismatches=("a.address",))
    elif fault == "phase":
        compare(control, replace(good, phase=E_PLUS), fields, where, fire=True,
                fault=("identity", "phase"), measured=(False, False))
        unsettled(control, "unaccepted_offer", "accept", 1)
    else:
        attr, wrong = {"default": ("data", 0), "high": ("data", 0x8000_0000_0000_000F),
                       "opcode": ("opcode", 0), "size": ("size", 2), "source": ("source", 6)}[fault]
        compare(control, replace(good, d=replace(good.d, **{attr: wrong})), fields, where,
                fire=True, fault=("field_mismatch", f"d.{attr}"), mismatches=(f"d.{attr}",))


def wait_enable(ledger, state):
    req = Request(Slot.ENABLE, source=7)
    ledger.offer(1, 1, ENABLE_GET)
    for edge in (1, 2, 3):
        observe(ledger, state, Frame(req), (E_MINUS, 1, edge, 1), edge,
                Vector(ENABLE_GET, 0xF, valid=1))
        assert ledger.accepted == [] and ledger.consumed == []
    unsettled(ledger, "unaccepted_offer", "accept", 1)
    return req


@pytest.mark.parametrize("fault", ("a_ready", "d_valid", "wire_source_as_uid", "replayed_sample",
                                    "duplicate_accept", "duplicate_consume"))
def test_m02_wait_release_and_conservation(bus_error_reference_model, bus_error_model_checker, fault):
    ledger = bus_error_model_checker()
    req = wait_enable(ledger, bus_error_reference_model)
    ready = Frame(req, ready=True)
    vector = Vector(ENABLE_GET, 0xF, valid=1, ready=1)
    where = (E_MINUS, 1, 4, 1)
    release, fields = observe(ledger, bus_error_reference_model, ready, where, 4, vector, fire=True)
    observe(ledger, bus_error_reference_model, ready, (E_PLUS, 1, 4, 1), 5, vector)
    assert ledger.accepted == ledger.consumed == [(1, 4, 1)]
    ledger.offer(2, 1, ENABLE_GET)
    next_where = (E_MINUS, 1, 5, 2)
    second, _ = observe(ledger, bus_error_reference_model, ready, next_where, 6, vector, fire=True)
    for edge, tick in ((6, 7), (7, 8)):
        observe(ledger, bus_error_reference_model, Frame(), (E_MINUS, 1, edge, None), tick, Vector())
    assert ledger.accepted == ledger.consumed == [(1, 4, 1), (1, 5, 2)]
    ledger.require_settled()

    control = bus_error_model_checker()
    wait_enable(control, bus_error_reference_model)
    if fault == "a_ready":
        compare(control, replace(release, a=replace(release.a, ready=0)), fields, where,
                fire=True, fault=("zero_accept", "accept"), mismatches=("a.ready", "accept"),
                measured=(False, True))
        assert (control.offered[1].accepted, control.offered[1].consumed) == (None, (1, 4, 1))
        unsettled(control, "unaccepted_offer", "accept", 1)
    elif fault == "d_valid":
        compare(control, replace(release, d=replace(release.d, valid=0)), fields, where,
                fire=True, fault=("missing_consume", "consume"), mismatches=("d.valid", "consume"),
                measured=(True, False))
        assert (control.offered[1].accepted, control.offered[1].consumed) == ((1, 4, 1), None)
        unsettled(control, "unfinished_request", "consume", 1)
    else:
        compare(control, release, fields, where, fire=True)
        control.require_settled()
        if fault == "wire_source_as_uid":
            control.offer(2, 1, ENABLE_GET)
            compare(control, replace(second, request=7), fields, next_where, fire=True,
                    fault=("identity", "request"), measured=(False, False))
            unsettled(control, "unaccepted_offer", "accept", 2)
        elif fault == "replayed_sample":
            compare(control, release, fields, where, fire=True,
                    fault=("duplicate_sample", "tick/edge"), measured=(False, False))
            control.require_settled()
        else:
            # The same settled sequence cannot deliver again. Keep the replayed
            # payload and another edge fixed; only one physical ready bit changes.
            where = (E_MINUS, 1, 5, 1)
            quiet = replace(vector, ready=0)
            sample, wait_fields = observe(control, bus_error_reference_model, Frame(req), where, 6, quiet)
            control.require_settled()
            where = (E_MINUS, 1, 6, 1)
            sample = replace(sample, edge=6, tick=7)
            if fault == "duplicate_accept":
                compare(control, replace(sample, a=replace(sample.a, ready=1)), wait_fields, where,
                        fault=("duplicate_accept", "accept"), mismatches=("a.ready", "accept"),
                        measured=(True, False))
            else:
                compare(control, replace(sample, d=replace(sample.d, ready=1)), wait_fields, where,
                        fault=("duplicate_consume", "consume"), mismatches=("d.ready", "consume"),
                        measured=(False, True))
            assert (control.offered[1].accepted, control.offered[1].consumed) == ((1, 4, 1), (1, 4, 1))
            unsettled(control, "conservation", "accept/consume")


@pytest.mark.parametrize("fault", ("zero_is_empty", "zero_locks", "early_new_value", "stale_release"))
def test_m03_icache_zero_and_live_wait(bus_error_reference_model, bus_error_model_checker, fault):
    old, new = 0x1234_5678_9ABC, 0xA1B2_C3D4_E5F6
    first = Frame(event=Event("icache", old), select=Slot.VALUE)
    initial = bus_error_reference_model.project(first)
    assert (initial.cause, initial.value, initial.accrued, initial.known) == (0, old, 1, 0x3F)
    initial = initial.project(Frame())  # edge 2 is quiet
    req = Request(Slot.VALUE, source=11)
    held, release = Frame(req, event=Event("icache", new)), Frame(req, ready=True)
    projected = initial.project(held)
    assert (projected.cause, projected.value, projected.accrued, projected.known) == (0, new, 1, 0x3F)

    def trace(ledger, mutation=None):
        vector = Vector(get_payload(0x08), old, reports=((1, old), *QUIET[1:]))
        params = (E_PLUS, 1, 1, None), 1, vector
        if mutation == "zero_is_empty":
            where, tick, answer = params
            reject_field(ledger, answer.snapshot(where, tick), answer.fields(), where, "d.data", 0)
            return
        observe(ledger, initial, first, *params)
        observe(ledger, initial, Frame(select=Slot.VALUE), (E_MINUS, 1, 2, None), 2,
                replace(vector, reports=QUIET))
        payload = get_payload(0x08, 11)
        ledger.offer(1, 1, payload)
        pre = Vector(payload, old, valid=1, reports=((1, new), *QUIET[1:]))
        post = replace(pre, data=new)
        run = ((initial, held, (E_MINUS, 1, 3, 1), 3, pre, False, "early_new_value", new),
               (projected, held, (E_PLUS, 1, 3, 1), 4, post, False, "zero_locks", old),
               (projected, release, (E_MINUS, 1, 4, 1), 5, replace(post, ready=1, reports=QUIET),
                True, "stale_release", old))
        for state, frame, where, tick, answer, fire, kind, wrong in run:
            if mutation == kind:
                reject_field(ledger, answer.snapshot(where, tick), answer.fields(), where,
                             "d.data", wrong, fire=fire)
                return
            observe(ledger, state, frame, where, tick, answer, fire=fire)
        ledger.require_settled()
        assert ledger.accepted == ledger.consumed == [(1, 4, 1)]

    trace(bus_error_model_checker())
    trace(bus_error_model_checker(), fault)


@pytest.mark.parametrize(("slot", "address", "before", "after", "wrong"), (
    (Slot.CAUSE, 0x00, 1, 1, 3),
    (Slot.VALUE, 0x08, 0x1020_3040_5060, 0x1020_3040_5060, 0xF1E2_D3C4_B5A6),
    (Slot.ACCRUED, 0x20, 2, 0xA, 2),
), ids=("locked_cause", "locked_value", "raw_accrued"))
def test_m04_locked_record_keeps_raw_accrued(bus_error_reference_model, bus_error_model_checker, slot, address,
                                             before, after, wrong):
    old = bus_error_reference_model.project(Frame(event=Event("dcache", 0x1020_3040_5060))).project(Frame())
    assert (old.cause, old.value, old.known, old.accrued, old.enable) == (1, 0x1020_3040_5060, 0x3F, 2, 0xF)
    report = 0xF1E2_D3C4_B5A6
    frame = Frame(event=Event("l2", report), select=slot)
    state = old.project(frame)
    assert state == replace(old, accrued=0xA)
    ledger = bus_error_model_checker()
    pre = Vector(get_payload(address), before, reports=(*QUIET[:3], (1, report)))
    post = replace(pre, data=after)
    where = (E_PLUS, 1, 3, None)
    observe(ledger, old, frame, (E_MINUS, 1, 3, None), 3, pre)
    sample, fields = observe(ledger, state, frame, where, 4, post)
    ledger.require_settled()
    control = bus_error_model_checker()
    observe(control, old, frame, (E_MINUS, 1, 3, None), 3, pre)
    reject_field(control, sample, fields, where, "d.data", wrong)
    control.require_settled()


@pytest.mark.parametrize(("slot", "address", "before", "default"), (
    (Slot.CAUSE, 0x00, 2, 0),
    (Slot.ENABLE, 0x10, 5, 0xF),
    (Slot.GLOBAL_MASK, 0x18, 4, 0),
    (Slot.ACCRUED, 0x20, 6, 0),
    (Slot.LOCAL_MASK, 0x28, 2, 0),
), ids=("cause", "enable", "global_mask", "accrued", "local_mask"))
def test_m05_no_edge_defaults(bus_error_reference_model, bus_error_model_checker, slot, address, before, default):
    old = replace(bus_error_reference_model, cause=2, value=0x1122_3344_5566, known=0x3F,
                  enable=5, global_mask=4, accrued=6, local_mask=2)
    asserted = old.reset_defaults()  # no project() or edge at assertion
    assert asserted == replace(bus_error_reference_model, cause=0, enable=0xF, global_mask=0,
                               accrued=0, local_mask=0, value=0x1122_3344_5566, known=0x3F)
    idle, reset_high = Frame(select=slot), Frame(reset=True, select=slot)
    pre = Vector(get_payload(address), before, irq=(1, 1))
    post = replace(pre, data=default, reset=1, irq=(0, 0))
    before_id, after_id = (COMB, 1, 3, None), (NO_EDGE, 2, 3, None)
    ledger = bus_error_model_checker()
    observe(ledger, old, idle, before_id, 10, pre)
    sample, fields = observe(ledger, asserted, reset_high, after_id, 11, post)
    observe(ledger, asserted, reset_high, (E_MINUS, 2, 4, None), 12, post)
    held = asserted.project(reset_high)
    assert held == asserted
    observe(ledger, held, reset_high, (E_PLUS, 2, 4, None), 13, post)
    observe(ledger, held, idle, (NO_EDGE, 2, 4, None), 14, replace(post, reset=0))
    ledger.require_settled()
    assert (ledger.offered, ledger.accepted, ledger.consumed) == ({}, [], [])

    control = bus_error_model_checker()
    observe(control, old, idle, before_id, 10, pre)
    reject_field(control, sample, fields, after_id, "d.data", before)
    control.require_settled()


@pytest.mark.parametrize("fault", ("cleared_value", "false_identity", "late_recovery"))
def test_m05_no_edge_value_and_first_edge(bus_error_reference_model, bus_error_model_checker, fault):
    old_value, new_value = 0x1122_3344_5566, 0x7788_99AA_BBCC
    old = replace(bus_error_reference_model, cause=2, value=old_value, known=0x3F,
                  enable=5, global_mask=4, accrued=6, local_mask=2)
    asserted = old.reset_defaults()
    reset_high = Frame(reset=True, select=Slot.VALUE)
    idle = Frame(select=Slot.VALUE)
    quiet = Vector(get_payload(0x08), old_value)
    high = replace(quiet, reset=1)
    report = Frame(event=Event("uncache", new_value), select=Slot.VALUE)
    pre = replace(quiet, reports=(*QUIET[:2], (1, new_value), QUIET[3]))
    post = replace(pre, data=new_value)
    held = asserted.project(reset_high)
    assert held == asserted and (held.value, held.known) == (old_value, 0x3F)
    # Release is a query of the same state; the first physical edge is the next project.
    resumed = held.project(report)
    assert (resumed.cause, resumed.accrued, resumed.value, resumed.known) == (2, 4, new_value, 0x3F)
    samples = (
        (old, idle, (COMB, 1, 3, None), 10, replace(quiet, irq=(1, 1))),
        (asserted, reset_high, (NO_EDGE, 2, 3, None), 11, high),
        (asserted, reset_high, (E_MINUS, 2, 4, None), 12, high),
        (held, reset_high, (E_PLUS, 2, 4, None), 13, high),
        (held, reset_high, (COMB, 2, 4, None), 14, high),
        (held, idle, (NO_EDGE, 2, 4, None), 15, quiet),
        (held, report, (E_MINUS, 2, 5, None), 16, pre),
        (resumed, report, (E_PLUS, 2, 5, None), 17, post),
    )
    ledger = bus_error_model_checker()
    for params in samples:
        observe(ledger, *params)
    ledger.require_settled()
    assert (ledger.offered, ledger.accepted, ledger.consumed) == ({}, [], [])

    control = bus_error_model_checker()
    target = 7 if fault == "late_recovery" else 1
    for params in samples[:target]:
        observe(control, *params)
    _, _, where, tick, answer = samples[target]
    sample = answer.snapshot(where, tick)
    if fault == "false_identity":
        compare(control, replace(sample, request=1), answer.fields(), where,
                fault=("identity", "request"))
    else:
        reject_field(control, sample, answer.fields(), where, "d.data",
                     old_value if fault == "late_recovery" else 0)
    control.require_settled()
    assert (control.offered, control.accepted, control.consumed) == ({}, [], [])


def test_m06_unknown_low_bits_and_fixed_high(bus_error_reference_model, bus_error_model_checker):
    value = 0x0123_4567_89AB
    alternative = 0xFEDC_BA98_7654
    state = bus_error_reference_model.reset_defaults()
    assert state.known == 0
    assert state.read(Slot.VALUE) == (0, HIGH)
    idle = Frame(select=Slot.VALUE)
    high = Frame(reset=True, select=Slot.VALUE)
    payload = get_payload(0x08)
    req = Frame(Request(Slot.VALUE), ready=True)
    samples = (
        (bus_error_reference_model, idle, (COMB, 1, 0, None), 1, Vector(payload, value, HIGH)),
        (state, high, (NO_EDGE, 2, 0, None), 2, Vector(payload, alternative, HIGH, reset=1)),
        (state, idle, (NO_EDGE, 2, 0, None), 3, Vector(payload, value, HIGH)),
        (state, req, (E_MINUS, 2, 1, 1), 4, Vector(payload, value, HIGH, valid=1, ready=1)),
    )
    for raw in (value, alternative):
        ledger = bus_error_model_checker()
        for model, frame, where, tick, vector in samples[:-1]:
            observe(ledger, model, frame, where, tick, replace(vector, data=raw))
        ledger.offer(1, 2, payload)
        model, frame, where, tick, vector = samples[-1]
        good, fields = observe(ledger, model, frame, where, tick, replace(vector, data=raw), fire=True)
        ledger.require_settled()
        assert ledger.accepted == ledger.consumed == [(2, 1, 1)]
        if raw == value:
            control = bus_error_model_checker()
            for prior, plan, identity, seq, answer in samples[:-1]:
                observe(control, prior, plan, identity, seq, replace(answer, data=value))
            control.offer(1, 2, payload)
            reject_field(control, good, fields, where, "d.data", value ^ (1 << 48), fire=True)
            control.require_settled()


def test_m06_partially_known_lanes_keep_provenance(bus_error_reference_model, bus_error_model_checker):
    raw = 0x1122_3344_5566
    mask = 0xFFFF_00FF_0000_00FF  # lane 0 at [7:0], lane 4 at [39:32], and high zeroes
    value = 0x0000_0022_0000_0066
    old = replace(bus_error_reference_model, value=raw, known=0x11)
    asserted = old.reset_defaults()
    assert (asserted.value, asserted.known) == (raw, 0x11)
    assert asserted.read(Slot.VALUE) == (value, mask)
    payload = get_payload(0x08)
    high = Frame(reset=True, select=Slot.VALUE)
    before, after = (COMB, 1, 0, None), (NO_EDGE, 2, 0, None)
    vector = Vector(payload, raw, mask)
    for bits in (raw, raw ^ (1 << 8)):
        ledger = bus_error_model_checker()
        observe(ledger, old, Frame(select=Slot.VALUE), before, 1, vector)
        good, fields = observe(ledger, asserted, high, after, 2, replace(vector, data=bits, reset=1))
        assert fields["d.data"] == (value, mask)
        ledger.require_settled()
    control = bus_error_model_checker()
    observe(control, old, Frame(select=Slot.VALUE), before, 1, vector)
    # Use the unmodified vector for this pair: only lane 4 differs.
    reject_field(control, replace(good, d=replace(good.d, data=raw)), fields, after,
                 "d.data", raw ^ (1 << 32))
    control.require_settled()


@pytest.mark.parametrize(("source", "reports", "accrued", "irq"), (
    ("dcache", ((0, 0), (1, 0x1020_3040_5060), (0, 0), (0, 0)), 2, (1, 0)),
    ("uncache", ((0, 0), (0, 0), (1, 0x1020_3040_5060), (0, 0)), 4, (0, 1)),
), ids=("global_only", "local_only"))
@pytest.mark.parametrize("fault", ("raw_bypass", "late_irq", "shared_mask"))
def test_m07_asymmetric_irq(bus_error_reference_model, bus_error_model_checker, source, reports, accrued, irq, fault):
    state = bus_error_reference_model.project(Frame(Request(Slot.GLOBAL_MASK, write_data=2), ready=True),
                                    offline_write=True)
    state = state.project(Frame(Request(Slot.LOCAL_MASK, write_data=4), ready=True), offline_write=True)
    assert state == replace(bus_error_reference_model, global_mask=2, local_mask=4, accrued=0)
    report = Frame(event=Event(source, 0x1020_3040_5060), select=Slot.ACCRUED)
    after = state.project(report)
    payload = get_payload(0x20)
    pre = Vector(payload, 0, reports=reports)
    post = replace(pre, data=accrued, irq=irq)
    assert after.read(Slot.ACCRUED) == (accrued, FULL)
    assert after.read(Slot.GLOBAL_MASK) == (2, FULL)
    assert after.read(Slot.LOCAL_MASK) == (4, FULL)
    e_minus, e_plus = (E_MINUS, 1, 3, None), (E_PLUS, 1, 3, None)
    quiet = Frame(select=Slot.ACCRUED)
    ledger = bus_error_model_checker()
    observe(ledger, state, report, e_minus, 1, pre)
    sample, fields = observe(ledger, after, report, e_plus, 2, post)
    observe(ledger, after.project(quiet), quiet, (E_PLUS, 1, 4, None), 3, replace(post, reports=QUIET))
    ledger.require_settled()

    control = bus_error_model_checker()
    active, inactive = ("irq_global", "irq_local") if irq == (1, 0) else ("irq_local", "irq_global")
    if fault == "raw_bypass":
        reject_field(control, pre.snapshot(e_minus, 1), pre.fields(), e_minus, active, 1)
    else:
        observe(control, state, report, e_minus, 1, pre)
        field, wrong = (active, 0) if fault == "late_irq" else (inactive, 1)
        reject_field(control, sample, fields, e_plus, field, wrong)
    control.require_settled()


@pytest.mark.parametrize("fault", ("project_default", "expected_default", "reset_high", "write_report",
                                    "early_wait", "write_bypass", "high_bits"))
def test_m08_offline_write_domain(bus_error_reference_model, bus_error_model_checker, fault):
    old_value, write_data = 0x1122_3344_5566, 0xCAFE_9988_7766_5544
    old = replace(bus_error_reference_model, value=old_value, known=0x3F)
    req = Request(Slot.VALUE, source=21, write_data=write_data)
    held, released = Frame(req), Frame(req, ready=True)
    waiting = old.project(held, offline_write=True)
    written = waiting.project(released, offline_write=True)
    assert waiting == old
    assert written == replace(old, value=0x9988_7766_5544, known=0x3F)
    # A full-lane write must establish provenance, not just preserve existing known flags.
    established = bus_error_reference_model.project(released, offline_write=True)
    assert (established.known, established.read(Slot.VALUE)) == (0x3F, (0x9988_7766_5544, FULL))
    payload = (0, 3, 21, 0x08, 0xFF, write_data)
    stall = Vector(payload, old_value, valid=1, d_opcode=0)
    go = replace(stall, ready=1)
    samples = (
        (old, held, (E_MINUS, 1, 1, 1), 1, stall, False),
        (waiting, held, (E_PLUS, 1, 1, 1), 2, stall, False),
        (waiting, released, (E_MINUS, 1, 2, 1), 3, go, True),
        (written, released, (E_PLUS, 1, 2, 1), 4, replace(go, data=0x9988_7766_5544), False),
    )
    ledger = bus_error_model_checker()
    ledger.offer(1, 1, payload)
    for state, frame, where, tick, vector, fire in samples:
        observe(ledger, state, frame, where, tick, vector, fire=fire, offline=True)
    ledger.require_settled()
    assert ledger.accepted == ledger.consumed == [(1, 2, 1)]

    if fault in ("project_default", "expected_default"):
        entry = old.project if fault == "project_default" else old.expected
        with pytest.raises(ValueError, match=r"^candidate write is supported only with offline_write=True$"):
            entry(released)
        assert old.read(Slot.VALUE) == (old_value, FULL)
    elif fault == "reset_high":
        with pytest.raises(ValueError, match=r"^reset window permits only inactive bus and reports$"):
            replace(released, reset=True)
    elif fault == "write_report":
        event = Event("icache", 0x1234_5678_9ABC)
        with pytest.raises(ValueError, match=r"^simultaneous write and report requires admission evidence$"):
            replace(released, event=event)
    else:
        control = bus_error_model_checker()
        control.offer(1, 1, payload)
        target, wrong = {"early_wait": (1, 0x9988_7766_5544),
                         "write_bypass": (2, 0x9988_7766_5544), "high_bits": (3, write_data)}[fault]
        for state, frame, where, tick, vector, fire in samples[:target]:
            observe(control, state, frame, where, tick, vector, fire=fire, offline=True)
        _, _, where, tick, answer, fire = samples[target]
        reject_field(control, answer.snapshot(where, tick), answer.fields(), where, "d.data", wrong, fire=fire)
        if fault == "early_wait":
            unsettled(control, "unaccepted_offer", "accept", 1)
        else:
            control.require_settled()


def test_m09_disabled_source_still_accrues(bus_error_reference_model, bus_error_model_checker):
    bits = 0x0A1B_2C3D_4E5F
    req = Request(Slot.ENABLE, write_data=0xE)
    disabled = bus_error_reference_model.project(Frame(req, ready=True), offline_write=True)
    assert disabled == replace(bus_error_reference_model, enable=0xE)
    reports = ((1, bits), *QUIET[1:])
    for before, known, value, mask, enable, edge in (
        (disabled, 0, 0, HIGH, 0xE, 2),
        (bus_error_reference_model, 0x3F, 0x0A1B_2C3D_4E5F, FULL, 0xF, 1),
    ):
        report = Frame(event=Event("icache", bits), select=Slot.ACCRUED)
        after = before.project(report)
        assert (after.cause, after.accrued, after.enable, after.known) == (0, 1, enable, known)
        assert after.read(Slot.VALUE) == (value, mask)  # compare exact mask, even if data is unknown
        ledger = bus_error_model_checker()
        pre = Vector(get_payload(0x20), 0, reports=reports)
        post = replace(pre, data=1)
        e_minus, e_plus = (E_MINUS, 1, edge, None), (E_PLUS, 1, edge, None)
        observe(ledger, before, report, e_minus, 1, pre)
        sample, fields = observe(ledger, after, report, e_plus, 2, post)
        ledger.require_settled()

        # Replay the report with the same VALUE selection through both phases.
        value_frame = replace(report, select=Slot.VALUE)
        answer = Vector(get_payload(0x08), value, mask, reports=reports)
        value_pre = replace(answer, data=0, mask=HIGH)
        value_ledger = bus_error_model_checker()
        observe(value_ledger, before, value_frame, e_minus, 1, value_pre)
        value_sample, value_fields = observe(value_ledger, after, value_frame, e_plus, 2, answer)
        value_ledger.require_settled()

        control = bus_error_model_checker()
        if enable == 0xE:
            observe(control, before, report, e_minus, 1, pre)
            reject_field(control, sample, fields, e_plus, "d.data", 0)
        else:
            observe(control, before, value_frame, e_minus, 1, value_pre)
            reject_field(control, value_sample, value_fields, e_plus, "d.data", 0)
        control.require_settled()
