"""Bundle wrapper, port schema and unique ownership for the real NewLoadUnit DUT.

The schema below is the reviewed contract between the exported top-level port
surface (672 ports: 396 inputs / 2584 bits, 276 outputs / 2299 bits) and the
environment components.  It is intentionally explicit: a missing DUT port,
an extra port, a direction/width mismatch or a conflicting ownership claim
raises an error instead of filling missing fields with zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from toffee import Bundle as ToffeeBundle, Field

from dut.NewLoadUnit import DUTNewLoadUnit


EXPECTED_PORT_COUNT = 672
EXPECTED_INPUT_COUNT = 396
EXPECTED_OUTPUT_COUNT = 276
EXPECTED_INPUT_BITS = 2584
EXPECTED_OUTPUT_BITS = 2299


class BundleValidationError(ValueError):
    """Base error for a real-port contract mismatch."""


class MissingPortError(BundleValidationError):
    """The declared schema misses a real exported DUT port."""


class ExtraPortError(BundleValidationError):
    """The declared schema names a port that is not exported by the DUT."""


class DirectionMismatchError(BundleValidationError):
    """Declared direction disagrees with the real DUT port direction."""


class WidthMismatchError(BundleValidationError):
    """Declared width disagrees with the real DUT port width."""


class OwnershipError(BundleValidationError):
    """Base error for port ownership conflicts."""


class DuplicateClaimError(OwnershipError):
    """Two claims (or two owners) target the same port."""


class ClaimConflictError(OwnershipError):
    """A claim targets a port owned by another role or an output port."""


@dataclass(frozen=True)
class PortSpec:
    name: str
    direction: str
    width: int
    owner: str
    group: str


# (actual DUT port name, direction, width in bits, owning role, channel group)
_PORT_ROWS = (
    ("clock", "input", 1, "clock_reset", "clock_reset"),
    ("reset", "input", 1, "clock_reset", "clock_reset"),
    ("io_redirect_valid", "input", 1, "redirect_driver", "redirect"),
    ("io_redirect_bits_level", "input", 1, "redirect_driver", "redirect"),
    ("io_redirect_bits_robIdx_flag", "input", 1, "redirect_driver", "redirect"),
    ("io_redirect_bits_robIdx_value", "input", 8, "redirect_driver", "redirect"),
    ("io_redirect_bits_robIdx_isFormer", "input", 1, "redirect_driver", "redirect"),
    ("io_specialMode", "input", 1, "context_driver", "context"),
    ("io_lqHeadPtr_flag", "input", 1, "context_driver", "context"),
    ("io_lqHeadPtr_value", "input", 7, "context_driver", "context"),
    ("io_ldin_ready", "output", 1, "monitor", "ldin"),
    ("io_ldin_valid", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_fuOpType", "input", 12, "ldin_driver", "ldin"),
    ("io_ldin_bits_src_0", "input", 64, "ldin_driver", "ldin"),
    ("io_ldin_bits_imm", "input", 64, "ldin_driver", "ldin"),
    ("io_ldin_bits_robIdx_flag", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_robIdx_value", "input", 8, "ldin_driver", "ldin"),
    ("io_ldin_bits_robIdx_isFormer", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_pdest", "input", 8, "ldin_driver", "ldin"),
    ("io_ldin_bits_rfWen", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_fpWen", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_vecWen", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_v0Wen", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_isRVC", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_ftqIdx_flag", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_ftqIdx_value", "input", 6, "ldin_driver", "ldin"),
    ("io_ldin_bits_ftqOffset", "input", 5, "ldin_driver", "ldin"),
    ("io_ldin_bits_loadWaitBit", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_waitSqIdx_first_flag", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_waitSqIdx_second_flag", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_waitSqIdx_value", "input", 6, "ldin_driver", "ldin"),
    ("io_ldin_bits_storeSetHit", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_loadWaitStrict", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_lqIdx_flag", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_lqIdx_value", "input", 7, "ldin_driver", "ldin"),
    ("io_ldin_bits_sqIdx_first_flag", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_sqIdx_second_flag", "input", 1, "ldin_driver", "ldin"),
    ("io_ldin_bits_sqIdx_value", "input", 6, "ldin_driver", "ldin"),
    ("io_lrqAlloc_valid", "output", 1, "monitor", "lrq_alloc"),
    ("io_lrqAlloc_bits_robIdx_flag", "output", 1, "monitor", "lrq_alloc"),
    ("io_lrqAlloc_bits_robIdx_value", "output", 8, "monitor", "lrq_alloc"),
    ("io_lrqAlloc_bits_robIdx_isFormer", "output", 1, "monitor", "lrq_alloc"),
    ("io_lrqAlloc_bits_lqIdx_flag", "output", 1, "monitor", "lrq_alloc"),
    ("io_lrqAlloc_bits_lqIdx_value", "output", 7, "monitor", "lrq_alloc"),
    ("io_lrqAllocIndex", "input", 6, "context_driver", "context"),
    ("io_replay_ready", "output", 1, "monitor", "replay"),
    ("io_replay_valid", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_entrance", "input", 8, "replay_driver", "replay"),
    ("io_replay_bits_accessType_instrType", "input", 3, "replay_driver", "replay"),
    ("io_replay_bits_uop_exceptionVec_23", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_exceptionVec_19", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_exceptionVec_15", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_exceptionVec_7", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_exceptionVec_6", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_isRVC", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_ftqPtr_flag", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_ftqPtr_value", "input", 6, "replay_driver", "replay"),
    ("io_replay_bits_uop_ftqOffset", "input", 5, "replay_driver", "replay"),
    ("io_replay_bits_uop_fuOpType", "input", 12, "replay_driver", "replay"),
    ("io_replay_bits_uop_rfWen", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_fpWen", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_vecWen", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_v0Wen", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_pdest", "input", 8, "replay_driver", "replay"),
    ("io_replay_bits_uop_robIdx_flag", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_robIdx_value", "input", 8, "replay_driver", "replay"),
    ("io_replay_bits_uop_robIdx_isFormer", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_storeSetHit", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_waitSqIdx_first_flag", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_waitSqIdx_second_flag", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_waitSqIdx_value", "input", 6, "replay_driver", "replay"),
    ("io_replay_bits_uop_loadWaitBit", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_loadWaitStrict", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_lqIdx_flag", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_lqIdx_value", "input", 7, "replay_driver", "replay"),
    ("io_replay_bits_uop_sqIdx_first_flag", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_sqIdx_second_flag", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uop_sqIdx_value", "input", 6, "replay_driver", "replay"),
    ("io_replay_bits_vaddr", "input", 50, "replay_driver", "replay"),
    ("io_replay_bits_fullva", "input", 64, "replay_driver", "replay"),
    ("io_replay_bits_size", "input", 3, "replay_driver", "replay"),
    ("io_replay_bits_mask", "input", 16, "replay_driver", "replay"),
    ("io_replay_bits_mshrId", "input", 4, "replay_driver", "replay"),
    ("io_replay_bits_replayQueueIdx", "input", 6, "replay_driver", "replay"),
    ("io_replay_bits_forwardDChannel", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_uncacheReplay", "input", 1, "replay_driver", "replay"),
    ("io_replay_bits_ncReplay", "input", 1, "replay_driver", "replay"),
    ("io_ldout_toRob_valid", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_robIdx_flag", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_robIdx_value", "output", 8, "monitor", "ldout"),
    ("io_ldout_toRob_bits_robIdx_isFormer", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_23", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_21", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_19", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_15", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_13", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_7", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_6", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_5", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_4", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_exceptionVec_3", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_trigger", "output", 4, "monitor", "ldout"),
    ("io_ldout_toRob_bits_debugInfo_isMMIO", "output", 1, "monitor", "ldout"),
    ("io_ldout_toRob_bits_debugInfo_isNCIO", "output", 1, "monitor", "ldout"),
    ("io_ldout_toIntRf_valid", "output", 1, "monitor", "ldout"),
    ("io_ldout_toIntRf_bits_pdest", "output", 8, "monitor", "ldout"),
    ("io_ldout_toIntRf_bits_data", "output", 64, "monitor", "ldout"),
    ("io_ldout_toFpRf_valid", "output", 1, "monitor", "ldout"),
    ("io_ldout_toFpRf_bits_pdest", "output", 8, "monitor", "ldout"),
    ("io_ldout_toFpRf_bits_data", "output", 64, "monitor", "ldout"),
    ("io_vldout_toRob_valid", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_robIdx_flag", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_robIdx_value", "output", 8, "monitor", "vldout"),
    ("io_vldout_toRob_bits_robIdx_isFormer", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_23", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_21", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_19", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_15", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_13", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_7", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_6", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_5", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_4", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_exceptionVec_3", "output", 1, "monitor", "vldout"),
    ("io_vldout_toRob_bits_trigger", "output", 4, "monitor", "vldout"),
    ("io_vldout_pdest", "output", 8, "monitor", "vldout"),
    ("io_vldout_toVecRf_valid", "output", 1, "monitor", "vldout"),
    ("io_vldout_toVecRf_bits", "output", 128, "monitor", "vldout"),
    ("io_vldout_toV0Rf_valid", "output", 1, "monitor", "vldout"),
    ("io_vldout_toV0Rf_bits", "output", 64, "monitor", "vldout"),
    ("io_lqWrite_valid", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_23", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_21", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_19", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_15", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_13", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_7", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_6", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_5", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_4", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_exceptionVec_3", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_isRVC", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_ftqPtr_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_ftqPtr_value", "output", 6, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_ftqOffset", "output", 5, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_fuOpType", "output", 12, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_rfWen", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_fpWen", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_vecWen", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_v0Wen", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_pdest", "output", 8, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_robIdx_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_robIdx_value", "output", 8, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_robIdx_isFormer", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_storeSetHit", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_waitSqIdx_first_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_waitSqIdx_second_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_waitSqIdx_value", "output", 6, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_loadWaitBit", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_loadWaitStrict", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_lqIdx_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_lqIdx_value", "output", 7, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_sqIdx_first_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_sqIdx_second_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_uop_sqIdx_value", "output", 6, "monitor", "lq_write"),
    ("io_lqWrite_bits_vaddr", "output", 50, "monitor", "lq_write"),
    ("io_lqWrite_bits_fullva", "output", 64, "monitor", "lq_write"),
    ("io_lqWrite_bits_paddr", "output", 48, "monitor", "lq_write"),
    ("io_lqWrite_bits_gpaddr", "output", 64, "monitor", "lq_write"),
    ("io_lqWrite_bits_mask", "output", 16, "monitor", "lq_write"),
    ("io_lqWrite_bits_nc", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_mmio", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_memBackTypeMM", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_isHyper", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_isForVSnonLeafPTE", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_specialModeRequest", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_isvec", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_alignedType", "output", 3, "monitor", "lq_write"),
    ("io_lqWrite_bits_isLoadReplay", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_handledByMSHR", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_schedIndex", "output", 6, "monitor", "lq_write"),
    ("io_lqWrite_bits_updateAddrValid", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_mshr_id", "output", 4, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_data_inv_sq_idx_first_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_data_inv_sq_idx_second_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_data_inv_sq_idx_value", "output", 6, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_addr_inv_sq_idx_first_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_addr_inv_sq_idx_second_flag", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_addr_inv_sq_idx_value", "output", 6, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_last_beat", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_need_rep", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_0", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_1", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_2", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_3", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_4", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_5", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_6", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_7", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_8", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_9", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_10", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_11", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_cause_12", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_tlb_id", "output", 4, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_tlb_full", "output", 1, "monitor", "lq_write"),
    ("io_lqWrite_bits_rep_info_rep_from_unalign_head", "output", 1, "monitor", "lq_write"),
    ("io_tlb_req_valid", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_bits_vaddr", "output", 50, "monitor", "tlb"),
    ("io_tlb_req_bits_fullva", "output", 64, "monitor", "tlb"),
    ("io_tlb_req_bits_checkfullva", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_bits_cmd", "output", 3, "monitor", "tlb"),
    ("io_tlb_req_bits_hyperinst", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_bits_hlvx", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_bits_kill", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_bits_fromHwPrefetch", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_bits_no_translate", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_bits_pmp_addr", "output", 48, "monitor", "tlb"),
    ("io_tlb_req_bits_debug_robIdx_flag", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_bits_debug_robIdx_value", "output", 8, "monitor", "tlb"),
    ("io_tlb_req_bits_debug_robIdx_isFormer", "output", 1, "monitor", "tlb"),
    ("io_tlb_req_kill", "output", 1, "monitor", "tlb"),
    ("io_tlb_resp_valid", "input", 1, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_paddr_0", "input", 48, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_paddr_1", "input", 48, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_gpaddr_0", "input", 64, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_fullva", "input", 64, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_pbmt_0", "input", 2, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_miss", "input", 1, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_fastMiss", "input", 1, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_isForVSnonLeafPTE", "input", 1, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_excp_0_vaNeedExt", "input", 1, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_excp_0_isHyper", "input", 1, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_excp_0_gpf_ld", "input", 1, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_excp_0_pf_ld", "input", 1, "tlb_driver", "tlb"),
    ("io_tlb_resp_bits_excp_0_af_ld", "input", 1, "tlb_driver", "tlb"),
    ("io_tlbHint_id", "input", 4, "tlb_driver", "tlb"),
    ("io_tlbHint_full", "input", 1, "tlb_driver", "tlb"),
    ("io_pmp_ld", "input", 1, "pmp_driver", "pmp"),
    ("io_pmp_instr", "input", 1, "pmp_driver", "pmp"),
    ("io_pmp_mmio", "input", 1, "pmp_driver", "pmp"),
    ("io_dcache_req_ready", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_req_valid", "output", 1, "monitor", "dcache"),
    ("io_dcache_req_bits_cmd", "output", 5, "monitor", "dcache"),
    ("io_dcache_req_bits_vaddr", "output", 50, "monitor", "dcache"),
    ("io_dcache_req_bits_vaddr_dup", "output", 50, "monitor", "dcache"),
    ("io_dcache_req_bits_mask", "output", 16, "monitor", "dcache"),
    ("io_dcache_req_bits_instrtype", "output", 4, "monitor", "dcache"),
    ("io_dcache_req_bits_lqIdx_flag", "output", 1, "monitor", "dcache"),
    ("io_dcache_req_bits_lqIdx_value", "output", 7, "monitor", "dcache"),
    ("io_dcache_resp_bits_data", "input", 128, "dcache_driver", "dcache"),
    ("io_dcache_resp_bits_miss", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_resp_bits_mshr_id", "input", 4, "dcache_driver", "dcache"),
    ("io_dcache_resp_bits_meta_prefetch", "input", 3, "dcache_driver", "dcache"),
    ("io_dcache_resp_bits_handled", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_resp_bits_error_delayed", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_resp_bits_ecc_replay_delayed", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_resp_bits_tl_error_delayed_tl_denied", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_resp_bits_tl_error_delayed_tl_corrupt", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_s1_kill", "output", 1, "monitor", "dcache"),
    ("io_dcache_s2_kill", "output", 1, "monitor", "dcache"),
    ("io_dcache_is128Req", "output", 1, "monitor", "dcache"),
    ("io_dcache_s1_paddr_dup_lsu", "output", 48, "monitor", "dcache"),
    ("io_dcache_s1_paddr_dup_dcache", "output", 48, "monitor", "dcache"),
    ("io_dcache_s2_bank_conflict", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_s2_rr_bank_conflict", "input", 1, "dcache_driver", "dcache"),
    ("io_dcache_s2_mq_nack", "input", 1, "dcache_driver", "dcache"),
    ("io_wakeup_valid", "output", 1, "monitor", "wakeup"),
    ("io_wakeup_bits_rfWen", "output", 1, "monitor", "wakeup"),
    ("io_wakeup_bits_fpWen", "output", 1, "monitor", "wakeup"),
    ("io_wakeup_bits_pdest", "output", 8, "monitor", "wakeup"),
    ("io_vldS3WakeUp_wen", "output", 1, "monitor", "wakeup"),
    ("io_vldS3WakeUp_pdest", "output", 7, "monitor", "wakeup"),
    ("io_cancel", "output", 1, "monitor", "cancel"),
    ("io_rrBankConflictFastReplay_candidate", "output", 1, "monitor", "csr"),
    ("io_rrBankConflictFastReplay_grant", "input", 1, "csr_driver", "csr"),
    ("io_exceptionInfo_valid", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_robIdx_flag", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_robIdx_value", "output", 8, "monitor", "exception"),
    ("io_exceptionInfo_bits_robIdx_isFormer", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_23", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_21", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_19", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_15", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_13", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_7", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_6", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_5", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_4", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_exceptionVec_3", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_vaddr", "output", 64, "monitor", "exception"),
    ("io_exceptionInfo_bits_vaNeedExt", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_isHyper", "output", 1, "monitor", "exception"),
    ("io_exceptionInfo_bits_gpaddr", "output", 64, "monitor", "exception"),
    ("io_exceptionInfo_bits_isForVSnonLeafPTE", "output", 1, "monitor", "exception"),
    ("io_sqForward_s0Req_valid", "output", 1, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_vaddr", "output", 50, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_sqIdx_first_flag", "output", 1, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_sqIdx_second_flag", "output", 1, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_sqIdx_value", "output", 6, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_size", "output", 3, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_loadWaitBit", "output", 1, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_loadWaitStrict", "output", 1, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_waitSqIdx_first_flag", "output", 1, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_waitSqIdx_second_flag", "output", 1, "monitor", "sq_forward"),
    ("io_sqForward_s0Req_bits_waitSqIdx_value", "output", 6, "monitor", "sq_forward"),
    ("io_sqForward_s1Req_paddr", "output", 48, "monitor", "sq_forward"),
    ("io_sqForward_s1Kill", "output", 1, "monitor", "sq_forward"),
    ("io_sqForward_s2Resp_valid", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_0", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_1", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_2", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_3", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_4", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_5", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_6", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_7", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_8", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_9", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_10", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_11", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_12", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_13", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_14", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardMask_15", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_0", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_1", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_2", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_3", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_4", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_5", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_6", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_7", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_8", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_9", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_10", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_11", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_12", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_13", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_14", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardData_15", "input", 8, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_forwardInvalid", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_matchInvalid", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_addrInvalid_valid", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_addrInvalid_bits_first_flag", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_addrInvalid_bits_second_flag", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_addrInvalid_bits_value", "input", 6, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_dataInvalid_valid", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_dataInvalid_bits_first_flag", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_dataInvalid_bits_second_flag", "input", 1, "forward_driver", "sq_forward"),
    ("io_sqForward_s2Resp_bits_dataInvalid_bits_value", "input", 6, "forward_driver", "sq_forward"),
    ("io_sbufferForward_s0Req_valid", "output", 1, "monitor", "sbuffer_forward"),
    ("io_sbufferForward_s0Req_bits_vaddr", "output", 50, "monitor", "sbuffer_forward"),
    ("io_sbufferForward_s1Req_paddr", "output", 48, "monitor", "sbuffer_forward"),
    ("io_sbufferForward_s1Kill", "output", 1, "monitor", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_valid", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_0", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_1", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_2", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_3", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_4", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_5", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_6", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_7", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_8", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_9", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_10", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_11", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_12", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_13", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_14", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardMask_15", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_0", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_1", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_2", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_3", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_4", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_5", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_6", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_7", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_8", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_9", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_10", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_11", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_12", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_13", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_14", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_forwardData_15", "input", 8, "forward_driver", "sbuffer_forward"),
    ("io_sbufferForward_s2Resp_bits_matchInvalid", "input", 1, "forward_driver", "sbuffer_forward"),
    ("io_uncacheForward_s0Req_valid", "output", 1, "monitor", "uncache_forward"),
    ("io_uncacheForward_s0Req_bits_vaddr", "output", 50, "monitor", "uncache_forward"),
    ("io_uncacheForward_s1Req_paddr", "output", 48, "monitor", "uncache_forward"),
    ("io_uncacheForward_s1Kill", "output", 1, "monitor", "uncache_forward"),
    ("io_uncacheForward_s2Resp_valid", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_0", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_1", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_2", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_3", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_4", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_5", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_6", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_7", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_8", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_9", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_10", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_11", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_12", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_13", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_14", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardMask_15", "input", 1, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_0", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_1", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_2", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_3", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_4", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_5", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_6", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_7", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_8", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_9", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_10", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_11", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_12", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_13", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_14", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_forwardData_15", "input", 8, "forward_driver", "uncache_forward"),
    ("io_uncacheForward_s2Resp_bits_matchInvalid", "input", 1, "forward_driver", "uncache_forward"),
    ("io_mshrForward_s0Req_valid", "output", 1, "monitor", "mshr_forward"),
    ("io_mshrForward_s0Req_bits_mshrId", "output", 4, "monitor", "mshr_forward"),
    ("io_mshrForward_s1Req_paddr", "output", 48, "monitor", "mshr_forward"),
    ("io_mshrForward_s2Resp_valid", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_0", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_1", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_2", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_3", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_4", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_5", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_6", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_7", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_8", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_9", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_10", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_11", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_12", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_13", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_14", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardData_15", "input", 8, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_0", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_1", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_2", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_3", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_4", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_5", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_6", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_7", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_8", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_9", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_10", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_11", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_12", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_13", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_14", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_forwardMask_15", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_denied", "input", 1, "forward_driver", "mshr_forward"),
    ("io_mshrForward_s2Resp_bits_corrupt", "input", 1, "forward_driver", "mshr_forward"),
    ("io_tldForward_0_s0Req_valid", "output", 1, "monitor", "tld_forward"),
    ("io_tldForward_0_s0Req_bits_mshrId", "output", 4, "monitor", "tld_forward"),
    ("io_tldForward_0_s1Req_paddr", "output", 48, "monitor", "tld_forward"),
    ("io_tldForward_0_s2Resp_valid", "input", 1, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_0", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_1", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_2", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_3", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_4", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_5", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_6", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_7", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_8", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_9", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_10", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_11", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_12", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_13", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_14", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_forwardData_15", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_denied", "input", 1, "forward_driver", "tld_forward"),
    ("io_tldForward_0_s2Resp_bits_corrupt", "input", 1, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s0Req_valid", "output", 1, "monitor", "tld_forward"),
    ("io_tldForward_1_s0Req_bits_mshrId", "output", 4, "monitor", "tld_forward"),
    ("io_tldForward_1_s1Req_paddr", "output", 48, "monitor", "tld_forward"),
    ("io_tldForward_1_s2Resp_valid", "input", 1, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_0", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_1", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_2", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_3", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_4", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_5", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_6", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_7", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_8", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_9", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_10", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_11", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_12", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_13", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_14", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_forwardData_15", "input", 8, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_denied", "input", 1, "forward_driver", "tld_forward"),
    ("io_tldForward_1_s2Resp_bits_corrupt", "input", 1, "forward_driver", "tld_forward"),
    ("io_uncacheBypass_s0Req_valid", "output", 1, "monitor", "uncache_bypass"),
    ("io_uncacheBypass_s0Req_bits_lqIdx_flag", "output", 1, "monitor", "uncache_bypass"),
    ("io_uncacheBypass_s0Req_bits_lqIdx_value", "output", 7, "monitor", "uncache_bypass"),
    ("io_uncacheBypass_s0Req_bits_isNCReplay", "output", 1, "monitor", "uncache_bypass"),
    ("io_uncacheBypass_s0Req_bits_isMMIOReplay", "output", 1, "monitor", "uncache_bypass"),
    ("io_uncacheBypass_s1Resp_valid", "input", 1, "forward_driver", "uncache_bypass"),
    ("io_uncacheBypass_s1Resp_bits_paddr", "input", 48, "forward_driver", "uncache_bypass"),
    ("io_uncacheBypass_s2Resp_valid", "input", 1, "forward_driver", "uncache_bypass"),
    ("io_uncacheBypass_s2Resp_bits_data", "input", 128, "forward_driver", "uncache_bypass"),
    ("io_uncacheBypass_s2Resp_bits_nderr", "input", 1, "forward_driver", "uncache_bypass"),
    ("io_uncacheBypass_s2Resp_bits_derr", "input", 1, "forward_driver", "uncache_bypass"),
    ("io_staNukeQueryReq_0_valid", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_robIdx_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_robIdx_value", "input", 8, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_robIdx_isFormer", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_sqIdx_first_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_sqIdx_second_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_sqIdx_value", "input", 6, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_paddr", "input", 48, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_mask", "input", 16, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_0_bits_matchType", "input", 2, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_valid", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_robIdx_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_robIdx_value", "input", 8, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_robIdx_isFormer", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_sqIdx_first_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_sqIdx_second_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_sqIdx_value", "input", 6, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_paddr", "input", 48, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_mask", "input", 16, "nuke_driver", "nuke"),
    ("io_staNukeQueryReq_1_bits_matchType", "input", 2, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_valid", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_bits_robIdx_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_bits_robIdx_value", "input", 8, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_bits_robIdx_isFormer", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_bits_sqIdx_first_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_bits_sqIdx_second_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_bits_sqIdx_value", "input", 6, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_bits_paddr", "input", 48, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_0_bits_mask", "input", 16, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_valid", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_bits_robIdx_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_bits_robIdx_value", "input", 8, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_bits_robIdx_isFormer", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_bits_sqIdx_first_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_bits_sqIdx_second_flag", "input", 1, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_bits_sqIdx_value", "input", 6, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_bits_paddr", "input", 48, "nuke_driver", "nuke"),
    ("io_staS2HeadNukeQueryReq_1_bits_mask", "input", 16, "nuke_driver", "nuke"),
    ("io_rarNukeQuery_req_ready", "input", 1, "nuke_driver", "nuke"),
    ("io_rarNukeQuery_req_valid", "output", 1, "monitor", "nuke"),
    ("io_rarNukeQuery_req_bits_robIdx_flag", "output", 1, "monitor", "nuke"),
    ("io_rarNukeQuery_req_bits_robIdx_value", "output", 8, "monitor", "nuke"),
    ("io_rarNukeQuery_req_bits_robIdx_isFormer", "output", 1, "monitor", "nuke"),
    ("io_rarNukeQuery_req_bits_paddr", "output", 48, "monitor", "nuke"),
    ("io_rarNukeQuery_req_bits_lqIdx_flag", "output", 1, "monitor", "nuke"),
    ("io_rarNukeQuery_req_bits_lqIdx_value", "output", 7, "monitor", "nuke"),
    ("io_rarNukeQuery_req_bits_dataValid", "output", 1, "monitor", "nuke"),
    ("io_rarNukeQuery_req_bits_nc", "output", 1, "monitor", "nuke"),
    ("io_rarNukeQuery_resp_valid", "input", 1, "nuke_driver", "nuke"),
    ("io_rarNukeQuery_resp_bits_nuke", "input", 1, "nuke_driver", "nuke"),
    ("io_rarNukeQuery_revokeLastCycle", "output", 1, "monitor", "nuke"),
    ("io_rarNukeQuery_revokeLastLastCycle", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_ready", "input", 1, "nuke_driver", "nuke"),
    ("io_rawNukeQuery_req_valid", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_robIdx_flag", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_robIdx_value", "output", 8, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_robIdx_isFormer", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_paddr", "output", 48, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_sqIdx_first_flag", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_sqIdx_second_flag", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_sqIdx_value", "output", 6, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_dataValid", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_mask", "output", 16, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_isRVC", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_ftqPtr_flag", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_ftqPtr_value", "output", 6, "monitor", "nuke"),
    ("io_rawNukeQuery_req_bits_ftqOffset", "output", 5, "monitor", "nuke"),
    ("io_rawNukeQuery_revokeLastCycle", "output", 1, "monitor", "nuke"),
    ("io_rawNukeQuery_revokeLastLastCycle", "output", 1, "monitor", "nuke"),
    ("io_rollback_valid", "output", 1, "monitor", "rollback"),
    ("io_rollback_bits_ftqIdx_flag", "output", 1, "monitor", "rollback"),
    ("io_rollback_bits_ftqIdx_value", "output", 6, "monitor", "rollback"),
    ("io_rollback_bits_ftqOffset", "output", 5, "monitor", "rollback"),
    ("io_rollback_bits_isRVC", "output", 1, "monitor", "rollback"),
    ("io_rollback_bits_level", "output", 1, "monitor", "rollback"),
    ("io_rollback_bits_robIdx_flag", "output", 1, "monitor", "rollback"),
    ("io_rollback_bits_robIdx_value", "output", 8, "monitor", "rollback"),
    ("io_rollback_bits_robIdx_isFormer", "output", 1, "monitor", "rollback"),
    ("io_prefetchTrainHintS1", "output", 1, "monitor", "prefetch_train"),
    ("io_prefetchTrainHintS2", "output", 1, "monitor", "prefetch_train"),
    ("io_prefetchTrain_valid", "output", 1, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_robIdx_flag", "output", 1, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_robIdx_value", "output", 8, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_robIdx_isFormer", "output", 1, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_vaddr", "output", 50, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_paddr", "output", 48, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_miss", "output", 1, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_metaSource", "output", 3, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_isFirstIssue", "output", 1, "monitor", "prefetch_train"),
    ("io_prefetchTrain_bits_isHwPrefetch", "output", 1, "monitor", "prefetch_train"),
    ("io_swInstrPrefetch_valid", "output", 1, "monitor", "sw_prefetch"),
    ("io_swInstrPrefetch_bits_vaddr", "output", 50, "monitor", "sw_prefetch"),
    ("io_csrCtrl_ldldVioCheckEnable", "input", 1, "csr_driver", "csr"),
    ("io_csrCtrl_cacheErrorEnable", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_0_matchType", "input", 2, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_0_select", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_0_timing", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_0_action", "input", 4, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_0_chain", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_0_load", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_0_tdata2", "input", 64, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_1_matchType", "input", 2, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_1_select", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_1_timing", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_1_action", "input", 4, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_1_chain", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_1_load", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_1_tdata2", "input", 64, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_2_matchType", "input", 2, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_2_select", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_2_timing", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_2_action", "input", 4, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_2_chain", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_2_load", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_2_tdata2", "input", 64, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_3_matchType", "input", 2, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_3_select", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_3_timing", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_3_action", "input", 4, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_3_chain", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_3_load", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tdataVec_3_tdata2", "input", 64, "csr_driver", "csr"),
    ("io_csrTrigger_tEnableVec_0", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tEnableVec_1", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tEnableVec_2", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_tEnableVec_3", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_debugMode", "input", 1, "csr_driver", "csr"),
    ("io_csrTrigger_triggerCanRaiseBpExp", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_current_0_valid", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_current_0_bits_first_flag", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_current_0_bits_second_flag", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_current_0_bits_value", "input", 6, "csr_driver", "csr"),
    ("io_stdDataWrite_current_1_valid", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_current_1_bits_first_flag", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_current_1_bits_second_flag", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_current_1_bits_value", "input", 6, "csr_driver", "csr"),
    ("io_stdDataWrite_previous_0_valid", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_previous_0_bits_first_flag", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_previous_0_bits_second_flag", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_previous_0_bits_value", "input", 6, "csr_driver", "csr"),
    ("io_stdDataWrite_previous_1_valid", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_previous_1_bits_first_flag", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_previous_1_bits_second_flag", "input", 1, "csr_driver", "csr"),
    ("io_stdDataWrite_previous_1_bits_value", "input", 6, "csr_driver", "csr"),
    ("io_perf_0_value", "output", 6, "monitor", "perf"),
    ("io_perf_1_value", "output", 6, "monitor", "perf"),
    ("io_perf_2_value", "output", 6, "monitor", "perf"),
    ("io_perf_3_value", "output", 6, "monitor", "perf"),
    ("io_perf_4_value", "output", 6, "monitor", "perf"),
    ("io_perf_5_value", "output", 6, "monitor", "perf"),
    ("io_perf_6_value", "output", 6, "monitor", "perf"),
    ("io_perf_7_value", "output", 6, "monitor", "perf"),
)


def _build_specs(rows: Iterable[tuple[str, str, int, str, str]]) -> dict[str, PortSpec]:
    specs: dict[str, PortSpec] = {}
    for name, direction, width, owner, group in rows:
        if direction not in ("input", "output"):
            raise BundleValidationError(f"invalid direction for {name}: {direction!r}")
        if width <= 0:
            raise BundleValidationError(f"invalid width for {name}: {width}")
        if not owner or not group:
            raise BundleValidationError(f"missing owner/group for {name}")
        if name in specs:
            raise DuplicateClaimError(f"duplicate port declaration: {name}")
        specs[name] = PortSpec(name, direction, width, owner, group)
    return specs


PORT_SPECS: dict[str, PortSpec] = _build_specs(_PORT_ROWS)

if len(PORT_SPECS) != EXPECTED_PORT_COUNT:
    raise BundleValidationError(
        f"port count mismatch: declared={len(PORT_SPECS)} expected={EXPECTED_PORT_COUNT}"
    )
if sum(1 for s in PORT_SPECS.values() if s.direction == "input") != EXPECTED_INPUT_COUNT:
    raise BundleValidationError("input port count mismatch")
if sum(1 for s in PORT_SPECS.values() if s.direction == "output") != EXPECTED_OUTPUT_COUNT:
    raise BundleValidationError("output port count mismatch")
if sum(s.width for s in PORT_SPECS.values() if s.direction == "input") != EXPECTED_INPUT_BITS:
    raise BundleValidationError("input width sum mismatch")
if sum(s.width for s in PORT_SPECS.values() if s.direction == "output") != EXPECTED_OUTPUT_BITS:
    raise BundleValidationError("output width sum mismatch")


def _grouped(field_name: str) -> dict[str, tuple[str, ...]]:
    result: dict[str, list[str]] = {}
    for spec in PORT_SPECS.values():
        result.setdefault(getattr(spec, field_name), []).append(spec.name)
    return {key: tuple(value) for key, value in result.items()}


GROUP_PORTS: dict[str, tuple[str, ...]] = _grouped("group")
OWNER_PORTS: dict[str, tuple[str, ...]] = _grouped("owner")

# Every declared port belongs to exactly one role; no role overlap is possible.
_owner_seen: dict[str, str] = {}
for _name, _spec in PORT_SPECS.items():
    if _name in _owner_seen:
        raise DuplicateClaimError(f"port {_name} has multiple owners")
    _owner_seen[_name] = _spec.owner
for _owner, _names in OWNER_PORTS.items():
    for _name in _names:
        if PORT_SPECS[_name].owner != _owner:
            raise DuplicateClaimError(f"owner map conflict for {_name}")


def schema_for(names: Iterable[str] | None = None) -> dict[str, Field]:
    """Return a Bundle.bind schema with explicit widths for selected ports."""
    selected = PORT_SPECS.keys() if names is None else tuple(names)
    schema: dict[str, Field] = {}
    for name in selected:
        spec = PORT_SPECS[name]
        schema[name] = Field(spec.name, width=spec.width)
    return schema


SCHEMA: dict[str, Field] = schema_for()


def _actual_width(signal) -> int:
    width_getter = getattr(signal, "W", None)
    if callable(width_getter):
        width = int(width_getter())
        return 1 if width == 0 else width
    width = getattr(signal, "width", None)
    if width is not None:
        return int(width)
    raise WidthMismatchError("cannot determine actual signal width")


def _actual_direction(signal) -> str:
    is_out = getattr(signal, "IsOutIO", None)
    is_in = getattr(signal, "IsInIO", None)
    if callable(is_out) and is_out():
        return "output"
    if callable(is_in) and is_in():
        return "input"
    raise DirectionMismatchError("cannot determine actual signal direction")


def actual_port_names(dut) -> tuple[str, ...]:
    """Return the real exported leaf-port names from the native DUT wrapper."""
    xport = getattr(dut, "xport", None)
    if xport is None or not callable(getattr(xport, "GetKeys", None)):
        raise BundleValidationError("DUT does not expose xport.GetKeys()")
    return tuple(str(name) for name in xport.GetKeys())


def validate_port_set(dut) -> None:
    """Check declared schema against real DUT ports without defaulting zeros."""
    actual = set(actual_port_names(dut))
    declared = set(PORT_SPECS)
    missing = sorted(declared - actual)
    extra = sorted(actual - declared)
    if missing:
        raise MissingPortError(
            f"schema declares ports absent from DUT: {missing[:20]} (total {len(missing)})"
        )
    if extra:
        raise ExtraPortError(
            f"DUT exports ports missing from schema: {extra[:20]} (total {len(extra)})"
        )


def validate_directions_and_widths(dut) -> None:
    """Check every real port's direction and width against the schema."""
    for name, spec in PORT_SPECS.items():
        signal = getattr(dut, name, None)
        if signal is None:
            raise MissingPortError(f"real DUT port missing: {name}")
        direction = _actual_direction(signal)
        if direction != spec.direction:
            raise DirectionMismatchError(
                f"{name}: schema={spec.direction} actual={direction}"
            )
        width = _actual_width(signal)
        if width != spec.width:
            raise WidthMismatchError(
                f"{name}: schema={spec.width} actual={width}"
            )


def bind_bundle(dut) -> ToffeeBundle:
    """Validate the real DUT port surface and bind it through a Toffee Bundle."""
    validate_port_set(dut)
    validate_directions_and_widths(dut)
    return ToffeeBundle.bind(dut, SCHEMA, path="NewLoadUnit")


class OwnershipRegistry:
    """Unique runtime claim ledger for input ports driven by env components."""

    def __init__(self, specs: Mapping[str, PortSpec] = PORT_SPECS):
        self._specs = specs
        self._claims: dict[str, str] = {}
        self._by_owner: dict[str, set[str]] = {}

    def claim(self, owner: str, names: Iterable[str]) -> tuple[str, ...]:
        if owner not in OWNER_PORTS:
            raise ClaimConflictError(f"unknown owner role: {owner}")
        requested = tuple(names)
        if not requested:
            raise ClaimConflictError(f"owner {owner} claim must name at least one port")
        # Validate the entire request before mutating the ledger.
        for name in requested:
            spec = self._specs.get(name)
            if spec is None:
                raise MissingPortError(f"cannot claim unknown port: {name}")
            if spec.direction != "input":
                raise ClaimConflictError(
                    f"owner {owner} cannot drive output port {name}"
                )
            if spec.owner != owner:
                raise ClaimConflictError(
                    f"owner {owner} cannot claim {name}; declared owner is {spec.owner}"
                )
            if name in self._claims:
                raise DuplicateClaimError(
                    f"port {name} already claimed by {self._claims[name]}"
                )
        for name in requested:
            self._claims[name] = owner
            self._by_owner.setdefault(owner, set()).add(name)
        return requested

    def claim_group(self, owner: str, group: str) -> tuple[str, ...]:
        if group not in GROUP_PORTS:
            raise ClaimConflictError(f"unknown port group: {group}")
        return self.claim(owner, GROUP_PORTS[group])

    def release(self, owner: str) -> None:
        for name in tuple(self._by_owner.get(owner, ())):
            self._claims.pop(name, None)
        self._by_owner.pop(owner, None)

    def owner_of(self, name: str) -> str | None:
        return self._claims.get(name)

    def active_claims(self) -> dict[str, str]:
        return dict(self._claims)


def validate_ownership(claims: Mapping[str, Iterable[str]]) -> dict[str, str]:
    """Validate a full ownership assignment; reject gaps, duplicates and outputs."""
    registry = OwnershipRegistry()
    for owner, names in claims.items():
        registry.claim(owner, names)
    return registry.active_claims()


class NewLoadUnitBundle:
    """Validated Toffee Bundle plus unique-ownership ledger for one DUT."""

    def __init__(self, dut):
        self.dut = dut
        self.bundle = bind_bundle(dut)
        self.registry = OwnershipRegistry()

    def __getitem__(self, name: str):
        return self.bundle[name]

    def __getattr__(self, name: str):
        return getattr(self.bundle, name)

    def sample(self):
        return self.bundle.sample()

    def group(self, group: str) -> ToffeeBundle:
        if group not in GROUP_PORTS:
            raise BundleValidationError(f"unknown port group: {group}")
        return ToffeeBundle(
            {name: self.bundle[name] for name in GROUP_PORTS[group]},
            path=f"NewLoadUnit.{group}",
        )

    def claim(self, owner: str, names: Iterable[str]) -> tuple[str, ...]:
        return self.registry.claim(owner, names)

    def claim_group(self, owner: str, group: str) -> tuple[str, ...]:
        return self.registry.claim_group(owner, group)

    def release(self, owner: str) -> None:
        self.registry.release(owner)


# Short alias used by environment modules.
Bundle = NewLoadUnitBundle


__all__ = [
    "Bundle",
    "BundleValidationError",
    "ClaimConflictError",
    "DirectionMismatchError",
    "DuplicateClaimError",
    "ExtraPortError",
    "GROUP_PORTS",
    "MissingPortError",
    "NewLoadUnitBundle",
    "OWNER_PORTS",
    "OwnershipError",
    "OwnershipRegistry",
    "PORT_SPECS",
    "PortSpec",
    "SCHEMA",
    "WidthMismatchError",
    "actual_port_names",
    "bind_bundle",
    "schema_for",
    "validate_directions_and_widths",
    "validate_ownership",
    "validate_port_set",
]
