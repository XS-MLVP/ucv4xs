"""Bundle contract self-check against the real native DUT.

These are ``selftest`` cases: they prove the port-mapping layer binds the
actual exported pins, validates direction/width/ownership, and rejects missing
fields, swapped directions, wrong widths and duplicate claims.  They do not
drive the DUT or contribute functional DUT coverage.
"""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.env.bundle import (
    BundleContractError,
    DutPorts,
    EXPECTED_PORT_COUNT,
    INPUT,
    OUTPUT,
    PORT_CHANNELS,
    PortSpec,
    collect_claims,
    discover_ports,
    validate_channel,
)

pytestmark = pytest.mark.selftest


def test_bundle_binds_all_exported_pins(pipe_falu_fmul_fdiv__native_dut):
    native_dut = pipe_falu_fmul_fdiv__native_dut
    ports = DutPorts(native_dut)

    assert len(discover_ports(native_dut)) == EXPECTED_PORT_COUNT
    assert len(ports.claims) == EXPECTED_PORT_COUNT
    assert set(ports.claims) == set(discover_ports(native_dut))
    assert set(ports.channels) == set(PORT_CHANNELS)

    fu_type = ports.logical("issue0_req", "bits.fuType")
    assert int(fu_type.W()) == 32
    src0 = ports.logical("ex0_observe", "data.src_0")
    assert int(src0.W()) == 64
    fflags = ports.logical("wb", "rob.fflags")
    assert int(fflags.W()) == 5
    assert int(ports.logical("clock_reset", "clock").W()) == 0


def test_missing_field_is_rejected(pipe_falu_fmul_fdiv__native_dut):
    native_dut = pipe_falu_fmul_fdiv__native_dut
    schema = {"bad": PortSpec("in_not_a_real_port", INPUT, 1)}
    with pytest.raises(BundleContractError, match="missing on the real DUT"):
        validate_channel(native_dut, "probe", schema)


def test_swapped_direction_is_rejected(pipe_falu_fmul_fdiv__native_dut):
    native_dut = pipe_falu_fmul_fdiv__native_dut
    schema = {"bad": PortSpec("out_ex0_valid", INPUT, 1)}
    with pytest.raises(BundleContractError, match="declared input but the pin is not an input"):
        validate_channel(native_dut, "probe", schema)


def test_wrong_width_is_rejected(pipe_falu_fmul_fdiv__native_dut):
    native_dut = pipe_falu_fmul_fdiv__native_dut
    schema = {"bad": PortSpec("in_is0Next_bits_pdest", INPUT, 7)}
    with pytest.raises(BundleContractError, match="width mismatch"):
        validate_channel(native_dut, "probe", schema)


def test_duplicate_claim_is_rejected():
    channels = {
        "first": {"pin": PortSpec("out_ex0_valid", OUTPUT, 1)},
        "second": {"pin": PortSpec("out_ex0_valid", OUTPUT, 1)},
    }
    with pytest.raises(BundleContractError, match="claim conflict on out_ex0_valid"):
        collect_claims(channels)


def test_logical_leaf_lookup_is_unique(pipe_falu_fmul_fdiv__native_dut):
    native_dut = pipe_falu_fmul_fdiv__native_dut
    ports = DutPorts(native_dut)
    references = [ports.logical("issue0_req", "valid")]
    assert references[0] is native_dut.in_is0Next_valid
