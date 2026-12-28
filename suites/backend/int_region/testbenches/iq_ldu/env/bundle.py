"""Explicit Bundle wiring for the generated IssueQueueLdu top-level ports.

Only real Picker attributes are bound here.  Missing or renamed ports fail at
construction time instead of being replaced by zero defaults.
"""

from dataclasses import dataclass

from toffee import Bundle


ENQ_BIT_FIELDS = (
    "isRVC",
    "ftqPtr_flag",
    "ftqPtr_value",
    "ftqOffset",
    "srcType_0",
    "fuType",
    "fuOpType",
    "rfWen",
    "fpWen",
    "vecWen",
    "v0Wen",
    "selImm",
    "imm",
    "vtype_illegal",
    "vtype_vma",
    "vtype_vta",
    "vtype_vsew",
    "vtype_vlmul",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "psrc_0",
    "psrcVl",
    "pdest",
    "storeSetHit",
    "waitSqIdx_first_flag",
    "waitSqIdx_second_flag",
    "waitSqIdx_value",
    "loadWaitBit",
    "loadWaitStrict",
    "ssid",
    "srcState_0",
    "srcLoadDependency_0_0",
    "srcLoadDependency_0_1",
    "srcLoadDependency_0_2",
    "useRegCache_0",
    "regCacheIdx_0",
    "srcStateV0",
    "srcStateVl",
    "lqIdx_flag",
    "lqIdx_value",
    "sqIdx_first_flag",
    "sqIdx_second_flag",
    "sqIdx_value",
)


def _enq_schema(port: int) -> dict[str, str]:
    prefix = f"io_enq_{port}"
    return {
        "valid": f"{prefix}_valid",
        **{field: f"{prefix}_bits_{field}" for field in ENQ_BIT_FIELDS},
    }


def _wakeup_all_schema() -> dict[str, str]:
    schema: dict[str, str] = {
        "wb1_valid": "io_wakeupFromWB_1_valid",
        "wb1_rfWen": "io_wakeupFromWB_1_bits_rfWen",
        "wb1_pdest": "io_wakeupFromWB_1_bits_pdest",
        "wbd1_valid": "io_wakeupFromWBDelayed_1_valid",
        "wbd1_rfWen": "io_wakeupFromWBDelayed_1_bits_rfWen",
        "wbd1_pdest": "io_wakeupFromWBDelayed_1_bits_pdest",
    }
    for port in range(9):
        fields = ["rfWen", "pdest", "rcDest"]
        if port <= 5:
            fields += [
                "loadDependency_0",
                "loadDependency_1",
                "loadDependency_2",
                "is0Lat",
            ]
        for field in fields:
            schema[f"iq{port}_{field}"] = f"io_wakeupFromIQ_{port}_bits_{field}"
            schema[f"iqd{port}_{field}"] = (
                f"io_wakeupFromIQDelayed_{port}_bits_{field}"
            )
    return schema


WAKEUP_ALL_FIELD_NAMES = tuple(_wakeup_all_schema().keys())


@dataclass(frozen=True)
class IssueQueueLduBundles:
    enq0: Bundle
    enq1: Bundle
    flush: Bundle
    responses: Bundle
    wakeup: Bundle
    wakeup_all: Bundle
    mem: Bundle
    cancel: Bundle
    outputs: Bundle


def bind_issuequeueldu_bundles(dut) -> IssueQueueLduBundles:
    """Bind all inputs and outputs used by the independent environment."""
    enq0 = Bundle.bind(dut, _enq_schema(0))
    enq1 = Bundle.bind(dut, _enq_schema(1))
    flush = Bundle.bind(
        dut,
        {
            "valid": "io_flush_valid",
            "level": "io_flush_bits_level",
            "robIdx_flag": "io_flush_bits_robIdx_flag",
            "robIdx_value": "io_flush_bits_robIdx_value",
            "robIdx_isFormer": "io_flush_bits_robIdx_isFormer",
        },
    )
    responses = Bundle.bind(
        dut,
        {
            "og0_failed": "io_og0Resp_0_failed",
            "og0_fuType": "io_og0Resp_0_fuType",
            "og1_failed": "io_og1Resp_0_failed",
            "og1_fuType": "io_og1Resp_0_fuType",
            "sn_finalSuccess": "io_snResp_0_finalSuccess",
            "sn_lqIdx_flag": "io_snResp_0_lqIdx_flag",
            "sn_lqIdx_value": "io_snResp_0_lqIdx_value",
        },
    )
    wakeup = Bundle.bind(
        dut,
        {
            "wb1_valid": "io_wakeupFromWB_1_valid",
            "wb1_rfWen": "io_wakeupFromWB_1_bits_rfWen",
            "wb1_pdest": "io_wakeupFromWB_1_bits_pdest",
            "iq0_rfWen": "io_wakeupFromIQ_0_bits_rfWen",
            "iq0_pdest": "io_wakeupFromIQ_0_bits_pdest",
            "iq0_loadDependency_0": "io_wakeupFromIQ_0_bits_loadDependency_0",
            "iq0_loadDependency_1": "io_wakeupFromIQ_0_bits_loadDependency_1",
            "iq0_loadDependency_2": "io_wakeupFromIQ_0_bits_loadDependency_2",
            "iq0_is0Lat": "io_wakeupFromIQ_0_bits_is0Lat",
            "iq0_rcDest": "io_wakeupFromIQ_0_bits_rcDest",
            "iqd0_rfWen": "io_wakeupFromIQDelayed_0_bits_rfWen",
            "iqd0_pdest": "io_wakeupFromIQDelayed_0_bits_pdest",
            "iqd0_loadDependency_0": "io_wakeupFromIQDelayed_0_bits_loadDependency_0",
            "iqd0_loadDependency_1": "io_wakeupFromIQDelayed_0_bits_loadDependency_1",
            "iqd0_loadDependency_2": "io_wakeupFromIQDelayed_0_bits_loadDependency_2",
            "iqd0_is0Lat": "io_wakeupFromIQDelayed_0_bits_is0Lat",
            "iqd0_rcDest": "io_wakeupFromIQDelayed_0_bits_rcDest",
        },
    )
    wakeup_all = Bundle.bind(dut, _wakeup_all_schema())
    mem = Bundle.bind(
        dut,
        {
            "load_valid": "io_memIO_loadWakeUp_0_valid",
            "load_rfWen": "io_memIO_loadWakeUp_0_bits_rfWen",
            "load_fpWen": "io_memIO_loadWakeUp_0_bits_fpWen",
            "load_pdest": "io_memIO_loadWakeUp_0_bits_pdest",
        },
    )
    cancel = Bundle.bind(
        dut,
        {
            "og0_0": "io_og0Cancel_0",
            "og0_2": "io_og0Cancel_2",
            "og0_4": "io_og0Cancel_4",
            "og0_6": "io_og0Cancel_6",
            "og0_7": "io_og0Cancel_7",
            "og0_8": "io_og0Cancel_8",
            "ld_0": "io_ldCancel_0_ld2Cancel",
            "ld_1": "io_ldCancel_1_ld2Cancel",
            "ld_2": "io_ldCancel_2_ld2Cancel",
            "replaceRCIdx": "io_replaceRCIdx_0",
        },
    )
    outputs = Bundle.bind(
        dut,
        {
            "enq_ready": "io_enq_0_ready",
            "validCnt": "io_validCntDeqVec_0",
            "wakeup_valid": "io_wakeupToIQ_0_valid",
            "wakeup_rfWen": "io_wakeupToIQ_0_bits_rfWen",
            "wakeup_fpWen": "io_wakeupToIQ_0_bits_fpWen",
            "wakeup_pdest": "io_wakeupToIQ_0_bits_pdest",
            "wakeup_rcDest": "io_wakeupToIQ_0_bits_rcDest",
            "wakeup_pdestCopy_0": "io_wakeupToIQ_0_bits_pdestCopy_0",
            "wakeup_pdestCopy_1": "io_wakeupToIQ_0_bits_pdestCopy_1",
            "wakeup_pdestCopy_2": "io_wakeupToIQ_0_bits_pdestCopy_2",
            "wakeup_pdestCopy_3": "io_wakeupToIQ_0_bits_pdestCopy_3",
            "wakeup_pdestCopy_4": "io_wakeupToIQ_0_bits_pdestCopy_4",
            "wakeup_pdestCopy_5": "io_wakeupToIQ_0_bits_pdestCopy_5",
            "wakeup_pdestCopy_6": "io_wakeupToIQ_0_bits_pdestCopy_6",
            "wakeup_rfWenCopy_0": "io_wakeupToIQ_0_bits_rfWenCopy_0",
            "wakeup_rfWenCopy_1": "io_wakeupToIQ_0_bits_rfWenCopy_1",
            "wakeup_rfWenCopy_2": "io_wakeupToIQ_0_bits_rfWenCopy_2",
            "wakeup_rfWenCopy_3": "io_wakeupToIQ_0_bits_rfWenCopy_3",
            "wakeup_rfWenCopy_4": "io_wakeupToIQ_0_bits_rfWenCopy_4",
            "wakeup_rfWenCopy_5": "io_wakeupToIQ_0_bits_rfWenCopy_5",
            "wakeup_rfWenCopy_6": "io_wakeupToIQ_0_bits_rfWenCopy_6",
            "wakeup_fpWenCopy_5": "io_wakeupToIQ_0_bits_fpWenCopy_5",
            "wakeup_fpWenCopy_6": "io_wakeupToIQ_0_bits_fpWenCopy_6",
            "deq_valid": "io_deqDelay_0_valid",
            "deq_rcIdx": "io_deqDelay_0_bits_rcIdx_0",
            "deq_fuType": "io_deqDelay_0_bits_fuType",
            "deq_robIdx_flag": "io_deqDelay_0_bits_robIdx_flag",
            "deq_robIdx_value": "io_deqDelay_0_bits_robIdx_value",
            "deq_robIdx_isFormer": "io_deqDelay_0_bits_robIdx_isFormer",
            "deq_chanelIdx": "io_deqDelay_0_bits_chanelIdx",
            "deq_rfBankRen_0": "io_deqDelay_0_bits_rfBankRen_0_0",
            "deq_rfBankRen_1": "io_deqDelay_0_bits_rfBankRen_0_1",
            "deq_rfBankRen_2": "io_deqDelay_0_bits_rfBankRen_0_2",
            "deq_rfBankRen_3": "io_deqDelay_0_bits_rfBankRen_0_3",
            "deq_v0Ren": "io_deqDelay_0_bits_v0Ren",
            "deq_vlRen": "io_deqDelay_0_bits_vlRen",
            "deq_rfWen": "io_deqDelay_0_bits_rfWen",
            "deq_fpWen": "io_deqDelay_0_bits_fpWen",
            "deq_vecWen": "io_deqDelay_0_bits_vecWen",
            "deq_v0Wen": "io_deqDelay_0_bits_v0Wen",
            "deq_pdest": "io_deqDelay_0_bits_pdest",
            "deq_ftqIdx_flag": "io_deqDelay_0_bits_ftqIdx_flag",
            "deq_ftqIdx_value": "io_deqDelay_0_bits_ftqIdx_value",
            "deq_ftqOffset": "io_deqDelay_0_bits_ftqOffset",
            "deq_dataSource": "io_deqDelay_0_bits_dataSources_0_value",
            "deq_exuSource": "io_deqDelay_0_bits_exuSources_0_value",
            "deq_loadDependency_0": "io_deqDelay_0_bits_loadDependency_0",
            "deq_loadDependency_1": "io_deqDelay_0_bits_loadDependency_1",
            "deq_loadDependency_2": "io_deqDelay_0_bits_loadDependency_2",
            "og1_isRVC": "io_deqOg1Payload_0_isRVC",
            "og1_fuOpType": "io_deqOg1Payload_0_fuOpType",
            "og1_selImm": "io_deqOg1Payload_0_selImm",
            "og1_imm": "io_deqOg1Payload_0_imm",
            "og1_vtype_illegal": "io_deqOg1Payload_0_vtype_illegal",
            "og1_vtype_vma": "io_deqOg1Payload_0_vtype_vma",
            "og1_vtype_vta": "io_deqOg1Payload_0_vtype_vta",
            "og1_vtype_vsew": "io_deqOg1Payload_0_vtype_vsew",
            "og1_vtype_vlmul": "io_deqOg1Payload_0_vtype_vlmul",
            "og1_psrc_0": "io_deqOg1Payload_0_psrc_0",
            "og1_psrcV0": "io_deqOg1Payload_0_psrcV0",
            "og1_psrcVl": "io_deqOg1Payload_0_psrcVl",
            "og1_storeSetHit": "io_deqOg1Payload_0_storeSetHit",
            "og1_waitSqIdx_first_flag": "io_deqOg1Payload_0_waitSqIdx_first_flag",
            "og1_waitSqIdx_second_flag": "io_deqOg1Payload_0_waitSqIdx_second_flag",
            "og1_waitSqIdx_value": "io_deqOg1Payload_0_waitSqIdx_value",
            "og1_loadWaitBit": "io_deqOg1Payload_0_loadWaitBit",
            "og1_loadWaitStrict": "io_deqOg1Payload_0_loadWaitStrict",
            "og1_ssid": "io_deqOg1Payload_0_ssid",
            "og1_lqIdx_flag": "io_deqOg1Payload_0_lqIdx_flag",
            "og1_lqIdx_value": "io_deqOg1Payload_0_lqIdx_value",
            "og1_sqIdx_first_flag": "io_deqOg1Payload_0_sqIdx_first_flag",
            "og1_sqIdx_second_flag": "io_deqOg1Payload_0_sqIdx_second_flag",
            "og1_sqIdx_value": "io_deqOg1Payload_0_sqIdx_value",
        },
    )
    return IssueQueueLduBundles(
        enq0=enq0,
        enq1=enq1,
        flush=flush,
        responses=responses,
        wakeup=wakeup,
        wakeup_all=wakeup_all,
        mem=mem,
        cancel=cancel,
        outputs=outputs,
    )
