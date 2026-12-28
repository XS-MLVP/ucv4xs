"""Port bundles for the generated IssueQueueAluMul wrapper."""

from toffee import Bundle


_ENQ_FIELDS = (
    "srcType_0",
    "srcType_1",
    "fuType",
    "fuOpType",
    "rfWen",
    "selImm",
    "imm",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "psrc_0",
    "psrc_1",
    "pdest",
    "srcState_0",
    "srcState_1",
    "srcLoadDependency_0_0",
    "srcLoadDependency_0_1",
    "srcLoadDependency_0_2",
    "srcLoadDependency_1_0",
    "srcLoadDependency_1_1",
    "srcLoadDependency_1_2",
    "useRegCache_0",
    "useRegCache_1",
    "regCacheIdx_0",
    "regCacheIdx_1",
)

_IQ_WAKEUP_FIELDS = (
    "rfWen",
    "pdest",
    "loadDependency_0",
    "loadDependency_1",
    "loadDependency_2",
    "is0Lat",
    "rcDest",
)

_IQ_WAKEUP_COMPACT_FIELDS = ("rfWen", "pdest", "rcDest")


def input_schema() -> dict[str, str]:
    """Return every real input pin with an explicit logical field name."""
    schema = {
        "reset": "reset",
        "flush_valid": "io_flush_valid",
        "flush_level": "io_flush_bits_level",
        "flush_robIdx_flag": "io_flush_bits_robIdx_flag",
        "flush_robIdx_value": "io_flush_bits_robIdx_value",
        "flush_robIdx_isFormer": "io_flush_bits_robIdx_isFormer",
        "og0_failed": "io_og0Resp_0_failed",
        "og0_fuType": "io_og0Resp_0_fuType",
        "og1_finalSuccess": "io_og1Resp_0_finalSuccess",
        "busyTableRead": "io_wbBusyTableRead_0_intWbBusyTable",
        "replaceRCIdx": "io_replaceRCIdx_0",
        "wakeupFromWB_valid": "io_wakeupFromWB_1_valid",
        "wakeupFromWB_rfWen": "io_wakeupFromWB_1_bits_rfWen",
        "wakeupFromWB_pdest": "io_wakeupFromWB_1_bits_pdest",
        "wakeupFromWBDelayed_valid": "io_wakeupFromWBDelayed_1_valid",
        "wakeupFromWBDelayed_rfWen": "io_wakeupFromWBDelayed_1_bits_rfWen",
        "wakeupFromWBDelayed_pdest": "io_wakeupFromWBDelayed_1_bits_pdest",
        "ldCancel_0": "io_ldCancel_0_ld2Cancel",
        "ldCancel_1": "io_ldCancel_1_ld2Cancel",
        "ldCancel_2": "io_ldCancel_2_ld2Cancel",
    }
    for idx in range(2):
        schema[f"enq{idx}_valid"] = f"io_enq_{idx}_valid"
        for field in _ENQ_FIELDS:
            schema[f"enq{idx}_{field}"] = f"io_enq_{idx}_bits_{field}"
    for idx in range(9):
        fields = _IQ_WAKEUP_FIELDS if idx <= 5 else _IQ_WAKEUP_COMPACT_FIELDS
        for field in fields:
            schema[f"wakeupFromIQ{idx}_{field}"] = (
                f"io_wakeupFromIQ_{idx}_bits_{field}"
            )
            schema[f"wakeupFromIQDelayed{idx}_{field}"] = (
                f"io_wakeupFromIQDelayed_{idx}_bits_{field}"
            )
    for idx in (0, 2, 4, 6, 7, 8):
        schema[f"og0Cancel_{idx}"] = f"io_og0Cancel_{idx}"
    return schema


def output_schema() -> dict[str, str]:
    """Return every real output pin with an explicit logical field name."""
    schema = {
        "enqReady": "io_enq_0_ready",
        "busyTableWrite": "io_wbBusyTableWrite_0_intWbBusyTable",
        "wakeup_valid": "io_wakeupToIQ_0_valid",
        "wakeup_rfWen": "io_wakeupToIQ_0_bits_rfWen",
        "wakeup_pdest": "io_wakeupToIQ_0_bits_pdest",
        "wakeup_loadDependency_0": "io_wakeupToIQ_0_bits_loadDependency_0",
        "wakeup_loadDependency_1": "io_wakeupToIQ_0_bits_loadDependency_1",
        "wakeup_loadDependency_2": "io_wakeupToIQ_0_bits_loadDependency_2",
        "wakeup_is0Lat": "io_wakeupToIQ_0_bits_is0Lat",
        "wakeup_rcDest": "io_wakeupToIQ_0_bits_rcDest",
        "validCount": "io_validCntDeqVec_0",
        "deq_valid": "io_deqDelay_0_valid",
        "deq_rcIdx_0": "io_deqDelay_0_bits_rcIdx_0",
        "deq_rcIdx_1": "io_deqDelay_0_bits_rcIdx_1",
        "deq_fuType": "io_deqDelay_0_bits_fuType",
        "deq_robIdx_flag": "io_deqDelay_0_bits_robIdx_flag",
        "deq_robIdx_value": "io_deqDelay_0_bits_robIdx_value",
        "deq_robIdx_isFormer": "io_deqDelay_0_bits_robIdx_isFormer",
        "deq_chanelIdx": "io_deqDelay_0_bits_chanelIdx",
        "deq_rfWen": "io_deqDelay_0_bits_rfWen",
        "deq_pdest": "io_deqDelay_0_bits_pdest",
        "deq_dataSource_0": "io_deqDelay_0_bits_dataSources_0_value",
        "deq_dataSource_1": "io_deqDelay_0_bits_dataSources_1_value",
        "deq_exuSource_0": "io_deqDelay_0_bits_exuSources_0_value",
        "deq_exuSource_1": "io_deqDelay_0_bits_exuSources_1_value",
        "deq_loadDependency_0": "io_deqDelay_0_bits_loadDependency_0",
        "deq_loadDependency_1": "io_deqDelay_0_bits_loadDependency_1",
        "deq_loadDependency_2": "io_deqDelay_0_bits_loadDependency_2",
        "og1_fuOpType": "io_deqOg1Payload_0_fuOpType",
        "og1_selImm": "io_deqOg1Payload_0_selImm",
        "og1_imm": "io_deqOg1Payload_0_imm",
        "og1_psrc_0": "io_deqOg1Payload_0_psrc_0",
        "og1_psrc_1": "io_deqOg1Payload_0_psrc_1",
    }
    for bank in range(2):
        for bit in range(4):
            schema[f"deq_rfBankRen_{bank}_{bit}"] = (
                f"io_deqDelay_0_bits_rfBankRen_{bank}_{bit}"
            )
    for idx in range(7):
        schema[f"wakeup_pdestCopy_{idx}"] = (
            f"io_wakeupToIQ_0_bits_pdestCopy_{idx}"
        )
        schema[f"wakeup_rfWenCopy_{idx}"] = (
            f"io_wakeupToIQ_0_bits_rfWenCopy_{idx}"
        )
        for dep in range(3):
            schema[f"wakeup_loadDependencyCopy_{idx}_{dep}"] = (
                f"io_wakeupToIQ_0_bits_loadDependencyCopy_{idx}_{dep}"
            )
    return schema


def bind_inputs(dut) -> Bundle:
    """Bind all real inputs; Bundle.bind rejects missing or wrong-direction pins."""
    return Bundle.bind(dut, input_schema(), path="IssueQueueAluMul.inputs")


def bind_outputs(dut) -> Bundle:
    """Bind all real outputs; Bundle.bind rejects missing or wrong-direction pins."""
    return Bundle.bind(dut, output_schema(), path="IssueQueueAluMul.outputs")
