"""Environment self-check: Bundle port bindings against the real DUT metadata."""

import pytest

from ut_project.env import (
    CONTROL_PORT_WIDTHS,
    INPUT_PORT_WIDTHS,
    OUTPUT_PORT_WIDTHS,
    UncacheEntryPorts,
    port_metadata,
)


@pytest.mark.selftest
def test_bundle_ports_bind_to_real_dut(native_dut):
    ports = UncacheEntryPorts(native_dut)
    assert set(ports.input_names()) == set(INPUT_PORT_WIDTHS)
    assert set(ports.output_names()) == set(OUTPUT_PORT_WIDTHS)
    assert set(ports.control.fields.keys()) == set(CONTROL_PORT_WIDTHS)

    meta = port_metadata(native_dut)
    declared = {
        **{name: ("input", width) for name, width in CONTROL_PORT_WIDTHS.items()},
        **{name: ("input", width) for name, width in INPUT_PORT_WIDTHS.items()},
        **{name: ("output", width) for name, width in OUTPUT_PORT_WIDTHS.items()},
    }
    assert set(declared) == set(meta), "port inventory differs from Picker metadata"
    for name, (direction, width) in declared.items():
        assert meta[name]["direction"] == direction, f"{name} direction mismatch"
        assert meta[name]["width"] == width, f"{name} width mismatch"
    # Ownership: every physical port belongs to exactly one bundle.
    groups = [set(CONTROL_PORT_WIDTHS), set(INPUT_PORT_WIDTHS), set(OUTPUT_PORT_WIDTHS)]
    for i, group in enumerate(groups):
        for other in groups[i + 1:]:
            assert not (group & other), "port driven/observed twice"
