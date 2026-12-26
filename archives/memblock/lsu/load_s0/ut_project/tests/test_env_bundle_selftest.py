"""Self-checks for the LoadUnitS0 Bundle mapping and ownership layer.

These checks validate the verification infrastructure (port completeness,
direction/width rejection, no silent zero fill and unique ownership); they
do not count as DUT functional verification.
"""

from __future__ import annotations

import pytest
from toffee.data import Field

from env.bundle import (
    ALL_SPECS,
    INPUT_SPECS,
    INPUT_SCHEMA,
    OUTPUT_SPECS,
    OUTPUT_SCHEMA,
    ClaimConflictError,
    DirectionMismatchError,
    DuplicateDriverError,
    LoadUnitS0Bundle,
    MissingPortError,
    PortDirection,
    PortOwnership,
    WidthMismatchError,
    bind_checked_bundle,
    validate_schema_against_dut,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binds_every_actual_port_with_direction_and_width(native_dut):
    bundle = LoadUnitS0Bundle(native_dut)

    assert len(INPUT_SPECS) == 156
    assert len(OUTPUT_SPECS) == 106
    assert len(ALL_SPECS) == 262
    assert len(list(bundle.inputs.leaves())) == 156
    assert len(list(bundle.outputs.leaves())) == 106

    for spec in INPUT_SPECS:
        signal = getattr(native_dut, spec.source)
        assert signal.IsInIO() and not signal.IsOutIO(), spec.dotted_path
    for spec in OUTPUT_SPECS:
        signal = getattr(native_dut, spec.source)
        assert signal.IsOutIO() and not signal.IsInIO(), spec.dotted_path

    snapshot_inputs = bundle.sample_inputs()
    snapshot_outputs = bundle.sample_outputs()
    assert "unalign_tail" in snapshot_inputs
    assert "pipe_out" in snapshot_outputs
    assert "tlb_req" in snapshot_outputs

    assert bundle.ownership.owner_of("inputs.clock") == "clock_backend"
    assert (
        bundle.ownership.owner_of("inputs.unalign_tail.valid")
        == "lane_driver_unalign_tail"
    )
    assert bundle.ownership.owner_of("inputs.reset") == "control_driver"
    assert bundle.ownership.owner_of("outputs.pipe_out.valid") is None
    bundle.ownership.assert_complete()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_missing_unknown_width_and_direction_mismatches(native_dut):
    with pytest.raises(MissingPortError, match="missing from Bundle schema"):
        validate_schema_against_dut(
            native_dut,
            input_schema={"clock": Field("clock", 1)},
            output_schema={"is128": Field("io_is128Req", 1)},
        )

    with pytest.raises(MissingPortError, match="do not exist"):
        validate_schema_against_dut(
            native_dut,
            input_schema=dict(INPUT_SCHEMA, absent=Field("io_does_not_exist", 1)),
            output_schema=OUTPUT_SCHEMA,
        )

    with pytest.raises(DirectionMismatchError, match="expected DUT input"):
        bind_checked_bundle(
            native_dut,
            {"bad": Field("io_pipeOut_valid", 1)},
            PortDirection.INPUT,
            path="bad",
        )

    with pytest.raises(DirectionMismatchError, match="expected DUT output"):
        bind_checked_bundle(
            native_dut,
            {"bad": Field("io_dcacheReq_ready", 1)},
            PortDirection.OUTPUT,
            path="bad",
        )

    with pytest.raises(WidthMismatchError, match="width mismatch"):
        bind_checked_bundle(
            native_dut,
            {"bad": Field("io_pipeOut_bits_vaddr", 49)},
            PortDirection.OUTPUT,
            path="bad",
        )

    bundle = LoadUnitS0Bundle(native_dut)
    with pytest.raises(ValueError, match="shape mismatch"):
        bundle.inputs.unalign_tail.drive({"valid": 1})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_ownership_rejects_duplicate_and_conflicting_claims(native_dut):
    registry = PortOwnership()
    registry.claim("driver_a", "inputs.unalign_tail")
    assert registry.owner_of("inputs.unalign_tail.valid") == "driver_a"
    assert registry.owner_of("inputs.unalign_tail.bits.vaddr") == "driver_a"

    with pytest.raises(ClaimConflictError, match="already claimed by 'driver_a'"):
        registry.claim("driver_b", "inputs.unalign_tail.valid")

    with pytest.raises(DuplicateDriverError, match="more than once"):
        registry.claim(
            "driver_c",
            "inputs.unalign_tail",
            "inputs.unalign_tail.valid",
        )

    with pytest.raises(DirectionMismatchError, match="cannot claim DUT output"):
        registry.claim("driver_d", "outputs.pipe_out")

    with pytest.raises(MissingPortError, match="unknown Bundle claim path"):
        registry.claim("driver_e", "inputs.does_not_exist")

    planned = PortOwnership(auto_claim_plan=True)
    planned.assert_complete()
    assert sum(
        1
        for spec in INPUT_SPECS
        if planned.owner_of(spec.dotted_path) == "lane_driver_unalign_tail"
    ) == 41
    assert sum(
        1
        for spec in INPUT_SPECS
        if planned.owner_of(spec.dotted_path) == "control_driver"
    ) == 3
    assert planned.owner_of("inputs.clock") == "clock_backend"

    bundle = LoadUnitS0Bundle(native_dut)
    with pytest.raises(ClaimConflictError):
        bundle.claim("second_driver", "inputs.reset")
