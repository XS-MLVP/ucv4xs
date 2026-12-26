"""Functional coverage model for the DeqModule Toffee UT project.

Sources:
- Behavior groups, requirements, checkpoints: ut_project/docs/spec/design/DeqModule.md
- Scenarios, completion obligations, functional coverage plan:
  ut_project/docs/spec/verification/DeqModule.md

All formal groups below use only top-level DUT pins.  G-RESET uses the passive
signal-bind path (RisingEdge(clock) + fields); the other formal groups use the
Monitor snapshot path via sample_formal_snapshot().  Every CoverPointDef
description keeps its exact checkpoint ID (C-*) for batch checks and
traceability.  The auxiliary diagnostic group is instantiated with
capture=False and is never part of formal functional coverage.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Execution, RisingEdge


RAW_PIN_SPECS = {
    "reset": "reset",
    # rdata lane 0
    "rdata0_vaddr": "io_rdataDataEntries_0_vaddr",
    "rdata0_paddrHigh": "io_rdataDataEntries_0_paddrHigh",
    "rdata0_byteMask": "io_rdataDataEntries_0_byteMask",
    "rdata0_memoryType": "io_rdataDataEntries_0_memoryType",
    "rdata0_cboType": "io_rdataDataEntries_0_cboType",
    "rdata0_isHyper": "io_rdataDataEntries_0_isHyper",
    "rdata0_dataValid": "io_rdataCtrlEntries_0_dataValid",
    "rdata0_addrValid": "io_rdataCtrlEntries_0_addrValid",
    "rdata0_vecInactive": "io_rdataCtrlEntries_0_vecInactive",
    "rdata0_cross16Byte": "io_rdataCtrlEntries_0_cross16Byte",
    "rdata0_hasException": "io_rdataCtrlEntries_0_hasException",
    "rdata0_committed": "io_rdataCtrlEntries_0_committed",
    "rdata0_isCbo": "io_rdataCtrlEntries_0_isCbo",
    # rdata lane 1
    "rdata1_vaddr": "io_rdataDataEntries_1_vaddr",
    "rdata1_paddrHigh": "io_rdataDataEntries_1_paddrHigh",
    "rdata1_byteMask": "io_rdataDataEntries_1_byteMask",
    "rdata1_memoryType": "io_rdataDataEntries_1_memoryType",
    "rdata1_cboType": "io_rdataDataEntries_1_cboType",
    "rdata1_vecInactive": "io_rdataCtrlEntries_1_vecInactive",
    "rdata1_cross16Byte": "io_rdataCtrlEntries_1_cross16Byte",
    "rdata1_committed": "io_rdataCtrlEntries_1_committed",
    "rdata1_isCbo": "io_rdataCtrlEntries_1_isCbo",
    # deq side
    "deq0_vecInactive": "io_deqCtrlEntries_0_vecInactive",
    "deq0_committed": "io_deqCtrlEntries_0_committed",
    "deq0_handleFinish": "io_deqCtrlEntries_0_handleFinish",
    "deq0_isCbo": "io_deqCtrlEntries_0_isCbo",
    "deq0_memoryType": "io_deqDataEntries_0_memoryType",
    "deq1_vecInactive": "io_deqCtrlEntries_1_vecInactive",
    "deq1_committed": "io_deqCtrlEntries_1_committed",
    "deq1_handleFinish": "io_deqCtrlEntries_1_handleFinish",
    "deq1_isCbo": "io_deqCtrlEntries_1_isCbo",
    "deq1_memoryType": "io_deqDataEntries_1_memoryType",
    # UncacheBuffer interface
    "uncache_req_ready": "io_toUncacheBuffer_req_ready",
    "uncache_req_valid": "io_toUncacheBuffer_req_valid",
    "uncache_req_robIdx_flag": "io_toUncacheBuffer_req_bits_robIdx_flag",
    "uncache_req_robIdx_value": "io_toUncacheBuffer_req_bits_robIdx_value",
    "uncache_req_robIdx_isFormer": "io_toUncacheBuffer_req_bits_robIdx_isFormer",
    "uncache_req_addr": "io_toUncacheBuffer_req_bits_addr",
    "uncache_req_vaddr": "io_toUncacheBuffer_req_bits_vaddr",
    "uncache_req_data": "io_toUncacheBuffer_req_bits_data",
    "uncache_req_mask": "io_toUncacheBuffer_req_bits_mask",
    "uncache_req_id": "io_toUncacheBuffer_req_bits_id",
    "uncache_req_nc": "io_toUncacheBuffer_req_bits_nc",
    "uncache_req_memBackTypeMM": "io_toUncacheBuffer_req_bits_memBackTypeMM",
    "uncache_idResp_valid": "io_toUncacheBuffer_idResp_valid",
    "uncache_idResp_is2lq": "io_toUncacheBuffer_idResp_bits_is2lq",
    "uncache_resp_valid": "io_toUncacheBuffer_resp_valid",
    # DCache interface
    "dcache_req_ready": "io_toDCache_req_ready",
    "dcache_req_valid": "io_toDCache_req_valid",
    "dcache_req_opcode": "io_toDCache_req_bits_opcode",
    "dcache_req_address": "io_toDCache_req_bits_address",
    "dcache_resp_ready": "io_toDCache_resp_ready",
    "dcache_resp_valid": "io_toDCache_resp_valid",
    "dcache_resp_denied": "io_toDCache_resp_bits_denied",
    "dcache_resp_corrupt": "io_toDCache_resp_bits_corrupt",
    "mmio_busy": "io_toRob_mmioBusy",
    # Sbuffer interface
    "sbuf_req0_ready": "io_writeToSbuffer_req_0_ready",
    "sbuf_req0_valid": "io_writeToSbuffer_req_0_valid",
    "sbuf_req0_wline": "io_writeToSbuffer_req_0_bits_wline",
    "sbuf_req1_ready": "io_writeToSbuffer_req_1_ready",
    "sbuf_req1_valid": "io_writeToSbuffer_req_1_valid",
    "sbuf_req1_wline": "io_writeToSbuffer_req_1_bits_wline",
    # writeBack / exceptionInfo
    "writeback_ready": "io_writeBack_ready",
    "writeback_valid": "io_writeBack_valid",
    "writeback_robIdx_flag": "io_writeBack_bits_robIdx_flag",
    "writeback_robIdx_value": "io_writeBack_bits_robIdx_value",
    "writeback_robIdx_isFormer": "io_writeBack_bits_robIdx_isFormer",
    "writeback_exc19": "io_writeBack_bits_exceptionVec_19",
    "writeback_exc7": "io_writeBack_bits_exceptionVec_7",
    "writeback_debug_mmio": "io_writeBack_bits_debugInfo_isMMIO",
    "writeback_debug_ncio": "io_writeBack_bits_debugInfo_isNCIO",
    "exception_valid": "io_exceptionInfo_valid",
    "exception_robIdx_flag": "io_exceptionInfo_bits_robIdx_flag",
    "exception_robIdx_value": "io_exceptionInfo_bits_robIdx_value",
    "exception_robIdx_isFormer": "io_exceptionInfo_bits_robIdx_isFormer",
    "exception_exc19": "io_exceptionInfo_bits_exceptionVec_19",
    "exception_exc7": "io_exceptionInfo_bits_exceptionVec_7",
    "exception_vaddr": "io_exceptionInfo_bits_vaddr",
    "exception_isHyper": "io_exceptionInfo_bits_isHyper",
    # Sbuffer control / pointers / counts
    "sbuf_flush": "io_sbufferCtrl_req_flush",
    "sbuf_forcewrite": "io_sbufferCtrl_req_forceWrite",
    "sbuf_resp_empty": "io_sbufferCtrl_resp_empty",
    "deq_ptrnext0_first": "io_deqPtrExtNext_0_first_flag",
    "deq_ptrnext0_second": "io_deqPtrExtNext_0_second_flag",
    "deq_ptrnext0_value": "io_deqPtrExtNext_0_value",
    "deq_ptrnext1_first": "io_deqPtrExtNext_1_first_flag",
    "deq_ptrnext1_second": "io_deqPtrExtNext_1_second_flag",
    "deq_ptrnext1_value": "io_deqPtrExtNext_1_value",
    "rdata_move_cnt": "io_rdataPtrMoveCnt",
    "sq_deq_cnt": "io_sqDeqCnt",
    "rdata_ptrext0_first": "io_rdataPtrExt_0_first_flag",
    "rdata_ptrext0_second": "io_rdataPtrExt_0_second_flag",
    "rdata_ptrext0_value": "io_rdataPtrExt_0_value",
    "deq_ptrext0_first": "io_deqPtrExt_0_first_flag",
    "deq_ptrext0_second": "io_deqPtrExt_0_second_flag",
    "deq_ptrext0_value": "io_deqPtrExt_0_value",
    "deq_ptrext1_first": "io_deqPtrExt_1_first_flag",
    "deq_ptrext1_second": "io_deqPtrExt_1_second_flag",
    "deq_ptrext1_value": "io_deqPtrExt_1_value",
    "validCnt": "io_validCnt",
    "headrob_flag": "io_fromVirtualStoreQueue_headRobIdx_flag",
    "headrob_value": "io_fromVirtualStoreQueue_headRobIdx_value",
    "headrob_isFormer": "io_fromVirtualStoreQueue_headRobIdx_isFormer",
    "uq_ready": "io_fromUnalignQueue_ready",
    "uq_valid": "io_fromUnalignQueue_valid",
    "uq_paddr": "io_fromUnalignQueue_bits_paddr",
    "uq_sqidx_first": "io_fromUnalignQueue_bits_sqIdx_first_flag",
    "uq_sqidx_second": "io_fromUnalignQueue_bits_sqIdx_second_flag",
    "uq_sqidx_value": "io_fromUnalignQueue_bits_sqIdx_value",
}


def _read_pin(pin):
    """Read one XData pin as an integer without changing pins or clocks."""
    for method in ("AsInt64", "AsInt32"):
        getter = getattr(pin, method, None)
        if callable(getter):
            try:
                return int(getter())
            except Exception:
                pass
    value = getattr(pin, "value", pin)
    return int(value)


def capture_raw_snapshot(dut):
    """Capture top-level DUT pins into a plain raw snapshot mapping."""
    return {key: _read_pin(getattr(dut, attr)) for key, attr in RAW_PIN_SPECS.items()}


def _mask(value, bits):
    return int(value) & ((1 << bits) - 1)


def _ptr_byte(first, second, value):
    return ((int(first) & 1) << 7) | ((int(second) & 1) << 6) | (int(value) & 0x3F)


def _ptr_class(byte):
    if byte == 0x00:
        return "0x00"
    if byte == 0x3F:
        return "0x3F"
    if byte == 0x40:
        return "0x40"
    if byte == 0xFF:
        return "0xFF"
    return "other"


def _is_cacheable(memory_type):
    return (int(memory_type) & 0x3) == 0


def _is_nc(memory_type):
    return bool(int(memory_type) & 0x1) and not bool(int(memory_type) & 0x2)


def _deq_gate(committed, handle_finish, is_cbo, vec_inactive, memory_type):
    uses = _is_cacheable(memory_type) and not is_cbo and not vec_inactive
    if not committed:
        return "blocked_uncommitted"
    if uses:
        return "uses_credit"
    if handle_finish:
        return "finish_release"
    if vec_inactive:
        return "inactive_release"
    if is_cbo:
        return "blocked_cbo"
    return "blocked_no_release"


def _sbuf0_gate(r):
    mt0 = r["rdata0_memoryType"]
    if not r["rdata0_committed"]:
        return "gate_committed"
    if not _is_cacheable(mt0):
        return "gate_memtype"
    if r["rdata0_vecInactive"]:
        return "gate_vecInactive"
    if r["rdata0_isCbo"]:
        return "gate_isCbo"
    if r["rdata0_cross16Byte"]:
        return "cross16_split"
    return "store_enabled"


def derive_snapshot(raw):
    """Derive semantic coverage fields from top-level pin values.

    Pure function of observed top-level inputs/outputs; it never reads DUT
    internal state.  The caller (later env Monitor) must invoke this after
    the independent comparator accepted the same-cycle snapshot.
    """
    d = dict(raw)
    for key in RAW_PIN_SPECS:
        d.setdefault(key, 0)
    r = {key: int(d[key]) for key in RAW_PIN_SPECS}

    v0 = bool(r["sbuf_req0_valid"])
    v1 = bool(r["sbuf_req1_valid"])
    r0 = bool(r["sbuf_req0_ready"])
    r1 = bool(r["sbuf_req1_ready"])
    wb_valid = bool(r["writeback_valid"])
    wb_ready = bool(r["writeback_ready"])
    busy = bool(r["mmio_busy"])
    flush = bool(r["sbuf_flush"])
    ureq = bool(r["uncache_req_valid"])
    dreq = bool(r["dcache_req_valid"])
    dresp_ready = bool(r["dcache_resp_ready"])
    idresp = bool(r["uncache_idResp_valid"])
    idresp_is2lq = bool(r["uncache_idResp_is2lq"])
    uresp = bool(r["uncache_resp_valid"])

    d["sbuf_occupancy"] = "two" if (v0 and v1) else ("one" if (v0 or v1) else "empty")
    if not r0 and not r1:
        d["sbuf_ready_sym"] = "all0"
    elif r0 and r1:
        d["sbuf_ready_sym"] = "all1"
    elif r0:
        d["sbuf_ready_sym"] = "only0"
    else:
        d["sbuf_ready_sym"] = "only1"
    f0 = v0 and r0
    f1 = v1 and r1
    d["sbuf_fire"] = "both" if (f0 and f1) else ("port0" if f0 else ("port1" if f1 else "none"))

    if ureq:
        d["visible_state"] = "uncache_req"
    elif dreq:
        d["visible_state"] = "cbo_dcache_req"
    elif dresp_ready:
        d["visible_state"] = "cbo_dcache_resp"
    elif wb_valid:
        d["visible_state"] = "writeback"
    elif flush:
        d["visible_state"] = "cbo_flush"
    elif busy:
        d["visible_state"] = "uncache_wait"
    elif v0 and v1:
        d["visible_state"] = "sbuf_two"
    elif v0 or v1:
        d["visible_state"] = "sbuf_one"
    else:
        d["visible_state"] = "idle"

    d["lane0_offset"] = r["rdata0_vaddr"] & 0xF
    mask0 = _mask(r["rdata0_byteMask"], 16)
    if mask0 == 0xFFFF:
        d["lane0_mask_class"] = "full"
    elif mask0 == 0x00FF:
        d["lane0_mask_class"] = "low_half"
    elif mask0 == 0xFF00:
        d["lane0_mask_class"] = "high_half"
    elif mask0 and (mask0 & (mask0 - 1)) == 0:
        d["lane0_mask_class"] = "single_byte"
    elif mask0:
        d["lane0_mask_class"] = "partial_sparse"
    else:
        d["lane0_mask_class"] = "zero"

    d["sbuf0_gate_class"] = _sbuf0_gate(r)
    if d["sbuf0_gate_class"] == "store_enabled":
        if r["rdata0_hasException"]:
            d["cacheable_gate_ignored_class"] = "hasException_ignored"
        elif not r["rdata0_dataValid"] and not r["rdata0_addrValid"]:
            d["cacheable_gate_ignored_class"] = "both_invalid_ignored"
        elif not r["rdata0_dataValid"]:
            d["cacheable_gate_ignored_class"] = "dataValid0_ignored"
        elif not r["rdata0_addrValid"]:
            d["cacheable_gate_ignored_class"] = "addrValid0_ignored"
        else:
            d["cacheable_gate_ignored_class"] = "all_valid"
    else:
        d["cacheable_gate_ignored_class"] = "not_applicable"

    l0_enabled = (
        _is_cacheable(r["rdata0_memoryType"]) and bool(r["rdata0_committed"])
        and not r["rdata0_vecInactive"] and not r["rdata0_isCbo"]
    )
    l1_normal = (
        _is_cacheable(r["rdata1_memoryType"]) and bool(r["rdata1_committed"])
        and not r["rdata1_vecInactive"] and not r["rdata1_isCbo"]
    )
    unalign_stall1 = bool(r["rdata1_cross16Byte"]) and not bool(r["rdata0_cross16Byte"])
    if unalign_stall1:
        d["lane1_mode_class"] = "blocked_unalignStall"
    elif r["rdata0_cross16Byte"] and l0_enabled:
        d["lane1_mode_class"] = "split_second_segment"
    elif l1_normal and l0_enabled:
        d["lane1_mode_class"] = "normal_pair"
    elif l1_normal and not l0_enabled:
        d["lane1_mode_class"] = "blocked_by_lane0"
    elif not r["rdata1_committed"]:
        d["lane1_mode_class"] = "lane1_uncommitted"
    else:
        d["lane1_mode_class"] = "lane1_not_normal"

    ptr0 = _ptr_byte(r["rdata_ptrext0_first"], r["rdata_ptrext0_second"], r["rdata_ptrext0_value"])
    uq_ptr = _ptr_byte(r["uq_sqidx_first"], r["uq_sqidx_second"], r["uq_sqidx_value"])
    same_value = (r["rdata_ptrext0_value"] & 0x3F) == (r["uq_sqidx_value"] & 0x3F)
    same_flags = (
        (r["rdata_ptrext0_first"] & 1) == (r["uq_sqidx_first"] & 1)
        and (r["rdata_ptrext0_second"] & 1) == (r["uq_sqidx_second"] & 1)
    )
    if ptr0 == uq_ptr:
        d["uq_identity_class"] = "full_match"
    elif same_value:
        d["uq_identity_class"] = "flag_mismatch"
    elif same_flags:
        d["uq_identity_class"] = "value_mismatch"
    else:
        d["uq_identity_class"] = "both_mismatch"

    if not r["rdata0_cross16Byte"]:
        d["split_class"] = "not_split"
    elif ptr0 == uq_ptr and r["uq_valid"]:
        d["split_class"] = "cross_page_uq_match"
    elif ptr0 == uq_ptr and not r["uq_valid"]:
        d["split_class"] = "uq_match_valid0_fallback"
    elif same_value:
        d["split_class"] = "uq_flag_mismatch_fallback"
    elif same_flags:
        d["split_class"] = "uq_value_mismatch_fallback"
    else:
        d["split_class"] = "same_page_default_fallback"

    if ptr0 == uq_ptr and r["uq_valid"]:
        d["lane1_uq_class"] = "replace_paddr"
    elif ptr0 == uq_ptr and not r["uq_valid"]:
        d["lane1_uq_class"] = "match_valid0_no_replace"
    elif same_value:
        d["lane1_uq_class"] = "flags_mismatch_no_replace"
    else:
        d["lane1_uq_class"] = "mismatch_no_replace"

    g0 = _deq_gate(
        bool(r["deq0_committed"]), bool(r["deq0_handleFinish"]),
        bool(r["deq0_isCbo"]), bool(r["deq0_vecInactive"]), r["deq0_memoryType"],
    )
    g1 = _deq_gate(
        bool(r["deq1_committed"]), bool(r["deq1_handleFinish"]),
        bool(r["deq1_isCbo"]), bool(r["deq1_vecInactive"]), r["deq1_memoryType"],
    )
    d["deq0_gate"] = g0
    d["deq1_gate"] = g1
    d["deq_pair_class"] = g0 + "+" + g1
    d["deq_ptr0_class"] = _ptr_class(_ptr_byte(r["deq_ptrext0_first"], r["deq_ptrext0_second"], r["deq_ptrext0_value"]))
    d["deq_ptr1_class"] = _ptr_class(_ptr_byte(r["deq_ptrext1_first"], r["deq_ptrext1_second"], r["deq_ptrext1_value"]))
    d["rdata_ptr0_class"] = _ptr_class(ptr0)

    if not idresp:
        d["nc_idresp_class"] = "no_idresp"
    elif idresp_is2lq:
        d["nc_idresp_class"] = "is2lq1"
    else:
        d["nc_idresp_class"] = "is2lq0"

    if not wb_valid:
        d["writeback_handshake"] = "not_valid"
    elif wb_ready:
        d["writeback_handshake"] = "valid_ready"
    else:
        d["writeback_handshake"] = "valid_not_ready"

    vi0 = bool(r["rdata0_vecInactive"])
    vi1 = bool(r["rdata1_vecInactive"])
    d["vecinactive_class"] = "both" if (vi0 and vi1) else ("lane0_only" if vi0 else ("lane1_only" if vi1 else "none"))
    d["sbuf_req_presence"] = "both" if (v0 and v1) else ("lane0_only" if v0 else ("lane1_only" if v1 else "none"))

    if idresp and busy and not wb_valid and not ureq and not dreq and not flush:
        d["move_source_class"] = "nc_complete_is2lq0" if not idresp_is2lq else "nc_idresp_is2lq1"
    elif wb_valid and wb_ready:
        d["move_source_class"] = "writeback_fire"
    elif wb_valid:
        d["move_source_class"] = "writeback_wait"
    elif vi0 or vi1:
        d["move_source_class"] = "vecinactive_prefix"
    elif v0 or v1:
        d["move_source_class"] = "sbuf_req_visible"
    else:
        d["move_source_class"] = "idle"

    # Uncache / MMIO observable classes
    mt0 = r["rdata0_memoryType"]
    if _is_cacheable(mt0):
        d["uncache_gate_class"] = "gate_memtype_cacheable"
    elif r["rdata0_isCbo"]:
        d["uncache_gate_class"] = "gate_isCbo"
    elif not (r["rdata0_dataValid"] and r["rdata0_addrValid"]):
        d["uncache_gate_class"] = "gate_data_addr_valid"
    elif r["rdata0_hasException"]:
        d["uncache_gate_class"] = "gate_hasException"
    elif not r["rdata0_committed"]:
        d["uncache_gate_class"] = "gate_committed"
    elif _is_nc(mt0):
        d["uncache_gate_class"] = "entry_ok_nc"
    else:
        d["uncache_gate_class"] = "entry_ok_mmio"

    d["uncache_id_msb"] = (r["uncache_req_id"] >> 6) & 1
    d["uncache_vaddr_half"] = (r["rdata0_vaddr"] >> 3) & 1
    if ureq and not r["uncache_req_ready"]:
        d["uncache_req_handshake"] = "stalled"
    elif ureq and r["uncache_req_ready"]:
        d["uncache_req_handshake"] = "fire"
    else:
        d["uncache_req_handshake"] = "idle"
    if not busy:
        d["uncache_state_class"] = "idle"
    elif ureq:
        d["uncache_state_class"] = "state1_req"
    elif wb_valid:
        d["uncache_state_class"] = "state4_writeback"
    else:
        d["uncache_state_class"] = "wait_state2_or_state3"

    if not idresp:
        d["idresp_context"] = "no_idresp"
    elif busy and not ureq and not wb_valid and not dreq and not flush:
        d["idresp_context"] = "state2_wait"
    elif ureq:
        d["idresp_context"] = "stray_state1"
    elif wb_valid:
        d["idresp_context"] = "stray_state4"
    elif not busy:
        d["idresp_context"] = "stray_idle"
    else:
        d["idresp_context"] = "other_stray"

    if not uresp:
        d["uncache_resp_context"] = "no_resp"
    elif busy and not ureq and not wb_valid and not dreq and not flush:
        d["uncache_resp_context"] = "state3_wait"
    elif ureq:
        d["uncache_resp_context"] = "stray_req"
    elif wb_valid:
        d["uncache_resp_context"] = "stray_writeback"
    elif not busy:
        d["uncache_resp_context"] = "stray_idle"
    else:
        d["uncache_resp_context"] = "stray_other"

    # CBO observable classes
    cbo_type = r["rdata0_cboType"] & 0x3
    d["cbo_type"] = cbo_type
    if not r["rdata0_isCbo"]:
        d["cbo_entry_class"] = "gate_isCbo"
    elif not (r["rdata0_dataValid"] and r["rdata0_addrValid"]):
        d["cbo_entry_class"] = "gate_data_addr_valid"
    elif r["rdata0_hasException"]:
        d["cbo_entry_class"] = "gate_hasException"
    elif not r["rdata0_committed"]:
        d["cbo_entry_class"] = "gate_committed"
    elif cbo_type == 3:
        d["cbo_entry_class"] = "entry_ok_zero"
    else:
        d["cbo_entry_class"] = "entry_ok_nonzero"

    if v0 and r["sbuf_req0_wline"]:
        d["cbo_state_class"] = "zero_wline_visible"
    elif flush:
        d["cbo_state_class"] = "flush_visible"
    elif dreq:
        d["cbo_state_class"] = "dcache_req_visible"
    elif dresp_ready:
        d["cbo_state_class"] = "dcache_resp_ready_visible"
    elif wb_valid and not busy:
        d["cbo_state_class"] = "writeback_visible"
    elif not any((ureq, dreq, dresp_ready, wb_valid, flush, v0, v1, busy)):
        d["cbo_state_class"] = "idle"
    else:
        d["cbo_state_class"] = "other"
    if dreq and not r["dcache_req_ready"]:
        d["dcache_req_handshake"] = "stalled"
    elif dreq and r["dcache_req_ready"]:
        d["dcache_req_handshake"] = "fire"
    else:
        d["dcache_req_handshake"] = "idle"
    opcode = r["dcache_req_opcode"] & 0x7
    d["dcache_opcode_class"] = "high_bit_set" if (opcode & 0x4) else str(opcode)
    if not r["dcache_resp_valid"]:
        d["dcache_resp_context"] = "none"
    elif dresp_ready:
        d["dcache_resp_context"] = "state4_resp"
    else:
        d["dcache_resp_context"] = "stray_resp"
    if not r["dcache_resp_valid"]:
        d["cbo_error_resp_class"] = "no_resp"
    elif r["dcache_resp_corrupt"] and r["dcache_resp_denied"]:
        d["cbo_error_resp_class"] = "both"
    elif r["dcache_resp_corrupt"]:
        d["cbo_error_resp_class"] = "corrupt"
    elif r["dcache_resp_denied"]:
        d["cbo_error_resp_class"] = "denied"
    else:
        d["cbo_error_resp_class"] = "resp_no_error"
    if flush:
        if not r["sbuf_resp_empty"]:
            d["cbo_wait_class"] = "flush_wait_empty_resp"
        elif v0 or v1:
            d["cbo_wait_class"] = "flush_wait_queue"
        else:
            d["cbo_wait_class"] = "flush_ready"
    elif dreq and not r["dcache_req_ready"]:
        d["cbo_wait_class"] = "dcache_req_stalled"
    elif dresp_ready and not r["dcache_resp_valid"]:
        d["cbo_wait_class"] = "dcache_resp_wait"
    elif wb_valid and not wb_ready:
        d["cbo_wait_class"] = "writeback_stalled"
    elif wb_valid and wb_ready:
        d["cbo_wait_class"] = "writeback_ready"
    else:
        d["cbo_wait_class"] = "other"
    vc = r["validCnt"]
    fw = bool(r["sbuf_forcewrite"])
    if vc > 59:
        d["forcewrite_hysteresis_class"] = "assert_region"
    elif vc <= 54:
        d["forcewrite_hysteresis_class"] = "clear_region"
    elif fw:
        d["forcewrite_hysteresis_class"] = "hold_region_high"
    else:
        d["forcewrite_hysteresis_class"] = "hold_region_low"

    # WB / exception observable classes
    if not wb_valid:
        d["writeback_source"] = "no_writeback"
    elif busy:
        d["writeback_source"] = "from_uncache_mmio"
    else:
        d["writeback_source"] = "from_cbo"
    if not wb_valid:
        d["wb_debug_on_valid"] = "no_writeback"
    elif r["writeback_debug_mmio"]:
        d["wb_debug_on_valid"] = "isMMIO"
    elif r["writeback_debug_ncio"]:
        d["wb_debug_on_valid"] = "isNCIO"
    else:
        d["wb_debug_on_valid"] = "none"
    if not wb_valid:
        d["wb_exc_output_class"] = "no_writeback"
    elif r["writeback_exc19"] and r["writeback_exc7"]:
        d["wb_exc_output_class"] = "both"
    elif r["writeback_exc19"]:
        d["wb_exc_output_class"] = "vec19_hw"
    elif r["writeback_exc7"]:
        d["wb_exc_output_class"] = "vec7_access"
    else:
        d["wb_exc_output_class"] = "none"
    if not r["exception_valid"]:
        d["wb_exception_exc_class"] = "no_exception_info"
    elif r["exception_exc19"] and r["exception_exc7"]:
        d["wb_exception_exc_class"] = "both"
    elif r["exception_exc19"]:
        d["wb_exception_exc_class"] = "vec19_hw"
    elif r["exception_exc7"]:
        d["wb_exception_exc_class"] = "vec7_access"
    else:
        d["wb_exception_exc_class"] = "none"
    d["vaddr_zero_ext_class"] = "zero_extended" if ((r["exception_vaddr"] >> 50) & 0x3FFF) == 0 else "high_nonzero"
    d["exception_consistency_class"] = "aligned_valid" if bool(r["exception_valid"]) == wb_valid else "mismatch_valid"
    d["state3_cbo4_overlap"] = "overlap" if (busy and dresp_ready) else "no_overlap"

    # IDLE / domain classes
    if ureq:
        d["idle_path_class"] = "uncache_req"
    elif dreq:
        d["idle_path_class"] = "dcache_req"
    elif flush:
        d["idle_path_class"] = "cbo_flush"
    elif v0 or v1:
        d["idle_path_class"] = "sbuf_req"
    elif wb_valid:
        d["idle_path_class"] = "writeback"
    elif r["uq_ready"]:
        d["idle_path_class"] = "uq_ready"
    elif r["sq_deq_cnt"] != 0:
        d["idle_path_class"] = "deq_count"
    elif r["rdata_move_cnt"] != 0:
        d["idle_path_class"] = "rdata_move"
    else:
        d["idle_path_class"] = "all_inactive"
    if idresp and not (busy and not ureq and not wb_valid and not dreq and not flush):
        d["stray_handshake_class"] = "stray_idresp"
    elif uresp and (busy and not ureq and not wb_valid and not dreq and not flush):
        d["stray_handshake_class"] = "uncache_resp_window"
    elif uresp:
        d["stray_handshake_class"] = "stray_uncache_resp"
    elif r["dcache_resp_valid"] and not dresp_ready:
        d["stray_handshake_class"] = "stray_dcache_resp"
    elif (not ureq) and r["uncache_req_ready"] and not busy:
        d["stray_handshake_class"] = "idle_uncache_ready"
    elif r["dcache_req_ready"] and not dreq:
        d["stray_handshake_class"] = "idle_dcache_ready"
    elif (r0 or r1) and not (v0 or v1):
        d["stray_handshake_class"] = "idle_sbuf_ready"
    else:
        d["stray_handshake_class"] = "none"
    vi_exc = (bool(r["rdata0_vecInactive"]), bool(r["rdata0_hasException"]))
    if vi_exc == (True, True):
        d["vecinactive_has_exception_class"] = "both_overlap"
    elif vi_exc[0]:
        d["vecinactive_has_exception_class"] = "vecInactive_only"
    elif vi_exc[1]:
        d["vecinactive_has_exception_class"] = "hasException_only"
    else:
        d["vecinactive_has_exception_class"] = "neither"

    # Auxiliary diagnostic class (not for formal coverage goals)
    if bool(r["rdata0_vecInactive"]) and bool(r["rdata0_hasException"]):
        d["diagnostic_boundary_class"] = "vecinactive_hasException_overlap"
    elif r["rdata0_isCbo"] and r["rdata0_vecInactive"]:
        d["diagnostic_boundary_class"] = "cbo_vecinactive_overlap"
    elif (mt0 & 0x7) == 0x3:
        d["diagnostic_boundary_class"] = "memtype_011_boundary"
    elif (mt0 & 0x7) == 0x6:
        d["diagnostic_boundary_class"] = "memtype_110_boundary"
    elif r0 != r1:
        d["diagnostic_boundary_class"] = "sbuf_asymmetric_ready"
    else:
        d["diagnostic_boundary_class"] = "in_domain"
    return d


# ---------------------------------------------------------------------------
# Formal coverage groups (one per behavior group in the design specification)
# ---------------------------------------------------------------------------

RESET_GROUP = CoverGroupDef(
    "G-RESET",
    (
        CoverPointDef("reset", {"inactive": Bin.values(0), "active": Bin.values(1)},
                      description="C-RESET | S-RESET-IDLE | reset level sampled at posedge clock; legal entry: env.reset() or async reset pulse | compare: R-RESET candidate state convergence and no ghost request/writeBack/credit"),
        CoverPointDef("mmio_busy", {"idle": Bin.values(0), "busy": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_toRob_mmioBusy at posedge clock; reset while uncache FSM busy | compare: reset clears observable busy output"),
        CoverPointDef("sbuf_flush", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_sbufferCtrl_req_flush at posedge clock; reset in CBO flush state | compare: reset clears flush level"),
        CoverPointDef("sbuf_forcewrite", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-IDLE | io_sbufferCtrl_req_forceWrite at posedge clock; reset clears forceWrite register | compare: reset clears forceWrite output"),
        CoverPointDef("writeback_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_writeBack_valid at posedge clock; reset in write-back state | compare: no ghost writeBack after reset"),
        CoverPointDef("exception_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_exceptionInfo_valid at posedge clock; reset clears exception outputs | compare: no ghost exceptionInfo after reset"),
        CoverPointDef("sbuf_req0_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_writeToSbuffer_req_0_valid at posedge clock; queue occupied before reset | compare: allocated cleared so no old Sbuffer request"),
        CoverPointDef("sbuf_req1_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_writeToSbuffer_req_1_valid at posedge clock; two-slot queue occupied before reset | compare: allocated cleared so no old Sbuffer request"),
        CoverPointDef("uncache_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_toUncacheBuffer_req_valid at posedge clock; reset during uncache state1 or wait | compare: no ghost Uncache request after reset"),
        CoverPointDef("dcache_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_toDCache_req_valid at posedge clock; reset in CBO state3 or wait | compare: no ghost DCache request after reset"),
        CoverPointDef("dcache_resp_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-RESET | S-RESET-INFLIGHT | io_toDCache_resp_ready at posedge clock; reset in CBO state4 | compare: resp_ready cleared by reset"),
        CoverPointDef("sq_deq_cnt", {"zero": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
                      description="C-RESET | S-RESET-IDLE | io_sqDeqCnt at posedge clock; combinational count still follows inputs during reset | compare: independent deqMask count and pointer arithmetic"),
        CoverPointDef("rdata_move_cnt", {"zero": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
                      description="C-RESET | S-RESET-IDLE | io_rdataPtrMoveCnt at posedge clock; check no old credit/move after reset | compare: independent A+C+B+P event count"),
    ),
    description="G-RESET | requirements R-RESET | checkpoints C-RESET | scenarios S-RESET-IDLE, S-RESET-INFLIGHT | observation io_toRob_mmioBusy, io_sbufferCtrl_req_flush/forceWrite, io_writeBack_valid, io_exceptionInfo_valid, io_writeToSbuffer_req_0/1_valid, io_toUncacheBuffer_req_valid, io_toDCache_req_valid/resp_ready, io_sqDeqCnt, io_rdataPtrMoveCnt | sampling=Execution signal bind RisingEdge(clock) | legal entry=env reset in idle/active contexts | compare=design R-RESET candidate branch; S-RESET-INFLIGHT remains open/gap",
)

CACHE_GROUP = CoverGroupDef(
    "G-CACHE",
    (
        CoverPointDef("lane0_offset", {
            "off_00": Bin.values(0), "off_01": Bin.values(1), "off_02": Bin.values(2), "off_03": Bin.values(3),
            "off_04": Bin.values(4), "off_05": Bin.values(5), "off_06": Bin.values(6), "off_07": Bin.values(7),
            "off_08": Bin.values(8), "off_09": Bin.values(9), "off_10": Bin.values(10), "off_11": Bin.values(11),
            "off_12": Bin.values(12), "off_13": Bin.values(13), "off_14": Bin.values(14), "off_15": Bin.values(15),
        }, description="C-CACHE | S-CACHE-LANE0-ALIGN | derived rdata0 vaddr[3:0] snapshot at posedge clock; legal entry: committed cacheable lane0 store with offset 0..15 | compare: independent rotate/mask/16B-aligned address oracle"),
        CoverPointDef("lane0_mask_class", {
            "full": Bin.values("full"), "low_half": Bin.values("low_half"), "high_half": Bin.values("high_half"),
            "single_byte": Bin.values("single_byte"), "partial_sparse": Bin.values("partial_sparse"),
        }, description="C-CACHE | S-CACHE-LANE0-ALIGN | derived byteMask_0 class at posedge clock; legal entry: boundary byteMask values | compare: independent unalignMask and rotated mask comparison"),
        CoverPointDef("rdata0_memoryType", {
            "cacheable_000": Bin.values(0), "nc_001": Bin.values(1), "io_010": Bin.values(2),
            "nc_101": Bin.values(5), "device_111": Bin.values(7),
        }, description="C-CACHE | S-CACHE-LANE0-ALIGN | io_rdataDataEntries_0_memoryType candidate legal encodings at posedge clock | compare: R-CACHE memoryType[1:0]==2b00 gate oracle"),
        CoverPointDef("sbuf0_gate_class", {
            "store_enabled": Bin.values("store_enabled"), "gate_committed": Bin.values("gate_committed"),
            "gate_memtype": Bin.values("gate_memtype"), "gate_vecInactive": Bin.values("gate_vecInactive"),
            "gate_isCbo": Bin.values("gate_isCbo"), "cross16_split": Bin.values("cross16_split"),
        }, description="C-CACHE | S-CACHE-LANE0-ALIGN, S-CACHE-LANE0-GATE-IGNORE | derived lane0 Sbuffer enable class from top-level controls | compare: independent R-IDLE/R-CACHE gate table"),
        CoverPointDef("cacheable_gate_ignored_class", {
            "all_valid": Bin.values("all_valid"), "hasException_ignored": Bin.values("hasException_ignored"),
            "dataValid0_ignored": Bin.values("dataValid0_ignored"), "addrValid0_ignored": Bin.values("addrValid0_ignored"),
            "both_invalid_ignored": Bin.values("both_invalid_ignored"),
        }, description="C-CACHE | S-CACHE-LANE0-GATE-IGNORE | derived cacheable lane0 dataValid/addrValid/hasException boundary class | compare: independent payload expectation even when candidate gate ignores these inputs; hasException domain remains open"),
        CoverPointDef("lane1_mode_class", {
            "normal_pair": Bin.values("normal_pair"), "split_second_segment": Bin.values("split_second_segment"),
            "blocked_by_lane0": Bin.values("blocked_by_lane0"), "blocked_unalignStall": Bin.values("blocked_unalignStall"),
            "lane1_uncommitted": Bin.values("lane1_uncommitted"), "lane1_not_normal": Bin.values("lane1_not_normal"),
        }, description="C-LANE1 | S-LANE1-NORMAL-PAIR, S-LANE1-STALL-AND-ORDER | derived lane1 enable/block class from lane0/lane1 controls | compare: independent lane1 enable and ordering oracle"),
        CoverPointDef("split_class", {
            "not_split": Bin.values("not_split"), "same_page_default_fallback": Bin.values("same_page_default_fallback"),
            "cross_page_uq_match": Bin.values("cross_page_uq_match"), "uq_match_valid0_fallback": Bin.values("uq_match_valid0_fallback"),
            "uq_flag_mismatch_fallback": Bin.values("uq_flag_mismatch_fallback"), "uq_value_mismatch_fallback": Bin.values("uq_value_mismatch_fallback"),
        }, description="C-SPLIT | S-SPLIT-SAME-PAGE, S-SPLIT-UQ-CROSS-PAGE, S-SPLIT-CAPACITY-ATOMIC | derived cross16Byte second-segment address-source class | compare: independent two-segment address/mask oracle and atomic acceptance"),
        CoverPointDef("lane1_uq_class", {
            "replace_paddr": Bin.values("replace_paddr"), "match_valid0_no_replace": Bin.values("match_valid0_no_replace"),
            "flags_mismatch_no_replace": Bin.values("flags_mismatch_no_replace"), "mismatch_no_replace": Bin.values("mismatch_no_replace"),
        }, description="C-LANE1 | S-LANE1-UQ-ADDR-REPLACE | derived UQ full 8-bit SqPtr match/valid class | compare: independent UQ paddr outer mux oracle; replacement scope gap retained"),
        CoverPointDef("sbuf_occupancy", {"empty": Bin.values("empty"), "one": Bin.values("one"), "two": Bin.values("two")},
                      description="C-BACKPRESSURE | S-BP-FILL-DRAIN | derived two-slot request occupancy from req_0/1_valid at posedge clock | compare: independent 2-slot FIFO occupancy oracle"),
        CoverPointDef("sbuf_ready_sym", {"all0": Bin.values("all0"), "all1": Bin.values("all1")},
                      description="C-BACKPRESSURE | S-BP-FILL-DRAIN, S-BP-SAME-CYCLE-REUSE | derived symmetric downstream ready mode; asymmetric modes are deferred | compare: independent 2-slot FIFO payload/order oracle"),
        CoverPointDef("sbuf_fire", {"none": Bin.values("none"), "port0": Bin.values("port0"), "port1": Bin.values("port1"), "both": Bin.values("both")},
                      description="C-BACKPRESSURE | S-BP-FILL-DRAIN, S-BP-SAME-CYCLE-REUSE | derived req valid & ready handshake edges at posedge clock | compare: independent 2-slot FIFO and same-cycle reuse oracle"),
        CoverPointDef("sbuf_req0_wline", {"zero": Bin.values(0), "one": Bin.values(1)},
                      description="C-WLINE | S-WLINE-STORE, S-WLINE-CBO-ZERO | io_writeToSbuffer_req_0_bits_wline at posedge clock | compare: independent wline oracle ~cross16Byte & isCbo & cboType==3"),
        CoverPointDef("sbuf_req1_wline", {"zero": Bin.values(0)},
                      description="C-WLINE | S-WLINE-STORE, S-LANE1-NORMAL-PAIR | io_writeToSbuffer_req_1_bits_wline must be 0 on every legal lane1 request | compare: independent wline oracle"),
    ),
    crosses=(
        CrossDef("sbuf_occupancy_x_ready", ("sbuf_occupancy", "sbuf_ready_sym"),
                 description="C-BACKPRESSURE | S-BP-FILL-DRAIN | cross of observable occupancy and symmetric ready at posedge clock | compare: independent 2-slot FIFO no loss/duplication/order oracle"),
    ),
    description="G-CACHE | requirements R-CACHE,R-LANE1,R-SPLIT,R-BACKPRESSURE,R-WLINE | checkpoints C-CACHE,C-LANE1,C-SPLIT,C-BACKPRESSURE,C-WLINE | scenarios S-CACHE-LANE0-ALIGN, S-CACHE-LANE0-GATE-IGNORE, S-LANE1-NORMAL-PAIR, S-LANE1-STALL-AND-ORDER, S-LANE1-UQ-ADDR-REPLACE, S-SPLIT-SAME-PAGE, S-SPLIT-UQ-CROSS-PAGE, S-SPLIT-CAPACITY-ATOMIC, S-BP-FILL-DRAIN, S-BP-SAME-CYCLE-REUSE, S-WLINE-STORE, S-WLINE-CBO-ZERO, S-WLINE-CBO-NONZERO | observation io_rdataDataEntries_0/1_*, io_rdataCtrlEntries_0/1_*, io_writeToSbuffer_req_0/1_* and io_fromUnalignQueue_* | sampling=Monitor snapshot at posedge clock after comparator | legal entry=PSQ/VSQ legal transactions | compare=independent rotate/mask/address/queue/wline oracles; asymmetric ready and cross16+CBO zero remain gap/deferred",
)

CREDIT_GROUP = CoverGroupDef(
    "G-CREDIT",
    (
        CoverPointDef("deq0_gate", {
            "uses_credit": Bin.values("uses_credit"), "finish_release": Bin.values("finish_release"),
            "inactive_release": Bin.values("inactive_release"), "blocked_uncommitted": Bin.values("blocked_uncommitted"),
            "blocked_cbo": Bin.values("blocked_cbo"), "blocked_no_release": Bin.values("blocked_no_release"),
        }, description="C-CREDIT | S-CREDIT-DEQ-BOUNDARY | derived lane0 deqMask condition class from deqCtrl/deqData inputs | compare: independent 7-bit credit ledger and deqMask oracle"),
        CoverPointDef("deq1_gate", {
            "uses_credit": Bin.values("uses_credit"), "finish_release": Bin.values("finish_release"),
            "inactive_release": Bin.values("inactive_release"), "blocked_uncommitted": Bin.values("blocked_uncommitted"),
            "blocked_cbo": Bin.values("blocked_cbo"), "blocked_no_release": Bin.values("blocked_no_release"),
        }, description="C-CREDIT | S-CREDIT-DEQ-BOUNDARY | derived lane1 deqMask condition class; lane1 uses credit>=2 and depends on lane0 | compare: independent credit ledger deqCount/deqPtrExtNext oracle"),
        CoverPointDef("deq_pair_class", {
            "uses_credit+uses_credit": Bin.values("uses_credit+uses_credit"),
            "uses_credit+finish_release": Bin.values("uses_credit+finish_release"),
            "uses_credit+inactive_release": Bin.values("uses_credit+inactive_release"),
            "finish_release+uses_credit": Bin.values("finish_release+uses_credit"),
            "inactive_release+inactive_release": Bin.values("inactive_release+inactive_release"),
            "blocked_uncommitted+blocked_uncommitted": Bin.values("blocked_uncommitted+blocked_uncommitted"),
            "uses_credit+blocked_uncommitted": Bin.values("uses_credit+blocked_uncommitted"),
            "finish_release+finish_release": Bin.values("finish_release+finish_release"),
            "inactive_release+finish_release": Bin.values("inactive_release+finish_release"),
            "uses_credit+blocked_cbo": Bin.values("uses_credit+blocked_cbo"),
        }, description="C-CREDIT | S-CREDIT-DEQ-BOUNDARY, S-CREDIT-DEQ-INDEPENDENCE | derived deq lane0/lane1 control-pair classes at posedge clock | compare: independent credit threshold 0/1/>=2 and deqCount oracle"),
        CoverPointDef("deq_ptr0_class", {
            "0x00": Bin.values("0x00"), "0x3F": Bin.values("0x3F"), "0x40": Bin.values("0x40"),
            "0xFF": Bin.values("0xFF"), "other": Bin.values("other"),
        }, description="C-CREDIT | S-CREDIT-DEQ-BOUNDARY, S-UQREADY-MATCH-MISMATCH | derived full 8-bit io_deqPtrExt_0 boundary class | compare: independent 8-bit SqPtr + deqCount modulo-256 oracle"),
        CoverPointDef("deq_ptr1_class", {
            "0x00": Bin.values("0x00"), "0x3F": Bin.values("0x3F"), "0x40": Bin.values("0x40"),
            "0xFF": Bin.values("0xFF"), "other": Bin.values("other"),
        }, description="C-CREDIT | S-CREDIT-DEQ-BOUNDARY | derived full 8-bit io_deqPtrExt_1 boundary class | compare: independent 8-bit SqPtr + deqCount modulo-256 oracle"),
        CoverPointDef("rdata_ptr0_class", {
            "0x00": Bin.values("0x00"), "0x3F": Bin.values("0x3F"), "0x40": Bin.values("0x40"),
            "0xFF": Bin.values("0xFF"), "other": Bin.values("other"),
        }, description="C-UQREADY | S-UQREADY-MATCH-MISMATCH | derived full 8-bit io_rdataPtrExt_0 boundary class | compare: complete 8-bit SqPtr equality and deqCount nonzero oracle"),
        CoverPointDef("uq_identity_class", {
            "full_match": Bin.values("full_match"), "flag_mismatch": Bin.values("flag_mismatch"),
            "value_mismatch": Bin.values("value_mismatch"), "both_mismatch": Bin.values("both_mismatch"),
        }, description="C-UQREADY | S-UQREADY-MATCH-MISMATCH | derived full 8-bit rdataPtrExt_0 vs UQ sqIdx identity class | compare: independent SqPtr identity oracle; ready must not depend on UQ valid"),
        CoverPointDef("uq_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-UQREADY | S-UQREADY-MATCH-MISMATCH | io_fromUnalignQueue_ready at posedge clock | compare: independent ready=(full identity match)&(deqCount!=0) oracle"),
        CoverPointDef("sq_deq_cnt", {"zero": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
                      description="C-CREDIT | S-CREDIT-DEQ-BOUNDARY | io_sqDeqCnt at posedge clock | compare: independent deqMask_0+deqMask_1 oracle"),
        CoverPointDef("rdata_move_cnt", {"zero": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
                      description="C-RDATAMOVE | S-RDATAMOVE-SBUF-ENQ, S-RDATAMOVE-COMPLETE-A, S-RDATAMOVE-INACTIVE-PREFIX | io_rdataPtrMoveCnt at posedge clock | compare: independent A+C+B+P event oracle, split counted once, is2lq filtered"),
        CoverPointDef("nc_idresp_class", {"no_idresp": Bin.values("no_idresp"), "is2lq0": Bin.values("is2lq0"), "is2lq1": Bin.values("is2lq1")},
                      description="C-RDATAMOVE | S-RDATAMOVE-COMPLETE-A | derived Uncache idResp valid/is2lq class at posedge clock | compare: only state2 idResp_valid&~is2lq counts A=1"),
        CoverPointDef("writeback_handshake", {"not_valid": Bin.values("not_valid"), "valid_not_ready": Bin.values("valid_not_ready"), "valid_ready": Bin.values("valid_ready")},
                      description="C-RDATAMOVE | S-RDATAMOVE-COMPLETE-A | derived writeBack valid/ready handshake class at posedge clock | compare: writeBack fire adds A=1; ready=0 adds 0"),
        CoverPointDef("vecinactive_class", {"none": Bin.values("none"), "lane0_only": Bin.values("lane0_only"), "lane1_only": Bin.values("lane1_only"), "both": Bin.values("both")},
                      description="C-VECINACTIVE | S-VECINACTIVE-PREFIX | derived rdata lane0/lane1 vecInactive pattern class | compare: no Sbuffer request and C/B prefix count oracle"),
        CoverPointDef("sbuf_req_presence", {"none": Bin.values("none"), "lane0_only": Bin.values("lane0_only"), "lane1_only": Bin.values("lane1_only"), "both": Bin.values("both")},
                      description="C-VECINACTIVE | S-VECINACTIVE-PREFIX, S-RDATAMOVE-SBUF-ENQ | derived Sbuffer request visibility class at posedge clock | compare: no Sbuffer request for vecInactive items; P counts enqueue accept not downstream fire"),
        CoverPointDef("move_source_class", {
            "idle": Bin.values("idle"), "nc_complete_is2lq0": Bin.values("nc_complete_is2lq0"),
            "nc_idresp_is2lq1": Bin.values("nc_idresp_is2lq1"), "writeback_fire": Bin.values("writeback_fire"),
            "writeback_wait": Bin.values("writeback_wait"), "sbuf_req_visible": Bin.values("sbuf_req_visible"),
            "vecinactive_prefix": Bin.values("vecinactive_prefix"),
        }, description="C-RDATAMOVE | S-RDATAMOVE-SBUF-ENQ, S-RDATAMOVE-COMPLETE-A, S-RDATAMOVE-INACTIVE-PREFIX | derived observable A/P/C/B event class | compare: independent event-source oracle and enqueue-vs-fire phase check"),
    ),
    description="G-CREDIT | requirements R-CREDIT,R-RDATAMOVE,R-UQREADY,R-VECINACTIVE | checkpoints C-CREDIT,C-RDATAMOVE,C-UQREADY,C-VECINACTIVE | scenarios S-CREDIT-DEQ-BOUNDARY, S-CREDIT-DEQ-INDEPENDENCE, S-RDATAMOVE-SBUF-ENQ, S-RDATAMOVE-COMPLETE-A, S-RDATAMOVE-INACTIVE-PREFIX, S-UQREADY-MATCH-MISMATCH, S-VECINACTIVE-PREFIX | observation io_deqCtrlEntries_0/1_*, io_deqDataEntries_0/1_*, io_deqPtrExt_0/1_*, io_sqDeqCnt, io_deqPtrExtNext_0/1_*, io_rdataPtrMoveCnt, io_fromUnalignQueue_ready | sampling=Monitor snapshot at posedge clock after comparator | legal entry=PSQ/VSQ legal deq/rdata transactions | compare=independent 7-bit credit ledger, 8-bit pointer arithmetic, A/C/B/P event oracle; credit wrap and no direct credit port remain observed limits/gaps",
)

UNCACHE_GROUP = CoverGroupDef(
    "G-UNCACHE",
    (
        CoverPointDef("uncache_gate_class", {
            "gate_memtype_cacheable": Bin.values("gate_memtype_cacheable"), "gate_isCbo": Bin.values("gate_isCbo"),
            "gate_data_addr_valid": Bin.values("gate_data_addr_valid"), "gate_hasException": Bin.values("gate_hasException"),
            "gate_committed": Bin.values("gate_committed"), "entry_ok_nc": Bin.values("entry_ok_nc"),
            "entry_ok_mmio": Bin.values("entry_ok_mmio"),
        }, description="C-UNCACHE | S-UNCACHE-ENTRY-GATE | derived uncache entry gate class from top-level inputs at posedge clock | compare: independent R-UNCACHE/R-IDLE entry gate oracle; vecInactive overlap diagnostic excluded from formal bins"),
        CoverPointDef("uncache_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-UNCACHE | S-UNCACHE-REQ-FIELDS, S-UNCACHE-BACKPRESSURE-HOLD | io_toUncacheBuffer_req_valid at posedge clock | compare: independent FSM request visibility oracle"),
        CoverPointDef("uncache_req_nc", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-UNCACHE | S-UNCACHE-REQ-FIELDS, S-NC-IDRESP-COMPLETE, S-MMIO-RESP-WB | io_toUncacheBuffer_req_bits_nc at posedge clock | compare: independent isNC=memoryType[0]&~memoryType[1] oracle"),
        CoverPointDef("uncache_req_memBackTypeMM", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-UNCACHE | S-UNCACHE-REQ-FIELDS | io_toUncacheBuffer_req_bits_memBackTypeMM at posedge clock | compare: independent memBackTypeMM=~memoryType[2] oracle"),
        CoverPointDef("uncache_id_msb", {"zero": Bin.values(0)},
                      description="C-UNCACHE | S-UNCACHE-REQ-FIELDS | derived io_toUncacheBuffer_req_bits_id[6] high-bit class | compare: independent 7-bit id={1b0,rdataPtrExt_0_value[5:0]} oracle; flag-drop gap retained"),
        CoverPointDef("uncache_vaddr_half", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-UNCACHE | S-UNCACHE-REQ-FIELDS | derived rdata0 vaddr[3] half-word selection class | compare: independent data/mask half-word selection oracle"),
        CoverPointDef("uncache_req_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-UNCACHE | S-UNCACHE-BACKPRESSURE-HOLD | io_toUncacheBuffer_req_ready at posedge clock | compare: stable-input payload stability and one handshake oracle"),
        CoverPointDef("uncache_req_handshake", {"idle": Bin.values("idle"), "stalled": Bin.values("stalled"), "fire": Bin.values("fire")},
                      description="C-UNCACHE | S-UNCACHE-BACKPRESSURE-HOLD | derived req valid/ready handshake class at posedge clock | compare: exactly one request handshake and next-state visible effect"),
        CoverPointDef("uncache_state_class", {"idle": Bin.values("idle"), "state1_req": Bin.values("state1_req"), "wait_state2_or_state3": Bin.values("wait_state2_or_state3"), "state4_writeback": Bin.values("state4_writeback")},
                      description="C-MMIOBUSY | S-MMIOBUSY-SCOPE | derived observable uncache FSM phase class from top-level outputs | compare: independent uncacheState nonzero mmioBusy oracle; state2 vs state3 noted as observation proxy"),
        CoverPointDef("mmio_busy", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-MMIOBUSY | S-MMIOBUSY-SCOPE | io_toRob_mmioBusy at posedge clock | compare: busy=|uncacheState across NC and MMIO; NC scope contract gap retained"),
        CoverPointDef("idresp_context", {
            "no_idresp": Bin.values("no_idresp"), "state2_wait": Bin.values("state2_wait"),
            "stray_idle": Bin.values("stray_idle"), "stray_state1": Bin.values("stray_state1"),
            "stray_state4": Bin.values("stray_state4"), "other_stray": Bin.values("other_stray"),
        }, description="C-NC | S-NC-IDRESP-COMPLETE, S-NC-WAIT-AND-STRAY-IDRESP | derived idResp context class at posedge clock | compare: is2lq=1 no finish/count, is2lq=0 finishes once and adds rdata move 1, non-state2 stray ignored"),
        CoverPointDef("uncache_resp_context", {
            "no_resp": Bin.values("no_resp"), "state3_wait": Bin.values("state3_wait"),
            "stray_req": Bin.values("stray_req"), "stray_writeback": Bin.values("stray_writeback"),
            "stray_idle": Bin.values("stray_idle"), "stray_other": Bin.values("stray_other"),
        }, description="C-MMIO | S-MMIO-RESP-WB | derived UncacheBuffer resp context class at posedge clock | compare: state3 resp sampled without ready, next state state4 writeBack, delayed resp covered"),
        CoverPointDef("writeback_handshake", {"not_valid": Bin.values("not_valid"), "valid_not_ready": Bin.values("valid_not_ready"), "valid_ready": Bin.values("valid_ready")},
                      description="C-MMIO | S-MMIO-RESP-WB | derived writeBack valid/ready handshake class at posedge clock | compare: writeBack only completes on fire and adds rdata move 1; backpressure payload hold remains gap"),
    ),
    description="G-UNCACHE | requirements R-UNCACHE,R-NC,R-MMIO,R-MMIOBUSY | checkpoints C-UNCACHE,C-NC,C-MMIO,C-MMIOBUSY | scenarios S-UNCACHE-REQ-FIELDS, S-UNCACHE-ENTRY-GATE, S-UNCACHE-BACKPRESSURE-HOLD, S-NC-IDRESP-COMPLETE, S-NC-WAIT-AND-STRAY-IDRESP, S-MMIO-RESP-WB, S-MMIOBUSY-SCOPE | observation io_toUncacheBuffer_req_*, io_toUncacheBuffer_idResp_*, io_toUncacheBuffer_resp_valid, io_writeBack_*, io_rdataPtrMoveCnt, io_toRob_mmioBusy | sampling=Monitor snapshot at posedge clock after comparator | legal entry=PSQ/VSQ non-cacheable non-CBO transactions | compare=independent request field/FSM oracle; payload-change, id 7-bit, mmioBusy NC scope remain gap/deferred",
)


CBO_GROUP = CoverGroupDef(
    "G-CBO",
    (
        CoverPointDef("cbo_type", {"zero": Bin.values(3), "type0": Bin.values(0), "type1": Bin.values(1), "type2": Bin.values(2)},
                      description="C-CBO | S-CBO-ZERO-FLOW, S-CBO-NONZERO-FLOW | derived lane0 cboType[1:0] value at posedge clock | compare: independent CBO flow model zero=(cboType==2b11); encoding contract gap retained"),
        CoverPointDef("cbo_entry_class", {
            "gate_isCbo": Bin.values("gate_isCbo"), "gate_data_addr_valid": Bin.values("gate_data_addr_valid"),
            "gate_hasException": Bin.values("gate_hasException"), "gate_committed": Bin.values("gate_committed"),
            "entry_ok_zero": Bin.values("entry_ok_zero"), "entry_ok_nonzero": Bin.values("entry_ok_nonzero"),
        }, description="C-CBO | S-CBO-ZERO-FLOW, S-CBO-NONZERO-FLOW | derived CBO entry class from top-level lane0 controls | compare: independent CBO entry gate oracle; vecInactive overlap diagnostic excluded from formal bins"),
        CoverPointDef("cbo_state_class", {
            "zero_wline_visible": Bin.values("zero_wline_visible"), "flush_visible": Bin.values("flush_visible"),
            "dcache_req_visible": Bin.values("dcache_req_visible"), "dcache_resp_ready_visible": Bin.values("dcache_resp_ready_visible"),
            "writeback_visible": Bin.values("writeback_visible"), "idle": Bin.values("idle"),
        }, description="C-CBO | S-CBO-ZERO-FLOW, S-CBO-NONZERO-FLOW, S-CBO-WAIT-BOUNDARY | derived observable CBO phase class at posedge clock | compare: independent state-order oracle; internal cboState has no direct port (OBS-10)"),
        CoverPointDef("sbuf_req0_wline", {"zero": Bin.values(0), "one": Bin.values(1)},
                      description="C-CBO | S-WLINE-CBO-ZERO, S-CBO-ZERO-FLOW | io_writeToSbuffer_req_0_bits_wline at posedge clock | compare: CBO zero write wline=1 oracle and state1->state2 progression"),
        CoverPointDef("dcache_req_handshake", {"idle": Bin.values("idle"), "stalled": Bin.values("stalled"), "fire": Bin.values("fire")},
                      description="C-CBO | S-CBO-NONZERO-FLOW, S-CBO-WAIT-BOUNDARY | derived DCache req valid/ready handshake class | compare: req fields/opcode/address oracle and req stall boundary"),
        CoverPointDef("dcache_opcode_class", {"opcode_0": Bin.values("0"), "opcode_1": Bin.values("1"), "opcode_2": Bin.values("2")},
                      description="C-CBO | S-CBO-NONZERO-FLOW | derived io_toDCache_req_bits_opcode low 2-bit class | compare: independent opcode={1b0,cboType} oracle; high-bit zero checked by checker"),
        CoverPointDef("dcache_resp_context", {"none": Bin.values("none"), "state4_resp": Bin.values("state4_resp"), "stray_resp": Bin.values("stray_resp")},
                      description="C-CBO | S-CBO-NONZERO-FLOW, S-IDLE-OUT-OF-STATE-HANDSHAKES | derived io_toDCache_resp_valid/ready context class | compare: resp sampled in state4 only; stray resp has no side effect"),
        CoverPointDef("cbo_error_resp_class", {"no_resp": Bin.values("no_resp"), "resp_no_error": Bin.values("resp_no_error"), "denied": Bin.values("denied"), "corrupt": Bin.values("corrupt"), "both": Bin.values("both")},
                      description="C-CBO | S-EXC-CAPTURE-MAP | derived DCache response corrupt/denied four-way class | compare: independent error capture oracle into exceptionVec_19/7"),
        CoverPointDef("cbo_wait_class", {
            "flush_wait_empty_resp": Bin.values("flush_wait_empty_resp"), "flush_wait_queue": Bin.values("flush_wait_queue"),
            "flush_ready": Bin.values("flush_ready"), "dcache_req_stalled": Bin.values("dcache_req_stalled"),
            "dcache_resp_wait": Bin.values("dcache_resp_wait"), "writeback_stalled": Bin.values("writeback_stalled"),
            "writeback_ready": Bin.values("writeback_ready"),
        }, description="C-CBO | S-CBO-WAIT-BOUNDARY | derived multi-cycle wait class from top-level outputs | compare: wait in each state without timeout/skip; state1 input-hold gap retained"),
        CoverPointDef("forcewrite_hysteresis_class", {
            "assert_region": Bin.values("assert_region"), "clear_region": Bin.values("clear_region"),
            "hold_region_high": Bin.values("hold_region_high"), "hold_region_low": Bin.values("hold_region_low"),
        }, description="C-FORCEWRITE | S-FORCEWRITE-HYSTERESIS | derived validCnt/forceWrite hysteresis region class at posedge clock | compare: independent next=(validCnt>59)|(validCnt>54&old) oracle with one-cycle delay"),
        CoverPointDef("validCnt", {
            "v0": Bin.values(0), "v53": Bin.values(53), "v54": Bin.values(54), "v55": Bin.values(55),
            "v59": Bin.values(59), "v60": Bin.values(60), "v61": Bin.values(61), "v255": Bin.values(255),
        }, description="C-FORCEWRITE | S-FORCEWRITE-HYSTERESIS, S-FORCEWRITE-RESET-RANGE | io_validCnt boundary values at posedge clock | compare: independent hysteresis threshold 60/54 oracle; 0..128 legal range gap retained"),
        CoverPointDef("sbuf_forcewrite", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-FORCEWRITE | S-FORCEWRITE-HYSTERESIS, S-FORCEWRITE-RESET-RANGE | io_sbufferCtrl_req_forceWrite at posedge clock | compare: one-cycle registered output and reset initial 0 oracle"),
    ),
    description="G-CBO | requirements R-CBO,R-FORCEWRITE | checkpoints C-CBO,C-FORCEWRITE | scenarios S-CBO-ZERO-FLOW, S-CBO-NONZERO-FLOW, S-CBO-WAIT-BOUNDARY, S-FORCEWRITE-HYSTERESIS, S-FORCEWRITE-RESET-RANGE, S-WLINE-CBO-ZERO | observation io_sbufferCtrl_req_flush/forceWrite, io_toDCache_req_valid/opcode/address/resp_ready, io_writeBack_valid, io_writeToSbuffer_req_0_bits_wline, io_validCnt | sampling=Monitor snapshot at posedge clock after comparator | legal entry=PSQ/VSQ CBO items and validCnt sequences | compare=independent CBO flow/wait/hysteresis oracle; CBO encoding and state1 timeout/input hold remain gap",
)

WB_GROUP = CoverGroupDef(
    "G-WB",
    (
        CoverPointDef("writeback_source", {"no_writeback": Bin.values("no_writeback"), "from_uncache_mmio": Bin.values("from_uncache_mmio"), "from_cbo": Bin.values("from_cbo")},
                      description="C-WB | S-WB-MMIO-PAYLOAD, S-WB-CBO-PAYLOAD | derived write-back source class from writeBack_valid and mmioBusy | compare: independent source/payload oracle and fire-only state advance"),
        CoverPointDef("writeback_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-WB | S-WB-MMIO-PAYLOAD, S-WB-CBO-PAYLOAD | io_writeBack_valid at posedge clock | compare: valid=(uncacheState4)|(cboState5) observable oracle"),
        CoverPointDef("writeback_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-WB | S-WB-MMIO-PAYLOAD, S-WB-CBO-PAYLOAD | io_writeBack_ready at posedge clock | compare: only fire advances state; backpressure hold obligations remain C-WB-HOLD gap"),
        CoverPointDef("writeback_handshake", {"not_valid": Bin.values("not_valid"), "valid_not_ready": Bin.values("valid_not_ready"), "valid_ready": Bin.values("valid_ready")},
                      description="C-WB-HOLD | S-WB-HOLD-CBO-EXC, S-WB-HOLD-MMIO-CBO-CONFLICT | derived writeBack valid/ready backpressure class | compare: observed hold behavior recorded as candidate contract conflict; must not be counted as PASS"),
        CoverPointDef("wb_debug_on_valid", {"no_writeback": Bin.values("no_writeback"), "none": Bin.values("none"), "isNCIO": Bin.values("isNCIO"), "isMMIO": Bin.values("isMMIO")},
                      description="C-WB | S-WB-MMIO-PAYLOAD, S-WB-CBO-PAYLOAD | derived debugInfo isMMIO/isNCIO decode class when writeBack valid | compare: independent debugInfo decode oracle; decode contract gap retained"),
        CoverPointDef("wb_exc_output_class", {"no_writeback": Bin.values("no_writeback"), "none": Bin.values("none"), "vec7_access": Bin.values("vec7_access"), "vec19_hw": Bin.values("vec19_hw"), "both": Bin.values("both")},
                      description="C-WB | S-WB-MMIO-PAYLOAD, S-WB-CBO-PAYLOAD, S-EXC-CAPTURE-MAP | derived writeBack exceptionVec_7/19 output class | compare: independent error-bit mapping oracle"),
        CoverPointDef("exception_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-EXC | S-EXC-CAPTURE-MAP | io_exceptionInfo_valid at posedge clock | compare: exceptionInfo_valid equals writeBackValid oracle"),
        CoverPointDef("wb_exception_exc_class", {"no_exception_info": Bin.values("no_exception_info"), "none": Bin.values("none"), "vec7_access": Bin.values("vec7_access"), "vec19_hw": Bin.values("vec19_hw"), "both": Bin.values("both")},
                      description="C-EXC | S-EXC-CAPTURE-MAP | derived exceptionInfo exceptionVec_7/19 output class | compare: same-cycle exceptionInfo and writeBack exception bits oracle"),
        CoverPointDef("exception_isHyper", {"low": Bin.values(0), "high": Bin.values(1)},
                      description="C-EXC | S-EXC-CAPTURE-MAP | io_exceptionInfo_bits_isHyper at posedge clock | compare: independent isHyper=rdata0_isHyper pass-through oracle; lane1 has no isHyper port"),
        CoverPointDef("vaddr_zero_ext_class", {"zero_extended": Bin.values("zero_extended")},
                      description="C-EXC | S-EXC-CAPTURE-MAP | derived io_exceptionInfo_bits_vaddr[63:50] zero-extension class | compare: independent vaddr={14h0,rdata0_vaddr} zero-extension oracle"),
        CoverPointDef("exception_consistency_class", {"aligned_valid": Bin.values("aligned_valid")},
                      description="C-EXC | S-EXC-CAPTURE-MAP | derived io_exceptionInfo_valid vs io_writeBack_valid equality class | compare: independent same-cycle valid alignment oracle"),
        CoverPointDef("cbo_error_resp_class", {"no_resp": Bin.values("no_resp"), "resp_no_error": Bin.values("resp_no_error"), "denied": Bin.values("denied"), "corrupt": Bin.values("corrupt"), "both": Bin.values("both")},
                      description="C-EXC | S-EXC-CAPTURE-MAP, S-EXC-STATE3-CLEAR | derived DCache corrupt/denied capture input class | compare: capture only in cboState4 when uncacheState!=3; state3 clear priority candidate"),
        CoverPointDef("state3_cbo4_overlap", {"no_overlap": Bin.values("no_overlap"), "overlap": Bin.values("overlap")},
                      description="C-EXC | S-EXC-STATE3-CLEAR, S-WB-HOLD-MMIO-CBO-CONFLICT | derived mmioBusy & dcache_resp_ready concurrent class | compare: state3 unconditional clear priority oracle; gap retained"),
    ),
    description="G-WB | requirements R-WB,R-WB-HOLD,R-EXC | checkpoints C-WB,C-WB-HOLD,C-EXC | scenarios S-WB-MMIO-PAYLOAD, S-WB-CBO-PAYLOAD, S-WB-HOLD-CBO-EXC, S-WB-HOLD-MMIO-CBO-CONFLICT, S-EXC-CAPTURE-MAP, S-EXC-STATE3-CLEAR | observation io_writeBack_valid/bits_*, io_exceptionInfo_valid/bits_*, io_rdataPtrMoveCnt | sampling=Monitor snapshot at posedge clock after comparator | legal entry=uncache write-back and CBO write-back flows | compare=independent payload/error-register oracle; writeBack payload hold and abnormal-bit clear conflict remain deferred/gap",
)

IDLE_GROUP = CoverGroupDef(
    "G-IDLE",
    (
        CoverPointDef("idle_path_class", {
            "all_inactive": Bin.values("all_inactive"), "sbuf_req": Bin.values("sbuf_req"),
            "uncache_req": Bin.values("uncache_req"), "cbo_flush": Bin.values("cbo_flush"),
            "dcache_req": Bin.values("dcache_req"), "writeback": Bin.values("writeback"),
            "deq_count": Bin.values("deq_count"), "uq_ready": Bin.values("uq_ready"),
            "rdata_move": Bin.values("rdata_move"),
        }, description="C-IDLE | S-IDLE-PATH-GATES, S-IDLE-OUT-OF-STATE-HANDSHAKES | derived active-path observable class from top-level outputs | compare: per-path enable table oracle; no ghost request/credit/pointer when gated off"),
        CoverPointDef("sbuf0_gate_class", {
            "store_enabled": Bin.values("store_enabled"), "gate_committed": Bin.values("gate_committed"),
            "gate_memtype": Bin.values("gate_memtype"), "gate_vecInactive": Bin.values("gate_vecInactive"),
            "gate_isCbo": Bin.values("gate_isCbo"), "cross16_split": Bin.values("cross16_split"),
        }, description="C-IDLE | S-IDLE-PATH-GATES | derived lane0 Sbuffer path gate class from top-level controls | compare: independent R-IDLE Sbuffer gate table"),
        CoverPointDef("lane1_mode_class", {
            "normal_pair": Bin.values("normal_pair"), "split_second_segment": Bin.values("split_second_segment"),
            "blocked_by_lane0": Bin.values("blocked_by_lane0"), "blocked_unalignStall": Bin.values("blocked_unalignStall"),
            "lane1_uncommitted": Bin.values("lane1_uncommitted"), "lane1_not_normal": Bin.values("lane1_not_normal"),
        }, description="C-IDLE | S-IDLE-PATH-GATES | derived lane1 path gate/order class | compare: independent R-IDLE lane1 gate table; lane1 never passes blocked lane0"),
        CoverPointDef("uncache_gate_class", {
            "gate_memtype_cacheable": Bin.values("gate_memtype_cacheable"), "gate_isCbo": Bin.values("gate_isCbo"),
            "gate_data_addr_valid": Bin.values("gate_data_addr_valid"), "gate_hasException": Bin.values("gate_hasException"),
            "gate_committed": Bin.values("gate_committed"), "entry_ok_nc": Bin.values("entry_ok_nc"),
            "entry_ok_mmio": Bin.values("entry_ok_mmio"),
        }, description="C-IDLE | S-IDLE-PATH-GATES | derived uncache path gate class | compare: independent R-IDLE uncache gate table and no ghost request on failure"),
        CoverPointDef("cbo_entry_class", {
            "gate_isCbo": Bin.values("gate_isCbo"), "gate_data_addr_valid": Bin.values("gate_data_addr_valid"),
            "gate_hasException": Bin.values("gate_hasException"), "gate_committed": Bin.values("gate_committed"),
            "entry_ok_zero": Bin.values("entry_ok_zero"), "entry_ok_nonzero": Bin.values("entry_ok_nonzero"),
        }, description="C-IDLE | S-IDLE-PATH-GATES | derived CBO path gate class | compare: independent R-IDLE CBO gate table and no ghost request/flush on failure"),
        CoverPointDef("deq0_gate", {
            "uses_credit": Bin.values("uses_credit"), "finish_release": Bin.values("finish_release"),
            "inactive_release": Bin.values("inactive_release"), "blocked_uncommitted": Bin.values("blocked_uncommitted"),
            "blocked_cbo": Bin.values("blocked_cbo"), "blocked_no_release": Bin.values("blocked_no_release"),
        }, description="C-IDLE | S-CREDIT-DEQ-INDEPENDENCE | derived lane0 deq gate class independent of rdata dataValid/addrValid/hasException | compare: independent R-IDLE deqMask table"),
        CoverPointDef("deq1_gate", {
            "uses_credit": Bin.values("uses_credit"), "finish_release": Bin.values("finish_release"),
            "inactive_release": Bin.values("inactive_release"), "blocked_uncommitted": Bin.values("blocked_uncommitted"),
            "blocked_cbo": Bin.values("blocked_cbo"), "blocked_no_release": Bin.values("blocked_no_release"),
        }, description="C-IDLE | S-CREDIT-DEQ-INDEPENDENCE | derived lane1 deq gate class | compare: independent R-IDLE deqMask table"),
        CoverPointDef("stray_handshake_class", {
            "none": Bin.values("none"), "stray_idresp": Bin.values("stray_idresp"),
            "uncache_resp_window": Bin.values("uncache_resp_window"), "stray_uncache_resp": Bin.values("stray_uncache_resp"),
            "stray_dcache_resp": Bin.values("stray_dcache_resp"), "idle_uncache_ready": Bin.values("idle_uncache_ready"),
            "idle_dcache_ready": Bin.values("idle_dcache_ready"), "idle_sbuf_ready": Bin.values("idle_sbuf_ready"),
        }, description="C-IDLE | S-IDLE-OUT-OF-STATE-HANDSHAKES | derived out-of-state handshake input class at posedge clock | compare: non-corresponding req_ready/idResp/resp_valid cause no state/count side effects"),
        CoverPointDef("rdata0_memoryType", {
            "cacheable_000": Bin.values(0), "nc_001": Bin.values(1), "io_010": Bin.values(2),
            "nc_101": Bin.values(5), "device_111": Bin.values(7),
        }, description="C-DOMAIN | S-DOMAIN-CONFORMANCE | io_rdataDataEntries_0_memoryType candidate legal encoding class | compare: candidate domain table; independent interface contract missing so open"),
        CoverPointDef("cbo_type", {"zero": Bin.values(3), "type0": Bin.values(0), "type1": Bin.values(1), "type2": Bin.values(2)},
                      description="C-DOMAIN | S-DOMAIN-CONFORMANCE | derived cboType[1:0] legal encoding class | compare: candidate 2-bit encoding table; historical 3-bit conflict remains open"),
        CoverPointDef("uq_identity_class", {
            "full_match": Bin.values("full_match"), "flag_mismatch": Bin.values("flag_mismatch"),
            "value_mismatch": Bin.values("value_mismatch"), "both_mismatch": Bin.values("both_mismatch"),
        }, description="C-DOMAIN | S-UQREADY-MATCH-MISMATCH, S-DOMAIN-CONFORMANCE | derived full 8-bit SqPtr identity class | compare: candidate domain identity rule; flags/value distinction preserved"),
        CoverPointDef("vecinactive_has_exception_class", {
            "neither": Bin.values("neither"), "vecInactive_only": Bin.values("vecInactive_only"), "hasException_only": Bin.values("hasException_only"),
        }, description="C-DOMAIN | S-IDLE-PATH-GATES, S-DOMAIN-CONFORMANCE | derived vecInactive/hasException interaction class for legal combinations | compare: hasException does not gate Sbuffer/deq and vecInactive does not gate uncache/CBO; overlap combo excluded to diagnostic aux group"),
    ),
    description="G-IDLE | requirements R-IDLE,R-DOMAIN | checkpoints C-IDLE,C-DOMAIN | scenarios S-IDLE-PATH-GATES, S-IDLE-OUT-OF-STATE-HANDSHAKES, S-DOMAIN-CONFORMANCE, S-DOMAIN-UNCONFIRMED-BOUNDARIES, S-VECINACTIVE-PREFIX | observation all path request valid outputs, flush, writeBack_valid, mmioBusy, sqDeqCnt, rdataPtrMoveCnt, fromUnalignQueue_ready and input controls | sampling=Monitor snapshot at posedge clock after comparator | legal entry=derived-domain PSQ/VSQ/UQ legal transactions | compare=independent per-path enable table and candidate domain mapping; unconfirmed boundaries only diagnostic, not formal PASS",
)

AUX_DIAGNOSTIC_GROUP = CoverGroupDef(
    "AUX-DOMAIN-DIAGNOSTIC",
    (
        CoverPointDef("diagnostic_boundary_class", {
            "in_domain": Bin.values("in_domain"),
            "memtype_011_boundary": Bin.values("memtype_011_boundary"),
            "memtype_110_boundary": Bin.values("memtype_110_boundary"),
            "vecinactive_hasException_overlap": Bin.values("vecinactive_hasException_overlap"),
            "cbo_vecinactive_overlap": Bin.values("cbo_vecinactive_overlap"),
            "sbuf_asymmetric_ready": Bin.values("sbuf_asymmetric_ready"),
        }, description="AUX only (capture=False) | diagnostic domain boundaries for C-DOMAIN / S-DOMAIN-UNCONFIRMED-BOUNDARIES | never formal coverage credit | sample=manual snapshot on diagnostic selftest | compare=records boundary observations only"),
    ),
    description="AUX-DOMAIN-DIAGNOSTIC | auxiliary capture=False group for local diagnostic sampling and assertions; not part of formal functional coverage JSON",
)

FORMAL_GROUPS = {
    "G-RESET": RESET_GROUP,
    "G-CACHE": CACHE_GROUP,
    "G-CREDIT": CREDIT_GROUP,
    "G-UNCACHE": UNCACHE_GROUP,
    "G-CBO": CBO_GROUP,
    "G-WB": WB_GROUP,
    "G-IDLE": IDLE_GROUP,
}
COVERAGE_GROUPS = FORMAL_GROUPS
ALL_FORMAL_GROUPS = tuple(FORMAL_GROUPS.values())
SNAPSHOT_GROUP_IDS = tuple(gid for gid in FORMAL_GROUPS if gid != "G-RESET")

RESET_POINT_KEYS = tuple(point.name for point in RESET_GROUP.points)
FORMAL_POINT_KEYS = {
    gid: tuple(point.name for point in definition.points)
    for gid, definition in FORMAL_GROUPS.items()
}

GROUP_METADATA = {
    "G-RESET": {
        "requirements": ("R-RESET",), "checkpoints": ("C-RESET",),
        "scenarios": ("S-RESET-IDLE", "S-RESET-INFLIGHT"),
        "sampling": "signal bind RisingEdge(clock), fields from RAW_PIN_SPECS",
        "legal_stimulus_entry": "env reset() / async reset in idle and active contexts",
        "comparator_obligation": "R-RESET candidate branch; S-RESET-INFLIGHT remains open/deferred",
    },
    "G-CACHE": {
        "requirements": ("R-CACHE", "R-LANE1", "R-SPLIT", "R-BACKPRESSURE", "R-WLINE"),
        "checkpoints": ("C-CACHE", "C-LANE1", "C-SPLIT", "C-BACKPRESSURE", "C-WLINE"),
        "scenarios": ("S-CACHE-LANE0-ALIGN", "S-CACHE-LANE0-GATE-IGNORE", "S-LANE1-NORMAL-PAIR", "S-LANE1-STALL-AND-ORDER", "S-LANE1-UQ-ADDR-REPLACE", "S-SPLIT-SAME-PAGE", "S-SPLIT-UQ-CROSS-PAGE", "S-SPLIT-CAPACITY-ATOMIC", "S-BP-FILL-DRAIN", "S-BP-SAME-CYCLE-REUSE", "S-WLINE-STORE", "S-WLINE-CBO-ZERO", "S-WLINE-CBO-NONZERO"),
        "sampling": "Monitor snapshot at posedge clock after comparator",
        "legal_stimulus_entry": "PSQ/VSQ legal committed cacheable transactions",
        "comparator_obligation": "independent rotate/mask/address/2-slot-FIFO/wline oracles",
        "deferred_or_gap": "S-BP-ASYMMETRIC-READY, S-WLINE-CROSS16-CBOZERO, hasException legal domain",
    },
    "G-CREDIT": {
        "requirements": ("R-CREDIT", "R-RDATAMOVE", "R-UQREADY", "R-VECINACTIVE"),
        "checkpoints": ("C-CREDIT", "C-RDATAMOVE", "C-UQREADY", "C-VECINACTIVE"),
        "scenarios": ("S-CREDIT-DEQ-BOUNDARY", "S-CREDIT-DEQ-INDEPENDENCE", "S-RDATAMOVE-SBUF-ENQ", "S-RDATAMOVE-COMPLETE-A", "S-RDATAMOVE-INACTIVE-PREFIX", "S-UQREADY-MATCH-MISMATCH", "S-VECINACTIVE-PREFIX"),
        "sampling": "Monitor snapshot at posedge clock after comparator",
        "legal_stimulus_entry": "PSQ/VSQ legal deq/rdata transactions and UQ identity fields",
        "comparator_obligation": "independent 7-bit credit ledger, 8-bit SqPtr arithmetic, A/C/B/P event oracle",
        "deferred_or_gap": "S-CREDIT-WRAP-DOMAIN, S-VECINACTIVE-OVERLAP, credit not exported (OBS-11)",
    },
    "G-UNCACHE": {
        "requirements": ("R-UNCACHE", "R-NC", "R-MMIO", "R-MMIOBUSY"),
        "checkpoints": ("C-UNCACHE", "C-NC", "C-MMIO", "C-MMIOBUSY"),
        "scenarios": ("S-UNCACHE-REQ-FIELDS", "S-UNCACHE-ENTRY-GATE", "S-UNCACHE-BACKPRESSURE-HOLD", "S-NC-IDRESP-COMPLETE", "S-NC-WAIT-AND-STRAY-IDRESP", "S-MMIO-RESP-WB", "S-MMIOBUSY-SCOPE"),
        "sampling": "Monitor snapshot at posedge clock after comparator",
        "legal_stimulus_entry": "PSQ/VSQ legal non-cacheable non-CBO transactions",
        "comparator_obligation": "independent request field/FSM/mmioBusy oracle",
        "deferred_or_gap": "S-UNCACHE-PAYLOAD-CHANGE, S-MMIOBUSY-SCOPE contract, id 7-bit and addr split gaps",
    },
    "G-CBO": {
        "requirements": ("R-CBO", "R-FORCEWRITE"), "checkpoints": ("C-CBO", "C-FORCEWRITE"),
        "scenarios": ("S-CBO-ZERO-FLOW", "S-CBO-NONZERO-FLOW", "S-CBO-WAIT-BOUNDARY", "S-FORCEWRITE-HYSTERESIS", "S-FORCEWRITE-RESET-RANGE", "S-WLINE-CBO-ZERO"),
        "sampling": "Monitor snapshot at posedge clock after comparator",
        "legal_stimulus_entry": "PSQ/VSQ CBO items and validCnt boundary sequences",
        "comparator_obligation": "independent CBO state-flow/wait and forceWrite hysteresis oracle",
        "deferred_or_gap": "CBO 2-bit encoding, state1 no-timeout/input-hold, validCnt legal range",
    },
    "G-WB": {
        "requirements": ("R-WB", "R-WB-HOLD", "R-EXC"), "checkpoints": ("C-WB", "C-WB-HOLD", "C-EXC"),
        "scenarios": ("S-WB-MMIO-PAYLOAD", "S-WB-CBO-PAYLOAD", "S-WB-HOLD-CBO-EXC", "S-WB-HOLD-MMIO-CBO-CONFLICT", "S-EXC-CAPTURE-MAP", "S-EXC-STATE3-CLEAR"),
        "sampling": "Monitor snapshot at posedge clock after comparator",
        "legal_stimulus_entry": "uncache write-back and CBO write-back flows",
        "comparator_obligation": "independent payload, exception register and valid-alignment oracle",
        "deferred_or_gap": "R-WB-HOLD open/OBS-15 payload hold and abnormal bit clear conflict",
    },
    "G-IDLE": {
        "requirements": ("R-IDLE", "R-DOMAIN"), "checkpoints": ("C-IDLE", "C-DOMAIN"),
        "scenarios": ("S-IDLE-PATH-GATES", "S-IDLE-OUT-OF-STATE-HANDSHAKES", "S-DOMAIN-CONFORMANCE", "S-DOMAIN-UNCONFIRMED-BOUNDARIES", "S-VECINACTIVE-PREFIX"),
        "sampling": "Monitor snapshot at posedge clock after comparator",
        "legal_stimulus_entry": "derived-domain PSQ/VSQ/UQ legal transactions and out-of-state handshake injections",
        "comparator_obligation": "independent per-path enable table and candidate domain mapping",
        "deferred_or_gap": "R-DOMAIN open; unconfirmed boundaries diagnostic only",
    },
}

BIN_SAMPLE_OBLIGATIONS = {
    "sampling_edge": "posedge clock; G-RESET bind uses RisingEdge(clock); other formal groups use Monitor snapshot in the same-cycle consumer path after independent comparison",
    "legal_entry": "each bin is reached only through a legal transaction/sequence described in its CoverPointDef description and the verification spec scenario; unconfirmed domain overlaps stay in AUX_DOMAIN_DIAGNOSTIC with capture=False",
    "comparator": "each sampled bin is paired with the independent oracle/comparator listed for its checkpoint in docs/spec/design/DeqModule.md and docs/spec/verification/DeqModule.md; bin hit alone is not hardware PASS",
}


def bind_reset_group(dut, *, clock=None, instance="DeqModule.G-RESET", capture=True):
    """Instantiate and passively bind the G-RESET group to real top-level pins.

    The coverage runtime requires the sampling trigger clock to be the same
    XClock object owned by the Execution backend (dut.GetXClock()); passing the
    XData clock pin here is rejected for functional (non-selftest) collection.
    """
    group = RESET_GROUP.instantiate(instance, capture=capture)
    fields = {key: getattr(dut, RAW_PIN_SPECS[key]) for key in RESET_POINT_KEYS}
    if clock is None:
        clock = dut.GetXClock()
    group.bind(
        trigger=RisingEdge(clock),
        fields=fields,
        strategy="auto",
        contract="DeqModule.G-RESET signal-bind coverage",
    )
    return group


def build_reset_execution(backend, dut, *, instance="DeqModule.G-RESET"):
    """Return an Execution holding the bound G-RESET coverage group."""
    group = bind_reset_group(
        dut, clock=backend.clock, instance=instance, capture=True
    )
    return Execution(backend, coverage=[group])


def create_snapshot_groups(*, prefix="DeqModule", capture=True, run_id=None, run_metadata=None):
    """Instantiate the Monitor-snapshot formal groups (G-CACHE..G-IDLE)."""
    return {
        gid: FORMAL_GROUPS[gid].instantiate(
            f"{prefix}.{gid}",
            capture=capture,
            run_id=run_id,
            run_metadata=run_metadata,
            contract=f"DeqModule.{gid} monitor-snapshot coverage",
        )
        for gid in SNAPSHOT_GROUP_IDS
    }


def create_auxiliary_group(*, instance="DeqModule.AUX-DOMAIN-DIAGNOSTIC"):
    """Instantiate the capture=False auxiliary diagnostic group."""
    return AUX_DIAGNOSTIC_GROUP.instantiate(instance, capture=False)


def sample_formal_snapshot(groups, snapshot, *, metadata=None):
    """Sample all snapshot groups from one compared, same-cycle snapshot.

    groups: mapping returned by create_snapshot_groups().
    snapshot: raw pin mapping from capture_raw_snapshot() or an already derived
              snapshot; derived fields are computed once and sliced per group.
    """
    derived = derive_snapshot(snapshot)
    results = {}
    for gid, group in groups.items():
        keys = FORMAL_POINT_KEYS[gid]
        payload = {key: derived.get(key, 0) for key in keys}
        results[gid] = group.sample(payload, metadata=metadata)
    return results


def sample_auxiliary_snapshot(group, snapshot, *, metadata=None):
    """Sample the capture=False auxiliary group for local diagnostics only."""
    derived = derive_snapshot(snapshot)
    payload = {key: derived.get(key, 0) for key in (point.name for point in AUX_DIAGNOSTIC_GROUP.points)}
    return group.sample(payload, metadata=metadata)


def coverage_schema():
    """Return the immutable schema summaries (useful for consistency selftest)."""
    return {gid: definition.to_dict() for gid, definition in FORMAL_GROUPS.items()}


def all_checkpoint_ids():
    """Return checkpoint IDs referenced by descriptions in this module."""
    import re
    ids = set()
    for definition in list(FORMAL_GROUPS.values()) + [AUX_DIAGNOSTIC_GROUP]:
        ids.update(re.findall(r"C-[A-Z0-9-]+", definition.description))
        for point in definition.points:
            ids.update(re.findall(r"C-[A-Z0-9-]+", point.description))
        for cross in definition.crosses:
            ids.update(re.findall(r"C-[A-Z0-9-]+", getattr(cross, "description", "")))
    return ids
