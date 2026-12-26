"""Self-checks for the DCacheWrapper Toffee Bundle mapping and ownership."""

import pytest
from toffee import Bundle

from env.bundle import (
    DCacheWrapperBundles,
    GroupSpec,
    IN,
    MissingPortError,
    OUT,
    PortCoverageError,
    PortDirectionError,
    PortOwnershipError,
    PortSpec,
    PortWidthError,
    bind_bundles,
    build_expected_groups,
    expected_port_table,
    inspect_dut_ports,
)


def _single_group(name, direction, port, width):
    return {
        name: GroupSpec(
            name,
            direction,
            "selftest",
            {"field": PortSpec(port, width, direction)},
        )
    }


@pytest.mark.selftest
def test_bundle_inventory_and_binding(native_dut):
    """The real 857-port boundary binds into unique Toffee Bundles."""
    bundles = bind_bundles(native_dut)
    stats = bundles.verify_unique_ownership()
    assert stats == {
        "groups": len(build_expected_groups()),
        "ports": 857,
        "inputs": 437,
        "outputs": 420,
    }

    actual = inspect_dut_ports(native_dut)
    assert len(actual) == 857
    table = expected_port_table()
    assert set(table) == set(actual)
    for port, (width, direction) in table.items():
        assert (actual[port].width, actual[port].direction) == (width, direction), port

    assert len(bundles) == len(bundles.group_specs)
    for group_name in bundles:
        bundle = bundles[group_name]
        assert isinstance(bundle, Bundle)
        sample = bundles.sample(group_name)
        assert sample.as_dict(), group_name
        expected_ports = bundles.group_ports(group_name)
        leaves = [path for path, _ in bundle.leaves()]
        assert len(leaves) == len(expected_ports), group_name
        for port in expected_ports:
            assert bundles.owner_of(port) == group_name

    # Spot-check nested live access on the actual DUT port names.
    load0 = bundles["load_0_drive"]
    assert load0.req.valid is native_dut.io_lsu_load_0_req_valid
    assert load0.req.bits.vaddr is native_dut.io_lsu_load_0_req_bits_vaddr
    l2 = bundles["l2_ch1_monitor"]
    assert l2.a.bits.address is native_dut.auto_client_nodes_out_1_a_bits_address
    perf = bundles["perf_monitor"]
    assert perf.perf_41 is native_dut.io_perf_41_value


@pytest.mark.selftest
def test_bundle_missing_field_is_rejected(native_dut):
    """A field absent from the exported ports raises instead of zero-filling."""
    groups = _single_group("bad", IN, "definitely_not_an_exported_port", 1)
    with pytest.raises(MissingPortError, match="definitely_not_an_exported_port"):
        DCacheWrapperBundles(native_dut, groups)


@pytest.mark.selftest
def test_bundle_width_mismatch_is_rejected(native_dut):
    """A real port whose width disagrees with the contract raises."""
    groups = _single_group("bad", IN, "clock", 2)
    with pytest.raises(PortWidthError, match="width mismatch"):
        DCacheWrapperBundles(native_dut, groups)


@pytest.mark.selftest
def test_bundle_direction_mismatch_is_rejected(native_dut):
    """An output port cannot be bound as a driver input."""
    groups = _single_group("bad", IN, "io_lsu_load_0_req_ready", 1)
    with pytest.raises(PortDirectionError, match="direction mismatch"):
        DCacheWrapperBundles(native_dut, groups)


@pytest.mark.selftest
def test_bundle_duplicate_port_claim_is_rejected(native_dut):
    """The same exported port cannot be owned by two bundle groups."""
    groups = _single_group("first", IN, "clock", 1)
    groups.update(_single_group("second", IN, "clock", 1))
    with pytest.raises(PortOwnershipError, match="claimed by both"):
        DCacheWrapperBundles(native_dut, groups)


@pytest.mark.selftest
def test_bundle_unclaimed_exported_port_is_rejected(native_dut):
    """A partial mapping fails instead of silently leaving ports unowned."""
    groups = _single_group("only_clock", IN, "clock", 1)
    with pytest.raises(PortCoverageError, match="not owned"):
        DCacheWrapperBundles(native_dut, groups)


@pytest.mark.selftest
def test_bundle_driver_claim_conflict(native_dut):
    """Two drivers cannot claim the same input group; outputs are not drivable."""
    bundles = bind_bundles(native_dut)
    bundles.claim_driver("lsu", "load_0_drive")
    assert bundles.driver_of("load_0_drive") == "lsu"
    bundles.claim_driver("lsu", "load_0_drive")  # idempotent for same owner
    with pytest.raises(PortOwnershipError, match="already claimed"):
        bundles.claim_driver("other", "load_0_drive")
    with pytest.raises(PortDirectionError, match="non-input group"):
        bundles.claim_driver("other", "load_0_monitor")
    bundles.release_driver("lsu")
    assert bundles.driver_of("load_0_drive") is None
    bundles.claim_driver("other", "load_0_drive")
    assert bundles.driver_of("load_0_drive") == "other"


@pytest.mark.selftest
def test_expected_groups_are_a_complete_partition():
    """The independent schema partitions the 857-port boundary."""
    groups = build_expected_groups()
    table = expected_port_table(groups)
    assert len(table) == 857
    assert sum(1 for _, d in table.values() if d == IN) == 437
    assert sum(1 for _, d in table.values() if d == OUT) == 420
    for group in groups.values():
        assert group.direction in (IN, OUT)
