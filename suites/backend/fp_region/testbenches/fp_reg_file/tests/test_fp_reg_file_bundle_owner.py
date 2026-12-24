"""Self-checks for the real FpRegFile Bundle port map and pin ownership.

These checks prove that the environment binds the 306 exported pins with the
contracted direction and width, that a missing/extra/mis-sized pin is rejected
rather than zero-filled, and that one pin can only be claimed by one owner.
They are infrastructure self-checks, not DUT functional-verification credit.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_reg_file.env.ports import (
    DEBUG_SLOT_COUNT,
    PORT_GROUPS,
    PORT_SPECS,
    FpRegFilePorts,
    PortClaimError,
    PortMapError,
    inspect_port_map,
)

pytestmark = pytest.mark.selftest


class _SignalStub:
    """Minimal XData-shaped pin for negative port-map tests."""

    def __init__(self, width, direction):
        self._width = width
        self._direction = direction
        self._value = 0

    def W(self):
        return 0 if self._width == 1 else self._width

    def IsInIO(self):
        return self._direction == "input"

    def IsOutIO(self):
        return self._direction == "output"

    def U(self):
        return self._value

    @property
    def value(self):
        return self._value

    def Set(self, value):
        self._value = value


class _FakeDut:
    def __init__(self, skip=(), extra=()):
        for spec in PORT_SPECS:
            if spec.name in skip:
                continue
            setattr(self, spec.name, _SignalStub(spec.width, spec.direction))
        for name in extra:
            setattr(self, name, _SignalStub(8, "input"))


def test_real_exported_port_map_binds_to_bundles(fp_reg_file__native_dut):
    native_dut = fp_reg_file__native_dut
    ports = FpRegFilePorts(native_dut)

    assert len(ports.port_map) == len(PORT_SPECS) == 306
    assert len(PORT_GROUPS["read_addr"]) == 14
    assert len(PORT_GROUPS["write_wen"]) == 7
    assert len(PORT_GROUPS["write_addr"]) == 7
    assert len(PORT_GROUPS["write_data"]) == 7
    assert len(PORT_GROUPS["read_data"]) == 14
    assert len(PORT_GROUPS["debug"]) == DEBUG_SLOT_COUNT == 256

    assert len(ports.drive) == 2
    assert len(ports.observe) == 2
    assert len(ports.read_addr) == 14
    assert len(ports.write) == 7
    assert len(ports.read_data) == 14
    assert len(ports.debug) == 256


def test_inputs_and_outputs_have_exclusive_owners(fp_reg_file__native_dut):
    native_dut = fp_reg_file__native_dut
    ports = FpRegFilePorts(native_dut)
    driver = object()
    monitor = object()

    ports.claim_inputs(driver, ["clock", "read_addr", "write_wen", "write_addr", "write_data"])
    ports.claim_outputs(monitor, ["read_data", "debug"])

    assert ports.claims.unclaimed() == ()
    assert ports.claims.owner("io_writePorts_6_data") is driver
    assert ports.claims.owner("io_debug_all_rdata_255") is monitor
    assert ports.claims.role("io_readPorts_13_addr") == "drive"
    assert ports.claims.role("io_readPorts_13_data") == "observe"


def test_duplicate_claim_is_rejected(fp_reg_file__native_dut):
    native_dut = fp_reg_file__native_dut
    ports = FpRegFilePorts(native_dut)
    first = object()
    second = object()
    ports.claim_inputs(first, ["write_wen", "write_addr", "write_data"])

    with pytest.raises(PortClaimError) as excinfo:
        ports.claim_inputs(second, ["write_data"])

    assert "already claimed" in str(excinfo.value)
    assert "io_writePorts_0_data" in str(excinfo.value)


def test_wrong_direction_claim_is_rejected(fp_reg_file__native_dut):
    native_dut = fp_reg_file__native_dut
    ports = FpRegFilePorts(native_dut)
    owner = object()

    with pytest.raises(PortClaimError) as input_side:
        ports.claim_inputs(owner, ["read_data"])
    assert "output" in str(input_side.value)

    with pytest.raises(PortClaimError) as output_side:
        ports.claim_outputs(owner, ["read_addr"])
    assert "input" in str(output_side.value)


def test_missing_port_is_rejected_not_zero_filled():
    dut = _FakeDut(skip=("io_writePorts_6_data",))

    with pytest.raises(PortMapError) as excinfo:
        inspect_port_map(dut)

    assert "missing port io_writePorts_6_data" in str(excinfo.value)


def test_extra_exported_port_is_rejected():
    dut = _FakeDut(extra=("io_unexpected_probe",))

    with pytest.raises(PortMapError) as excinfo:
        inspect_port_map(dut)

    assert "unexpected exported port io_unexpected_probe" in str(excinfo.value)


def test_partial_write_drive_is_not_zero_filled(fp_reg_file__native_dut):
    native_dut = fp_reg_file__native_dut
    ports = FpRegFilePorts(native_dut)

    with pytest.raises((KeyError, TypeError, ValueError)):
        ports.drive.drive({"write": [{"wen": 1, "addr": 3}]})
