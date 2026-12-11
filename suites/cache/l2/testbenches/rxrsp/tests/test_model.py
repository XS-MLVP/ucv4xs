"""Fixed-answer and discriminating-control checks for the RXRSP model."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.rxrsp.transactions import RxrspRequest, RxrspResponse


I2 = (
    RxrspRequest(
        valid=1, src_id=0x415, txn_id=0x05A, opcode=0x10,
        resp_err=1, resp=4, db_id=0xA69, pcrd_type=8, trace_tag=0,
    ),
    RxrspRequest(
        valid=1, src_id=0x415, txn_id=0x15A, opcode=0x10,
        resp_err=1, resp=4, db_id=0xA69, pcrd_type=8, trace_tag=0,
    ),
)
I2_EXPECTED = RxrspResponse(
    valid=1, mshr_id=0x5A, chi_opcode=0x10, src_id=0x415,
    db_id=0xA69, resp=4, pcrd_type=8, resp_err=1, trace_tag=0,
)

A = RxrspRequest(
    valid=1, src_id=0x415, txn_id=0x9C3, opcode=0x10,
    resp_err=1, resp=4, db_id=0xA69, pcrd_type=8, trace_tag=0,
)
A_EXPECTED = RxrspResponse(
    valid=1, mshr_id=0xC3, chi_opcode=0x10, src_id=0x415,
    db_id=0xA69, resp=4, pcrd_type=8, resp_err=1, trace_tag=0,
)
B = RxrspRequest(
    valid=1, src_id=0x26A, txn_id=0x16E, opcode=0x0F,
    resp_err=2, resp=1, db_id=0x356, pcrd_type=7, trace_tag=1,
)
B_EXPECTED = RxrspResponse(
    valid=1, mshr_id=0x6E, chi_opcode=0x0F, src_id=0x26A,
    db_id=0x356, resp=1, pcrd_type=7, resp_err=2, trace_tag=1,
)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_fixed_i2_answers_do_not_alias_full_identity(rxrsp_rxrsp_model):
    obligations = [rxrsp_rxrsp_model.plan(request) for request in I2]
    assert [item.expected for item in obligations] == [I2_EXPECTED, I2_EXPECTED]
    assert [item.drive.position for item in obligations] == [1, 2]
    for item in obligations:
        rxrsp_rxrsp_model.check(item, I2_EXPECTED)
    rxrsp_rxrsp_model.finish(obligations, observed_positions=(1, 2))

    full_identity_mutant = replace(I2_EXPECTED, mshr_id=0x5B)
    with pytest.raises(AssertionError, match="model response mismatch"):
        rxrsp_rxrsp_model.check(obligations[1], full_identity_mutant)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_fixed_h1_h3_answers_cover_valid_levels_and_distinct_fields(rxrsp_rxrsp_model):
    samples = (
        (A, A_EXPECTED),
        (replace(A, valid=0), replace(A_EXPECTED, valid=0)),
        (B, B_EXPECTED),
        (replace(B, valid=0), replace(B_EXPECTED, valid=0)),
    )
    obligations = [rxrsp_rxrsp_model.plan(request) for request, _ in samples]
    for obligation, (_, expected) in zip(obligations, samples):
        assert obligation.expected == expected
        rxrsp_rxrsp_model.check(obligation, expected)
    rxrsp_rxrsp_model.finish(obligations, observed_positions=(1, 2, 3, 4))

    swapped = replace(B_EXPECTED, resp=2, resp_err=1)
    with pytest.raises(AssertionError, match="model response mismatch"):
        rxrsp_rxrsp_model.check(obligations[2], swapped)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_wrong_visible_bit_is_rejected(rxrsp_rxrsp_model):
    obligation = rxrsp_rxrsp_model.plan(A)
    wrong_view = replace(A_EXPECTED, mshr_id=A_EXPECTED.mshr_id ^ 1)
    with pytest.raises(AssertionError, match="model response mismatch"):
        rxrsp_rxrsp_model.check(obligation, wrong_view)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_stale_response_is_rejected(rxrsp_rxrsp_model):
    first = rxrsp_rxrsp_model.plan(A)
    second = rxrsp_rxrsp_model.plan(B)
    rxrsp_rxrsp_model.check(first, A_EXPECTED)
    with pytest.raises(AssertionError, match="model response mismatch"):
        rxrsp_rxrsp_model.check(second, A_EXPECTED)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_missing_observation_is_rejected(rxrsp_rxrsp_model):
    obligations = [rxrsp_rxrsp_model.plan(A), rxrsp_rxrsp_model.plan(B)]
    rxrsp_rxrsp_model.check(obligations[0], A_EXPECTED)
    with pytest.raises(AssertionError, match="missing model observation"):
        rxrsp_rxrsp_model.finish(obligations, observed_positions=(1,))
