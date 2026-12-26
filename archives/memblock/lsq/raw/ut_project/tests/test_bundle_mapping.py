"""Bundle port mapping and ownership self-check (no DUT functional credit)."""

import copy

import pytest

from env.bundle import (
    BundleBindingError,
    Port,
    bind_bundles,
    default_channel_specs,
    iter_port_claims,
)


@pytest.mark.selftest
def test_bundle_binds_every_exported_port_once(native_dut):
    bound = bind_bundles(native_dut)
    summary = bound.summary()
    actual_ports = sorted(str(key) for key in native_dut.GetXPort().GetKeys())
    assert summary["ports"] == len(actual_ports) == 119
    assert summary["owners"] == len(bound.owners())
    assert summary["inputs"] + summary["outputs"] == summary["ports"]
    assert summary["inputs"] > 0 and summary["outputs"] > 0
    assert sorted(summary["port_owners"]) == actual_ports
    assert len(set(summary["port_owners"].values())) == summary["owners"]
    # Each owner is a Toffee Bundle with sampled immutable values.
    sampled = bound.sample()
    assert set(sampled) == set(bound.owners())
    for owner in bound.owners():
        assert sampled[owner] is not None


@pytest.mark.selftest
def test_bundle_negative_controls(native_dut):
    # Missing actual port is rejected (no silent zero-fill).
    specs = copy.deepcopy(default_channel_specs())
    del specs["lqFull"]["value"]
    del specs["lqFull"]
    with pytest.raises(BundleBindingError, match="missing from Bundle ownership"):
        bind_bundles(native_dut, specs=specs)

    # Schema referencing a non-exported port is rejected.
    specs = copy.deepcopy(default_channel_specs())
    specs["extra"] = {"bogus": Port("io_no_such_port", 1, "out")}
    with pytest.raises(BundleBindingError, match="non-exported"):
        bind_bundles(native_dut, specs=specs)

    # Duplicate port claim across owners is rejected.
    specs = copy.deepcopy(default_channel_specs())
    specs["duplicate_owner"] = {"lqFull": Port("io_lqFull", 1, "out")}
    with pytest.raises(BundleBindingError, match="duplicate port claim"):
        bind_bundles(native_dut, specs=specs)

    # Direction mismatch is rejected.
    specs = copy.deepcopy(default_channel_specs())
    specs["lqFull"]["value"] = Port("io_lqFull", 1, "in")
    with pytest.raises(BundleBindingError, match="direction mismatch"):
        bind_bundles(native_dut, specs=specs)

    # Width mismatch is rejected.
    specs = copy.deepcopy(default_channel_specs())
    specs["perf"]["perf_0"] = Port("io_perf_0_value", 5, "out")
    with pytest.raises(BundleBindingError, match="width mismatch"):
        bind_bundles(native_dut, specs=specs)


@pytest.mark.selftest
def test_bundle_driver_ownership_controls(native_dut):
    bound = bind_bundles(native_dut)
    # Output-only bundles cannot be claimed as drivers.
    with pytest.raises(BundleBindingError, match="not input-only"):
        bound.claim_driver("lqFull")
    # Input bundle claim is unique.
    assert bound.claim_driver("query_0_in") == "query_0_in"
    with pytest.raises(BundleBindingError, match="already claimed"):
        bound.claim_driver("query_0_in")
    # Driving before a claim is rejected.
    with pytest.raises(BundleBindingError, match="no driver claim"):
        bound.drive("query_1_in", {})
    # Output ports cannot be driven even through a bundle.
    with pytest.raises(ValueError, match="DUT output"):
        bound["lqFull"].drive({"value": 1})
    # Claimed input bundle can be driven and sampled back.
    bound.drive(
        "query_0_in",
        {
            "req_valid": 0,
            "req_bits": {
                "robIdx": {"flag": 0, "value": 0, "isFormer": 0},
                "paddr": 0,
                "sqIdx": {"first_flag": 0, "second_flag": 0, "value": 0},
                "dataValid": 0,
                "mask": 0,
                "isRVC": 0,
                "ftqPtr": {"flag": 0, "value": 0},
                "ftqOffset": 0,
            },
            "revokeLastCycle": 0,
            "revokeLastLastCycle": 0,
        },
    )
    assert bound["query_0_in"].sample() is not None
    bound.release_driver("query_0_in")
    assert "query_0_in" not in bound.driver_owners()


@pytest.mark.selftest
def test_bundle_claim_catalog_is_unique_and_complete():
    claims = list(iter_port_claims())
    names = [claim.port.name for claim in claims]
    assert len(names) == 119
    assert len(set(names)) == len(names)
    assert sum(1 for claim in claims if claim.port.direction == "in") == 82
    assert sum(1 for claim in claims if claim.port.direction == "out") == 37
