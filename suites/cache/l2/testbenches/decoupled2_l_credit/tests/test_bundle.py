"""Inspect the installed binding API and native scalar representation."""

import importlib.metadata
import inspect
import warnings

import pytest
import toffee


@pytest.mark.selftest
def test_installed_bundle_api(decoupled2_l_credit_native_dut):
    names = ("Bundle", "Signal", "Signals", "SignalDriver", "Execution", "XCommClockBackend")
    distributions = importlib.metadata.packages_distributions().get("toffee", ())
    details = [f"module={toffee.__file__}"]
    details.extend(f"{name}=={importlib.metadata.version(name)}" for name in distributions)
    for name in names:
        obj = getattr(toffee, name, None)
        if obj is None:
            details.append(f"{name}=missing")
            continue
        details.append(f"{name}{inspect.signature(obj)}")
        if name in ("Bundle", "Signal", "SignalDriver"):
            details.append(inspect.getsource(obj))
    for public_type in ("Execution", "XCommClockBackend", "SamplingMonitor", "Agent", "Scoreboard"):
        obj = getattr(toffee, public_type)
        for method, member in inspect.getmembers(obj, callable):
            if method.startswith("_") and method not in ("__aenter__", "__aexit__", "__call__"):
                continue
            details.append(f"{public_type}.{method}{inspect.signature(member)}")
    for trigger in ("RisingEdge", "FallingEdge", "CombStable", "BeforeRisingEdge", "AfterRisingEdge"):
        obj = getattr(toffee, trigger, None)
        if obj is not None:
            details.append(f"{trigger}{inspect.signature(obj)}")
    details.append(
        f"native W: reset={decoupled2_l_credit_native_dut.reset.W()}, state={decoupled2_l_credit_native_dut.io_state_state.W()}, "
        f"flit={decoupled2_l_credit_native_dut.io_out_flit.W()}"
    )
    details.extend(
        inspect.getsource(getattr(toffee.XCommClockBackend, name))
        for name in ("sample_comb_stable", "sample_drive_stable", "run_until", "_convert_native_result")
    )
    details.append(inspect.getsource(toffee.SamplingMonitor))
    from suites.cache.l2.testbenches.decoupled2_l_credit.coverage import RESET

    group = RESET.instantiate("decoupled2_l_credit.probe", capture=False)
    details.append(inspect.getsource(type(group).sample))
    details.append(inspect.getsource(type(group).report))
    warnings.warn("\n".join(details), stacklevel=1)
    assert decoupled2_l_credit_native_dut.io_out_flit.W() == 162


@pytest.mark.selftest
def test_native_bundle_mapping(decoupled2_l_credit_native_dut):
    from suites.cache.l2.testbenches.decoupled2_l_credit.env import CreditBundle, PORTS, PORT_OWNERS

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


@pytest.mark.selftest
def test_bundle_rejects_invalid_ports(decoupled2_l_credit_native_dut):
    from types import SimpleNamespace

    from suites.cache.l2.testbenches.decoupled2_l_credit.env import CreditBundle, PORTS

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


@pytest.mark.selftest
async def test_bundle_driver_claim(decoupled2_l_credit_native_dut):
    from suites.cache.l2.testbenches.decoupled2_l_credit.env import CreditBundle, CreditInputDriver

    bundle = CreditBundle(decoupled2_l_credit_native_dut)
    driver = CreditInputDriver(bundle)
    duplicate = CreditInputDriver(CreditBundle(decoupled2_l_credit_native_dut))
    class InvalidOutputDriver(toffee.SignalDriver):
        async def send(self, request):
            raise AssertionError("an output driver must never send")

    output_driver = InvalidOutputDriver([bundle.ports["io_out_flitv"]], name="invalid")
    backend = toffee.XCommClockBackend(decoupled2_l_credit_native_dut.GetXClock())
    try:
        async with toffee.Execution(backend, drivers=[driver]):
            with pytest.raises(RuntimeError, match="(?i)claim|already|driv"):
                async with duplicate:
                    pytest.fail("a second driver acquired a native input")
            with pytest.raises(ValueError, match="cannot drive DUT outputs"):
                async with output_driver:
                    pytest.fail("driver acquired an output")
        async with toffee.Execution(backend, drivers=[duplicate]):
            pass
    finally:
        backend.close()
