"""Transaction API contract self-checks.

These are facility checks: they prove legal-domain validation, the split
between request emission and real acceptance, and the response/completion
accounting.  They do not claim that all FusionDecoder functional scenarios
have been verified.
"""

import pytest

from suites.backend.ctrl.testbenches.fusion_decoder.transactions import (
    InstructionPair,
    TRACEABILITY,
    TransactionContractError,
    decode_instruction,
    expected_acceptance,
    expected_acceptance_pairs,
)


PAIR0_WORD0 = 0x02001293
PAIR0_WORD1 = 0x0202D293


@pytest.mark.selftest
def test_pair_transaction_rejects_unknown_and_missing_keys():
    with pytest.raises(TransactionContractError, match="unknown pair transaction keys"):
        InstructionPair.from_mapping(
            {"pair": 0, "first_word": 0, "second_word": 0, "bogus": 1}
        )
    with pytest.raises(TransactionContractError, match="missing pair transaction keys"):
        InstructionPair.from_mapping({"pair": 0, "first_word": 0})


@pytest.mark.selftest
def test_pair_transaction_rejects_illegal_encodings_and_relations():
    with pytest.raises(TransactionContractError, match="pair must be in 0..6"):
        InstructionPair(pair=7, first_word=0, second_word=0)
    with pytest.raises(TransactionContractError, match="first_word must be an unsigned 32-bit"):
        InstructionPair(pair=0, first_word=1 << 32, second_word=0)
    with pytest.raises(TransactionContractError, match="ready must be a 0/1 level"):
        InstructionPair(pair=0, first_word=0, second_word=0, ready=2)
    with pytest.raises(TransactionContractError, match="dec_optype must be an unsigned 12-bit"):
        InstructionPair(pair=0, first_word=0, second_word=0, dec_optype=1 << 12)


@pytest.mark.selftest
def test_minimal_transaction_and_independent_predicates():
    request = InstructionPair(pair=0, first_word=PAIR0_WORD0, second_word=PAIR0_WORD1)
    assert request.ready == 1
    assert expected_acceptance(request)
    assert expected_acceptance_pairs(request) == (0,)

    waiting = InstructionPair(
        pair=3, first_word=PAIR0_WORD0, second_word=PAIR0_WORD1, ready=0
    )
    assert not expected_acceptance(waiting)
    assert expected_acceptance_pairs(waiting) == ()

    first = decode_instruction(PAIR0_WORD0)
    second = decode_instruction(PAIR0_WORD1)
    assert first.opcode == 0x13
    assert first.rd == 5
    assert first.rs1 == 0
    assert second.rd == 5
    assert second.rs1 == 5


@pytest.mark.selftest
def test_transaction_traceability_covers_declared_ids():
    for name, trace in TRACEABILITY.items():
        assert trace["requirements"], name
        assert trace["checkpoints"], name
        assert trace["scenarios"], name
        assert trace["observation"], name


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_offer_accept_and_response_are_distinct(fusion_decoder__env):
    env = fusion_decoder__env
    request = InstructionPair(pair=0, first_word=PAIR0_WORD0, second_word=PAIR0_WORD1)
    env.checker.expect_offered(1)
    env.checker.expect_transactions_accepted(1)
    env.checker.expect_completed(1)

    offer = await env.offer(request)
    assert offer.emitted
    assert env.checker.offered == 1
    assert env.checker.transactions_accepted == 0

    acceptance = await env.await_accept(offer)
    assert acceptance.accepted
    assert acceptance.expected_accepted
    assert env.checker.transactions_accepted == 1

    response = await env.await_response(acceptance)
    assert response.valid_matches_clear
    assert env.checker.completed == 1
    assert not env.checker.outstanding
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_ready_zero_offer_is_a_legal_wait_without_response_obligation(fusion_decoder__env):
    env = fusion_decoder__env
    request = InstructionPair(
        pair=2,
        first_word=PAIR0_WORD0,
        second_word=PAIR0_WORD1,
        ready=0,
    )
    env.checker.expect_offered(1)
    env.checker.expect_transactions_accepted(0)
    env.checker.expect_completed(0)

    offer = await env.offer(request)
    acceptance = await env.await_accept(offer)
    assert not acceptance.accepted
    assert env.checker.transactions_rejected == 1
    assert not env.checker.outstanding
    await env.finish()
