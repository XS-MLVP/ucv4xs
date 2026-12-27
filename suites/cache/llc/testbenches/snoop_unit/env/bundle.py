"""Real SnoopUnit pin contract and input/output bundles.

The widths below are the specification widths from
``docs/spec/design/snoop_unit.md``.  Binding uses ``Field(..., width=...)`` so
that a missing pin, wrong direction, wrong ownership, or a width mismatch is a
hard error rather than a silently zero-extended transaction.
"""

from dataclasses import dataclass
from typing import Mapping

from toffee import Bundle, Field


class PortContractError(RuntimeError):
    """Raised when a DUT pin does not satisfy the declared port contract."""


class PortWidthError(PortContractError):
    """Raised when a DUT pin width differs from the specification width."""


INPUT_WIDTHS: dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_in_valid": 1,
    "io_in_bits_set": 13,
    "io_in_bits_bank": 2,
    "io_in_bits_tag": 27,
    "io_in_bits_replSnp": 1,
    "io_in_bits_snpVec_0": 1,
    "io_in_bits_txnID": 12,
    "io_in_bits_chiOpcode": 7,
    "io_in_bits_retToSrc": 1,
    "io_out_ready": 1,
    **{
        f"io_respInfo_{index}_{field}": width
        for index in range(16)
        for field, width in (
            ("valid", 1),
            ("bits_set", 13),
            ("bits_tag", 27),
            ("bits_opcode", 7),
            ("bits_reqID", 12),
            ("bits_w_compack", 1),
        )
    },
    "io_ack_valid": 1,
    "io_ack_bits_txnID": 12,
    "io_ack_bits_opcode": 7,
}

OUTPUT_WIDTHS: dict[str, int] = {
    "io_out_valid": 1,
    "io_out_bits_set": 13,
    "io_out_bits_bank": 2,
    "io_out_bits_tag": 27,
    "io_out_bits_snpVec_0": 1,
    "io_out_bits_txnID": 12,
    "io_out_bits_fwdNID": 11,
    "io_out_bits_fwdTxnID": 12,
    "io_out_bits_chiOpcode": 7,
    "io_out_bits_retToSrc": 1,
    "io_out_bits_doNotGoToSD": 1,
}

CONTROL_PINS = ("reset",)
REQUEST_PINS = (
    "io_in_valid",
    "io_in_bits_set",
    "io_in_bits_bank",
    "io_in_bits_tag",
    "io_in_bits_replSnp",
    "io_in_bits_snpVec_0",
    "io_in_bits_txnID",
    "io_in_bits_chiOpcode",
    "io_in_bits_retToSrc",
)
RESP_INFO_PINS = tuple(
    f"io_respInfo_{index}_{field}"
    for index in range(16)
    for field in ("valid", "bits_set", "bits_tag", "bits_opcode", "bits_reqID", "bits_w_compack")
)
ACK_PINS = ("io_ack_valid", "io_ack_bits_txnID", "io_ack_bits_opcode")
OUT_READY_PINS = ("io_out_ready",)


@dataclass(frozen=True)
class SnoopUnitBundles:
    """Bound views of the real SnoopUnit ports for one native DUT instance."""

    inputs: Bundle
    outputs: Bundle
    output_root: object

    def input_pin(self, name: str):
        """Return the live input XData for an explicitly named pin."""
        return self.inputs[name]

    def output_pin(self, name: str):
        """Return the live output XData for an explicitly named pin."""
        return self.outputs[name]

    def drive(self, values: Mapping[str, int]) -> None:
        """Drive named input pins, rejecting clock ownership and unknown names.

        The bound input bundle also contains ``clock`` for contract verification,
        but clock is exclusively owned by the Execution backend.  Writing each
        non-clock leaf directly avoids touching the clock field while still
        requiring every driven value to name a validated input pin.
        """
        if "clock" in values:
            raise PortContractError("clock is owned by the Execution backend")
        unknown = sorted(set(values) - set(INPUT_WIDTHS))
        if unknown:
            raise PortContractError(f"unknown SnoopUnit input pins: {unknown}")
        for name, value in values.items():
            self.input_pin(name).value = value

    def sample_outputs(self):
        """Return an immutable snapshot of every output pin."""
        return self.outputs.sample()


def _resolve_pin(dut, name: str):
    try:
        return dut[name]
    except Exception as error:
        raise PortContractError(f"missing DUT pin {name!r}") from error


def _check_direction(name: str, pin, *, is_input: bool) -> None:
    if not hasattr(pin, "IsInIO") or not hasattr(pin, "IsOutIO") or not hasattr(pin, "IsBiIO"):
        raise PortContractError(f"pin {name!r} has no direction metadata")
    if is_input:
        if not pin.IsInIO() or pin.IsOutIO() or pin.IsBiIO():
            raise PortContractError(f"pin {name!r} must be a dedicated input")
    else:
        if not pin.IsOutIO() or pin.IsInIO() or pin.IsBiIO():
            raise PortContractError(f"pin {name!r} must be a dedicated output")


def readable_width(pin) -> int:
    """Return the bound LogicValue width for one DUT pin.

    Picker's generated ``XData`` encodes scalar (1-bit) pins with ``W() == 0``;
    Toffee's ``Field``/``Bundle`` binding treats those pins as 1 bit wide and
    still reports any non-scalar width directly.  Applying the same
    normalization keeps this contract check consistent with the binding path,
    so a trimmed multi-bit output is still rejected as a width mismatch.
    """
    width = pin.W()
    return 1 if width == 0 else width


def validate_port_contract(dut, widths: Mapping[str, int], *, is_input: bool) -> None:
    """Check existence, dedicated direction/ownership, and width of every pin."""
    for name, expected_width in widths.items():
        pin = _resolve_pin(dut, name)
        _check_direction(name, pin, is_input=is_input)
        actual_width = readable_width(pin)
        if actual_width != expected_width:
            direction = "input" if is_input else "output"
            raise PortWidthError(
                f"{direction} pin {name!r}: spec width {expected_width}, "
                f"actual readable width {actual_width}"
            )


def bind_snoop_unit(dut) -> SnoopUnitBundles:
    """Validate the full SnoopUnit pin contract and bind input/output bundles."""
    validate_port_contract(dut, INPUT_WIDTHS, is_input=True)
    validate_port_contract(dut, OUTPUT_WIDTHS, is_input=False)

    input_schema = {name: Field(name, width=width) for name, width in INPUT_WIDTHS.items()}
    output_schema = {name: Field(name, width=width) for name, width in OUTPUT_WIDTHS.items()}
    inputs = Bundle.bind(dut, input_schema, path="snoop_unit.inputs")
    outputs = Bundle.bind(dut, output_schema, path="snoop_unit.outputs")
    return SnoopUnitBundles(inputs=inputs, outputs=outputs, output_root=dut)


__all__ = [
    "ACK_PINS",
    "CONTROL_PINS",
    "INPUT_WIDTHS",
    "OUTPUT_WIDTHS",
    "OUT_READY_PINS",
    "REQUEST_PINS",
    "RESP_INFO_PINS",
    "PortContractError",
    "PortWidthError",
    "SnoopUnitBundles",
    "bind_snoop_unit",
    "readable_width",
    "validate_port_contract",
]
