"""Independent input-derived semantics and expected outputs for LoadUnitS3.

Every formula here is derived from the project design specification
(ut_project/docs/spec/design/LoadUnitS3.md, basis=inferred/open) and the
verification specification scenarios.  It never reads a DUT output to build an
expected value.  Fields whose contract is open/conflicted (for example
lqWrite_bits_specialModeRequest, trigger==1 in s3Exception, missing exported
fields) are deliberately excluded and recorded as open rather than silently
guessed.  This module supplies shared classification for the environment
checker and coverage adapter; it is not a claim that the DUT is correct.
"""

from __future__ import annotations

from typing import Any, Mapping


EXC_BITS = (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)
CAUSE_BITS = (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11)
CAUSE_PRIORITY = (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11)


class UnknownSignalValue(ValueError):
    """A required real port value was unknown (X/Z) or absent."""


def _bit(value: Any, label: str) -> int:
    if value is None:
        raise UnknownSignalValue(f"{label} is unknown (X/Z) or missing")
    if not isinstance(value, int):
        raise UnknownSignalValue(f"{label} is not an integer: {value!r}")
    return int(value) & 1


def inp(inputs: Mapping[str, Any], name: str) -> int:
    if name not in inputs:
        raise UnknownSignalValue(f"input snapshot missing {name}")
    value = inputs[name]
    if value is None:
        raise UnknownSignalValue(f"input {name} is unknown (X/Z)")
    if not isinstance(value, int):
        raise UnknownSignalValue(f"input {name} is not an integer: {value!r}")
    return value


def out(outputs: Mapping[str, Any], name: str) -> int:
    if name not in outputs:
        raise UnknownSignalValue(f"output snapshot missing {name}")
    value = outputs[name]
    if value is None:
        raise UnknownSignalValue(f"output {name} is unknown (X/Z)")
    if not isinstance(value, int):
        raise UnknownSignalValue(f"output {name} is not an integer: {value!r}")
    return value


def head(inputs: Mapping[str, Any], suffix: str) -> int:
    return inp(inputs, "io_pipeIn_bits_" + suffix)


def concat(inputs: Mapping[str, Any], suffix: str) -> int:
    return inp(inputs, "io_unalignConcat_bits_" + suffix)


def derived_inputs(inputs: Mapping[str, Any]) -> dict[str, int]:
    """Compute independent input-derived controls for one cycle."""
    pipe_in_valid = _bit(inp(inputs, "io_pipeIn_valid"), "io_pipeIn_valid")
    redirect_valid = _bit(inp(inputs, "io_redirect_valid"), "io_redirect_valid")
    concat_valid = _bit(inp(inputs, "io_unalignConcat_valid"), "io_unalignConcat_valid")
    concat_has_exc = _bit(concat(inputs, "hasException"), "concat.hasException")
    concat_cause_or_r = _bit(concat(inputs, "causeOrR"), "concat.causeOrR")
    unalign_head = _bit(head(inputs, "unalignHead"), "pipeIn.unalignHead")
    unalign_tail_valid = _bit(inp(inputs, "io_unalignTailValid"), "io_unalignTailValid")
    cancel_t = unalign_head & unalign_tail_valid

    # redirect kill formula (R-KILL-001, inferred)
    rflag = _bit(head(inputs, "uop_robIdx_flag"), "robIdx_flag")
    rval = head(inputs, "uop_robIdx_value")
    risformer = _bit(head(inputs, "uop_robIdx_isFormer"), "robIdx_isFormer")
    dlevel = _bit(inp(inputs, "io_redirect_bits_level"), "redirect.level")
    dflag = _bit(inp(inputs, "io_redirect_bits_robIdx_flag"), "redirect.robIdx_flag")
    dval = inp(inputs, "io_redirect_bits_robIdx_value")
    disformer = _bit(inp(inputs, "io_redirect_bits_robIdx_isFormer"), "redirect.robIdx_isFormer")
    same_flag = int(rflag == dflag)
    same_value = int(rval == dval)
    same_rob = same_flag & same_value
    former_term = same_rob & (1 - risformer) & disformer
    ring_term = rflag ^ dflag ^ int(rval > dval)
    kill = int(bool(redirect_valid) and bool(
        (dlevel & same_rob & int(risformer == disformer)) or ring_term or former_term
    ))
    ring_compare = int(bool(redirect_valid) and bool(ring_term))
    is_former_boundary = int(bool(redirect_valid) and bool(former_term))

    # dcache fault and ECC replay (R-FAULT-001, inferred; trigger conflict open)
    cache_error_enable = _bit(inp(inputs, "io_csrCtrl_cacheErrorEnable"), "cacheErrorEnable")
    trouble_maker = _bit(head(inputs, "troubleMaker"), "troubleMaker")
    dcache_denied_i = _bit(inp(inputs, "io_dcacheDenied"), "dcacheDenied")
    dcache_corrupt_i = _bit(inp(inputs, "io_dcacheCorrupt"), "dcacheCorrupt")
    dcache_error_i = _bit(inp(inputs, "io_dcacheError"), "dcacheError")
    dcache_replay = _bit(inp(inputs, "io_dcacheReplay"), "dcacheReplay")
    dcache_gate = cache_error_enable & trouble_maker
    dcache_denied = dcache_gate & dcache_denied_i
    dcache_corrupt = dcache_gate & (dcache_corrupt_i | dcache_error_i)
    dcache_fault = dcache_denied | dcache_corrupt
    head_exc_5 = _bit(head(inputs, "uop_exceptionVec_5"), "exceptionVec_5")
    head_exc_19 = _bit(head(inputs, "uop_exceptionVec_19"), "exceptionVec_19")
    s3_exception_vec_5 = head_exc_5 | dcache_denied
    s3_exception_vec_19 = (head_exc_19 | dcache_corrupt) & (1 - dcache_denied)
    exc_terms = [
        _bit(head(inputs, "uop_exceptionVec_23"), "exceptionVec_23"),
        _bit(head(inputs, "uop_exceptionVec_21"), "exceptionVec_21"),
        s3_exception_vec_19,
        _bit(head(inputs, "uop_exceptionVec_15"), "exceptionVec_15"),
        _bit(head(inputs, "uop_exceptionVec_13"), "exceptionVec_13"),
        _bit(head(inputs, "uop_exceptionVec_7"), "exceptionVec_7"),
        _bit(head(inputs, "uop_exceptionVec_6"), "exceptionVec_6"),
        s3_exception_vec_5,
        _bit(head(inputs, "uop_exceptionVec_4"), "exceptionVec_4"),
        _bit(head(inputs, "uop_exceptionVec_3"), "exceptionVec_3"),
    ]
    s3_exception = int(any(exc_terms))
    e_tail_select = concat_valid & concat_has_exc
    exception_merged = s3_exception | e_tail_select
    ecc_replay = trouble_maker & dcache_replay & (1 - exception_merged)

    cause_5_corrected = _bit(head(inputs, "cause_5"), "cause_5") | ecc_replay
    cause_or_r_corrected = _bit(head(inputs, "causeOrR"), "causeOrR") | ecc_replay
    s3_should_wakeup = _bit(head(inputs, "shouldWakeup"), "shouldWakeup") & (1 - dcache_fault) & (1 - ecc_replay)
    s3_should_writeback = (_bit(head(inputs, "shouldWriteback"), "shouldWriteback") | dcache_fault) & (1 - ecc_replay)
    concat_should_wakeup = _bit(concat(inputs, "shouldWakeup"), "concat.shouldWakeup")
    should_wakeup_merged = s3_should_wakeup & ((1 - concat_valid) | concat_should_wakeup)
    concat_head_always_wb = _bit(concat(inputs, "headAlwaysWriteback"), "concat.headAlwaysWriteback")
    concat_wb_dep_tail = _bit(concat(inputs, "writebackDependOnTail"), "concat.writebackDependOnTail")
    should_writeback_merged = pipe_in_valid & (
        (concat_head_always_wb | (concat_wb_dep_tail & s3_should_writeback))
        if concat_valid else s3_should_writeback
    )
    vec_wen = _bit(head(inputs, "uop_vecWen"), "vecWen")
    ldout_valid = should_writeback_merged & (1 - vec_wen) & (1 - cancel_t)
    vldout_valid = should_writeback_merged & vec_wen & (1 - cancel_t)
    update_addr_valid = ldout_valid | vldout_valid

    # replay / RR
    should_fast_replay = _bit(head(inputs, "shouldFastReplay"), "shouldFastReplay")
    rr_bank = _bit(head(inputs, "rrBankConflictFastReplay"), "rrBankConflictFastReplay")
    rr_grant = _bit(head(inputs, "rrBankConflictFastReplayGrant"), "rrBankConflictFastReplayGrant")
    allow_rr = (1 - (should_fast_replay & rr_bank)) | rr_grant
    fast_replay_valid = (
        pipe_in_valid & (1 - kill) & (1 - exception_merged)
        & should_fast_replay & allow_rr & (1 - ecc_replay)
    )
    fast_replay_ready = _bit(inp(inputs, "io_fastReplay_ready"), "fastReplay_ready")
    fast_replay_accepted = fast_replay_valid & fast_replay_ready
    lq_write_valid = pipe_in_valid & (1 - (1 - exception_merged) * should_fast_replay * fast_replay_ready * allow_rr * (1 - ecc_replay)) & (1 - cancel_t)

    # rollback
    rar_nuke_valid = _bit(inp(inputs, "io_rarNukeQueryResp_valid"), "rarNukeQueryResp_valid")
    rar_nuke_bits = _bit(inp(inputs, "io_rarNukeQueryResp_bits_nuke"), "rarNukeQueryResp_bits_nuke")
    ldld_vio_en = _bit(inp(inputs, "io_csrCtrl_ldldVioCheckEnable"), "ldldVioCheckEnable")
    pipe_match_invalid = _bit(head(inputs, "matchInvalid"), "pipeIn.matchInvalid")
    s3_rar_violation = rar_nuke_valid & rar_nuke_bits & ldld_vio_en & (1 - s3_exception)
    s3_match_invalid = pipe_match_invalid & (1 - s3_exception)
    concat_match_invalid = _bit(concat(inputs, "matchInvalid"), "concat.matchInvalid")
    concat_should_rar_violation = _bit(concat(inputs, "shouldRarViolation"), "concat.shouldRarViolation")
    match_invalid_merged = s3_match_invalid | (concat_valid & concat_match_invalid)
    rollback_valid = pipe_in_valid & (
        s3_rar_violation | (concat_valid & concat_should_rar_violation) | match_invalid_merged
    ) & (1 - cancel_t)

    # revoke
    s3_revoke = s3_exception | cause_or_r_corrected
    s4_head_revoke = concat_has_exc | concat_cause_or_r
    revoke_last_cycle = s3_revoke | (concat_valid & s4_head_revoke)
    revoke_last_last_cycle = concat_valid & (1 - s4_head_revoke) & s3_revoke

    # exceptionInfo
    uncache_replay = _bit(head(inputs, "uncacheReplay"), "uncacheReplay")
    nc_replay = _bit(head(inputs, "ncReplay"), "ncReplay")
    is_mmio_replay = uncache_replay & (1 - nc_replay)
    exception_info_valid = ldout_valid & (1 - is_mmio_replay)

    # cancel signal
    instr_type = head(inputs, "accessType_instrType")
    instr_type0_scalar = instr_type & 1
    io_cancel = pipe_in_valid & (cancel_t | ((1 - should_wakeup_merged) & instr_type0_scalar))

    # pipeOut valid (next edge)
    pipe_out_valid_next = int(bool(pipe_in_valid) and bool(cancel_t) and not bool(kill))

    return {
        "pipe_in_valid": pipe_in_valid,
        "redirect_valid": redirect_valid,
        "concat_valid": concat_valid,
        "concat_has_exception": concat_has_exc,
        "concat_cause_or_r": concat_cause_or_r,
        "unalign_head": unalign_head,
        "unalign_tail_valid": unalign_tail_valid,
        "cancel_t": cancel_t,
        "same_flag": same_flag,
        "same_value": same_value,
        "same_rob_index": same_rob,
        "former_term": former_term,
        "ring_term": ring_term,
        "ring_compare": ring_compare,
        "is_former_boundary": is_former_boundary,
        "kill": kill,
        "cache_error_enable": cache_error_enable,
        "trouble_maker": trouble_maker,
        "dcache_denied_i": dcache_denied_i,
        "dcache_corrupt_i": dcache_corrupt_i,
        "dcache_error_i": dcache_error_i,
        "dcache_replay": dcache_replay,
        "dcache_denied": dcache_denied,
        "dcache_corrupt": dcache_corrupt,
        "dcache_fault": dcache_fault,
        "head_exception_vec_5": head_exc_5,
        "head_exception_vec_19": head_exc_19,
        "s3_exception_vec_5": s3_exception_vec_5,
        "s3_exception_vec_19": s3_exception_vec_19,
        "s3_exception": s3_exception,
        "e_tail_select": e_tail_select,
        "exception_merged": exception_merged,
        "ecc_replay": ecc_replay,
        "cause_5_corrected": cause_5_corrected,
        "cause_or_r_corrected": cause_or_r_corrected,
        "s3_should_wakeup": s3_should_wakeup,
        "s3_should_writeback": s3_should_writeback,
        "should_wakeup_merged": should_wakeup_merged,
        "should_writeback_merged": should_writeback_merged,
        "vec_wen": vec_wen,
        "ldout_valid": ldout_valid,
        "vldout_valid": vldout_valid,
        "update_addr_valid": update_addr_valid,
        "should_fast_replay": should_fast_replay,
        "rr_bank": rr_bank,
        "rr_grant": rr_grant,
        "allow_rr": allow_rr,
        "fast_replay_valid": fast_replay_valid,
        "fast_replay_ready": fast_replay_ready,
        "fast_replay_accepted": fast_replay_accepted,
        "lq_write_valid": lq_write_valid,
        "rar_nuke_valid": rar_nuke_valid,
        "rar_nuke_bits": rar_nuke_bits,
        "ldld_vio_check_enable": ldld_vio_en,
        "pipe_match_invalid": pipe_match_invalid,
        "s3_rar_violation": s3_rar_violation,
        "s3_match_invalid": s3_match_invalid,
        "concat_match_invalid": concat_match_invalid,
        "concat_should_rar_violation": concat_should_rar_violation,
        "match_invalid_merged": match_invalid_merged,
        "rollback_valid": rollback_valid,
        "s3_revoke": s3_revoke,
        "s4_head_revoke": s4_head_revoke,
        "revoke_last_cycle": revoke_last_cycle,
        "revoke_last_last_cycle": revoke_last_last_cycle,
        "uncache_replay": uncache_replay,
        "nc_replay": nc_replay,
        "is_mmio_replay": is_mmio_replay,
        "exception_info_valid": exception_info_valid,
        "instr_type": instr_type,
        "instr_type0_scalar": instr_type0_scalar,
        "io_cancel": io_cancel,
        "pipe_out_valid_next": pipe_out_valid_next,
    }


def merged_exception_vector(inputs: Mapping[str, Any], d: Mapping[str, int] | None = None) -> dict[int, int]:
    d = d if d is not None else derived_inputs(inputs)
    tail = d["e_tail_select"]
    result: dict[int, int] = {}
    for bit in EXC_BITS:
        if tail:
            result[bit] = _bit(concat(inputs, f"uop_exceptionVec_{bit}"), f"concat.exceptionVec_{bit}")
        elif bit == 5:
            result[bit] = d["s3_exception_vec_5"]
        elif bit == 19:
            result[bit] = d["s3_exception_vec_19"]
        else:
            result[bit] = _bit(head(inputs, f"uop_exceptionVec_{bit}"), f"exceptionVec_{bit}")
    return result


def merged_exception_fields(inputs: Mapping[str, Any], d: Mapping[str, int] | None = None) -> dict[str, int]:
    d = d if d is not None else derived_inputs(inputs)
    tail = d["e_tail_select"]
    if tail:
        return {
            "fullva": concat(inputs, "fullva"),
            "gpaddr": concat(inputs, "gpaddr"),
            "isForVSnonLeafPTE": _bit(concat(inputs, "isForVSnonLeafPTE"), "concat.isForVSnonLeafPTE"),
            "vaNeedExt": _bit(concat(inputs, "tlbException_vaNeedExt"), "concat.vaNeedExt"),
            "trigger": concat(inputs, "uop_trigger"),
        }
    return {
        "fullva": head(inputs, "fullva"),
        "gpaddr": head(inputs, "gpaddr"),
        "isForVSnonLeafPTE": _bit(head(inputs, "isForVSnonLeafPTE"), "pipeIn.isForVSnonLeafPTE"),
        "vaNeedExt": _bit(head(inputs, "tlbException_vaNeedExt"), "pipeIn.vaNeedExt"),
        "trigger": head(inputs, "uop_trigger"),
    }


def selected_lq_addr(inputs: Mapping[str, Any], d: Mapping[str, int] | None = None) -> dict[str, int]:
    d = d if d is not None else derived_inputs(inputs)
    if d["concat_valid"]:
        return {
            "vaddr": concat(inputs, "vaddr"),
            "mask": concat(inputs, "mask"),
            "paddr": concat(inputs, "paddr"),
        }
    return {
        "vaddr": head(inputs, "vaddr"),
        "mask": head(inputs, "mask"),
        "paddr": head(inputs, "paddr"),
    }


def selected_causes(inputs: Mapping[str, Any], d: Mapping[str, int] | None = None) -> dict[int, int]:
    d = d if d is not None else derived_inputs(inputs)
    if d["concat_valid"] & d["concat_cause_or_r"]:
        return {bit: _bit(concat(inputs, f"cause_{bit}"), f"concat.cause_{bit}") for bit in CAUSE_BITS}
    causes = {bit: _bit(head(inputs, f"cause_{bit}"), f"cause_{bit}") for bit in CAUSE_BITS}
    causes[5] = causes[5] | d["ecc_replay"]
    return causes


def cause_onehot(causes: Mapping[int, int]) -> tuple[dict[int, int], int]:
    active = [bit for bit in CAUSE_PRIORITY if causes.get(bit, 0)]
    winner = active[0] if active else 13
    bits = {index: 0 for index in range(13)}
    if active:
        bits[winner] = 1
    return bits, winner


def _put_bits(target: dict[str, int], prefix: str, bits: Mapping[int, int], sep: str = "_") -> None:
    for bit, value in bits.items():
        target[f"{prefix}{sep}{bit}"] = value


def expected_comb_outputs(inputs: Mapping[str, Any]) -> dict[str, int]:
    """Expected combinational outputs from the inferred design contract.

    Excludes open/conflicted fields (specialModeRequest) and unexported fields.
    """
    d = derived_inputs(inputs)
    merged_exc = merged_exception_vector(inputs, d)
    merged_fields = merged_exception_fields(inputs, d)
    addr = selected_lq_addr(inputs, d)
    causes = selected_causes(inputs, d)
    cause_bits, cause_winner = cause_onehot(causes)
    res: dict[str, int] = {}

    # ---- ldout / vldout ----
    rob_flag = _bit(head(inputs, "uop_robIdx_flag"), "robIdx_flag")
    rob_value = head(inputs, "uop_robIdx_value")
    rob_former = _bit(head(inputs, "uop_robIdx_isFormer"), "robIdx_isFormer")
    res["io_ldout_toRob_valid"] = d["ldout_valid"]
    res["io_vldout_toRob_valid"] = d["vldout_valid"]
    for prefix in ("io_ldout_toRob_bits_", "io_vldout_toRob_bits_"):
        res[prefix + "robIdx_flag"] = rob_flag
        res[prefix + "robIdx_value"] = rob_value
        res[prefix + "robIdx_isFormer"] = rob_former
        _put_bits(res, prefix + "exceptionVec", merged_exc)
        res[prefix + "trigger"] = merged_fields["trigger"]
    res["io_ldout_toRob_bits_debugInfo_isMMIO"] = d["uncache_replay"] & (1 - d["nc_replay"])
    res["io_ldout_toRob_bits_debugInfo_isNCIO"] = d["uncache_replay"] & d["nc_replay"] & _bit(head(inputs, "pmp_mmio"), "pmp_mmio")

    # ---- RF writes and wakeup ----
    pdest = head(inputs, "uop_pdest")
    wake = d["should_wakeup_merged"] & d["pipe_in_valid"] & (1 - d["cancel_t"])
    res["io_ldout_toIntRf_valid"] = _bit(head(inputs, "uop_rfWen"), "rfWen") & wake
    res["io_ldout_toFpRf_valid"] = _bit(head(inputs, "uop_fpWen"), "fpWen") & wake
    res["io_vldout_toVecRf_valid"] = d["vec_wen"] & wake
    res["io_vldout_toV0Rf_valid"] = _bit(head(inputs, "uop_v0Wen"), "v0Wen") & wake
    res["io_vldS3WakeUp_wen"] = d["vec_wen"] & wake
    res["io_vldS3WakeUp_pdest"] = pdest & 0x7F
    res["io_ldout_toIntRf_bits_pdest"] = pdest
    res["io_ldout_toFpRf_bits_pdest"] = pdest
    res["io_vldout_pdest"] = pdest

    # ---- LQ write ----
    res["io_lqWrite_valid"] = d["lq_write_valid"]
    lq = "io_lqWrite_bits_"
    _put_bits(res, lq + "uop_exceptionVec", merged_exc)
    uop_fields = (
        "isRVC", "ftqPtr_flag", "ftqPtr_value", "ftqOffset", "fuOpType",
        "rfWen", "fpWen", "vecWen", "v0Wen", "pdest",
        "robIdx_flag", "robIdx_value", "robIdx_isFormer", "storeSetHit",
        "waitSqIdx_first_flag", "waitSqIdx_second_flag", "waitSqIdx_value",
        "loadWaitBit", "loadWaitStrict", "lqIdx_flag", "lqIdx_value",
        "sqIdx_first_flag", "sqIdx_second_flag", "sqIdx_value",
    )
    for field in uop_fields:
        res[lq + "uop_" + field] = head(inputs, "uop_" + field)
    res[lq + "vaddr"] = addr["vaddr"]
    res[lq + "paddr"] = addr["paddr"]
    res[lq + "mask"] = addr["mask"]
    res[lq + "fullva"] = merged_fields["fullva"]
    res[lq + "gpaddr"] = merged_fields["gpaddr"]
    res[lq + "isForVSnonLeafPTE"] = merged_fields["isForVSnonLeafPTE"]
    res[lq + "nc"] = _bit(head(inputs, "nc"), "nc") | (d["uncache_replay"] & d["nc_replay"])
    res[lq + "mmio"] = _bit(head(inputs, "mmio"), "mmio")
    res[lq + "memBackTypeMM"] = 1 - _bit(head(inputs, "pmp_mmio"), "pmp_mmio")
    res[lq + "isHyper"] = _bit(head(inputs, "tlbException_isHyper"), "isHyper")
    res[lq + "isvec"] = (d["instr_type"] >> 1) & 1
    res[lq + "alignedType"] = head(inputs, "size")
    entrance = head(inputs, "entrance")
    c_entrance = concat(inputs, "entrance")
    res[lq + "isLoadReplay"] = (
        ((entrance >> 1) & 1) | ((entrance >> 3) & 1)
        | ((((c_entrance >> 1) & 1) | ((c_entrance >> 3) & 1)) & d["concat_valid"])
    )
    concat_cause6_sel = d["concat_valid"] & _bit(concat(inputs, "cause_6"), "concat.cause_6")
    res[lq + "handledByMSHR"] = _bit(concat(inputs, "handledByMSHR"), "concat.handledByMSHR") if concat_cause6_sel else _bit(head(inputs, "handledByMSHR"), "handledByMSHR")
    res[lq + "schedIndex"] = concat(inputs, "replayQueueIdx") if d["concat_valid"] else head(inputs, "replayQueueIdx")
    res[lq + "updateAddrValid"] = d["update_addr_valid"]
    res[lq + "rep_info_mshr_id"] = concat(inputs, "mshrId") if concat_cause6_sel else head(inputs, "mshrId")
    for side in ("data_inv_sq_idx", "addr_inv_sq_idx"):
        src = "dataInvalidSqIdx" if side.startswith("data") else "addrInvalidSqIdx"
        for field in ("first_flag", "second_flag", "value"):
            res[lq + "rep_info_" + side + "_" + field] = head(inputs, "uop_" + src + "_" + field) if False else head(inputs, src + "_" + field)
    res[lq + "rep_info_last_beat"] = (addr["paddr"] >> 5) & 1
    res[lq + "rep_info_need_rep"] = (d["concat_valid"] & d["concat_cause_or_r"]) | d["cause_or_r_corrected"]
    for bit in range(13):
        res[lq + f"rep_info_cause_{bit}"] = cause_bits[bit]
    use_s4 = d["concat_valid"] & d["concat_cause_or_r"]
    res[lq + "rep_info_tlb_id"] = concat(inputs, "tlbId") if use_s4 else head(inputs, "tlbId")
    res[lq + "rep_info_tlb_full"] = _bit(concat(inputs, "tlbFull"), "concat.tlbFull") if use_s4 else _bit(head(inputs, "tlbFull"), "tlbFull")
    res[lq + "rep_info_rep_from_unalign_head"] = use_s4
    # lqWrite_bits_specialModeRequest intentionally excluded (R-SPECIAL-001 open conflict)

    # ---- fastReplay ----
    res["io_fastReplay_valid"] = d["fast_replay_valid"]
    fr = "io_fastReplay_bits_"
    for field in (
        "entrance", "accessType_instrType", "accessType_pftType", "accessType_pftCoh",
        "uop_exceptionVec_23", "uop_exceptionVec_19", "uop_exceptionVec_15",
        "uop_exceptionVec_7", "uop_exceptionVec_6",
        "uop_isRVC", "uop_ftqPtr_flag", "uop_ftqPtr_value", "uop_ftqOffset",
        "uop_fuOpType", "uop_rfWen", "uop_fpWen", "uop_vecWen", "uop_v0Wen",
        "uop_pdest", "uop_robIdx_flag", "uop_robIdx_value", "uop_robIdx_isFormer",
        "uop_storeSetHit", "uop_waitSqIdx_first_flag", "uop_waitSqIdx_second_flag",
        "uop_waitSqIdx_value", "uop_loadWaitBit", "uop_loadWaitStrict",
        "uop_lqIdx_flag", "uop_lqIdx_value", "uop_sqIdx_first_flag",
        "uop_sqIdx_second_flag", "uop_sqIdx_value",
        "vaddr", "fullva", "size", "mask", "paddr", "mshrId", "replayQueueIdx",
        "uncacheReplay", "ncReplay",
    ):
        res[fr + field] = head(inputs, field)

    # ---- revoke ----
    res["io_revokeLastCycle"] = d["revoke_last_cycle"]
    res["io_revokeLastLastCycle"] = d["revoke_last_last_cycle"]

    # ---- rollback ----
    res["io_rollback_valid"] = d["rollback_valid"]
    rb = "io_rollback_bits_"
    res[rb + "ftqIdx_flag"] = _bit(head(inputs, "uop_ftqPtr_flag"), "ftqPtr_flag")
    res[rb + "ftqIdx_value"] = head(inputs, "uop_ftqPtr_value")
    res[rb + "ftqOffset"] = head(inputs, "uop_ftqOffset")
    res[rb + "isRVC"] = _bit(head(inputs, "uop_isRVC"), "isRVC")
    res[rb + "level"] = d["match_invalid_merged"]
    res[rb + "robIdx_flag"] = rob_flag
    res[rb + "robIdx_value"] = rob_value
    res[rb + "robIdx_isFormer"] = rob_former

    # ---- exceptionInfo ----
    res["io_exceptionInfo_valid"] = d["exception_info_valid"]
    ei = "io_exceptionInfo_bits_"
    res[ei + "robIdx_flag"] = rob_flag
    res[ei + "robIdx_value"] = rob_value
    res[ei + "robIdx_isFormer"] = rob_former
    _put_bits(res, ei + "exceptionVec", merged_exc)
    res[ei + "vaddr"] = merged_fields["fullva"]
    res[ei + "vaNeedExt"] = merged_fields["vaNeedExt"]
    res[ei + "isHyper"] = _bit(head(inputs, "tlbException_isHyper"), "isHyper")
    res[ei + "gpaddr"] = merged_fields["gpaddr"]
    res[ei + "isForVSnonLeafPTE"] = merged_fields["isForVSnonLeafPTE"]

    # ---- cancel / pipeOut valid ----
    res["io_cancel"] = d["io_cancel"]
    res["io_pipeOut_valid"] = d["pipe_out_valid_next"]

    # ---- pipeOut bits (registered head + s3 corrected) ----
    po = "io_pipeOut_bits_"
    res[po + "entrance"] = entrance
    for bit in EXC_BITS:
        if bit == 5:
            res[po + f"uop_exceptionVec_{bit}"] = d["s3_exception_vec_5"]
        elif bit == 19:
            res[po + f"uop_exceptionVec_{bit}"] = d["s3_exception_vec_19"]
        else:
            res[po + f"uop_exceptionVec_{bit}"] = _bit(head(inputs, f"uop_exceptionVec_{bit}"), f"exceptionVec_{bit}")
    res[po + "uop_trigger"] = head(inputs, "uop_trigger")
    for field in ("vaddr", "fullva", "mask", "paddr", "gpaddr", "mshrId", "replayQueueIdx"):
        res[po + field] = head(inputs, field)
    res[po + "tlbException_vaNeedExt"] = _bit(head(inputs, "tlbException_vaNeedExt"), "vaNeedExt")
    res[po + "isForVSnonLeafPTE"] = _bit(head(inputs, "isForVSnonLeafPTE"), "isForVSnonLeafPTE")
    for bit in CAUSE_BITS:
        if bit == 5:
            res[po + f"cause_{bit}"] = d["cause_5_corrected"]
        else:
            res[po + f"cause_{bit}"] = _bit(head(inputs, f"cause_{bit}"), f"cause_{bit}")
    res[po + "specialModeReplay"] = _bit(head(inputs, "specialModeReplay"), "specialModeReplay")
    res[po + "handledByMSHR"] = _bit(head(inputs, "handledByMSHR"), "handledByMSHR")
    res[po + "tlbId"] = head(inputs, "tlbId")
    res[po + "tlbFull"] = _bit(head(inputs, "tlbFull"), "tlbFull")
    res[po + "causeOrR"] = d["cause_or_r_corrected"]
    res[po + "matchInvalid"] = d["s3_match_invalid"]
    res[po + "shouldWakeup"] = d["s3_should_wakeup"]
    res[po + "hasException"] = d["s3_exception"]
    res[po + "headAlwaysWriteback"] = d["s3_exception"] | d["s3_match_invalid"]
    res[po + "writebackDependOnTail"] = (
        d["s3_should_writeback"] & (1 - d["s3_exception"]) & (1 - d["s3_match_invalid"])
    )
    res[po + "shouldRarViolation"] = d["s3_rar_violation"]

    return res


__all__ = [
    "EXC_BITS",
    "CAUSE_BITS",
    "CAUSE_PRIORITY",
    "UnknownSignalValue",
    "inp",
    "out",
    "head",
    "concat",
    "derived_inputs",
    "merged_exception_vector",
    "merged_exception_fields",
    "selected_lq_addr",
    "selected_causes",
    "cause_onehot",
    "expected_comb_outputs",
];
