"""Bundle port map for the real exported FusionDecoder ports.

The schema is the actual generated pin list.  ``Bundle.bind`` resolves every
named leaf and validates declared widths, so a missing or mis-sized port raises
instead of being silently zero-filled.  Direction and ownership are checked
against the live ``XData`` leaves before any driver claims them.
"""

from __future__ import annotations

from toffee import Bundle, Field


class BundleContractError(ValueError):
    """Raised when the exported port surface does not match the contract."""


DRIVABLE_SCHEMA = {
    "reset": Field("reset", 1),
    "disableFusion": Field("io_disableFusion", 1),
    "slots": {
        f"slot{i}": {
            "valid": Field(f"io_in_{i}_valid", 1),
            "bits": Field(f"io_in_{i}_bits", 32),
        }
        for i in range(8)
    },
    "ready": {f"ready{i}": Field(f"io_inReady_{i}", 1) for i in range(7)},
    "dec": {f"dec{i}": Field(f"io_dec_{i}_fuOpType", 12) for i in range(7)},
}

INPUT_SCHEMA = {
    "clock": Field("clock", 1),
    **DRIVABLE_SCHEMA,
}

OUTPUT_SCHEMA = {
    "clear": {f"clear{i}": Field(f"io_clear_{i}", 1) for i in range(1, 8)},
    "out": {
        f"out{i}": {
            "valid": Field(f"io_out_{i}_valid", 1),
            "fuType_valid": Field(f"io_out_{i}_bits_fuType_valid", 1),
            "fuOpType_valid": Field(f"io_out_{i}_bits_fuOpType_valid", 1),
            "fuOpType_bits": Field(f"io_out_{i}_bits_fuOpType_bits", 12),
            "lsrc2_valid": Field(f"io_out_{i}_bits_lsrc2_valid", 1),
            "lsrc2_bits": Field(f"io_out_{i}_bits_lsrc2_bits", 6),
            "src2Type_valid": Field(f"io_out_{i}_bits_src2Type_valid", 1),
            "selImm_valid": Field(f"io_out_{i}_bits_selImm_valid", 1),
            "selImm_bits": Field(f"io_out_{i}_bits_selImm_bits", 4),
            "imm_valid": Field(f"io_out_{i}_bits_imm_valid", 1),
            "imm_bits": Field(f"io_out_{i}_bits_imm_bits", 32),
        }
        for i in range(7)
    },
    "info": {
        f"info{i}": {
            "rs2FromRs1": Field(f"io_info_{i}_rs2FromRs1", 1),
            "rs2FromRs2": Field(f"io_info_{i}_rs2FromRs2", 1),
            "rs2FromZero": Field(f"io_info_{i}_rs2FromZero", 1),
        }
        for i in range(7)
    },
}

_EXPECTED_DRIVABLE_LEAVES = 1 + 1 + 8 * 2 + 7 + 7
_EXPECTED_INPUT_LEAVES = _EXPECTED_DRIVABLE_LEAVES + 1
_EXPECTED_OUTPUT_LEAVES = 7 + 7 * 11 + 7 * 3


def _is_input(leaf) -> bool:
    checker = getattr(leaf, "IsInIO", None)
    return bool(callable(checker) and checker())


def _is_output(leaf) -> bool:
    checker = getattr(leaf, "IsOutIO", None)
    return bool(callable(checker) and checker())


class FusionDecoderBundle:
    """Own the exported port map and prove direction and unique ownership."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.inputs = Bundle.bind(dut, INPUT_SCHEMA, path="fusiondecoder.inputs")
        self.drivable = Bundle.bind(dut, DRIVABLE_SCHEMA, path="fusiondecoder.drivable")
        self.outputs = Bundle.bind(dut, OUTPUT_SCHEMA, path="fusiondecoder.outputs")
        self._validate()

    @property
    def clock(self):
        return self.inputs.clock

    def input_leaves(self):
        return tuple(leaf for _, leaf in self.inputs.leaves())

    def drivable_leaves(self):
        return tuple(leaf for _, leaf in self.drivable.leaves())

    def output_leaves(self):
        return tuple(leaf for _, leaf in self.outputs.leaves())

    def _validate(self) -> None:
        input_leaves = self.input_leaves()
        drivable_leaves = self.drivable_leaves()
        output_leaves = self.output_leaves()

        if len(drivable_leaves) != _EXPECTED_DRIVABLE_LEAVES:
            raise BundleContractError(
                f"drivable leaf count mismatch: expected={_EXPECTED_DRIVABLE_LEAVES}, actual={len(drivable_leaves)}"
            )
        if len(input_leaves) != _EXPECTED_INPUT_LEAVES:
            raise BundleContractError(
                f"input leaf count mismatch: expected={_EXPECTED_INPUT_LEAVES}, actual={len(input_leaves)}"
            )
        if len(output_leaves) != _EXPECTED_OUTPUT_LEAVES:
            raise BundleContractError(
                f"output leaf count mismatch: expected={_EXPECTED_OUTPUT_LEAVES}, actual={len(output_leaves)}"
            )

        for name, leaf in self.inputs.leaves():
            if not _is_input(leaf):
                raise BundleContractError(f"{name} is not an input port")
        for name, leaf in self.outputs.leaves():
            if not _is_output(leaf):
                raise BundleContractError(f"{name} is not an output port")

        input_ids = {id(leaf) for leaf in input_leaves}
        output_ids = {id(leaf) for leaf in output_leaves}
        overlap = input_ids & output_ids
        if overlap:
            raise BundleContractError(
                f"input/output leaf identity overlap: {len(overlap)} leaves"
            )
        drivable_ids = {id(leaf) for leaf in drivable_leaves}
        if len(drivable_ids) != len(drivable_leaves):
            raise BundleContractError("duplicate drivable leaf identity")
        if not drivable_ids <= input_ids:
            raise BundleContractError("drivable leaves are not a subset of the input bundle")
