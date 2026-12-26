"""Build formal coverage snapshots from the single observed snapshot path.

The environment monitor captures one immutable CycleSnapshot per phase.  After
the independent checker compares that snapshot, this adapter derives the
classification fields required by ut_project/coverage.py from real input and
output port values plus bounded history.  Missing/unknown fields raise instead
of being silently defaulted.  Auxiliary open/conflict observations are not
included here (they use AuxiliaryCoverage with capture=False).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .monitor import CycleSnapshot
from .semantics import (
    CAUSE_PRIORITY,
    UnknownSignalValue,
    cause_onehot,
    concat,
    derived_inputs,
    expected_comb_outputs,
    head,
    inp,
    out,
    selected_causes,
    selected_lq_addr,
)


@dataclass
class HistoryState:
    """Bounded history needed for coverage/obligation classification."""

    prev_edge_snapshot: CycleSnapshot | None = None
    first_capture_seen: bool = False
    reset_seen_high: bool = False
    reset_released: bool = False

    def update(self, comb_snapshot: CycleSnapshot, edge_snapshot: CycleSnapshot | None = None) -> None:
        reset = inp(comb_snapshot.inputs, "reset")
        if reset:
            self.reset_seen_high = True
        elif self.reset_seen_high:
            self.reset_released = True
        if inp(comb_snapshot.inputs, "io_pipeIn_valid"):
            self.first_capture_seen = True
        if edge_snapshot is not None:
            self.prev_edge_snapshot = edge_snapshot


def _I(inputs: Mapping[str, Any], name: str) -> int:
    return inp(inputs, name)


def _O(outputs: Mapping[str, Any], name: str) -> int:
    return out(outputs, name)


def _C(inputs: Mapping[str, Any], suffix: str) -> int:
    return concat(inputs, suffix)


def _H(inputs: Mapping[str, Any], suffix: str) -> int:
    return head(inputs, suffix)


def _writeback_any(outputs: Mapping[str, Any]) -> int:
    names = (
        "io_ldout_toRob_valid", "io_vldout_toRob_valid", "io_lqWrite_valid",
        "io_ldout_toIntRf_valid", "io_ldout_toFpRf_valid",
        "io_vldout_toVecRf_valid", "io_vldout_toV0Rf_valid", "io_rollback_valid",
    )
    return int(any(_O(outputs, name) for name in names))


def _pipeout_bits(snapshot: CycleSnapshot) -> dict[str, int]:
    result = {}
    for name, value in snapshot.outputs.items():
        if not name.startswith("io_pipeOut_bits_"):
            continue
        if value is None:
            raise UnknownSignalValue(f"pipeOut bit {name} is unknown")
        result[name] = value
    return result


def _pipeout_matches_prev(snapshot: CycleSnapshot, prev: CycleSnapshot | None) -> int:
    if prev is None:
        return 0
    current_bits = _pipeout_bits(snapshot)
    prev_bits = _pipeout_bits(prev)
    return int(current_bits == prev_bits)


def _tail_differs_from_head(inputs: Mapping[str, Any]) -> int:
    pairs = (
        ("io_pipeOut_bits_entrance", "entrance"),
        ("io_pipeOut_bits_vaddr", "vaddr"),
        ("io_pipeOut_bits_mask", "mask"),
        ("io_pipeOut_bits_paddr", "paddr"),
        ("io_pipeOut_bits_fullva", "fullva"),
        ("io_pipeOut_bits_gpaddr", "gpaddr"),
    )
    # compare tail input against head input; pipeOut itself is compared by checker
    for _, suffix in pairs:
        if _C(inputs, suffix) != _H(inputs, suffix):
            return 1
    return 0


def build_domain_snapshot(snapshot: CycleSnapshot, history: HistoryState) -> dict[str, int]:
    inputs = snapshot.inputs
    outputs = snapshot.outputs
    reset = _I(inputs, "reset")
    pipe_in_valid = _I(inputs, "io_pipeIn_valid")
    return {
        "reset_asserted": reset,
        "idle_cycle": 1 - pipe_in_valid,
        "pipe_in_valid": pipe_in_valid,
        "pipe_out_valid": _O(outputs, "io_pipeOut_valid"),
        "fast_replay_ready": _I(inputs, "io_fastReplay_ready"),
        "pipe_out_bits_history_valid": int(history.first_capture_seen),
        "reset_release_observed": int(history.reset_released and reset == 0 and pipe_in_valid == 1),
    }


def build_all_snapshots(snapshot: CycleSnapshot, history: HistoryState) -> dict[str, dict[str, int]]:
    """Return the per-group coverage snapshot mapping for one edge snapshot."""
    inputs = snapshot.inputs
    outputs = snapshot.outputs
    d = derived_inputs(inputs)
    exp = expected_comb_outputs(inputs)
    prev = history.prev_edge_snapshot

    pipe_in_valid = d["pipe_in_valid"]
    cancel_t = d["cancel_t"]
    kill = d["kill"]
    pipe_out_valid = _O(outputs, "io_pipeOut_valid")
    writeback_any = _writeback_any(outputs)
    pipe_out_bits_updated = pipe_in_valid
    pipe_out_bits_held = int(
        pipe_in_valid == 0 and _pipeout_matches_prev(snapshot, prev) == 1
    )
    tail_differs = _tail_differs_from_head(inputs)
    head_matches = int(
        d["concat_valid"] == 1
        and all(
            _O(outputs, "io_pipeOut_bits_" + field) == _H(inputs, field)
            for field in ("entrance", "vaddr", "mask", "paddr", "fullva", "gpaddr")
        )
    )
    s3_corrected_present = int(
        all(
            _O(outputs, name) == value
            for name, value in exp.items()
            if name.startswith("io_pipeOut_bits_")
        )
    )

    cause_bits, winner = cause_onehot(selected_causes(inputs, d))
    active_causes = [bit for bit in CAUSE_PRIORITY if selected_causes(inputs, d).get(bit, 0)]
    if len(active_causes) <= 1:
        cause_conflict = 0
    elif max(active_causes) - min(active_causes) == 1:
        cause_conflict = 1
    else:
        cause_conflict = 2

    lq_write_valid = _O(outputs, "io_lqWrite_valid")
    fast_replay_valid = _O(outputs, "io_fastReplay_valid")
    fast_replay_ready = d["fast_replay_ready"]
    fast_replay_accepted = fast_replay_valid & fast_replay_ready
    selected_addr = selected_lq_addr(inputs, d)

    ldout_valid = _O(outputs, "io_ldout_toRob_valid")
    vldout_valid = _O(outputs, "io_vldout_toRob_valid")
    update_addr_valid = _O(outputs, "io_lqWrite_bits_updateAddrValid")
    revoke_last_cycle = _O(outputs, "io_revokeLastCycle")
    revoke_last_last_cycle = _O(outputs, "io_revokeLastLastCycle")
    rollback_valid = _O(outputs, "io_rollback_valid")
    rollback_level = _O(outputs, "io_rollback_bits_level")
    exception_info_valid = _O(outputs, "io_exceptionInfo_valid")
    debug_is_mmio = _O(outputs, "io_ldout_toRob_bits_debugInfo_isMMIO")
    debug_is_ncio = _O(outputs, "io_ldout_toRob_bits_debugInfo_isNCIO")
    pdest = _H(inputs, "uop_pdest")
    pdest_bit7 = (pdest >> 7) & 1
    pdest_low7_nonzero = int((pdest & 0x7F) != 0)
    if pdest == 0x00:
        pdest_sample_class = 0
    elif pdest == 0x7F:
        pdest_sample_class = 1
    elif pdest == 0x80:
        pdest_sample_class = 2
    elif pdest == 0xA5:
        pdest_sample_class = 3
    else:
        pdest_sample_class = (pdest_bit7 << 1) | pdest_low7_nonzero

    same_rob = d["same_rob_index"]
    ring_compare = d["ring_compare"]
    is_former_boundary = d["is_former_boundary"]
    kill_writeback_mode = (kill << 1) | writeback_any
    # R-KILL-001/R-REPLAY-001/R-REG-001: kill=1 structurally forces both
    # fastReplay_valid=0 and next-cycle pipeOutValid=0, so "only one output
    # suppressed" classes are unreachable.  Classify the would-be request
    # context instead: 0=no kill, 1=fastReplay-only request, 2=pipeOut-only
    # request, 3=both requests, 4=kill with neither request.
    would_fast_replay = (
        d["pipe_in_valid"] & (1 - d["exception_merged"]) & d["should_fast_replay"]
        & d["allow_rr"] & (1 - d["ecc_replay"])
    )
    would_pipeout = d["pipe_in_valid"] & cancel_t
    if not kill:
        kill_suppression_context = 0
    elif would_fast_replay and would_pipeout:
        kill_suppression_context = 3
    elif would_fast_replay:
        kill_suppression_context = 1
    elif would_pipeout:
        kill_suppression_context = 2
    else:
        kill_suppression_context = 4

    groups: dict[str, dict[str, int]] = {}
    groups["domain"] = build_domain_snapshot(snapshot, history)
    groups["kill"] = {
        "redirect_valid": d["redirect_valid"],
        "kill": kill,
        "fast_replay_valid": fast_replay_valid,
        "pipe_out_valid_next": pipe_out_valid,
        "same_rob_index": same_rob,
        "ring_compare": ring_compare,
        "is_former_boundary": is_former_boundary,
        "writeback_any_valid": writeback_any,
        "kill_writeback_mode": kill_writeback_mode,
        "kill_suppression_context": kill_suppression_context,
    }
    groups["cancel"] = {
        "unalign_head": d["unalign_head"],
        "unalign_tail_valid": d["unalign_tail_valid"],
        "cancel_t": cancel_t,
        "io_cancel": _O(outputs, "io_cancel"),
        "instr_type0_scalar": d["instr_type0_scalar"],
        "should_wakeup_merged": d["should_wakeup_merged"],
        "pipe_in_valid": pipe_in_valid,
        "pipe_out_valid_next": pipe_out_valid,
        "writeback_any_valid": writeback_any,
        "update_addr_valid": update_addr_valid,
        "cancel_head_tail_mode": (d["unalign_head"] << 1) | d["unalign_tail_valid"],
        "cancel_io_condition": (cancel_t << 1) | int(
            (1 - d["should_wakeup_merged"]) & d["instr_type0_scalar"]
        ),
    }
    groups["concat"] = {
        "concat_valid": d["concat_valid"],
        "concat_has_exception": d["concat_has_exception"],
        "concat_cause_or_r": d["concat_cause_or_r"],
        "concat_condition_mode": (
            (d["concat_valid"] << 2)
            | (d["concat_has_exception"] << 1)
            | d["concat_cause_or_r"]
        ),
        "e_tail_select": d["e_tail_select"],
        "use_s4_head_replay": d["concat_valid"] & d["concat_cause_or_r"],
        "exception_vec_5": _O(outputs, "io_lqWrite_bits_uop_exceptionVec_5"),
        "exception_vec_19": _O(outputs, "io_lqWrite_bits_uop_exceptionVec_19"),
        "pipe_out_valid": pipe_out_valid,
        "pipe_out_tail_differs": int(bool(d["concat_valid"]) and bool(tail_differs)),
        "lq_addr_tail_select": d["concat_valid"],
        "va_need_ext_tail_select": d["e_tail_select"],
    }
    groups["wb"] = {
        "should_writeback_in": _H(inputs, "shouldWriteback"),
        "should_wakeup_in": _H(inputs, "shouldWakeup"),
        "vec_wen": d["vec_wen"],
        "dcache_fault": d["dcache_fault"],
        "ecc_replay": d["ecc_replay"],
        "concat_valid": d["concat_valid"],
        "head_always_writeback": _C(inputs, "headAlwaysWriteback"),
        "writeback_depend_on_tail": _C(inputs, "writebackDependOnTail"),
        "s3_should_writeback": d["s3_should_writeback"],
        "s3_should_wakeup": d["s3_should_wakeup"],
        "ldout_valid": ldout_valid,
        "vldout_valid": vldout_valid,
        "update_addr_valid": update_addr_valid,
        "wb_split_class": (ldout_valid << 1) | vldout_valid,
        "cancel_t": cancel_t,
        "uncache_replay": d["uncache_replay"],
        "nc_replay": d["nc_replay"],
        "pmp_mmio": _H(inputs, "pmp_mmio"),
        "debug_is_mmio": debug_is_mmio,
        "debug_is_ncio": debug_is_ncio,
        "debuginfo_mode": (
            (d["uncache_replay"] << 2) | (d["nc_replay"] << 1) | _H(inputs, "pmp_mmio")
        ),
    }
    groups["rfw"] = {
        "rf_wen": _H(inputs, "uop_rfWen"),
        "fp_wen": _H(inputs, "uop_fpWen"),
        "vec_wen": d["vec_wen"],
        "v0_wen": _H(inputs, "uop_v0Wen"),
        "should_wakeup_merged": d["should_wakeup_merged"],
        "cancel_t": cancel_t,
        "should_writeback_in": _H(inputs, "shouldWriteback"),
        "ldout_to_int_rf_valid": _O(outputs, "io_ldout_toIntRf_valid"),
        "ldout_to_fp_rf_valid": _O(outputs, "io_ldout_toFpRf_valid"),
        "vldout_to_vec_rf_valid": _O(outputs, "io_vldout_toVecRf_valid"),
        "vldout_to_v0_rf_valid": _O(outputs, "io_vldout_toV0Rf_valid"),
        "vld_s3_wakeup_wen": _O(outputs, "io_vldS3WakeUp_wen"),
        "pdest_bit7": pdest_bit7,
        "pdest_low7_nonzero": pdest_low7_nonzero,
        "pdest_sample_class": pdest_sample_class,
        "rfw_gate_mode": (d["should_wakeup_merged"] << 1) | cancel_t,
    }
    groups["lq_fields"] = {
        "pipe_in_valid": pipe_in_valid,
        "lq_write_valid": lq_write_valid,
        "fast_replay_accepted": fast_replay_accepted,
        "fast_replay_ready": fast_replay_ready,
        "should_fast_replay": d["should_fast_replay"],
        "allow_rr": d["allow_rr"],
        "exception": d["exception_merged"],
        "ecc_replay": d["ecc_replay"],
        "cancel_t": cancel_t,
        "concat_valid": d["concat_valid"],
        "concat_has_exception": d["concat_has_exception"],
        "addr_select_tail": d["concat_valid"],
        "fullva_select_tail": d["e_tail_select"],
        "is_hyper": _O(outputs, "io_lqWrite_bits_isHyper"),
        "head_is_hyper": _H(inputs, "tlbException_isHyper"),
        # OBS-13: concat input exports no tlbException_isHyper port, so the
        # requirement "isHyper always comes from head" is observed as the
        # reachable E x isHyper-output cross instead of an impossible tail bin.
        "is_hyper_tail_exception_mode": (
            (d["e_tail_select"] << 1) | _O(outputs, "io_lqWrite_bits_isHyper")
        ),
        "sched_index_tail_select": int(
            bool(d["concat_valid"])
            and _O(outputs, "io_lqWrite_bits_schedIndex") == _C(inputs, "replayQueueIdx")
        ),
        "handled_by_mshr_concat_select": int(
            bool(d["concat_valid"]) and bool(_C(inputs, "cause_6"))
        ),
        "isvec": (d["instr_type"] >> 1) & 1,
        "update_addr_valid": update_addr_valid,
        "lq_fast_replay_mode": 2 if fast_replay_accepted else (1 if lq_write_valid else 0),
    }
    groups["lq_repinfo"] = {
        "use_s4_head_replay": d["concat_valid"] & d["concat_cause_or_r"],
        "cause_priority_winner": winner,
        "cause_conflict": cause_conflict,
        "head_cause_5": _H(inputs, "cause_5"),
        "ecc_replay": d["ecc_replay"],
        "concat_cause_6_select": int(
            bool(d["concat_valid"]) and bool(_C(inputs, "cause_6"))
        ),
        "paddr5_selected": (selected_addr["paddr"] >> 5) & 1,
        "need_rep": _O(outputs, "io_lqWrite_bits_rep_info_need_rep"),
        "last_beat": _O(outputs, "io_lqWrite_bits_rep_info_last_beat"),
        "rep_from_unalign_head": _O(outputs, "io_lqWrite_bits_rep_info_rep_from_unalign_head"),
        "mshr_from_concat": int(bool(d["concat_valid"]) and bool(_C(inputs, "cause_6"))),
        "tlb_from_concat": d["concat_valid"] & d["concat_cause_or_r"],
        "cause_7_const": _O(outputs, "io_lqWrite_bits_rep_info_cause_7"),
        "cause_12_const": _O(outputs, "io_lqWrite_bits_rep_info_cause_12"),
        "data_inv_sq_idx_nonzero": int(any(
            _H(inputs, "dataInvalidSqIdx_" + field) != 0
            for field in ("first_flag", "second_flag", "value")
        )),
        "addr_inv_sq_idx_nonzero": int(any(
            _H(inputs, "addrInvalidSqIdx_" + field) != 0
            for field in ("first_flag", "second_flag", "value")
        )),
    }
    if fast_replay_valid == 0:
        replay_outcome = 0
    elif fast_replay_ready == 0:
        replay_outcome = 1
    else:
        replay_outcome = 2
    groups["replay"] = {
        "pipe_in_valid": pipe_in_valid,
        "kill": kill,
        "exception": d["exception_merged"],
        "should_fast_replay": d["should_fast_replay"],
        "rr_bank_conflict_fast_replay": d["rr_bank"],
        "rr_grant": d["rr_grant"],
        "fast_replay_ready": fast_replay_ready,
        "ecc_replay": d["ecc_replay"],
        "allow_rr": d["allow_rr"],
        "fast_replay_valid": fast_replay_valid,
        "fast_replay_accepted": fast_replay_accepted,
        "lq_write_valid": lq_write_valid,
        "fast_replay_outcome": replay_outcome,
    }
    groups["revoke"] = {
        "s3_exception": d["s3_exception"],
        "s3_cause_or_r": _H(inputs, "causeOrR"),
        "ecc_replay": d["ecc_replay"],
        "s3_revoke": d["s3_revoke"],
        "concat_valid": d["concat_valid"],
        "concat_has_exception": d["concat_has_exception"],
        "concat_cause_or_r": d["concat_cause_or_r"],
        "s4_head_revoke": d["s4_head_revoke"],
        "pipe_in_valid": pipe_in_valid,
        "revoke_last_cycle": revoke_last_cycle,
        "revoke_last_last_cycle": revoke_last_last_cycle,
        "revoke_pair": 2 if revoke_last_last_cycle else (1 if revoke_last_cycle else 0),
        "revoke_s3_s4_mode": (d["s3_revoke"] << 1) | d["s4_head_revoke"],
    }
    groups["rollback"] = {
        "pipe_in_valid": pipe_in_valid,
        "rar_nuke_valid": d["rar_nuke_valid"],
        "rar_nuke_bits": d["rar_nuke_bits"],
        "ldld_vio_check_enable": d["ldld_vio_check_enable"],
        "s3_exception": d["s3_exception"],
        "pipe_match_invalid": d["pipe_match_invalid"],
        "concat_valid": d["concat_valid"],
        "concat_match_invalid": d["concat_match_invalid"],
        "concat_should_rar_violation": d["concat_should_rar_violation"],
        "cancel_t": cancel_t,
        "s3_rar_violation": d["s3_rar_violation"],
        "s3_match_invalid": d["s3_match_invalid"],
        "match_invalid_merged": d["match_invalid_merged"],
        "rollback_valid": rollback_valid,
        "rollback_level": rollback_level,
        "s3_masked_by_exception": int(
            bool(d["s3_exception"])
            and bool(
                d["pipe_match_invalid"]
                or (d["rar_nuke_valid"] & d["rar_nuke_bits"] & d["ldld_vio_check_enable"])
            )
        ),
        "concat_active_under_s3_exception": int(
            bool(d["s3_exception"])
            and bool(d["concat_valid"])
            and bool(d["concat_match_invalid"] or d["concat_should_rar_violation"])
        ),
    }
    if ldout_valid == 0:
        excinfo_valid_class = 0
    elif d["is_mmio_replay"]:
        excinfo_valid_class = 2
    else:
        excinfo_valid_class = 1
    groups["excinfo"] = {
        "ldout_valid": ldout_valid,
        "vec_wen": d["vec_wen"],
        "cancel_t": cancel_t,
        "should_writeback_in": _H(inputs, "shouldWriteback"),
        "uncache_replay": d["uncache_replay"],
        "nc_replay": d["nc_replay"],
        "is_mmio_replay": d["is_mmio_replay"],
        "exception_info_valid": exception_info_valid,
        "replay_mode": (d["uncache_replay"] << 1) | d["nc_replay"],
        "concat_valid": d["concat_valid"],
        "concat_has_exception": d["concat_has_exception"],
        "va_need_ext_select_tail": d["e_tail_select"],
        "va_need_ext": _O(outputs, "io_exceptionInfo_bits_vaNeedExt"),
        "head_is_hyper": _H(inputs, "tlbException_isHyper"),
        "is_hyper_tail_exception_mode": (
            (d["e_tail_select"] << 1)
            | _O(outputs, "io_exceptionInfo_bits_isHyper")
        ),
        "is_hyper_out": _O(outputs, "io_exceptionInfo_bits_isHyper"),
        "excinfo_valid_class": excinfo_valid_class,
    }
    if d["dcache_denied"] and d["dcache_corrupt"]:
        denied_corrupt_priority = 3
    elif d["dcache_denied"]:
        denied_corrupt_priority = 1
    elif d["dcache_corrupt"]:
        denied_corrupt_priority = 2
    else:
        denied_corrupt_priority = 0
    if d["trouble_maker"] & d["dcache_replay"]:
        if d["s3_exception"]:
            ecc_case = 2
        elif d["concat_valid"] & d["concat_has_exception"]:
            ecc_case = 3
        else:
            ecc_case = 1
    else:
        ecc_case = 0
    groups["fault"] = {
        "cache_error_enable": d["cache_error_enable"],
        "trouble_maker": d["trouble_maker"],
        "dcache_denied": d["dcache_denied_i"],
        "dcache_corrupt": d["dcache_corrupt_i"],
        "dcache_error": d["dcache_error_i"],
        "dcache_replay": d["dcache_replay"],
        "head_exception_vec_5": d["head_exception_vec_5"],
        "head_exception_vec_19": d["head_exception_vec_19"],
        "concat_valid": d["concat_valid"],
        "concat_has_exception": d["concat_has_exception"],
        "dcache_fault": d["dcache_fault"],
        "s3_exception_vec_5": d["s3_exception_vec_5"],
        "s3_exception_vec_19": d["s3_exception_vec_19"],
        "s3_exception": d["s3_exception"],
        "ecc_replay": d["ecc_replay"],
        "denied_corrupt_priority": denied_corrupt_priority,
        "ecc_case": ecc_case,
        "cause_5_out": _O(outputs, "io_pipeOut_bits_cause_5"),
        "cause_or_r_out": _O(outputs, "io_pipeOut_bits_causeOrR"),
        "should_wakeup_s3": d["s3_should_wakeup"],
        "should_writeback_s3": d["s3_should_writeback"],
        "lq_write_valid": lq_write_valid,
        "fast_replay_valid": fast_replay_valid,
        "revoke_last_cycle": revoke_last_cycle,
        "pipe_out_exception_vec_5": _O(outputs, "io_pipeOut_bits_uop_exceptionVec_5"),
        "pipe_out_exception_vec_19": _O(outputs, "io_pipeOut_bits_uop_exceptionVec_19"),
    }
    if pipe_in_valid == 0:
        reg_edge_class = 0
    elif kill:
        reg_edge_class = 2
    elif cancel_t == 0:
        reg_edge_class = 3
    else:
        reg_edge_class = 1
    reset_asserted = _I(inputs, "reset")
    groups["reg"] = {
        "reset_asserted": reset_asserted,
        "pipe_in_valid": pipe_in_valid,
        "kill": kill,
        "cancel_t": cancel_t,
        "pipe_out_valid": pipe_out_valid,
        "pipe_out_bits_updated": pipe_out_bits_updated,
        "pipe_out_bits_held": pipe_out_bits_held,
        "reg_edge_class": reg_edge_class,
        "reset_pipe_out_valid": pipe_out_valid,
        "reset_pipe_out_bits_preserved": int(
            reset_asserted == 1 and _pipeout_matches_prev(snapshot, prev) == 1
        ),
        "first_capture_boundary": int(bool(pipe_in_valid) and not history.first_capture_seen),
        "tail_fields_absent_from_pipeout": int(
            bool(d["concat_valid"]) and bool(tail_differs) and bool(head_matches)
        ),
        "s3_corrected_fields_present": s3_corrected_present,
    }
    return groups


def build_reg_snapshot(snapshot: CycleSnapshot, history: HistoryState) -> dict[str, int]:
    """Build the reg coverage snapshot for reset/comb phases safely.

    Before the first legal pipeIn capture, pipeOutBits are documented
    uninitialized (OBS-14/R-DOMAIN-001) and must not be compared; bit-dependent
    fields are therefore reported as 0 until a previous edge snapshot exists.
    """
    inputs = snapshot.inputs
    outputs = snapshot.outputs
    d = derived_inputs(inputs)
    pipe_in_valid = d["pipe_in_valid"]
    cancel_t = d["cancel_t"]
    kill = d["kill"]
    pipe_out_valid = _O(outputs, "io_pipeOut_valid")
    prev = history.prev_edge_snapshot
    bits_known = prev is not None
    matches_prev = _pipeout_matches_prev(snapshot, prev) if bits_known else 0
    tail_differs = _tail_differs_from_head(inputs)
    if bits_known and d["concat_valid"] == 1:
        head_matches = int(
            all(
                _O(outputs, "io_pipeOut_bits_" + field) == _H(inputs, field)
                for field in ("entrance", "vaddr", "mask", "paddr", "fullva", "gpaddr")
            )
        )
    else:
        head_matches = 0
    if bits_known:
        exp = expected_comb_outputs(inputs)
        s3_corrected_present = int(
            all(
                _O(outputs, name) == value
                for name, value in exp.items()
                if name.startswith("io_pipeOut_bits_")
            )
        )
    else:
        s3_corrected_present = 0
    if pipe_in_valid == 0:
        reg_edge_class = 0
    elif kill:
        reg_edge_class = 2
    elif cancel_t == 0:
        reg_edge_class = 3
    else:
        reg_edge_class = 1
    reset_asserted = _I(inputs, "reset")
    return {
        "reset_asserted": reset_asserted,
        "pipe_in_valid": pipe_in_valid,
        "kill": kill,
        "cancel_t": cancel_t,
        "pipe_out_valid": pipe_out_valid,
        "pipe_out_bits_updated": pipe_in_valid,
        "pipe_out_bits_held": int(pipe_in_valid == 0 and matches_prev == 1),
        "reg_edge_class": reg_edge_class,
        "reset_pipe_out_valid": pipe_out_valid,
        "reset_pipe_out_bits_preserved": int(reset_asserted == 1 and matches_prev == 1),
        "first_capture_boundary": int(bool(pipe_in_valid) and not history.first_capture_seen),
        "tail_fields_absent_from_pipeout": int(
            bool(d["concat_valid"]) and bool(tail_differs) and bool(head_matches)
        ),
        "s3_corrected_fields_present": s3_corrected_present,
    }


__all__ = [
    "HistoryState",
    "build_domain_snapshot",
    "build_all_snapshots",
    "build_reg_snapshot",
];
