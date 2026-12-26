"""Self-check that the Bundle wrapper covers all real AtomicsUnit ports."""

import pytest

from ut_project.env import (
    INPUT_PINS,
    OUTPUT_PINS,
    SPEC_WIDTHS,
    AtomicsUnitPins,
    BundleContractError,
    flatten_port_metadata,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_bundle_binding(native_dut):
    pins = AtomicsUnitPins(native_dut)
    metadata = flatten_port_metadata(native_dut.xcfg.Metadata("ports"))
    all_pins = set(INPUT_PINS.values()) | set(OUTPUT_PINS.values())
    assert set(metadata) == all_pins == set(SPEC_WIDTHS)
    assert len(pins.sampled_widths) == len(all_pins)
    # Snapshot keys and values are readable for both directions.
    in_snap = pins.input_snapshot()
    out_snap = pins.output_snapshot()
    assert set(in_snap.as_dict()) == set(INPUT_PINS)
    assert set(out_snap.as_dict()) == set(OUTPUT_PINS)
    # A conflicting schema (input bound as output) is rejected.
    import ut_project.env as envmod

    original = dict(envmod.OUTPUT_PINS)
    try:
        envmod.OUTPUT_PINS["in_ready"] = "clock"
        with pytest.raises(BundleContractError):
            envmod.validate_bundle_schema(native_dut)
    finally:
        envmod.OUTPUT_PINS.clear()
        envmod.OUTPUT_PINS.update(original)
