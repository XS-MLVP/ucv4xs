"""Reference-model characterization self-checks for llc/snoop_unit (O-HIST/O-BUF-RR/O-DEP/O-RESET).

These nodes target the public-main
``9b0eeb0a578200b0cff50e0f03f10d459adef1ab`` ``DefaultConfig`` baseline in
``baseline.json``.  Every node drives the pure ``ReferenceModel`` through
hand-computed known-answer frames derived from the candidate rules in
``docs/spec/verification/snoop_unit.md`` and
``docs/spec/design/snoop_unit.md``.  In ``derive`` mode those rules are an
``inferred`` characterization of current RTL and specification, not a
``confirmed`` independent contract.  Expected values are never read from the
DUT or copied from live actual output, and never recomputed by the same code
being checked.

Each node carries ``@pytest.mark.selftest`` (its hits never enter formal DUT
functional coverage) and ``@pytest.mark.modelcheck`` (independent-model
self-check).  Distinguishing samples are paired with a wrong-rule control --
an alternative algorithm (``_LowestValidOnlyModel``, ``_HighestValidOnlyModel``,
``_HighestMatchIndexModel``, ``_DropMatchConditionModel``) or a single-field
deviation of the known answer -- and the independent comparator
(``toffee.Scoreboard``) must reject it.

Unproven scope kept open by this stage: FC-BUFFER-FULL is ``open`` (the 16-slot
drop and same-cycle non-reuse are candidate behaviour), FC-RESET is
``inferred`` (cancel timing, reset-time bypass and input constraints are not
confirmed), the RR/key rules are ``inferred`` from current RTL, and
``replSnp`` has no output port (OBS-REPL).  Passing modelchecks only proves the
model implements the recorded characterization; it is not hardware sign-off or
an independent-contract confirmation for those open items.
"""

from __future__ import annotations

import dataclasses

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.cache.llc.testbenches.snoop_unit.env import (
    Ack,
    CycleFrame,
    OutputSnapshot,
    ReferenceModel,
    Request,
    RespInfo,
    resp_info_table,
    zero_resp_info,
)


# Independent constants from the verification spec (not imported from the model).
LEGAL_MATCH_OPCODES = (0x26, 0x07, 0x0C)
ACK_OPCODE = 0x02


def _req(
    *,
    set_=0x001,
    bank=0,
    tag=0x100,
    repl_snp=0,
    snp_vec_0=0,
    txn_id=0x10,
    chi_opcode=0x26,
    ret_to_src=0,
):
    return Request(
        set=set_,
        bank=bank,
        tag=tag,
        repl_snp=repl_snp,
        snp_vec_0=snp_vec_0,
        txn_id=txn_id,
        chi_opcode=chi_opcode,
        ret_to_src=ret_to_src,
    )


def _match_entry(
    request,
    *,
    opcode=0x26,
    req_id=0x5A5,
    valid=1,
    w_compack=0,
    tag=None,
    set_=None,
):
    return RespInfo(
        valid=valid,
        set=request.set if set_ is None else set_,
        tag=request.tag if tag is None else tag,
        opcode=opcode,
        req_id=req_id,
        w_compack=w_compack,
    )


def _frame(offer=None, *, out_ready=0, resp=None, ack=None, reset=0):
    if resp is None:
        table = zero_resp_info()
    elif isinstance(resp, dict):
        table = resp_info_table(resp)
    else:
        table = tuple(resp)
    return CycleFrame(
        reset=reset,
        valid=int(offer is not None),
        request=offer if offer is not None else Request(),
        out_ready=out_ready,
        resp_info=table,
        ack=ack if ack is not None else Ack(),
    )


def _bypass_output(request):
    """Hand-written O-HIST victory vector for a valid no-dependency bypass."""
    return OutputSnapshot(
        valid=1,
        set=request.set,
        bank=request.bank,
        tag=request.tag,
        snp_vec_0=request.snp_vec_0,
        txn_id=request.txn_id,
        fwd_nid=0,
        fwd_txn_id=0,
        chi_opcode=request.chi_opcode,
        ret_to_src=request.ret_to_src,
        do_not_go_to_sd=1,
    )


def _buffered_output(request):
    """Visible output vector for a valid buffered slot (sticky doNotGoToSD=1)."""
    return _bypass_output(request)


def _zero_output():
    """Output vector when no bypass/ready source feeds io_out."""
    return OutputSnapshot(
        valid=0,
        set=0,
        bank=0,
        tag=0,
        snp_vec_0=0,
        txn_id=0,
        fwd_nid=0,
        fwd_txn_id=0,
        chi_opcode=0,
        ret_to_src=0,
        do_not_go_to_sd=0,
    )


def _run(model, frames):
    return [model.process_cycle(frame, cycle) for cycle, frame in enumerate(frames)]


def _emitted_txns(preds):
    return [pred.event.payload.txn_id for pred in preds if pred.event is not None]


def _reject(expected, wrong, label):
    """The independent comparator must reject a wrong-rule/derived answer."""
    with pytest.raises(ScoreboardMismatch, match=label):
        Scoreboard(label).check(expected=expected, actual=wrong)


class _LowestValidOnlyModel(ReferenceModel):
    """Wrong O-BUF-RR rule: always grant the lowest valid slot, ignoring memory."""

    def _choose_slot(self, valid_mask):
        if valid_mask == 0:
            return None
        return (valid_mask & -valid_mask).bit_length() - 1


class _HighestValidOnlyModel(ReferenceModel):
    """Wrong O-BUF-RR rule: fixed highest-index priority."""

    def _choose_slot(self, valid_mask):
        if valid_mask == 0:
            return None
        return valid_mask.bit_length() - 1


class _HighestMatchIndexModel(ReferenceModel):
    """Wrong O-DEP rule: take waitID from the highest matching respInfo index."""

    def _match_indices(self, frame):
        return tuple(reversed(super()._match_indices(frame)))


class _DropMatchConditionModel(ReferenceModel):
    """Wrong O-DEP rule: ignore exactly one dependency-match condition."""

    def __init__(self, dropped):
        super().__init__()
        self.dropped = dropped

    def _match_indices(self, frame):
        request = frame.request
        if self.dropped != "repl_snp" and not request.repl_snp:
            return ()
        matches = []
        for index, entry in enumerate(frame.resp_info):
            checks = {
                "valid": bool(entry.valid),
                "set": entry.set == request.set,
                "tag": entry.tag == request.tag,
                "opcode": entry.opcode in LEGAL_MATCH_OPCODES,
                "w_compack": not entry.w_compack,
            }
            if self.dropped != "repl_snp":
                checks.pop(self.dropped)
            if all(checks.values()):
                matches.append(index)
        return tuple(matches)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_rr_drain_order_lowest_first(snoop_unit_reference_model):
    """S-ISSUE-RR-DRAIN: ready slots 0,1,2 drain as 0,1,2 (rejects highest-first)."""
    r0 = _req(set_=0x010, tag=0x1000, txn_id=0x100, snp_vec_0=0)
    r1 = _req(set_=0x011, tag=0x1001, txn_id=0x101, snp_vec_0=1)
    r2 = _req(set_=0x012, tag=0x1002, txn_id=0x102, snp_vec_0=0)
    frames = [
        _frame(r0, out_ready=0),
        _frame(r1, out_ready=0),
        _frame(r2, out_ready=0),
        _frame(out_ready=1),
        _frame(out_ready=1),
        _frame(out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    assert [preds[i].alloc for i in range(3)] == [True, True, True]
    assert [preds[i].insert_index for i in range(3)] == [0, 1, 2]
    assert [preds[3].chosen_index, preds[4].chosen_index, preds[5].chosen_index] == [
        0,
        1,
        2,
    ]
    for cycle, expected in zip((3, 4, 5), (r0, r1, r2)):
        assert preds[cycle].output.valid == 1
        assert preds[cycle].output == _buffered_output(expected)
        assert preds[cycle].event is not None
        assert preds[cycle].event.source == "buffer"
    assert preds[6].output.valid == 0 and preds[6].event is None
    assert _emitted_txns(preds) == [r0.txn_id, r1.txn_id, r2.txn_id]

    wrong = _run(_HighestValidOnlyModel(), frames)
    assert _emitted_txns(wrong) != _emitted_txns(preds)
    _reject(
        tuple(_emitted_txns(preds)),
        tuple(_emitted_txns(wrong)),
        "model_alt_highest_first",
    )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_rr_pendingmask_memory_skips_later_ready_lower_slot(snoop_unit_reference_model):
    """S-ISSUE-RR-DRAIN/S-DEP-ACK-MATCH: pendingMask memory defers a later-ready
    lower slot behind a pending higher slot; a lowest-valid-only rule would pick
    the lower slot instead.
    """
    a = _req(set_=0x001, tag=0x1001, txn_id=0x101, repl_snp=0)
    w = _req(set_=0x002, tag=0x1002, txn_id=0x102, repl_snp=1)
    b = _req(set_=0x003, tag=0x1003, txn_id=0x103, repl_snp=1)
    c = _req(set_=0x004, tag=0x1004, txn_id=0x104, repl_snp=1)
    resp = {0: _match_entry(w, opcode=0x26, req_id=0xAAA)}
    ack_w = Ack(valid=1, txn_id=0xAAA, opcode=ACK_OPCODE)
    frames = [
        _frame(a, out_ready=0),
        _frame(w, out_ready=0, resp=resp),
        _frame(b, out_ready=0),
        _frame(c, out_ready=0),
        _frame(out_ready=1),
        _frame(out_ready=1, ack=ack_w),
        _frame(out_ready=1),
        _frame(out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    # Build the described pre-grant state and the ack unlocking slot 1.
    assert [preds[i].alloc for i in range(4)] == [True, True, True, True]
    assert [preds[i].insert_index for i in range(4)] == [0, 1, 2, 3]
    assert preds[1].dep_match is True and preds[1].wait_id == 0xAAA
    assert preds[4].chosen_index == 0
    assert preds[5].chosen_index == 2
    assert preds[5].ack_matching_waiters == 1
    assert preds[5].ack_unlock_index == 1
    # Pending mask omitted slot 1 when slot 2 was granted, so RR picks slot 3
    # (C) over the now-ready lower slot 1 (W).
    assert preds[6].chosen_index == 3
    assert preds[6].output == _buffered_output(c)
    assert preds[7].chosen_index == 1
    assert preds[7].output == _buffered_output(w)
    assert preds[8].output.valid == 0
    assert _emitted_txns(preds) == [a.txn_id, b.txn_id, c.txn_id, w.txn_id]

    wrong = _run(_LowestValidOnlyModel(), frames)
    assert _emitted_txns(wrong) != _emitted_txns(preds)
    assert wrong[6].chosen_index == 1
    _reject(
        tuple(_emitted_txns(preds)),
        tuple(_emitted_txns(wrong)),
        "model_alt_lowest_valid_only",
    )


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize("opcode", LEGAL_MATCH_OPCODES)
def test_model_match_positive_three_legal_opcodes(snoop_unit_reference_model, opcode):
    """S-DEP-MATCH-POS: each legal opcode 0x26/0x07/0x0C creates a dependency."""
    request = _req(
        set_=0x0AAA,
        bank=2,
        tag=0x3BBB,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x123,
        chi_opcode=opcode,
        ret_to_src=1,
    )
    resp = {5: _match_entry(request, opcode=opcode, req_id=0x5A5)}
    frames = [
        _frame(request, out_ready=1, resp=resp),
        _frame(out_ready=1),
        _frame(out_ready=1, ack=Ack(valid=1, txn_id=0x5A5, opcode=ACK_OPCODE)),
        _frame(out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    assert preds[0].dep_match is True
    assert preds[0].match_indices == (5,)
    assert preds[0].wait_id == 0x5A5
    assert preds[0].can_flow is False
    assert preds[0].output.valid == 0
    assert preds[0].output == _zero_output()
    assert preds[0].alloc is True and preds[0].insert_index == 0
    assert preds[0].event is None
    assert preds[1].output.valid == 0 and preds[1].event is None
    assert preds[2].ack_matching_waiters == 1
    assert preds[2].ack_unlock_index == 0
    assert preds[2].output.valid == 0
    assert preds[3].output.valid == 1
    assert preds[3].output == _buffered_output(request)
    assert preds[3].event is not None and preds[3].event.payload == request
    assert preds[4].output.valid == 0
    assert _emitted_txns(preds) == [request.txn_id]

    # Wrong rule that ignores the dependency would bypass on the match cycle.
    _reject(preds[0].output, _bypass_output(request), "model_alt_ignore_dep")


_MATCH_NEGATIVE_CASES = {
    "repl_snp_off": ("repl_snp", {"request_repl": 0, "resp": {}}),
    "resp_invalid": ("valid", {"request_repl": 1, "resp": {"valid": 0}}),
    "tag_mismatch": ("tag", {"request_repl": 1, "resp": {"tag_delta": 1}}),
    "set_mismatch": ("set", {"request_repl": 1, "resp": {"set_delta": 1}}),
    "opcode_0x27": ("opcode", {"request_repl": 1, "resp": {"opcode": 0x27}}),
    "opcode_0x01": ("opcode", {"request_repl": 1, "resp": {"opcode": 0x01}}),
    "w_compack_set": ("w_compack", {"request_repl": 1, "resp": {"w_compack": 1}}),
}


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize("case", sorted(_MATCH_NEGATIVE_CASES))
def test_model_match_negative_single_condition(snoop_unit_reference_model, case):
    """S-DEP-MATCH-NEG: any one failed match condition gives a same-cycle bypass."""
    dropped, spec = _MATCH_NEGATIVE_CASES[case]
    request = _req(
        set_=0x0AAA,
        bank=2,
        tag=0x3BBB,
        repl_snp=spec["request_repl"],
        snp_vec_0=1,
        txn_id=0x124,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    overrides = spec["resp"]
    entry = _match_entry(
        request,
        opcode=overrides.get("opcode", 0x26),
        req_id=0x5A6,
        valid=overrides.get("valid", 1),
        w_compack=overrides.get("w_compack", 0),
        tag=(request.tag + overrides["tag_delta"])
        if "tag_delta" in overrides
        else request.tag,
        set_=(request.set + overrides["set_delta"])
        if "set_delta" in overrides
        else request.set,
    )
    frames = [
        _frame(request, out_ready=1, resp={5: entry}),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    assert preds[0].dep_match is False
    assert preds[0].match_indices == ()
    assert preds[0].can_flow is True
    assert preds[0].output.valid == 1
    assert preds[0].output == _bypass_output(request)
    assert preds[0].alloc is False and preds[0].insert_index is None
    assert preds[0].bypass_handshake is True
    assert preds[0].event is not None
    assert preds[0].event.source == "bypass"
    assert preds[0].event.payload == request
    assert preds[1].output.valid == 0 and preds[1].event is None
    summary = snoop_unit_reference_model.ledger_summary()
    assert summary.accepted == 1 and summary.completed == 1
    assert summary.outstanding == 0

    # Wrong rule dropping this one condition would treat the sample as a match.
    wrong_model = _DropMatchConditionModel(dropped)
    wrong = wrong_model.process_cycle(frames[0], 0)
    assert wrong.dep_match is True
    assert wrong.output == _zero_output()
    _reject(preds[0].output, wrong.output, f"model_alt_drop_{dropped}")


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_multi_respinfo_match_uses_lowest_reqid(snoop_unit_reference_model):
    """S-DEP-MATCH-MULTI: waitID is the lowest matching respInfo index reqID."""
    request = _req(
        set_=0x0AAA,
        bank=1,
        tag=0x3BBB,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x125,
        ret_to_src=1,
    )
    resp = {
        2: _match_entry(request, opcode=0x26, req_id=0x222),
        5: _match_entry(request, opcode=0x0C, req_id=0x555),
    }
    frames = [
        _frame(request, out_ready=1, resp=resp),
        _frame(out_ready=1, ack=Ack(valid=1, txn_id=0x555, opcode=ACK_OPCODE)),
        _frame(out_ready=1),
        _frame(out_ready=1, ack=Ack(valid=1, txn_id=0x222, opcode=ACK_OPCODE)),
        _frame(out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    assert preds[0].dep_match is True
    assert preds[0].match_indices == (2, 5)
    assert preds[0].wait_id == 0x222
    assert preds[0].alloc is True and preds[0].insert_index == 0
    assert preds[0].output.valid == 0
    # An ack for the non-lowest reqID must not unlock.
    assert preds[1].ack_matching_waiters == 0
    assert preds[1].ack_unlock_index is None
    assert preds[1].output.valid == 0 and preds[1].event is None
    assert preds[2].output.valid == 0 and preds[2].event is None
    assert preds[3].ack_matching_waiters == 1
    assert preds[3].ack_unlock_index == 0
    assert preds[3].output.valid == 0
    assert preds[4].output == _buffered_output(request)
    assert preds[4].event is not None
    assert preds[5].output.valid == 0
    assert _emitted_txns(preds) == [request.txn_id]

    wrong_model = _HighestMatchIndexModel()
    wrong = _run(wrong_model, frames)
    assert wrong[0].wait_id == 0x555
    assert wrong[0].match_indices == (5, 2)
    assert wrong[1].ack_unlock_index == 0
    assert wrong[2].event is not None
    assert [i for i, pred in enumerate(wrong) if pred.event is not None] == [2]
    assert [i for i, pred in enumerate(preds) if pred.event is not None] == [4]
    _reject(preds[0].wait_id, wrong[0].wait_id, "model_alt_highest_match")
    _reject(preds[2].output.valid, wrong[2].output.valid, "model_alt_highest_match")
    _reject(preds[4].output, wrong[4].output, "model_alt_highest_match")


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_ack_unlocks_only_lowest_waiter_per_cycle(snoop_unit_reference_model):
    """S-DEP-ACK-MULTI: two waiters share waitID; each ack unlocks one (lowest)."""
    r1 = _req(
        set_=0x0AAA,
        bank=0,
        tag=0x3BBB,
        repl_snp=1,
        snp_vec_0=0,
        txn_id=0x111,
    )
    r2 = _req(
        set_=0x0AAA,
        bank=0,
        tag=0x3BBB,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x222,
    )
    resp = {0: _match_entry(r1, opcode=0x26, req_id=0x777)}
    ack = Ack(valid=1, txn_id=0x777, opcode=ACK_OPCODE)
    frames = [
        _frame(r1, out_ready=1, resp=resp),
        _frame(r2, out_ready=1, resp=resp),
        _frame(out_ready=1, ack=ack),
        _frame(out_ready=1),
        _frame(out_ready=1),
        _frame(out_ready=1, ack=ack),
        _frame(out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    assert preds[0].alloc is True and preds[0].insert_index == 0
    assert preds[1].alloc is True and preds[1].insert_index == 1
    assert preds[2].ack_matching_waiters == 2
    assert preds[2].ack_unlock_index == 0
    assert preds[3].output == _buffered_output(r1)
    assert preds[3].event is not None and preds[3].event.payload == r1
    # Only the lowest waiter was unlocked; the second must stay waiting.
    assert preds[4].output.valid == 0 and preds[4].event is None
    assert preds[5].ack_matching_waiters == 1
    assert preds[5].ack_unlock_index == 1
    assert preds[6].output == _buffered_output(r2)
    assert preds[6].event is not None and preds[6].event.payload == r2
    assert preds[7].output.valid == 0
    assert _emitted_txns(preds) == [r1.txn_id, r2.txn_id]

    # Wrong "unlock all waiters" rule would have exposed r2 at cycle 4.
    _reject(preds[4].output, _buffered_output(r2), "model_alt_unlock_all")
    # Wrong "unlock highest index" rule would have exposed r2 first at cycle 3.
    _reject(preds[3].output, _buffered_output(r2), "model_alt_unlock_highest")


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_distinct_wait_ids_unlock_in_descending_ack_order(snoop_unit_reference_model):
    """S-DEP-ACK-MULTI: distinct waitIDs exercise every update_id index."""
    requests = tuple(
        _req(
            set_=0x1555,
            bank=index & 0x3,
            tag=0x01555555,
            repl_snp=1,
            snp_vec_0=index & 0x1,
            txn_id=0x0800 | index,
            chi_opcode=0x40 | index,
            ret_to_src=index & 0x1,
        )
        for index in range(16)
    )
    wait_ids = tuple(0x700 | index for index in range(16))
    fill_frames = [
        _frame(
            request,
            out_ready=1,
            resp={0: _match_entry(request, req_id=wait_id)},
        )
        for request, wait_id in zip(requests, wait_ids)
    ]
    ack_frames = [
        _frame(
            out_ready=1,
            ack=Ack(valid=1, txn_id=wait_id, opcode=ACK_OPCODE),
        )
        for wait_id in reversed(wait_ids)
    ]
    frames = [
        *fill_frames,
        *ack_frames,
        _frame(out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)
    fills = preds[:16]
    acks = preds[16:32]
    tail = preds[32:]

    assert [pred.dep_match for pred in fills] == [True] * 16
    assert [pred.wait_id for pred in fills] == list(wait_ids)
    assert [pred.alloc for pred in fills] == [True] * 16
    assert [pred.insert_index for pred in fills] == list(range(16))
    assert all(pred.output.valid == 0 and pred.event is None for pred in fills)
    assert all(pred.ack_matching_waiters == 1 for pred in acks)
    assert [pred.ack_unlock_index for pred in acks] == list(range(15, -1, -1))
    assert acks[0].event is None
    assert all(pred.event is not None for pred in acks[1:])
    assert tail[0].event is not None and tail[1].event is None
    assert _emitted_txns(preds) == [request.txn_id for request in reversed(requests)]

    summary = snoop_unit_reference_model.ledger_summary()
    assert summary.offered == 16
    assert summary.accepted == 16
    assert summary.completed == 16
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_same_cycle_write_not_unlocked_by_ack(snoop_unit_reference_model):
    """S-DEP-ACK-SAMECYCLE-WRITE: ack uses pre-edge valid, so it misses a new slot."""
    request = _req(
        set_=0x0AAA,
        bank=1,
        tag=0x3BBB,
        repl_snp=1,
        snp_vec_0=1,
        txn_id=0x126,
    )
    resp = {0: _match_entry(request, opcode=0x26, req_id=0x888)}
    ack = Ack(valid=1, txn_id=0x888, opcode=ACK_OPCODE)
    frames = [
        _frame(request, out_ready=1, resp=resp, ack=ack),
        _frame(out_ready=1),
        _frame(out_ready=1, ack=ack),
        _frame(out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    assert preds[0].dep_match is True
    assert preds[0].ack_matching_waiters == 0
    assert preds[0].ack_unlock_index is None
    assert preds[0].alloc is True and preds[0].insert_index == 0
    assert preds[0].output.valid == 0 and preds[0].event is None
    # The new slot stayed waiting on the next cycle.
    assert preds[1].output.valid == 0 and preds[1].event is None
    assert preds[2].ack_matching_waiters == 1
    assert preds[2].ack_unlock_index == 0
    assert preds[2].output.valid == 0
    assert preds[3].output == _buffered_output(request)
    assert preds[3].event is not None
    assert preds[4].output.valid == 0
    assert _emitted_txns(preds) == [request.txn_id]

    # Wrong "ack applies after the write" rule would have emitted on cycle 1.
    _reject(preds[1].output, _buffered_output(request), "model_alt_same_cycle_ack")


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_backpressure_holds_presented_payload(snoop_unit_reference_model):
    """S-ISSUE-BACKPRESSURE: preserve the historical BUG-001-CASE-004 hold check.

    The candidate consumer rule requires valid/payload to stay stable while
    ready=0, including after a lower-index waiter is unlocked by ack. Expected
    output is independent of live DUT actual and is never relaxed for the
    current RTL's combinational reselection.
    """
    a = _req(set_=0x010, tag=0x2010, txn_id=0x110, repl_snp=0)
    b = _req(set_=0x011, tag=0x2011, txn_id=0x111, repl_snp=0)
    c = _req(set_=0x012, tag=0x2012, txn_id=0x112, repl_snp=0)
    frames = [
        _frame(a, out_ready=0),
        _frame(b, out_ready=1),
        _frame(out_ready=0),
        _frame(c, out_ready=0),
        _frame(out_ready=0),
        _frame(out_ready=1),
        _frame(out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    # Cycle 0: valid does not depend on ready and the bypass payload is A.
    assert preds[0].output.valid == 1
    assert preds[0].output == _bypass_output(a)
    assert preds[0].alloc is True and preds[0].insert_index == 0
    assert preds[0].event is None
    # Cycle 1: old ready slot 0 is granted; new request B is buffered to slot 1.
    assert preds[1].insert_index == 1
    assert preds[1].event is not None and preds[1].event.payload == a
    # Cycles 2-4: B held stable while ready=0 even though C sits at slot 0.
    for cycle in (2, 3, 4):
        assert preds[cycle].output.valid == 1
        assert preds[cycle].output == _buffered_output(b)
        assert preds[cycle].chosen_index == 1
        assert preds[cycle].event is None
    assert preds[3].insert_index == 0
    assert preds[5].event is not None and preds[5].event.payload == b
    assert preds[6].event is not None and preds[6].event.payload == c
    assert preds[7].output.valid == 0
    assert _emitted_txns(preds) == [a.txn_id, b.txn_id, c.txn_id]

    # Wrong no-hold rule would have switched the stalled output to lower C.
    _reject(preds[4].output, _buffered_output(c), "model_alt_no_hold")


_EXPECTED_FULL_FILL_DRAIN_TXNS = [0x300 + i for i in range(16)]


def _fill_ready_slots(model, count=16):
    requests = [
        _req(
            set_=0x100 + i,
            bank=i % 4,
            tag=0x2000 + i,
            repl_snp=0,
            snp_vec_0=i & 1,
            txn_id=0x300 + i,
        )
        for i in range(count)
    ]
    result = []
    for cycle, request in enumerate(requests):
        result.append(model.process_cycle(_frame(request, out_ready=0), cycle))
    return requests, result


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_full_buffer_drops_17th_request(snoop_unit_reference_model):
    """S-FULL-DROP-17TH (open candidate): full buffer drops request 17, then 16 drain."""
    requests, fill_preds = _fill_ready_slots(snoop_unit_reference_model)
    r16 = _req(set_=0x140, tag=0x2040, txn_id=0x340, repl_snp=0)
    pred16 = snoop_unit_reference_model.process_cycle(_frame(r16, out_ready=0), 16)
    drain_preds = [
        snoop_unit_reference_model.process_cycle(_frame(out_ready=1), 17 + cycle)
        for cycle in range(16)
    ]
    tail = snoop_unit_reference_model.process_cycle(_frame(out_ready=1), 33)

    assert [fill_preds[i].alloc for i in range(16)] == [True] * 16
    assert [fill_preds[i].insert_index for i in range(16)] == list(range(16))
    assert pred16.occupancy_before == 16
    assert pred16.alloc is False
    assert pred16.insert_index is None
    assert pred16.input_accepted is False
    assert pred16.output == _buffered_output(requests[0])
    assert [pred.chosen_index for pred in drain_preds] == list(range(16))
    assert [pred.event.payload.txn_id for pred in drain_preds] == (
        _EXPECTED_FULL_FILL_DRAIN_TXNS
    )
    assert tail.output.valid == 0 and tail.event is None

    summary = snoop_unit_reference_model.ledger_summary()
    assert summary.offered == 17
    assert summary.accepted == 16
    assert summary.completed == 16
    assert summary.cancelled == 0
    assert summary.unaccepted == 1
    assert summary.outstanding == 0

    # Wrong "accept the 17th anyway" rule would claim this request was retained.
    _reject(pred16.input_accepted, True, "model_alt_accept_when_full")


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_full_buffer_same_cycle_release_rejects_new_accept(snoop_unit_reference_model):
    """S-FULL-SAMECYCLE-RELEASE (open candidate): a slot released this cycle is
    not reused in the same cycle; the released slot is available next cycle.
    """
    requests, fill_preds = _fill_ready_slots(snoop_unit_reference_model)
    r16 = _req(set_=0x140, tag=0x2040, txn_id=0x340, repl_snp=0)
    r17 = _req(set_=0x141, tag=0x2041, txn_id=0x341, repl_snp=0)

    pred16 = snoop_unit_reference_model.process_cycle(_frame(r16, out_ready=1), 16)
    pred17 = snoop_unit_reference_model.process_cycle(_frame(r17, out_ready=0), 17)

    assert [fill_preds[i].alloc for i in range(16)] == [True] * 16
    assert pred16.occupancy_before == 16
    assert pred16.alloc is False
    assert pred16.insert_index is None
    assert pred16.input_accepted is False
    assert pred16.chosen_index == 0
    assert pred16.output == _buffered_output(requests[0])
    assert pred16.event is not None and pred16.event.payload == requests[0]
    # Next cycle: the freed slot 0 is now the lowest free slot for r17; the
    # stalled release did not allow same-cycle reuse on cycle 16.
    assert pred17.occupancy_before == 15
    assert pred17.alloc is True
    assert pred17.insert_index == 0
    assert pred17.chosen_index == 1
    assert pred17.output.valid == 1
    assert pred17.output == _buffered_output(requests[1])
    assert pred17.event is None

    _reject(pred16.input_accepted, True, "model_alt_same_cycle_reuse")
    _reject(pred16.insert_index, 0, "model_alt_same_cycle_reuse")
    summary = snoop_unit_reference_model.ledger_summary()
    assert summary.offered == 18
    assert summary.accepted == 17
    assert summary.completed == 1
    assert summary.unaccepted == 1
    assert summary.outstanding == 16


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_full_waiting_buffer_allows_bypass(snoop_unit_reference_model):
    """S-FULL-BYPASS-WHEN-FULL: 16 waiting slots produce no arb valid, so a
    non-matching 17th request still bypasses immediately.
    """
    match_set = 0x0AAA
    match_tag = 0x3BBB
    resp = {
        0: RespInfo(
            valid=1,
            set=match_set,
            tag=match_tag,
            opcode=0x26,
            req_id=0x777,
            w_compack=0,
        )
    }
    for cycle in range(16):
        request = _req(
            set_=match_set,
            bank=cycle % 4,
            tag=match_tag,
            repl_snp=1,
            snp_vec_0=cycle & 1,
            txn_id=0x400 + cycle,
        )
        pred = snoop_unit_reference_model.process_cycle(
            _frame(request, out_ready=1, resp=resp), cycle
        )
        assert pred.dep_match is True
        assert pred.alloc is True and pred.insert_index == cycle
        assert pred.output.valid == 0 and pred.event is None

    r16 = _req(
        set_=0x0CCC,
        bank=3,
        tag=0x3CCC,
        repl_snp=0,
        snp_vec_0=1,
        txn_id=0x4FF,
        ret_to_src=1,
    )
    pred16 = snoop_unit_reference_model.process_cycle(_frame(r16, out_ready=1), 16)
    pred17 = snoop_unit_reference_model.process_cycle(_frame(out_ready=1), 17)

    assert pred16.dep_match is False
    assert pred16.can_flow is True
    assert pred16.arb_valid is False
    assert pred16.alloc is False and pred16.insert_index is None
    assert pred16.bypass_handshake is True
    assert pred16.output.valid == 1
    assert pred16.output == _bypass_output(r16)
    assert pred16.event is not None and pred16.event.source == "bypass"
    assert pred16.event.payload == r16
    assert len(snoop_unit_reference_model.waiting_uids()) == 16
    assert pred17.output.valid == 0 and pred17.event is None
    assert _emitted_txns([pred16]) == [r16.txn_id]

    summary = snoop_unit_reference_model.ledger_summary()
    assert summary.offered == 17
    assert summary.accepted == 17
    assert summary.completed == 1
    assert summary.outstanding == 16

    # Wrong rule treating a full buffer as blocking bypass would show no output.
    _reject(pred16.output, _zero_output(), "model_alt_block_bypass_when_full")


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_reset_clears_slots_masks_and_cancels(snoop_unit_reference_model):
    """S-RESET-CANCEL/M-RESET-ARB-CLEAR: reset clears slots, RR state and cancels."""
    a = _req(set_=0x011, tag=0x2011, txn_id=0x101, repl_snp=0)
    b = _req(set_=0x012, tag=0x2012, txn_id=0x102, repl_snp=0, snp_vec_0=1)
    w = _req(set_=0x0AAA, tag=0x3BBB, txn_id=0x103, repl_snp=1, snp_vec_0=1)
    c = _req(set_=0x013, tag=0x2013, txn_id=0x104, repl_snp=0)
    resp = {0: _match_entry(w, opcode=0x26, req_id=0x777)}
    frames = [
        _frame(a, out_ready=0),
        _frame(b, out_ready=0),
        _frame(out_ready=1),
        _frame(w, out_ready=0, resp=resp),
        _frame(reset=1),
        _frame(out_ready=1),
        _frame(c, out_ready=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames[:4])
    # Pre-reset state must carry live buffer entries and RR memory:
    # grant of slot 0 on cycle 2 set pending={1}, rr={1..15}; cycle 3 grants nothing.
    assert snoop_unit_reference_model.pending_mask == 0b10
    assert snoop_unit_reference_model.rr_grant_mask == 0xFFFE
    assert any(slot.valid for slot in snoop_unit_reference_model.slots)
    preds.extend(
        snoop_unit_reference_model.process_cycle(frame, cycle)
        for cycle, frame in enumerate(frames[4:], start=4)
    )

    assert preds[2].event is not None and preds[2].event.payload == a
    # Pre-reset state must carry live buffer entries and RR memory.
    assert preds[3].dep_match is True and preds[3].insert_index == 0
    assert preds[4].reset_asserted is True
    assert preds[4].cancelled_uids == (1, 2)
    assert preds[4].output.valid == 0
    assert snoop_unit_reference_model.pending_mask == 0
    assert snoop_unit_reference_model.rr_grant_mask == 0
    assert snoop_unit_reference_model.stalled_uid is None
    assert [slot.valid for slot in snoop_unit_reference_model.slots] == [False] * 16
    assert preds[5].output.valid == 0 and preds[5].event is None
    assert preds[6].output == _bypass_output(c)
    assert preds[6].event is not None and preds[6].event.source == "bypass"
    assert preds[7].output.valid == 0 and preds[7].event is None

    summary = snoop_unit_reference_model.ledger_summary()
    assert summary.offered == 4
    assert summary.accepted == 4
    assert summary.completed == 2
    assert summary.cancelled == 2
    assert summary.unaccepted == 0
    assert summary.outstanding == 0

    # Wrong rule without reset clearing would still present stale buffered B.
    _reject(preds[5].output, _buffered_output(b), "model_alt_stale_after_reset")
    _reject(preds[5].output.valid, 1, "model_alt_stale_after_reset")


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_reset_during_cycle_bypass_is_recorded_inferred_rule(snoop_unit_reference_model):
    """S-RESET-BYPASS-DURING (inferred): validates the model implements the
    recorded candidate rule (reset does not gate combinational bypass).

    FC-RESET has no independent document; this node checks model consistency
    with the inferred rule only and is not hardware confirmation.
    """
    a = _req(set_=0x021, tag=0x2021, txn_id=0x111, repl_snp=0)
    r = _req(set_=0x022, tag=0x2022, txn_id=0x112, repl_snp=0, snp_vec_0=1)
    frames = [
        _frame(a, out_ready=0),
        _frame(r, out_ready=1, reset=1),
        _frame(out_ready=1),
    ]
    preds = _run(snoop_unit_reference_model, frames)

    assert preds[0].alloc is True and preds[0].insert_index == 0
    assert preds[1].reset_asserted is True
    assert preds[1].cancelled_uids == (0,)
    assert preds[1].dep_match is False
    assert preds[1].can_flow is True
    assert preds[1].alloc is False
    assert preds[1].output.valid == 1
    assert preds[1].output == _bypass_output(r)
    assert preds[1].event is not None
    assert preds[1].event.source == "bypass"
    assert preds[1].event.uid == 1
    assert preds[1].event.payload == r
    assert [slot.valid for slot in snoop_unit_reference_model.slots] == [False] * 16
    assert preds[2].output.valid == 0 and preds[2].event is None

    summary = snoop_unit_reference_model.ledger_summary()
    assert summary.offered == 2
    assert summary.accepted == 2
    assert summary.completed == 1
    assert summary.cancelled == 1
    assert summary.outstanding == 0


_SINGLE_DEVIATION_FIELDS = {
    "valid": lambda snapshot: dataclasses.replace(snapshot, valid=snapshot.valid ^ 1),
    "set": lambda snapshot: dataclasses.replace(snapshot, set=snapshot.set ^ (1 << 12)),
    "bank": lambda snapshot: dataclasses.replace(snapshot, bank=snapshot.bank ^ 0b01),
    "tag": lambda snapshot: dataclasses.replace(snapshot, tag=snapshot.tag ^ (1 << 26)),
    "snp_vec_0": lambda snapshot: dataclasses.replace(
        snapshot, snp_vec_0=snapshot.snp_vec_0 ^ 1
    ),
    "txn_id": lambda snapshot: dataclasses.replace(
        snapshot, txn_id=snapshot.txn_id ^ (1 << 11)
    ),
    "fwd_nid": lambda snapshot: dataclasses.replace(snapshot, fwd_nid=snapshot.fwd_nid ^ 1),
    "fwd_txn_id": lambda snapshot: dataclasses.replace(
        snapshot, fwd_txn_id=snapshot.fwd_txn_id ^ 1
    ),
    "chi_opcode": lambda snapshot: dataclasses.replace(
        snapshot, chi_opcode=snapshot.chi_opcode ^ (1 << 6)
    ),
    "ret_to_src": lambda snapshot: dataclasses.replace(
        snapshot, ret_to_src=snapshot.ret_to_src ^ 1
    ),
    "do_not_go_to_sd": lambda snapshot: dataclasses.replace(
        snapshot, do_not_go_to_sd=snapshot.do_not_go_to_sd ^ 1
    ),
}


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize("field", sorted(_SINGLE_DEVIATION_FIELDS))
def test_model_known_answer_rejects_single_field_deviation(field):
    """A one-field deviation of the hand-built answer must fail comparison."""
    request = _req(
        set_=0x1A2B,
        bank=0b10,
        tag=0x4C5D6E7,
        repl_snp=0,
        snp_vec_0=1,
        txn_id=0x321,
        chi_opcode=0x26,
        ret_to_src=1,
    )
    expected = _bypass_output(request)
    wrong = _SINGLE_DEVIATION_FIELDS[field](expected)
    assert wrong != expected
    _reject(expected, wrong, f"model_alt_{field}")


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_fixture_dirty_state_is_case_local(snoop_unit_reference_model):
    """A case-local reference model starts clean and may be mutated arbitrarily."""
    assert isinstance(snoop_unit_reference_model, ReferenceModel)
    assert not any(slot.valid for slot in snoop_unit_reference_model.slots)
    assert snoop_unit_reference_model.ledger_summary().offered == 0
    offer = _req(set_=0x031, tag=0x2031, txn_id=0x131, repl_snp=0)
    pred = snoop_unit_reference_model.process_cycle(_frame(offer, out_ready=0), 0)
    assert pred.alloc is True
    assert snoop_unit_reference_model.ledger_summary().offered == 1
    assert snoop_unit_reference_model.ledger_summary().outstanding == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_fixture_is_fresh_for_next_case(snoop_unit_reference_model):
    """Next case gets a fresh model instance: no slot/mask/ledger leak."""
    assert isinstance(snoop_unit_reference_model, ReferenceModel)
    assert not any(slot.valid for slot in snoop_unit_reference_model.slots)
    assert snoop_unit_reference_model.pending_mask == 0
    assert snoop_unit_reference_model.rr_grant_mask == 0
    assert snoop_unit_reference_model.stalled_uid is None
    assert snoop_unit_reference_model.ledger_summary().offered == 0
    assert snoop_unit_reference_model.ledger_summary().outstanding == 0
