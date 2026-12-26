"""Self-checks for the real-port Bundle mapping and exclusive ownership."""

import pytest

from env.bundle import (
    DCacheEccBundle,
    INPUT_PORT_NAMES,
    OUTPUT_PORT_NAMES,
    PORT_NAMES,
    BundleContractError,
    PortOwnership,
    PortOwnershipError,
    exported_port_names,
    signal_direction,
    signal_width,
    validate_dut_ports,
)


class _FakeSignal:
    def __init__(self, width, direction):
        self._width = width
        self._direction = direction

    def W(self):
        return self._width

    def IsOutIO(self):
        return self._direction == "output"

    def IsInIO(self):
        return self._direction == "input"


class _FakeXPort:
    def __init__(self, keys):
        self._keys = list(keys)

    def GetKeys(self):
        return list(self._keys)


class _FakeDut:
    def __init__(self, ports):
        self.xport = _FakeXPort(ports.keys())
        for name, signal in ports.items():
            setattr(self, name, signal)


def _valid_ports():
    return {
        "io_encoded": _FakeSignal(43, "input"),
        "io_valid": _FakeSignal(0, "input"),
        "io_errorMask": _FakeSignal(36, "output"),
        "io_correctable": _FakeSignal(0, "output"),
        "io_uncorrectable": _FakeSignal(0, "output"),
    }


@pytest.mark.selftest
def test_bundle_binds_real_exported_ports(native_dut):
    names = exported_port_names(native_dut)
    assert names is not None, "real DUT wrapper must expose its XPort key list"
    assert set(names) == set(PORT_NAMES)

    resolved = validate_dut_ports(native_dut)
    assert tuple(resolved) == PORT_NAMES
    expected_widths = {
        "io_encoded": 43,
        "io_valid": 1,
        "io_errorMask": 36,
        "io_correctable": 1,
        "io_uncorrectable": 1,
    }
    for name, width in expected_widths.items():
        assert signal_width(resolved[name]) == width, name
    assert signal_direction(resolved["io_encoded"]) == "input"
    assert signal_direction(resolved["io_valid"]) == "input"
    for name in OUTPUT_PORT_NAMES:
        assert signal_direction(resolved[name]) == "output", name

    bundle = DCacheEccBundle(native_dut)
    assert tuple(bundle.keys()) == PORT_NAMES
    assert tuple(bundle.input_bundle.keys()) == INPUT_PORT_NAMES
    assert tuple(bundle.output_bundle.keys()) == OUTPUT_PORT_NAMES


@pytest.mark.selftest
def test_bundle_rejects_missing_port():
    ports = _valid_ports()
    del ports["io_valid"]
    with pytest.raises(BundleContractError, match="missing exported DUT port"):
        validate_dut_ports(_FakeDut(ports))


@pytest.mark.selftest
def test_bundle_rejects_width_mismatch():
    ports = _valid_ports()
    ports["io_encoded"] = _FakeSignal(42, "input")
    with pytest.raises(BundleContractError, match="width mismatch"):
        validate_dut_ports(_FakeDut(ports))


@pytest.mark.selftest
def test_bundle_rejects_direction_mismatch():
    ports = _valid_ports()
    ports["io_valid"] = _FakeSignal(1, "output")
    with pytest.raises(BundleContractError, match="direction mismatch"):
        validate_dut_ports(_FakeDut(ports))


@pytest.mark.selftest
def test_bundle_rejects_extra_exported_port():
    ports = _valid_ports()
    ports["io_extra"] = _FakeSignal(1, "output")
    with pytest.raises(BundleContractError, match="unexpected"):
        validate_dut_ports(_FakeDut(ports))


@pytest.mark.selftest
def test_drive_inputs_requires_exact_fields_no_zero_fill():
    class _DriveBundle:
        def __init__(self):
            self.calls = []

        def drive(self, values):
            self.calls.append(values)

    # Build a minimal bundle shell to exercise drive_inputs validation only.
    shell = object.__new__(DCacheEccBundle)
    shell.input_bundle = _DriveBundle()

    with pytest.raises(BundleContractError, match="missing"):
        shell.drive_inputs(io_valid=1)
    with pytest.raises(BundleContractError, match="unexpected"):
        shell.drive_inputs(io_valid=1, io_encoded=0, io_errorMask=0)
    assert shell.input_bundle.calls == []

    shell.drive_inputs(io_valid=1, io_encoded=0x55)
    assert shell.input_bundle.calls == [{"io_valid": 1, "io_encoded": 0x55}]


@pytest.mark.selftest
def test_port_ownership_rejects_conflicts_and_output_claim():
    owner_a = type("Owner", (), {"name": "driver_a"})()
    owner_b = type("Owner", (), {"name": "driver_b"})()

    ownership = PortOwnership()
    ownership.claim_inputs(owner_a)
    assert ownership.claimed_ports() == {
        "io_encoded": owner_a,
        "io_valid": owner_a,
    }
    ownership.validate_drivers()

    with pytest.raises(PortOwnershipError, match="conflicts"):
        ownership.claim_inputs(owner_b)
    with pytest.raises(PortOwnershipError, match="output"):
        ownership.claim("io_errorMask", owner_b)
    with pytest.raises(BundleContractError, match="unknown DUT port"):
        ownership.claim("io_missing", owner_b)

    ownership.release(owner_a)
    assert ownership.claimed_ports() == {}
    with pytest.raises(PortOwnershipError, match="no exclusive driver claim"):
        ownership.validate_drivers()
