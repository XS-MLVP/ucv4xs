"""Self-checks for the public Slice_3 transaction API.

These nodes verify admission and lifecycle behavior only.  They do not claim a
functional D-channel response from the DUT; the synthetic D value below is used
solely to exercise the public settlement path.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.slice3.env import (
    DExpectation,
    DResponse,
    DuplicateSourceError,
    InvalidTransactionStateError,
    OutstandingTransactionsError,
    TransactionLedger,
    TransactionState,
    minimal_legal_get,
)
from suites.cache.l2.testbenches.slice3.env.transactions import (
    ARequest,
    D_RESPONSE_FIELD_WIDTHS,
    TransactionValidationError,
)


def _d_fields(source: int) -> dict[str, int]:
    return {
        "opcode": 0,
        "param": 0,
        "source": source,
        "sink": 0,
        "denied": 0,
        "echo_isKeyword": 0,
        "data": 0,
        "corrupt": 0,
    }


def _d_widths(**overrides: int) -> dict[str, int]:
    widths = dict(D_RESPONSE_FIELD_WIDTHS)
    widths.update(overrides)
    return widths


@pytest.mark.selftest
@pytest.mark.envcheck
def test_a_request_admission_reports_missing_unknown_and_illegal_values():
    """Admission is exact and uses contract ranges rather than silent defaults."""
    valid = minimal_legal_get()
    assert valid.opcode == 4
    assert valid.size == 3
    assert valid.address == 0x2000

    missing = valid.to_mapping()
    missing.pop("corrupt")
    with pytest.raises(TransactionValidationError, match="missing=\\['corrupt'\\]"):
        ARequest.from_mapping(missing)

    unknown = valid.to_mapping()
    unknown["unexpected"] = 0
    with pytest.raises(TransactionValidationError, match="extra=\\['unexpected'\\]"):
        ARequest.from_mapping(unknown)

    wrong_type = valid.to_mapping()
    wrong_type["source"] = True
    with pytest.raises(TransactionValidationError, match="must be an int"):
        ARequest.from_mapping(wrong_type)

    out_of_range = valid.to_mapping()
    out_of_range["source"] = 1 << 8
    with pytest.raises(TransactionValidationError, match="8-bit unsigned range"):
        ARequest.from_mapping(out_of_range)

    reserved_opcode = valid.to_mapping()
    reserved_opcode["opcode"] = 8
    with pytest.raises(TransactionValidationError, match="opcode"):
        ARequest.from_mapping(reserved_opcode)

    oversized = valid.to_mapping()
    oversized["size"] = 7
    with pytest.raises(TransactionValidationError, match="64-byte L2 line"):
        ARequest.from_mapping(oversized)

    unaligned = valid.to_mapping()
    unaligned["address"] += 1
    with pytest.raises(TransactionValidationError, match="not aligned"):
        ARequest.from_mapping(unaligned)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_independent_d_expectation_does_not_record_sampled_widths(ut_check):
    """A narrower sample is visible, while the independent width stays intact."""
    expected = DExpectation.from_fields(_d_fields(0x23))
    actual = DResponse(fields=_d_fields(0x23), widths=_d_widths())

    assert expected.widths["data"] == 256
    ut_check(
        "M-API-WIDTH-SELFCHECK",
        expected=expected.comparable(),
        actual=actual.comparable(),
    )

    truncated = DResponse(
        fields=_d_fields(0x23),
        widths=_d_widths(data=128),
    )
    assert truncated.widths["data"] == 128
    with pytest.raises(ScoreboardMismatch, match="M-API-WIDTH-SELFCHECK"):
        ut_check(
            "M-API-WIDTH-SELFCHECK",
            expected=expected.comparable(),
            actual=truncated.comparable(),
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_ledger_enforces_state_order():
    """Offered -> accepted -> responded -> completed is the only live path."""
    request = minimal_legal_get()
    ledger = TransactionLedger()
    record = ledger.offer(request, object())

    assert record.state is TransactionState.OFFERED
    assert ledger.counts() == {
        "offered": 1,
        "accepted": 0,
        "responded": 0,
        "completed": 0,
        "cancelled": 0,
        "outstanding": 1,
        "unmatched_responses": 0,
    }
    with pytest.raises(OutstandingTransactionsError, match="uid=0:offered"):
        ledger.finish()

    response = DResponse(
        fields=_d_fields(request.source),
        widths=_d_widths(),
        tick=11,
    )
    with pytest.raises(InvalidTransactionStateError):
        record._mark_responded(response)

    class Acceptance:
        tick = 7

    record._mark_accepted(Acceptance())
    assert record.state is TransactionState.ACCEPTED
    assert record.tick == 7

    record._mark_responded(response)
    assert record.state is TransactionState.RESPONDED
    with pytest.raises(OutstandingTransactionsError, match="uid=0:responded"):
        ledger.finish()

    record._mark_completed()
    assert record.state is TransactionState.COMPLETED
    assert record.history == (
        TransactionState.OFFERED,
        TransactionState.ACCEPTED,
        TransactionState.RESPONDED,
        TransactionState.COMPLETED,
    )
    assert ledger.finish()["completed"] == 1


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_public_transaction_api_separates_offer_accept_response_and_finish(slice3_env):
    """The real DUT sees admission and acceptance before host-side settlement."""
    await slice3_env.reset()
    request = minimal_legal_get().to_mapping()

    slice3_env.check(
        "M-API-READY-DEFAULT",
        expected=1,
        actual=slice3_env.sample_outputs("a_out")["ready"].as_int(),
    )

    sampled_d = slice3_env.sample_d_response()
    assert dict(sampled_d.widths) == dict(D_RESPONSE_FIELD_WIDTHS)

    bad = dict(request)
    bad.pop("source")
    with pytest.raises(TransactionValidationError, match="missing=\\['source'\\]"):
        slice3_env.offer_a(bad)
    assert slice3_env.transaction_counts()["offered"] == 0

    offered = slice3_env.offer_a(request)
    assert offered.state is TransactionState.OFFERED
    assert slice3_env.transaction_counts()["accepted"] == 0
    assert slice3_env.transaction_counts()["outstanding"] == 1

    accepted = await slice3_env.accept_a(offered, timeout_seconds=10.0)
    assert accepted is offered
    assert accepted.state is TransactionState.ACCEPTED
    assert accepted.accepted_tick is not None
    assert slice3_env.transaction_counts()["accepted"] == 1

    duplicate = dict(request)
    duplicate["address"] += 0x40
    with pytest.raises(DuplicateSourceError, match="already owned"):
        slice3_env.offer_a(duplicate)
    assert slice3_env.transaction_counts()["offered"] == 1

    with pytest.raises(OutstandingTransactionsError, match="uid=0:accepted"):
        slice3_env.finish()

    # This synthetic value checks only public response/settlement semantics; it
    # is not evidence of a D-channel response produced by the real DUT.
    synthetic_fields = _d_fields(request["source"])
    synthetic = DResponse(
        fields=synthetic_fields,
        widths=_d_widths(),
        tick=accepted.accepted_tick,
    )
    accepted._mark_responded(synthetic)
    slice3_env.finish_a(
        accepted,
        expected=DExpectation.from_fields(synthetic_fields),
        checkpoint="M-API-STATE-SELFCHECK",
    )

    assert accepted.state is TransactionState.COMPLETED
    assert slice3_env.finish() == {
        "offered": 1,
        "accepted": 1,
        "responded": 1,
        "completed": 1,
        "cancelled": 0,
        "outstanding": 0,
        "unmatched_responses": 0,
    }
