"""Real-port Bundle bindings and width contracts for PMPChecker.

Port names and specification widths come from
``PMPChecker/component_spec.md`` (appendix A/B) and
``docs/spec/design/PMPChecker.md``.  The functional binding maps every real
input/output pin by name without fixing widths, so a wider or clipped
implementation is still reachable through the same path.  ``bind_spec_widths``
declares the specification widths explicitly for an independent port check.
"""

from __future__ import annotations

from toffee import Bundle, Field

from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.transactions import (
    PMA_COUNT,
    PMA_ENTRY_FIELDS,
    PMP_COUNT,
    PMP_ENTRY_FIELDS,
    RESPONSE_NAMES,
)

CONTROL_FIELDS = {
    "mode": ("io_check_env_mode", 2),
    "debug": ("io_check_env_debug", 1),
    "req_addr": ("io_req_bits_addr", 48),
    "req_cmd": ("io_req_bits_cmd", 3),
}

RESPONSE_FIELDS = {
    "resp_ld": ("io_resp_ld", 1),
    "resp_st": ("io_resp_st", 1),
    "resp_instr": ("io_resp_instr", 1),
    "resp_mmio": ("io_resp_mmio", 1),
    "resp_atomic": ("io_resp_atomic", 1),
}


def input_port_names():
    """Map every logical input field to its real PMPChecker port name."""
    names = {key: port for key, (port, _width) in CONTROL_FIELDS.items()}
    for index in range(PMP_COUNT):
        for field in PMP_ENTRY_FIELDS:
            names[f"pmp_{index}_{field}"] = f"io_check_env_pmp_{index}_{field}"
    for index in range(PMA_COUNT):
        for field in PMA_ENTRY_FIELDS:
            names[f"pma_{index}_{field}"] = f"io_check_env_pma_{index}_{field}"
    return names


def output_port_names():
    """Map every logical response field to its real PMPChecker port name."""
    return {key: port for key, (port, _width) in RESPONSE_FIELDS.items()}


def input_widths():
    """Return the specification width of each logical input field."""
    widths = {key: width for key, (_port, width) in CONTROL_FIELDS.items()}
    for index in range(PMP_COUNT):
        for field, width in PMP_ENTRY_FIELDS.items():
            widths[f"pmp_{index}_{field}"] = width
    for index in range(PMA_COUNT):
        for field, width in PMA_ENTRY_FIELDS.items():
            widths[f"pma_{index}_{field}"] = width
    return widths


def output_widths():
    """Return the specification width of each logical response field."""
    return {key: width for key, (_port, width) in RESPONSE_FIELDS.items()}


def spec_input_schema():
    """Return a Bundle.bind schema declaring every specification input width."""
    schema = {
        key: Field(port, width=width)
        for key, (port, width) in CONTROL_FIELDS.items()
    }
    for index in range(PMP_COUNT):
        for field, width in PMP_ENTRY_FIELDS.items():
            schema[f"pmp_{index}_{field}"] = Field(
                f"io_check_env_pmp_{index}_{field}", width=width
            )
    for index in range(PMA_COUNT):
        for field, width in PMA_ENTRY_FIELDS.items():
            schema[f"pma_{index}_{field}"] = Field(
                f"io_check_env_pma_{index}_{field}", width=width
            )
    return schema


def spec_output_schema():
    """Return a Bundle.bind schema declaring every specification output width."""
    return {
        key: Field(port, width=width)
        for key, (port, width) in RESPONSE_FIELDS.items()
    }


def bind_ports(dut):
    """Bind the functional input and output bundles to the real DUT pins.

    Plain port-name strings are used so binding does not impose a fixed width;
    width conformance is checked independently by ``bind_spec_widths``.
    """
    input_names = input_port_names()
    output_names = output_port_names()
    missing = [
        port
        for port in list(input_names.values()) + list(output_names.values())
        if not hasattr(dut, port)
    ]
    if missing:
        raise AttributeError(f"PMPChecker DUT is missing ports: {sorted(missing)}")
    inputs = Bundle.bind(dut, input_names)
    outputs = Bundle.bind(dut, output_names)
    return inputs, outputs


def bind_spec_widths(dut):
    """Bind both sides with declared specification widths.

    Raises the Toffee binding error when any real port width differs from the
    specification.  This is the independent port-width check path; the
    functional ``bind_ports`` path never shrinks to the observed width.
    """
    inputs = Bundle.bind(dut, spec_input_schema())
    outputs = Bundle.bind(dut, spec_output_schema())
    return inputs, outputs
