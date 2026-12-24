"""Transaction identities and immutable snapshots for the Rob environment.

Requests and responses carry only the fields needed by the exported Rob ports.
``EnqRequest.port_values`` maps a request to actual ``io_enq_req_<lane>_*``
ports; ``Writeback`` maps completion to the real writeback lane.  Snapshots are
plain immutable views built from bundle samples, never from internal DUT state.

Constructors validate the legal producer domain at the boundary.  Unknown or
missing fields fail immediately (the frozen dataclass rejects unknown keywords
and requires ``lane``/``rob_idx``), and every supplied value is checked against
its physical port encoding before any pin is driven.  Values are never silently
padded with zero.  Field widths below come from the real exported DUT ports;
semantic producer relationships that are not independently documented remain
inferred/open and are not turned into stricter rejection rules here.
"""

from __future__ import annotations

from dataclasses import dataclass

ENQ_LANE_COUNT = 8
ROB_ENTRY_COUNT = 160
ROB_INDEX_MAX = ROB_ENTRY_COUNT - 1
FTQ_PTR_MAX = 63          # io_enq_req_*_bits_ftqPtr_value is 6 bits
FTQ_OFFSET_MAX = 5        # legal FTQ offset inside one fetch block
FORMER_NUM_WB_MAX = 31    # in_enq_req_*_bits_formerNumWb is 5 bits
LATTER_NUM_WB_MAX = 7     # in_enq_req_*_bits_latterNumWb is 3 bits
ENTRY_PAIR_TYPE_MAX = 3   # in_enq_req_*_bits_entryPairType is 2 bits
WRITEBACK_LANE_COUNT = 29


def _require_int(name: str, value: object, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if not low <= value <= high:
        raise ValueError(
            f"{name}={value} is outside the legal range [{low}, {high}]"
        )
    return value


def _require_flag(name: str, value: object) -> int:
    if not isinstance(value, int):
        raise TypeError(f"{name} must be a 0/1 int, got {type(value).__name__}")
    if value not in (0, 1):
        raise ValueError(f"{name}={value} must be a 0/1 encoding")
    return value


@dataclass(frozen=True)
class EnqRequest:
    lane: int
    rob_idx: int
    first_uop: int = 1
    snapshot: int = 0
    block_backward: int = 0
    former_num_wb: int = 0
    latter_num_wb: int = 0
    entry_pair_type: int = 0
    ftq_ptr: int = 0
    ftq_offset: int = 0
    rob_idx_flag: int = 0
    rob_idx_is_former: int = 0
    ftq_ptr_flag: int = 0
    fu_type: int = 0
    fu_op_type: int = 0
    interrupt_safe: int = 0
    slot_need_flush_mask: int = 0
    flush_pipe: int = 0
    has_exception: int = 0
    single_step: int = 0
    is_rvc: int = 0
    trigger: int = 0
    cross_page_ipf_fix: int = 0
    satp_flush_first_fetch_fault: int = 0
    is_fetch_mal_addr: int = 0
    exception_vec_1: int = 0
    exception_vec_2: int = 0
    exception_vec_3: int = 0
    exception_vec_12: int = 0
    exception_vec_19: int = 0
    exception_vec_20: int = 0
    exception_vec_22: int = 0
    rf_wen: int = 0
    fp_wen: int = 0
    vec_wen: int = 0
    v0_wen: int = 0
    vl_wen: int = 0
    ldest: int = 0
    pdest: int = 0
    pdest_vl: int = 0
    is_move: int = 0
    is_vset: int = 0
    wait_forward: int = 0
    fflags_wen: int = 0
    commit_type: int = 0
    complex_slot_has_dest: int = 0
    pred_taken: int = 0
    slot_head_rvc_mask: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0
    old_vtype_illegal: int = 0
    old_vtype_vma: int = 0
    old_vtype_vta: int = 0
    old_vtype_vsew: int = 0
    old_vtype_vlmul: int = 0

    def __post_init__(self) -> None:
        _require_int("lane", self.lane, 0, ENQ_LANE_COUNT - 1)
        _require_int("rob_idx", self.rob_idx, 0, ROB_INDEX_MAX)
        _require_flag("first_uop", self.first_uop)
        _require_flag("snapshot", self.snapshot)
        _require_flag("block_backward", self.block_backward)
        _require_int("former_num_wb", self.former_num_wb, 0, FORMER_NUM_WB_MAX)
        _require_int("latter_num_wb", self.latter_num_wb, 0, LATTER_NUM_WB_MAX)
        _require_int("entry_pair_type", self.entry_pair_type, 0,
                     ENTRY_PAIR_TYPE_MAX)
        _require_int("ftq_ptr", self.ftq_ptr, 0, FTQ_PTR_MAX)
        _require_int("ftq_offset", self.ftq_offset, 0, FTQ_OFFSET_MAX)
        _require_flag("rob_idx_flag", self.rob_idx_flag)
        _require_flag("rob_idx_is_former", self.rob_idx_is_former)
        _require_flag("ftq_ptr_flag", self.ftq_ptr_flag)
        _require_int("fu_type", self.fu_type, 0, (1 << 32) - 1)
        _require_int("fu_op_type", self.fu_op_type, 0, (1 << 12) - 1)
        _require_flag("interrupt_safe", self.interrupt_safe)
        _require_int("slot_need_flush_mask", self.slot_need_flush_mask, 0, 3)
        _require_flag("flush_pipe", self.flush_pipe)
        _require_flag("has_exception", self.has_exception)
        _require_flag("single_step", self.single_step)
        _require_flag("is_rvc", self.is_rvc)
        _require_int("trigger", self.trigger, 0, 15)
        _require_flag("cross_page_ipf_fix", self.cross_page_ipf_fix)
        _require_flag("satp_flush_first_fetch_fault", self.satp_flush_first_fetch_fault)
        _require_flag("is_fetch_mal_addr", self.is_fetch_mal_addr)
        _require_flag("exception_vec_1", self.exception_vec_1)
        _require_flag("exception_vec_2", self.exception_vec_2)
        _require_flag("exception_vec_3", self.exception_vec_3)
        _require_flag("exception_vec_12", self.exception_vec_12)
        _require_flag("exception_vec_19", self.exception_vec_19)
        _require_flag("exception_vec_20", self.exception_vec_20)
        _require_flag("exception_vec_22", self.exception_vec_22)
        _require_flag("rf_wen", self.rf_wen)
        _require_flag("fp_wen", self.fp_wen)
        _require_flag("vec_wen", self.vec_wen)
        _require_flag("v0_wen", self.v0_wen)
        _require_flag("vl_wen", self.vl_wen)
        _require_int("ldest", self.ldest, 0, 63)
        _require_int("pdest", self.pdest, 0, 255)
        _require_int("pdest_vl", self.pdest_vl, 0, 31)
        _require_flag("is_move", self.is_move)
        _require_flag("is_vset", self.is_vset)
        _require_flag("wait_forward", self.wait_forward)
        _require_flag("fflags_wen", self.fflags_wen)
        _require_int("commit_type", self.commit_type, 0, 3)
        _require_flag("complex_slot_has_dest", self.complex_slot_has_dest)
        _require_flag("pred_taken", self.pred_taken)
        _require_int("slot_head_rvc_mask", self.slot_head_rvc_mask, 0, 3)
        _require_flag("vtype_illegal", self.vtype_illegal)
        _require_flag("vtype_vma", self.vtype_vma)
        _require_flag("vtype_vta", self.vtype_vta)
        _require_int("vtype_vsew", self.vtype_vsew, 0, 7)
        _require_int("vtype_vlmul", self.vtype_vlmul, 0, 7)
        _require_flag("old_vtype_illegal", self.old_vtype_illegal)
        _require_flag("old_vtype_vma", self.old_vtype_vma)
        _require_flag("old_vtype_vta", self.old_vtype_vta)
        _require_int("old_vtype_vsew", self.old_vtype_vsew, 0, 7)
        _require_int("old_vtype_vlmul", self.old_vtype_vlmul, 0, 7)

    def port_values(self) -> dict[str, int]:
        prefix = f"in_enq_req_{self.lane}_"
        return {
            f"{prefix}valid": 1,
            f"{prefix}bits_firstUop": self.first_uop,
            f"{prefix}bits_snapshot": self.snapshot,
            f"{prefix}bits_blockBackward": self.block_backward,
            f"{prefix}bits_robIdx_flag": self.rob_idx_flag,
            f"{prefix}bits_robIdx_value": self.rob_idx,
            f"{prefix}bits_robIdx_isFormer": self.rob_idx_is_former,
            f"{prefix}bits_ftqPtr_flag": self.ftq_ptr_flag,
            f"{prefix}bits_ftqPtr_value": self.ftq_ptr,
            f"{prefix}bits_ftqOffset": self.ftq_offset,
            f"{prefix}bits_formerNumWb": self.former_num_wb,
            f"{prefix}bits_latterNumWb": self.latter_num_wb,
            f"{prefix}bits_entryPairType": self.entry_pair_type,
            f"{prefix}bits_fuType": self.fu_type,
            f"{prefix}bits_fuOpType": self.fu_op_type,
            f"{prefix}bits_interruptSafe": self.interrupt_safe,
            f"{prefix}bits_slotNeedFlush": self.slot_need_flush_mask,
            f"{prefix}bits_flushPipe": self.flush_pipe,
            f"{prefix}bits_hasException": self.has_exception,
            f"{prefix}bits_isRVC": self.is_rvc,
            f"{prefix}bits_trigger": self.trigger,
            f"{prefix}bits_crossPageIPFFix": self.cross_page_ipf_fix,
            f"{prefix}bits_satpFlushFirstFetchFault": self.satp_flush_first_fetch_fault,
            f"{prefix}bits_isFetchMalAddr": self.is_fetch_mal_addr,
            f"{prefix}bits_exceptionVec_1": self.exception_vec_1,
            f"{prefix}bits_exceptionVec_2": self.exception_vec_2,
            f"{prefix}bits_exceptionVec_3": self.exception_vec_3,
            f"{prefix}bits_exceptionVec_12": self.exception_vec_12,
            f"{prefix}bits_exceptionVec_19": self.exception_vec_19,
            f"{prefix}bits_exceptionVec_20": self.exception_vec_20,
            f"{prefix}bits_exceptionVec_22": self.exception_vec_22,
            f"{prefix}bits_rfWen": self.rf_wen,
            f"{prefix}bits_fpWen": self.fp_wen,
            f"{prefix}bits_vecWen": self.vec_wen,
            f"{prefix}bits_v0Wen": self.v0_wen,
            f"{prefix}bits_vlWen": self.vl_wen,
            f"{prefix}bits_ldest": self.ldest,
            f"{prefix}bits_pdest": self.pdest,
            f"{prefix}bits_pdestVl": self.pdest_vl,
            f"{prefix}bits_isMove": self.is_move,
            f"{prefix}bits_isVset": self.is_vset,
            f"{prefix}bits_waitForward": self.wait_forward,
            f"{prefix}bits_fflagsWen": self.fflags_wen,
            f"{prefix}bits_commitType": self.commit_type,
            f"{prefix}bits_complexSlotHasDest": self.complex_slot_has_dest,
            f"{prefix}bits_predTaken": self.pred_taken,
            f"{prefix}bits_slotHeadRvcMask": self.slot_head_rvc_mask,
            f"{prefix}bits_vtype_illegal": self.vtype_illegal,
            f"{prefix}bits_vtype_vma": self.vtype_vma,
            f"{prefix}bits_vtype_vta": self.vtype_vta,
            f"{prefix}bits_vtype_vsew": self.vtype_vsew,
            f"{prefix}bits_vtype_vlmul": self.vtype_vlmul,
            f"{prefix}bits_oldVType_illegal": self.old_vtype_illegal,
            f"{prefix}bits_oldVType_vma": self.old_vtype_vma,
            f"{prefix}bits_oldVType_vta": self.old_vtype_vta,
            f"{prefix}bits_oldVType_vsew": self.old_vtype_vsew,
            f"{prefix}bits_oldVType_vlmul": self.old_vtype_vlmul,
        }


@dataclass(frozen=True)
class Writeback:
    rob_idx: int
    lane: int = 0
    is_former: int = 1
    rob_idx_flag: int = 0
    flush_pipe: int = 0
    satp_flush: int = 0
    exception_vec_22: int = 0
    exception_vec_11: int = 0
    exception_vec_10: int = 0
    exception_vec_9: int = 0
    exception_vec_8: int = 0
    exception_vec_3: int = 0
    exception_vec_2: int = 0

    def __post_init__(self) -> None:
        _require_int("lane", self.lane, 0, WRITEBACK_LANE_COUNT - 1)
        _require_int("rob_idx", self.rob_idx, 0, ROB_INDEX_MAX)
        _require_flag("is_former", self.is_former)
        _require_flag("rob_idx_flag", self.rob_idx_flag)
        _require_flag("flush_pipe", self.flush_pipe)
        _require_flag("satp_flush", self.satp_flush)
        _require_flag("exception_vec_22", self.exception_vec_22)
        _require_flag("exception_vec_11", self.exception_vec_11)
        _require_flag("exception_vec_10", self.exception_vec_10)
        _require_flag("exception_vec_9", self.exception_vec_9)
        _require_flag("exception_vec_8", self.exception_vec_8)
        _require_flag("exception_vec_3", self.exception_vec_3)
        _require_flag("exception_vec_2", self.exception_vec_2)

    def port_values(self) -> dict[str, int]:
        prefix = f"in_writeback_{self.lane}_"
        values = {
            f"{prefix}valid": 1,
            f"{prefix}bits_robIdx_value": self.rob_idx,
            f"{prefix}bits_robIdx_isFormer": self.is_former,
        }
        # Writeback lanes have heterogeneous field sets: only some lanes export
        # robIdx_flag.  Emit it only when nonzero so a lane that lacks the port
        # fails loudly at the bundle boundary instead of being silently padded.
        if self.rob_idx_flag:
            values[f"{prefix}bits_robIdx_flag"] = self.rob_idx_flag
        if self.flush_pipe:
            values[f"{prefix}bits_flushPipe"] = self.flush_pipe
        if self.satp_flush:
            values[f"{prefix}bits_satpFlush"] = self.satp_flush
        for bit in (22, 11, 10, 9, 8, 3, 2):
            value = getattr(self, f"exception_vec_{bit}")
            if value:
                values[f"{prefix}bits_exceptionVec_{bit}"] = value
        return values


@dataclass(frozen=True)
class Redirect:
    rob_idx: int
    valid: int = 1
    level: int = 0
    is_former: int = 1
    rob_idx_flag: int = 0
    is_mis_pred: int = 0

    def __post_init__(self) -> None:
        _require_int("rob_idx", self.rob_idx, 0, ROB_INDEX_MAX)
        _require_flag("valid", self.valid)
        _require_flag("level", self.level)
        _require_flag("is_former", self.is_former)
        _require_flag("rob_idx_flag", self.rob_idx_flag)
        _require_flag("is_mis_pred", self.is_mis_pred)

    def port_values(self) -> dict[str, int]:
        return {
            "in_redirect_valid": self.valid,
            "in_redirect_bits_level": self.level,
            "in_redirect_bits_robIdx_flag": self.rob_idx_flag,
            "in_redirect_bits_robIdx_value": self.rob_idx,
            "in_redirect_bits_robIdx_isFormer": self.is_former,
            "in_redirect_bits_isMisPred": self.is_mis_pred,
        }


@dataclass(frozen=True)
class CsrControl:
    intr_bit_set: int = 0
    wfi_event: int = 0
    critical_error_state: int = 0

    def __post_init__(self) -> None:
        _require_flag("intr_bit_set", self.intr_bit_set)
        _require_flag("wfi_event", self.wfi_event)
        _require_flag("critical_error_state", self.critical_error_state)

    def port_values(self) -> dict[str, int]:
        return {
            "in_csr_interruptState_interruptVec_valid": self.intr_bit_set,
            "in_csr_wfiEvent": self.wfi_event,
            "in_csr_criticalErrorState": self.critical_error_state,
        }


@dataclass(frozen=True)
class WfiControl:
    safe_from_mem: int = 0
    safe_from_frontend: int = 0
    enable: int = 0

    def __post_init__(self) -> None:
        _require_flag("safe_from_mem", self.safe_from_mem)
        _require_flag("safe_from_frontend", self.safe_from_frontend)
        _require_flag("enable", self.enable)

    def port_values(self) -> dict[str, int]:
        return {
            "out_wfi_safeFromMem": self.safe_from_mem,
            "out_wfi_safeFromFrontend": self.safe_from_frontend,
            "in_wfiEnable": self.enable,
        }


@dataclass(frozen=True)
class TraceControl:
    block_commit: int = 0

    def __post_init__(self) -> None:
        _require_flag("block_commit", self.block_commit)

    def port_values(self) -> dict[str, int]:
        return {"out_trace_blockCommit": self.block_commit}


@dataclass(frozen=True)
class AcceptSnapshot:
    can_accept: int
    can_accept_for_dispatch: int
    is_empty: int

    @classmethod
    def from_dict(cls, values: dict[str, int]) -> "AcceptSnapshot":
        return cls(
            can_accept=values["in_enq_canAccept"],
            can_accept_for_dispatch=values["in_enq_canAcceptForDispatch"],
            is_empty=values["in_enq_isEmpty"],
        )

    def as_dict(self) -> dict[str, int]:
        return {
            "can_accept": self.can_accept,
            "can_accept_for_dispatch": self.can_accept_for_dispatch,
            "is_empty": self.is_empty,
        }


@dataclass(frozen=True)
class CommitSnapshot:
    is_commit: int
    valid: tuple[int, ...]
    rob_idx: tuple[int, ...]
    ftq_idx: tuple[int, ...]

    @classmethod
    def from_dict(cls, values: dict[str, int]) -> "CommitSnapshot":
        return cls(
            is_commit=values["out_commits_isCommit"],
            valid=tuple(values[f"out_commits_commitValid_{index}"] for index in range(8)),
            rob_idx=tuple(values[f"out_commits_robIdx_{index}_value"] for index in range(8)),
            ftq_idx=tuple(values[f"out_commits_info_{index}_ftqIdx_value"] for index in range(8)),
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "is_commit": self.is_commit,
            "valid": self.valid,
            "rob_idx": self.rob_idx,
            "ftq_idx": self.ftq_idx,
        }

    def identity_dict(self) -> dict[str, object]:
        return {
            "is_commit": self.is_commit,
            "valid": self.valid,
            "valid_rob_idx": tuple(
                self.rob_idx[slot]
                for slot, valid in enumerate(self.valid)
                if valid
            ),
        }

    def first_valid(self) -> tuple[int, int, int] | None:
        for slot, valid in enumerate(self.valid):
            if valid:
                return slot, self.rob_idx[slot], self.ftq_idx[slot]
        return None


__all__ = [
    "AcceptSnapshot",
    "CommitSnapshot",
    "CsrControl",
    "ENQ_LANE_COUNT",
    "EnqRequest",
    "Redirect",
    "ROB_ENTRY_COUNT",
    "ROB_INDEX_MAX",
    "TraceControl",
    "WfiControl",
    "Writeback",
    "WRITEBACK_LANE_COUNT",
]
