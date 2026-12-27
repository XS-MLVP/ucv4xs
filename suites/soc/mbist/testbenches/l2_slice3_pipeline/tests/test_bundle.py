"""Exercise checked binding and signal ownership on the native simulator."""

import re
from pathlib import Path

import pytest
from toffee import Agent, Execution, XCommClockBackend

from suites.soc.mbist.testbenches.l2_slice3_pipeline.env.bundle import DRIVEN, OUTPUTS, PORTS, bind_ports, driver_pins
from suites.soc.mbist.testbenches.l2_slice3_pipeline.env.driver import SliceDriver


def _spec_ports():
    spec = (
        Path(__file__).resolve().parents[3]
        / "docs/spec/design/l2_slice3_pipeline.md"
    )
    pattern = re.compile(
        r"^\|\s*`([^`]+)`\s*\|\s*(输入|输出)\s*\|\s*(\d+)\s*\|"
    )
    found = {}
    for line in spec.read_text(encoding="utf-8").splitlines():
        match = pattern.match(line)
        if match:
            name, direction, width = match.groups()
            found[name] = (direction == "输入", int(width))
    return found


@pytest.mark.selftest
def test_native_port_manifest(l2_slice3_pipeline_native_dut):
    expected = _spec_ports()
    assert len(expected) == len(PORTS) == 35
    assert sum(is_input for is_input, _ in expected.values()) == 15
    assert sum(not is_input for is_input, _ in expected.values()) == 20
    assert expected == dict(PORTS)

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
        async with Execution(backend, agents=[Agent("l2_slice3_pipeline", driver=driver)]):
            with pytest.raises(
                (RuntimeError, ValueError),
                match="(?i)claim|own|conflict|already",
            ):
                async with SliceDriver(bundle):
                    pytest.fail("Overlapping native signal claims were accepted")
        async with Execution(backend, agents=[Agent("l2_slice3_pipeline", driver=SliceDriver(bundle))]):
            pass
    finally:
        backend.close()


@pytest.mark.selftest
@pytest.mark.parametrize(
    ("name", "replacement", "message"),
    [
        ("mbist_array", None, "Missing native field mbist_array"),
        ("mbist_req", "mbist_all", "Duplicate native pin: mbist_all and mbist_req"),
    ],
    ids=["missing", "duplicate"],
)
def test_invalid_native_binding(
    l2_slice3_pipeline_native_dut, monkeypatch, name, replacement, message
):
    pin = None if replacement is None else getattr(l2_slice3_pipeline_native_dut, replacement)
    monkeypatch.setitem(vars(l2_slice3_pipeline_native_dut), name, pin)
    with pytest.raises(ValueError, match=message):
        bind_ports(l2_slice3_pipeline_native_dut)


@pytest.mark.selftest
@pytest.mark.parametrize(
    ("attribute", "replacement", "message"),
    [
        ("mWidth", 6, "mbist_array width"),
        ("mIOType", "Out", "mbist_array direction"),
    ],
    ids=["width", "direction"],
)
def test_native_metadata_drift(
    l2_slice3_pipeline_native_dut, monkeypatch, attribute, replacement, message
):
    pin = l2_slice3_pipeline_native_dut.mbist_array
    value = (
        replacement if isinstance(replacement, int) else getattr(pin, replacement)
    )
    monkeypatch.setattr(pin, attribute, value)
    with pytest.raises(ValueError, match=message):
        bind_ports(l2_slice3_pipeline_native_dut)
