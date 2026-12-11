"""Check native Bundle shape and Toffee driver ownership (CK-BIND)."""

from types import SimpleNamespace

import pytest
from toffee import Execution, XCommClockBackend

from suites.cache.l2.testbenches.arbiter.env import ArbiterBinding
from suites.cache.l2.testbenches.arbiter.env.driver import ArbiterInputDriver


pytestmark = [pytest.mark.selftest, pytest.mark.scenario("S-BIND")]


def test_native_export_inventory(arbiter_native_dut):
    binding = ArbiterBinding(arbiter_native_dut)
    assert len(binding.bundle.ingress) == 16
    assert binding.bundle.ingress[15].data.W() == 256
    assert binding.bundle.egress.data.W() == 256


@pytest.mark.parametrize("fault,diagnostic", [
    ("missing", r"missing native Python field io_in_15_bits_data"),
    ("alias", r"io_in_15_bits_data disagrees with its XPort"),
    ("direction", r"io_out_ready direction mismatch"),
    ("width", r"io_out_bits_data width mismatch"),
])
def test_binding_rejects_bad_export(arbiter_native_dut, monkeypatch, fault, diagnostic):
    if fault == "missing":
        monkeypatch.delattr(arbiter_native_dut, "io_in_15_bits_data")
    elif fault == "alias":
        monkeypatch.setitem(vars(arbiter_native_dut), "io_in_15_bits_data", arbiter_native_dut.io_in_14_bits_data)
    elif fault == "direction":
        monkeypatch.setattr(arbiter_native_dut.io_out_ready, "IsInIO", lambda: False)
    else:
        monkeypatch.setattr(arbiter_native_dut.io_out_bits_data, "W", lambda: 64)
    with pytest.raises(ValueError, match=diagnostic):
        ArbiterBinding(arbiter_native_dut)


async def test_conflicting_signal_claim(arbiter_native_dut):
    binding = ArbiterBinding(arbiter_native_dut)
    backend = XCommClockBackend(arbiter_native_dut.GetXClock())
    rival = ArbiterInputDriver(SimpleNamespace(inputs=(binding.bundle.egress.ready,)))
    owner = ArbiterInputDriver(binding)
    try:
        async with Execution(backend):
            async with owner:
                with pytest.raises((RuntimeError, ValueError), match=r"(?i)claim|own|driver"):
                    await rival.__aenter__()
            async with rival:
                pass
    finally:
        backend.close()
