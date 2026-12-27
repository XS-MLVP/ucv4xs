"""Self-checks for the reri_error_adapter functional coverage model."""

from __future__ import annotations

from suites.cache.l2 import ROOT as SUITE_ROOT

from pathlib import Path

import pytest

from suites.cache.l2.testbenches.reri_error_adapter.coverage import (
    COVERAGE_TRACEABILITY,
    DEFERRED_COVERAGE_GAPS,
    ERR_ROUTE_CROSS_INCLUDE,
    FORMAL_COVERAGE_GROUPS,
    instantiate_formal_groups,
    instantiate_selftest_group,
    sample_tl_channel,
    validate_coverage_model,
)


PROJECT_ROOT = SUITE_ROOT


def _static_bin_kind(bin_def) -> str:
    return str(bin_def.kind).lower().split(".")[-1]


@pytest.mark.selftest
def test_formal_coverage_contract_keeps_normal_bins_and_no_cross_exclusions():
    validate_coverage_model()

    definitions = {definition.name: definition for definition in FORMAL_COVERAGE_GROUPS}
    for definition in FORMAL_COVERAGE_GROUPS:
        for point in definition.points:
            assert float(point.goal) == 100.0
            assert int(point.weight) > 0
            for bin_name, bin_def in point.bins.items():
                assert _static_bin_kind(bin_def) == "normal", (
                    f"{definition.name}.{point.name}.{bin_name} must remain normal"
                )
        for cross in definition.crosses:
            assert tuple(cross.ignore) == ()
            assert tuple(cross.illegal) == ()

    route = definitions["G-ERR-EVENT.route"]
    route_points = {point.name: point for point in route.points}
    assert "slot_5" in route_points["routed_slot"].bins
    assert _static_bin_kind(route_points["routed_slot"].bins["slot_5"]) == "normal"
    assert tuple(
        tuple(combo) for combo in route.crosses[0].include
    ) == ERR_ROUTE_CROSS_INCLUDE
    assert all(combo[2] != "slot_5" for combo in route.crosses[0].include)

    reserved = definitions["G-ACCESS-BOUNDARY.reserved"]
    reserved_points = {point.name: point for point in reserved.points}
    assert "error_response" in reserved_points["response_class"].bins
    assert (
        _static_bin_kind(reserved_points["response_class"].bins["error_response"])
        == "normal"
    )


@pytest.mark.selftest
def test_coverage_traceability_and_real_sampling(reri_error_adapter_native_dut):
    design = (PROJECT_ROOT / "docs/spec/design/reri_error_adapter.md").read_text()
    verification = (
        PROJECT_ROOT / "docs/spec/verification/reri_error_adapter.md"
    ).read_text()

    checkpoint_ids = {
        f"C-{suffix}"
        for suffix in (
            "TL-CHANNEL",
            "TL-DECODE",
            "TL-WRITE",
            "ERR-ENABLE",
            "ERR-ROUTE",
            "ERR-PRIORITY",
            "ERR-COUNT",
            "CSR-MAP",
            "CSR-FIELDS",
            "CSR-INJECT",
            "IRQ-OUTPUT",
            "RESET-STATE",
            "RESET-CANCEL",
            "ADDR-ALIAS",
            "RESERVED-ACCESS",
        )
    }
    assert set(COVERAGE_TRACEABILITY) == {
        definition.name for definition in FORMAL_COVERAGE_GROUPS
    }
    traced_checkpoints = {
        entry["checkpoint"] for entry in COVERAGE_TRACEABILITY.values()
    }
    assert checkpoint_ids == traced_checkpoints
    for checkpoint in checkpoint_ids:
        assert checkpoint in design
    for scenario in DEFERRED_COVERAGE_GAPS:
        assert scenario.split(".", 1)[0] in verification

    validate_coverage_model()
    groups = instantiate_formal_groups()

    # Exercise the real Toffee sampling path with a real DUT observation.  The
    # selftest marker deliberately does not claim functional verification.
    reri_error_adapter_native_dut.auto_in_a_valid.value = 1
    reri_error_adapter_native_dut.auto_in_d_ready.value = 1
    reri_error_adapter_native_dut.auto_in_a_bits_opcode.value = 4
    reri_error_adapter_native_dut.auto_in_a_bits_size.value = 2
    reri_error_adapter_native_dut.auto_in_a_bits_source.value = 3
    reri_error_adapter_native_dut.auto_in_a_bits_address.value = 0
    reri_error_adapter_native_dut.auto_in_a_bits_mask.value = 0xFF
    reri_error_adapter_native_dut.auto_in_a_bits_data.value = 0
    reri_error_adapter_native_dut.Step(1)

    observed = {
        "a_valid": int(reri_error_adapter_native_dut.auto_in_a_valid.value),
        "d_ready": int(reri_error_adapter_native_dut.auto_in_d_ready.value),
        "d_valid": int(reri_error_adapter_native_dut.auto_in_d_valid.value),
        "response_opcode": int(reri_error_adapter_native_dut.auto_in_d_bits_opcode.value),
        "size": int(reri_error_adapter_native_dut.auto_in_d_bits_size.value),
        "source": int(reri_error_adapter_native_dut.auto_in_d_bits_source.value),
    }
    # This is a sampling-path self-check, not functional verification credit.
    assert int(reri_error_adapter_native_dut.auto_in_a_ready.value) == observed["d_ready"]
    assert observed["d_valid"] == observed["a_valid"]
    assert observed["response_opcode"] == 1
    assert observed["size"] == 2
    assert observed["source"] == 3

    sample_tl_channel(
        groups["G-TL-INTERFACE.channel"],
        a_valid=observed["a_valid"],
        d_ready=observed["d_ready"],
        request_kind=0,
        d_valid=observed["d_valid"],
        response_opcode=observed["response_opcode"],
        size=observed["size"],
        source=observed["source"],
        response_count=1,
    )

    auxiliary = instantiate_selftest_group()
    auxiliary.sample({"real_snapshot_sampled": 1})
    assert auxiliary.report() is not None
