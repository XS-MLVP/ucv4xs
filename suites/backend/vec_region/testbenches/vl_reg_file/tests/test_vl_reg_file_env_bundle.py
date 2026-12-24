"""Bundle contract self-check for the VlRegFile environment.

This node validates the declared 15-port Bundle against the real native DUT and
the rejection paths (missing field, direction/width mismatch, duplicate driver
claim, driving an output, out-of-range value). It is infrastructure only and
does not exercise or credit any DUT functional scenario.
"""

import pytest
import toffee

from suites.backend.vec_region.testbenches.vl_reg_file.env import (
    ADDR_WIDTH,
    DATA_WIDTH,
    READ_PORT_COUNT,
    BundleError,
    Env,
    PORT_SPECS,
    PORT_SPECS_BY_NAME,
)

EXPECTED_PORT_COUNT = 15


class _HiddenDut:
    def __init__(self, dut, hidden):
        self._dut = dut
        self._hidden = hidden

    def __getattr__(self, name):
        if name == self._hidden:
            raise AttributeError(name)
        return getattr(self._dut, name)


class _SwappedDut:
    def __init__(self, dut):
        self._dut = dut

    def __getattr__(self, name):
        if name == "io_writePorts_0_wen":
            return getattr(self._dut, "io_readPorts_0_data")
        return getattr(self._dut, name)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_matches_real_ports(vl_reg_file__native_dut):
    native_dut = vl_reg_file__native_dut
    env = Env(native_dut)
    bundle = env.bundle

    assert len(PORT_SPECS) == EXPECTED_PORT_COUNT
    assert len(bundle) == EXPECTED_PORT_COUNT
    assert len(PORT_SPECS_BY_NAME) == EXPECTED_PORT_COUNT
    assert isinstance(bundle.native, toffee.Bundle)
    assert len(bundle.native) == EXPECTED_PORT_COUNT
    snapshot = bundle.sample()
    assert set(snapshot.keys()) == {spec.name for spec in PORT_SPECS}

    for index in range(READ_PORT_COUNT):
        addr = bundle.spec("io_readPorts_{}_addr".format(index))
        data = bundle.spec("io_readPorts_{}_data".format(index))
        assert addr.direction == "in" and addr.width == ADDR_WIDTH
        assert data.direction == "out" and data.width == DATA_WIDTH
        assert bundle.owner(addr.name) != bundle.owner(data.name)

    for name in (
        "io_writePorts_0_wen",
        "io_writePorts_0_addr",
        "io_writePorts_0_data",
        "io_debug_rports_0_addr",
        "io_debug_rports_0_data",
    ):
        assert name in bundle
        assert bundle.pin_ref(name) is not None


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_missing_field(vl_reg_file__native_dut):
    native_dut = vl_reg_file__native_dut
    with pytest.raises(BundleError, match="io_debug_rports_0_data"):
        Env(_HiddenDut(native_dut, "io_debug_rports_0_data"))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_direction_width_mismatch(vl_reg_file__native_dut):
    native_dut = vl_reg_file__native_dut
    with pytest.raises(BundleError, match="io_writePorts_0_wen"):
        Env(_SwappedDut(native_dut))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_duplicate_driver_claim(vl_reg_file__native_dut):
    native_dut = vl_reg_file__native_dut
    env = Env(native_dut)
    with pytest.raises(BundleError, match="claim conflict"):
        env.bundle.claim("io_writePorts_0_wen", "other_driver")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_driving_output_and_overflow(vl_reg_file__native_dut):
    native_dut = vl_reg_file__native_dut
    env = Env(native_dut)
    with pytest.raises(BundleError, match="output"):
        env.bundle.write_input("io_readPorts_0_data", "read_port_0", 1)
    with pytest.raises(BundleError, match="does not fit"):
        env.bundle.write_input("io_writePorts_0_data", "write_port_0", 0x1FF)
