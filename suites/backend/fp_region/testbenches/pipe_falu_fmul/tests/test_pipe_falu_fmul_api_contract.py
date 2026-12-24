"""Interface-level contract checks for the transaction API (no DUT behavior).

This stage implements the transaction boundary only: legal-domain validation,
unknown/missing field rejection, and the separation between emission,
acceptance, response and completion.  These tests assert that boundary; they do
not claim any FALU/FMUL behavior.  They are therefore ``selftest`` only.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.bundle import INPUT_CHANNELS
from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.driver import _issue_values
from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import Flush, M2Writeback, TransactionError, Uop, falu_uop


@pytest.mark.selftest
def test_minimal_uop_is_legal_and_covers_every_issue_port():
    """The minimal legal transaction maps onto the complete issue channel."""
    uop = falu_uop(rob_value=0x5A, pdest=0x11)
    assert uop.identity() == (0, 0x5A, 0, 0)
    assert uop.validate() is uop

    driven = set(_issue_values(uop)) | {"in_is0Next_valid"}
    assert driven == set(INPUT_CHANNELS["issue"])
    assert not set(INPUT_CHANNELS["issue"]) - driven


@pytest.mark.selftest
@pytest.mark.parametrize(
    "overrides",
    [
        {"robIdx_value": 1 << 8},
        {"uopIdx": 1 << 3},
        {"opcode": 1 << 12},
        {"latency": 1 << 3},
        {"pdest": 1 << 8},
        {"fmaSrc3Wait": 1 << 2},
        {"bypassDelay": (0, 0, 1 << 2)},
        {"bypassSource": (0, 1 << 4, 0)},
        {"loadDependency": ((0, 0, 0), (0, 0, 0), (0, 0, 1 << 2))},
    ],
)
def test_uop_rejects_out_of_domain_values(overrides):
    with pytest.raises(TransactionError):
        falu_uop(rob_value=1, **overrides)


@pytest.mark.selftest
def test_uop_rejects_wrong_tuple_shape():
    with pytest.raises(TransactionError):
        falu_uop(rob_value=1, psrc=(1, 2))
    with pytest.raises(TransactionError):
        falu_uop(rob_value=1, fpRen=[1, 1, 1])
    with pytest.raises(TransactionError):
        falu_uop(rob_value=1, loadDependency=((0, 0, 0), (0, 0, 0)))


@pytest.mark.selftest
def test_uop_rejects_unknown_field():
    with pytest.raises(TypeError):
        falu_uop(rob_value=1, not_a_port=1)


@pytest.mark.selftest
def test_flush_and_m2_reject_out_of_domain_values():
    Flush(valid=1, robIdx_value=0xFF, level=1)
    with pytest.raises(TransactionError):
        Flush(valid=2)
    with pytest.raises(TransactionError):
        Flush(robIdx_value=1 << 8)
    M2Writeback(wen=1, pdest=0xFF, loadDependency=(3, 3, 3))
    with pytest.raises(TransactionError):
        M2Writeback(loadDependency=(0, 0, 4))


@pytest.mark.selftest
def test_transaction_error_is_value_error():
    """Callers can catch the boundary error by its generic base class."""
    assert issubclass(TransactionError, ValueError)
    assert Uop.SCALAR_FIELDS and Uop.SOURCE_FIELDS
