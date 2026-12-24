"""Environment Bundle mapping/ownership self-checks (harness only).

These checks prove the channel-to-port bundle in ``env/bundle.py``:

* binds every real exported ``IssuePipeFaluFmulFcvtFcmp`` port through a
  Toffee ``Bundle`` and never silently drops one;
* gives every port exactly one owning channel (duplicate claims raise);
* keeps ``drive`` channels on DUT inputs and ``observe`` channels on outputs;
* refuses a missing field, a wrong width, or a partial drive instead of
  zero-filling.

They are environment self-checks, not DUT functional credit: no expected value
is derived from the design, and a passing bind says nothing about behaviour.
"""

from pathlib import Path

import pytest

from toffee import Bundle

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fcvt_fcmp.env.bundle import (
    CHANNELS,
    EXPECTED_INVENTORY_SHA256,
    EXPECTED_PORT_COUNT,
    OBSERVATION_LIMITS,
    SEMANTIC_WIDTHS,
    BundleContractError,
    assign_channels,
    build_bundles,
    channel_names,
    inventory_fingerprint,
    snapshot_ports,
    validate_widths,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_bundle_binds_every_real_port_once(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """Every real port is bound exactly once, through a Toffee Bundle."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    result = build_bundles(native_dut)

    inventory = snapshot_ports(native_dut)
    assert len(inventory) == EXPECTED_PORT_COUNT

    owners = result.ownership.owners()
    assert set(owners) == set(inventory), (
        "unowned/unknown ports",
        sorted(set(inventory) - set(owners)),
        sorted(set(owners) - set(inventory)),
    )

    # Every channel is a real Toffee Bundle whose leaves cover its ports.
    for name in channel_names():
        channel = result.channel(name)
        assert isinstance(channel.bundle, Bundle)
        leaf_names = {path.rsplit(".", 1)[-1] for path, _ in channel.bundle.leaves()}
        assert leaf_names == set(channel.ports), (name, leaf_names, channel.ports)
        for port in channel.ports:
            assert result.owner_of(port) == name, (port, result.owner_of(port))


def test_bundle_directions_match_roles(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """Drive channels contain only inputs; observe channels only outputs."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    result = build_bundles(native_dut)
    for spec in CHANNELS:
        expected = "in" if spec.role == "drive" else "out"
        for port in result.channel(spec.name).ports:
            assert result.inventory[port][0] == expected, (spec.name, port)


def test_bundle_fingerprint_is_stable(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """The captured baseline inventory fingerprint matches the live DUT."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    result = build_bundles(native_dut)
    inventory = snapshot_ports(native_dut)
    fingerprint = inventory_fingerprint(inventory)
    assert result.fingerprint() == fingerprint
    assert fingerprint == EXPECTED_INVENTORY_SHA256, (
        "baseline port fingerprint drifted; re-review the channel contract"
    )
    # Record the current value so the frozen constant can be reviewed/updated.
    out = Path(__file__).resolve().parents[1] / "results" / "_bundle_fingerprint.txt"
    out.write_text(fingerprint + "\n", encoding="utf-8")


def test_missing_field_raises(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """A declared field absent from the DUT raises; it is never zero-filled."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    with pytest.raises((BundleContractError, ValueError, AttributeError, KeyError)):
        Bundle.bind(native_dut, {"ghost": "no_such_port"}, path="negative")


def test_wrong_width_raises(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """A declared width that disagrees with the real port raises."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    from toffee import Field

    with pytest.raises((BundleContractError, ValueError)):
        Bundle.bind(
            native_dut,
            {"in_is0Next_bits_fuType": Field("in_is0Next_bits_fuType", 12)},
            path="negative_width",
        )


def test_duplicate_ownership_raises(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """A port matched by two channels is a claim conflict and raises."""
    # Build a fake spec overlap by mutating a copy is not allowed (frozen);
    # instead call Ownership directly with a duplicate claim.
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    from suites.backend.fp_region.testbenches.pipe_falu_fmul_fcvt_fcmp.env.bundle import Ownership

    ownership = Ownership()
    ownership.claim("issue_in", "in_is0Next_valid")
    with pytest.raises(BundleContractError):
        ownership.claim("other", "in_is0Next_valid")


def test_unmapped_port_raises():
    """A real port with no channel mapping raises instead of being dropped."""
    inventory = {"in_unknown_signal": ("in", 1)}
    with pytest.raises(BundleContractError):
        assign_channels(inventory)


def test_direction_mismatch_raises():
    """A drive channel holding an output port is rejected."""
    # out_busyTableF2I is an output but the model below claims it as drive.
    inventory = {"out_busyTableF2I": ("out", 3)}
    with pytest.raises(BundleContractError):
        assign_channels(inventory)


def test_partial_drive_raises(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """Driving a partial channel shape raises before any pin write."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    result = build_bundles(native_dut)
    issue_in = result.channel("issue_in")
    with pytest.raises((ValueError, TypeError)):
        issue_in.drive({"in_is0Next_valid": 1})


def test_observe_channel_cannot_be_driven(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """Observe-only channels reject drive attempts."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    result = build_bundles(native_dut)
    with pytest.raises(BundleContractError):
        result.channel("writeback").drive({})


def test_semantic_widths_and_one_bit_controls(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """Documented widths and boolean control widths hold on the real DUT."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    inventory = snapshot_ports(native_dut)
    validate_widths(inventory)
    for port, expected in SEMANTIC_WIDTHS.items():
        assert inventory[port][1] == expected, (port, inventory[port][1], expected)


def test_observation_limits_are_declared():
    """The outstanding observation gaps stay explicitly recorded."""
    for key in ("O-RESP-ID", "O-LOADDEP", "O-WB-SPLIT", "O-WBNEXT", "O-RDADDR"):
        assert OBSERVATION_LIMITS.get(key)
