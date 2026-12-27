"""Native lifecycle checks for generated TXDAT initialization and finish paths."""

import ctypes
import re
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.txdat.env.bundle import STATUS, TASK


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _register_fresh_dut(request, toffee_register_dut):
    from suites.cache.l2.dut.txdat import DUTTxdatDut

    dut = DUTTxdatDut(["txdat", "+verilator+seed+1"])
    request.addfinalizer(dut.Finish)
    toffee_register_dut(dut)
    dut.InitClock("clock")
    return dut


def _set_known_idle_inputs(dut, *, reset):
    for pin in TASK.values():
        getattr(dut, pin).ImmSet(0)
    for lane in STATUS:
        for pin in lane.values():
            getattr(dut, pin).ImmSet(0)
    dut.io_in_bits_data_data.ImmSet(0)
    dut.io_in_valid.ImmSet(0)
    dut.io_out_ready.ImmSet(0)
    dut.reset.ImmSet(reset)


def test_native_power_on_with_reset_low_then_reset(request, toffee_register_dut):
    """Evaluate generated initialization with reset low, then prove reset recovery."""
    dut = _register_fresh_dut(request, toffee_register_dut)
    _set_known_idle_inputs(dut, reset=0)
    dut.Step(1)

    dut.reset.ImmSet(1)
    dut.Step(1)
    dut.reset.ImmSet(0)
    dut.RefreshComb()

    assert int(dut.io_in_ready.value) == 1
    assert int(dut.io_out_valid.value) == 0
    assert int(dut.io_toReqArb_blockMSHRReqEntrance.value) == 0
    assert int(dut.io_toReqArb_blockSinkBReqEntrance.value) == 0


def test_native_finish_export_call(request, toffee_register_dut):
    """Invoke the generated DPI finish helper on a disposable native instance."""
    import suites.cache.l2.dut.txdat as txdat

    dut = _register_fresh_dut(request, toffee_register_dut)
    _set_known_idle_inputs(dut, reset=1)
    dut.Step(1)

    package = Path(txdat.__file__).resolve().parent
    # Picker gives the exported function a new suffix on each build.
    wrapper = (package / "TxdatDut_top.sv").read_text(encoding="utf-8")
    (symbol,) = re.findall(
        r'^\s*export\s+"DPI-C"\s+function\s+(finish_\w+)\s*;', wrapper, re.MULTILINE
    )
    image = ctypes.CDLL(str(package / "libUTTxdatDut.so"))
    finish = getattr(image, symbol)
    finish.argtypes = []
    finish.restype = None
    finish()

    assert int(dut.io_in_ready.value) == 1
