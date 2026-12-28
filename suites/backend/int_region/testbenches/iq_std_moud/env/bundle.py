"""Port bindings for the fixed IssueQueueStdMoud DUT configuration."""

from toffee import Bundle, Field


def _f(port: str, width: int) -> Field:
    return Field(port, width)


def _iq_wakeup_field_specs(index: int):
    if index in (9, 10, 11, 12):
        return (("fp_wen", 1), ("pdest", 8), ("is_0_lat", 1))
    if index in (6, 7, 8):
        return (
            ("rf_wen", 1),
            ("fp_wen", 1),
            ("pdest", 8),
            ("rc_dest", 6),
        )
    fields = [
        ("rf_wen", 1),
        ("pdest", 8),
        ("load_dep_0", 2),
        ("load_dep_1", 2),
        ("load_dep_2", 2),
        ("is_0_lat", 1),
        ("rc_dest", 6),
    ]
    if index == 2:
        fields.insert(1, ("fp_wen", 1))
    return tuple(fields)


def _background_wakeup_schema():
    suffix_map = {
        "rf_wen": "rfWen",
        "fp_wen": "fpWen",
        "pdest": "pdest",
        "load_dep_0": "loadDependency_0",
        "load_dep_1": "loadDependency_1",
        "load_dep_2": "loadDependency_2",
        "is_0_lat": "is0Lat",
        "rc_dest": "rcDest",
    }
    schema = {}
    for index in range(1, 13):
        prefix = f"io_wakeupFromIQ_{index}_bits_"
        schema[f"iq{index}"] = {
            name: _f(prefix + suffix_map[name], width)
            for name, width in _iq_wakeup_field_specs(index)
        }
    delayed = {}
    for index in range(13):
        prefix = f"io_wakeupFromIQDelayed_{index}_bits_"
        delayed[f"iq{index}"] = {
            name: _f(prefix + suffix_map[name], width)
            for name, width in _iq_wakeup_field_specs(index)
        }
    delayed["wb"] = {
        "valid": _f("io_wakeupFromWBDelayed_0_valid", 1),
        "rf_wen": _f("io_wakeupFromWBDelayed_0_bits_rfWen", 1),
        "pdest": _f("io_wakeupFromWBDelayed_0_bits_pdest", 8),
    }
    return {"iq": schema, "delayed": delayed}


def _source_schema(prefix: str):
    return {
        "valid": _f(f"{prefix}valid", 1),
        "is_rvc": _f(f"{prefix}bits_isRVC", 1),
        "src_type": _f(f"{prefix}bits_srcType_0", 4),
        "fu_type": _f(f"{prefix}bits_fuType", 32),
        "fu_op_type": _f(f"{prefix}bits_fuOpType", 12),
        "rob_flag": _f(f"{prefix}bits_robIdx_flag", 1),
        "rob_value": _f(f"{prefix}bits_robIdx_value", 8),
        "rob_former": _f(f"{prefix}bits_robIdx_isFormer", 1),
        "channel": _f(f"{prefix}bits_chanelIdx", 3),
        "psrc": _f(f"{prefix}bits_psrc_0", 8),
        "src_state": _f(f"{prefix}bits_srcState_0", 1),
        "load_dep_0": _f(f"{prefix}bits_srcLoadDependency_0_0", 2),
        "load_dep_1": _f(f"{prefix}bits_srcLoadDependency_0_1", 2),
        "load_dep_2": _f(f"{prefix}bits_srcLoadDependency_0_2", 2),
        "use_reg_cache": _f(f"{prefix}bits_useRegCache_0", 1),
        "reg_cache_idx": _f(f"{prefix}bits_regCacheIdx_0", 6),
        "sq_first": _f(f"{prefix}bits_sqIdx_first_flag", 1),
        "sq_second": _f(f"{prefix}bits_sqIdx_second_flag", 1),
        "sq_value": _f(f"{prefix}bits_sqIdx_value", 6),
    }


def bind_ports(dut):
    """Bind all exercised inputs and observable outputs to real DUT ports."""
    inputs_schema = {
        "flush": {
            "valid": _f("io_flush_valid", 1),
            "level": _f("io_flush_bits_level", 1),
            "rob_flag": _f("io_flush_bits_robIdx_flag", 1),
            "rob_value": _f("io_flush_bits_robIdx_value", 8),
            "rob_former": _f("io_flush_bits_robIdx_isFormer", 1),
        },
        "enq0": _source_schema("io_enq_0_"),
        "enq1": _source_schema("io_enq_1_"),
        "response": {
            "og0_failed": _f("io_og0Resp_0_failed", 1),
            "s0_failed": _f("io_s0Resp_0_failed", 1),
            "s1_failed": _f("io_s1Resp_0_failed", 1),
            "s1_final_success": _f("io_s1Resp_0_finalSuccess", 1),
        },
        "wakeup_wb": {
            "valid": _f("io_wakeupFromWB_0_valid", 1),
            "rf_wen": _f("io_wakeupFromWB_0_bits_rfWen", 1),
            "pdest": _f("io_wakeupFromWB_0_bits_pdest", 8),
        },
        "background_wakeups": _background_wakeup_schema(),
        "wakeup_iq0": {
            "rf_wen": _f("io_wakeupFromIQ_0_bits_rfWen", 1),
            "pdest": _f("io_wakeupFromIQ_0_bits_pdest", 8),
            "load_dep_0": _f("io_wakeupFromIQ_0_bits_loadDependency_0", 2),
            "load_dep_1": _f("io_wakeupFromIQ_0_bits_loadDependency_1", 2),
            "load_dep_2": _f("io_wakeupFromIQ_0_bits_loadDependency_2", 2),
            "is_0_lat": _f("io_wakeupFromIQ_0_bits_is0Lat", 1),
            "rc_dest": _f("io_wakeupFromIQ_0_bits_rcDest", 6),
        },
        "cancels": {
            "og0_0": _f("io_og0Cancel_0", 1),
            "og0_2": _f("io_og0Cancel_2", 1),
            "og0_4": _f("io_og0Cancel_4", 1),
            "og0_6": _f("io_og0Cancel_6", 1),
            "og0_7": _f("io_og0Cancel_7", 1),
            "og0_8": _f("io_og0Cancel_8", 1),
            "og0_16": _f("io_og0Cancel_16", 1),
            "og0_17": _f("io_og0Cancel_17", 1),
            "og0_18": _f("io_og0Cancel_18", 1),
            "og0_19": _f("io_og0Cancel_19", 1),
            "ld0": _f("io_ldCancel_0_ld2Cancel", 1),
            "ld1": _f("io_ldCancel_1_ld2Cancel", 1),
            "ld2": _f("io_ldCancel_2_ld2Cancel", 1),
        },
        "reset": _f("reset", 1),
    }

    outputs_schema = {
        "ready": _f("io_enq_0_ready", 1),
        "deq": {
            "valid": _f("io_deqDelay_0_valid", 1),
            "rc_idx": _f("io_deqDelay_0_bits_rcIdx_0", 6),
            "fu_type": _f("io_deqDelay_0_bits_fuType", 32),
            "rob_flag": _f("io_deqDelay_0_bits_robIdx_flag", 1),
            "rob_value": _f("io_deqDelay_0_bits_robIdx_value", 8),
            "rob_former": _f("io_deqDelay_0_bits_robIdx_isFormer", 1),
            "channel": _f("io_deqDelay_0_bits_chanelIdx", 3),
            "rf_bank_0": _f("io_deqDelay_0_bits_rfBankRen_0_0", 1),
            "rf_bank_1": _f("io_deqDelay_0_bits_rfBankRen_0_1", 1),
            "rf_bank_2": _f("io_deqDelay_0_bits_rfBankRen_0_2", 1),
            "rf_bank_3": _f("io_deqDelay_0_bits_rfBankRen_0_3", 1),
            "fp_read": _f("io_deqDelay_0_bits_fpRen_0", 1),
            "data_source": _f("io_deqDelay_0_bits_dataSources_0_value", 4),
            "exu_source": _f("io_deqDelay_0_bits_exuSources_0_value", 4),
            "load_dep_0": _f("io_deqDelay_0_bits_loadDependency_0", 2),
            "load_dep_1": _f("io_deqDelay_0_bits_loadDependency_1", 2),
            "load_dep_2": _f("io_deqDelay_0_bits_loadDependency_2", 2),
        },
        "deq_og1": {
            "is_rvc": _f("io_deqOg1Payload_0_isRVC", 1),
            "fu_op_type": _f("io_deqOg1Payload_0_fuOpType", 12),
            "psrc": _f("io_deqOg1Payload_0_psrc_0", 8),
            "sq_first": _f("io_deqOg1Payload_0_sqIdx_first_flag", 1),
            "sq_second": _f("io_deqOg1Payload_0_sqIdx_second_flag", 1),
            "sq_value": _f("io_deqOg1Payload_0_sqIdx_value", 6),
        },
        "lrq": {
            "valid": _f("io_wakeupToLRQ_0_valid", 1),
            "sq_first": _f("io_wakeupToLRQ_0_bits_sqIdx_first_flag", 1),
            "sq_second": _f("io_wakeupToLRQ_0_bits_sqIdx_second_flag", 1),
            "sq_value": _f("io_wakeupToLRQ_0_bits_sqIdx_value", 6),
        },
    }
    return Bundle.bind(dut, inputs_schema), Bundle.bind(dut, outputs_schema)


def _zero_wakeup_fields(index: int):
    return {name: 0 for name, _ in _iq_wakeup_field_specs(index)}


def _idle_background_wakeups():
    return {
        "iq": {f"iq{index}": _zero_wakeup_fields(index) for index in range(1, 13)},
        "delayed": {
            **{
                f"iq{index}": _zero_wakeup_fields(index)
                for index in range(13)
            },
            "wb": {"valid": 0, "rf_wen": 0, "pdest": 0},
        },
    }


def idle_inputs():
    """Return the reset-low idle drive value for every bound input field."""
    source = {
        "valid": 0,
        "is_rvc": 0,
        "src_type": 0,
        "fu_type": 0,
        "fu_op_type": 0,
        "rob_flag": 0,
        "rob_value": 0,
        "rob_former": 0,
        "channel": 0,
        "psrc": 0,
        "src_state": 0,
        "load_dep_0": 0,
        "load_dep_1": 0,
        "load_dep_2": 0,
        "use_reg_cache": 0,
        "reg_cache_idx": 0,
        "sq_first": 0,
        "sq_second": 0,
        "sq_value": 0,
    }
    return {
        "flush": {
            "valid": 0,
            "level": 0,
            "rob_flag": 0,
            "rob_value": 0,
            "rob_former": 0,
        },
        "enq0": dict(source),
        "enq1": dict(source),
        "response": {
            "og0_failed": 0,
            "s0_failed": 0,
            "s1_failed": 0,
            "s1_final_success": 0,
        },
        "wakeup_wb": {"valid": 0, "rf_wen": 0, "pdest": 0},
        "background_wakeups": _idle_background_wakeups(),
        "wakeup_iq0": {
            "rf_wen": 0,
            "pdest": 0,
            "load_dep_0": 0,
            "load_dep_1": 0,
            "load_dep_2": 0,
            "is_0_lat": 0,
            "rc_dest": 0,
        },
        "cancels": {
            "og0_0": 0,
            "og0_2": 0,
            "og0_4": 0,
            "og0_6": 0,
            "og0_7": 0,
            "og0_8": 0,
            "og0_16": 0,
            "og0_17": 0,
            "og0_18": 0,
            "og0_19": 0,
            "ld0": 0,
            "ld1": 0,
            "ld2": 0,
        },
        "reset": 0,
    }
