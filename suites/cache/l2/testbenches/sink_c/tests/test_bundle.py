"""Real export and binding fault controls."""

import pytest

from ..env.bundle import DRIVE_PINS, INPUT_PINS, SinkCPorts
from ..coverage.snapshot import PIN_WIDTHS


@pytest.mark.selftest
def test_native_binding(sink_c_native_dut):
    ports = SinkCPorts(sink_c_native_dut)
    assert (len(INPUT_PINS), len(PIN_WIDTHS) - len(INPUT_PINS)) == (75, 115)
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
    assert not ports.capture()["io_c_valid"]


@pytest.mark.selftest
def test_missing_export_field(sink_c_native_dut):
    class MissingField:
        def GetXPort(self):
            return self

        def GetKeys(self):
            return set(sink_c_native_dut.GetXPort().GetKeys()) - {"io_c_bits_data"}

    with pytest.raises(ValueError, match="missing fields.*io_c_bits_data"):
        SinkCPorts(MissingField())
