"""Bring-up smoke check for the real native IssueQueueFaluFmulFdiv_1 DUT.

This only proves that the registered native package instantiates, that the
fixture can reset it, and that the queue reports its reset (empty) state.  It
is not a functional scenario and carries no hardware-pass credit.
"""

import pytest


@pytest.mark.selftest
def test_native_dut_resets_to_empty(iq_falu_fmul_fdiv_1__native_dut):
    """The fixture-owned DUT is a real native instance in the reset state."""
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    dut = native_dut
    assert dut.out_validNum.AsInt32() == 0
    assert dut.out_deq_0_valid.AsInt32() == 0
    assert dut.out_canAccept.AsInt32() == 1
