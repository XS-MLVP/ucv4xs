"""Self-check for the Bundle port map and unique ownership (not DUT credit).

The positive case binds the real exported DUT.  The negative cases use local
signal doubles so the missing-field, wrong-width, wrong-direction and
duplicate-claim paths are proven to raise instead of being silently patched.
"""

import pytest

from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import DUTEnv
from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env.bundle import (
    ALL_PORTS,
    CONTROL_PORTS,
    DATA_WIDTH,
    READ_PORTS,
    READ_PORT_COUNT,
    WRITE_PORT,
    DuplicateClaimError,
    PortBindingError,
    PortClaimError,
    PortOwnership,
    PortSpec,
    bind_dut,
    validate_port,
)


@pytest.mark.selftest
def test_bundle_binds_all_exported_ports(sync_data_module_template_backend_pc_64_entry__native_dut):
    native_dut = sync_data_module_template_backend_pc_64_entry__native_dut
    bound = bind_dut(native_dut)

    leaves = dict(bound.leaves())
    assert len(leaves) == 56
    assert len(ALL_PORTS) == 56
    assert len(bound.read_ports) == READ_PORT_COUNT

    # Every physical leaf was resolved by validate_ports (getattr by RTL name);
    # the logical tree exposes control + 17 x {ren,raddr,rdata} + write.
    leaf_tails = {path.rsplit(".", 1)[-1] for path in leaves}
    assert leaf_tails == {
        "clock",
        "reset",
        "ren",
        "raddr",
        "rdata",
        "wen",
        "waddr",
        "wdata",
    }

    # Full 50-bit payload and 6-bit addresses stay full width in the bundle.
    assert bound.read_port(0)["raddr"].mWidth == 6
    assert bound.read_port(16)["rdata"].mWidth == DATA_WIDTH
    assert bound.write["wdata"].mWidth == DATA_WIDTH

    # Ownership covers every input and every output exactly once.
    bound.ownership.assert_complete()
    assert bound.ownership.driver_of("io_ren_0") == "env.read_request"
    assert bound.ownership.observer_of("io_rdata_16_addr") == "env.read_monitor"

    sample = bound.sample()
    assert set(sample.keys()) == {"control", "read_ports", "write"}


@pytest.mark.selftest
def test_env_owns_validated_bundle(sync_data_module_template_backend_pc_64_entry__native_dut):
    native_dut = sync_data_module_template_backend_pc_64_entry__native_dut
    env = DUTEnv(native_dut)
    assert len(dict(env.bundle.leaves())) == 56
    assert env.bundle.ownership.driver_of("clock") == "env.timing"


class _FakeSignal:
    def __init__(self, name, width, direction):
        self.mName = name
        self.mWidth = width
        self._direction = direction

    def IsInIO(self):
        return self._direction == "in"

    def IsOutIO(self):
        return self._direction == "out"


class _FakeRoot:
    def __init__(self, **signals):
        for name, signal in signals.items():
            setattr(self, name, signal)


class _MissingPortProxy:
    def __init__(self, inner, missing):
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "_missing", missing)

    def __getattr__(self, name):
        if name == self._missing:
            raise AttributeError(name)
        return getattr(object.__getattribute__(self, "_inner"), name)


@pytest.mark.selftest
def test_missing_port_is_an_error(sync_data_module_template_backend_pc_64_entry__native_dut):
    native_dut = sync_data_module_template_backend_pc_64_entry__native_dut
    proxy = _MissingPortProxy(native_dut, "io_raddr_5")
    with pytest.raises(PortBindingError, match="missing exported DUT port"):
        validate_port(proxy, READ_PORTS[5].raddr)


@pytest.mark.selftest
def test_wrong_width_is_an_error():
    root = _FakeRoot(io_raddr_0=_FakeSignal("io_raddr_0", 5, "in"))
    with pytest.raises(PortBindingError, match="width mismatch"):
        validate_port(root, PortSpec("io_raddr_0", "in", 6))


@pytest.mark.selftest
def test_wrong_direction_is_an_error():
    root = _FakeRoot(io_rdata_0_addr=_FakeSignal("io_rdata_0_addr", 50, "in"))
    with pytest.raises(PortBindingError, match="must be an output port"):
        validate_port(root, READ_PORTS[0].rdata)


@pytest.mark.selftest
def test_duplicate_claim_is_an_error():
    ownership = PortOwnership()
    ownership.claim_drive("first", (CONTROL_PORTS[0],))
    with pytest.raises(DuplicateClaimError, match="second driver"):
        ownership.claim_drive("second", (CONTROL_PORTS[0],))


@pytest.mark.selftest
def test_claim_direction_is_enforced():
    ownership = PortOwnership()
    with pytest.raises(PortClaimError, match="cannot drive non-input"):
        ownership.claim_drive("bad", (READ_PORTS[0].rdata,))
    with pytest.raises(PortClaimError, match="cannot observe non-output"):
        ownership.claim_observe("bad", (WRITE_PORT.wen,))


@pytest.mark.selftest
def test_incomplete_ownership_is_an_error():
    with pytest.raises(PortClaimError, match="incomplete port ownership"):
        PortOwnership().assert_complete()
