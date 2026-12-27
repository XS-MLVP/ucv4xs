"""Independent RXSNP model, property, and synthetic checker controls.

The literal answers and negative observations in this module exercise only the
candidate leaf contract recorded for public-9b0eeb0a5.  No native DUT is
constructed here, and a passing model check grants no functional or native
coverage credit.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.rxsnp.checker import RxsnpChecker, _gate_expectation, _release_expectation
from suites.cache.l2.testbenches.rxsnp.model import (
    QUEUE_CAPACITY,
    canonical_source_from_snoop,
    canonical_source_from_wire,
    expected_task_from_source,
)
from suites.cache.l2.testbenches.rxsnp.transactions import DriveFrame, EdgeSnapshot, IDLE_SLOTS, Snoop

pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


A = Snoop(
    "A",
    0x004AB300,
    0x1B,
    0x123,
    0xE56,
    qos=0xA,
    fwd_nid=0x321,
    fwd_txn_id=0xD54,
    ns=1,
    do_not_go_to_sd=1,
    ret_to_src=1,
    trace_tag=1,
    mpam_perf_mon_group=1,
    mpam_part_id=0x155,
    mpam_mpam_ns=1,
)
B = Snoop(
    "B",
    0x00800200,
    0x08,
    0x234,
    0x678,
    qos=0,
    fwd_nid=0,
    fwd_txn_id=0,
    ns=0,
    do_not_go_to_sd=1,
    ret_to_src=0,
    trace_tag=0,
    mpam_perf_mon_group=0,
    mpam_part_id=0,
    mpam_mpam_ns=0,
)
C = Snoop(
    "C",
    0x00C00328,
    0x09,
    0x345,
    0xFAB,
    qos=0,
    fwd_nid=0x567,
    fwd_txn_id=0x89A,
    ns=0,
    do_not_go_to_sd=1,
    ret_to_src=1,
    trace_tag=0,
    mpam_perf_mon_group=0,
    mpam_part_id=0,
    mpam_mpam_ns=0,
)
A_OFFSET = replace(A, uid="A-offset", address=0x004AB320)
A_ALT_ADDR = replace(A, uid="A-alt-address", address=0x004AB3C0)


A_WIRE = {
    "qos": 0xA,
    "src_id": 0x123,
    "txn_id": 0xE56,
    "fwd_nid": 0x321,
    "fwd_txn_id": 0xD54,
    "opcode": 0x1B,
    "addr": 0x95660,
    "ns": 1,
    "do_not_go_to_sd": 1,
    "ret_to_src": 1,
    "trace_tag": 1,
    "mpam_perf_mon_group": 1,
    "mpam_part_id": 0x155,
    "mpam_mpam_ns": 1,
}
A_OFFSET_WIRE = {**A_WIRE, "addr": 0x95664}
B_WIRE = {
    "qos": 0,
    "src_id": 0x234,
    "txn_id": 0x678,
    "fwd_nid": 0,
    "fwd_txn_id": 0,
    "opcode": 0x08,
    "addr": 0x100040,
    "ns": 0,
    "do_not_go_to_sd": 1,
    "ret_to_src": 0,
    "trace_tag": 0,
    "mpam_perf_mon_group": 0,
    "mpam_part_id": 0,
    "mpam_mpam_ns": 0,
}
IDLE_WIRE = dict.fromkeys(A_WIRE, 0)

A_BASE_TASK = {
    "src_id": 0x123,
    "txn_id": 0xE56,
    "fwd_nid": 0x321,
    "fwd_txn_id": 0xD54,
    "chi_opcode": 0x1B,
    "tag": 0x12,
    "set": 0x2B3,
    "off": 0,
    "ret_to_src": 1,
    "trace_tag": 1,
}
A_NO_HIT_TASK = {
    **A_BASE_TASK,
    "snp_hit_release": 0,
    "snp_hit_release_to_inval": 0,
    "snp_hit_release_to_clean": 0,
    "snp_hit_release_with_data": 0,
    "snp_hit_release_idx": 15,
    "snp_hit_release_meta_dirty": 0,
    "snp_hit_release_meta_state": 0,
    "snp_hit_release_meta_clients": 0,
    "snp_hit_release_meta_alias": 0,
    "snp_hit_release_meta_prefetch": 0,
    "snp_hit_release_meta_prefetch_src": 0,
    "snp_hit_release_meta_accessed": 0,
    "snp_hit_release_meta_tag_err": 0,
    "snp_hit_release_meta_data_err": 0,
    "snp_hit_release_meta_cdp_pf_depth": 0,
}
A_OFFSET_TASK = {**A_NO_HIT_TASK, "off": 0x20}
A_HIT_TASK = {
    **A_NO_HIT_TASK,
    "snp_hit_release": 1,
    "snp_hit_release_to_inval": 1,
    "snp_hit_release_idx": 0,
    "snp_hit_release_meta_dirty": 1,
    "snp_hit_release_meta_state": 1,
}


def _with_slot(slot, index):
    slots = list(IDLE_SLOTS)
    slots[index] = slot
    return tuple(slots)


@pytest.mark.parametrize(
    "snoop,answer",
    [
        pytest.param(
            A,
            (0x123, 0xE56, 0x321, 0xD54, 0x1B, 0x12, 0x2B3, 0, 1, 1),
            id="A",
        ),
        pytest.param(
            B,
            (0x234, 0x678, 0, 0, 0x08, 0x20, 0x002, 0, 0, 0),
            id="B",
        ),
        pytest.param(
            C,
            (0x345, 0xFAB, 0x567, 0x89A, 0x09, 0x30, 0x003, 0x28, 1, 0),
            id="C",
        ),
    ],
)
def test_literal_task_projection(rxsnp_reference_expected, snoop, answer):
    source = canonical_source_from_snoop(snoop)
    fields = expected_task_from_source(source)
    projected = (
        fields["src_id"],
        fields["txn_id"],
        fields["fwd_nid"],
        fields["fwd_txn_id"],
        fields["chi_opcode"],
        fields["tag"],
        fields["set"],
        fields["off"],
        fields["ret_to_src"],
        fields["trace_tag"],
    )
    assert projected == answer
    assert tuple(rxsnp_reference_expected(snoop)) == answer


def test_wire_units_and_unobserved_bits_are_separate():
    assert canonical_source_from_wire(A_WIRE) == canonical_source_from_snoop(A)

    a_task = expected_task_from_source(canonical_source_from_snoop(A))
    offset_task = expected_task_from_source(canonical_source_from_snoop(A_OFFSET))
    alt_task = expected_task_from_source(canonical_source_from_snoop(A_ALT_ADDR))
    assert (a_task["tag"], a_task["set"], a_task["off"]) == (0x12, 0x2B3, 0)
    assert (offset_task["tag"], offset_task["set"], offset_task["off"]) == (
        0x12,
        0x2B3,
        0x20,
    )
    assert alt_task == a_task

    changed_omitted = replace(
        A,
        qos=0,
        ns=0,
        do_not_go_to_sd=0,
        mpam_perf_mon_group=0,
        mpam_part_id=0,
        mpam_mpam_ns=0,
    )
    assert expected_task_from_source(
        canonical_source_from_snoop(changed_omitted)
    ) == a_task


def test_ledger_orders_old_head_and_settles_same_edge_exchange(rxsnp_reference_model):
    model = rxsnp_reference_model
    model.offer(A)
    model.offer(B)
    assert model.advance(
        accepted_uid=A.uid,
        accepted_source=canonical_source_from_snoop(A),
        target_transfer=False,
    ) == (A.uid, None)
    assert model.advance(
        accepted_uid=B.uid,
        accepted_source=canonical_source_from_snoop(B),
        target_transfer=True,
    ) == (B.uid, A.uid)
    assert model.head == (B.uid, canonical_source_from_snoop(B))
    assert model.pending == (B.uid,)

    with pytest.raises(AssertionError, match="unsettled accepted UIDs.*B"):
        model.complete(2, quiet_cycles=2, required_quiet_cycles=2)
    assert model.advance(
        accepted_uid=None,
        accepted_source=None,
        target_transfer=True,
    ) == (None, B.uid)
    completion = model.complete(2, 2, 2)
    assert completion.accepted == (A.uid, B.uid)
    assert completion.delivered == (A.uid, B.uid)
    assert completion.delivered != (B.uid, A.uid)
    assert completion.cancelled == ()


def test_ledger_rejects_full_queue_acceptance_and_duplicate_events(rxsnp_reference_model):
    model = rxsnp_reference_model
    assert QUEUE_CAPACITY == 2
    for snoop in (A, B, C):
        model.offer(snoop)
    with pytest.raises(ValueError, match="reused snoop UID"):
        model.offer(A)

    model.advance(
        accepted_uid=A.uid,
        accepted_source=canonical_source_from_snoop(A),
        target_transfer=False,
    )
    model.advance(
        accepted_uid=B.uid,
        accepted_source=canonical_source_from_snoop(B),
        target_transfer=False,
    )
    with pytest.raises(AssertionError, match="source acceptance while full queue"):
        model.advance(
            accepted_uid=C.uid,
            accepted_source=canonical_source_from_snoop(C),
            target_transfer=True,
        )
    assert model.pending == (A.uid, B.uid)

    assert model.advance(
        accepted_uid=None,
        accepted_source=None,
        target_transfer=True,
    ) == (None, A.uid)
    assert model.advance(
        accepted_uid=C.uid,
        accepted_source=canonical_source_from_snoop(C),
        target_transfer=True,
    ) == (C.uid, B.uid)
    assert model.pending == (C.uid,)
    with pytest.raises(AssertionError, match="duplicate source acceptance"):
        model.advance(
            accepted_uid=C.uid,
            accepted_source=canonical_source_from_snoop(C),
            target_transfer=False,
        )


def test_ledger_rejects_changed_payload_bypass_and_incomplete_completion(rxsnp_reference_model):
    model = rxsnp_reference_model
    model.offer(A)
    model.offer(B)
    with pytest.raises(AssertionError, match="accepted source payload differs"):
        model.advance(
            accepted_uid=A.uid,
            accepted_source=canonical_source_from_snoop(B),
            target_transfer=False,
        )
    assert model.pending == ()
    assert model.cancel(B.uid) == ((), (B.uid,))

    with pytest.raises(AssertionError, match="no old head"):
        model.advance(
            accepted_uid=A.uid,
            accepted_source=canonical_source_from_snoop(A),
            target_transfer=True,
        )
    assert model.advance(
        accepted_uid=A.uid,
        accepted_source=canonical_source_from_snoop(A),
        target_transfer=False,
    ) == (A.uid, None)
    assert model.advance(
        accepted_uid=None,
        accepted_source=None,
        target_transfer=True,
    ) == (None, A.uid)
    with pytest.raises(ValueError, match="quiet window"):
        model.complete(1, quiet_cycles=1, required_quiet_cycles=2)
    assert model.complete(1, 2, 2).delivered == (A.uid,)


def test_offered_withdrawal_and_reset_cancellation_are_distinct(rxsnp_reference_model):
    model = rxsnp_reference_model
    model.offer(A)
    model.advance(
        accepted_uid=A.uid,
        accepted_source=canonical_source_from_snoop(A),
        target_transfer=False,
    )
    model.offer(B)
    cancelled, withdrawn = model.cancel(B.uid)
    assert cancelled == (A.uid,)
    assert withdrawn == (B.uid,)
    assert model.pending == ()
    completion = model.complete(1, 2, 2)
    assert completion.accepted == (A.uid,)
    assert completion.delivered == ()
    assert completion.cancelled == (A.uid,)
    with pytest.raises(AssertionError, match="already withdrawn"):
        model.advance(
            accepted_uid=B.uid,
            accepted_source=canonical_source_from_snoop(B),
            target_transfer=False,
        )


@pytest.mark.parametrize("end_state", ["pending", "cancelled", "delivered"])
def test_reference_model_fixture_starts_fresh(rxsnp_reference_model, end_state):
    """Different parametrized cases must never inherit another case's ledger."""
    model = rxsnp_reference_model
    assert model.head is None and model.pending == ()
    assert model.accepted == model.delivered == model.cancelled == ()

    model.offer(A)
    model.advance(
        accepted_uid=A.uid,
        accepted_source=canonical_source_from_snoop(A),
        target_transfer=False,
    )
    if end_state == "cancelled":
        assert model.cancel(None) == ((A.uid,), ())
    elif end_state == "delivered":
        assert model.advance(
            accepted_uid=None,
            accepted_source=None,
            target_transfer=True,
        ) == (None, A.uid)
    else:
        assert model.pending == (A.uid,)


def test_reference_model_close_clears_every_ledger_view(rxsnp_reference_model):
    model = rxsnp_reference_model
    model.offer(A)
    model.offer(B)
    model.advance(
        accepted_uid=A.uid,
        accepted_source=canonical_source_from_snoop(A),
        target_transfer=False,
    )
    model.advance(
        accepted_uid=B.uid,
        accepted_source=canonical_source_from_snoop(B),
        target_transfer=True,
    )
    model.cancel(None)
    model.close()
    model.close()

    assert model.head is None
    assert model.pending == ()
    assert model.accepted == ()
    assert model.delivered == ()
    assert model.cancelled == ()
    model.offer(A)
    assert model.advance(
        accepted_uid=A.uid,
        accepted_source=canonical_source_from_snoop(A),
        target_transfer=False,
    ) == (A.uid, None)


def test_gate_expectation_preserves_three_blocker_families():
    source = canonical_source_from_snoop(A)
    history = [0] * 16

    request = replace(
        IDLE_SLOTS[0],
        valid=True,
        set=0x2B3,
        req_tag=0x12,
        w_grantfirst=1,
        block_refill=1,
    )
    assert _gate_expectation(source, _with_slot(request, 0), history)[0] == 1
    assert (
        _gate_expectation(
            source,
            _with_slot(replace(request, will_free=1), 0),
            history,
        )[0]
        == 0
    )
    alias_release = replace(
        request,
        w_grantfirst=0,
        block_refill=0,
        alias_task=1,
        w_rprobeacklast=0,
        w_releaseack=1,
    )
    assert _gate_expectation(source, _with_slot(alias_release, 0), history)[0] == 1
    assert (
        _gate_expectation(
            source,
            _with_slot(replace(alias_release, w_rprobeacklast=1), 0),
            history,
        )[0]
        == 0
    )
    assert (
        _gate_expectation(
            source,
            _with_slot(replace(request, set=0x2B2), 0),
            history,
        )[0]
        == 0
    )

    replacement = replace(
        IDLE_SLOTS[1],
        valid=True,
        set=0x2B3,
        meta_tag=0x12,
        meta_state=1,
        s_cmoresp=1,
        w_repl_resp=1,
        w_rprobeacklast=1,
    )
    history[1] = 0
    assert _gate_expectation(source, _with_slot(replacement, 1), history)[0] == 2
    history[1] = 1
    assert _gate_expectation(source, _with_slot(replacement, 1), history)[0] == 0
    assert (
        _gate_expectation(
            source,
            _with_slot(replace(replacement, w_rprobeacklast=0), 1),
            history,
        )[0]
        == 2
    )
    history[1] = 0
    assert (
        _gate_expectation(
            source,
            _with_slot(replace(replacement, w_repl_resp=0), 1),
            history,
        )[0]
        == 0
    )
    history[1] = 1
    assert (
        _gate_expectation(
            source,
            _with_slot(replace(replacement, w_releaseack=1), 1),
            history,
        )[0]
        == 2
    )

    cmo = replace(
        IDLE_SLOTS[2],
        valid=True,
        set=0x3FF,
        meta_tag=0x3FFFFFFF,
        dir_hit=1,
        meta_state=1,
        s_cmoresp=0,
    )
    assert _gate_expectation(source, _with_slot(cmo, 2), history)[0] == 4
    complete_cmo = replace(
        cmo,
        s_release=1,
        w_rprobeacklast=1,
        s_cmometaw=1,
    )
    assert _gate_expectation(source, _with_slot(complete_cmo, 2), history)[0] == 0

    overlap = list(IDLE_SLOTS)
    overlap[0] = request
    overlap[2] = cmo
    assert _gate_expectation(source, tuple(overlap), history)[0] == 5
    overlap[0] = replace(request, will_free=1)
    assert _gate_expectation(source, tuple(overlap), history)[0] == 4


def test_release_expectation_uses_previous_history_and_literal_metadata():
    source = canonical_source_from_snoop(A)
    matched = replace(
        IDLE_SLOTS[7],
        valid=True,
        set=0x2B3,
        meta_tag=0x12,
        meta_dirty=1,
        meta_state=3,
        meta_clients=1,
        meta_alias=3,
        meta_prefetch=1,
        meta_prefetch_src=0xA,
        meta_accessed=1,
        meta_tag_err=1,
        meta_data_err=1,
        meta_cdp_pf_depth=3,
        w_rprobeacklast=1,
        w_repl_resp=1,
        replace_data=1,
        release_to_clean=1,
    )
    history = [0] * 16
    history[7] = 1
    slots = _with_slot(matched, 7)
    result = _release_expectation(source, slots, history)
    assert result["hit_slots"] == (7,)
    assert result["snp_hit_release"] == 1
    assert result["snp_hit_release_to_inval"] == 0
    assert result["snp_hit_release_to_clean"] == 1
    assert result["snp_hit_release_with_data"] == 1
    assert result["snp_hit_release_idx"] == 7
    assert result["snp_hit_release_meta_dirty"] == 1
    assert result["snp_hit_release_meta_state"] == 3
    assert result["snp_hit_release_meta_clients"] == 1
    assert result["snp_hit_release_meta_alias"] == 3
    assert result["snp_hit_release_meta_prefetch"] == 1
    assert result["snp_hit_release_meta_prefetch_src"] == 0xA
    assert result["snp_hit_release_meta_accessed"] == 1
    assert result["snp_hit_release_meta_tag_err"] == 1
    assert result["snp_hit_release_meta_data_err"] == 1
    assert result["snp_hit_release_meta_cdp_pf_depth"] == 3

    history[7] = 0
    no_hit = _release_expectation(source, slots, history)
    assert no_hit["hit_slots"] == ()
    assert no_hit["snp_hit_release"] == 0
    assert no_hit["snp_hit_release_idx"] == 15
    assert no_hit["snp_hit_release_to_inval"] == 0
    assert no_hit["snp_hit_release_meta_state"] == 0

    history[7] = 1
    current_zero = _release_expectation(
        source,
        _with_slot(replace(matched, w_repl_resp=0), 7),
        history,
    )
    assert current_zero["hit_slots"] == (7,)
    acknowledged = _release_expectation(
        source,
        _with_slot(replace(matched, w_releaseack=1), 7),
        history,
    )
    assert acknowledged["hit_slots"] == ()
    invalid = _release_expectation(
        source,
        _with_slot(replace(matched, valid=False), 7),
        history,
    )
    assert invalid["hit_slots"] == ()

    slot15 = _with_slot(matched, 15)
    history = [0] * 16
    history[15] = 1
    boundary = _release_expectation(source, slot15, history)
    assert boundary["snp_hit_release"] == 1
    assert boundary["snp_hit_release_idx"] == 15


def test_release_expectation_marks_multi_hit_as_isolated_bitwise_aggregate():
    source = canonical_source_from_snoop(A)
    low = replace(
        IDLE_SLOTS[0],
        valid=True,
        set=0x2B3,
        meta_tag=0x12,
        meta_dirty=1,
        meta_state=1,
        meta_prefetch_src=0x3,
        meta_tag_err=1,
        w_rprobeacklast=1,
        release_to_clean=0,
    )
    high = replace(
        IDLE_SLOTS[15],
        valid=True,
        set=0x2B3,
        meta_tag=0x12,
        meta_state=2,
        meta_prefetch_src=0xC,
        meta_data_err=1,
        w_rprobeacklast=1,
        release_to_clean=1,
    )
    slots = list(IDLE_SLOTS)
    slots[0] = low
    slots[15] = high
    history = [0] * 16
    history[0] = 1
    history[15] = 1
    result = _release_expectation(source, tuple(slots), history)
    assert result["hit_slots"] == (0, 15)
    assert result["snp_hit_release_idx"] == 0
    assert result["snp_hit_release_to_inval"] == 1
    assert result["snp_hit_release_to_clean"] == 1
    assert result["snp_hit_release_meta_state"] == 3
    assert result["snp_hit_release_meta_prefetch_src"] == 0xF
    assert result["snp_hit_release_meta_tag_err"] == 1
    assert result["snp_hit_release_meta_data_err"] == 1


def _observe(
    checker,
    cycle,
    *,
    offered=None,
    source=None,
    source_ready=True,
    ready=False,
    task=None,
    slots=IDLE_SLOTS,
):
    frame = DriveFrame(offered, ready, slots)
    if source is None:
        source = A_WIRE if offered is A else B_WIRE if offered is B else IDLE_WIRE
    snapshot = EdgeSnapshot(
        reset=False,
        source_valid=offered is not None,
        source_ready=source_ready,
        source=source,
        target_valid=task is not None,
        target_ready=ready,
        task=task,
        slots=slots,
    )
    edge = checker.consume(cycle, frame, snapshot)
    checker.commit_history(slots)
    return edge


@pytest.mark.parametrize(
    "wrong_fields,board",
    [
        pytest.param({"off": 0}, "task mapping", id="forced-zero-offset"),
        pytest.param({"off": 4}, "task mapping", id="word-units-not-bytes"),
        pytest.param({"set": 0x2B4}, "task mapping", id="offset-folded-into-set"),
        pytest.param({"chi_opcode": 0x7B}, "task mapping", id="opcode-sign-extended"),
        pytest.param({"txn_id": 0x656}, "task mapping", id="txn-id-truncated"),
        pytest.param(
            {"src_id": 0xE56, "txn_id": 0x123},
            "task mapping",
            id="identities-swapped",
        ),
        pytest.param(
            {"snp_hit_release_idx": 0},
            "release metadata",
            id="no-hit-index-zero",
        ),
        pytest.param(
            {"snp_hit_release": 1},
            "release metadata",
            id="false-release-hit",
        ),
        pytest.param(
            {"snp_hit_release_meta_tag_err": 1},
            "release metadata",
            id="unmatched-error-bit",
        ),
    ],
)
def test_checker_rejects_wrong_projection_then_accepts_correct_control(
    wrong_fields, board
):
    checker = RxsnpChecker()
    checker.offer(A_OFFSET)
    first = _observe(
        checker,
        1,
        offered=A_OFFSET,
        source=A_OFFSET_WIRE,
        ready=False,
    )
    assert (first.accepted, first.delivered) == (A_OFFSET.uid, None)

    with pytest.raises(ScoreboardMismatch, match=board):
        _observe(
            checker,
            2,
            ready=True,
            task={**A_OFFSET_TASK, **wrong_fields},
        )
    assert checker.pending == (A_OFFSET.uid,)

    delivered = _observe(checker, 2, ready=True, task=A_OFFSET_TASK)
    assert (delivered.accepted, delivered.delivered) == (None, A_OFFSET.uid)
    for cycle in (3, 4):
        quiet = _observe(checker, cycle, ready=True)
        assert quiet.accepted is None and quiet.delivered is None
        assert not quiet.target_valid
    terminal = checker.terminal(1, 2, 2)
    assert terminal.accepted == terminal.delivered == (A_OFFSET.uid,)


def test_checker_distinguishes_previous_history_from_current_repl_resp():
    matching = replace(
        IDLE_SLOTS[0],
        valid=True,
        set=0x2B3,
        meta_tag=0x12,
        meta_dirty=1,
        meta_state=1,
        w_rprobeacklast=1,
        w_repl_resp=1,
    )
    slots = _with_slot(matching, 0)

    checker = RxsnpChecker()
    checker.offer(A)
    assert _observe(checker, 1, offered=A, ready=False, slots=slots).accepted == A.uid
    assert checker.history_nest[0] == 1
    delivered = _observe(checker, 2, ready=True, task=A_HIT_TASK, slots=slots)
    assert delivered.delivered == A.uid
    assert delivered.hit_slots == (0,)

    current_only = RxsnpChecker()
    current_only.offer(A)
    before = _with_slot(replace(matching, w_repl_resp=0), 0)
    assert (
        _observe(current_only, 1, offered=A, ready=False, slots=before).accepted
        == A.uid
    )
    assert current_only.history_nest[0] == 0
    with pytest.raises(ScoreboardMismatch, match="release metadata"):
        _observe(
            current_only,
            2,
            ready=True,
            task=A_HIT_TASK,
            slots=slots,
        )
    assert current_only.pending == (A.uid,)
    correct = _observe(
        current_only,
        2,
        ready=True,
        task=A_NO_HIT_TASK,
        slots=slots,
    )
    assert correct.delivered == A.uid
    assert correct.hit_slots == ()


def test_checker_rejects_ready_when_two_entries_are_pending():
    checker = RxsnpChecker()
    checker.offer(A)
    checker.offer(B)
    assert _observe(checker, 1, offered=A, ready=False).accepted == A.uid
    assert (
        _observe(
            checker,
            2,
            offered=B,
            ready=False,
            task=A_NO_HIT_TASK,
        ).accepted
        == B.uid
    )
    assert checker.pending == (A.uid, B.uid)

    with pytest.raises(ScoreboardMismatch, match="queue handshake"):
        _observe(
            checker,
            3,
            source_ready=True,
            ready=True,
            task=A_NO_HIT_TASK,
        )
    assert checker.pending == (A.uid, B.uid)
    delivered = _observe(
        checker,
        3,
        source_ready=False,
        ready=True,
        task=A_NO_HIT_TASK,
    )
    assert delivered.delivered == A.uid
    assert checker.pending == (B.uid,)
