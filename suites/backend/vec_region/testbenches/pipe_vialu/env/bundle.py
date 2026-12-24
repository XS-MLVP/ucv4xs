"""Bundle for the real IssuePipeVialu top-level port surface.

The mapping below is derived from the *exported* top module
(``dut/IssuePipeVialu/IssuePipeVialu_top.v`` and the generated native class
``dut/IssuePipeVialu/__init__.py``): 125 inputs, 90 outputs, 215 total.  It is
kept here as the single declared contract so the environment can refuse to run
against a different RTL shape instead of silently filling missing fields with
zeros.

Ownership is exclusive:

* ``clock``        -> clock backend
* every ``in_*``   -> the one driver (scripts never touch physical pins)
* every ``out_*``  -> the single sampling monitor

A missing port, an unexpected extra port, a width mismatch, a direction
mismatch or a duplicate claim raises :class:`BundleContractError`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping, Tuple

from toffee import Bundle, Field


class BundleContractError(RuntimeError):
    """Raised when the DUT port surface does not match the declared contract."""


# ---------------------------------------------------------------------------
# Input ports (125).  Width is the exact declared bit count.
# ---------------------------------------------------------------------------

_CONTROL_INPUTS: Tuple[Tuple[str, int], ...] = (
    ("clock", 1),
    ("reset", 1),
)

_FLUSH_INPUTS: Tuple[Tuple[str, int], ...] = (
    ("in_flush_valid", 1),
    ("in_flush_bits_ftqIdx_flag", 1),
    ("in_flush_bits_ftqIdx_value", 6),
    ("in_flush_bits_canTrain", 1),
    ("in_flush_bits_pc", 51),
    ("in_flush_bits_taken", 1),
    ("in_flush_bits_ftqOffset", 5),
    ("in_flush_bits_isRVC", 1),
    ("in_flush_bits_attribute_branchType", 2),
    ("in_flush_bits_attribute_rasAction", 2),
    ("in_flush_bits_target", 51),
    ("in_flush_bits_level", 1),
    ("in_flush_bits_backendIGPF", 1),
    ("in_flush_bits_backendIPF", 1),
    ("in_flush_bits_backendIAF", 1),
    ("in_flush_bits_robIdx_flag", 1),
    ("in_flush_bits_robIdx_value", 8),
    ("in_flush_bits_robIdx_isFormer", 1),
    ("in_flush_bits_interrupt", 1),
    ("in_flush_bits_isMisPred", 1),
    ("in_flush_bits_isFromLoad", 1),
    ("in_flush_bits_fullTarget", 64),
    ("in_flush_bits_satpFlush", 1),
    ("in_flush_bits_stFtqIdx_flag", 1),
    ("in_flush_bits_stFtqIdx_value", 6),
    ("in_flush_bits_stFtqOffset", 5),
    ("in_flush_bits_stIsRVC", 1),
    ("in_flush_bits_debugIsCtrl", 1),
    ("in_flush_bits_debugIsMemVio", 1),
)

# 48 in_is0Next_* fields + the three is0 failure inputs = 51.
_ISSUE_INPUTS: Tuple[Tuple[str, int], ...] = (
    ("in_is0Next_valid", 1),
    ("in_is0Next_bits_fuType", 32),
    ("in_is0Next_bits_opcode", 12),
    ("in_is0Next_bits_robIdx_flag", 1),
    ("in_is0Next_bits_robIdx_value", 8),
    ("in_is0Next_bits_robIdx_isFormer", 1),
    ("in_is0Next_bits_chanelIdx", 3),
    ("in_is0Next_bits_uopIdx", 3),
    ("in_is0Next_bits_gpRen_0", 1),
    ("in_is0Next_bits_gpRen_1", 1),
    ("in_is0Next_bits_gpRen_2", 1),
    ("in_is0Next_bits_fpRen_0", 1),
    ("in_is0Next_bits_fpRen_1", 1),
    ("in_is0Next_bits_fpRen_2", 1),
    ("in_is0Next_bits_vpRen_0", 1),
    ("in_is0Next_bits_vpRen_1", 1),
    ("in_is0Next_bits_vpRen_2", 1),
    ("in_is0Next_bits_psrc_0", 8),
    ("in_is0Next_bits_psrc_1", 8),
    ("in_is0Next_bits_psrc_2", 8),
    ("in_is0Next_bits_psrcV0_valid", 1),
    ("in_is0Next_bits_psrcV0_bits", 5),
    ("in_is0Next_bits_psrcVl_valid", 1),
    ("in_is0Next_bits_psrcVl_bits", 5),
    ("in_is0Next_bits_imm", 5),
    ("in_is0Next_bits_immType", 4),
    ("in_is0Next_bits_bypassDelay_0", 2),
    ("in_is0Next_bits_bypassDelay_1", 2),
    ("in_is0Next_bits_bypassDelay_2", 2),
    ("in_is0Next_bits_bypassSource_0_idx", 4),
    ("in_is0Next_bits_bypassSource_1_idx", 4),
    ("in_is0Next_bits_bypassSource_2_idx", 4),
    ("in_is0Next_bits_gpWen", 1),
    ("in_is0Next_bits_fpWen", 1),
    ("in_is0Next_bits_vpWen", 1),
    ("in_is0Next_bits_pdest", 8),
    ("in_is0Next_bits_v0Wen", 1),
    ("in_is0Next_bits_vlWen", 1),
    ("in_is0Next_bits_pdestV0", 5),
    ("in_is0Next_bits_vxsatWen", 1),
    ("in_is0Next_bits_latency", 3),
    ("in_is0Next_bits_vm", 1),
    ("in_is0Next_bits_src12Rev", 1),
    ("in_is0Next_bits_vtype_illegal", 1),
    ("in_is0Next_bits_vtype_vma", 1),
    ("in_is0Next_bits_vtype_vta", 1),
    ("in_is0Next_bits_vtype_vsew", 3),
    ("in_is0Next_bits_vtype_vlmul", 3),
    ("in_is0RdFail", 1),
    ("in_is0WtFail", 1),
    ("in_is0LdCancel", 1),
)

_VPDATA_INPUTS: Tuple[Tuple[str, int], ...] = (
    ("in_is2VpRdDataNext_0_data", 128),
    ("in_is2VpRdDataNext_1_data", 128),
    ("in_is2VpRdDataNext_2_data", 128),
    ("in_is2VlRdDataNext_0_data", 8),
)

_VPWB_INPUTS: Tuple[Tuple[str, int], ...] = tuple(
    (f"in_vpWb{group}_{index}", 128)
    for group in ("M1", "0", "1")
    for index in range(7)
)

_GPWB_INPUTS: Tuple[Tuple[str, int], ...] = tuple(
    (f"in_gpWb0_{index}", 64) for index in range(9)
)

_FPWB_INPUTS: Tuple[Tuple[str, int], ...] = tuple(
    (f"in_fpWb0_{index}", 64) for index in range(7)
)

_VXRM_INPUTS: Tuple[Tuple[str, int], ...] = (("in_vxrm", 2),)


# ---------------------------------------------------------------------------
# Output ports (90).
# ---------------------------------------------------------------------------

_RESP_OUTPUTS: Tuple[Tuple[str, int], ...] = (
    ("out_is0Resp_fail", 1),
    ("out_is0Resp_success", 1),
    ("out_is1Resp_fail", 1),
    ("out_is1Resp_success", 1),
)

_VPREAD_OUTPUTS: Tuple[Tuple[str, int], ...] = tuple(
    item
    for source in range(3)
    for item in (
        (f"out_is1VpRdAddrNext_{source}_ren", 1),
        (f"out_is1VpRdAddrNext_{source}_addr", 7),
        (f"out_is1VpRdAddrNext_{source}_robIdx_flag", 1),
        (f"out_is1VpRdAddrNext_{source}_robIdx_value", 8),
        (f"out_is1VpRdAddrNext_{source}_robIdx_isFormer", 1),
        (f"out_is1VpRdAddrNext_{source}_chanelIdx", 3),
    )
)

_V0READ_OUTPUTS: Tuple[Tuple[str, int], ...] = (
    ("out_is1V0RdAddrNext_0_ren", 1),
    ("out_is1V0RdAddrNext_0_addr", 5),
    ("out_is1V0RdAddrNext_0_robIdx_flag", 1),
    ("out_is1V0RdAddrNext_0_robIdx_value", 8),
    ("out_is1V0RdAddrNext_0_robIdx_isFormer", 1),
    ("out_is1V0RdAddrNext_0_chanelIdx", 3),
)

_VLREAD_OUTPUTS: Tuple[Tuple[str, int], ...] = (
    ("out_is1VlRdAddrNext_0_ren", 1),
    ("out_is1VlRdAddrNext_0_addr", 5),
    ("out_is1VlRdAddrNext_0_robIdx_flag", 1),
    ("out_is1VlRdAddrNext_0_robIdx_value", 8),
    ("out_is1VlRdAddrNext_0_robIdx_isFormer", 1),
    ("out_is1VlRdAddrNext_0_chanelIdx", 3),
)

_WAKEUP_OUTPUTS: Tuple[Tuple[str, int], ...] = (
    ("out_vpWbM3Wakeup_wen", 1),
    ("out_vpWbM3Wakeup_pdest", 7),
    ("out_vpWbM3Wakeup_delay", 2),
)

_EX0_OUTPUTS: Tuple[Tuple[str, int], ...] = (
    ("out_ex0_valid", 1),
    ("out_ex0_bits_ctrl_robIdx_flag", 1),
    ("out_ex0_bits_ctrl_robIdx_value", 8),
    ("out_ex0_bits_ctrl_robIdx_isFormer", 1),
    ("out_ex0_bits_ctrl_uopIdx", 3),
    ("out_ex0_bits_ctrl_fuType", 32),
    ("out_ex0_bits_ctrl_opcode", 12),
    ("out_ex0_bits_ctrl_latency", 3),
    ("out_ex0_bits_ctrl_vpWen", 1),
    ("out_ex0_bits_ctrl_pdest", 8),
    ("out_ex0_bits_ctrl_v0Wen", 1),
    ("out_ex0_bits_ctrl_pdestV0", 5),
    ("out_ex0_bits_ctrl_vxsatWen", 1),
    ("out_ex0_bits_ctrl_vm", 1),
    ("out_ex0_bits_ctrl_src12Rev", 1),
    ("out_ex0_bits_ctrl_vtype_illegal", 1),
    ("out_ex0_bits_ctrl_vtype_vma", 1),
    ("out_ex0_bits_ctrl_vtype_vta", 1),
    ("out_ex0_bits_ctrl_vtype_vsew", 3),
    ("out_ex0_bits_ctrl_vtype_vlmul", 3),
    ("out_ex0_bits_data_src_0", 128),
    ("out_ex0_bits_data_src_1", 128),
    ("out_ex0_bits_data_src_2", 128),
    ("out_ex0_bits_data_v0", 128),
    ("out_ex0_bits_data_vl", 8),
    ("out_ex0_bits_data_imm", 5),
    ("out_ex0_bits_bypassCtrl_gpRen_0", 1),
    ("out_ex0_bits_bypassCtrl_gpRen_1", 1),
    ("out_ex0_bits_bypassCtrl_gpRen_2", 1),
    ("out_ex0_bits_bypassCtrl_fpRen_0", 1),
    ("out_ex0_bits_bypassCtrl_fpRen_1", 1),
    ("out_ex0_bits_bypassCtrl_fpRen_2", 1),
    ("out_ex0_bits_bypassCtrl_vpRen_0", 1),
    ("out_ex0_bits_bypassCtrl_vpRen_1", 1),
    ("out_ex0_bits_bypassCtrl_vpRen_2", 1),
    ("out_ex0_bits_bypassCtrl_bypassSource_0_idx", 4),
    ("out_ex0_bits_bypassCtrl_bypassSource_1_idx", 4),
    ("out_ex0_bits_bypassCtrl_bypassSource_2_idx", 4),
    ("out_ex0_bits_bypassCtrl_bypassDelay_0", 2),
    ("out_ex0_bits_bypassCtrl_bypassDelay_1", 2),
    ("out_ex0_bits_bypassCtrl_bypassDelay_2", 2),
)

_VPWB_OUTPUTS: Tuple[Tuple[str, int], ...] = (
    ("out_vpWbNext_wen", 1),
    ("out_vpWbNext_pdest", 7),
    ("out_vpWbNext_data", 128),
)

_V0WB_OUTPUTS: Tuple[Tuple[str, int], ...] = (
    ("out_v0WbNext_wen", 1),
    ("out_v0WbNext_pdest", 5),
    ("out_v0WbNext_data", 128),
)

_ROBWB_OUTPUTS: Tuple[Tuple[str, int], ...] = (
    ("out_robWbNext_valid", 1),
    ("out_robWbNext_bits_robIdx_flag", 1),
    ("out_robWbNext_bits_robIdx_value", 8),
    ("out_robWbNext_bits_robIdx_isFormer", 1),
    ("out_robWbNext_bits_vxsat", 1),
    ("out_robWbNext_bits_exceptionVec_2", 1),
)

_INPUT_GROUPS: Mapping[str, Tuple[Tuple[str, int], ...]] = {
    "control": _CONTROL_INPUTS,
    "flush": _FLUSH_INPUTS,
    "issue.is0": _ISSUE_INPUTS,
    "vpdata": _VPDATA_INPUTS[:3],
    "vldata": _VPDATA_INPUTS[3:],
    "vpwb.in": _VPWB_INPUTS,
    "gpwb.in": _GPWB_INPUTS,
    "fpwb.in": _FPWB_INPUTS,
    "vxrm": _VXRM_INPUTS,
}

_OUTPUT_GROUPS: Mapping[str, Tuple[Tuple[str, int], ...]] = {
    "resp.is0": _RESP_OUTPUTS[:2],
    "resp.is1": _RESP_OUTPUTS[2:],
    "vpread": _VPREAD_OUTPUTS,
    "v0read": _V0READ_OUTPUTS,
    "vlread": _VLREAD_OUTPUTS,
    "wakeup": _WAKEUP_OUTPUTS,
    "ex0.out": _EX0_OUTPUTS,
    "vpwb.out": _VPWB_OUTPUTS,
    "v0wb.out": _V0WB_OUTPUTS,
    "robwb.out": _ROBWB_OUTPUTS,
}

INPUT_WIDTHS: Dict[str, int] = {
    name: width for group in _INPUT_GROUPS.values() for name, width in group
}
OUTPUT_WIDTHS: Dict[str, int] = {
    name: width for group in _OUTPUT_GROUPS.values() for name, width in group
}

DECLARED_INPUT_COUNT = 124
DECLARED_OUTPUT_COUNT = 90
DECLARED_TOTAL_COUNT = 214


def _flatten(groups: Mapping[str, Tuple[Tuple[str, int], ...]]) -> Dict[str, int]:
    flat: Dict[str, int] = {}
    for group_name, ports in groups.items():
        for name, width in ports:
            if name in flat:
                raise BundleContractError(
                    f"duplicate declared port {name!r} in group {group_name!r}"
                )
            flat[name] = width
    return flat


# Fail fast at import time if the declared table itself is inconsistent.
_FLAT_INPUTS = _flatten(_INPUT_GROUPS)
_FLAT_OUTPUTS = _flatten(_OUTPUT_GROUPS)
if len(_FLAT_INPUTS) != DECLARED_INPUT_COUNT:
    raise BundleContractError(
        f"declared input count {len(_FLAT_INPUTS)} != {DECLARED_INPUT_COUNT}"
    )
if len(_FLAT_OUTPUTS) != DECLARED_OUTPUT_COUNT:
    raise BundleContractError(
        f"declared output count {len(_FLAT_OUTPUTS)} != {DECLARED_OUTPUT_COUNT}"
    )
_overlap = set(_FLAT_INPUTS) & set(_FLAT_OUTPUTS)
if _overlap:
    raise BundleContractError(f"port declared as both input and output: {sorted(_overlap)}")
if len(_FLAT_INPUTS) + len(_FLAT_OUTPUTS) != DECLARED_TOTAL_COUNT:
    raise BundleContractError("declared total port count is not 214")


@dataclass(frozen=True)
class Bundles:
    """The three live views plus the exclusive ownership claims."""

    all_pins: Bundle
    inputs: Bundle
    outputs: Bundle
    claims: Mapping[str, str]
    clock: object


def _is_leaf_pin(value: object) -> bool:
    """True for a scalar XData pin, false for aggregate struct views."""

    if all(callable(getattr(value, name, None)) for name in ("Names", "Field", "IsPacked")):
        return False
    return callable(getattr(value, "W", None)) and hasattr(value, "value")


def _actual_pin_names(dut: object) -> Tuple[set, set]:
    attributes = {
        name: value for name, value in vars(dut).items() if _is_leaf_pin(value)
    }
    actual_inputs = {
        name
        for name in attributes
        if name in ("clock", "reset") or name.startswith("in_")
    }
    actual_outputs = {name for name in attributes if name.startswith("out_")}
    return actual_inputs, actual_outputs


def _signal_width(signal: object) -> int:
    getter = getattr(signal, "W", None)
    if not callable(getter):
        raise BundleContractError(f"signal {signal!r} has no callable W()")
    width = int(getter())
    return 1 if width == 0 else width


def validate_port_map(dut: object) -> None:
    """Refuse a DUT whose exported pins differ from the declared contract.

    Missing fields, unexpected extra fields, width mismatches and direction
    mismatches all raise instead of being silently zero-filled.
    """

    actual_inputs, actual_outputs = _actual_pin_names(dut)

    missing_inputs = set(_FLAT_INPUTS) - actual_inputs
    extra_inputs = actual_inputs - set(_FLAT_INPUTS)
    missing_outputs = set(_FLAT_OUTPUTS) - actual_outputs
    extra_outputs = actual_outputs - set(_FLAT_OUTPUTS)
    problems = []
    if missing_inputs:
        problems.append(f"missing input ports: {sorted(missing_inputs)}")
    if extra_inputs:
        problems.append(f"unexpected input ports: {sorted(extra_inputs)}")
    if missing_outputs:
        problems.append(f"missing output ports: {sorted(missing_outputs)}")
    if extra_outputs:
        problems.append(f"unexpected output ports: {sorted(extra_outputs)}")
    if problems:
        raise BundleContractError("; ".join(problems))

    for name, width in _FLAT_INPUTS.items():
        signal = dut[name]
        actual_width = _signal_width(signal)
        if actual_width != width:
            raise BundleContractError(
                f"input {name!r} width mismatch: declared={width}, actual={actual_width}"
            )
        direction = getattr(signal, "IsInIO", None)
        if callable(direction) and not direction():
            raise BundleContractError(f"input {name!r} is not an input direction")

    for name, width in _FLAT_OUTPUTS.items():
        signal = dut[name]
        actual_width = _signal_width(signal)
        if actual_width != width:
            raise BundleContractError(
                f"output {name!r} width mismatch: declared={width}, actual={actual_width}"
            )
        direction = getattr(signal, "IsOutIO", None)
        if callable(direction) and not direction():
            raise BundleContractError(f"output {name!r} is not an output direction")


def claim_pairs() -> Tuple[Tuple[str, str], ...]:
    """Return every declared pin with its exclusive owner role."""

    pairs = []
    for name in _FLAT_INPUTS:
        pairs.append((name, "clock_backend" if name == "clock" else "driver"))
    for name in _FLAT_OUTPUTS:
        pairs.append((name, "monitor"))
    return tuple(pairs)


def validate_claim_pairs(pairs) -> Dict[str, str]:
    """Validate exclusive ownership; a duplicate or missing claim is an error."""

    claims: Dict[str, str] = {}
    for name, owner in pairs:
        if owner not in ("clock_backend", "driver", "monitor"):
            raise BundleContractError(f"unknown owner role {owner!r} for {name!r}")
        if name in claims:
            raise BundleContractError(
                f"claim conflict for {name!r}: {claims[name]!r} and {owner!r}"
            )
        claims[name] = owner
    expected = set(_FLAT_INPUTS) | set(_FLAT_OUTPUTS)
    missing = expected - set(claims)
    extra = set(claims) - expected
    if missing:
        raise BundleContractError(f"unclaimed declared ports: {sorted(missing)}")
    if extra:
        raise BundleContractError(f"claims for unknown ports: {sorted(extra)}")
    for name in _FLAT_INPUTS:
        want = "clock_backend" if name == "clock" else "driver"
        if claims[name] != want:
            raise BundleContractError(
                f"input {name!r} must be owned by {want!r}, got {claims[name]!r}"
            )
    for name in _FLAT_OUTPUTS:
        if claims[name] != "monitor":
            raise BundleContractError(
                f"output {name!r} must be owned by 'monitor', got {claims[name]!r}"
            )
    if len(claims) != DECLARED_TOTAL_COUNT:
        raise BundleContractError(
            f"claim count {len(claims)} != {DECLARED_TOTAL_COUNT}"
        )
    return claims


def build_claims() -> Dict[str, str]:
    """Return the exclusive owner of every declared pin."""

    return validate_claim_pairs(claim_pairs())


def build_bundles(dut: object) -> Bundles:
    """Validate the DUT and return the live all/input/output bundles."""

    validate_port_map(dut)
    claims = build_claims()

    all_pins = Bundle.bind(
        dut,
        {name: Field(name, width) for name, width in {**_FLAT_INPUTS, **_FLAT_OUTPUTS}.items()},
        path="pins",
    )
    inputs = Bundle.bind(
        dut,
        {name: Field(name, width) for name, width in _FLAT_INPUTS.items() if name != "clock"},
        path="inputs",
    )
    outputs = Bundle.bind(
        dut,
        {name: Field(name, width) for name, width in _FLAT_OUTPUTS.items()},
        path="outputs",
    )
    return Bundles(all_pins=all_pins, inputs=inputs, outputs=outputs, claims=claims, clock=dut["clock"])


__all__ = [
    "BundleContractError",
    "Bundles",
    "INPUT_WIDTHS",
    "OUTPUT_WIDTHS",
    "DECLARED_INPUT_COUNT",
    "DECLARED_OUTPUT_COUNT",
    "DECLARED_TOTAL_COUNT",
    "validate_port_map",
    "claim_pairs",
    "validate_claim_pairs",
    "build_claims",
    "build_bundles",
]
