"""Self-checks for the exported-port Bundle mapping and ownership rules.

These nodes verify only binding, direction, width and unique-ownership
behavior against the real generated wrapper; they are marked `selftest` and
do not provide DUT functional coverage credit.
"""

import dataclasses

import pytest

from env.bundle import (
    PORT_CLAIMS,
    BundleOwnershipError,
    BundleSchemaError,
    PortClaim,
    bind_dut_ports,
    build_schema,
    exported_port_names,
    validate_port_claims,
)


@pytest.mark.selftest
def test_bundle_binds_all_exported_ports_with_unique_ownership(native_dut):
    ports = bind_dut_ports(native_dut)
    assert len(ports.claims) == 83
    exported = set(exported_port_names(native_dut))
    assert len(exported) == 83
    assert {claim.source for claim in ports.claims} == exported
    # Logical leaves are the real native signal objects, not copies or zeros.
    assert ports.bundle.clock is native_dut.clock
    assert ports.bundle.reset is native_dut.reset
    assert ports.bundle.enq[0].valid is native_dut.io_enq_req_0_valid
    assert ports.bundle.enq[7].num_ls_elem is native_dut.io_enq_req_7_bits_numLsElem
    assert ports.bundle.ldin[2].need_rep is native_dut.io_ldin_2_bits_rep_info_need_rep
    assert ports.bundle.out.lq_deq_bits is native_dut.io_lqDeq_bits
    assert ports.bundle.out.lq_recover_stall is native_dut.io_lqRecoverStall
    # Every owner is unique and matches its role.
    owners = {}
    for claim in ports.claims:
        assert claim.source not in owners
        owners[claim.source] = claim.owner
    assert owners["clock"] == "execution:clock"
    assert owners["reset"] == "driver:reset"
    assert owners["io_redirect_valid"] == "driver:redirect"
    assert owners["io_enq_req_0_valid"] == "driver:dispatch"
    assert owners["io_ldin_1_valid"] == "driver:writeback"
    assert owners["io_lqDeq_valid"] == "monitor"
    # Sample path works and exposes nested fields.
    sample = ports.sample()
    assert "enq" in sample and len(sample["enq"]) == 8
    assert "ldin" in sample and len(sample["ldin"]) == 3
    assert "lq_deq_bits" in sample["out"]


@pytest.mark.selftest
def test_bundle_rejects_unclaimed_or_missing_exported_port(native_dut):
    partial = tuple(
        claim for claim in PORT_CLAIMS if claim.source != "io_lqRecoverStall"
    )
    with pytest.raises(BundleSchemaError, match="unclaimed exported ports"):
        bind_dut_ports(native_dut, claims=partial)

    ghost = tuple(PORT_CLAIMS) + (
        PortClaim("out.lq_empty", "io_lqEmpty", 1, "out", "monitor"),
    )
    with pytest.raises(BundleSchemaError, match="not exported|missing exported port"):
        bind_dut_ports(native_dut, claims=ghost)


@pytest.mark.selftest
def test_bundle_rejects_duplicate_driver_and_claim_conflict():
    duplicate_source = tuple(PORT_CLAIMS) + (
        PortClaim("redirect.valid_dup", "io_redirect_valid", 1, "in", "driver:dispatch"),
    )
    with pytest.raises(BundleOwnershipError, match="claim conflict"):
        validate_port_claims(duplicate_source)

    duplicate_path = tuple(PORT_CLAIMS) + (
        PortClaim("redirect.valid", "io_enq_req_0_valid", 1, "in", "driver:dispatch"),
    )
    with pytest.raises(BundleOwnershipError, match="duplicate logical field path"):
        validate_port_claims(duplicate_path)

    bad_owner = tuple(
        dataclasses.replace(claim, owner="driver:dispatch")
        if claim.path == "out.lq_deq_valid"
        else claim
        for claim in PORT_CLAIMS
    )
    with pytest.raises(BundleOwnershipError, match="cannot be claimed by driver"):
        validate_port_claims(bad_owner)

    bad_input_owner = tuple(
        dataclasses.replace(claim, owner="monitor")
        if claim.path == "redirect.valid"
        else claim
        for claim in PORT_CLAIMS
    )
    with pytest.raises(BundleOwnershipError, match="driver/execution role"):
        validate_port_claims(bad_input_owner)


@pytest.mark.selftest
def test_bundle_rejects_width_and_direction_mismatch(native_dut):
    bad_width = tuple(
        dataclasses.replace(claim, width=5)
        if claim.source == "io_lqDeq_bits"
        else claim
        for claim in PORT_CLAIMS
    )
    with pytest.raises(BundleSchemaError, match="width mismatch"):
        bind_dut_ports(native_dut, claims=bad_width)

    bad_direction = tuple(
        dataclasses.replace(claim, direction="out", owner="monitor")
        if claim.source == "clock"
        else claim
        for claim in PORT_CLAIMS
    )
    with pytest.raises(BundleSchemaError, match="direction mismatch"):
        bind_dut_ports(native_dut, claims=bad_direction)

    bad_direction2 = tuple(
        dataclasses.replace(claim, direction="in", owner="driver:dispatch")
        if claim.source == "io_lqDeq_valid"
        else claim
        for claim in PORT_CLAIMS
    )
    with pytest.raises(BundleSchemaError, match="direction mismatch"):
        bind_dut_ports(native_dut, claims=bad_direction2)
