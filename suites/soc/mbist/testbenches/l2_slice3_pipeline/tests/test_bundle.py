"""Exercise checked binding and signal ownership on the native simulator."""

import csv
from pathlib import Path

import pytest
from toffee import Execution, XCommClockBackend

from suites.soc.mbist.testbenches.l2_slice3_pipeline.env.bundle import DRIVEN, OUTPUTS, PORTS, bind_ports, driver_pins
from suites.soc.mbist.testbenches.l2_slice3_pipeline.env.driver import SliceDriver


@pytest.mark.selftest
def test_native_port_manifest(l2_slice3_pipeline_native_dut):
    evidence = Path(__file__).with_name("ports.csv")
    with evidence.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == len(PORTS) == 35
    assert {row["name"]: (row["direction"] == "input", int(row["width"]))
            for row in rows} == PORTS
    bundle = bind_ports(l2_slice3_pipeline_native_dut)
    assert set(bundle.keys()) == PORTS.keys()
    assert len(driver_pins(bundle)) == len(set(DRIVEN)) == 14
    assert set(bundle.keys()) - set(DRIVEN) == {*OUTPUTS, "clock"}


@pytest.mark.selftest
async def test_native_driver_claim_conflict(l2_slice3_pipeline_native_dut):
    bundle = bind_ports(l2_slice3_pipeline_native_dut)
    backend = XCommClockBackend(l2_slice3_pipeline_native_dut.GetXClock())
    driver = SliceDriver(bundle)
    try:
        async with Execution(backend, drivers=[driver]):
            with pytest.raises((RuntimeError, ValueError), match="(?i)claim|own|conflict|already"):
                async with SliceDriver(bundle):
                    pytest.fail("Overlapping native signal claims were accepted")
        async with Execution(backend, drivers=[SliceDriver(bundle)]):
            pass
    finally:
        backend.close()


@pytest.mark.selftest
@pytest.mark.parametrize(("name", "replacement", "message"), [
    ("mbist_array", None, "Missing native field mbist_array"),
    ("mbist_req", "mbist_all", "Duplicate native pin: mbist_all and mbist_req"),
], ids=["missing", "duplicate"])
def test_invalid_native_binding(l2_slice3_pipeline_native_dut, monkeypatch, name, replacement, message):
    pin = None if replacement is None else getattr(l2_slice3_pipeline_native_dut, replacement)
    monkeypatch.setitem(vars(l2_slice3_pipeline_native_dut), name, pin)
    with pytest.raises(ValueError, match=message):
        bind_ports(l2_slice3_pipeline_native_dut)


@pytest.mark.selftest
@pytest.mark.parametrize(("attribute", "replacement", "message"), [
    ("mWidth", 6, "mbist_array width"),
    ("mIOType", "Out", "mbist_array direction"),
], ids=["width", "direction"])
def test_native_metadata_drift(l2_slice3_pipeline_native_dut, monkeypatch, attribute, replacement, message):
    pin = l2_slice3_pipeline_native_dut.mbist_array
    value = replacement if isinstance(replacement, int) else getattr(pin, replacement)
    monkeypatch.setattr(pin, attribute, value)
    with pytest.raises(ValueError, match=message):
        bind_ports(l2_slice3_pipeline_native_dut)
