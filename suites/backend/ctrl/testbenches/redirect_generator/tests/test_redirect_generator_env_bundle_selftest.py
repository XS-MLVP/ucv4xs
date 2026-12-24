"""Bundle port-mapping and ownership self-check (not DUT functional credit)."""

import pytest

from suites.backend.ctrl.testbenches.redirect_generator.env.bundle import (
    ALL_INPUT_PORTS,
    ALL_OUTPUT_PORTS,
    ALL_PORTS,
    CLOCK_RESET_PORTS,
    EXU_REDIRECT_PORTS,
    LOAD_REPLAY_PORTS,
    ROB_FLUSH_PORTS,
    STAGE2_REDIRECT_PORTS,
    DirectionMismatchError,
    DuplicatePortClaimError,
    IncompleteOwnershipError,
    MissingPortError,
    PortOwnership,
    PortSpec,
    UnexpectedPortError,
    WidthMismatchError,
    _check_port,
    assert_exported_port_set,
    bind_redirect_bundles,
)


@pytest.mark.selftest
def test_bundle_positive_binds_every_port_once(redirect_generator__native_dut):
    """The real DUT binds into five bundles covering all 81 exported ports."""
    native_dut = redirect_generator__native_dut
    assert len(CLOCK_RESET_PORTS) == 2
    assert len(EXU_REDIRECT_PORTS) == 27
    assert len(LOAD_REPLAY_PORTS) == 15
    assert len(ROB_FLUSH_PORTS) == 5
    assert len(STAGE2_REDIRECT_PORTS) == 29
    assert len(ALL_INPUT_PORTS) == 49
    assert len(ALL_OUTPUT_PORTS) == 29
    assert len(ALL_PORTS) == 78

    bundles = bind_redirect_bundles(native_dut)

    # Every physical port has exactly one owner.
    owners = {spec.name: bundles.ownership.owner_of(spec.name) for spec in ALL_PORTS}
    for name, owner in owners.items():
        assert owner, name
    bundles.ownership.verify_complete()

    # Bundle field sets are exactly the declared physical ports.
    assert set(bundles.exu_redirect.keys()) == {s.name for s in EXU_REDIRECT_PORTS}
    assert set(bundles.load_replay.keys()) == {s.name for s in LOAD_REPLAY_PORTS}
    assert set(bundles.rob_flush.keys()) == {s.name for s in ROB_FLUSH_PORTS}
    assert set(bundles.stage2_redirect.keys()) == {s.name for s in STAGE2_REDIRECT_PORTS}
    assert set(bundles.clock_reset.keys()) == {s.name for s in CLOCK_RESET_PORTS}
    assert set(bundles.input_bundles) == {"exu_redirect", "load_replay", "rob_flush"}
    assert set(bundles.output_bundles) == {"stage2_redirect"}

    # A complete drive is accepted; no Step is performed in this self-check.
    full = {name: 0 for name in bundles.exu_redirect.keys()}
    bundles.exu_redirect.drive(full)


@pytest.mark.selftest
def test_bundle_negative_controls_are_rejected(redirect_generator__native_dut):
    """Missing, wrong-direction, wrong-width and duplicate claims must fail."""
    native_dut = redirect_generator__native_dut
    assert_exported_port_set(native_dut)

    # Missing port.
    with pytest.raises(MissingPortError):
        _check_port(native_dut, PortSpec("io_does_not_exist", 1, "in"))

    # Wrong direction: an output claimed as an input.
    with pytest.raises(DirectionMismatchError):
        _check_port(
            native_dut, PortSpec("io_stage2Redirect_valid", 1, "in")
        )

    # Wrong width: never silently truncate/zero-extend.
    with pytest.raises(WidthMismatchError):
        _check_port(
            native_dut, PortSpec("io_oldestExuRedirect_bits_pc", 8, "in")
        )

    # Duplicate ownership.
    ownership = PortOwnership()
    ownership.claim("first", [PortSpec("io_robFlush_valid", 1, "in")])
    with pytest.raises(DuplicatePortClaimError):
        ownership.claim("second", [PortSpec("io_robFlush_valid", 1, "in")])

    # Incomplete ownership must not pass as if complete.
    with pytest.raises(IncompleteOwnershipError):
        PortOwnership().verify_complete()


@pytest.mark.selftest
def test_bundle_partial_drive_is_rejected(redirect_generator__native_dut):
    """toffee.Bundle.drive must reject missing keys instead of zero-filling."""
    native_dut = redirect_generator__native_dut
    bundles = bind_redirect_bundles(native_dut)
    payload = {name: 0 for name in bundles.exu_redirect.keys()}
    first = next(iter(payload))
    payload.pop(first)
    with pytest.raises(ValueError):
        bundles.exu_redirect.drive(payload)


@pytest.mark.selftest
def test_bundle_unexpected_export_is_rejected(redirect_generator__native_dut):
    """A newly exported pin must be reported, not silently ignored."""
    native_dut = redirect_generator__native_dut
    from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
    xsp = _ucv_load_xspcomm('redirect_generator')

    native_dut.io_probeUnexpectedPin = xsp.XData(0, xsp.XData.In)
    try:
        with pytest.raises(UnexpectedPortError):
            assert_exported_port_set(native_dut)
    finally:
        del native_dut.io_probeUnexpectedPin
