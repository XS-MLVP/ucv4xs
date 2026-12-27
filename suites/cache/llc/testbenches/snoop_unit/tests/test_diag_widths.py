"""Port-width contract self-checks for the staged SnoopUnit binding."""

import pytest
from toffee import Bundle, Field

from suites.cache.llc.testbenches.snoop_unit.env import (
    INPUT_WIDTHS,
    OUTPUT_WIDTHS,
    bind_snoop_unit,
    readable_width,
    validate_port_contract,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_port_contract_matches_spec_and_sample_widths(snoop_unit_native_dut):
    """Every input/output pin keeps its spec width through the binding path."""
    validate_port_contract(snoop_unit_native_dut, INPUT_WIDTHS, is_input=True)
    validate_port_contract(snoop_unit_native_dut, OUTPUT_WIDTHS, is_input=False)

    for name, width in INPUT_WIDTHS.items():
        assert readable_width(snoop_unit_native_dut[name]) == width
    for name, width in OUTPUT_WIDTHS.items():
        assert readable_width(snoop_unit_native_dut[name]) == width

    bundles = bind_snoop_unit(snoop_unit_native_dut)
    input_snapshot = bundles.inputs.sample()
    output_snapshot = bundles.outputs.sample()
    for name, width in INPUT_WIDTHS.items():
        assert input_snapshot[name].width == width
    for name, width in OUTPUT_WIDTHS.items():
        assert output_snapshot[name].width == width


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    "pin,spec_width,bad_width",
    [
        ("io_in_valid", 1, 2),
        ("io_in_bits_set", 13, 12),
        ("io_out_valid", 1, 2),
        ("io_out_bits_tag", 27, 26),
        ("io_out_bits_fwdNID", 11, 10),
    ],
)
def test_binding_rejects_single_width_deviation(
    snoop_unit_native_dut, pin, spec_width, bad_width
):
    """A spec-width positive binds; one-bit narrowing is rejected there."""
    Bundle.bind(snoop_unit_native_dut, {"pin": Field(pin, width=spec_width)})
    with pytest.raises(ValueError, match="width mismatch"):
        Bundle.bind(snoop_unit_native_dut, {"pin": Field(pin, width=bad_width)})
