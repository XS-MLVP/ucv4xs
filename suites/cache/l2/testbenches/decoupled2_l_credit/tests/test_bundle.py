"""Validate the generated native bundle boundary and exclusive ownership."""

from types import SimpleNamespace

import pytest
import toffee

from suites.cache.l2.testbenches.decoupled2_l_credit.env import CreditBundle, CreditInputDriver, PORT_OWNERS, PORTS


pytestmark = pytest.mark.selftest


def test_native_bundle_mapping(decoupled2_l_credit_native_dut):
    ports = CreditBundle(decoupled2_l_credit_native_dut).ports
    assert isinstance(ports, toffee.Bundle)
    assert tuple(ports) == tuple(PORTS)
    assert len(ports) == 38
    assert sum(signal.W() == 0 for signal in ports.values()) == 21
    assert sum(signal.IsOutIO() for signal in ports.values()) == 4
    for name, signal in ports.items():
        assert signal is getattr(decoupled2_l_credit_native_dut, name), name
        assert (signal.W() or 1) == PORTS[name].width, name
    assert {name for name, owner in PORT_OWNERS.items() if owner == "execution"} == {"clock"}
    assert sum(owner == "input-driver" for owner in PORT_OWNERS.values()) == 33
    assert sum(owner == "monitor" for owner in PORT_OWNERS.values()) == 4


def test_bundle_rejects_missing_and_wrong_ports(decoupled2_l_credit_native_dut):
    native_fields = {name: getattr(decoupled2_l_credit_native_dut, name) for name in PORTS}

    missing = dict(native_fields)
    missing.pop("io_in_bits_mpam_partID")
    with pytest.raises(ValueError, match="missing ports.*io_in_bits_mpam_partID"):
        CreditBundle(SimpleNamespace(**missing))

    wrong_width = native_fields | {"io_in_bits_qos": decoupled2_l_credit_native_dut.io_state_state}
    with pytest.raises(ValueError, match="io_in_bits_qos width mismatch"):
        CreditBundle(SimpleNamespace(**wrong_width))

    wrong_direction = native_fields | {"reset": decoupled2_l_credit_native_dut.io_in_ready}
    with pytest.raises(ValueError, match="reset direction mismatch"):
        CreditBundle(SimpleNamespace(**wrong_direction))


async def test_bundle_driver_rejects_duplicate_claim_and_output(decoupled2_l_credit_native_dut):
    bundle = CreditBundle(decoupled2_l_credit_native_dut)
    driver = CreditInputDriver(bundle)
    duplicate = CreditInputDriver(CreditBundle(decoupled2_l_credit_native_dut))

    class InvalidOutputDriver(toffee.SignalDriver):
        async def send(self, request):
            raise AssertionError("an output driver must never send")

    output_driver = InvalidOutputDriver([bundle.ports["io_out_flitv"]], name="invalid")
    backend = toffee.XCommClockBackend(decoupled2_l_credit_native_dut.GetXClock())
    try:
        async with toffee.Execution(backend, agents=[toffee.Agent("decoupled2_l_credit", driver=driver)]):
            with pytest.raises(RuntimeError, match="(?i)claim|already|driv"):
                async with duplicate:
                    pytest.fail("a second driver acquired a native input")
            with pytest.raises(ValueError, match="cannot drive DUT outputs"):
                async with output_driver:
                    pytest.fail("driver acquired an output")
        async with toffee.Execution(backend, agents=[toffee.Agent("decoupled2_l_credit", driver=duplicate)]):
            pass
    finally:
        backend.close()
