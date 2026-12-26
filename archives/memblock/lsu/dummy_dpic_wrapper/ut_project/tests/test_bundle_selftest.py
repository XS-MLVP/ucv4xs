"""Bundle port-mapping and ownership self-checks (no DUT functional credit)."""

from types import MappingProxyType

import pytest

from env.bundle import (
    BundleBindingError,
    BundleDirectionError,
    OWNER_GROUPS,
    PORT_SPECS,
    PORT_SPECS_BY_NAME,
    PortClaimError,
    PortOwnership,
    actual_dut_ports,
    bind_dut_ports,
    build_bundle_schema,
    validate_bound_bundle,
)
from toffee import Bundle
from toffee.signals import signal_width

EXPECTED_PORTS = {
    "clock",
    "reset",
    "io_valid",
    "io_bits_valid",
    "io_bits_success",
    "io_bits_coreid",
}


class _FakeSignal:
    """Minimal XData-like leaf for binding error controls."""

    def __init__(self, width=1, *, identity=1, in_io=True, out_io=False):
        self._width = width
        self._identity = identity
        self._in_io = in_io
        self._out_io = out_io
        self._value = 0

    def W(self):
        # Real scalar wrapper ports report W()==0; Toffee normalises to 1.
        return 0 if self._width == 1 else self._width

    def U(self):
        return self._value

    def Set(self, value):
        self._value = int(value)

    def IsInIO(self):
        return self._in_io

    def IsOutIO(self):
        return self._out_io

    def CSelf(self):
        return self._identity


class _FakeXPort:
    def __init__(self, names):
        self._names = tuple(names)

    def GetKeys(self):
        return self._names


class _FakeDut:
    def __init__(self, signals):
        self._signals = dict(signals)
        for name, signal in self._signals.items():
            setattr(self, name, signal)

    def GetXPort(self):
        return _FakeXPort(self._signals)


def _fake_signals(widths=None, *, out_ports=()):
    widths = dict(widths or {})
    signals = {}
    for index, spec in enumerate(PORT_SPECS, start=1):
        width = widths.get(spec.name, spec.width)
        signals[spec.name] = _FakeSignal(
            width,
            identity=1000 + index,
            in_io=spec.name not in out_ports,
            out_io=spec.name in out_ports,
        )
    return signals


@pytest.mark.selftest
@pytest.mark.envcheck
def test_declared_ownership_is_disjoint_and_complete():
    """Every actual DUT port must belong to exactly one declared owner."""
    owners = {}
    for owner, fields in OWNER_GROUPS.items():
        for name in fields:
            assert name not in owners, f"port {name} declared by two owners"
            owners[name] = owner
    assert set(owners) == EXPECTED_PORTS
    for spec in PORT_SPECS:
        assert owners[spec.name] == spec.owner
        assert spec.direction == "input"
    assert tuple(PORT_SPECS_BY_NAME) == tuple(spec.name for spec in PORT_SPECS)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binds_real_dut_ports(native_dut):
    """The real exported ports bind with exact names, widths and directions."""
    exported = actual_dut_ports(native_dut)
    assert set(exported) == EXPECTED_PORTS

    ports = bind_dut_ports(native_dut)
    assert set(ports.keys()) == EXPECTED_PORTS
    assert len(tuple(ports.leaves())) == len(EXPECTED_PORTS)
    for name in EXPECTED_PORTS:
        signal = ports[name]
        assert signal_width(signal) == PORT_SPECS_BY_NAME[name].width
        assert signal.IsInIO() is True
        assert signal.IsOutIO() is False

    sample = ports.sample()
    assert sample["clock"].width == 1
    assert sample["reset"].width == 1
    assert sample["io_valid"].width == 1
    assert sample["io_bits_valid"].width == 1
    assert sample["io_bits_success"].width == 1
    assert sample["io_bits_coreid"].width == 8
    assert set(sample) == EXPECTED_PORTS

    registry = PortOwnership()
    owners = registry.claim_declared_owners(ports)
    assert registry.unclaimed() == ()
    assert set(owners) == EXPECTED_PORTS


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_missing_port_is_rejected():
    """A missing exported/required port must fail rather than fill zero."""
    signals = _fake_signals()
    signals.pop("io_bits_coreid")
    dut = _FakeDut(signals)
    with pytest.raises(BundleBindingError, match="missing required port"):
        bind_dut_ports(dut)

    # Exported list claims all ports, but the attribute is absent.
    signals2 = _fake_signals()
    dut2 = _FakeDut(signals2)
    del dut2.io_bits_coreid
    with pytest.raises(BundleBindingError, match="cannot bind DUT ports"):
        bind_dut_ports(dut2)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_extra_actual_port_is_rejected():
    """An unmapped real DUT port must not be silently ignored."""
    signals = _fake_signals()
    signals["extra_input"] = _FakeSignal(1, identity=2000)
    dut = _FakeDut(signals)
    with pytest.raises(BundleBindingError, match="unmapped actual DUT port"):
        bind_dut_ports(dut)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_width_mismatch_is_rejected():
    """A bound port width must match the 8-bit coreid contract."""
    signals = _fake_signals({"io_bits_coreid": 7})
    dut = _FakeDut(signals)
    with pytest.raises(BundleBindingError, match="width mismatch"):
        bind_dut_ports(dut)

    # validate_bound_bundle also catches a mismatched width directly.
    signals_ok = _fake_signals()
    fake_ports = Bundle.bind(_FakeDut(signals_ok), build_bundle_schema())
    mismatched = dict(fake_ports.fields)
    mismatched["io_bits_coreid"] = _FakeSignal(16, identity=3000)
    with pytest.raises(ValueError, match="width mismatch"):
        validate_bound_bundle(Bundle(mismatched))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_wrong_direction_is_rejected():
    """An input contract cannot bind to an output-direction signal."""
    signals = _fake_signals(out_ports=("io_valid",))
    dut = _FakeDut(signals)
    with pytest.raises(BundleDirectionError, match="expected input port"):
        bind_dut_ports(dut)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_aliased_physical_ports_are_rejected():
    """Two fields cannot share one physical signal identity."""
    signals = _fake_signals()
    signals["reset"] = signals["clock"]
    dut = _FakeDut(signals)
    with pytest.raises(PortClaimError, match="already bound"):
        bind_dut_ports(dut)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_drive_requires_complete_fields():
    """Bundle.drive rejects missing/extra fields instead of defaulting."""
    ports = Bundle.bind(_FakeDut(_fake_signals()), build_bundle_schema())
    with pytest.raises(ValueError, match="shape mismatch"):
        ports.drive(
            {
                "clock": 0,
                "reset": 0,
                "io_valid": 1,
                "io_bits_valid": 1,
                "io_bits_success": 1,
            }
        )
    ports.drive(
        {
            "clock": 0,
            "reset": 0,
            "io_valid": 1,
            "io_bits_valid": 1,
            "io_bits_success": 1,
            "io_bits_coreid": 0x5A,
        }
    )
    assert ports["io_bits_coreid"].U() == 0x5A


@pytest.mark.selftest
@pytest.mark.envcheck
def test_duplicate_owner_claim_is_rejected():
    """Two owners claiming the same port must fail atomically."""
    ports = Bundle.bind(_FakeDut(_fake_signals()), build_bundle_schema())
    registry = PortOwnership()
    assert registry.claim("driver_a", ["io_valid", "io_bits_coreid"], bundle=ports) == (
        "io_valid",
        "io_bits_coreid",
    )
    # Same owner re-claim is idempotent.
    assert registry.claim("driver_a", ["io_valid"], bundle=ports) == ("io_valid",)
    with pytest.raises(PortClaimError, match="claim conflict"):
        registry.claim("driver_b", ["io_bits_coreid"], bundle=ports)
    assert registry.owner_of("io_bits_coreid") == "driver_a"
    assert registry.owner_of("io_valid") == "driver_a"
    assert registry.owner_of("clock") is None
    assert set(registry.unclaimed()) == {
        "clock",
        "reset",
        "io_bits_valid",
        "io_bits_success",
    }
    with pytest.raises(PortClaimError, match="unknown DUT port"):
        registry.claim("driver_b", ["missing_port"], bundle=ports)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_ownership_rejects_duplicate_declared_owner():
    """Declared ownership must be a disjoint partition, not an overlap."""
    bad_groups = MappingProxyType(
        {
            "owner_a": ("clock", "reset"),
            "owner_b": ("reset", "io_valid", "io_bits_valid",
                        "io_bits_success", "io_bits_coreid"),
        }
    )
    with pytest.raises(PortClaimError, match="more than one declared owner"):
        PortOwnership(owner_groups=bad_groups)
