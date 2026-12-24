"""Bundle port-map and ownership self-checks against the real DecodeStage DUT."""

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTDecodeStage = _ucv_load_dut_class('decode_stage')
from suites.backend.ctrl.testbenches.decode_stage.env.bundle import (
    ClaimConflictError,
    DecodeStageBundles,
    DirectionMismatchError,
    IncompleteDriveError,
    MissingPortError,
    PortBindingError,
    PortOwnership,
    PortSpec,
    UnknownFieldError,
    WidthMismatchError,
    mop_request_schema,
)


@pytest.fixture
def raw_dut():
    dut = DUTDecodeStage(["+verilator+seed+1"])
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_inventory_covers_real_ports(raw_dut):
    bundles = DecodeStageBundles(raw_dut)
    inventory = bundles.validate()
    assert len(inventory) == 929
    assert set(bundles.mop_request) == set(range(8))
    assert set(bundles.uop_response) == set(range(8))
    assert len(bundles.mop_request[0].specs) == 27
    assert len(bundles.uop_response[0].specs) == 83
    assert len(bundles.csr.specs) == 25
    assert bundles.ownership.owner_of("in_mop_0_valid") == "upstream.mop0"
    assert bundles.ownership.owner_of("out_uop_0_ready") == "rename.uop0"
    assert bundles.ownership.owner_of("out_uop_0_valid") is None


@pytest.mark.selftest
@pytest.mark.envcheck
def test_missing_port_is_rejected(raw_dut):
    bundles = DecodeStageBundles(raw_dut, PortOwnership())
    with pytest.raises(MissingPortError):
        bundles._bind(
            "missing",
            "observe",
            {"field": PortSpec("not_a_real_port", 1, "out")},
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_width_mismatch_is_rejected(raw_dut):
    bundles = DecodeStageBundles(raw_dut, PortOwnership())
    with pytest.raises(WidthMismatchError):
        bundles._bind(
            "wrong_width",
            "observe",
            {"field": PortSpec("out_uop_0_valid", 2, "out")},
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_direction_mismatch_is_rejected(raw_dut):
    bundles = DecodeStageBundles(raw_dut, PortOwnership())
    with pytest.raises(DirectionMismatchError):
        bundles._bind(
            "wrong_direction",
            "observe",
            {"field": PortSpec("in_mop_0_valid", 1, "in")},
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_duplicate_driver_claim_is_rejected(raw_dut):
    ownership = PortOwnership()
    DecodeStageBundles(raw_dut, ownership)
    with pytest.raises(ClaimConflictError):
        ownership.claim("other.upstream", mop_request_schema(0).values())


@pytest.mark.selftest
@pytest.mark.envcheck
def test_unknown_field_is_rejected(raw_dut):
    bundles = DecodeStageBundles(raw_dut)
    payload = {field: 0 for field in bundles.mop_request[0].specs}
    payload["bogus"] = 0
    with pytest.raises(UnknownFieldError):
        bundles.mop_request[0].drive(payload)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_incomplete_drive_is_rejected(raw_dut):
    bundles = DecodeStageBundles(raw_dut)
    with pytest.raises(IncompleteDriveError):
        bundles.mop_request[0].drive({"valid": 1})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_observed_bundle_cannot_be_driven(raw_dut):
    bundles = DecodeStageBundles(raw_dut)
    with pytest.raises(PortBindingError):
        bundles.mop_ready[0].drive({"ready": 1})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_drive_requires_exact_declared_fields(raw_dut):
    bundles = DecodeStageBundles(raw_dut)
    payload = {field: 0 for field in bundles.uop_ready[0].specs}
    bundles.uop_ready[0].drive(payload)
    assert raw_dut.out_uop_0_ready.value == 0
