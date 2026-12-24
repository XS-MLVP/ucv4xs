"""Bundle port mapping and unique ownership for IssuePipeVialuVidivVfmacVfdiv.

The exported interface of this build is described by the generated
``IssuePipeVialuVidivVfmacVfdiv_top.sv`` wrapper. This module:

- parses the real exported ``clock``/``reset``/``in_*``/``out_*`` ports,
- assigns every port to exactly one channel and one owner (driver, monitor,
  execution clock or environment reset),
- binds every channel through a Toffee ``Bundle`` with ``Field(..., width)`` so
  a width mismatch is rejected by the framework,
- rejects missing ports, unmapped exported ports, duplicate claims and
  direction mismatches instead of defaulting anything to zero.

The design/verification specifications remain the semantic source. Width
invariants below encode the documented truncations (for example the 8-bit
``psrc`` input versus the 7-bit exported VP read address) and are checked
against the generated package, not used to widen it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping, Tuple

from toffee import Bundle, Field
from toffee.signals import signal_width


DUT_NAME = "IssuePipeVialuVidivVfmacVfdiv"


class BundleSpecError(RuntimeError):
    """The exported interface cannot be bound without ambiguity or omission."""


@dataclass(frozen=True)
class PortSpec:
    """One real exported port with its direction, width and single owner."""

    name: str
    direction: str
    width: int
    channel: str
    owner: str


@dataclass
class BundleSet:
    """The bound input/output channel bundles plus the ownership ledger."""

    inputs: Dict[str, Bundle]
    outputs: Dict[str, Bundle]
    specs: Dict[str, PortSpec]
    claims: Dict[str, str]

    @property
    def all(self) -> Dict[str, Bundle]:
        merged = dict(self.inputs)
        merged.update(self.outputs)
        return merged

    def bundle(self, channel: str) -> Bundle:
        if channel in self.inputs:
            return self.inputs[channel]
        if channel in self.outputs:
            return self.outputs[channel]
        raise KeyError(channel)


_PORT_DECL = re.compile(
    r"^\s*logic\s*(?:\[\s*(\d+)\s*:\s*(\d+)\s*\])?\s*([A-Za-z_]\w*)\s*;\s*$"
)

# One channel per physical port. A token ending with "_" is a prefix match;
# every other token is an exact name match.
_CHANNEL_RULES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("clock_reset", ("clock", "reset")),
    ("flush", ("in_flush_",)),
    ("is0_uop", ("in_is0Next_",)),
    ("is0_status", ("in_is0RdFail", "in_is0WtFail", "in_is0LdCancel")),
    (
        "is2_rd_data",
        (
            "in_is2VpRdDataNext_",
            "in_is2VlRdDataNext_",
            "in_ex0FpRdDataNext_",
            "in_is2FpRdFailNext_0",
        ),
    ),
    ("vp_wb_m1", ("in_vpWbM1_",)),
    ("vp_wb_0", ("in_vpWb0_",)),
    ("vp_wb_1", ("in_vpWb1_",)),
    ("gp_wb_0", ("in_gpWb0_",)),
    ("fp_wb_0", ("in_fpWb0_",)),
    ("config", ("in_frm", "in_vxrm")),
    ("is0_resp", ("out_is0Resp_",)),
    ("is1_resp", ("out_is1Resp_",)),
    ("is1_fp_rd", ("out_is1FpRdAddrNext_0_",)),
    ("is1_vp_rd_0", ("out_is1VpRdAddrNext_0_",)),
    ("is1_vp_rd_1", ("out_is1VpRdAddrNext_1_",)),
    ("is1_vp_rd_2", ("out_is1VpRdAddrNext_2_",)),
    ("is1_v0_rd", ("out_is1V0RdAddrNext_0_",)),
    ("is1_vl_rd", ("out_is1VlRdAddrNext_0_",)),
    ("wakeup", ("out_vpWbM3Wakeup_",)),
    ("ex0_entry", ("out_ex0_valid",)),
    ("ex0_ctrl", ("out_ex0_bits_ctrl_",)),
    ("ex0_data", ("out_ex0_bits_data_",)),
    ("ex0_bypass", ("out_ex0_bits_bypassCtrl_",)),
    ("fu_lat", ("out_outFuLat_",)),
    ("vp_wb_next", ("out_vpWbNext_",)),
    ("v0_wb_next", ("out_v0WbNext_",)),
    ("rob_wb_next", ("out_robWbNext_",)),
)

# Ports whose presence is required by the accepted design checkpoints. They
# must be exported; a missing one is a binding error, never a zero default.
REQUIRED_FIELDS: Tuple[str, ...] = (
    "in_is0Next_valid",
    "in_flush_valid",
    "in_flush_bits_level",
    "in_flush_bits_robIdx_flag",
    "in_flush_bits_robIdx_value",
    "in_flush_bits_robIdx_isFormer",
    "in_is0RdFail",
    "in_is0WtFail",
    "in_is0LdCancel",
    "in_is2FpRdFailNext_0",
    "in_is0Next_bits_psrc_0",
    "in_is0Next_bits_psrc_1",
    "in_is0Next_bits_psrc_2",
    "in_is0Next_bits_psrcV0_valid",
    "in_is0Next_bits_psrcV0_bits",
    "in_is0Next_bits_psrcVl_valid",
    "in_is0Next_bits_psrcVl_bits",
    "in_is0Next_bits_imm",
    "in_is0Next_bits_immType",
    "in_is0Next_bits_fpRen_0",
    "in_is0Next_bits_fpRen_1",
    "in_is0Next_bits_fpRen_2",
    "in_is0Next_bits_vpRen_0",
    "in_is0Next_bits_vpRen_1",
    "in_is0Next_bits_vpRen_2",
    "in_is0Next_bits_gpRen_0",
    "in_is0Next_bits_gpRen_1",
    "in_is0Next_bits_gpRen_2",
    "in_is0Next_bits_bypassDelay_0",
    "in_is0Next_bits_bypassDelay_1",
    "in_is0Next_bits_bypassDelay_2",
    "in_is0Next_bits_bypassSource_0_idx",
    "in_is0Next_bits_bypassSource_1_idx",
    "in_is0Next_bits_bypassSource_2_idx",
    "in_is0Next_bits_latency",
    "in_is0Next_bits_vtype_vsew",
    "in_is2VpRdDataNext_0_data",
    "in_is2VpRdDataNext_1_data",
    "in_is2VpRdDataNext_2_data",
    "in_is2VlRdDataNext_0_data",
    "in_ex0FpRdDataNext_0_data",
    "in_frm",
    "in_vxrm",
    "out_is0Resp_fail",
    "out_is0Resp_success",
    "out_is1Resp_fail",
    "out_is1Resp_success",
    "out_is1FpRdAddrNext_0_ren",
    "out_is1FpRdAddrNext_0_addr",
    "out_is1VpRdAddrNext_0_ren",
    "out_is1VpRdAddrNext_0_addr",
    "out_is1VpRdAddrNext_1_ren",
    "out_is1VpRdAddrNext_1_addr",
    "out_is1VpRdAddrNext_2_ren",
    "out_is1VpRdAddrNext_2_addr",
    "out_is1V0RdAddrNext_0_ren",
    "out_is1V0RdAddrNext_0_addr",
    "out_is1VlRdAddrNext_0_ren",
    "out_is1VlRdAddrNext_0_addr",
    "out_vpWbM3Wakeup_wen",
    "out_vpWbM3Wakeup_pdest",
    "out_vpWbM3Wakeup_delay",
    "out_ex0_valid",
    "out_ex0_bits_ctrl_fuType",
    "out_ex0_bits_ctrl_opcode",
    "out_ex0_bits_ctrl_latency",
    "out_ex0_bits_ctrl_vpWen",
    "out_ex0_bits_ctrl_pdest",
    "out_ex0_bits_ctrl_v0Wen",
    "out_ex0_bits_ctrl_pdestV0",
    "out_ex0_bits_ctrl_fflagsWen",
    "out_ex0_bits_ctrl_vxsatWen",
    "out_ex0_bits_ctrl_vtype_vsew",
    "out_ex0_bits_data_src_0",
    "out_ex0_bits_data_src_1",
    "out_ex0_bits_data_src_2",
    "out_ex0_bits_data_v0",
    "out_ex0_bits_data_vl",
    "out_ex0_bits_data_imm",
    "out_outFuLat_0_valid",
    "out_outFuLat_0_bits",
    "out_outFuLat_1_valid",
    "out_outFuLat_1_bits",
    "out_vpWbNext_wen",
    "out_vpWbNext_pdest",
    "out_vpWbNext_data",
    "out_v0WbNext_wen",
    "out_v0WbNext_pdest",
    "out_v0WbNext_data",
    "out_robWbNext_valid",
    "out_robWbNext_bits_robIdx_flag",
    "out_robWbNext_bits_robIdx_value",
    "out_robWbNext_bits_robIdx_isFormer",
    "out_robWbNext_bits_fflags",
    "out_robWbNext_bits_vxsat",
    "out_robWbNext_bits_exceptionVec_2",
)

# Width invariants taken from the design specification / exported interface.
# They are asserted against the generated package and are never used to resize
# a port.
WIDTH_INVARIANTS: Dict[str, int] = {
    "in_flush_bits_pc": 51,
    "in_flush_bits_fullTarget": 64,
    "in_is0Next_bits_fuType": 32,
    "in_is0Next_bits_opcode": 12,
    "in_is0Next_bits_psrc_0": 8,
    "in_is0Next_bits_psrc_1": 8,
    "in_is0Next_bits_psrc_2": 8,
    "in_is0Next_bits_pdest": 8,
    "in_is0Next_bits_imm": 5,
    "in_is0Next_bits_immType": 4,
    "in_is0Next_bits_vtype_vsew": 3,
    "in_is2VpRdDataNext_0_data": 128,
    "in_is2VpRdDataNext_1_data": 128,
    "in_is2VpRdDataNext_2_data": 128,
    "in_is2VlRdDataNext_0_data": 8,
    "in_ex0FpRdDataNext_0_data": 64,
    "in_gpWb0_0": 64,
    "in_fpWb0_0": 64,
    "in_vpWbM1_0": 128,
    "in_vpWb0_0": 128,
    "in_vpWb1_0": 128,
    "out_is1VpRdAddrNext_0_addr": 7,
    "out_is1VpRdAddrNext_1_addr": 7,
    "out_is1VpRdAddrNext_2_addr": 7,
    "out_is1V0RdAddrNext_0_addr": 5,
    "out_is1VlRdAddrNext_0_addr": 5,
    "out_vpWbM3Wakeup_pdest": 7,
    "out_ex0_bits_ctrl_fuType": 32,
    "out_ex0_bits_ctrl_opcode": 12,
    "out_ex0_bits_data_src_0": 128,
    "out_ex0_bits_data_src_1": 128,
    "out_ex0_bits_data_src_2": 128,
    "out_ex0_bits_data_v0": 128,
    "out_ex0_bits_data_vl": 8,
    "out_ex0_bits_data_imm": 5,
    "out_outFuLat_1_bits": 5,
    "out_vpWbNext_pdest": 7,
    "out_vpWbNext_data": 128,
    "out_v0WbNext_pdest": 5,
    "out_v0WbNext_data": 128,
    "out_robWbNext_bits_fflags": 5,
}


def _top_sv_path(dut: Any) -> Path:
    name = DUT_NAME
    class_name = type(dut).__name__
    if class_name.startswith("DUT"):
        name = class_name[3:] or name
    return (
        Path(__file__).resolve().parents[1]
        / "dut"
        / name
        / f"{name}_top.sv"
    )


def _matches(name: str, token: str) -> bool:
    if token.endswith("_"):
        return name.startswith(token)
    return name == token


def _classify(name: str) -> str:
    matches = [channel for channel, tokens in _CHANNEL_RULES
               if any(_matches(name, token) for token in tokens)]
    if len(matches) != 1:
        raise BundleSpecError(
            f"exported port {name!r} is claimed by {len(matches)} channels "
            f"{matches}; exactly one owner is required"
        )
    return matches[0]


def _direction(name: str) -> str:
    if name in ("clock", "reset"):
        return "input"
    if name.startswith("in_"):
        return "input"
    if name.startswith("out_"):
        return "output"
    raise BundleSpecError(f"exported port {name!r} has no input/output direction")


def _owner(name: str, channel: str, direction: str) -> str:
    if name == "clock":
        return "execution:clock"
    if name == "reset":
        return "env:reset"
    return f"{'driver' if direction == 'input' else 'monitor'}:{channel}"


def exported_port_table(dut: Any) -> Dict[str, PortSpec]:
    """Parse the real exported port list and assign one owner per port."""
    path = _top_sv_path(dut)
    if not path.is_file():
        raise BundleSpecError(f"exported top wrapper not found: {path}")
    specs: Dict[str, PortSpec] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _PORT_DECL.match(line)
        if not match:
            continue
        high, low, name = match.groups()
        if name not in ("clock", "reset") and not name.startswith(("in_", "out_")):
            continue
        width = 1 if high is None else int(high) - int(low) + 1
        direction = _direction(name)
        channel = _classify(name)
        specs[name] = PortSpec(
            name=name,
            direction=direction,
            width=width,
            channel=channel,
            owner=_owner(name, channel, direction),
        )
    if not specs:
        raise BundleSpecError(f"no exported ports parsed from {path}")
    return specs


def _resolve_signal(dut: Any, name: str) -> Any:
    try:
        return getattr(dut, name)
    except AttributeError as error:
        raise BundleSpecError(
            f"required exported port {name!r} is missing from the DUT package"
        ) from error


def _validate_port(dut: Any, spec: PortSpec) -> Any:
    signal = _resolve_signal(dut, spec.name)
    actual = signal_width(signal)
    if actual != spec.width:
        raise BundleSpecError(
            f"{spec.name} width mismatch: exported={spec.width}, package={actual}"
        )
    if spec.name in WIDTH_INVARIANTS and spec.width != WIDTH_INVARIANTS[spec.name]:
        raise BundleSpecError(
            f"{spec.name} width {spec.width} violates the documented invariant "
            f"{WIDTH_INVARIANTS[spec.name]}"
        )
    is_input = bool(signal.IsInIO())
    is_output = bool(signal.IsOutIO())
    if spec.direction == "input" and not (is_input and not is_output):
        raise BundleSpecError(
            f"{spec.name} is declared input but the package direction is not In"
        )
    if spec.direction == "output" and not (is_output and not is_input):
        raise BundleSpecError(
            f"{spec.name} is declared output but the package direction is not Out"
        )
    return signal


def assert_unique_ownership(specs: Mapping[str, PortSpec]) -> Dict[str, str]:
    """Build the ownership ledger and reject any port claimed twice."""
    claims: Dict[str, str] = {}
    for spec in specs.values():
        previous = claims.get(spec.name)
        if previous is not None and previous != spec.owner:
            raise BundleSpecError(
                f"claim conflict on {spec.name}: {previous} vs {spec.owner}"
            )
        claims[spec.name] = spec.owner
    return claims


def build_bundles(dut: Any) -> BundleSet:
    """Bind every exported channel through Toffee Bundle with one owner."""
    specs = exported_port_table(dut)
    missing = [name for name in REQUIRED_FIELDS if name not in specs]
    if missing:
        raise BundleSpecError(
            "exported interface is missing required fields: " + ", ".join(missing)
        )
    claims = assert_unique_ownership(specs)

    channels: Dict[str, Dict[str, Any]] = {}
    for spec in specs.values():
        channels.setdefault(spec.channel, {})[spec.name] = _validate_port(dut, spec)

    inputs: Dict[str, Bundle] = {}
    outputs: Dict[str, Bundle] = {}
    for channel, fields in channels.items():
        schema = {
            name: Field(signal, specs[name].width)
            for name, signal in fields.items()
        }
        bundle = Bundle.bind(dut, schema, path=f"dut.{channel}")
        direction = specs[next(iter(fields))].direction
        if direction == "input":
            inputs[channel] = bundle
        else:
            outputs[channel] = bundle
    return BundleSet(inputs=inputs, outputs=outputs, specs=specs, claims=claims)


def bind_bundles(dut: Any) -> BundleSet:
    """Alias kept for callers that read better as ``bind_bundles``."""
    return build_bundles(dut)


def assert_bundle_mapping(dut: Any) -> Dict[str, Any]:
    """Build the bundles and return a compact auditable summary."""
    bound = build_bundles(dut)
    directions = {"input": 0, "output": 0}
    widths: Dict[str, int] = {}
    for spec in bound.specs.values():
        directions[spec.direction] += 1
        widths[spec.name] = spec.width
    return {
        "dut": DUT_NAME,
        "ports": len(bound.specs),
        "inputs": directions["input"],
        "outputs": directions["output"],
        "channels": len(bound.inputs) + len(bound.outputs),
        "input_channels": sorted(bound.inputs),
        "output_channels": sorted(bound.outputs),
        "required_fields": len(REQUIRED_FIELDS),
        "width_invariants": len(WIDTH_INVARIANTS),
        "claims": dict(bound.claims),
        "widths": widths,
    }


def bundle_spec(dut: Any) -> Dict[str, PortSpec]:
    """Expose the parsed port table without binding (diagnostics only)."""
    return exported_port_table(dut)
