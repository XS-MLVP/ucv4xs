"""Real-port Bundle bindings for the generated ExuBlock DUT."""

from __future__ import annotations

from typing import Any

from toffee import Bundle


CHANNELS: tuple[str, ...] = (
    "0_0",
    "0_1",
    "1_0",
    "1_1",
    "2_0",
    "2_1",
    "3_0",
    "4_0",
    "5_0",
)

_BJU_FIELDS = (
    "valid",
    "bits_ctrl_fuType",
    "bits_ctrl_fuOpType",
    "bits_ctrl_rasAction",
    "bits_ctrl_isRVC",
    "bits_ctrl_ftqIdx_flag",
    "bits_ctrl_ftqIdx_value",
    "bits_ctrl_ftqOffset",
    "bits_ctrl_predictInfo_target",
    "bits_ctrl_predictInfo_predTaken",
    "bits_data_src_0",
    "bits_data_src_1",
    "bits_data_imm",
    "bits_data_pc",
    "bits_data_nextPcOffset",
    "bits_robIdx_flag",
    "bits_robIdx_value",
    "bits_robIdx_isFormer",
)

_INPUT_FIELDS: dict[str, tuple[str, ...]] = {
    "0_0": (
        "valid", "bits_ctrl_fuType", "bits_ctrl_fuOpType", "bits_ctrl_rfWen",
        "bits_ctrl_flushPipe", "bits_ctrl_ftqIdx_flag", "bits_ctrl_ftqIdx_value",
        "bits_ctrl_ftqOffset", "bits_data_src_0", "bits_data_src_1",
        "bits_data_imm", "bits_data_pc", "bits_data_nextPcOffset",
        "bits_robIdx_flag", "bits_robIdx_value", "bits_robIdx_isFormer",
        "bits_toRF_pdest",
    ),
    "0_1": _BJU_FIELDS,
    "1_0": (
        "valid", "bits_ctrl_fuType", "bits_ctrl_fuOpType", "bits_ctrl_rfWen",
        "bits_data_src_0", "bits_data_src_1", "bits_robIdx_flag",
        "bits_robIdx_value", "bits_robIdx_isFormer", "bits_toRF_pdest",
    ),
    "1_1": _BJU_FIELDS,
    "2_0": (
        "valid", "bits_ctrl_fuType", "bits_ctrl_fuOpType", "bits_ctrl_rfWen",
        "bits_ctrl_fpWen", "bits_ctrl_fflagsWen", "bits_ctrl_frm",
        "bits_data_src_0", "bits_data_src_1", "bits_data_imm",
        "bits_robIdx_flag", "bits_robIdx_value", "bits_robIdx_isFormer",
        "bits_toRF_pdest",
    ),
    "2_1": _BJU_FIELDS,
    "3_0": (
        "valid", "bits_ctrl_fuType", "bits_ctrl_fuOpType", "bits_ctrl_rfWen",
        "bits_ctrl_vlWen", "bits_data_src_0", "bits_data_src_1",
        "bits_data_vl", "bits_data_imm", "bits_robIdx_flag",
        "bits_robIdx_value", "bits_robIdx_isFormer", "bits_toRF_pdest",
        "bits_toRF_pdestVl",
    ),
    "4_0": (
        "valid", "bits_ctrl_fuType", "bits_ctrl_fuOpType", "bits_ctrl_rfWen",
        "bits_data_src_0", "bits_data_src_1", "bits_robIdx_flag",
        "bits_robIdx_value", "bits_robIdx_isFormer", "bits_toRF_pdest",
    ),
    "5_0": (
        "valid", "bits_ctrl_fuType", "bits_ctrl_fuOpType", "bits_ctrl_rfWen",
        "bits_data_src_0", "bits_data_src_1", "bits_robIdx_flag",
        "bits_robIdx_value", "bits_robIdx_isFormer", "bits_toRF_pdest",
    ),
}

_SHARED_INPUT_FIELDS = (
    "io_flush_valid", "io_flush_bits_ftqIdx_flag", "io_flush_bits_ftqIdx_value",
    "io_flush_bits_ftqOffset", "io_flush_bits_level",
    "io_flush_bits_backendIGPF", "io_flush_bits_backendIPF",
    "io_flush_bits_backendIAF", "io_flush_bits_robIdx_flag",
    "io_flush_bits_robIdx_value", "io_flush_bits_robIdx_isFormer",
    "io_flush_bits_fullTarget", "io_frm", "io_cross_F2IDataIn_valid",
    "io_cross_F2IDataIn_pdest", "io_cross_F2IDataIn_data",
)

_OUTPUT_FIELDS: dict[str, tuple[str, ...]] = {
    "0_0": (
        "valid", "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_pdest", "bits_toIntRf_valid", "bits_toIntRf_bits",
        "bits_redirect_valid", "bits_redirect_bits_pc",
        "bits_redirect_bits_taken", "bits_redirect_bits_isMisPred",
        "bits_redirect_bits_target", "bits_redirect_bits_fullTarget",
    ),
    "0_1": (
        "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_redirect_valid", "bits_redirect_bits_pc",
        "bits_redirect_bits_taken", "bits_redirect_bits_isMisPred",
        "bits_redirect_bits_target", "bits_redirect_bits_fullTarget",
        "bits_redirect_bits_ftqIdx_flag", "bits_redirect_bits_ftqIdx_value",
        "bits_redirect_bits_ftqOffset", "bits_redirect_bits_robIdx_flag",
        "bits_redirect_bits_robIdx_value", "bits_redirect_bits_robIdx_isFormer",
    ),
    "1_0": (
        "valid", "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_pdest", "bits_toIntRf_valid", "bits_toIntRf_bits",
    ),
    "1_1": (
        "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_redirect_valid", "bits_redirect_bits_pc",
        "bits_redirect_bits_taken", "bits_redirect_bits_isMisPred",
        "bits_redirect_bits_target", "bits_redirect_bits_fullTarget",
    ),
    "2_0": (
        "valid", "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_toRob_bits_fflags", "bits_toRob_bits_fflagsWen", "bits_pdest",
        "bits_toIntRf_valid", "bits_toIntRf_bits", "bits_toFpRf_valid",
        "bits_toFpRf_bits",
    ),
    "2_1": (
        "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_redirect_valid", "bits_redirect_bits_pc",
        "bits_redirect_bits_taken", "bits_redirect_bits_isMisPred",
        "bits_redirect_bits_target", "bits_redirect_bits_fullTarget",
        "bits_redirect_bits_ftqIdx_flag", "bits_redirect_bits_ftqIdx_value",
        "bits_redirect_bits_ftqOffset", "bits_redirect_bits_robIdx_flag",
        "bits_redirect_bits_robIdx_value", "bits_redirect_bits_robIdx_isFormer",
    ),
    "3_0": (
        "valid", "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_pdest", "bits_pdestVl", "bits_toIntRf_valid",
        "bits_toIntRf_bits", "bits_toVlRf_valid", "bits_toVlRf_bits",
    ),
    "4_0": (
        "valid", "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_pdest", "bits_toIntRf_valid", "bits_toIntRf_bits",
    ),
    "5_0": (
        "valid", "bits_toRob_valid", "bits_toRob_bits_robIdx_flag",
        "bits_toRob_bits_robIdx_value", "bits_toRob_bits_robIdx_isFormer",
        "bits_pdest", "bits_toIntRf_valid", "bits_toIntRf_bits",
    ),
}

_SHARED_OUTPUT_FIELDS = (
    "io_in_0_0_ready", "io_in_1_0_ready", "io_cross_I2FWakeupOut_valid",
    "io_cross_I2FWakeupOut_bits_fpWen", "io_cross_I2FWakeupOut_bits_pdest",
    "io_vtype_valid", "io_vtype_bits_illegal", "io_vtype_bits_vma",
    "io_vtype_bits_vta", "io_vtype_bits_vsew", "io_vtype_bits_vlmul",
    "io_uncertainWakeupOut_0_valid", "io_uncertainWakeupOut_0_bits_rfWen",
    "io_uncertainWakeupOut_0_bits_pdest", "io_uncertainWakeupOut_1_valid",
    "io_uncertainWakeupOut_1_bits_rfWen", "io_uncertainWakeupOut_1_bits_pdest",
    "io_toFrontendBJUResolve_0_valid", "io_toFrontendBJUResolve_0_bits_pc_addr",
    "io_toFrontendBJUResolve_0_bits_target_addr",
    "io_toFrontendBJUResolve_0_bits_taken",
    "io_toFrontendBJUResolve_0_bits_mispredict",
    "io_toFrontendBJUResolve_0_bits_ftqIdx_flag",
    "io_toFrontendBJUResolve_0_bits_ftqIdx_value",
    "io_toFrontendBJUResolve_0_bits_ftqOffset",
    "io_toFrontendBJUResolve_1_valid", "io_toFrontendBJUResolve_1_bits_pc_addr",
    "io_toFrontendBJUResolve_1_bits_target_addr",
    "io_toFrontendBJUResolve_1_bits_taken",
    "io_toFrontendBJUResolve_1_bits_mispredict",
    "io_toFrontendBJUResolve_2_valid", "io_toFrontendBJUResolve_2_bits_pc_addr",
    "io_toFrontendBJUResolve_2_bits_target_addr",
    "io_toFrontendBJUResolve_2_bits_taken",
    "io_toFrontendBJUResolve_2_bits_mispredict",
)


def _channel_port(channel: str, field: str) -> str:
    return f"io_in_{channel}_{field}"


def _output_port(channel: str, field: str) -> str:
    return f"io_out_{channel}_{field}"


INPUT_KEYS: tuple[str, ...] = tuple(
    f"in_{channel}_{field}"
    for channel, fields in _INPUT_FIELDS.items()
    for field in fields
) + _SHARED_INPUT_FIELDS

OUTPUT_KEYS: tuple[str, ...] = tuple(
    f"out_{channel}_{field}"
    for channel, fields in _OUTPUT_FIELDS.items()
    for field in fields
) + _SHARED_OUTPUT_FIELDS


def bind_inputs(dut: Any) -> Bundle:
    """Bind all legal input fields used by ExuBlock scenarios."""
    schema: dict[str, str] = {}
    for channel, fields in _INPUT_FIELDS.items():
        for field in fields:
            schema[f"in_{channel}_{field}"] = _channel_port(channel, field)
    for field in _SHARED_INPUT_FIELDS:
        schema[field] = field
    return Bundle.bind(dut, schema, path="exublock.inputs")


def bind_outputs(dut: Any) -> Bundle:
    """Bind observable ExuBlock outputs; absent channel fields stay absent."""
    schema: dict[str, str] = {}
    for channel, fields in _OUTPUT_FIELDS.items():
        for field in fields:
            schema[f"out_{channel}_{field}"] = _output_port(channel, field)
    for field in _SHARED_OUTPUT_FIELDS:
        schema[field] = field
    return Bundle.bind(dut, schema, path="exublock.outputs")
