"""Environment self-check: real exported port map, bundle widths and ownership.

These are facility checks.  They prove the Bundle mapping and ownership rules
reject bad declarations; they do not exercise any DUT function.
"""

import pytest

from toffee import Bundle, Field

import suites.backend.fp_region.testbenches.iq_falu_fmul.env as envmod


@pytest.mark.selftest
def test_port_bundles_match_export(iq_falu_fmul__dut, iq_falu_fmul__input_bundle, iq_falu_fmul__output_bundle, iq_falu_fmul__port_ownership):
    dut = iq_falu_fmul__dut
    input_bundle = iq_falu_fmul__input_bundle
    output_bundle = iq_falu_fmul__output_bundle
    port_ownership = iq_falu_fmul__port_ownership
    actual = envmod.actual_pin_map(dut)
    actual_inputs = {
        name for name, (_, is_output) in actual.items()
        if not is_output and name != envmod.BACKEND_CLOCK
    }
    actual_outputs = {
        name for name, (_, is_output) in actual.items() if is_output
    }

    assert port_ownership.input_names == frozenset(actual_inputs)
    assert port_ownership.output_names == frozenset(actual_outputs)
    assert port_ownership.input_names.isdisjoint(port_ownership.output_names)
    assert envmod.BACKEND_CLOCK not in port_ownership.input_names
    assert envmod.BACKEND_CLOCK not in port_ownership.output_names

    input_leaves = dict(input_bundle.leaves())
    output_leaves = dict(output_bundle.leaves())
    assert len(input_leaves) == len(actual_inputs)
    assert len(output_leaves) == len(actual_outputs)
    assert {id(sig) for sig in input_leaves.values()}.isdisjoint(
        {id(sig) for sig in output_leaves.values()}
    )

    idle = envmod.IDLE_INPUTS
    assert isinstance(idle, dict)
    assert input_bundle.sample() is not None


@pytest.mark.selftest
def test_duplicate_claim_rejected(iq_falu_fmul__dut):
    dut = iq_falu_fmul__dut
    schema = {
        "first": Field("in_flush_valid", 1),
        "second": Field("in_flush_valid", 1),
    }
    bundle = Bundle.bind(dut, schema, path="dup")
    with pytest.raises(envmod.PortMapError):
        envmod.validate_port_ownership(
            dut,
            bundle,
            envmod.build_output_bundle(dut),
            input_schema=schema,
            output_schema=envmod.OUTPUT_SCHEMA,
        )


@pytest.mark.selftest
def test_missing_port_rejected(iq_falu_fmul__dut):
    dut = iq_falu_fmul__dut
    schema = dict(envmod.INPUT_SCHEMA)
    schema.pop("busyTable")
    with pytest.raises(envmod.PortMapError) as info:
        envmod.validate_port_ownership(dut, None, None, input_schema=schema)
    assert "busyTable" not in str(info.value) or "unclaimed" in str(info.value)


@pytest.mark.selftest
def test_declared_width_mismatch_rejected(iq_falu_fmul__dut):
    dut = iq_falu_fmul__dut
    with pytest.raises(ValueError):
        Bundle.bind(
            dut,
            {"busy": Field("in_fromWbFuBusyTable_fpWbFuBusyTableRead_0", 11)},
            path="bad",
        )


@pytest.mark.selftest
def test_direction_mismatch_rejected(iq_falu_fmul__dut):
    dut = iq_falu_fmul__dut
    schema = dict(envmod.INPUT_SCHEMA)
    schema["flipped"] = Field("out_validNum", 5)
    with pytest.raises(envmod.PortMapError):
        envmod.validate_port_ownership(dut, None, None, input_schema=schema)
