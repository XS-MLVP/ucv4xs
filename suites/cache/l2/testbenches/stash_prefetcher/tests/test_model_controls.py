"""Snapshot-only controls for the stage 10 frozen O1 and O2 samples."""

import pytest

from suites.cache.l2.testbenches.stash_prefetcher.checker import ContractViolation
from suites.cache.l2.testbenches.stash_prefetcher.coverage import Edge, Stable
from suites.cache.l2.testbenches.stash_prefetcher.transactions import Cycle, Hint, ResponseProbe


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Verification spec, stage 10, "固定样本和成对错误规则". This O2 vector
# characterizes the public DefaultConfig leaf. It is independent of the Python
# model's constants and receipt construction. The tests use no native fixture.
ADDRESS = 0x0000_1234_5600
OTHER_ADDRESS = 0x0000_1234_5640
RAW_BYTE_ADDRESS = 0xABCD_0123_4567_89AB
LEAF_BYTE_ADDRESS = 0x0123_4567_89AB

FIXED_VECTOR = {
    "addr": ADDRESS,
    "txnID": 0x000,
    "opcode": 0x22,
    "size": 6,
    "qos": 0,
    "tgtID": 0,
    "likelyshared": 0,
    "allowRetry": 0,
    "order": 0,
    "pCrdType": 0,
    "memAttr_allocate": 1,
    "memAttr_cacheable": 1,
    "memAttr_device": 0,
    "memAttr_ewa": 1,
    "snpAttr": 1,
    "expCompAck": 0,
}


def request(addr, txn_id):
    return {**FIXED_VECTOR, "addr": addr, "txnID": txn_id}


def observe(oracle, cycle, plan, *, tx=None, before_ready=False, after_ready=False):
    """Submit scripted observations. Ready levels and payload are case inputs."""
    oracle.validate_stimulus(plan)
    hint = plan.hint
    before = Edge(
        cycle=cycle, reset=False,
        hint_valid=hint is not None and hint.valid,
        hint_enable=hint is not None and hint.enabled,
        hint_addr=0 if hint is None else hint.addr,
        tx_ready=plan.tx_ready, tx=tx,
        rsp_valid=plan.response_valid, rsp_ready=before_ready, rsp_id=plan.response_id,
    )
    # These controls exercise post-edge response readiness. Request payload
    # and ownership are compared from the pre-edge snapshot.
    after = Stable(cycle, False, None, plan.response_id, after_ready)
    return oracle.consume(before, after, plan)


def offer(oracle, cycle, hint, **snapshot):
    assert observe(oracle, cycle, Cycle(hint=hint, tx_ready=False), **snapshot) == (None, None)


def complete(oracle, cycle, receipt):
    issued, completed = observe(
        oracle, cycle, Cycle(response=receipt, forbid_tx=True), before_ready=True,
    )
    assert issued is None
    assert completed is receipt


def test_frozen_full_vector_and_quiet_window(stash_prefetcher_reference_model):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(ADDRESS, 101, expected_id=0x000))
    assert oracle.ledger.outstanding == {101}

    receipt, done = observe(
        oracle, 2, Cycle(accept_uid=101), tx=FIXED_VECTOR, after_ready=True,
    )
    assert done is None
    assert (receipt.uid, receipt.epoch, receipt.generation, receipt.cycle, receipt.txn_id) == (
        101, 0, 1, 2, 0x000,
    )
    assert len(receipt.fields) == 16
    assert dict(receipt.fields) == FIXED_VECTOR
    assert not oracle.ledger.pending
    assert oracle.ledger.outstanding == {101}

    complete(oracle, 3, receipt)
    assert oracle.ledger.completed == {101}
    assert observe(oracle, 4, Cycle(forbid_tx=True)) == (None, None)
    oracle.assert_settled()


@pytest.mark.parametrize(
    ("bad_vector", "diagnostic"),
    [
        ({**FIXED_VECTOR, "allowRetry": 1}, "request fields for UID 101 at cycle 2"),
        ({key: value for key, value in FIXED_VECTOR.items() if key != "expCompAck"},
         r"^request fields:"),
    ],
    ids=("wrong-allow-retry", "missing-exp-comp-ack"),
)
def test_bad_request_vector_rejected_before_receipt(stash_prefetcher_reference_model, bad_vector, diagnostic):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(ADDRESS, 101, expected_id=0x000))
    with pytest.raises(ContractViolation, match=diagnostic):
        observe(oracle, 2, Cycle(accept_uid=101), tx=bad_vector, after_ready=True)
    assert set(oracle.ledger.pending) == {101}
    assert not oracle.ledger.accepted
    assert not oracle.ledger.inflight
    receipt, _ = observe(oracle, 2, Cycle(accept_uid=101), tx=FIXED_VECTOR, after_ready=True)
    complete(oracle, 3, receipt)
    oracle.assert_settled()


@pytest.mark.parametrize(
    ("raw", "uid", "expected_byte"),
    [
        (0xABCD_0123_4567_89AB, 111, 0x0123_4567_89AB),
        (0xABCD_0123_4567_89AA, 112, 0x0123_4567_89AA),
    ],
    ids=("lsb-one", "lsb-zero"),
)
def test_address_preserves_low_48_byte_value(stash_prefetcher_reference_model, raw, uid, expected_byte):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(raw, uid, expected_id=0x000))
    receipt, _ = observe(
        oracle, 2, Cycle(accept_uid=uid), tx=request(expected_byte, 0x000), after_ready=True,
    )
    assert receipt.fields["addr"] == expected_byte
    complete(oracle, 3, receipt)
    oracle.assert_settled()


@pytest.mark.parametrize(
    "wrong_addr",
    [0x0004_8D15_9E26, 0x0123_4567_8980, 0x4567_89AB, 0xABCD_0123_4567_89AB],
    ids=("line-number", "line-aligned", "low-32-bits", "unclipped-hint"),
)
def test_wrong_address_rules_fail_at_payload_comparison(stash_prefetcher_reference_model, wrong_addr):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(RAW_BYTE_ADDRESS, 111, expected_id=0x000))
    with pytest.raises(ContractViolation, match="request fields for UID 111 at cycle 2") as failure:
        observe(oracle, 2, Cycle(accept_uid=111), tx=request(wrong_addr, 0x000), after_ready=True)
    assert "addr" in str(failure.value)
    assert set(oracle.ledger.pending) == {111}
    assert not oracle.ledger.accepted
    receipt, _ = observe(
        oracle, 2, Cycle(accept_uid=111), tx=request(LEAF_BYTE_ADDRESS, 0x000), after_ready=True,
    )
    complete(oracle, 3, receipt)
    oracle.assert_settled()


@pytest.mark.parametrize(
    ("alias", "wrong_mask"),
    [(0x101, 0x0FF), (0x801, 0x7FF)],
    ids=("low-byte-alias", "top-bit-alias"),
)
def test_response_lookup_uses_full_id(stash_prefetcher_reference_model, alias, wrong_mask):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(OTHER_ADDRESS, 201, expected_id=0x001))
    owner, _ = observe(oracle, 2, Cycle(accept_uid=201), tx=request(OTHER_ADDRESS, 0x001))
    probe = Cycle(response=ResponseProbe(alias, valid=True), forbid_tx=True)
    # Both wrong algorithms would map the unowned probe to the live ID.
    assert (alias & wrong_mask) == 0x001
    with pytest.raises(ContractViolation, match=f"pre-edge response ready for {alias:#05x}"):
        observe(oracle, 3, probe, before_ready=True, after_ready=True)
    assert observe(oracle, 3, probe) == (None, None)
    assert oracle.ledger.inflight == {0x001: owner}
    assert not oracle.ledger.completed
    complete(oracle, 4, owner)
    oracle.assert_settled()


@pytest.mark.parametrize(
    ("before_ready", "after_ready", "diagnostic"),
    [
        (True, True, "pre-edge response ready for 0x000"),
        (False, False, "post-edge response ready for 0x000"),
    ],
    ids=("register-before-looking-up", "hide-post-edge-eligibility"),
)
def test_first_issue_same_id_probe_uses_pre_edge_ownership(
    stash_prefetcher_reference_model, before_ready, after_ready, diagnostic,
):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(ADDRESS, 101, expected_id=0x000))
    plan = Cycle(accept_uid=101, response=ResponseProbe(0x000, valid=True))
    with pytest.raises(ContractViolation, match=diagnostic):
        observe(oracle, 2, plan, tx=FIXED_VECTOR, before_ready=before_ready, after_ready=after_ready)
    assert set(oracle.ledger.pending) == {101}
    assert not oracle.ledger.inflight
    assert not oracle.ledger.completed

    receipt, done = observe(oracle, 2, plan, tx=FIXED_VECTOR, after_ready=True)
    assert done is None
    assert oracle.ledger.inflight == {0x000: receipt}
    assert not oracle.ledger.completed
    complete(oracle, 3, receipt)
    assert oracle.ledger.completed == {101}
    oracle.assert_settled()


def test_first_issue_preserves_other_id_concurrent_completion(stash_prefetcher_reference_model):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(OTHER_ADDRESS, 201, expected_id=0x001))
    old, _ = observe(oracle, 2, Cycle(accept_uid=201), tx=request(OTHER_ADDRESS, 0x001))
    offer(oracle, 3, Hint(ADDRESS, 101, expected_id=0x000))
    plan = Cycle(accept_uid=101, response=old)
    with pytest.raises(ContractViolation, match="pre-edge response ready for 0x001"):
        observe(oracle, 4, plan, tx=FIXED_VECTOR, before_ready=False)
    assert oracle.ledger.inflight == {0x001: old}
    assert set(oracle.ledger.pending) == {101}
    newest, done = observe(oracle, 4, plan, tx=FIXED_VECTOR, before_ready=True)
    assert done is old
    assert (newest.uid, newest.txn_id) == (101, 0x000)
    assert oracle.ledger.completed == {201}
    assert oracle.ledger.inflight == {0x000: newest}
    complete(oracle, 5, newest)
    assert oracle.ledger.completed == {101, 201}
    oracle.assert_settled()


@pytest.mark.parametrize("first_uid", [301, 302], ids=("older", "younger"))
def test_free_selection_accepts_either_eligible_uid(stash_prefetcher_reference_model, first_uid):
    oracle = stash_prefetcher_reference_model
    addresses = {301: ADDRESS, 302: OTHER_ADDRESS}
    offer(oracle, 1, Hint(ADDRESS, 301))
    offer(oracle, 2, Hint(OTHER_ADDRESS, 302), tx=request(ADDRESS, 0x00D))
    first_address = addresses[first_uid]
    (other_uid,) = addresses.keys() - {first_uid}
    first, _ = observe(oracle, 3, Cycle(), tx=request(first_address, 0x00D))
    assert (first.uid, first.txn_id) == (first_uid, 0x00D)
    assert set(oracle.ledger.pending) == {other_uid}
    assert set(oracle.ledger.inflight) == {0x00D}
    other, _ = observe(oracle, 4, Cycle(), tx=request(addresses[other_uid], 0x009))
    assert (other.uid, other.txn_id) == (other_uid, 0x009)
    complete(oracle, 5, other)
    complete(oracle, 6, first)
    oracle.assert_settled()


def test_ambiguous_wait_has_no_owner_and_fire_requires_one(stash_prefetcher_reference_model):
    oracle = stash_prefetcher_reference_model
    waiting = request(ADDRESS, 0x00D)
    offer(oracle, 1, Hint(ADDRESS, 301))
    offer(oracle, 2, Hint(ADDRESS, 302), tx=waiting)
    assert observe(oracle, 3, Cycle(tx_ready=False), tx=waiting) == (None, None)
    with pytest.raises(ContractViolation, match="request ID 0x00d has 2 eligible pending UIDs"):
        observe(oracle, 4, Cycle(), tx=waiting)
    assert set(oracle.ledger.pending) == {301, 302}
    assert not oracle.ledger.accepted
    assert not oracle.ledger.inflight

    first, _ = observe(oracle, 4, Cycle(accept_uid=301), tx=waiting)
    second, _ = observe(oracle, 5, Cycle(accept_uid=302), tx=request(ADDRESS, 0x009))
    assert (first.uid, second.uid) == (301, 302)
    complete(oracle, 6, first)
    complete(oracle, 7, second)
    oracle.assert_settled()


def test_named_acceptance_rejects_a_different_candidate(stash_prefetcher_reference_model):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(ADDRESS, 301))
    offer(oracle, 2, Hint(OTHER_ADDRESS, 302), tx=request(ADDRESS, 0x00D))
    plan = Cycle(accept_uid=301)
    with pytest.raises(ContractViolation, match="request fields for UID 301 at cycle 3") as failure:
        observe(oracle, 3, plan, tx=request(OTHER_ADDRESS, 0x00D))
    assert "addr" in str(failure.value)
    assert set(oracle.ledger.pending) == {301, 302}
    assert not oracle.ledger.accepted
    first, _ = observe(oracle, 3, plan, tx=request(ADDRESS, 0x00D))
    other, _ = observe(oracle, 4, Cycle(accept_uid=302), tx=request(OTHER_ADDRESS, 0x009))
    assert (first.uid, other.uid) == (301, 302)
    complete(oracle, 5, first)
    complete(oracle, 6, other)
    oracle.assert_settled()


def test_missing_response_duplicate_feedback_and_double_terminal(stash_prefetcher_reference_model):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(ADDRESS, 101, expected_id=0x000))
    with pytest.raises(ContractViolation, match="missing request acceptance for UID 101"):
        observe(oracle, 2, Cycle(accept_uid=101))
    owner, _ = observe(oracle, 2, Cycle(accept_uid=101), tx=FIXED_VECTOR, after_ready=True)
    with pytest.raises(ContractViolation, match=r"unfinished transactions: .*response UIDs=\(101,\)"):
        oracle.assert_settled()
    assert oracle.ledger.inflight == {0x000: owner}
    complete(oracle, 3, owner)
    oracle.assert_settled()

    with pytest.raises(ContractViolation, match="response owner is stale, unknown or already consumed"):
        oracle.validate_stimulus(Cycle(response=owner))
    old_id_probe = Cycle(response=ResponseProbe(0x000, valid=True), forbid_tx=True)
    assert observe(oracle, 4, old_id_probe) == (None, None)
    assert oracle.ledger.completed == {101}

    oracle.ledger.cancelled.add(101)
    with pytest.raises(ContractViolation, match="every offered UID reaches one declared terminal state"):
        oracle.assert_settled()
    oracle.ledger.cancelled.remove(101)
    oracle.assert_settled()


def test_reset_cancels_pending_and_owned_uids_before_reuse(stash_prefetcher_reference_model):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(ADDRESS, 101, expected_id=0x000))
    old, _ = observe(oracle, 2, Cycle(accept_uid=101), tx=FIXED_VECTOR, after_ready=True)
    offer(oracle, 3, Hint(OTHER_ADDRESS, 401, expected_id=0x001), before_ready=True, after_ready=True)
    asserted = Stable(3, True, None, 0x000, False)
    with pytest.raises(ContractViolation, match="explicit reset cancellations"):
        oracle.verify_reset((101,), asserted)
    assert oracle.ledger.epoch == 0
    assert oracle.ledger.outstanding == {101, 401}
    oracle.verify_reset((101, 401), asserted)
    assert oracle.ledger.epoch == 1
    assert oracle.ledger.cancelled == {101, 401}
    assert not oracle.ledger.generations
    assert not oracle.ledger.consumed_ids
    oracle.assert_settled()

    old_id_probe = Cycle(response=ResponseProbe(0x000, valid=True), forbid_tx=True)
    assert observe(oracle, 4, old_id_probe) == (None, None)
    offer(oracle, 5, Hint(OTHER_ADDRESS, 402, expected_id=0x000))
    new, _ = observe(
        oracle, 6, Cycle(accept_uid=402), tx=request(OTHER_ADDRESS, 0x000), after_ready=True,
    )
    assert (new.uid, new.epoch, new.generation, new.txn_id) == (402, 1, 1, 0x000)
    with pytest.raises(ContractViolation, match=r"response owner is stale.*UID 101, epoch 0"):
        oracle.validate_stimulus(Cycle(response=old))
    assert oracle.ledger.inflight == {0x000: new}
    complete(oracle, 7, new)
    assert oracle.ledger.completed == {402}
    assert oracle.ledger.cancelled == {101, 401}
    oracle.assert_settled()


def test_same_epoch_reuse_rejects_previous_generation(stash_prefetcher_reference_model):
    oracle = stash_prefetcher_reference_model
    offer(oracle, 1, Hint(ADDRESS, 101, expected_id=0x000))
    old, _ = observe(oracle, 2, Cycle(accept_uid=101), tx=FIXED_VECTOR, after_ready=True)
    assert (old.epoch, old.generation) == (0, 1)
    complete(oracle, 3, old)
    offer(oracle, 4, Hint(OTHER_ADDRESS, 402, expected_id=0x000))
    new, _ = observe(
        oracle, 5, Cycle(accept_uid=402), tx=request(OTHER_ADDRESS, 0x000), after_ready=True,
    )
    assert (new.uid, new.epoch, new.generation, new.txn_id) == (402, 0, 2, 0x000)
    with pytest.raises(ContractViolation, match=r"response owner is stale.*UID 101, epoch 0"):
        oracle.validate_stimulus(Cycle(response=old))
    assert oracle.ledger.inflight == {0x000: new}
    assert oracle.ledger.completed == {101}
    complete(oracle, 6, new)
    assert oracle.ledger.completed == {101, 402}
    oracle.assert_settled()


@pytest.mark.parametrize("uid", [501, 502], ids=("first-case", "second-case"))
def test_model_fixture_starts_with_an_isolated_ledger(stash_prefetcher_reference_model, uid):
    oracle = stash_prefetcher_reference_model
    ledger = oracle.ledger
    assert ledger.epoch == 0
    assert not (
        ledger.pending or ledger.inflight or ledger.outstanding or ledger.accepted
        or ledger.generations or ledger.completed or ledger.dropped or ledger.cancelled
        or ledger.offered or ledger.consumed_ids
    )

    offer(oracle, 1, Hint(ADDRESS, uid, expected_id=0x000))
    receipt, _ = observe(oracle, 2, Cycle(accept_uid=uid), tx=FIXED_VECTOR, after_ready=True)
    complete(oracle, 3, receipt)
    oracle.assert_settled()
    # Finished cases retain history in their own ledger. A shared ledger fails
    # the pristine-state assertion when the next parametrized node starts.
    assert ledger.offered == ledger.completed == {uid}
    assert ledger.consumed_ids == {0x000}
    assert ledger.generations == {0x000: 1}
