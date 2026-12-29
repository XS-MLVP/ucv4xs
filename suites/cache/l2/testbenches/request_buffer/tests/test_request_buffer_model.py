"""Frozen input histories and injected observations for the RequestBuffer oracle.

The transaction checks exercise the same ledger as the agent. The wait-mask
checks exercise a calculator and comparator on fixed samples. These tests
supply no native slot, waitMS, waitMP, or DUT functional coverage evidence.
"""

from dataclasses import replace
from types import MappingProxyType

import pytest

from suites.cache.l2.testbenches.request_buffer.checker import check_dependency_mask
from suites.cache.l2.testbenches.request_buffer.model import (
    DependencyExpectation,
    OrdinaryFlight,
    address_conflicts,
    dependency_expectation,
    effective_releases,
    next_dependency_mask,
)
from suites.cache.l2.testbenches.request_buffer.transactions import Expect, QUIET, Request, Window


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Input 1063 in the 271-dut-0 projection and the stage 10 CP-FLOW plan.
GET = Request(set=0, tag=0x2001, sourceId=144, reqSource=1)
GET_UID = (0, 144, 0)
IDLE = Expect(accept=False, output=False)


def test_unaccepted_offer_retry_and_same_edge_transfer(request_buffer_model, request_buffer_check_model_edge):
    model = request_buffer_model
    request_buffer_check_model_edge(1, Window(), IDLE)
    model.finish(0)

    offered = request_buffer_check_model_edge(2, Window(GET), IDLE)
    assert offered.offered == GET.task(GET_UID)
    assert offered.accepted is None and offered.transferred is None
    assert model.offered == {GET_UID: [(2, GET)]}
    assert model.uid(GET) == GET_UID
    with pytest.raises(AssertionError, match="insufficient accepts"):
        model.finish()

    checked = request_buffer_check_model_edge(
        3, Window(GET), Expect(accept=True, output=True, target=GET_UID),
        ingress_ready=True, presented=GET,
    )
    assert checked.accepted == checked.transferred == GET.task(GET_UID)
    assert model.offered == {GET_UID: [(2, GET), (3, GET)]}
    assert model.accepted == {GET_UID: GET}
    assert model.completed == {GET_UID: ("transfer", 3)}
    assert model.uid(GET) == (0, 144, 1)
    request_buffer_check_model_edge(4, Window(), IDLE)
    model.finish()


def test_backpressure_keeps_the_obligation_until_delivery(
    request_buffer_model, request_buffer_model_ledger, request_buffer_check_model_edge,
):
    model = request_buffer_model
    request_buffer_check_model_edge(
        1, Window(GET, ready=False), Expect(accept=True, output=False),
        ingress_ready=True,
    )
    held = Window(ready=False)
    visible = Expect(accept=False, output=True, target=GET_UID)
    for cycle in (2, 3):
        observed = request_buffer_check_model_edge(cycle, held, visible, presented=GET)
        assert observed.target == GET.task(GET_UID)
        assert observed.accepted is None and observed.transferred is None
        assert model.live == {GET_UID: GET}
        assert model.completed == {}
    assert request_buffer_model_ledger.first_valid == {GET_UID: 2}
    with pytest.raises(AssertionError, match=r"outstanding: \[\(0, 144, 0\)\]"):
        model.finish()

    delivered = request_buffer_check_model_edge(4, Window(), visible, presented=GET)
    assert delivered.transferred == GET.task(GET_UID)
    assert model.completed == {GET_UID: ("transfer", 4)}
    request_buffer_check_model_edge(5, Window(), IDLE)
    model.finish()


@pytest.mark.parametrize(
    ("presented", "target", "diagnostic"),
    [
        (replace(GET, tag=0x2002), GET_UID, r"output\.tag: expected 8193, observed 8194"),
        (replace(GET, sourceId=145), None, r"orphan or ambiguous source 145"),
        (GET, (0, 144, 1), r"identity: expected \(0, 144, 1\), observed \(0, 144, 0\)"),
    ],
    ids=["wrong-payload", "unknown-source", "wrong-generation"],
)
def test_wrong_delivery_preserves_pending_obligation(
    request_buffer_model, request_buffer_check_model_edge, presented, target, diagnostic,
):
    model = request_buffer_model
    request_buffer_check_model_edge(1, Window(GET, ready=False), Expect(accept=True), ingress_ready=True)

    with pytest.raises(AssertionError, match=diagnostic):
        request_buffer_check_model_edge(2, Window(), Expect(output=True, target=target), presented=presented)
    assert model.live == {GET_UID: GET}
    assert model.completed == {}

    request_buffer_check_model_edge(2, Window(), Expect(output=True, target=GET_UID), presented=GET)
    model.finish()
    with pytest.raises(AssertionError, match=r"orphan or ambiguous source 144"):
        request_buffer_check_model_edge(3, Window(), Expect(output=True), presented=GET)
    assert model.completed == {GET_UID: ("transfer", 2)}
    request_buffer_check_model_edge(3, Window(), IDLE)
    model.finish()


@pytest.mark.parametrize("choose_new", [False, True], ids=["previous", "new"])
def test_either_eligible_uid_can_transfer_on_a_simultaneous_accept(
    request_buffer_model, request_buffer_check_model_edge, choose_new,
):
    model = request_buffer_model
    new_get = Request(set=0, tag=0x2002, sourceId=145, reqSource=1)
    new_uid = (0, 145, 0)
    request_buffer_check_model_edge(1, Window(GET, ready=False), Expect(accept=True), ingress_ready=True)

    handoff = Window(new_get)
    expect_handoff = Expect(accept=True, output=True)
    plan = model.predict(handoff, expect_handoff, ingress_accepted=True)
    assert plan.permitted == {GET_UID, new_uid}
    assert plan.pending == {GET_UID: GET, new_uid: new_get}
    assert model.live == {GET_UID: GET}

    chosen, remaining = (new_get, GET) if choose_new else (GET, new_get)
    chosen_uid, remaining_uid = (new_uid, GET_UID) if choose_new else (GET_UID, new_uid)
    edge = request_buffer_check_model_edge(2, handoff, expect_handoff, ingress_ready=True, presented=chosen)
    assert edge.accepted == new_get.task(new_uid)
    assert edge.transferred == chosen.task(chosen_uid)
    assert model.live == {remaining_uid: remaining}
    with pytest.raises(AssertionError, match="outstanding"):
        model.finish(minimum=2)

    edge = request_buffer_check_model_edge(3, Window(), Expect(output=True), presented=remaining)
    assert edge.transferred == remaining.task(remaining_uid)
    assert model.completed == {chosen_uid: ("transfer", 2), remaining_uid: ("transfer", 3)}
    request_buffer_check_model_edge(4, Window(), IDLE)
    model.finish(minimum=2)


def test_reset_cancels_old_uid_and_same_source_starts_new_epoch(
    request_buffer_model, request_buffer_check_model_edge,
):
    model = request_buffer_model
    request_buffer_check_model_edge(1, Window(GET, ready=False), Expect(accept=True), ingress_ready=True)
    request_buffer_check_model_edge(2, Window(reset=True), IDLE)
    request_buffer_check_model_edge(3, Window(reset=True), IDLE)
    assert model.epoch == 1
    assert model.live == {}
    assert model.cancelled == {GET_UID}
    assert model.completed == {}
    model.finish()

    request_buffer_check_model_edge(4, Window(), IDLE)
    new_get = replace(GET, tag=0x2004)
    new_uid = (1, 144, 0)
    recovery = Window(new_get)
    with pytest.raises(AssertionError, match=r"output\.tag: expected 8196, observed 8193"):
        request_buffer_check_model_edge(5, recovery, Expect(accept=True, output=True, target=new_uid),
                         ingress_ready=True, presented=GET)
    with pytest.raises(AssertionError, match=r"identity: expected \(0, 144, 0\), observed \(1, 144, 0\)"):
        request_buffer_check_model_edge(5, recovery, Expect(accept=True, output=True, target=GET_UID),
                         ingress_ready=True, presented=new_get)
    assert model.accepted == {GET_UID: GET}

    edge = request_buffer_check_model_edge(5, recovery, Expect(accept=True, output=True, target=new_uid),
                            ingress_ready=True, presented=new_get)
    assert edge.accepted == edge.transferred == new_get.task(new_uid)
    assert model.accepted == {GET_UID: GET, new_uid: new_get}
    assert model.cancelled == {GET_UID}
    assert model.completed == {new_uid: ("transfer", 5)}
    request_buffer_check_model_edge(6, Window(), IDLE)
    model.finish(minimum=2)


# The accepted fourth Get and ordinary TXREQ at 1065/1071 in 271-cases.json.
# Generation zero names the first allocation observed in this frozen history.
# The Acquire and full set of conflict-relevant rows are from 271-dut-0.json
# at 1088. MSHRCtl.scala:134-153 binds the TXREQ entry to the feedback index.
W_ADDRESS = 0x80100000
W_FLIGHT = OrdinaryFlight(txn_id=0x001, byte_address=W_ADDRESS, generation=0)
W_ACQUIRE = Request(
    set=0, tag=0x2004, sourceId=67, vaddr=8589950976, opcode=6, needHint=1, reqSource=2,
)
SHORT_FEEDBACK = (
    replace(QUIET, valid=True, req_tag=0x2001, meta_tag=74969723, channel=1),
    replace(QUIET, valid=True, req_tag=0x2004, meta_tag=74969723, channel=1),
    replace(QUIET, valid=True, req_tag=0x2002, meta_tag=74969723, channel=1),
    replace(QUIET, valid=True, req_tag=0x2003, meta_tag=74969723, channel=1),
) + (QUIET,) * 12
ACTIVE_W = MappingProxyType({(0, 1): W_FLIGHT})
# Same input lane at 1096, after both parent DAT beats.
W_RELEASE = replace(SHORT_FEEDBACK[1], will_free=True, grant=True, grant_last=True)


def test_live_dependency_requires_an_effective_release(request_buffer_model, request_buffer_check_model_edge):
    model = request_buffer_model
    uid = (0, 67, 0)
    waiting = Window(W_ACQUIRE, feedback=SHORT_FEEDBACK)
    accepted = request_buffer_check_model_edge(1, waiting, Expect(accept=True, output=False), ingress_ready=True)
    assert accepted.accepted == W_ACQUIRE.task(uid)
    assert model.dependencies == {uid: 0x0002}

    invalid_feedback = (
        SHORT_FEEDBACK[0], replace(W_RELEASE, valid=False), *SHORT_FEEDBACK[2:]
    )
    blocked = Window(feedback=invalid_feedback)
    with pytest.raises(AssertionError, match=r"^blocked UID \(0, 67, 0\)$"):
        request_buffer_check_model_edge(2, blocked, Expect(output=True), presented=W_ACQUIRE)
    request_buffer_check_model_edge(2, blocked, IDLE)
    assert model.dependencies == {uid: 0x0002}

    release = Window(feedback=(SHORT_FEEDBACK[0], W_RELEASE, *SHORT_FEEDBACK[2:]))
    request_buffer_check_model_edge(3, release, replace(IDLE, release=(1,)))
    assert model.dependencies == {uid: 0}
    delivered = request_buffer_check_model_edge(4, Window(), Expect(output=True, target=uid), presented=W_ACQUIRE)
    assert delivered.transferred == W_ACQUIRE.task(uid)
    request_buffer_check_model_edge(5, Window(), IDLE)
    model.finish()


def test_short_residency_exact_mask_and_wrong_slot_control():
    assert W_FLIGHT.location() == (0, 1)
    expected = dependency_expectation(
        W_ACQUIRE, accepted_get_address=W_ADDRESS, flight=W_FLIGHT,
        active=ACTIVE_W, feedback=SHORT_FEEDBACK,
    )
    assert expected == DependencyExpectation(value=0x0002, known_bits=0xFFFF)
    check_dependency_mask(expected, 0x0002)
    with pytest.raises(AssertionError, match="expected 0x0002 on 0xffff, observed 0x0008"):
        check_dependency_mask(expected, 0x0008)
    with pytest.raises(AssertionError, match="expected 0x0002 on 0xffff, observed 0x000a"):
        check_dependency_mask(expected, 0x000A)


def test_partial_evidence_checks_only_the_proven_bit():
    expected = dependency_expectation(
        W_ACQUIRE, accepted_get_address=W_ADDRESS, flight=W_FLIGHT,
        active=ACTIVE_W, feedback=(None, SHORT_FEEDBACK[1]) + (None,) * 14,
    )
    assert expected == DependencyExpectation(value=0x0002, known_bits=0x0002)
    check_dependency_mask(expected, 0x0002)
    check_dependency_mask(expected, 0x000A)
    with pytest.raises(AssertionError, match="expected 0x0002 on 0x0002, observed 0x0008"):
        check_dependency_mask(expected, 0x0008)


@pytest.mark.parametrize(
    ("txn_id", "diagnostic"),
    [
        (0x101, "outside the ordinary CHI slice request class"),
        (0x801, "outside the ordinary CHI slice request class"),
        (0x201, "must share a block"),
        (0x010, "outside the MSHR vector"),
    ],
    ids=["stash", "mmio", "other-slice", "entry-outside-vector"],
)
def test_short_residency_rejects_wrong_txreq_class_or_location(txn_id, diagnostic):
    with pytest.raises(ValueError, match=diagnostic):
        dependency_expectation(
            W_ACQUIRE, accepted_get_address=W_ADDRESS, flight=replace(W_FLIGHT, txn_id=txn_id),
            active=ACTIVE_W, feedback=SHORT_FEEDBACK,
        )


def test_short_residency_rejects_stale_txreq_generation_and_wrong_block():
    reused = replace(W_FLIGHT, generation=1)
    with pytest.raises(ValueError, match="generation is absent or has been reused"):
        dependency_expectation(
            W_ACQUIRE, accepted_get_address=W_ADDRESS, flight=W_FLIGHT,
            active={(0, 1): reused}, feedback=SHORT_FEEDBACK,
        )
    with pytest.raises(ValueError, match="must share a block"):
        dependency_expectation(
            W_ACQUIRE, accepted_get_address=0x800C0000, flight=W_FLIGHT,
            active=ACTIVE_W, feedback=SHORT_FEEDBACK,
        )


@pytest.mark.parametrize(
    ("need_release", "expected"), [(False, 0x0002), (True, 0x000A)],
    ids=["unqualified-meta-tag", "active-release-meta-tag"],
)
def test_replacement_tag_is_only_a_conflict_with_release_obligation(need_release, expected):
    row = replace(SHORT_FEEDBACK[3], meta_tag=0x2004, need_release=need_release)
    feedback = (*SHORT_FEEDBACK[:3], row, *SHORT_FEEDBACK[4:])
    assert address_conflicts(W_ACQUIRE, feedback) == expected


@pytest.mark.parametrize(
    ("row", "released", "remaining"),
    [
        (W_RELEASE, 0x0002, 0x0008),
        (replace(W_RELEASE, valid=False), 0, 0x000A),
        (replace(SHORT_FEEDBACK[1], valid=False), 0, 0x000A),
    ],
    ids=["valid-release", "invalid-stale-will-free", "valid-dropped"],
)
def test_ordinary_wait_updates_only_on_effective_release(row, released, remaining):
    feedback = (SHORT_FEEDBACK[0], row, *SHORT_FEEDBACK[2:])
    assert effective_releases(feedback) == released
    assert next_dependency_mask(0x000A, feedback) == remaining


def test_explicit_recompute_takes_current_addresses_instead_of_only_clearing():
    # In this synthetic history entry 1 releases, entry 3 no longer matches,
    # and entry 5 begins to conflict. The script chooses the recompute window.
    old_mask = 0x000A
    newcomer = replace(QUIET, valid=True, req_tag=0x2004, channel=1)
    feedback = (
        SHORT_FEEDBACK[0], W_RELEASE, *SHORT_FEEDBACK[2:5], newcomer, *SHORT_FEEDBACK[6:]
    )
    ordinary = next_dependency_mask(old_mask, feedback)
    recomputed = next_dependency_mask(old_mask, feedback, recompute_for=W_ACQUIRE)
    assert ordinary == 0x0008
    expected = DependencyExpectation(value=0x0020, known_bits=0xFFFF)
    check_dependency_mask(expected, recomputed)
    with pytest.raises(AssertionError, match="expected 0x0020 on 0xffff, observed 0x0008"):
        check_dependency_mask(expected, ordinary)
    with pytest.raises(AssertionError, match="expected 0x0020 on 0xffff, observed 0x000a"):
        check_dependency_mask(expected, old_mask)
