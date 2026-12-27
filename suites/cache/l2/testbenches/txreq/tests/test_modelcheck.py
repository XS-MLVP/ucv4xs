"""Frozen leaf-candidate controls from the TXREQ verification spec, stage 10.

The fixed answers and UID histories are independent of model and DUT outputs.
Field, address, pressure and reset examples apply to the inferred DefaultConfig
leaf contract. Producer permission, CHI/SAM legality and system completion
remain OPEN.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txreq.coverage import Slot, Source
from suites.cache.l2.testbenches.txreq.model import leaf_request
from suites.cache.l2.testbenches.txreq.transactions import IDLE_SLOTS, Cancellation, Cycle, RequestStatus, Uid

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# The stage 10 table names the frozen field sample from test_envcheck.py.
_MSHR_BITS = {
    "qos": 3, "tgtID": 2, "txnID": 0x831, "opcode": 1, "size": 6, "addr": 0x40,
    "likelyshared": 0, "allowRetry": 1, "order": 2, "pCrdType": 0,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 0,
    "memAttr_ewa": 0, "snpAttr": 0, "expCompAck": 1,
}
_MSHR_HEAD = {
    "qos": 3, "txnID": 0x831, "returnNID": 0, "stashNIDValid": 0,
    "returnTxnID": 0, "opcode": 1, "addr": 0x180, "ns": 0, "likelyshared": 0,
    "allowRetry": 1, "order": 2, "pCrdType": 0, "memAttr_allocate": 1,
    "memAttr_cacheable": 1, "memAttr_device": 0, "memAttr_ewa": 0,
    "snpAttr": 0, "lpIDWithPadding": 0, "snoopMe": 0, "expCompAck": 1,
    "tagOp": 0, "traceTag": 0, "mpam_perfMonGroup": 0, "mpam_partID": 0,
    "mpam_mpamNS": 0, "rsvdc": 0,
}
_PIPE_BITS = {
    name: value for name, value in _MSHR_BITS.items()
    if name not in {"qos", "size", "order", "snpAttr"}
}
_PIPE_BITS.update(srcID=3, txnID=0x341)
_PIPE_HEAD = dict(_MSHR_HEAD, txnID=0x341, qos=14, order=0, snpAttr=1)


def _mshr(sequence=0, *, generation=1, **bits):
    return leaf_request(
        Uid(generation, Source.MSHR, sequence),
        dict(_MSHR_BITS, txnID=0x831 + sequence) | bits,
    )


def _pipe(sequence=0, **bits):
    return leaf_request(
        Uid(1, Source.PIPE, sequence),
        dict(_PIPE_BITS, txnID=0x341 + sequence) | bits,
    )


def _compare(point, expected, prediction):
    assert prediction == expected, f"{point}: expected {expected!r}, got {prediction!r}"


def _start(model):
    assert model.outstanding == ()
    assert model.pending_mshr is None
    assert model.offered == model.cancelled == model.unqualified == {}
    assert model.accepted == model.pipe_candidates == model.delivered == {}
    model.require_finished()
    model.apply_window(Cycle(reset=True), before_edge=1)
    model.apply_window(Cycle(), before_edge=1)


def _admission(frame):
    return frame.expected_block, frame.expected_mshr_ready, frame.pipe_enqueue, frame.mshr_accept


def test_frozen_fields_distinguish_source_profile_and_attribute_wiring():
    pipe, mshr = _pipe(), _mshr()
    _compare("pipe fields", _PIPE_HEAD, pipe.expected.at_slice(2))
    _compare("MSHR fields", _MSHR_HEAD, mshr.expected.at_slice(2))

    wrong_source = dict(_MSHR_HEAD, qos=14, order=0, snpAttr=1)
    wrong_attributes = dict(
        _MSHR_HEAD,
        memAttr_cacheable=mshr.bits["memAttr_device"],
        memAttr_device=mshr.bits["memAttr_cacheable"],
    )
    for prediction in (wrong_source, wrong_attributes):
        with pytest.raises(AssertionError, match=r"^MSHR fields:"):
            _compare("MSHR fields", _MSHR_HEAD, prediction)


def test_frozen_address_coordinates_distinguish_truncation():
    # Literal rows from the verification spec's frozen-address table.
    vectors = (
        (0x000000000000, 0, 0x000000000000),
        (0x000000000001, 0, 0x000000000001),
        (0x000000000020, 0, 0x000000000020),
        (0x000000000020, 1, 0x000000000060),
        (0x000000000040, 0, 0x000000000100),
        (0x000000000040, 1, 0x000000000140),
        (0x000000000040, 2, 0x000000000180),
        (0x000000000040, 3, 0x0000000001C0),
        (0x200000000000, 0, 0x800000000000),
        (0x200000000000, 3, 0x8000000000C0),
        (0x00000000003F, 3, 0x0000000000FF),
        (0x400000000040, 2, 0x000000000180),
        (0x800000000040, 2, 0x000000000180),
        (0xC00000000040, 2, 0x000000000180),
        (0x000000000000, 2, 0x000000000080),
    )
    for addr, slice_id, expected in vectors:
        for request in (_mshr(addr=addr), _pipe(addr=addr)):
            point = f"{request.uid.source.value} out.addr for {addr:#014x} at slice {slice_id}"
            _compare(point, expected, request.expected.at_slice(slice_id)["addr"])

    # The wrong rule clips the original input to 45 bits before projection.
    input_addr = 0x200000000000
    truncated = _mshr(addr=input_addr & ((1 << 45) - 1)).expected.at_slice(3)
    with pytest.raises(AssertionError, match=r"^mshr out\.addr for 0x200000000000 at slice 3:"):
        _compare("mshr out.addr for 0x200000000000 at slice 3", 0x8000000000C0, truncated["addr"])


def test_stalled_head_uses_driven_slice(txreq_model):
    model = txreq_model
    _start(model)
    request = _mshr()
    launch = model.plan(Cycle(mshr=request, slice_id=2))
    _compare("launch admission", (False, True, False, True), _admission(launch))
    _compare("launch old head", None, model.freeze_head(launch))
    _compare("launch next head", _MSHR_HEAD, model.freeze_next_head(launch, None))
    assert model.advance(launch, edge=1) is None

    # A stable hold is the control for a change in the driven slice without an edge.
    hold = model.plan(Cycle(slice_id=2))
    _compare("held head", _MSHR_HEAD, model.freeze_head(hold))
    change = replace(hold, slice_id=3)
    at_slice_3 = dict(_MSHR_HEAD, addr=0x1C0)
    _compare("held head at slice 3", at_slice_3, model.freeze_head(change))
    with pytest.raises(AssertionError, match=r"^held head at slice 3:"):
        _compare("held head at slice 3", at_slice_3, _MSHR_HEAD)
    assert model.delivery_due(change) is None
    assert model.outstanding == (request.uid,)

    service = replace(change, ready=True)
    _compare("service address and fields", at_slice_3, model.freeze_head(service))
    assert model.advance(service, edge=2) == request.uid
    model.require_finished()


def test_fill15_reservation_and_full_pre_edge_capacity(txreq_model):
    model = txreq_model
    _start(model)
    requests = [_mshr(sequence) for sequence in range(16)]
    for edge, request in enumerate(requests[:15], start=1):
        fill = model.plan(Cycle(mshr=request, slice_id=2))
        _compare(f"FILL15 acceptance at edge {edge}", (False, True, False, True), _admission(fill))
        assert model.advance(fill, edge=edge) is None
    assert model.outstanding == tuple(request.uid for request in requests[:15])

    offer = Cycle(mshr=requests[15], slice_id=2)
    _compare("FILL15 invalid slot1", (True, False, False, False), _admission(model.plan(offer)))
    nonmatching = (Slot(True, False, 0), *IDLE_SLOTS[1:])
    fill16 = model.plan(replace(offer, slots=nonmatching))
    _compare("FILL15 valid nonmatching slot1", (False, True, False, True), _admission(fill16))
    with pytest.raises(AssertionError, match=r"^FILL15 valid nonmatching slot1:"):
        # Always reserving one entry would give the invalid-slot prediction.
        _compare("FILL15 valid nonmatching slot1", (False, True, False, True),
                 (True, False, False, False))
    assert model.advance(fill16, edge=16) is None
    assert model.accepted == {request.uid: edge for edge, request in enumerate(requests, start=1)}

    probe = _pipe()
    full = model.plan(Cycle(pipe=probe, ready=True, slice_id=2, slots=nonmatching))
    _compare("full edge admission", (True, False, False, False), _admission(full))
    with pytest.raises(AssertionError, match=r"^full edge admission:"):
        _compare("full edge admission", (True, False, False, False),
                 _admission(replace(full, pipe_enqueue=True)))
    # A caller can also supply explicit ingress predictions. The model must
    # reject same-edge slot reuse before it commits either event.
    with pytest.raises(ValueError, match="^TXREQ cannot use a same-edge release"):
        model.advance(replace(full, pipe_enqueue=True), edge=17)
    assert model.outstanding == tuple(request.uid for request in requests)
    assert probe.uid not in model.offered and not model.delivered
    assert model.advance(full, edge=17) == requests[0].uid
    assert model.status(probe.uid) == RequestStatus(17, None, None, None, None, 17)
    assert model.outstanding == tuple(request.uid for request in requests[1:])

    # The freed entry can be used on the following edge with a distinct UID.
    admitted = _pipe(sequence=1)
    after_release = model.plan(replace(full, pipe=admitted))
    _compare("next edge admission", (False, False, True, False), _admission(after_release))
    assert model.advance(after_release, edge=18) == requests[1].uid
    service = Cycle(ready=True, slots=nonmatching, slice_id=2)
    for edge, request in enumerate([*requests[2:], admitted], start=19):
        assert model.advance(model.plan(service), edge=edge) == request.uid
    assert model.advance(model.plan(service), edge=34) is None
    model.require_finished()


@pytest.mark.parametrize("reset_pending", [False, True], ids=["drain", "reset"])
def test_contention_fifo_and_uid_terminals(txreq_model, reset_pending):
    model = txreq_model
    _start(model)
    pipe, mshr = _pipe(), _mshr()
    contention = model.plan(Cycle(pipe=pipe, mshr=mshr, ready=True, slice_id=2))
    _compare("empty contention admission", (False, False, True, False), _admission(contention))
    with pytest.raises(AssertionError, match=r"^empty contention admission:"):
        _compare("empty contention admission", (False, False, True, False),
                 (False, True, False, True))
    _compare("empty contention old delivery", None, model.delivery_due(contention))
    with pytest.raises(AssertionError, match=r"^empty contention old delivery:"):
        _compare("empty contention old delivery", None, pipe.uid)
    _compare("empty contention next head", _PIPE_HEAD, model.freeze_next_head(contention, None))
    assert model.advance(contention, edge=1) is None
    assert model.pending_mshr == mshr.uid
    assert model.status(mshr.uid) == RequestStatus(1, None, None, None, None, None)

    held = model.plan(Cycle(mshr=mshr, ready=True, slice_id=2))
    _compare("held MSHR admission", (False, True, False, True), _admission(held))
    old = model.freeze_head(held)
    _compare("simultaneous old head", _PIPE_HEAD, old)
    _compare("simultaneous old delivery UID", pipe.uid, model.delivery_due(held))
    with pytest.raises(AssertionError, match=r"^simultaneous old delivery UID:"):
        _compare("simultaneous old delivery UID", pipe.uid, mshr.uid)
    _compare("simultaneous next head", _MSHR_HEAD, model.freeze_next_head(held, old))
    assert model.advance(held, edge=2) == pipe.uid

    stalled = model.plan(Cycle(slice_id=2))
    _compare("stalled valid head", _MSHR_HEAD, model.freeze_head(stalled))
    assert model.advance(stalled, edge=3) is None
    with pytest.raises(AssertionError, match=r"unfinished: outstanding=\(Uid"):
        model.require_finished()

    pipe_terminal = RequestStatus(1, 1, None, 2, None, None)
    if reset_pending:
        silent_reset = Cycle(reset=True, slice_id=2)
        _compare("reset withdrawal", None, model.freeze_head(silent_reset))
        model.apply_window(silent_reset, before_edge=4)
        model.apply_window(silent_reset, before_edge=5)
        model.apply_window(Cycle(slice_id=2), before_edge=5)
        terminal = RequestStatus(1, None, 2, None, Cancellation("local", 4), None)
        _compare("released reset head", None, model.freeze_head(Cycle(slice_id=2)))
        with pytest.raises(AssertionError, match=r"^released reset head:"):
            _compare("released reset head", None, _MSHR_HEAD)
        _compare("local MSHR terminal", terminal, model.status(mshr.uid))
        _compare("already delivered pipe terminal", pipe_terminal, model.status(pipe.uid))
        with pytest.raises(AssertionError, match=r"^already delivered pipe terminal:"):
            _compare("already delivered pipe terminal", pipe_terminal,
                     replace(pipe_terminal, cancellation=Cancellation("local", 4)))
        with pytest.raises(ValueError, match=r"^TXREQ stale or future UID:"):
            model.plan(Cycle(mshr=mshr, slice_id=2))

        # Reuse the source/sequence and wire label in the new generation.
        new = _mshr(generation=2)
        launch = model.plan(Cycle(mshr=new, ready=True, slice_id=2))
        assert model.advance(launch, edge=5) is None
        assert model.advance(model.plan(Cycle(ready=True, slice_id=2)), edge=6) == new.uid
        assert model.status(new.uid) == RequestStatus(5, None, 5, 6, None, None)
        assert model.status(mshr.uid) == terminal
        edge = 7
    else:
        service = model.plan(Cycle(ready=True, slice_id=2))
        assert model.advance(service, edge=4) == mshr.uid
        assert model.status(mshr.uid) == RequestStatus(1, None, 2, 4, None, None)
        assert model.status(pipe.uid) == pipe_terminal
        edge = 5
    assert model.advance(model.plan(Cycle(ready=True)), edge=edge) is None
    model.require_finished()


def test_waiting_uid_is_distinct_from_local_reset_cancellation(txreq_model):
    model = txreq_model
    _start(model)
    pipe, mshr = _pipe(), _mshr()
    plan = model.plan(Cycle(pipe=pipe, mshr=mshr, slice_id=2))
    assert model.advance(plan, edge=1) is None
    assert model.outstanding == (pipe.uid,)
    assert model.pending_mshr == mshr.uid
    with pytest.raises(ValueError, match=r"^TXREQ must hold pending MSHR"):
        model.plan(Cycle(mshr=_mshr(addr=0), slice_id=2))

    model.apply_window(Cycle(reset=True), before_edge=2)
    mshr_terminal = RequestStatus(1, None, None, None, Cancellation("unaccepted", 2), None)
    _compare("waiting MSHR terminal", mshr_terminal, model.status(mshr.uid))
    with pytest.raises(AssertionError, match=r"^waiting MSHR terminal:"):
        _compare("waiting MSHR terminal", mshr_terminal,
                 replace(mshr_terminal, accepted_edge=1, cancellation=Cancellation("local", 2)))
    assert model.status(pipe.uid) == RequestStatus(1, 1, None, None, Cancellation("local", 2), None)
    model.require_finished()


def _two_pipe_offers(model):
    """Stage 10, Slice 2. Both branches start with identical input history."""
    _start(model)
    first, second, waiting = _pipe(), _pipe(1), _mshr()
    for edge, pipe, old in ((1, first, None), (2, second, _PIPE_HEAD)):
        frame = model.plan(Cycle(pipe=pipe, mshr=waiting, slice_id=2))
        assert _admission(frame) == (False, False, True, False)
        assert model.freeze_head(frame) == old
        assert model.freeze_next_head(frame, old) == _PIPE_HEAD
        assert model.advance(frame, edge=edge) is None
        assert model.pending_mshr == waiting.uid
        assert model.status(waiting.uid) == RequestStatus(1, None, None, None, None, None)
    assert model.outstanding == (first.uid, second.uid)
    assert model.pipe_candidates == {first.uid: 1, second.uid: 2}
    assert model.accepted == model.delivered == {}
    return first.uid, second.uid, waiting


def test_admission_order_rejects_first_offer_and_new_head_delivery(txreq_model):
    model = txreq_model
    first, second, waiting = _two_pipe_offers(model)
    m = waiting.uid
    second_head = dict(_PIPE_HEAD, txnID=0x342)
    service = Cycle(ready=True, slice_id=2)
    # Frozen before/after presentations and delivery identities. Only the
    # first service edge accepts the held offer. No response can bypass P2.
    for edge, offer, old, due, after, live in (
        (3, waiting, _PIPE_HEAD, first, second_head, (second, m)),
        (4, None, second_head, second, _MSHR_HEAD, (m,)),
        (5, None, _MSHR_HEAD, m, None, ()),
        (6, None, None, None, None, ()),
    ):
        frame = model.plan(replace(service, mshr=offer))
        assert _admission(frame) == (False, True, False, edge == 3)
        assert model.freeze_head(frame) == old
        assert model.delivery_due(frame) == due
        assert model.freeze_next_head(frame, old) == after
        assert model.advance(frame, edge=edge) == due
        assert model.outstanding == live and model.pending_mshr is None
        assert model.accepted == {m: 3}
    assert model.status(first) == RequestStatus(1, 1, None, 3, None, None)
    assert model.status(second) == RequestStatus(2, 2, None, 4, None, None)
    assert model.status(m) == RequestStatus(1, None, 3, 5, None, None)
    model.require_finished()

    # Replay two wrong retirement policies with the same UIDs and counts.
    # Tie-break equal offers in favour of P, then incorrectly age M before P2.
    offers = {first: 1, second: 2, m: 1}
    by_offer = sorted(offers, key=offers.__getitem__)
    assert by_offer == [first, m, second]
    for order in (by_offer, [m, first, second]):
        with pytest.MonkeyPatch.context() as fault:
            for edge, uid in enumerate(order, start=3):
                fault.setitem(model.delivered, uid, edge)
            with pytest.raises(AssertionError, match="^TXREQ FIFO order mismatch"):
                model.check_conservation()
        model.require_finished()


def test_reset_rejects_swapped_cancellation_kinds_at_equal_counts(txreq_model):
    model = txreq_model
    first, second, waiting = _two_pipe_offers(model)
    m = waiting.uid
    model.apply_window(Cycle(reset=True, slice_id=2), before_edge=3)
    local = Cancellation("local", 3)
    assert model.status(first) == RequestStatus(1, 1, None, None, local, None)
    assert model.status(second) == RequestStatus(2, 2, None, None, local, None)
    assert model.status(m) == RequestStatus(1, None, None, None, Cancellation("unaccepted", 3), None)
    assert model.outstanding == () and model.pending_mshr is None
    model.require_finished()
    with pytest.MonkeyPatch.context() as fault:
        fault.setitem(model.cancelled, second, ("unaccepted", 3))
        fault.setitem(model.cancelled, m, ("local", 3))
        with pytest.raises(AssertionError, match="^TXREQ admission history mismatch"):
            model.check_conservation()
    model.require_finished()


def test_single_request_rejects_early_and_missing_delivery(txreq_model):
    model = txreq_model
    _start(model)
    request = _mshr()
    frame = model.plan(Cycle(mshr=request, ready=True, slice_id=2))
    assert model.advance(frame, edge=1) is None
    assert model.advance(model.plan(Cycle(ready=True, slice_id=2)), edge=2) == request.uid
    assert model.delivered == {request.uid: 2}
    with pytest.MonkeyPatch.context() as fault:
        fault.setitem(model.delivered, request.uid, 1)
        with pytest.raises(AssertionError, match="^TXREQ early delivery"):
            model.require_finished()
    with pytest.MonkeyPatch.context() as fault:
        fault.delitem(model.delivered, request.uid)
        with pytest.raises(AssertionError, match="^TXREQ UID partition mismatch"):
            model.require_finished()
    model.require_finished()


def test_slot1_match_is_visible_at_fill14_but_aliases_at_fill15(txreq_model):
    model = txreq_model
    _start(model)
    requests = [_mshr(i) for i in range(15)]
    matching = (Slot(True, True, 1), *IDLE_SLOTS[1:])
    for edge, request in enumerate(requests, start=1):
        fill = model.plan(Cycle(mshr=request, slice_id=2))
        assert _admission(fill) == (False, True, False, True)
        assert model.advance(fill, edge=edge) is None
        if edge in (14, 15):
            idle = Cycle(slice_id=2)
            invalid = _admission(model.plan(idle))
            match = _admission(model.plan(replace(idle, slots=matching)))
            blocked = (True, False, False, False)
            assert match == blocked
            if edge == 14:
                assert invalid == (False, True, False, False)
                # Ignoring the match would use the invalid-slot row here.
                with pytest.raises(AssertionError, match="^FILL14 match:"):
                    _compare("FILL14 match", blocked, invalid)
            else:
                assert invalid == blocked
            assert model.outstanding == tuple(req.uid for req in requests[:edge])
    for edge, request in enumerate(requests, start=16):
        assert model.advance(model.plan(Cycle(ready=True, slice_id=2)), edge=edge) == request.uid
    model.require_finished()


@pytest.mark.parametrize("field", (
    "returnNID", "stashNIDValid", "returnTxnID", "ns", "lpIDWithPadding",
    "snoopMe", "tagOp", "traceTag", "mpam_perfMonGroup", "mpam_partID",
    "mpam_mpamNS", "rsvdc",
))
def test_read_unique_candidate_zero_field(field):
    # Stage 10 Slice 0 literals. Arm IHI 0050E.b Table 13-12 supports the
    # opcode. The zero values characterize this leaf, with RES0 still OPEN.
    request = _mshr(generation=0, opcode=0x07, order=0, snpAttr=1)
    answer = dict(_MSHR_HEAD, opcode=0x07, order=0, snpAttr=1, addr=0x100)
    point = f"ReadUnique {field}"
    _compare(point, answer, request.expected.at_slice(0))
    assert answer[field] == 0
    with pytest.raises(AssertionError, match=f"^{point}:"):
        _compare(point, answer, dict(answer, **{field: 1}))
