"""Self-checks for the MissTrack port bundle contract (stage 8.2).

These tests bind the real exported MissTrack DUT pins through Toffee's Bundle
and verify the declared direction, width, completeness and unique ownership
rules.  They do not exercise DUT functional behavior and carry no functional
coverage credit.
"""

import types

import pytest

from env.bundle import (
    PORT_NAMES,
    PORT_SPECS,
    DirectionMismatchError,
    DuplicateClaimError,
    ClaimConflictError,
    ClaimDirectionError,
    MissingPortError,
    MissTrackBundle,
    UnknownPortError,
    WidthMismatchError,
    validate_dut_ports,
)
from dut.MissTrack import xspcomm as xsp


def _proxy_with_pin(dut, **replacements):
    fields = {}
    for name in PORT_NAMES:
        fields[name] = getattr(dut, name)
    for name, value in replacements.items():
        if value is None:
            fields.pop(name, None)
        else:
            fields[name] = value
    return types.SimpleNamespace(**fields)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binds_all_real_ports_with_direction_width_and_ownership(native_dut):
    validate_dut_ports(native_dut)
    bundle = MissTrackBundle.bind_dut(native_dut)

    assert len(PORT_SPECS) == 27
    assert len(PORT_NAMES) == 27
    assert tuple(bundle.fields) == (
        "clock",
        "reset",
        "loads",
        "install",
        "invalidate",
        "clear",
        "spec",
    )
    for name in PORT_NAMES:
        assert bundle.port(name) is getattr(native_dut, name)

    # Every real pin belongs to exactly one declared owner; claims partition the
    # inventory, and duplicate/conflicting/opposite-direction claims fail.
    assert set(bundle.unclaimed_ports()) == set(PORT_NAMES)
    owners = sorted({spec.owner for spec in PORT_SPECS.values()})
    for owner in owners:
        bundle.claim_default_owner(owner)
    assert bundle.unclaimed_ports() == ()
    assert set(bundle.claims) == set(PORT_NAMES)
    assert all(bundle.claims[name] == PORT_SPECS[name].owner for name in PORT_NAMES)

    with pytest.raises(DuplicateClaimError):
        bundle.claim_default_owner("install_driver")
    with pytest.raises(ClaimConflictError):
        bundle.claim_channel("other_driver", "install", role="driver")
    with pytest.raises(ClaimDirectionError):
        bundle.claim("bad_driver", ["io_spec_0"], role="driver")
    with pytest.raises(ClaimDirectionError):
        bundle.claim("bad_monitor", ["io_install_valid"], role="monitor")
    with pytest.raises(UnknownPortError):
        bundle.port("not_a_port")

    # A missing field raises instead of being silently zero-padded.
    with pytest.raises(MissingPortError):
        MissTrackBundle.bind_dut(_proxy_with_pin(native_dut, io_clear=None))


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_width_direction_and_extra_port_changes(native_dut):
    # Width mismatch: replace a 50-bit input with a 4-bit real XData signal.
    narrow = xsp.XData(4, xsp.XData.In)
    with pytest.raises(WidthMismatchError):
        validate_dut_ports(
            _proxy_with_pin(native_dut, io_loads_0_s0_vaddr=narrow)
        )

    # Direction mismatch: replace a 1-bit input with an output XData signal.
    wrong_dir = xsp.XData(1, xsp.XData.Out)
    with pytest.raises(DirectionMismatchError):
        validate_dut_ports(_proxy_with_pin(native_dut, io_clear=wrong_dir))

    # Extra exported pin is not silently ignored.
    extra_pin = xsp.XData(1, xsp.XData.In)
    proxy = _proxy_with_pin(native_dut)
    proxy.brand_new_port = extra_pin
    with pytest.raises(UnknownPortError):
        validate_dut_ports(proxy)
