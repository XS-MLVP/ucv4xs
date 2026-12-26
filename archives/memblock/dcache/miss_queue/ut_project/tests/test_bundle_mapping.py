"""Self-checks for the real-port MissQueue Bundle map and ownership rules.

These tests only validate the testbench binding/metadata layer; they are not
DUT functional scenarios and do not count toward DUT functional coverage.
"""

from __future__ import annotations

import pytest

from env import (
    BUNDLE_SPECS,
    BundleSpec,
    FieldSpec,
    MissQueueBundles,
    PortBindingError,
    PortOwnershipError,
    PortOwnershipLedger,
)


@pytest.mark.selftest
def test_bundle_map_covers_all_real_ports_once(bundles):
    """Every exported DUT pin is bound exactly once with matching metadata."""
    assert len(bundles) == len(BUNDLE_SPECS)
    assert len(bundles.input_bundles) + len(bundles.output_bundles) == len(bundles)
    assert set(bundles.input_bundles) | set(bundles.output_bundles) == set(bundles.names)
    assert len(bundles.leaf_owners) == 377

    for spec in BUNDLE_SPECS:
        bundle = bundles[spec.name]
        assert set(bundle.keys()) == {field.name for field in spec.fields}
        value = bundle.sample()
        for field in spec.fields:
            # Sampled leaf width must equal the declared width; no zero-filled
            # or truncated replacement field can pass here.
            assert value[field.name].width == field.width, (spec.name, field.name)
            assert field.port in bundles.leaf_owners
            owner, bundle_name, field_name = bundles.leaf_owners[field.port]
            assert (owner, bundle_name, field_name) == (spec.owner, spec.name, field.name)


@pytest.mark.selftest
def test_bundle_ownership_ledger_rejects_conflicts(bundles):
    ledger = PortOwnershipLedger(bundles)
    claimed = ledger.claim("driver.queryMQ_0", "query_req_0")
    assert len(claimed) == len(bundles.signals("query_req_0"))

    with pytest.raises(PortOwnershipError, match="already claimed"):
        ledger.claim("driver.queryMQ_0", "query_req_0")

    with pytest.raises(PortOwnershipError, match="claim conflict"):
        ledger.claim("driver.other", "query_req_0")

    with pytest.raises(PortOwnershipError, match="cannot drive output bundle"):
        ledger.claim("monitor.fake_driver", "query_out_0")

    ledger.release("driver.queryMQ_0")
    assert "driver.queryMQ_0" not in ledger.claims
    ledger.claim("driver.other", "query_req_0")
    assert ledger.claims["driver.other"] == "query_req_0"


@pytest.mark.selftest
def test_bundle_rejects_missing_port(native_dut):
    specs = (
        BundleSpec(
            "bad_missing",
            "driver.test",
            "in",
            (FieldSpec("valid", "io_queryMQ_0_missing_port", "in", 1),),
        ),
    )
    with pytest.raises(PortBindingError, match="missing DUT port"):
        MissQueueBundles(native_dut, specs)


@pytest.mark.selftest
def test_bundle_rejects_direction_and_width_mismatch(native_dut):
    wrong_direction = (
        BundleSpec(
            "bad_direction",
            "driver.test",
            "in",
            (FieldSpec("ready", "io_queryMQ_0_ready", "in", 1),),
        ),
    )
    with pytest.raises(PortBindingError, match="direction mismatch"):
        MissQueueBundles(native_dut, wrong_direction)

    wrong_width = (
        BundleSpec(
            "bad_width",
            "driver.test",
            "in",
            (FieldSpec("valid", "io_queryMQ_0_req_valid", "in", 4),),
        ),
    )
    with pytest.raises(PortBindingError, match="width mismatch"):
        MissQueueBundles(native_dut, wrong_width)


@pytest.mark.selftest
def test_bundle_rejects_duplicate_ownership_and_unmapped_ports(native_dut):
    duplicate = (
        BundleSpec(
            "owner_a",
            "driver.a",
            "in",
            (FieldSpec("valid", "io_queryMQ_0_req_valid", "in", 1),),
        ),
        BundleSpec(
            "owner_b",
            "driver.b",
            "in",
            (FieldSpec("valid", "io_queryMQ_0_req_valid", "in", 1),),
        ),
    )
    with pytest.raises(PortOwnershipError, match="duplicate ownership"):
        MissQueueBundles(native_dut, duplicate)

    with pytest.raises(PortBindingError, match="unmapped exported DUT ports"):
        MissQueueBundles(native_dut, ())

    duplicate_names = (
        BundleSpec(
            "same_name",
            "driver.a",
            "in",
            (FieldSpec("valid", "io_queryMQ_0_req_valid", "in", 1),),
        ),
        BundleSpec(
            "same_name",
            "driver.b",
            "in",
            (FieldSpec("valid", "io_queryMQ_1_req_valid", "in", 1),),
        ),
    )
    with pytest.raises(PortBindingError, match="duplicate bundle name"):
        MissQueueBundles(native_dut, duplicate_names)

    duplicate_fields = (
        BundleSpec(
            "dup_field",
            "driver.a",
            "in",
            (
                FieldSpec("valid", "io_queryMQ_0_req_valid", "in", 1),
                FieldSpec("valid", "io_queryMQ_1_req_valid", "in", 1),
            ),
        ),
    )
    with pytest.raises(PortBindingError, match="duplicate field"):
        MissQueueBundles(native_dut, duplicate_fields)
