import os
"""Native fixture smoke checks, without TXDAT scenario or coverage credit."""

import pytest


@pytest.mark.selftest
def test_native_reset(request, monkeypatch, record_property):
    """Check the SWIG constructor arguments and the native post-reset pins."""
    from suites.cache.l2.dut.txdat import DUTTxdatDut as DUTtxdat, libUT_TxdatDut as libUT_txdat

    native_constructor = libUT_txdat._UT_TxdatDut.new_DutUnifiedBase
    calls = []

    def observe_constructor(argv):
        calls.append(tuple(argv))
        return native_constructor(argv)

    with monkeypatch.context() as patch:
        patch.setattr(libUT_txdat._UT_TxdatDut, "new_DutUnifiedBase", observe_constructor)
        txdat_native_dut = request.getfixturevalue("txdat_native_dut")

    requested_seed = int(os.environ.get("UCV_SEED", "1"))
    expected_seed = 1 if requested_seed is None else int(requested_seed)
    assert calls == [("txdat", f"+verilator+seed+{expected_seed}")]
    record_property("txdat_constructor_argv", calls[0])
    assert type(txdat_native_dut) is DUTtxdat
    assert txdat_native_dut.reset.value == 0
    assert txdat_native_dut.io_in_valid.value == 0
    assert txdat_native_dut.io_out_ready.value == 0
    assert txdat_native_dut.io_in_ready.value == 1
    assert txdat_native_dut.io_out_valid.value == 0
    assert txdat_native_dut.GetXClock() is not None
