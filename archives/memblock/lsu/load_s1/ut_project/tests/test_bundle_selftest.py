"""Self-checks for the LoadUnitS1 Bundle port map and ownership rules."""

from __future__ import annotations

from dataclasses import replace

import pytest
from toffee import Bundle, BundleValue

from env.bundle import (
    CHANNELS,
    CHANNEL_SPECS,
    DECLARED_PORTS,
    PORT_SPECS,
    BundleMappingError,
    LoadUnitS1Bundles,
    PortDirectionError,
    PortOwnershipError,
    PortSpec,
    PortWidthError,
    dut_port_surface,
    validate_port_surface,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binds_every_exported_port_once(dut):
    """All 267 exported ports are bound once with matching direction/width."""

    surface = dut_port_surface(dut)
    assert set(surface) == set(DECLARED_PORTS)
    assert len(PORT_SPECS) == len(DECLARED_PORTS) == 267
    bundles = LoadUnitS1Bundles(dut)
    assert bundles.channels == CHANNELS
    for channel in CHANNELS:
        specs = CHANNEL_SPECS[channel]
        bundle = bundles[channel]
        assert isinstance(bundle, Bundle)
        assert set(bundle.fields) == {spec.port for spec in specs}
        for spec in specs:
            signal = bundle[spec.port]
            assert signal is surface[spec.port]
            actual_dir = "out" if signal.IsOutIO() else "in"
            assert actual_dir == spec.direction
            width = int(signal.W()) or 1
            assert width == spec.width
    snapshot = bundles.sample_all()
    assert set(snapshot) == set(CHANNELS)
    for channel, value in snapshot.items():
        assert isinstance(value, BundleValue)
        assert set(value.keys()) == set(bundles.ports(channel))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_missing_wrong_width_and_wrong_direction(dut):
    """Schema errors are reported explicitly instead of being zero-filled."""

    with pytest.raises(BundleMappingError, match="missing on DUT"):
        validate_port_surface(
            dut,
            PORT_SPECS + (PortSpec("pipe_in", "io_missing_port", "in", 1),),
        )
    with pytest.raises(BundleMappingError, match="missing from bundle schema"):
        validate_port_surface(dut, PORT_SPECS[1:])
    wrong_width = tuple(
        replace(spec, width=spec.width + 1)
        if spec.port == "io_pipeIn_bits_vaddr"
        else spec
        for spec in PORT_SPECS
    )
    with pytest.raises(PortWidthError, match="io_pipeIn_bits_vaddr"):
        validate_port_surface(dut, wrong_width)
    wrong_direction = tuple(
        replace(spec, direction="out")
        if spec.port == "io_pipeIn_valid"
        else spec
        for spec in PORT_SPECS
    )
    with pytest.raises(PortDirectionError, match="io_pipeIn_valid"):
        validate_port_surface(dut, wrong_direction)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_ownership_rejects_duplicate_and_cross_owner_claims(dut):
    """A physical port can be claimed by only one owner at a time."""

    bundles = LoadUnitS1Bundles(dut)
    s0 = bundles.driver_bundle("pipe_in", "s0")
    assert isinstance(s0, Bundle)
    with pytest.raises(PortOwnershipError, match="conflicts"):
        bundles.driver_bundle("pipe_in", "other-s0")
    with pytest.raises(PortOwnershipError, match="conflicts"):
        bundles.ownership.claim("s0", ["io_pipeIn_valid"])
    with pytest.raises(PortOwnershipError, match="duplicate ports"):
        bundles.ownership.claim("dup", ["io_specialMode", "io_specialMode"])
    with pytest.raises(PortOwnershipError, match="unknown"):
        bundles.ownership.claim("x", ["not_a_port"])
    with pytest.raises(PortDirectionError):
        bundles.driver_bundle("pipe_out", "s0-driver")
    with pytest.raises(PortDirectionError):
        bundles.monitor_bundle("pipe_in", "pipe-in-monitor")
    bundles.monitor_bundle("pipe_out", "s2-monitor")
    assert set(bundles.ownership.owned_by("s2-monitor")) == set(
        bundles.ports("pipe_out")
    )
    released = bundles.ownership.release("s0")
    assert "io_pipeIn_valid" in released
    bundles.driver_bundle("pipe_in", "s0-replacement")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_drive_rejects_missing_fields_and_outputs(dut):
    """Bundle.drive rejects partial shapes and output ports before writing."""

    bundles = LoadUnitS1Bundles(dut)
    special = bundles.driver_bundle("special", "parent-special")
    with pytest.raises(ValueError, match="shape mismatch"):
        special.drive({"io_specialMode": 1})
    with pytest.raises(ValueError, match="shape mismatch"):
        special.drive(
            {
                "io_specialMode": 0,
                "io_lqHeadPtr_flag": 0,
                "io_lqHeadPtr_value": 0,
                "io_bogus": 0,
            }
        )
    out = bundles["pipe_out"]
    with pytest.raises(ValueError, match="DUT output"):
        out.drive({name: 0 for name in bundles.ports("pipe_out")})
    special.drive(
        {
            "io_specialMode": 1,
            "io_lqHeadPtr_flag": 1,
            "io_lqHeadPtr_value": 0x5A,
        }
    )
    assert int(dut.io_specialMode.U()) == 1
    assert int(dut.io_lqHeadPtr_flag.U()) == 1
    assert int(dut.io_lqHeadPtr_value.U()) == 0x5A
    special.drive(
        {"io_specialMode": 0, "io_lqHeadPtr_flag": 0, "io_lqHeadPtr_value": 0}
    )
