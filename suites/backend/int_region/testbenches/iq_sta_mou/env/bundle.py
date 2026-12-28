"""Explicit real-port bindings for IssueQueueStaMou.

The schema uses the generated Picker pin names and widths.  It deliberately
omits unconnected internal state; tests observe only exported ports.
"""

from toffee import Bundle, Field


def _wakeup_control_schema():
    """Bind every exported wakeup source, preserving concise IQ0 aliases."""
    schema = {
        "wb_wakeup_valid": Field("io_wakeupFromWB_1_valid", 1),
        "wb_wakeup_rfwen": Field("io_wakeupFromWB_1_bits_rfWen", 1),
        "wb_wakeup_pdest": Field("io_wakeupFromWB_1_bits_pdest", 8),
        "wb_delayed_wakeup_valid": Field("io_wakeupFromWBDelayed_1_valid", 1),
        "wb_delayed_wakeup_rfwen": Field("io_wakeupFromWBDelayed_1_bits_rfWen", 1),
        "wb_delayed_wakeup_pdest": Field("io_wakeupFromWBDelayed_1_bits_pdest", 8),
    }
    for idx in range(9):
        prefix = "iq_wakeup" if idx == 0 else f"iq_wakeup_{idx}"
        port = f"io_wakeupFromIQ_{idx}_bits"
        schema[f"{prefix}_rfwen"] = Field(f"{port}_rfWen", 1)
        schema[f"{prefix}_pdest"] = Field(f"{port}_pdest", 8)
        schema[f"{prefix}_rc_dest"] = Field(f"{port}_rcDest", 6)
        if idx <= 5:
            for lane in range(3):
                schema[f"{prefix}_load_dep_{lane}"] = Field(
                    f"{port}_loadDependency_{lane}", 2
                )
            schema[f"{prefix}_is0lat"] = Field(f"{port}_is0Lat", 1)
    for idx in range(9):
        prefix = "iq_delayed_wakeup" if idx == 0 else f"iq_delayed_wakeup_{idx}"
        port = f"io_wakeupFromIQDelayed_{idx}_bits"
        schema[f"{prefix}_rfwen"] = Field(f"{port}_rfWen", 1)
        schema[f"{prefix}_pdest"] = Field(f"{port}_pdest", 8)
        schema[f"{prefix}_rc_dest"] = Field(f"{port}_rcDest", 6)
        if idx <= 5:
            for lane in range(3):
                schema[f"{prefix}_load_dep_{lane}"] = Field(
                    f"{port}_loadDependency_{lane}", 2
                )
            schema[f"{prefix}_is0lat"] = Field(f"{port}_is0Lat", 1)
    return schema


CONTROL_SCHEMA = {
    "reset": Field("reset", 1),
    "flush_valid": Field("io_flush_valid", 1),
    "flush_level": Field("io_flush_bits_level", 1),
    "flush_rob_flag": Field("io_flush_bits_robIdx_flag", 1),
    "flush_rob_value": Field("io_flush_bits_robIdx_value", 8),
    "flush_rob_is_former": Field("io_flush_bits_robIdx_isFormer", 1),
    "og0_resp_failed": Field("io_og0Resp_0_failed", 1),
    "s0_resp_failed": Field("io_s0Resp_0_failed", 1),
    "s2_resp_failed": Field("io_s2Resp_0_failed", 1),
    "s2_resp_final_success": Field("io_s2Resp_0_finalSuccess", 1),
    "deq_ready": Field("io_deqDelay_0_ready", 1),
    "og0_cancel_0": Field("io_og0Cancel_0", 1),
    "og0_cancel_2": Field("io_og0Cancel_2", 1),
    "og0_cancel_4": Field("io_og0Cancel_4", 1),
    "og0_cancel_6": Field("io_og0Cancel_6", 1),
    "og0_cancel_7": Field("io_og0Cancel_7", 1),
    "og0_cancel_8": Field("io_og0Cancel_8", 1),
    "ld_cancel_0": Field("io_ldCancel_0_ld2Cancel", 1),
    "ld_cancel_1": Field("io_ldCancel_1_ld2Cancel", 1),
    "ld_cancel_2": Field("io_ldCancel_2_ld2Cancel", 1),
}
CONTROL_SCHEMA.update(_wakeup_control_schema())


def _enq_read_ports():
    return {
        "is_rvc": ("isRVC", 1),
        "ftq_ptr_flag": ("ftqPtr_flag", 1),
        "ftq_ptr_value": ("ftqPtr_value", 6),
        "ftq_offset": ("ftqOffset", 5),
        "src_type": ("srcType_0", 4),
        "fu_type": ("fuType", 32),
        "fu_op_type": ("fuOpType", 12),
        "rf_wen": ("rfWen", 1),
        "sel_imm": ("selImm", 4),
        "imm": ("imm", 32),
        "vtype_illegal": ("vtype_illegal", 1),
        "vtype_vma": ("vtype_vma", 1),
        "vtype_vta": ("vtype_vta", 1),
        "vtype_vsew": ("vtype_vsew", 3),
        "vtype_vlmul": ("vtype_vlmul", 3),
        "rob_idx_flag": ("robIdx_flag", 1),
        "rob_idx_value": ("robIdx_value", 8),
        "rob_idx_is_former": ("robIdx_isFormer", 1),
        "channel_idx": ("chanelIdx", 3),
        "psrc_0": ("psrc_0", 8),
        "psrc_vl": ("psrcVl", 5),
        "pdest": ("pdest", 8),
        "store_set_hit": ("storeSetHit", 1),
        "ssid": ("ssid", 6),
        "src_state_0": ("srcState_0", 1),
        "src_load_dep_0": ("srcLoadDependency_0_0", 2),
        "src_load_dep_1": ("srcLoadDependency_0_1", 2),
        "src_load_dep_2": ("srcLoadDependency_0_2", 2),
        "use_reg_cache": ("useRegCache_0", 1),
        "reg_cache_idx": ("regCacheIdx_0", 6),
        "src_state_v0": ("srcStateV0", 1),
        "src_state_vl": ("srcStateVl", 1),
        "sq_idx_first_flag": ("sqIdx_first_flag", 1),
        "sq_idx_second_flag": ("sqIdx_second_flag", 1),
        "sq_idx_value": ("sqIdx_value", 6),
    }


def _enq_schema(idx: int):
    schema = {"valid": Field(f"io_enq_{idx}_valid", 1)}
    for name, (suffix, width) in _enq_read_ports().items():
        schema[name] = Field(f"io_enq_{idx}_bits_{suffix}", width)
    return schema


OUTPUT_SCHEMA = {
    "enq_ready": Field("io_enq_0_ready", 1),
    "valid_cnt": Field("io_validCntDeqVec_0", 5),
    "deq_valid": Field("io_deqDelay_0_valid", 1),
    "deq_rc_idx_0": Field("io_deqDelay_0_bits_rcIdx_0", 6),
    "deq_fu_type": Field("io_deqDelay_0_bits_fuType", 32),
    "deq_rob_idx_flag": Field("io_deqDelay_0_bits_robIdx_flag", 1),
    "deq_rob_idx_value": Field("io_deqDelay_0_bits_robIdx_value", 8),
    "deq_rob_idx_is_former": Field("io_deqDelay_0_bits_robIdx_isFormer", 1),
    "deq_channel_idx": Field("io_deqDelay_0_bits_chanelIdx", 3),
    "deq_rf_bank_ren_0": Field("io_deqDelay_0_bits_rfBankRen_0_0", 1),
    "deq_rf_bank_ren_1": Field("io_deqDelay_0_bits_rfBankRen_0_1", 1),
    "deq_rf_bank_ren_2": Field("io_deqDelay_0_bits_rfBankRen_0_2", 1),
    "deq_rf_bank_ren_3": Field("io_deqDelay_0_bits_rfBankRen_0_3", 1),
    "deq_v0_ren": Field("io_deqDelay_0_bits_v0Ren", 1),
    "deq_vl_ren": Field("io_deqDelay_0_bits_vlRen", 1),
    "deq_rf_wen": Field("io_deqDelay_0_bits_rfWen", 1),
    "deq_pdest": Field("io_deqDelay_0_bits_pdest", 8),
    "deq_ftq_idx_flag": Field("io_deqDelay_0_bits_ftqIdx_flag", 1),
    "deq_ftq_idx_value": Field("io_deqDelay_0_bits_ftqIdx_value", 6),
    "deq_ftq_offset": Field("io_deqDelay_0_bits_ftqOffset", 5),
    "deq_data_source": Field("io_deqDelay_0_bits_dataSources_0_value", 4),
    "deq_exu_source": Field("io_deqDelay_0_bits_exuSources_0_value", 4),
    "deq_load_dep_0": Field("io_deqDelay_0_bits_loadDependency_0", 2),
    "deq_load_dep_1": Field("io_deqDelay_0_bits_loadDependency_1", 2),
    "deq_load_dep_2": Field("io_deqDelay_0_bits_loadDependency_2", 2),
    "deq_is_rvc": Field("io_deqOg1Payload_0_isRVC", 1),
    "deq_fu_op_type": Field("io_deqOg1Payload_0_fuOpType", 12),
    "deq_sel_imm": Field("io_deqOg1Payload_0_selImm", 4),
    "deq_imm": Field("io_deqOg1Payload_0_imm", 12),
    "deq_vtype_illegal": Field("io_deqOg1Payload_0_vtype_illegal", 1),
    "deq_vtype_vma": Field("io_deqOg1Payload_0_vtype_vma", 1),
    "deq_vtype_vta": Field("io_deqOg1Payload_0_vtype_vta", 1),
    "deq_vtype_vsew": Field("io_deqOg1Payload_0_vtype_vsew", 3),
    "deq_vtype_vlmul": Field("io_deqOg1Payload_0_vtype_vlmul", 3),
    "deq_psrc_0": Field("io_deqOg1Payload_0_psrc_0", 8),
    "deq_psrc_v0": Field("io_deqOg1Payload_0_psrcV0", 5),
    "deq_psrc_vl": Field("io_deqOg1Payload_0_psrcVl", 5),
    "deq_store_set_hit": Field("io_deqOg1Payload_0_storeSetHit", 1),
    "deq_ssid": Field("io_deqOg1Payload_0_ssid", 6),
    "lrq_valid": Field("io_wakeupToLRQ_0_valid", 1),
    "lrq_sq_idx_first_flag": Field("io_wakeupToLRQ_0_bits_sqIdx_first_flag", 1),
    "lrq_sq_idx_second_flag": Field("io_wakeupToLRQ_0_bits_sqIdx_second_flag", 1),
    "lrq_sq_idx_value": Field("io_wakeupToLRQ_0_bits_sqIdx_value", 6),
}


def bind_ports(dut):
    """Bind all transaction-facing inputs and outputs to the real DUT."""
    return {
        "control": Bundle.bind(dut, CONTROL_SCHEMA),
        "enq0": Bundle.bind(dut, _enq_schema(0)),
        "enq1": Bundle.bind(dut, _enq_schema(1)),
        "outputs": Bundle.bind(dut, OUTPUT_SCHEMA),
    }
