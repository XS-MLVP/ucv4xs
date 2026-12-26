"""Self-check for the MemTrigger transaction API boundary and phases.

These are infrastructure checks (selftest/envcheck), not DUT functional
scenario coverage.  They verify that the stable transaction API rejects
unknown/missing/out-of-width fields before driving, distinguishes offer /
issue / acceptance / response / completion, and exposes the minimal legal
transaction with its spec-derived fixed expected value.
"""

from __future__ import annotations

import copy

import pytest

from env import (
    MemTriggerEnv,
    MemTriggerTransaction,
    TransactionResponse,
    TransactionTicket,
    TransactionValidationError,
    TriggerSlot,
    minimal_legal_transaction,
)
from env.bundle import idle_input_values


def _raw_minimal() -> dict:
    return copy.deepcopy(MemTriggerTransaction.minimal().to_bundle_values())


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_shape_validation_rejects_missing_unknown_and_width():
    minimal = minimal_legal_transaction()
    assert minimal == MemTriggerTransaction.minimal()
    assert minimal.to_bundle_values() == idle_input_values()

    missing_top = _raw_minimal()
    missing_top.pop("loadStore")
    with pytest.raises(TransactionValidationError, match="shape mismatch.*missing"):
        MemTriggerTransaction.from_mapping(missing_top)

    extra_top = _raw_minimal()
    extra_top["unexpected"] = 1
    with pytest.raises(TransactionValidationError, match="unknown field"):
        MemTriggerTransaction.from_mapping(extra_top)

    extra_csr = _raw_minimal()
    extra_csr["csr"]["extraControl"] = 1
    with pytest.raises(TransactionValidationError, match="unknown field"):
        MemTriggerTransaction.from_mapping(extra_csr)

    missing_slot = _raw_minimal()
    missing_slot["csr"]["slots"][0].pop("tdata2")
    with pytest.raises(TransactionValidationError, match="missing field"):
        MemTriggerTransaction.from_mapping(missing_slot)

    extra_slot = _raw_minimal()
    extra_slot["csr"]["slots"][2]["reserved"] = 0
    with pytest.raises(TransactionValidationError, match="unknown field"):
        MemTriggerTransaction.from_mapping(extra_slot)

    wrong_slot_count = _raw_minimal()
    wrong_slot_count["csr"]["slots"] = wrong_slot_count["csr"]["slots"][:3]
    with pytest.raises(TransactionValidationError, match="exactly 4 slots"):
        MemTriggerTransaction.from_mapping(wrong_slot_count)

    wrong_enable_count = _raw_minimal()
    wrong_enable_count["csr"]["tEnableVec"] = (0, 0, 0)
    with pytest.raises(TransactionValidationError, match="exactly 4 values"):
        MemTriggerTransaction.from_mapping(wrong_enable_count)

    bad_vaddr = _raw_minimal()
    bad_vaddr["loadStore"]["vaddr"] = 1 << 50
    with pytest.raises(TransactionValidationError, match="50-bit unsigned"):
        MemTriggerTransaction.from_mapping(bad_vaddr)

    bad_mask = _raw_minimal()
    bad_mask["loadStore"]["mask"] = 1 << 16
    with pytest.raises(TransactionValidationError, match="16-bit unsigned"):
        MemTriggerTransaction.from_mapping(bad_mask)

    bad_match_type = _raw_minimal()
    bad_match_type["csr"]["slots"][1]["matchType"] = 4
    with pytest.raises(TransactionValidationError, match="2-bit unsigned"):
        MemTriggerTransaction.from_mapping(bad_match_type)

    bad_action = _raw_minimal()
    bad_action["csr"]["slots"][0]["action"] = 16
    with pytest.raises(TransactionValidationError, match="4-bit unsigned"):
        MemTriggerTransaction.from_mapping(bad_action)

    bad_tdata2 = _raw_minimal()
    bad_tdata2["csr"]["slots"][3]["tdata2"] = 1 << 64
    with pytest.raises(TransactionValidationError, match="64-bit unsigned"):
        MemTriggerTransaction.from_mapping(bad_tdata2)

    negative = _raw_minimal()
    negative["csr"]["tEnableVec"] = (0, -1, 0, 0)
    with pytest.raises(TransactionValidationError, match="1-bit unsigned"):
        MemTriggerTransaction.from_mapping(negative)

    with pytest.raises(TransactionValidationError, match="shape mismatch"):
        MemTriggerEnv.validate(42)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_and_positive_transactions_have_fixed_expected(env):
    minimal = minimal_legal_transaction()
    result = await env.apply(minimal)
    assert result.checked is True
    assert result.passed is True
    assert result.expected == 0xF
    assert result.actual == 0xF
    assert result.basis == "inferred"

    match_request = MemTriggerTransaction(
        slots=(
            TriggerSlot(match_type=0, action=1, load=1, tdata2=0x20),
            TriggerSlot(),
            TriggerSlot(),
            TriggerSlot(),
        ),
        t_enable_vec=(1, 0, 0, 0),
        vaddr=0x20,
    )
    match_result = await env.apply(match_request)
    assert match_result.checked is True
    assert match_result.passed is True
    assert match_result.expected == 0x1
    assert match_result.actual == 0x1

    summary = await env.finish()
    assert summary["ledger"]["offered"] == 2
    assert summary["ledger"]["issued"] == 2
    assert summary["ledger"]["accepted"] == 2
    assert summary["ledger"]["observed"] == 2
    assert summary["ledger"]["checked"] == 2
    assert summary["ledger"]["completed"] == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_transaction_phases_are_distinct_and_ordered(env):
    ticket = await env.issue(minimal_legal_transaction())
    assert isinstance(ticket, TransactionTicket)
    assert env.ledger["offered"] == 1
    assert env.ledger["issued"] == 1
    assert env.ledger["accepted"] == 1
    assert env.ledger["observed"] == 0
    assert env.ledger["checked"] == 0
    assert env.ledger["completed"] == 0
    with pytest.raises(AssertionError, match="have no observation"):
        await env.finish()

    response = await env.receive(ticket)
    assert isinstance(response, TransactionResponse)
    assert env.ledger["observed"] == 1
    assert env.ledger["checked"] == 0
    assert env.ledger["completed"] == 0
    assert response.snapshot is env.last_snapshot
    assert response.snapshot.trigger_action == 0xF
    with pytest.raises(RuntimeError, match="already-received"):
        await env.receive(ticket)
    with pytest.raises(AssertionError, match="neither checked nor recorded open"):
        await env.finish()

    result = env.complete(response)
    assert result.checked is True
    assert result.passed is True
    assert result.expected == 0xF
    assert result.actual == 0xF
    assert env.ledger["checked"] == 1
    assert env.ledger["completed"] == 1
    with pytest.raises(RuntimeError, match="already-completed"):
        env.complete(response)

    summary = await env.finish()
    assert summary["ledger"]["completed"] == 1
    assert summary["checker"]["passed"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_invalid_api_request_is_rejected_before_drive(env):
    raw = _raw_minimal()
    raw["loadStore"]["unknownField"] = 1
    with pytest.raises(TransactionValidationError, match="unknown field"):
        await env.apply(raw)
    assert env.ledger["offered"] == 1
    assert env.ledger["issued"] == 0
    assert env.ledger["accepted"] == 0
    assert env.ledger["observed"] == 0
    assert env.monitor.captured_count == 0
    with pytest.raises(AssertionError, match="were not accepted"):
        await env.finish()
