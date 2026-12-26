"""Bundle wrappers binding the AtomicsUnit environment to the real DUT ports.

All 116 exported pins are bound exactly once, split into an input bundle driven
by the environment and an output bundle sampled from the DUT.  Binding checks
top-level metadata (direction), actual pin direction/ownership and the complete
port set against the current Picker build.  Pin widths are taken from the
current binding metadata; the specification widths are checked separately by
the independent port test so that an output restoration does not require
changing this environment.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping

from toffee import (
    Bundle,
    ClockCycles,
    DriveStable,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    as_xdata,
)

# ---------------------------------------------------------------------------
# Friendly field -> exported pin mapping.
# ---------------------------------------------------------------------------

INPUT_PINS: dict[str, str] = {
    "clock": "clock",
    "reset": "reset",
    "hart_id": "io_hartId",
    # sta operand channel (Decoupled input)
    "in_valid": "io_in_valid",
    "in_fuOpType": "io_in_bits_fuOpType",
    "in_src0": "io_in_bits_src_0",
    "in_robIdx_flag": "io_in_bits_robIdx_flag",
    "in_robIdx_value": "io_in_bits_robIdx_value",
    "in_robIdx_isFormer": "io_in_bits_robIdx_isFormer",
    "in_pdest": "io_in_bits_pdest",
    # std operand channels (2 valid lanes)
    "store0_valid": "io_storeDataIn_0_valid",
    "store0_fuOpType": "io_storeDataIn_0_bits_fuOpType",
    "store0_src0": "io_storeDataIn_0_bits_src_0",
    "store1_valid": "io_storeDataIn_1_valid",
    "store1_fuOpType": "io_storeDataIn_1_bits_fuOpType",
    "store1_src0": "io_storeDataIn_1_bits_src_0",
    # dcache sideband and response channel
    "dcache_req_ready": "io_dcache_req_ready",
    "dcache_resp_valid": "io_dcache_resp_valid",
    "dcache_resp_data": "io_dcache_resp_bits_data",
    "dcache_resp_miss": "io_dcache_resp_bits_miss",
    "dcache_resp_replay": "io_dcache_resp_bits_replay",
    "dcache_resp_error": "io_dcache_resp_bits_error",
    "dcache_resp_tl_denied": "io_dcache_resp_bits_tl_error_tl_denied",
    "dcache_resp_tl_corrupt": "io_dcache_resp_bits_tl_error_tl_corrupt",
    "dcache_resp_id": "io_dcache_resp_bits_id",
    "dcache_block_lr": "io_dcache_block_lr",
    # dtlb response channel
    "dtlb_resp_valid": "io_dtlb_resp_valid",
    "dtlb_resp_paddr": "io_dtlb_resp_bits_paddr_0",
    "dtlb_resp_gpaddr": "io_dtlb_resp_bits_gpaddr_0",
    "dtlb_resp_fullva": "io_dtlb_resp_bits_fullva",
    "dtlb_resp_pbmt": "io_dtlb_resp_bits_pbmt_0",
    "dtlb_resp_miss": "io_dtlb_resp_bits_miss",
    "dtlb_resp_is_vs_nonleaf": "io_dtlb_resp_bits_isForVSnonLeafPTE",
    "dtlb_resp_gpf_ld": "io_dtlb_resp_bits_excp_0_gpf_ld",
    "dtlb_resp_gpf_st": "io_dtlb_resp_bits_excp_0_gpf_st",
    "dtlb_resp_pf_ld": "io_dtlb_resp_bits_excp_0_pf_ld",
    "dtlb_resp_pf_st": "io_dtlb_resp_bits_excp_0_pf_st",
    "dtlb_resp_af_ld": "io_dtlb_resp_bits_excp_0_af_ld",
    "dtlb_resp_af_st": "io_dtlb_resp_bits_excp_0_af_st",
    # pmp / sbuffer / redirect
    "pmp_ld": "io_pmpResp_ld",
    "pmp_st": "io_pmpResp_st",
    "pmp_mmio": "io_pmpResp_mmio",
    "sbuf_empty": "io_flush_sbuffer_empty",
    "redirect_valid": "io_redirect_valid",
    # CSR trigger configuration
    "csr_cache_error_enable": "io_csrCtrl_cacheErrorEnable",
    "trigger_update_valid": "io_csrCtrl_memTrigger_tUpdate_valid",
    "trigger_update_addr": "io_csrCtrl_memTrigger_tUpdate_bits_addr",
    "trigger_update_matchType": "io_csrCtrl_memTrigger_tUpdate_bits_tdata_matchType",
    "trigger_update_select": "io_csrCtrl_memTrigger_tUpdate_bits_tdata_select",
    "trigger_update_action": "io_csrCtrl_memTrigger_tUpdate_bits_tdata_action",
    "trigger_update_chain": "io_csrCtrl_memTrigger_tUpdate_bits_tdata_chain",
    "trigger_update_store": "io_csrCtrl_memTrigger_tUpdate_bits_tdata_store",
    "trigger_update_load": "io_csrCtrl_memTrigger_tUpdate_bits_tdata_load",
    "trigger_update_tdata2": "io_csrCtrl_memTrigger_tUpdate_bits_tdata_tdata2",
    "trigger_enable_0": "io_csrCtrl_memTrigger_tEnableVec_0",
    "trigger_enable_1": "io_csrCtrl_memTrigger_tEnableVec_1",
    "trigger_enable_2": "io_csrCtrl_memTrigger_tEnableVec_2",
    "trigger_enable_3": "io_csrCtrl_memTrigger_tEnableVec_3",
    "trigger_debug_mode": "io_csrCtrl_memTrigger_debugMode",
    "trigger_can_raise_bp_exp": "io_csrCtrl_memTrigger_triggerCanRaiseBpExp",
}

OUTPUT_PINS: dict[str, str] = {
    # sta operand acceptance
    "in_ready": "io_in_ready",
    # ROB writeback (Valid, no ready)
    "toRob_valid": "io_out_toRob_valid",
    "toRob_robIdx_flag": "io_out_toRob_bits_robIdx_flag",
    "toRob_robIdx_value": "io_out_toRob_bits_robIdx_value",
    "toRob_robIdx_isFormer": "io_out_toRob_bits_robIdx_isFormer",
    "toRob_exceptionVec_23": "io_out_toRob_bits_exceptionVec_23",
    "toRob_exceptionVec_21": "io_out_toRob_bits_exceptionVec_21",
    "toRob_exceptionVec_19": "io_out_toRob_bits_exceptionVec_19",
    "toRob_exceptionVec_15": "io_out_toRob_bits_exceptionVec_15",
    "toRob_exceptionVec_13": "io_out_toRob_bits_exceptionVec_13",
    "toRob_exceptionVec_7": "io_out_toRob_bits_exceptionVec_7",
    "toRob_exceptionVec_6": "io_out_toRob_bits_exceptionVec_6",
    "toRob_exceptionVec_5": "io_out_toRob_bits_exceptionVec_5",
    "toRob_exceptionVec_4": "io_out_toRob_bits_exceptionVec_4",
    "toRob_exceptionVec_3": "io_out_toRob_bits_exceptionVec_3",
    "toRob_trigger": "io_out_toRob_bits_trigger",
    "toRob_isMMIO": "io_out_toRob_bits_debugInfo_isMMIO",
    # int register file writeback
    "toIntRf_valid": "io_out_toIntRf_valid",
    "toIntRf_pdest": "io_out_toIntRf_bits_pdest",
    "toIntRf_data": "io_out_toIntRf_bits_data",
    # fp writeback (bits only)
    "toFpRf_pdest": "io_out_toFpRf_bits_pdest",
    "toFpRf_data": "io_out_toFpRf_bits_data",
    # dcache atomic request channel (Decoupled)
    "dcache_req_valid": "io_dcache_req_valid",
    "dcache_req_cmd": "io_dcache_req_bits_cmd",
    "dcache_req_vaddr": "io_dcache_req_bits_vaddr",
    "dcache_req_addr": "io_dcache_req_bits_addr",
    "dcache_req_word_idx": "io_dcache_req_bits_word_idx",
    "dcache_req_amo_data": "io_dcache_req_bits_amo_data",
    "dcache_req_amo_mask": "io_dcache_req_bits_amo_mask",
    "dcache_req_amo_cmp": "io_dcache_req_bits_amo_cmp",
    # dtlb request channel (Valid, no ready)
    "dtlb_req_valid": "io_dtlb_req_valid",
    "dtlb_req_vaddr": "io_dtlb_req_bits_vaddr",
    "dtlb_req_fullva": "io_dtlb_req_bits_fullva",
    "dtlb_req_cmd": "io_dtlb_req_bits_cmd",
    "dtlb_req_robIdx_flag": "io_dtlb_req_bits_debug_robIdx_flag",
    "dtlb_req_robIdx_value": "io_dtlb_req_bits_debug_robIdx_value",
    "dtlb_req_robIdx_isFormer": "io_dtlb_req_bits_debug_robIdx_isFormer",
    # sbuffer flush / feedback / exception info
    "sbuf_flush_valid": "io_flush_sbuffer_valid",
    "feedback_slow_valid": "io_feedbackSlow_valid",
    "excinfo_valid": "io_exceptionInfo_valid",
    "excinfo_robIdx_flag": "io_exceptionInfo_bits_robIdx_flag",
    "excinfo_robIdx_value": "io_exceptionInfo_bits_robIdx_value",
    "excinfo_robIdx_isFormer": "io_exceptionInfo_bits_robIdx_isFormer",
    "excinfo_exceptionVec_23": "io_exceptionInfo_bits_exceptionVec_23",
    "excinfo_exceptionVec_21": "io_exceptionInfo_bits_exceptionVec_21",
    "excinfo_exceptionVec_19": "io_exceptionInfo_bits_exceptionVec_19",
    "excinfo_exceptionVec_15": "io_exceptionInfo_bits_exceptionVec_15",
    "excinfo_exceptionVec_13": "io_exceptionInfo_bits_exceptionVec_13",
    "excinfo_exceptionVec_7": "io_exceptionInfo_bits_exceptionVec_7",
    "excinfo_exceptionVec_6": "io_exceptionInfo_bits_exceptionVec_6",
    "excinfo_exceptionVec_5": "io_exceptionInfo_bits_exceptionVec_5",
    "excinfo_exceptionVec_4": "io_exceptionInfo_bits_exceptionVec_4",
    "excinfo_exceptionVec_3": "io_exceptionInfo_bits_exceptionVec_3",
    "excinfo_vaddr": "io_exceptionInfo_bits_vaddr",
    "excinfo_gpaddr": "io_exceptionInfo_bits_gpaddr",
    "excinfo_is_vs_nonleaf": "io_exceptionInfo_bits_isForVSnonLeafPTE",
}

# Specification widths (exported port table, design spec section 7.1).  These
# are checked by the independent port-width test, not imposed on binding so a
# clipped output does not break environment initialization.
SPEC_WIDTHS: dict[str, int] = {
    "clock": 1, "reset": 1, "io_hartId": 6,
    "io_in_ready": 1, "io_in_valid": 1, "io_in_bits_fuOpType": 12,
    "io_in_bits_src_0": 64, "io_in_bits_robIdx_flag": 1,
    "io_in_bits_robIdx_value": 8, "io_in_bits_robIdx_isFormer": 1,
    "io_in_bits_pdest": 8,
    "io_storeDataIn_0_valid": 1, "io_storeDataIn_0_bits_fuOpType": 12,
    "io_storeDataIn_0_bits_src_0": 64,
    "io_storeDataIn_1_valid": 1, "io_storeDataIn_1_bits_fuOpType": 12,
    "io_storeDataIn_1_bits_src_0": 64,
    "io_out_toRob_valid": 1, "io_out_toRob_bits_robIdx_flag": 1,
    "io_out_toRob_bits_robIdx_value": 8, "io_out_toRob_bits_robIdx_isFormer": 1,
    "io_out_toRob_bits_exceptionVec_23": 1,
    "io_out_toRob_bits_exceptionVec_21": 1,
    "io_out_toRob_bits_exceptionVec_19": 1,
    "io_out_toRob_bits_exceptionVec_15": 1,
    "io_out_toRob_bits_exceptionVec_13": 1,
    "io_out_toRob_bits_exceptionVec_7": 1,
    "io_out_toRob_bits_exceptionVec_6": 1,
    "io_out_toRob_bits_exceptionVec_5": 1,
    "io_out_toRob_bits_exceptionVec_4": 1,
    "io_out_toRob_bits_exceptionVec_3": 1,
    "io_out_toRob_bits_trigger": 4,
    "io_out_toRob_bits_debugInfo_isMMIO": 1,
    "io_out_toIntRf_valid": 1, "io_out_toIntRf_bits_pdest": 8,
    "io_out_toIntRf_bits_data": 64,
    "io_out_toFpRf_bits_pdest": 8, "io_out_toFpRf_bits_data": 64,
    "io_dcache_req_ready": 1, "io_dcache_req_valid": 1,
    "io_dcache_req_bits_cmd": 5, "io_dcache_req_bits_vaddr": 50,
    "io_dcache_req_bits_addr": 48, "io_dcache_req_bits_word_idx": 3,
    "io_dcache_req_bits_amo_data": 128, "io_dcache_req_bits_amo_mask": 16,
    "io_dcache_req_bits_amo_cmp": 128,
    "io_dcache_resp_valid": 1, "io_dcache_resp_bits_data": 128,
    "io_dcache_resp_bits_miss": 1, "io_dcache_resp_bits_replay": 1,
    "io_dcache_resp_bits_error": 1,
    "io_dcache_resp_bits_tl_error_tl_denied": 1,
    "io_dcache_resp_bits_tl_error_tl_corrupt": 1,
    "io_dcache_resp_bits_id": 6, "io_dcache_block_lr": 1,
    "io_dtlb_req_valid": 1, "io_dtlb_req_bits_vaddr": 50,
    "io_dtlb_req_bits_fullva": 64, "io_dtlb_req_bits_cmd": 3,
    "io_dtlb_req_bits_debug_robIdx_flag": 1,
    "io_dtlb_req_bits_debug_robIdx_value": 8,
    "io_dtlb_req_bits_debug_robIdx_isFormer": 1,
    "io_dtlb_resp_valid": 1, "io_dtlb_resp_bits_paddr_0": 48,
    "io_dtlb_resp_bits_gpaddr_0": 64, "io_dtlb_resp_bits_fullva": 64,
    "io_dtlb_resp_bits_pbmt_0": 2, "io_dtlb_resp_bits_miss": 1,
    "io_dtlb_resp_bits_isForVSnonLeafPTE": 1,
    "io_dtlb_resp_bits_excp_0_gpf_ld": 1, "io_dtlb_resp_bits_excp_0_gpf_st": 1,
    "io_dtlb_resp_bits_excp_0_pf_ld": 1, "io_dtlb_resp_bits_excp_0_pf_st": 1,
    "io_dtlb_resp_bits_excp_0_af_ld": 1, "io_dtlb_resp_bits_excp_0_af_st": 1,
    "io_pmpResp_ld": 1, "io_pmpResp_st": 1, "io_pmpResp_mmio": 1,
    "io_flush_sbuffer_valid": 1, "io_flush_sbuffer_empty": 1,
    "io_feedbackSlow_valid": 1, "io_redirect_valid": 1,
    "io_exceptionInfo_valid": 1,
    "io_exceptionInfo_bits_robIdx_flag": 1,
    "io_exceptionInfo_bits_robIdx_value": 8,
    "io_exceptionInfo_bits_robIdx_isFormer": 1,
    "io_exceptionInfo_bits_exceptionVec_23": 1,
    "io_exceptionInfo_bits_exceptionVec_21": 1,
    "io_exceptionInfo_bits_exceptionVec_19": 1,
    "io_exceptionInfo_bits_exceptionVec_15": 1,
    "io_exceptionInfo_bits_exceptionVec_13": 1,
    "io_exceptionInfo_bits_exceptionVec_7": 1,
    "io_exceptionInfo_bits_exceptionVec_6": 1,
    "io_exceptionInfo_bits_exceptionVec_5": 1,
    "io_exceptionInfo_bits_exceptionVec_4": 1,
    "io_exceptionInfo_bits_exceptionVec_3": 1,
    "io_exceptionInfo_bits_vaddr": 64, "io_exceptionInfo_bits_gpaddr": 64,
    "io_exceptionInfo_bits_isForVSnonLeafPTE": 1,
    "io_csrCtrl_cacheErrorEnable": 1,
    "io_csrCtrl_memTrigger_tUpdate_valid": 1,
    "io_csrCtrl_memTrigger_tUpdate_bits_addr": 2,
    "io_csrCtrl_memTrigger_tUpdate_bits_tdata_matchType": 2,
    "io_csrCtrl_memTrigger_tUpdate_bits_tdata_select": 1,
    "io_csrCtrl_memTrigger_tUpdate_bits_tdata_action": 4,
    "io_csrCtrl_memTrigger_tUpdate_bits_tdata_chain": 1,
    "io_csrCtrl_memTrigger_tUpdate_bits_tdata_store": 1,
    "io_csrCtrl_memTrigger_tUpdate_bits_tdata_load": 1,
    "io_csrCtrl_memTrigger_tUpdate_bits_tdata_tdata2": 64,
    "io_csrCtrl_memTrigger_tEnableVec_0": 1,
    "io_csrCtrl_memTrigger_tEnableVec_1": 1,
    "io_csrCtrl_memTrigger_tEnableVec_2": 1,
    "io_csrCtrl_memTrigger_tEnableVec_3": 1,
    "io_csrCtrl_memTrigger_debugMode": 1,
    "io_csrCtrl_memTrigger_triggerCanRaiseBpExp": 1,
}


@dataclass(frozen=True)
class PortInfo:
    """One exported pin as declared by the current Picker metadata."""

    pin: str
    direction: str
    width: int
    lo: int
    hi: int


class BundleContractError(ValueError):
    """Raised when the current pins do not match the declared bundle schema."""


def flatten_port_metadata(metadata: str | Mapping[str, Any]) -> dict[str, PortInfo]:
    """Flatten Picker's nested port tree into exported pin names.

    Leaf entries carry `High`/`Low` bit positions and `Pin` direction.  The
    flattened key joins tree levels with `_`, matching the exported Python
    pin names (for example `io_in_bits_fuOpType`).
    """

    tree = metadata if isinstance(metadata, Mapping) else __import__("json").loads(metadata)
    result: dict[str, PortInfo] = {}

    def walk(node: Mapping[str, Any], prefix: str) -> None:
        for key, value in node.items():
            name = f"{prefix}_{key}" if prefix else str(key)
            if isinstance(value, Mapping) and "Pin" in value:
                hi = int(value["High"])
                lo = int(value["Low"])
                width = (hi - lo + 1) if hi >= lo else 1
                result[name] = PortInfo(
                    pin=name,
                    direction=str(value["Pin"]),
                    width=width,
                    lo=lo,
                    hi=hi,
                )
            elif isinstance(value, Mapping):
                walk(value, name)
            else:
                raise BundleContractError(f"unexpected port metadata node {name}: {value!r}")

    walk(tree, "")
    return result


def _actual_direction(signal: Any) -> str:
    """Return 'input'/'output' from the actual XData direction metadata."""

    xdata = as_xdata(signal)
    if hasattr(xdata, "IsInIO") and xdata.IsInIO():
        return "input"
    if hasattr(xdata, "IsOutIO") and xdata.IsOutIO():
        return "output"
    m_io_type = getattr(xdata, "mIOType", None)
    if m_io_type == 0:
        return "input"
    if m_io_type == 1:
        return "output"
    raise BundleContractError(f"cannot determine direction of {signal!r} (mIOType={m_io_type!r})")


def validate_bundle_schema(dut: Any) -> dict[str, PortInfo]:
    """Check complete port coverage, directions and XData ownership.

    Returns the flattened metadata map keyed by exported pin name.  Raises
    `BundleContractError` for missing/extra pins, duplicate bindings, direction
    mismatches or conflicting pin ownership.
    """

    declared_pins = {pin for pin in INPUT_PINS.values()} | {pin for pin in OUTPUT_PINS.values()}
    if len(declared_pins) != len(INPUT_PINS) + len(OUTPUT_PINS):
        raise BundleContractError("a pin is bound in both input and output bundles")

    metadata = flatten_port_metadata(dut.xcfg.Metadata("ports"))
    actual_pins = set(metadata)
    missing = sorted(actual_pins - declared_pins)
    extra = sorted(declared_pins - actual_pins)
    if missing or extra:
        raise BundleContractError(
            f"bundle schema mismatch: unbounded pins={missing}, unknown pins={extra}"
        )

    owned: dict[int, str] = {}
    for bundle_name, schema, expected_dir in (
        ("input", INPUT_PINS, "input"),
        ("output", OUTPUT_PINS, "output"),
    ):
        for field_name, pin in schema.items():
            info = metadata[pin]
            if info.direction != expected_dir:
                raise BundleContractError(
                    f"{bundle_name} field {field_name} -> {pin}: metadata direction "
                    f"{info.direction!r}, expected {expected_dir!r}"
                )
            if not hasattr(dut, pin):
                raise BundleContractError(
                    f"{bundle_name} field {field_name} -> {pin}: pin missing from DUT object"
                )
            signal = getattr(dut, pin)
            actual_dir = _actual_direction(signal)
            if actual_dir != expected_dir:
                raise BundleContractError(
                    f"{bundle_name} field {field_name} -> {pin}: actual direction "
                    f"{actual_dir!r}, expected {expected_dir!r}"
                )
            identity = id(as_xdata(signal))
            if identity in owned:
                raise BundleContractError(
                    f"pin {pin} shares XData identity with {owned[identity]}"
                )
            owned[identity] = pin
    return metadata


class AtomicsUnitPins:
    """Own the two directional bundles bound to one real DUT instance."""

    def __init__(self, dut: Any):
        self.dut = dut
        self.port_metadata = validate_bundle_schema(dut)
        self.inputs = Bundle.bind(dut, dict(INPUT_PINS))
        self.outputs = Bundle.bind(dut, dict(OUTPUT_PINS))
        self.sampled_widths = {pin: info.width for pin, info in self.port_metadata.items()}

    def input_field(self, name: str) -> Any:
        if name not in INPUT_PINS:
            raise KeyError(f"unknown input field {name!r}")
        return self.inputs[name]

    def output_field(self, name: str) -> Any:
        if name not in OUTPUT_PINS:
            raise KeyError(f"unknown output field {name!r}")
        return self.outputs[name]

    def input_snapshot(self) -> Any:
        return self.inputs.sample()

    def output_snapshot(self) -> Any:
        return self.outputs.sample()


# ---------------------------------------------------------------------------
# Transaction descriptions and generated op encodings (inferred from RTL)
# ---------------------------------------------------------------------------

EXCEPTION_INDICES: tuple[int, ...] = (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)

AMO_OPCODE_LR = 0
AMO_OPCODE_SWAP = 1
AMO_OPCODE_SC = 2
AMO_OPCODE_ADD = 3
AMO_OPCODE_AND = 5
AMO_OPCODE_XOR = 7
AMO_OPCODE_OR = 9
AMO_OPCODE_MIN = 11
AMO_OPCODE_MAX = 13
AMO_OPCODE_MINU_MAXU = 15
AMO_OPCODE_CAS = 10

SIZE_B = 0
SIZE_H = 1
SIZE_W = 2
SIZE_D = 3
SIZE_Q = 4


class EnvError(RuntimeError):
    """Base class for environment-side failures."""


class EnvUnknownValue(EnvError):
    """Raised when a sampled value contains X/Z and cannot be converted."""


class EnvTransactionTimeout(TimeoutError):
    """Raised when a bounded transaction does not complete in time."""


class EnvValidationError(ValueError):
    """Raised when a public transaction API input is missing, unknown or out of range."""


def _check_int_value(name: str, value: Any, low: int, high: int) -> None:
    """Require an exact Python int in the inclusive range of the field."""

    if type(value) is not int:
        raise ValueError(f"{name} must be an int, got {value!r}")
    if not low <= value <= high:
        raise ValueError(f"{name} out of range [{low}, {high}]: {value}")


def logic_int(value: Any, field_name: str = "<value>") -> int:
    """Convert a sampled LogicValue to int, rejecting X/Z explicitly."""

    is_known = getattr(value, "is_known", True)
    if callable(is_known):
        is_known = is_known()
    if not is_known:
        raise EnvUnknownValue(f"{field_name} contains X/Z: {value!r}")
    return int(value.as_int())


def logic_width(value: Any) -> int:
    """Return the bound width of a sampled LogicValue."""

    width = getattr(value, "width", None)
    if width is None:
        raise EnvError(f"sampled value has no width: {value!r}")
    return int(width)


def encode_fu_op_type(amo_opcode: int, size: int, uop_idx: int = 0, hi_bits: int = 0) -> int:
    """Encode the 12-bit fuOpType using the inferred bit layout.

    Layout inferred from AtomicsUnit.sv:
      [11:9] unused/hi_bits, [8:7] uopIdx, [6:4] amoOpcode[3:1],
      [3:1] size, [0] amoOpcode[0].
    Ranges are checked so malformed encodings are rejected before driving.
    """

    if not 0 <= amo_opcode <= 0xF:
        raise ValueError(f"amo_opcode out of range: {amo_opcode}")
    if not 0 <= size <= 7:
        raise ValueError(f"size out of range: {size}")
    if not 0 <= uop_idx <= 3:
        raise ValueError(f"uop_idx out of range: {uop_idx}")
    if not 0 <= hi_bits <= 7:
        raise ValueError(f"hi_bits out of range: {hi_bits}")
    return (
        ((hi_bits & 0x7) << 9)
        | ((uop_idx & 0x3) << 7)
        | (((amo_opcode >> 1) & 0x7) << 4)
        | ((size & 0x7) << 1)
        | (amo_opcode & 0x1)
    )


def decode_uop_fields(fu_op_type: int) -> dict[str, Any]:
    """Decode the fields used by legal-domain checks and writeback budgets."""

    if not 0 <= fu_op_type <= 0xFFF:
        raise ValueError(f"fu_op_type out of range: {fu_op_type}")
    amo_opcode = (((fu_op_type >> 4) & 0x7) << 1) | (fu_op_type & 0x1)
    size = (fu_op_type >> 1) & 0x7
    uop_idx = (fu_op_type >> 7) & 0x3
    is_amocas = amo_opcode == AMO_OPCODE_CAS
    is_amocas_q = is_amocas and size == SIZE_Q
    return {
        "amo_opcode": amo_opcode,
        "size": size,
        "uop_idx": uop_idx,
        "is_amocas": is_amocas,
        "is_amocas_q": is_amocas_q,
        "is_lr": amo_opcode == AMO_OPCODE_LR,
        "is_sc": amo_opcode == AMO_OPCODE_SC,
    }


def encode_std_fu_op_type(uop_idx: int) -> int:
    """std micro-op only uses fuOpType[8:7] as uopIdx."""

    return encode_fu_op_type(0, 0, uop_idx=uop_idx)


def expected_writeback_counts(fu_op_type: int) -> tuple[int, int]:
    """Return (toRob pulses, toIntRf pulses) inferred from the op class."""

    info = decode_uop_fields(fu_op_type)
    if info["is_amocas_q"]:
        return (4, 2)
    if info["is_amocas"]:
        return (2, 1)
    return (1, 1)


@dataclass(frozen=True)
class StaRequest:
    """One sta micro-op presented on io_in."""

    fu_op_type: int
    src0: int = 0
    rob_idx_value: int = 0
    rob_idx_flag: int = 0
    rob_idx_is_former: int = 0
    pdest: int = 0

    def __post_init__(self) -> None:
        _check_int_value("fu_op_type", self.fu_op_type, 0, 0xFFF)
        _check_int_value("src0", self.src0, 0, (1 << 64) - 1)
        _check_int_value("rob_idx_value", self.rob_idx_value, 0, 0xFF)
        _check_int_value("rob_idx_flag", self.rob_idx_flag, 0, 1)
        _check_int_value("rob_idx_is_former", self.rob_idx_is_former, 0, 1)
        _check_int_value("pdest", self.pdest, 0, 0xFF)

    def to_inputs(self) -> dict[str, int]:
        return {
            "in_valid": 1,
            "in_fuOpType": self.fu_op_type,
            "in_src0": self.src0,
            "in_robIdx_flag": self.rob_idx_flag,
            "in_robIdx_value": self.rob_idx_value,
            "in_robIdx_isFormer": self.rob_idx_is_former,
            "in_pdest": self.pdest,
        }

    @property
    def fields(self) -> dict[str, int]:
        return {
            "fu_op_type": self.fu_op_type,
            "src0": self.src0,
            "rob_idx_value": self.rob_idx_value,
            "rob_idx_flag": self.rob_idx_flag,
            "rob_idx_is_former": self.rob_idx_is_former,
            "pdest": self.pdest,
        }


@dataclass(frozen=True)
class StdRequest:
    """One std micro-op pulse, optionally delayed after sta acceptance."""

    lane: int
    uop_idx: int
    src0: int
    delay_cycles: int = 0

    def __post_init__(self) -> None:
        _check_int_value("lane", self.lane, 0, 1)
        _check_int_value("uop_idx", self.uop_idx, 0, 3)
        _check_int_value("src0", self.src0, 0, (1 << 64) - 1)
        if type(self.delay_cycles) is not int or self.delay_cycles < 0:
            raise ValueError("std delay_cycles must be a non-negative int")

    @property
    def fields(self) -> dict[str, int]:
        return {
            "lane": self.lane,
            "uop_idx": self.uop_idx,
            "src0": self.src0,
            "delay_cycles": self.delay_cycles,
        }

    def to_inputs(self) -> dict[str, int]:
        return {
            f"store{self.lane}_valid": 1,
            f"store{self.lane}_fuOpType": encode_std_fu_op_type(self.uop_idx),
            f"store{self.lane}_src0": self.src0,
        }


@dataclass(frozen=True)
class DtlbsResponse:
    """One response driven on io_dtlb_resp for a single cycle."""

    paddr: int = 0
    gpaddr: int = 0
    fullva: int = 0
    pbmt: int = 0
    miss: int = 0
    is_vs_nonleaf: int = 0
    gpf_ld: int = 0
    gpf_st: int = 0
    pf_ld: int = 0
    pf_st: int = 0
    af_ld: int = 0
    af_st: int = 0

    def __post_init__(self) -> None:
        _check_int_value("paddr", self.paddr, 0, (1 << 48) - 1)
        _check_int_value("gpaddr", self.gpaddr, 0, (1 << 64) - 1)
        _check_int_value("fullva", self.fullva, 0, (1 << 64) - 1)
        _check_int_value("pbmt", self.pbmt, 0, 3)
        for name in ("miss", "is_vs_nonleaf", "gpf_ld", "gpf_st", "pf_ld",
                     "pf_st", "af_ld", "af_st"):
            _check_int_value(name, getattr(self, name), 0, 1)

    def to_inputs(self) -> dict[str, int]:
        return {
            "dtlb_resp_valid": 1,
            "dtlb_resp_paddr": self.paddr,
            "dtlb_resp_gpaddr": self.gpaddr,
            "dtlb_resp_fullva": self.fullva,
            "dtlb_resp_pbmt": self.pbmt,
            "dtlb_resp_miss": self.miss,
            "dtlb_resp_is_vs_nonleaf": self.is_vs_nonleaf,
            "dtlb_resp_gpf_ld": self.gpf_ld,
            "dtlb_resp_gpf_st": self.gpf_st,
            "dtlb_resp_pf_ld": self.pf_ld,
            "dtlb_resp_pf_st": self.pf_st,
            "dtlb_resp_af_ld": self.af_ld,
            "dtlb_resp_af_st": self.af_st,
        }

    @property
    def fields(self) -> dict[str, int]:
        return {
            "paddr": self.paddr,
            "gpaddr": self.gpaddr,
            "fullva": self.fullva,
            "pbmt": self.pbmt,
            "miss": self.miss,
            "is_vs_nonleaf": self.is_vs_nonleaf,
            "gpf_ld": self.gpf_ld,
            "gpf_st": self.gpf_st,
            "pf_ld": self.pf_ld,
            "pf_st": self.pf_st,
            "af_ld": self.af_ld,
            "af_st": self.af_st,
        }


@dataclass(frozen=True)
class DcacheResponse:
    """One response driven on io_dcache_resp for a single cycle."""

    data: int = 0
    id: int = 0
    miss: int = 0
    replay: int = 0
    error: int = 0
    tl_denied: int = 0
    tl_corrupt: int = 0

    def __post_init__(self) -> None:
        _check_int_value("data", self.data, 0, (1 << 128) - 1)
        _check_int_value("id", self.id, 0, (1 << 6) - 1)
        for name in ("miss", "replay", "error", "tl_denied", "tl_corrupt"):
            _check_int_value(name, getattr(self, name), 0, 1)

    def to_inputs(self) -> dict[str, int]:
        return {
            "dcache_resp_valid": 1,
            "dcache_resp_data": self.data,
            "dcache_resp_id": self.id,
            "dcache_resp_miss": self.miss,
            "dcache_resp_replay": self.replay,
            "dcache_resp_error": self.error,
            "dcache_resp_tl_denied": self.tl_denied,
            "dcache_resp_tl_corrupt": self.tl_corrupt,
        }

    @property
    def fields(self) -> dict[str, int]:
        return {
            "data": self.data,
            "id": self.id,
            "miss": self.miss,
            "replay": self.replay,
            "error": self.error,
            "tl_denied": self.tl_denied,
            "tl_corrupt": self.tl_corrupt,
        }


# ---------------------------------------------------------------------------
# Public transaction input validation (ranges, unknown and missing fields)
# ---------------------------------------------------------------------------

STA_FIELDS: tuple[str, ...] = (
    "fu_op_type", "src0", "rob_idx_value", "rob_idx_flag",
    "rob_idx_is_former", "pdest",
)
STD_REQUIRED_FIELDS: tuple[str, ...] = ("lane", "uop_idx", "src0")
STD_OPTIONAL_FIELDS: tuple[str, ...] = ("delay_cycles",)
DTLB_RESPONSE_FIELDS: tuple[str, ...] = (
    "paddr", "gpaddr", "fullva", "pbmt", "miss", "is_vs_nonleaf",
    "gpf_ld", "gpf_st", "pf_ld", "pf_st", "af_ld", "af_st",
)
DCACHE_RESPONSE_FIELDS: tuple[str, ...] = (
    "data", "id", "miss", "replay", "error", "tl_denied", "tl_corrupt",
)


def _coerce_mapping(fields: Any, cls: type, required: tuple[str, ...],
                    optional: tuple[str, ...], context: str) -> Any:
    if not isinstance(fields, Mapping):
        raise EnvValidationError(f"{context} expects a mapping or {cls.__name__}, got {type(fields).__name__}")
    known = set(required) | set(optional)
    unknown = sorted(set(fields) - known)
    if unknown:
        raise EnvValidationError(f"{context}: unknown fields {unknown}")
    missing = sorted(set(required) - set(fields))
    if missing:
        raise EnvValidationError(f"{context}: missing required fields {missing}")
    try:
        return cls(**dict(fields))
    except (TypeError, ValueError) as exc:
        raise EnvValidationError(f"invalid {context}: {exc}") from exc


def _coerce_typed(value: Any, cls: type, fields: tuple[str, ...], context: str) -> Any:
    if not isinstance(value, cls):
        raise EnvValidationError(f"{context} expects {cls.__name__}, got {type(value).__name__}")
    missing = [name for name in fields if not hasattr(value, name)]
    if missing:
        raise EnvValidationError(f"{context}: missing fields {missing}")
    data = {name: getattr(value, name) for name in fields}
    try:
        return cls(**data)
    except (TypeError, ValueError) as exc:
        raise EnvValidationError(f"invalid {context}: {exc}") from exc


def coerce_sta_request(value: Any) -> StaRequest:
    """Validate a typed or mapping sta request; reject unknown/missing/out-of-range."""
    if isinstance(value, StaRequest):
        return _coerce_typed(value, StaRequest, STA_FIELDS, "sta request")
    return _coerce_mapping(value, StaRequest, STA_FIELDS, (), "sta request")


def coerce_std_request(value: Any) -> StdRequest:
    """Validate a typed or mapping std request; lane/uop_idx/src0 are required."""
    if isinstance(value, StdRequest):
        return _coerce_typed(value, StdRequest, STD_REQUIRED_FIELDS + STD_OPTIONAL_FIELDS, "std request")
    return _coerce_mapping(value, StdRequest, STD_REQUIRED_FIELDS, STD_OPTIONAL_FIELDS, "std request")


def coerce_dtlb_response(value: Any) -> DtlbsResponse:
    """Validate a typed or mapping dtlb response; all fields are explicit."""
    if isinstance(value, DtlbsResponse):
        return _coerce_typed(value, DtlbsResponse, DTLB_RESPONSE_FIELDS, "dtlb response")
    return _coerce_mapping(value, DtlbsResponse, DTLB_RESPONSE_FIELDS, (), "dtlb response")


def coerce_dcache_response(value: Any) -> DcacheResponse:
    """Validate a typed or mapping dcache response; all fields are explicit."""
    if isinstance(value, DcacheResponse):
        return _coerce_typed(value, DcacheResponse, DCACHE_RESPONSE_FIELDS, "dcache response")
    return _coerce_mapping(value, DcacheResponse, DCACHE_RESPONSE_FIELDS, (), "dcache response")


@dataclass
class CycleRecord:
    """Immutable pre-edge outputs and applied inputs for one edge."""

    cycle: int
    inputs: dict[str, int]
    outputs: Any
    tick: int | None = None


@dataclass
class TransactionResult:
    """Observed events and bounded completion state of one execution."""

    sta: StaRequest
    expected_to_rob: int
    expected_to_int_rf: int
    cycles: list[CycleRecord] = field(default_factory=list)
    sta_accept_events: list[dict[str, Any]] = field(default_factory=list)
    std_sent: list[dict[str, Any]] = field(default_factory=list)
    dtlb_requests: list[dict[str, Any]] = field(default_factory=list)
    dtlb_responses_sent: list[dict[str, Any]] = field(default_factory=list)
    dcache_req_observed: list[dict[str, Any]] = field(default_factory=list)
    dcache_req_handshakes: list[dict[str, Any]] = field(default_factory=list)
    dcache_responses_sent: list[dict[str, Any]] = field(default_factory=list)
    to_rob_events: list[dict[str, Any]] = field(default_factory=list)
    to_int_rf_events: list[dict[str, Any]] = field(default_factory=list)
    exception_info_events: list[dict[str, Any]] = field(default_factory=list)
    feedback_slow_valid_cycles: list[int] = field(default_factory=list)
    flush_sbuffer_valid_cycles: list[int] = field(default_factory=list)
    completed: bool = False
    observe_exhausted: bool = False
    sampled_widths: dict[str, int] = field(default_factory=dict)

    def last_snapshot(self) -> Any:
        if not self.cycles:
            raise EnvError("transaction has no cycles")
        return self.cycles[-1].outputs


@dataclass(frozen=True)
class AcceptanceRecord:
    """Acceptance result separate from merely offering a request."""

    accepted: bool
    offered_cycle: int
    accepted_cycle: int | None
    waited_cycles: int
    fields: dict[str, Any]


@dataclass(frozen=True)
class ResponseRecord:
    """Immutable response snapshot with the sampling widths of this run."""

    sta: StaRequest
    acceptance: AcceptanceRecord
    expected_to_rob: int
    expected_to_int_rf: int
    std_sent: tuple[dict[str, Any], ...]
    dtlb_requests: tuple[dict[str, Any], ...]
    dtlb_responses_sent: tuple[dict[str, Any], ...]
    dcache_req_observed: tuple[dict[str, Any], ...]
    dcache_req_handshakes: tuple[dict[str, Any], ...]
    dcache_responses_sent: tuple[dict[str, Any], ...]
    to_rob_events: tuple[dict[str, Any], ...]
    to_int_rf_events: tuple[dict[str, Any], ...]
    exception_info_events: tuple[dict[str, Any], ...]
    feedback_slow_valid_cycles: tuple[int, ...]
    flush_sbuffer_valid_cycles: tuple[int, ...]
    cycles: int
    sampled_widths: dict[str, int]
    last_outputs: Any

    def last_snapshot(self) -> Any:
        return self.last_outputs


@dataclass(frozen=True)
class FinishReport:
    """Outcome of the end/obligation check after responses were returned."""

    completed: bool
    finished_cycle: int
    quiet_cycles: int
    idle: bool
    to_rob_count: int
    to_int_rf_count: int
    extra_to_rob: int
    extra_to_int_rf: int
    sampled_widths: dict[str, int]


# Field maps used when extracting immutable event snapshots.
_TO_ROB_FIELDS: dict[str, str] = {
    "valid": "toRob_valid",
    "robIdx_flag": "toRob_robIdx_flag",
    "robIdx_value": "toRob_robIdx_value",
    "robIdx_isFormer": "toRob_robIdx_isFormer",
    "exceptionVec_23": "toRob_exceptionVec_23",
    "exceptionVec_21": "toRob_exceptionVec_21",
    "exceptionVec_19": "toRob_exceptionVec_19",
    "exceptionVec_15": "toRob_exceptionVec_15",
    "exceptionVec_13": "toRob_exceptionVec_13",
    "exceptionVec_7": "toRob_exceptionVec_7",
    "exceptionVec_6": "toRob_exceptionVec_6",
    "exceptionVec_5": "toRob_exceptionVec_5",
    "exceptionVec_4": "toRob_exceptionVec_4",
    "exceptionVec_3": "toRob_exceptionVec_3",
    "trigger": "toRob_trigger",
    "isMMIO": "toRob_isMMIO",
}
_TO_INT_FIELDS: dict[str, str] = {
    "valid": "toIntRf_valid",
    "pdest": "toIntRf_pdest",
    "data": "toIntRf_data",
}
_DTLB_REQ_FIELDS: dict[str, str] = {
    "valid": "dtlb_req_valid",
    "vaddr": "dtlb_req_vaddr",
    "fullva": "dtlb_req_fullva",
    "cmd": "dtlb_req_cmd",
    "robIdx_flag": "dtlb_req_robIdx_flag",
    "robIdx_value": "dtlb_req_robIdx_value",
    "robIdx_isFormer": "dtlb_req_robIdx_isFormer",
}
_DCACHE_REQ_FIELDS: dict[str, str] = {
    "valid": "dcache_req_valid",
    "cmd": "dcache_req_cmd",
    "vaddr": "dcache_req_vaddr",
    "addr": "dcache_req_addr",
    "word_idx": "dcache_req_word_idx",
    "amo_data": "dcache_req_amo_data",
    "amo_mask": "dcache_req_amo_mask",
    "amo_cmp": "dcache_req_amo_cmp",
}
_EXCINFO_FIELDS: dict[str, str] = {
    "valid": "excinfo_valid",
    "robIdx_flag": "excinfo_robIdx_flag",
    "robIdx_value": "excinfo_robIdx_value",
    "robIdx_isFormer": "excinfo_robIdx_isFormer",
    **{f"exceptionVec_{i}": f"excinfo_exceptionVec_{i}" for i in EXCEPTION_INDICES},
    "vaddr": "excinfo_vaddr",
    "gpaddr": "excinfo_gpaddr",
    "is_vs_nonleaf": "excinfo_is_vs_nonleaf",
}


def extract_fields(snapshot: Any, field_map: Mapping[str, str]) -> dict[str, int]:
    """Extract friendly fields from one immutable output snapshot."""

    return {
        key: logic_int(snapshot[pin], pin)
        for key, pin in field_map.items()
    }


class TransactionSession:
    """One offered transaction advanced only by the public phase methods."""

    def __init__(
        self,
        env: "AtomicsUnitEnv",
        sta: StaRequest,
        stds: tuple[StdRequest, ...],
        dtlb_responses: tuple[DtlbsResponse, ...],
        dcache_responses: tuple[DcacheResponse, ...],
        dcache_ready: Callable[[int, Any], int] | int,
        max_cycles: int,
        expected_to_rob: int,
        expected_to_int_rf: int,
    ):
        self.env = env
        self.sta = sta
        self.stds = stds
        self.dtlb_responses = dtlb_responses
        self.dcache_responses = dcache_responses
        self.dcache_ready = dcache_ready
        self.max_cycles = max_cycles
        self.result = TransactionResult(
            sta=sta,
            expected_to_rob=expected_to_rob,
            expected_to_int_rf=expected_to_int_rf,
        )
        self.step = 0
        self.sta_accepted = False
        self.accepted_step: int | None = None
        self.offered_cycle: int | None = None
        self.dtlb_age = 0
        self.dtlb_index = 0
        self.dcache_index = 0
        self.dcache_expect_resp = False
        self.std_sent_indexes: set[int] = set()
        self.core_complete = False
        self.response_returned = False
        self.finished = False
        self.quiet_cycles = 0

    def _trace_tail(self) -> list[dict[str, int]]:
        trace = []
        for rec in self.result.cycles[-12:]:
            s = rec.outputs
            trace.append({
                "cycle": rec.cycle,
                "in_ready": logic_int(s["in_ready"], "in_ready"),
                "dtlb_req": logic_int(s["dtlb_req_valid"], "dtlb_req_valid"),
                "dcache_req": logic_int(s["dcache_req_valid"], "dcache_req_valid"),
                "toRob": logic_int(s["toRob_valid"], "toRob_valid"),
                "toIntRf": logic_int(s["toIntRf_valid"], "toIntRf_valid"),
                "excinfo": logic_int(s["excinfo_valid"], "excinfo_valid"),
            })
        return trace

    def _timeout_error(self, reason: str) -> EnvTransactionTimeout:
        return EnvTransactionTimeout(
            f"{reason} in {self.max_cycles} cycles: "
            f"accepted={self.sta_accepted} dtlb_req={len(self.result.dtlb_requests)} "
            f"dcache_req={len(self.result.dcache_req_handshakes)} "
            f"dtlb_sent={len(self.result.dtlb_responses_sent)} "
            f"dcache_sent={len(self.result.dcache_responses_sent)} "
            f"toRob={len(self.result.to_rob_events)}/{self.result.expected_to_rob} "
            f"toIntRf={len(self.result.to_int_rf_events)}/{self.result.expected_to_int_rf} "
            f"last_dtlb_age={self.dtlb_age} trace={self._trace_tail()}"
        )

    def acceptance_record(self) -> AcceptanceRecord:
        if self.offered_cycle is None:
            raise EnvError("request was not offered yet")
        return AcceptanceRecord(
            accepted=self.sta_accepted,
            offered_cycle=self.offered_cycle,
            accepted_cycle=self.accepted_step,
            waited_cycles=(
                self.accepted_step - self.offered_cycle
                if self.accepted_step is not None else 0
            ),
            fields=dict(self.sta.fields),
        )

    def response_record(self) -> ResponseRecord:
        if not self.core_complete:
            raise EnvError("response is not complete yet")
        return ResponseRecord(
            sta=self.sta,
            acceptance=self.acceptance_record(),
            expected_to_rob=self.result.expected_to_rob,
            expected_to_int_rf=self.result.expected_to_int_rf,
            std_sent=tuple(dict(e) for e in self.result.std_sent),
            dtlb_requests=tuple(dict(e) for e in self.result.dtlb_requests),
            dtlb_responses_sent=tuple(dict(e) for e in self.result.dtlb_responses_sent),
            dcache_req_observed=tuple(dict(e) for e in self.result.dcache_req_observed),
            dcache_req_handshakes=tuple(dict(e) for e in self.result.dcache_req_handshakes),
            dcache_responses_sent=tuple(dict(e) for e in self.result.dcache_responses_sent),
            to_rob_events=tuple(dict(e) for e in self.result.to_rob_events),
            to_int_rf_events=tuple(dict(e) for e in self.result.to_int_rf_events),
            exception_info_events=tuple(dict(e) for e in self.result.exception_info_events),
            feedback_slow_valid_cycles=tuple(self.result.feedback_slow_valid_cycles),
            flush_sbuffer_valid_cycles=tuple(self.result.flush_sbuffer_valid_cycles),
            cycles=self.step,
            sampled_widths=dict(self.result.sampled_widths),
            last_outputs=self.result.last_snapshot(),
        )

    async def _advance_cycle(self) -> Any:
        """Advance exactly one rising edge for this transaction."""

        if self.finished:
            raise EnvError("transaction session is already finished")
        if self.step >= self.max_cycles:
            raise self._timeout_error("transaction exceeded cycle budget")
        env = self.env
        snap, tick = await env._begin_cycle()
        self.step += 1
        if self.offered_cycle is None:
            self.offered_cycle = self.step
        updates: dict[str, int] = {
            "in_valid": 0,
            "store0_valid": 0,
            "store1_valid": 0,
            "dtlb_resp_valid": 0,
            "dcache_resp_valid": 0,
        }
        for field_name in env.driver.DYNAMIC_FIELDS:
            updates.setdefault(field_name, 0)
        updates.update({
            k: v for k, v in env.static_inputs.items()
            if k in env.driver.DYNAMIC_FIELDS
        })

        # Observe every output channel on this edge before state updates.
        if logic_int(snap["dtlb_req_valid"], "dtlb_req_valid"):
            ev = extract_fields(snap, _DTLB_REQ_FIELDS)
            ev["cycle"] = self.step
            self.result.dtlb_requests.append(ev)
        dcache_req_valid = logic_int(snap["dcache_req_valid"], "dcache_req_valid")
        if dcache_req_valid:
            ev = extract_fields(snap, _DCACHE_REQ_FIELDS)
            ev["cycle"] = self.step
            self.result.dcache_req_observed.append(ev)
        if logic_int(snap["toRob_valid"], "toRob_valid"):
            ev = extract_fields(snap, _TO_ROB_FIELDS)
            ev["cycle"] = self.step
            self.result.to_rob_events.append(ev)
        if logic_int(snap["toIntRf_valid"], "toIntRf_valid"):
            ev = extract_fields(snap, _TO_INT_FIELDS)
            ev["cycle"] = self.step
            self.result.to_int_rf_events.append(ev)
        if logic_int(snap["excinfo_valid"], "excinfo_valid"):
            ev = extract_fields(snap, _EXCINFO_FIELDS)
            ev["cycle"] = self.step
            self.result.exception_info_events.append(ev)
        if logic_int(snap["feedback_slow_valid"], "feedback_slow_valid"):
            self.result.feedback_slow_valid_cycles.append(self.step)
        if logic_int(snap["sbuf_flush_valid"], "sbuf_flush_valid"):
            self.result.flush_sbuffer_valid_cycles.append(self.step)

        # Offer sta until accepted (valid stays asserted while waiting).
        if not self.sta_accepted:
            updates.update(self.sta.to_inputs())
            if logic_int(snap["in_ready"], "in_ready") == 1:
                self.sta_accepted = True
                self.accepted_step = self.step
                self.result.sta_accept_events.append({
                    "cycle": self.step,
                    **self.sta.fields,
                })

        # std schedule relative to acceptance.
        if self.accepted_step is not None and self.step > self.accepted_step:
            elapsed = self.step - self.accepted_step - 1
            lanes_used: set[int] = set()
            uop_idxs_used: set[int] = set()
            for idx, std in enumerate(self.stds):
                if idx not in self.std_sent_indexes and std.delay_cycles == elapsed:
                    if std.lane in lanes_used:
                        raise EnvError("two std micro-ops share a lane in one cycle")
                    if std.uop_idx in uop_idxs_used:
                        raise EnvError(
                            "two std micro-ops share a uopIdx in one cycle "
                            "(illegal input domain)"
                        )
                    lanes_used.add(std.lane)
                    uop_idxs_used.add(std.uop_idx)
                    updates.update(std.to_inputs())
                    self.std_sent_indexes.add(idx)
                    self.result.std_sent.append({
                        "cycle": self.step,
                        "lane": std.lane,
                        "uop_idx": std.uop_idx,
                        "src0": std.src0,
                        "delay_cycles": std.delay_cycles,
                    })

        # dtlb response filtering (first request cycle is ignored).
        if logic_int(snap["dtlb_req_valid"], "dtlb_req_valid"):
            if self.dtlb_age >= 1 and self.dtlb_index < len(self.dtlb_responses):
                resp = self.dtlb_responses[self.dtlb_index]
                updates.update(resp.to_inputs())
                self.result.dtlb_responses_sent.append({
                    "cycle": self.step,
                    "index": self.dtlb_index,
                    **resp.fields,
                })
                self.dtlb_index += 1
            self.dtlb_age += 1
        else:
            self.dtlb_age = 0

        # dcache request ready and response.
        if callable(self.dcache_ready):
            ready_value = int(self.dcache_ready(self.step, snap))
        else:
            ready_value = self.dcache_ready
        if ready_value not in (0, 1):
            raise EnvError("dcache_ready must return 0 or 1")
        updates["dcache_req_ready"] = ready_value
        if self.dcache_expect_resp and self.dcache_index < len(self.dcache_responses):
            resp = self.dcache_responses[self.dcache_index]
            updates.update(resp.to_inputs())
            self.result.dcache_responses_sent.append({
                "cycle": self.step,
                "index": self.dcache_index,
                **resp.fields,
            })
            self.dcache_index += 1
            self.dcache_expect_resp = bool(resp.miss and not resp.replay)
        if dcache_req_valid and ready_value == 1:
            ev = extract_fields(snap, _DCACHE_REQ_FIELDS)
            ev["cycle"] = self.step
            self.result.dcache_req_handshakes.append(ev)
            self.dcache_expect_resp = True

        # Record the sampling width of every observed output field this cycle.
        self.result.sampled_widths = {
            field_name: logic_width(snap[field_name])
            for field_name in OUTPUT_PINS
        }

        applied = await env._finish_cycle(updates)
        if env._coverage_tracker is not None:
            env._coverage_tracker.observe(applied, snap)
        env._last_snapshot = snap
        self.result.cycles.append(CycleRecord(
            cycle=self.step, inputs=applied, outputs=snap, tick=tick
        ))

        # Bounded completion check.
        rob_done = len(self.result.to_rob_events) >= self.result.expected_to_rob
        int_done = len(self.result.to_int_rf_events) >= self.result.expected_to_int_rf
        idle_now = logic_int(snap["in_ready"], "in_ready") == 1
        if not self.core_complete:
            if self.sta_accepted and rob_done and int_done and idle_now:
                self.core_complete = True
            elif (len(self.result.to_rob_events) > self.result.expected_to_rob
                  or len(self.result.to_int_rf_events) > self.result.expected_to_int_rf):
                raise EnvError(
                    f"extra writebacks observed beyond budget: "
                    f"toRob={len(self.result.to_rob_events)}/{self.result.expected_to_rob} "
                    f"toIntRf={len(self.result.to_int_rf_events)}/{self.result.expected_to_int_rf}"
                )
        else:
            self.quiet_cycles += 1
        return snap


class AtomicsUnitInputDriver:
    """The single owner that drives every non-clock input pin.

    All writes go through Bundle/Field ownership checks, reject unknown or
    out-of-range inputs, and use immediate write mode so a value applied in a
    DriveStable window is sampled at the upcoming rising edge.
    """

    DYNAMIC_FIELDS = (
        "in_valid", "in_fuOpType", "in_src0", "in_robIdx_flag",
        "in_robIdx_value", "in_robIdx_isFormer", "in_pdest",
        "store0_valid", "store0_fuOpType", "store0_src0",
        "store1_valid", "store1_fuOpType", "store1_src0",
        "dtlb_resp_valid", "dtlb_resp_paddr", "dtlb_resp_gpaddr",
        "dtlb_resp_fullva", "dtlb_resp_pbmt", "dtlb_resp_miss",
        "dtlb_resp_is_vs_nonleaf", "dtlb_resp_gpf_ld", "dtlb_resp_gpf_st",
        "dtlb_resp_pf_ld", "dtlb_resp_pf_st", "dtlb_resp_af_ld", "dtlb_resp_af_st",
        "dcache_req_ready", "dcache_resp_valid", "dcache_resp_data",
        "dcache_resp_miss", "dcache_resp_replay", "dcache_resp_error",
        "dcache_resp_tl_denied", "dcache_resp_tl_corrupt", "dcache_resp_id",
    )

    def __init__(self, pins: AtomicsUnitPins):
        self.pins = pins
        self._fields = [name for name in INPUT_PINS if name != "clock"]
        self._pins = {
            name: pins.input_field(name) for name in self._fields
        }
        for pin in self._pins.values():
            pin.AsImmWrite()
        self._values = {name: 0 for name in self._fields}
        self._active = False
        self._closed = False
        # Ownership proof: every driven XData identity is unique and belongs
        # to the input bundle.
        identities = [id(as_xdata(p)) for p in self._pins.values()]
        if len(set(identities)) != len(identities):
            raise BundleContractError("input driver detects duplicate pin ownership")

    def __enter__(self) -> "AtomicsUnitInputDriver":
        self._active = True
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    async def __aenter__(self) -> "AtomicsUnitInputDriver":
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        if self._closed:
            return
        for name, pin in self._pins.items():
            pin.Set(0)
            self._values[name] = 0
        self._active = False
        self._closed = True

    def snapshot(self) -> dict[str, int]:
        """Return the currently driven input shadow values."""

        return dict(self._values)

    def apply(self, updates: Mapping[str, int]) -> None:
        """Validate and write a set of input fields."""

        if self._closed:
            raise EnvError("input driver is closed")
        if not self._active:
            raise EnvError("input driver is not active")
        for name, value in updates.items():
            if name not in self._pins:
                raise EnvError(f"unknown or non-drivable input field {name!r}")
            if type(value) is not int:
                raise EnvError(f"input field {name} expects int, got {value!r}")
            width = self.pins.port_metadata[INPUT_PINS[name]].width
            if not 0 <= value < (1 << width):
                raise EnvError(
                    f"input field {name}={value} exceeds current binding width {width}"
                )
        for name, value in updates.items():
            self._values[name] = value
            self._pins[name].Set(value)
        return None


class AtomicsUnitEnv:
    """Cycle environment: unique input driver, output monitor and comparator.

    The fixture owns the single Execution/Backend.  Every scenario drives all
    inputs through :class:`AtomicsUnitInputDriver`, samples all 56 outputs on
    the same edge via a :class:`SamplingMonitor`, and compares complete
    expected values through the matrix checker (ut_check) or Toffee
    Scoreboard.  One cycle of the engine samples the drive-window snapshot,
    applies the next inputs, and advances exactly one rising edge.
    """

    def __init__(self, dut: Any, *, ut_check: Callable[..., Any] | None = None):
        self.dut = dut
        self.pins = AtomicsUnitPins(dut)
        self.clock = dut.clock
        self.driver = AtomicsUnitInputDriver(self.pins)
        self.monitor = SamplingMonitor(
            DriveStable(self.clock),
            capture=lambda event: self.pins.outputs.sample(),
            capacity=4096,
        )
        self._ut_check = ut_check
        self._scoreboard = Scoreboard("AtomicsUnit-env")
        self._execution = None
        self._monitor_active = False
        self._transaction_session: TransactionSession | None = None
        self._coverage_tracker = None
        self._cycle = 0
        self._last_snapshot = None
        self.static_inputs: dict[str, int] = {
            "sbuf_empty": 1,
            "dcache_req_ready": 1,
        }
        self.static_inputs_initialized = False

    # -- lifecycle ---------------------------------------------------------

    def attach_execution(self, execution: Any) -> None:
        self._execution = execution

    def attach_coverage(self, tracker: Any) -> None:
        """Attach the passive functional-coverage observer for real cycles."""
        self._coverage_tracker = tracker

    async def reset(self, *, high_cycles: int = 2, release_cycles: int = 1) -> None:
        """Apply an asynchronous high reset, release it and leave inputs idle."""

        full = {name: 0 for name in INPUT_PINS if name != "clock"}
        full.update(self.static_inputs)
        full["reset"] = 1
        if self._monitor_active:
            # Keep the monitor's sample stream consumed while resetting.
            for _ in range(high_cycles):
                await self._begin_cycle()
                await self._finish_cycle(full)
            full["reset"] = 0
            for _ in range(release_cycles):
                await self._begin_cycle()
                await self._finish_cycle(full)
        else:
            self.driver.apply(full)
            await ClockCycles(self.clock, high_cycles)
            full["reset"] = 0
            self.driver.apply(full)
            await ClockCycles(self.clock, release_cycles)
        self._cycle = 0
        self._last_snapshot = None

    def set_static(self, **levels: int) -> None:
        """Set environmental level inputs held during subsequent transactions."""

        for name, value in levels.items():
            if name not in INPUT_PINS:
                raise EnvValidationError(f"unknown static input field {name!r}")
            if name == "in_valid":
                raise EnvError("in_valid is driven by StaRequest, not static")
            width = self.pins.port_metadata[INPUT_PINS[name]].width
            if type(value) is not int or not 0 <= value < (1 << width):
                raise EnvValidationError(
                    f"static input field {name}={value!r} out of range for width {width}"
                )
            self.static_inputs[name] = value
        # Validate range through the driver if already active.
        if self.driver._active:
            self.driver.apply(dict(self.static_inputs))

    # -- cycle engine ------------------------------------------------------

    async def step(self, updates: Mapping[str, int] | None = None) -> CycleRecord:
        """Advance exactly one rising edge and return pre-edge sample + inputs."""

        if self._execution is None:
            raise EnvError("environment is not attached to an active Execution")
        transfer = await self.monitor.recv()
        snapshot = transfer.value
        merged = dict(self.static_inputs)
        if updates:
            merged.update(updates)
        self.driver.apply(merged)
        applied = self.driver.snapshot()
        await RisingEdge(self.clock)
        if self._coverage_tracker is not None:
            self._coverage_tracker.observe(applied, snapshot)
        self._cycle += 1
        self._last_snapshot = snapshot
        return CycleRecord(
            cycle=self._cycle,
            inputs=applied,
            outputs=snapshot,
            tick=getattr(transfer.event, "tick", None),
        )

    async def _begin_cycle(self) -> tuple[Any, int | None]:
        transfer = await self.monitor.recv()
        return transfer.value, getattr(transfer.event, "tick", None)

    async def _finish_cycle(self, updates: Mapping[str, int]) -> dict[str, int]:
        merged = dict(self.static_inputs)
        merged.update(updates)
        self.driver.apply(merged)
        applied = self.driver.snapshot()
        await RisingEdge(self.clock)
        self._cycle += 1
        return applied

    # -- independent comparison and binding-width reporting ----------------

    def compare(self, matrix_id: str, *, expected: Any, actual: Any) -> None:
        """Compare complete expected/actual values via ut_check or Scoreboard.

        A coverage classifier is intentionally not consulted here so it can
        never block payload comparison.
        """

        if self._ut_check is not None:
            self._ut_check(matrix_id, expected=expected, actual=actual)
        else:
            self._scoreboard.check(expected=expected, actual=actual)

    def binding_width_report(self, snapshot: Any | None = None) -> dict[str, Any]:
        """Report current binding widths versus the specification widths.

        Missing/extra bits are listed without preventing comparison of the
        fields that remain readable.  If the DUT output is later restored to
        its specification width, the same binding path reads and reports the
        new width automatically.
        """

        if snapshot is None:
            if self._last_snapshot is None:
                raise EnvError("no sampled snapshot available; run env.step first")
            snapshot = self._last_snapshot
        observed: dict[str, int] = {}
        missing: dict[str, dict[str, int]] = {}
        extra: dict[str, dict[str, int]] = {}
        for field_name, pin in OUTPUT_PINS.items():
            width = logic_width(snapshot[field_name])
            observed[field_name] = width
            spec = SPEC_WIDTHS[pin]
            if width < spec:
                missing[field_name] = {"spec": spec, "sampled": width, "missing_bits": spec - width}
            elif width > spec:
                extra[field_name] = {"spec": spec, "sampled": width}
        return {
            "observed": observed,
            "missing": missing,
            "extra": extra,
            "complete": not missing and not extra,
        }


    # -- high-level transaction API ---------------------------------------

    def _require_session(self, session: TransactionSession) -> None:
        if not isinstance(session, TransactionSession):
            raise EnvValidationError(
                f"session must be a TransactionSession, got {type(session).__name__}"
            )
        if session.env is not self:
            raise EnvError("transaction session belongs to another environment")
        if self._transaction_session is not session:
            raise EnvError("transaction session is not the active session")
        if session.finished:
            raise EnvError("transaction session is already finished")

    def _active_transaction(self) -> TransactionSession | None:
        session = self._transaction_session
        if session is not None and not session.finished:
            return session
        return None

    async def offer_request(
        self,
        sta: StaRequest | Mapping[str, Any],
        *,
        stds: Iterable[StdRequest | Mapping[str, Any]] = (),
        dtlb_responses: Iterable[DtlbsResponse | Mapping[str, Any]] = (),
        dcache_responses: Iterable[DcacheResponse | Mapping[str, Any]] = (),
        dcache_ready: Callable[[int, Any], int] | int = 1,
        max_cycles: int = 64,
        expected_to_rob: int | None = None,
        expected_to_int_rf: int | None = None,
    ) -> TransactionSession:
        """Offer one validated request for exactly one rising edge.

        Acceptance is observed separately with wait_accepted; the response is
        obtained with receive_response and terminal obligations are checked by
        finish.
        """

        if self._execution is None:
            raise EnvError("environment is not attached to an active Execution")
        if self._active_transaction() is not None:
            raise EnvError("a transaction session is already active; finish it first")
        sta_req = coerce_sta_request(sta)
        std_list = [coerce_std_request(item) for item in stds]
        dtlb_list = [coerce_dtlb_response(item) for item in dtlb_responses]
        dcache_list = [coerce_dcache_response(item) for item in dcache_responses]
        if type(max_cycles) is not int or max_cycles < 1:
            raise EnvValidationError(f"max_cycles must be a positive int, got {max_cycles!r}")
        if callable(dcache_ready):
            pass
        elif type(dcache_ready) is not int or dcache_ready not in (0, 1):
            raise EnvValidationError(
                f"dcache_ready must be 0, 1 or callable, got {dcache_ready!r}"
            )
        if expected_to_rob is None or expected_to_int_rf is None:
            exp_rob, exp_int = expected_writeback_counts(sta_req.fu_op_type)
            expected_to_rob = exp_rob if expected_to_rob is None else expected_to_rob
            expected_to_int_rf = exp_int if expected_to_int_rf is None else expected_to_int_rf
        if type(expected_to_rob) is not int or expected_to_rob < 0:
            raise EnvValidationError(
                f"expected_to_rob must be a non-negative int, got {expected_to_rob!r}"
            )
        if type(expected_to_int_rf) is not int or expected_to_int_rf < 0:
            raise EnvValidationError(
                f"expected_to_int_rf must be a non-negative int, got {expected_to_int_rf!r}"
            )
        session = TransactionSession(
            self,
            sta=sta_req,
            stds=tuple(std_list),
            dtlb_responses=tuple(dtlb_list),
            dcache_responses=tuple(dcache_list),
            dcache_ready=dcache_ready,
            max_cycles=max_cycles,
            expected_to_rob=expected_to_rob,
            expected_to_int_rf=expected_to_int_rf,
        )
        self._transaction_session = session
        await session._advance_cycle()
        return session

    async def wait_accepted(
        self,
        session: TransactionSession,
        *,
        timeout_cycles: int = 8,
    ) -> AcceptanceRecord:
        """Wait for the real io_in valid&&ready handshake of an offered request."""

        self._require_session(session)
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise EnvValidationError(
                f"timeout_cycles must be a non-negative int, got {timeout_cycles!r}"
            )
        waited = 0
        while not session.sta_accepted:
            if waited >= timeout_cycles:
                raise EnvTransactionTimeout(
                    f"request was not accepted within {timeout_cycles} extra cycles: "
                    f"offered_cycle={session.offered_cycle} trace={session._trace_tail()}"
                )
            await session._advance_cycle()
            waited += 1
        return session.acceptance_record()

    async def receive_response(
        self,
        session: TransactionSession,
        *,
        timeout_cycles: int = 64,
    ) -> ResponseRecord:
        """Wait for response obligations and return a snapshot with sampled widths.

        The response keeps the full specification-precision values; the sampled
        widths recorded in ResponseRecord describe what this binding actually
        read and are checked separately against SPEC_WIDTHS.
        """

        self._require_session(session)
        if not session.sta_accepted:
            raise EnvError("request was not accepted; call wait_accepted before receive_response")
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise EnvValidationError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        waited = 0
        while not session.core_complete:
            if waited >= timeout_cycles:
                raise session._timeout_error("responses did not complete")
            await session._advance_cycle()
            waited += 1
        session.response_returned = True
        return session.response_record()

    async def finish(
        self,
        session: TransactionSession,
        *,
        observe_cycles: int = 2,
        timeout_cycles: int = 8,
    ) -> FinishReport:
        """Observe the quiet window and check no debt, extra response or busy state."""

        self._require_session(session)
        if not session.response_returned:
            raise EnvError("call receive_response before finish")
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise EnvValidationError(
                f"observe_cycles must be a non-negative int, got {observe_cycles!r}"
            )
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise EnvValidationError(
                f"timeout_cycles must be a non-negative int, got {timeout_cycles!r}"
            )
        if observe_cycles > timeout_cycles:
            raise EnvValidationError(
                f"observe_cycles={observe_cycles} exceeds finish timeout_cycles={timeout_cycles}"
            )
        for _ in range(observe_cycles):
            await session._advance_cycle()
        extra_rob = len(session.result.to_rob_events) - session.result.expected_to_rob
        extra_int = len(session.result.to_int_rf_events) - session.result.expected_to_int_rf
        final_snap = session.result.last_snapshot()
        idle = logic_int(final_snap["in_ready"], "in_ready") == 1
        if extra_rob > 0 or extra_int > 0:
            raise EnvError(
                f"extra writebacks observed after response completion: "
                f"toRob={extra_rob} toIntRf={extra_int}"
            )
        if not idle:
            raise EnvError("DUT is not idle at the end of the observation window")
        session.finished = True
        session.result.completed = True
        if observe_cycles > 0:
            session.result.observe_exhausted = True
        self._transaction_session = None
        return FinishReport(
            completed=True,
            finished_cycle=session.step,
            quiet_cycles=observe_cycles,
            idle=idle,
            to_rob_count=len(session.result.to_rob_events),
            to_int_rf_count=len(session.result.to_int_rf_events),
            extra_to_rob=extra_rob,
            extra_to_int_rf=extra_int,
            sampled_widths=dict(session.result.sampled_widths),
        )

    async def execute_transaction(
        self,
        sta: StaRequest | Mapping[str, Any],
        *,
        stds: Iterable[StdRequest | Mapping[str, Any]] = (),
        dtlb_responses: Iterable[DtlbsResponse | Mapping[str, Any]] = (),
        dcache_responses: Iterable[DcacheResponse | Mapping[str, Any]] = (),
        max_cycles: int = 64,
        observe_cycles: int = 2,
        expected_to_rob: int | None = None,
        expected_to_int_rf: int | None = None,
        dcache_ready: Callable[[int, Any], int] | int = 1,
    ) -> TransactionResult:
        """Compose offer -> wait_accepted -> receive_response -> finish.

        Kept for callers that need the complete observed trace in one call.
        """

        session = await self.offer_request(
            sta,
            stds=stds,
            dtlb_responses=dtlb_responses,
            dcache_responses=dcache_responses,
            dcache_ready=dcache_ready,
            max_cycles=max_cycles,
            expected_to_rob=expected_to_rob,
            expected_to_int_rf=expected_to_int_rf,
        )
        await self.wait_accepted(session, timeout_cycles=max_cycles)
        await self.receive_response(session, timeout_cycles=max_cycles)
        await self.finish(
            session,
            observe_cycles=observe_cycles,
            timeout_cycles=max(max_cycles, observe_cycles),
        )
        return session.result


# Alias used by tests to make the public entry point explicit.
Env = AtomicsUnitEnv
