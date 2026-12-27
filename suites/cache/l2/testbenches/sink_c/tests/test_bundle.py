"""Real SinkC export and binding fault controls."""

from dataclasses import dataclass

import pytest

from suites.cache.l2.testbenches.sink_c.env.bundle import DRIVE_PINS, INPUT_PINS, SinkCPorts
from suites.cache.l2.testbenches.sink_c.env.coverage_snapshot import PIN_WIDTHS


@pytest.mark.selftest
def test_native_binding(sink_c_native_dut):
    ports = SinkCPorts(sink_c_native_dut)
    assert (len(INPUT_PINS), len(PIN_WIDTHS) - len(INPUT_PINS)) == (75, 115)
    assert len(PIN_WIDTHS) == 190
    owner = object()
    ports.claim(owner, DRIVE_PINS)
    data = (1 << 255) + 0xA7
    ports.drive(owner, {"io_c_bits_data": data})
    assert ports.capture().c("data") == data
    with pytest.raises(ValueError, match="claim conflict on reset"):
        ports.claim(object(), ["reset"])
    with pytest.raises(ValueError, match="duplicate drive field"):
        ports.claim(owner, ["reset", "reset"])
    with pytest.raises(ValueError, match="clock is not a driveable"):
        ports.claim(owner, ["clock"])
    with pytest.raises(ValueError, match="no drive claim"):
        ports.drive(object(), {"io_c_valid": 1})
    with pytest.raises(ValueError, match="invalid drive value"):
        ports.drive(owner, {"io_c_valid": 1, "io_c_bits_data": 1 << 256})
    with pytest.raises(ValueError, match="not a driveable"):
        ports.claim(owner, ["io_task_valid"])
    assert not ports.capture()["io_c_valid"]
    assert ports.capture().c("data") == data


@pytest.mark.selftest
def test_missing_and_unexpected_export_fields(sink_c_native_dut):
    class WrongExport:
        def GetXPort(self):
            return self

        def GetKeys(self):
            keys = set(sink_c_native_dut.GetXPort().GetKeys())
            return keys - {"io_c_bits_data"} | {"io_unexpected"}

    with pytest.raises(ValueError, match=r"missing fields.*io_c_bits_data.*unexpected fields.*io_unexpected"):
        SinkCPorts(WrongExport())


@dataclass
class _FakePin:
    this: int
    mWidth: int
    incoming: bool

    def IsInIO(self):
        return self.incoming

    def IsOutIO(self):
        return not self.incoming


class _FaultExport:
    def __init__(self, sink_c_native_dut, mutated_name, replacement):
        self._keys = set(sink_c_native_dut.GetXPort().GetKeys())
        for name in PIN_WIDTHS:
            pin = getattr(sink_c_native_dut, name)
            setattr(
                self,
                name,
                replacement if name == mutated_name else pin,
            )

    def GetXPort(self):
        return self

    def GetKeys(self):
        return self._keys


@pytest.mark.selftest
def test_width_direction_and_duplicate_handle_faults(sink_c_native_dut):
    original = getattr(sink_c_native_dut, "io_c_bits_data")
    with pytest.raises(ValueError, match=r"io_c_bits_data: expected width 256, got 255"):
        SinkCPorts(_FaultExport(
            sink_c_native_dut,
            "io_c_bits_data",
            _FakePin(int(original.this), 255, original.IsInIO()),
        ))

    original = getattr(sink_c_native_dut, "io_c_ready")
    with pytest.raises(ValueError, match=r"io_c_ready: expected DUT output"):
        SinkCPorts(_FaultExport(
            sink_c_native_dut,
            "io_c_ready",
            _FakePin(int(original.this), 1, True),
        ))

    original = getattr(sink_c_native_dut, "io_task_valid")
    with pytest.raises(ValueError, match=r"duplicate binding: .* and io_task_valid"):
        SinkCPorts(_FaultExport(
            sink_c_native_dut,
            "io_task_valid",
            _FakePin(int(getattr(sink_c_native_dut, "io_c_valid").this), 1, False),
        ))
