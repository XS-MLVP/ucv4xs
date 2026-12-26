"""Port bindings for the real FltRegionModule DUT.

Every field maps to an exact generated pin name. Missing pins raise immediately
instead of being silently padded with zero.
"""

from toffee import Bundle

DISPATCH_FIELDS = [
    "valid",
    "bits_fuType",
    "bits_opcode",
    "bits_srcType_0",
    "bits_srcType_1",
    "bits_srcType_2",
    "bits_srcState_0",
    "bits_srcState_1",
    "bits_srcState_2",
    "bits_psrc_0",
    "bits_psrc_1",
    "bits_psrc_2",
    "bits_pdest",
    "bits_robIdx_flag",
    "bits_robIdx_value",
    "bits_robIdx_isFormer",
    "bits_uopIdx",
    "bits_chanelIdx",
    "bits_lastUop",
    "bits_gpWen",
    "bits_fpWen",
    "bits_fflagsWen",
    "bits_frm",
    "bits_latency",
    "bits_src12Rev",
    "bits_srcLoadDependency_0_0",
    "bits_srcLoadDependency_0_1",
    "bits_srcLoadDependency_0_2",
    "bits_srcLoadDependency_1_0",
    "bits_srcLoadDependency_1_1",
    "bits_srcLoadDependency_1_2",
    "bits_srcLoadDependency_2_0",
    "bits_srcLoadDependency_2_1",
    "bits_srcLoadDependency_2_2",
]

FLUSH_FIELDS = [
    "in_flush_valid",
    "in_flush_bits_level",
    "in_flush_bits_robIdx_flag",
    "in_flush_bits_robIdx_value",
    "in_flush_bits_robIdx_isFormer",
    "in_flush_bits_ftqIdx_flag",
    "in_flush_bits_ftqIdx_value",
    "in_flush_bits_pc",
    "in_flush_bits_taken",
    "in_flush_bits_isMisPred",
    "in_flush_bits_ftqOffset",
    "in_flush_bits_isRVC",
    "in_flush_bits_target",
    "in_flush_bits_interrupt",
    "in_flush_bits_isFromLoad",
    "in_flush_bits_satpFlush",
]

INT_PRELOAD_FIELDS = [
    "in_fromIntRegion_fpWbNext_2_0_wen",
    "in_fromIntRegion_fpWbNext_2_0_pdest",
    "in_fromIntRegion_fpWbNext_2_0_data",
    "in_fromIntRegion_fpWbNext_6_0_wen",
    "in_fromIntRegion_fpWbNext_6_0_pdest",
    "in_fromIntRegion_fpWbNext_6_0_data",
    "in_fromIntRegion_fpWbNext_7_0_wen",
    "in_fromIntRegion_fpWbNext_7_0_pdest",
    "in_fromIntRegion_fpWbNext_7_0_data",
    "in_fromIntRegion_fpWbNext_8_0_wen",
    "in_fromIntRegion_fpWbNext_8_0_pdest",
    "in_fromIntRegion_fpWbNext_8_0_data",
    "in_fromIntRegion_wakeupFromI2F_wen",
    "in_fromIntRegion_wakeupFromI2F_pdest",
    "in_fromIntRegion_wakeupFromI2F_delay",
    "in_fromIntRegion_busyTableI2F",
    "in_fromCSR_frm",
    "in_fromTop_hartId",
]
for _slot in range(4):
    INT_PRELOAD_FIELDS += [
        f"in_fromIntRegion_fpWbM3Wakeup_{_slot}_wen",
        f"in_fromIntRegion_fpWbM3Wakeup_{_slot}_pdest",
        f"in_fromIntRegion_fpWbM3Wakeup_{_slot}_loadDependency_0",
        f"in_fromIntRegion_fpWbM3Wakeup_{_slot}_loadDependency_1",
        f"in_fromIntRegion_fpWbM3Wakeup_{_slot}_loadDependency_2",
    ]
for _slot in range(7):
    INT_PRELOAD_FIELDS += [
        f"in_fromIntRegion_loadFpWbM4Wakeup_{_slot}_valid",
        f"in_fromIntRegion_loadFpWbM4Wakeup_{_slot}_bits",
    ]

VEC_FIELDS = [
    "in_fromVecRegion_wbNext_0_0_wen",
    "in_fromVecRegion_wbNext_0_0_pdest",
    "in_fromVecRegion_wbNext_0_0_data",
    "in_fromVecRegion_wbM3Wakeup_0_wen",
    "in_fromVecRegion_wbM3Wakeup_0_pdest",
    "in_fromVecRegion_wbM3Wakeup_0_loadDependency_0",
    "in_fromVecRegion_wbM3Wakeup_0_loadDependency_1",
    "in_fromVecRegion_wbM3Wakeup_0_loadDependency_2",
    "in_fromVecRegion_is1RdAddrNext_0_0_0_ren",
    "in_fromVecRegion_is1RdAddrNext_0_0_0_addr",
    "in_fromVecRegion_is1RdAddrNext_0_0_0_robIdx_flag",
    "in_fromVecRegion_is1RdAddrNext_0_0_0_robIdx_value",
    "in_fromVecRegion_is1RdAddrNext_0_0_0_robIdx_isFormer",
    "in_fromVecRegion_is1RdAddrNext_0_0_0_chanelIdx",
    "in_fromVecRegion_is1RdAddrNext_1_0_0_ren",
    "in_fromVecRegion_is1RdAddrNext_1_0_0_addr",
    "in_fromVecRegion_is1RdAddrNext_1_0_0_robIdx_flag",
    "in_fromVecRegion_is1RdAddrNext_1_0_0_robIdx_value",
    "in_fromVecRegion_is1RdAddrNext_1_0_0_robIdx_isFormer",
    "in_fromVecRegion_is1RdAddrNext_1_0_0_chanelIdx",
]

LOADCANCEL_FIELDS = [
    "in_fromMem_ldCancel_0_ld1Cancel",
    "in_fromMem_ldCancel_0_ld2Cancel",
    "in_fromMem_ldCancel_1_ld1Cancel",
    "in_fromMem_ldCancel_1_ld2Cancel",
    "in_fromMem_ldCancel_2_ld1Cancel",
    "in_fromMem_ldCancel_2_ld2Cancel",
]

OUTPUT_PINS = [
    "out_toDispatch_canAccept_0_0",
    "out_toDispatch_canAccept_0_1",
    "out_toDispatch_canAccept_1_0",
    "out_toDispatch_canAccept_1_1",
    "out_toDispatch_canAccept_2_0",
    "out_toDispatch_canAccept_2_1",
    "out_toDispatch_canAccept_3_0",
    "out_toDispatch_canAccept_3_1",
    "out_toDispatch_IQValidNumVec_0",
    "out_toDispatch_IQValidNumVec_1",
    "out_toDispatch_IQValidNumVec_2",
    "out_toDispatch_IQValidNumVec_3",
    "out_toTopDownMod_uopTopDown_uopsIssued",
    "out_toTopDownMod_uopTopDown_uopsIssuedCnt",
    "out_toTopDownMod_uopTopDown_noStoreIssued",
    "out_toIntRegion_busyTableF2I",
    "out_toIntRegion_wakeupF2I_wen",
    "out_toIntRegion_wakeupF2I_pdest",
    "out_toIntRegion_wakeupF2I_loadDependency_0",
    "out_toIntRegion_wakeupF2I_loadDependency_1",
    "out_toIntRegion_wakeupF2I_loadDependency_2",
    "out_gpWbNext_0_0_wen",
    "out_gpWbNext_0_0_pdest",
    "out_gpWbNext_0_0_data",
    "out_toIntRegion_fpExuOut_0_0_valid",
    "out_toIntRegion_fpExuOut_0_0_bits_pdest",
    "out_toIntRegion_fpExuOut_0_0_bits_toFpRf_valid",
    "out_toIntRegion_fpExuOut_0_0_bits_toFpRf_bits",
    "out_toIntRegion_fpExuOut_0_0_bits_toIntRf_valid",
    "out_toIntRegion_fpExuOut_0_0_bits_toIntRf_bits",
    "out_toIntRegion_og0CancelForStd_0",
    "out_toIntRegion_og0CancelForStd_1",
    "out_toIntRegion_og0CancelForStd_2",
    "out_toIntRegion_og0CancelForStd_3",
]
for i in range(4):
    OUTPUT_PINS += [
        f"out_fpWbNext_{i}_0_wen",
        f"out_fpWbNext_{i}_0_pdest",
        f"out_fpWbNext_{i}_0_data",
        f"out_toRob_writeback_{i}_0_valid",
        f"out_toRob_writeback_{i}_0_bits_robIdx_flag",
        f"out_toRob_writeback_{i}_0_bits_robIdx_value",
        f"out_toRob_writeback_{i}_0_bits_robIdx_isFormer",
        f"out_toRob_writeback_{i}_0_bits_fflags",
    ]
for i in range(7):
    OUTPUT_PINS += [
        f"out_fpWb_{i}_wen",
        f"out_fpWb_{i}_pdest",
        f"out_fpWb_{i}_data",
        f"out_toDispatch_wakeUpFp_{i}_wen",
        f"out_toDispatch_wakeUpFp_{i}_pdest",
        f"out_toDispatch_wakeUpFp_{i}_loadDependency_0",
        f"out_toDispatch_wakeUpFp_{i}_loadDependency_1",
        f"out_toDispatch_wakeUpFp_{i}_loadDependency_2",
        f"out_toDispatch_wakeUpFpIs1Lat_{i}",
        f"out_toVecRegion_wbWakeUp_{i}_wen",
        f"out_toVecRegion_wbWakeUp_{i}_pdest",
        f"out_toVecRegion_wbWakeUp_{i}_delay",
        f"out_toVecRegion_wb0_{i}",
    ]
for i in range(14):
    OUTPUT_PINS.append(f"out_toIntRegion_fpRfRdataOut_{i}")
for i in range(2):
    OUTPUT_PINS += [
        f"out_toVecRegion_is2RdDataNext_{i}_0_0_data",
        f"out_toVecRegion_is1RdDataFailNext_{i}_0_0",
    ]


def bind_dispatch(dut, group: int, sub: int):
    prefix = f"in_fromDispatch_uops_{group}_{sub}_"
    schema = {name: prefix + name for name in DISPATCH_FIELDS}
    return Bundle.bind(dut, schema, path=f"dispatch_{group}_{sub}")


def bind_flush(dut):
    return Bundle.bind(dut, {name: name for name in FLUSH_FIELDS}, path="flush")


def bind_int_preload(dut):
    return Bundle.bind(dut, {name: name for name in INT_PRELOAD_FIELDS}, path="int_preload")


def bind_vec(dut):
    return Bundle.bind(dut, {name: name for name in VEC_FIELDS}, path="vec")


def bind_loadcancel(dut):
    return Bundle.bind(dut, {name: name for name in LOADCANCEL_FIELDS}, path="loadcancel")


def bind_outputs(dut):
    pins = {}
    for name in OUTPUT_PINS:
        if not hasattr(dut, name):
            raise AttributeError(f"missing expected output pin: {name}")
        pins[name] = getattr(dut, name)
    return Bundle(**pins)
