"""Stage-9 transaction API contract self-checks for BitMapFreeList.

These nodes validate the stable transaction interface: exact request/output
field parsing (unknown/missing keys rejected), legal-domain relations, and the
distinction between launch, acceptance, response and completion on the real
native DUT.  They are marked ``selftest`` and ``envcheck`` so they do not
count as DUT functional coverage or scenario PASS.
"""

import pytest
from toffee import ScoreboardMismatch

from checker import CheckerError
from transactions import (
    CandidateSnapshot,
    CycleObservation,
    CycleRequest,
    CycleTransaction,
    LegalDomainError,
    MissingFieldError,
    TransactionError,
    TransactionStage,
    UnknownFieldError,
)

INITIAL = CandidateSnapshot(
    allocate_slots=(0, 1, 2),
    can_allocate=(True, True, True),
)

PORT_FIELDS = {
    "io_allocateSlot_0": 0,
    "io_allocateSlot_1": 1,
    "io_allocateSlot_2": 2,
    "io_canAllocate_0": 1,
    "io_canAllocate_1": 1,
    "io_canAllocate_2": 1,
}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_from_fields_rejects_unknown_and_missing():
    """Exact request mapping parsing rejects unknown and missing fields."""

    request = CycleRequest.from_fields({"free_bitmap": 0x3F, "allocate_count": 1})
    assert request == CycleRequest(0x3F, 1)

    with pytest.raises(UnknownFieldError, match="extra"):
        CycleRequest.from_fields(
            {"free_bitmap": 0x3F, "allocate_count": 0, "extra": 1}
        )
    with pytest.raises(MissingFieldError, match="allocate_count"):
        CycleRequest.from_fields({"free_bitmap": 0x3F})
    with pytest.raises(MissingFieldError, match="free_bitmap"):
        CycleRequest.from_fields({"allocate_count": 0})
    with pytest.raises(TypeError, match="mapping"):
        CycleRequest.from_fields([("free_bitmap", 0x3F)])


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_legal_domain_relations():
    """Legal-domain relations reject over-allocation and bitmap violations."""

    valid = CycleRequest(0x3F, 3).validate_legal(
        valid_prefix_len=3, reserved_mask=0x3F, allocated_mask=0
    )
    assert valid == CycleRequest(0x3F, 3)

    with pytest.raises(LegalDomainError, match="exceeds contiguous valid prefix"):
        CycleRequest(0x3F, 2).validate_legal(valid_prefix_len=1)
    with pytest.raises(LegalDomainError, match="reserved cached slots"):
        CycleRequest(0x3E, 0).validate_legal(reserved_mask=0x3F)
    with pytest.raises(LegalDomainError, match="allocated slots"):
        CycleRequest(0x3F, 0).validate_legal(allocated_mask=0x1)
    with pytest.raises(LegalDomainError, match="overlap"):
        CycleRequest(0x3F, 0).validate_legal(
            reserved_mask=0x1, allocated_mask=0x1
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_candidate_snapshot_strict_port_fields():
    """Expected snapshots accept exact port keys and reject bad values/keys."""

    snapshot = CandidateSnapshot.from_port_fields(PORT_FIELDS)
    assert snapshot.allocate_slots == (0, 1, 2)
    assert snapshot.can_allocate == (True, True, True)
    assert snapshot.to_port_fields() == PORT_FIELDS

    with pytest.raises(UnknownFieldError, match="extra"):
        CandidateSnapshot.from_port_fields({**PORT_FIELDS, "extra": 0})

    missing = dict(PORT_FIELDS)
    missing.pop("io_canAllocate_2")
    with pytest.raises(MissingFieldError, match="io_canAllocate_2"):
        CandidateSnapshot.from_port_fields(missing)

    bad = dict(PORT_FIELDS)
    bad["io_canAllocate_0"] = 2
    with pytest.raises(LegalDomainError, match="can_allocate"):
        CandidateSnapshot.from_port_fields(bad)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_lifecycle_rejects_stage_confusion():
    """Pure lifecycle: launch != accept != response != completion."""

    request = CycleRequest(0x3F, 1)
    transaction = CycleTransaction(0, request)
    assert transaction.stage is TransactionStage.LAUNCHED
    assert transaction.launched and not transaction.accepted

    with pytest.raises(TransactionError, match="not been accepted"):
        _ = transaction.observation
    with pytest.raises(TransactionError, match="before the RESPONDED"):
        _ = transaction.response

    reset_observation = CycleObservation(
        tick=1,
        phase="XPhase.RISING_STABLE",
        reset=True,
        request=request,
        outputs=INITIAL,
    )
    with pytest.raises(LegalDomainError, match="reset"):
        transaction.mark_accepted(reset_observation)
    assert transaction.stage is TransactionStage.LAUNCHED

    accepted_observation = CycleObservation(
        tick=2,
        phase="XPhase.RISING_STABLE",
        reset=False,
        request=request,
        outputs=INITIAL,
    )
    transaction.mark_accepted(accepted_observation)
    assert transaction.accepted and not transaction.responded
    assert transaction.accepted_tick == 2
    assert transaction.accepted_phase == "XPhase.RISING_STABLE"

    with pytest.raises(TransactionError, match="before response"):
        transaction.mark_completed(INITIAL)

    response = transaction.mark_responded()
    assert response == accepted_observation.outputs
    assert transaction.stage is TransactionStage.RESPONDED

    transaction.mark_completed(INITIAL)
    assert transaction.completed
    assert transaction.stage is TransactionStage.COMPLETED
    assert transaction.expected == INITIAL
    assert transaction.completed_tick == 2

    with pytest.raises(TransactionError, match="already completed"):
        transaction.mark_completed(INITIAL)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_rejects_mismatched_sampled_request():
    """Acceptance rejects a sampled request that differs from the launch."""

    transaction = CycleTransaction(0, CycleRequest(0x3F, 1))
    observation = CycleObservation(
        tick=1,
        phase="XPhase.RISING_STABLE",
        reset=False,
        request=CycleRequest(0x3F, 2),
        outputs=INITIAL,
    )
    with pytest.raises(TransactionError, match="does not match launched"):
        transaction.mark_accepted(observation)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_transaction_stages_positive(env):
    """Real DUT: explicit launch -> accept -> response -> complete stages."""

    await env.reset(expected=INITIAL)

    transaction = env.launch({"free_bitmap": 0x3F, "allocate_count": 1})
    assert transaction.stage is TransactionStage.LAUNCHED
    assert env.pending_transaction is transaction
    assert not transaction.accepted

    with pytest.raises(RuntimeError, match="launched but not accepted"):
        env.launch(CycleRequest(0x3F, 0))

    observation = await env.accept(transaction)
    assert transaction.stage is TransactionStage.ACCEPTED
    assert transaction.accepted and not transaction.responded
    assert transaction.accepted_tick == observation.tick
    assert "RISING_STABLE" in transaction.accepted_phase
    assert env.pending_transaction is None
    assert observation.request == CycleRequest(0x3F, 1)

    response = env.response(transaction)
    assert transaction.stage is TransactionStage.RESPONDED
    assert response.comparison_key() == INITIAL.comparison_key()

    env.complete(transaction, INITIAL)
    assert transaction.completed
    assert transaction.stage is TransactionStage.COMPLETED
    assert transaction.expected == INITIAL

    status = env.finish()
    assert status["requests_accepted"] == 3
    assert status["cycles_checked"] == 3
    assert status["snapshots_compared"] == 3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_launch_rejects_bad_fields_and_domain_before_clock(env):
    """Real DUT: unknown/missing fields and illegal domain fail at launch."""

    await env.reset(expected=INITIAL)
    transactions_before = len(env.transactions)

    with pytest.raises(UnknownFieldError, match="extra"):
        env.launch({"free_bitmap": 0x3F, "allocate_count": 0, "extra": 1})
    with pytest.raises(MissingFieldError, match="allocate_count"):
        env.launch({"free_bitmap": 0x3F})
    with pytest.raises(LegalDomainError, match="exceeds contiguous valid prefix"):
        env.launch(CycleRequest(0x3F, 2), valid_prefix_len=1)
    with pytest.raises(LegalDomainError, match="reserved cached slots"):
        env.launch(CycleRequest(0x3E, 0), reserved_mask=0x3F)
    with pytest.raises(LegalDomainError, match="allocated slots"):
        env.launch(CycleRequest(0x3F, 0), allocated_mask=0x1)

    assert env.pending_transaction is None
    assert len(env.transactions) == transactions_before

    observation = await env.step(
        {"free_bitmap": 0x3F, "allocate_count": 0},
        expected=INITIAL,
        valid_prefix_len=3,
        reserved_mask=0x3F,
        allocated_mask=0,
    )
    assert observation.request == CycleRequest(0x3F, 0)
    status = env.finish()
    assert status["requests_accepted"] == 3
    assert status["cycles_checked"] == 3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_launch_without_accept_rejected_by_finish(env):
    """Real DUT: a launched request is not accepted or completed by itself."""

    await env.reset(expected=INITIAL)
    transaction = env.launch(CycleRequest(0x3F, 0))
    assert transaction.stage is TransactionStage.LAUNCHED
    assert not transaction.accepted
    with pytest.raises(TransactionError, match="launched but not accepted"):
        env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_response_without_complete_rejected_by_finish(env):
    """Real DUT: reading a response is not completion without comparison."""

    await env.reset(expected=INITIAL)
    transaction = env.launch(CycleRequest(0x3F, 0))
    await env.accept(transaction)
    response = env.response(transaction)
    assert response.comparison_key() == INITIAL.comparison_key()
    assert transaction.responded and not transaction.completed
    with pytest.raises(CheckerError, match="unchecked accepted cycles"):
        env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_complete_rejects_wrong_expected(env):
    """Real DUT: completion compares against independent expected."""

    await env.reset(expected=INITIAL)
    transaction = env.launch(CycleRequest(0x3F, 0))
    await env.accept(transaction)
    env.response(transaction)
    wrong = CandidateSnapshot(
        allocate_slots=(9, 1, 2),
        can_allocate=(True, True, True),
    )
    with pytest.raises(ScoreboardMismatch, match="expected 9, actual 0"):
        env.complete(transaction, wrong)
    assert not transaction.completed
