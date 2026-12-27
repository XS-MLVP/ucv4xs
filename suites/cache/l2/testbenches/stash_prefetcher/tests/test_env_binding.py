"""Validate the live export schema and exclusive input ownership."""

import pytest
from toffee import Execution, SignalDriver, XCommClockBackend

from suites.cache.l2.testbenches.stash_prefetcher import env as env_package
from suites.cache.l2.testbenches.stash_prefetcher.env import bind_ports
from suites.cache.l2.testbenches.stash_prefetcher.env.bundle import DRIVEN, PORTS, PortMap


class _FakePin:
    In = "input"
    Out = "output"

    def __init__(self, name, direction, width, handle):
        self.name = name
        self.mIOType = direction
        self.mWidth = 0 if direction in ("input", "output") and width == 1 else width
        self._handle = handle

    def CSelf(self):
        return self._handle


class _FakeXPort:
    def __init__(self, pins):
        self._pins = pins

    def Has(self, name):
        return name in self._pins

    def __getitem__(self, name):
        return self._pins[name]

    def PortCount(self):
        return len(self._pins)


class _FakeDut:
    def __init__(self, pins):
        self._xport = _FakeXPort(pins)

    def GetXPort(self):
        return self._xport


class _FakeHandle:
    def __init__(self, value=0):
        self.value = value


class _ClaimDriver(SignalDriver):
    async def send(self, stimulus):
        return None


def _live_schema():
    pins = {}
    for handle, (alias, descriptor) in enumerate(PORTS.items(), start=1):
        pins[descriptor.physical] = _FakePin(
            alias, descriptor.direction, descriptor.width, handle,
        )
    return pins


def _bind_fake(bundle):
    return PortMap(_FakeDut(bundle), bind=lambda: {alias: _FakeHandle() for alias in PORTS})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_live_export_shape(stash_prefetcher_native_dut):
    ports = bind_ports(stash_prefetcher_native_dut)
    assert len(PORTS) == 26
    assert tuple(ports.drive_pins()) == DRIVEN
    assert len(DRIVEN) == 7
    assert [row[0] for row in ports.shape()] == list(PORTS)
    assert ports.read("reset") in (0, 1)
    assert ports.read("tx_valid") in (0, 1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_schema_rejects_missing_extra_and_aliased_pins():
    missing = _live_schema()
    missing.pop(PORTS["rsp_id"].physical)
    with pytest.raises(ValueError, match="missing required DUT pin io_rxrsp_bits_txnID"):
        _bind_fake(missing)

    extra = _live_schema()
    extra["unexpected_export"] = _FakePin("unexpected", "output", 1, 999)
    with pytest.raises(ValueError, match="DUT export has 27 pins"):
        _bind_fake(extra)

    aliased = _live_schema()
    shared = aliased[PORTS["rsp_valid"].physical]
    aliased[PORTS["rsp_id"].physical] = shared
    with pytest.raises(ValueError, match="alias underlying XData identity"):
        _bind_fake(aliased)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    ("alias", "attribute", "value", "diagnostic"),
    [
        ("tx_addr", "mWidth", 47, "expected width 48"),
        ("hint_valid", "mWidth", 2, "expected scalar width 1"),
        ("rsp_valid", "mIOType", "output", "expected input"),
        ("tx_valid", "mIOType", "input", "expected output"),
    ],
)
def test_schema_rejects_wrong_width_and_direction(alias, attribute, value, diagnostic):
    pins = _live_schema()
    logical_alias = {
        "tx_addr": "addr",
        "hint_valid": "hint_valid",
        "rsp_valid": "rsp_valid",
        "tx_valid": "tx_valid",
    }[alias]
    pin = pins[PORTS[logical_alias].physical]
    setattr(pin, attribute, value)
    with pytest.raises(ValueError, match=diagnostic):
        _bind_fake(pins)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_declared_owner_set_is_exact():
    assert set(DRIVEN) == {
        "reset", "hint_addr", "hint_valid", "hint_enable",
        "tx_ready", "rsp_valid", "rsp_id",
    }
    assert not any(PORTS[alias].direction == "output" for alias in DRIVEN)
    assert "clock" not in DRIVEN


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_conflicting_pin_claim_fails_and_releases(stash_prefetcher_native_dut):
    ports = bind_ports(stash_prefetcher_native_dut)
    reset = ports.drive_pins()["reset"]
    first = _ClaimDriver([reset], name="stash_prefetcher.claim.first")
    second = _ClaimDriver([reset], name="stash_prefetcher.claim.second")
    replacement = _ClaimDriver([reset], name="stash_prefetcher.claim.replacement")
    backend = XCommClockBackend(stash_prefetcher_native_dut.GetXClock())
    try:
        async with Execution(backend):
            async with first:
                with pytest.raises(RuntimeError, match="claim|owner|already"):
                    async with second:
                        pass
            async with replacement:
                assert replacement is not first
    finally:
        backend.close()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_rejects_incomplete_toffee_bundle():
    pins = _live_schema()
    dut = _FakeDut(pins)
    with pytest.raises(ValueError, match="missing logical field rsp_id"):
        PortMap(
            dut,
            bind=lambda: {
                alias: _FakeHandle() for alias in PORTS if alias != "rsp_id"
            },
        )
    assert env_package.bind_ports is bind_ports
