"""Self-checks for the DCacheEccCorrect Bundle port map and ownership table.

These tests exercise the real native exported port list; they do not claim DUT
functional correctness. Negative controls prove that missing fields, width or
direction mismatches, duplicate port mapping and ownership conflicts fail at
the bundle boundary instead of silently driving zeros.
"""

import pytest

from env.bundle import (
    DATA_BITS,
    INPUT,
    N_BANKS,
    N_WAYS,
    OUTPUT,
    OWNER_CLOCK,
    OWNER_MONITOR,
    OWNER_STIMULUS,
    PORT_SPECS,
    TAG_BITS,
    PortMappingError,
    PortOwnership,
    PortOwnershipError,
    PortSpec,
    actual_port_table,
    bind_dut_bundle,
    build_schema,
    declared_specs_map,
    schema_port_table,
    validate_dut_binding,
)
from toffee import Field


@pytest.mark.selftest
def test_bundle_covers_all_exported_ports(native_dut):
    actual = actual_port_table(native_dut)
    assert len(actual) == 111
    declared = declared_specs_map()
    assert set(actual) == set(declared)
    mapped = schema_port_table(build_schema())
    assert set(mapped) == set(actual)
    assert len(mapped) == 111
    assert sum(1 for spec in PORT_SPECS if spec.direction == INPUT) == 75
    assert sum(1 for spec in PORT_SPECS if spec.direction == OUTPUT) == 36

    bundle = bind_dut_bundle(native_dut)
    assert len(list(bundle.leaves())) == 111
    assert bundle["control"]["clock"] is native_dut.clock
    assert bundle["control"]["tag_enable"] is native_dut.io_tagEnable
    assert bundle["tag_in"]["tag"][0] is native_dut.io_tag_0
    assert bundle["tag_in"]["tag"][N_WAYS - 1] is native_dut.io_tag_3
    assert bundle["tag_in"]["mask"][1] is native_dut.io_tagErrorMask_1
    assert bundle["tag_out"]["corrected"][2] is native_dut.io_correctedTag_2
    assert bundle["data_in"]["data"][0] is native_dut.io_data_0
    assert bundle["data_in"]["data"][N_BANKS - 1] is native_dut.io_data_31
    assert bundle["data_in"]["mask"][17] is native_dut.io_dataErrorMask_17
    assert bundle["data_out"]["corrected"][31] is native_dut.io_correctedData_31
    # Every declared field must match the exported width/direction table.
    for spec in PORT_SPECS:
        assert actual[spec.name]["width"] == spec.width
        assert actual[spec.name]["direction"] == spec.direction
    assert TAG_BITS == 36 and DATA_BITS == 16
    assert len(bundle["data_in"]["data"]) == N_BANKS


@pytest.mark.selftest
def test_missing_field_is_rejected(native_dut):
    schema = build_schema()
    schema["data_in"] = dict(schema["data_in"])
    schema["data_in"]["mask"] = schema["data_in"]["mask"][:-1]
    with pytest.raises(PortMappingError, match="io_dataErrorMask_31"):
        validate_dut_binding(native_dut, schema)
    with pytest.raises(PortMappingError, match="io_dataErrorMask_31"):
        bind_dut_bundle(native_dut, schema=schema)


@pytest.mark.selftest
def test_unknown_extra_field_is_rejected(native_dut):
    schema = build_schema()
    schema["control"] = dict(schema["control"])
    schema["control"]["ghost"] = Field("io_missing_port", 1)
    with pytest.raises(PortMappingError, match="io_missing_port"):
        bind_dut_bundle(native_dut, schema=schema)


@pytest.mark.selftest
def test_width_mismatch_is_rejected(native_dut):
    schema = build_schema()
    schema["control"] = dict(schema["control"])
    schema["control"]["reset"] = Field("reset", 2)
    with pytest.raises(PortMappingError, match="declared width 2 != port table 1 for reset"):
        validate_dut_binding(native_dut, schema)


@pytest.mark.selftest
def test_direction_mismatch_is_rejected(native_dut):
    bad_specs = [
        PortSpec(spec.name, INPUT, spec.width, OWNER_STIMULUS)
        if spec.name == "io_correctedTag_0"
        else spec
        for spec in PORT_SPECS
    ]
    with pytest.raises(PortMappingError, match="direction mismatch for io_correctedTag_0"):
        validate_dut_binding(native_dut, specs=bad_specs)


@pytest.mark.selftest
def test_duplicate_field_and_spec_are_rejected(native_dut):
    schema = build_schema()
    schema["control"] = dict(schema["control"])
    schema["control"]["tag_alias"] = Field("io_tag_0", TAG_BITS)
    with pytest.raises(PortMappingError, match="duplicate Bundle field for port io_tag_0"):
        validate_dut_binding(native_dut, schema)
    with pytest.raises(PortMappingError, match="duplicate declared port field"):
        declared_specs_map(list(PORT_SPECS) + [PORT_SPECS[0]])


@pytest.mark.selftest
def test_ownership_defaults_cover_every_port():
    ownership = PortOwnership()
    ownership.claim_defaults()
    ownership.validate_complete()


@pytest.mark.selftest
def test_ownership_conflicts_and_missing_claims_are_rejected():
    ownership = PortOwnership()
    ownership.claim_drive(OWNER_STIMULUS, ["reset"])
    with pytest.raises(PortOwnershipError, match="duplicate driver claim for reset"):
        ownership.claim_drive(OWNER_STIMULUS, ["reset"])
    with pytest.raises(PortOwnershipError, match="belongs to owner clock"):
        ownership.claim_drive(OWNER_STIMULUS, ["clock"])
    with pytest.raises(PortOwnershipError, match="cannot drive read-only output port"):
        ownership.claim_drive(OWNER_STIMULUS, ["io_correctedTag_0"])
    with pytest.raises(PortOwnershipError, match="cannot claim unknown port"):
        ownership.claim_drive(OWNER_STIMULUS, ["io_not_a_port"])
    with pytest.raises(PortOwnershipError, match="unclaimed input ports"):
        ownership.validate_complete()

    observed = PortOwnership()
    observed.claim_observe(OWNER_MONITOR, ["io_correctedTag_0"])
    with pytest.raises(PortOwnershipError, match="duplicate observer claim"):
        observed.claim_observe(OWNER_MONITOR, ["io_correctedTag_0"])
    with pytest.raises(PortOwnershipError, match="belongs to owner monitor"):
        observed.claim_observe(OWNER_STIMULUS, ["io_correctedData_0"])
