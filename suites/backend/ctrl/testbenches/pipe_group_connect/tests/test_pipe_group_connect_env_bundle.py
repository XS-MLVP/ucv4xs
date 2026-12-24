"""Real-export Bundle and ownership checks for the PipeGroupConnect env."""

import pytest

from toffee import Bundle, Field

from suites.backend.ctrl.testbenches.pipe_group_connect.env.bundle import (
    LANES,
    PortClaimError,
    PortMapError,
    PortOwnership,
    PortSpec,
    build_bundle,
    default_port_ownership,
    expected_port_specs,
    verify_ports,
)


def test_expected_specs_match_the_real_export(pipe_group_connect__dut):
    dut = pipe_group_connect__dut
    specs = expected_port_specs()
    assert len(specs) == 1542
    # The verification above is the same call build_bundle performs first.
    assert verify_ports(dut, specs) == specs


def test_bundle_binds_every_real_pin_once(pipe_group_connect__dut):
    dut = pipe_group_connect__dut
    bundle = build_bundle(dut)
    assert len(bundle) == 3
    assert len(bundle["ingress"]) == LANES
    assert len(bundle["egress"]) == LANES
    # 4 control + 2 * (lane0 97 + seven lanes * 96) = 1542 real leaves.
    assert len(list(bundle.leaves())) == 1542
    assert len(bundle.ownership.claims) == 1542
    # Lane 0 carries snapshot in both directions; lanes 1-7 do not.
    assert "snapshot" in bundle["ingress"][0]["bits"]
    assert "snapshot" not in bundle["ingress"][1]["bits"]
    assert "snapshot" in bundle["egress"][0]["bits"]
    assert "snapshot" not in bundle["egress"][7]["bits"]
    assert len(bundle["ingress"][0]["bits"]) == 95
    assert len(bundle["ingress"][1]["bits"]) == 94


def test_ready_valid_roles_follow_dut_directions(pipe_group_connect__dut):
    dut = pipe_group_connect__dut
    bundle = build_bundle(dut)
    from toffee import Role

    assert all(h.role is Role.PRODUCER for h in bundle.handshake_ingress)
    assert all(h.role is Role.CONSUMER for h in bundle.handshake_egress)


def test_missing_declared_port_is_rejected(pipe_group_connect__dut):
    dut = pipe_group_connect__dut
    bad = expected_port_specs()
    name = "io_in_0_bits_not_a_real_field"
    bad[name] = PortSpec(name, "in", 1)
    with pytest.raises(PortMapError, match="missing"):
        verify_ports(dut, bad)


def test_widened_interface_is_rejected(pipe_group_connect__dut):
    dut = pipe_group_connect__dut
    bad = expected_port_specs()
    name = "io_in_0_bits_fuType"
    original = bad[name]
    bad[name] = PortSpec(name, original.direction, original.width + 1)
    with pytest.raises(PortMapError, match="width"):
        verify_ports(dut, bad)


def test_flipped_direction_is_rejected(pipe_group_connect__dut):
    dut = pipe_group_connect__dut
    bad = expected_port_specs()
    name = "io_in_0_ready"
    original = bad[name]
    bad[name] = PortSpec(name, "in", original.width)
    with pytest.raises(PortMapError, match="direction"):
        verify_ports(dut, bad)


def test_bind_rechecks_declared_width(pipe_group_connect__dut):
    dut = pipe_group_connect__dut
    with pytest.raises(ValueError, match="width mismatch"):
        Bundle.bind(dut, {"x": Field("io_in_0_bits_fuType", 31)}, path="probe")


@pytest.mark.envcheck
@pytest.mark.selftest
def test_second_claim_on_one_pin_is_rejected():
    ownership = default_port_ownership()
    with pytest.raises(PortClaimError, match="already claimed"):
        ownership.claim("another.driver", ["io_in_0_valid"], "drive")


@pytest.mark.envcheck
@pytest.mark.selftest
def test_driving_a_dut_output_is_rejected():
    ownership = default_port_ownership()
    with pytest.raises(PortClaimError, match="cannot drive"):
        ownership.claim("bad.driver", ["io_in_0_ready"], "drive")


@pytest.mark.envcheck
@pytest.mark.selftest
def test_observing_a_dut_input_is_rejected():
    ownership = default_port_ownership()
    with pytest.raises(PortClaimError, match="cannot observe"):
        ownership.claim("bad.monitor", ["io_in_0_valid"], "observe")


@pytest.mark.envcheck
@pytest.mark.selftest
def test_incomplete_ownership_is_rejected():
    ownership = PortOwnership()
    ownership.claim("env.control", ["clock"], "drive")
    with pytest.raises(PortClaimError, match="no owner"):
        ownership.assert_complete()


@pytest.mark.envcheck
@pytest.mark.selftest
def test_unknown_claim_is_rejected():
    ownership = PortOwnership()
    with pytest.raises(PortClaimError, match="unknown port"):
        ownership.claim("x", ["io_in_0_not_a_pin"], "drive")
