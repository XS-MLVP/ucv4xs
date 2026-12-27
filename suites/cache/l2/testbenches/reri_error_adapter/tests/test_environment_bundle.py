"""Self-checks for exact DUT Bundle binding and unique port ownership."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.reri_error_adapter.env.bundle import (
    BundlePortError,
    DRIVER_PORT_GROUPS,
    INPUT_PORTS,
    OUTPUT_PORTS,
    PORT_SPECS,
    PortClaims,
    PortOwnershipError,
    ReriErrorAdapterBundle,
    validate_port_inventory,
)


def _valid_inventory() -> dict[str, tuple[str, int]]:
    return {
        name: (spec.direction, spec.width)
        for name, spec in PORT_SPECS.items()
    }


@pytest.mark.selftest
def test_bundle_binds_exact_real_port_inventory(reri_error_adapter_native_dut):
    bundle = ReriErrorAdapterBundle(reri_error_adapter_native_dut)

    assert set(bundle.all) == set(PORT_SPECS)
    assert set(bundle.inputs) == {"clock", "reset", "a", "d", "errors"}
    assert set(bundle.outputs) == {"a", "d", "irq"}
    assert set(bundle.inputs.a.bits) == {
        "opcode",
        "size",
        "source",
        "address",
        "mask",
        "data",
    }
    assert set(bundle.outputs.d.bits) == {"opcode", "size", "source", "data"}
    assert set(bundle.inputs.errors) == {
        "source0",
        "source1",
        "source2",
        "source3",
    }
    assert set(bundle.inputs.errors.source2) == {"valid", "paddr", "severity"}
    assert set(bundle.inputs.errors.source0) == {
        "valid",
        "paddr",
        "severity",
        "error_source",
    }
    assert set(bundle.outputs.irq) == {"nmi", "extern"}

    snapshot = bundle.sample()
    assert set(snapshot) == set(PORT_SPECS)


@pytest.mark.selftest
@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda ports: ports.pop("io_nmi"), "missing DUT ports.*io_nmi"),
        (
            lambda ports: ports.__setitem__("unexpected_port", ("input", 1)),
            "unexpected DUT ports.*unexpected_port",
        ),
        (
            lambda ports: ports.__setitem__(
                "auto_in_a_bits_address", ("input", 29)
            ),
            "auto_in_a_bits_address width mismatch",
        ),
        (
            lambda ports: ports.__setitem__(
                "auto_in_d_bits_source", ("input", 5)
            ),
            "auto_in_d_bits_source direction mismatch",
        ),
    ],
)
def test_bundle_rejects_incomplete_or_changed_port_inventory(mutation, message):
    ports = _valid_inventory()
    mutation(ports)
    with pytest.raises(BundlePortError, match=message):
        validate_port_inventory(ports)


@pytest.mark.selftest
def test_driver_ownership_partition_and_conflicts():
    claimed: set[str] = set()
    for owner, ports in DRIVER_PORT_GROUPS.items():
        assert owner
        assert ports
        assert not claimed.intersection(ports)
        claimed.update(ports)
    assert claimed == set(INPUT_PORTS)
    assert claimed.isdisjoint(OUTPUT_PORTS)

    claims = PortClaims()
    claims.claim("tl_driver", DRIVER_PORT_GROUPS["tl_driver"])
    assert claims.owners["auto_in_a_valid"] == "tl_driver"

    with pytest.raises(PortOwnershipError, match="auto_in_a_valid claim conflict"):
        claims.claim("duplicate_driver", ("auto_in_a_valid",))

    with pytest.raises(PortOwnershipError, match="cannot claim DUT output"):
        claims.claim("bad_driver", ("auto_in_d_valid",))

    claims.release("tl_driver")
    assert not claims.owners
