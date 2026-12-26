"""Bundle port mapping and single-owner enforcement for LoadUnitS1.

Every exported port of the generated LoadUnitS1 top is bound to exactly one
channel Bundle.  The schema is explicit: a missing field, an unmapped DUT
port, a direction mismatch or a width mismatch raises an error instead of
silently defaulting or zero-filling a field.  Ownership claims are tracked per
physical port so two drivers (or a driver and a monitor) can never claim the
same port.

Sources:
  * ut_project/docs/spec/design/LoadUnitS1.md  (port table and OBS-* gaps)
  * ut_project/dut/LoadUnitS1/__init__.py     (actual exported XData pins)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from toffee import Bundle, Field


class BundleMappingError(ValueError):
    """Raised when the bundle schema does not match the exported DUT ports."""


class PortDirectionError(BundleMappingError):
    """Raised when a declared direction disagrees with the actual DUT port."""


class PortWidthError(BundleMappingError):
    """Raised when a declared width disagrees with the actual DUT port."""


class PortOwnershipError(BundleMappingError):
    """Raised when ownership claims conflict or name unknown/duplicate ports."""


@dataclass(frozen=True)
class PortSpec:
    """One physical DUT port assigned to a channel with declared metadata."""

    channel: str
    port: str
    direction: str
    width: int

    def __post_init__(self) -> None:
        if self.direction not in ("in", "out"):
            raise ValueError(
                f"unsupported direction for {self.port}: {self.direction!r}"
            )
        if self.width <= 0:
            raise ValueError(
                f"port width must be positive for {self.port}: {self.width}"
            )


CHANNELS: tuple[str, ...] = (
    "clock",
    "reset",
    "pipe_in",
    "redirect",
    "special",
    "tlb_resp",
    "uncache_bypass",
    "unalign_tail_ready",
    "sta_nuke_query",
    "sta_s2head_nuke_query",
    "csr_trigger",
    "pipe_out",
    "tlb_req_kill",
    "tlb_paddr",
    "dcache",
    "forward",
    "data_path_meta",
    "unalign_tail",
    "prefetch",
    "perf",
)


PORT_SPECS: tuple[PortSpec, ...] = (
    # clock (1 port, in)
    PortSpec("clock", "clock", "in", 1),
    # reset (1 port, in)
    PortSpec("reset", "reset", "in", 1),
    # pipe_in (46 ports, in)
    PortSpec("pipe_in", "io_pipeIn_valid", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_entrance", "in", 8),
    PortSpec("pipe_in", "io_pipeIn_bits_accessType_instrType", "in", 3),
    PortSpec("pipe_in", "io_pipeIn_bits_accessType_pftType", "in", 2),
    PortSpec("pipe_in", "io_pipeIn_bits_accessType_pftCoh", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_exceptionVec_23", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_exceptionVec_19", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_exceptionVec_15", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_exceptionVec_7", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_exceptionVec_6", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_isRVC", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_ftqPtr_flag", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_ftqPtr_value", "in", 6),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_ftqOffset", "in", 5),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_fuOpType", "in", 12),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_rfWen", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_fpWen", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_vecWen", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_v0Wen", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_pdest", "in", 8),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_robIdx_flag", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_robIdx_value", "in", 8),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_robIdx_isFormer", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_storeSetHit", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_waitSqIdx_first_flag", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_waitSqIdx_second_flag", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_waitSqIdx_value", "in", 6),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_loadWaitBit", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_loadWaitStrict", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_lqIdx_flag", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_lqIdx_value", "in", 7),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_sqIdx_first_flag", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_sqIdx_second_flag", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_uop_sqIdx_value", "in", 6),
    PortSpec("pipe_in", "io_pipeIn_bits_vaddr", "in", 50),
    PortSpec("pipe_in", "io_pipeIn_bits_fullva", "in", 64),
    PortSpec("pipe_in", "io_pipeIn_bits_size", "in", 3),
    PortSpec("pipe_in", "io_pipeIn_bits_mask", "in", 16),
    PortSpec("pipe_in", "io_pipeIn_bits_paddr", "in", 48),
    PortSpec("pipe_in", "io_pipeIn_bits_noQuery", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_align", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_unalignHead", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_mshrId", "in", 4),
    PortSpec("pipe_in", "io_pipeIn_bits_replayQueueIdx", "in", 6),
    PortSpec("pipe_in", "io_pipeIn_bits_uncacheReplay", "in", 1),
    PortSpec("pipe_in", "io_pipeIn_bits_ncReplay", "in", 1),
    # redirect (5 ports, in)
    PortSpec("redirect", "io_redirect_valid", "in", 1),
    PortSpec("redirect", "io_redirect_bits_level", "in", 1),
    PortSpec("redirect", "io_redirect_bits_robIdx_flag", "in", 1),
    PortSpec("redirect", "io_redirect_bits_robIdx_value", "in", 8),
    PortSpec("redirect", "io_redirect_bits_robIdx_isFormer", "in", 1),
    # special (3 ports, in)
    PortSpec("special", "io_specialMode", "in", 1),
    PortSpec("special", "io_lqHeadPtr_flag", "in", 1),
    PortSpec("special", "io_lqHeadPtr_value", "in", 7),
    # tlb_resp (14 ports, in)
    PortSpec("tlb_resp", "io_tlbResp_valid", "in", 1),
    PortSpec("tlb_resp", "io_tlbResp_bits_paddr_0", "in", 48),
    PortSpec("tlb_resp", "io_tlbResp_bits_paddr_1", "in", 48),
    PortSpec("tlb_resp", "io_tlbResp_bits_gpaddr_0", "in", 64),
    PortSpec("tlb_resp", "io_tlbResp_bits_fullva", "in", 64),
    PortSpec("tlb_resp", "io_tlbResp_bits_pbmt_0", "in", 2),
    PortSpec("tlb_resp", "io_tlbResp_bits_miss", "in", 1),
    PortSpec("tlb_resp", "io_tlbResp_bits_fastMiss", "in", 1),
    PortSpec("tlb_resp", "io_tlbResp_bits_isForVSnonLeafPTE", "in", 1),
    PortSpec("tlb_resp", "io_tlbResp_bits_excp_0_vaNeedExt", "in", 1),
    PortSpec("tlb_resp", "io_tlbResp_bits_excp_0_isHyper", "in", 1),
    PortSpec("tlb_resp", "io_tlbResp_bits_excp_0_gpf_ld", "in", 1),
    PortSpec("tlb_resp", "io_tlbResp_bits_excp_0_pf_ld", "in", 1),
    PortSpec("tlb_resp", "io_tlbResp_bits_excp_0_af_ld", "in", 1),
    # uncache_bypass (2 ports, in)
    PortSpec("uncache_bypass", "io_uncacheBypassResp_valid", "in", 1),
    PortSpec("uncache_bypass", "io_uncacheBypassResp_bits_paddr", "in", 48),
    # unalign_tail_ready (1 port, in)
    PortSpec("unalign_tail_ready", "io_unalignTail_ready", "in", 1),
    # sta_nuke_query (20 ports, in)
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_valid", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_robIdx_flag", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_robIdx_value", "in", 8),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_robIdx_isFormer", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_sqIdx_first_flag", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_sqIdx_second_flag", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_sqIdx_value", "in", 6),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_paddr", "in", 48),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_mask", "in", 16),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_0_bits_matchType", "in", 2),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_valid", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_robIdx_flag", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_robIdx_value", "in", 8),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_robIdx_isFormer", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_sqIdx_first_flag", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_sqIdx_second_flag", "in", 1),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_sqIdx_value", "in", 6),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_paddr", "in", 48),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_mask", "in", 16),
    PortSpec("sta_nuke_query", "io_staNukeQueryReq_1_bits_matchType", "in", 2),
    # sta_s2head_nuke_query (18 ports, in)
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_valid", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_bits_robIdx_flag", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_bits_robIdx_value", "in", 8),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_bits_robIdx_isFormer", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_bits_sqIdx_first_flag", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_bits_sqIdx_second_flag", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_bits_sqIdx_value", "in", 6),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_bits_paddr", "in", 48),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_0_bits_mask", "in", 16),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_valid", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_bits_robIdx_flag", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_bits_robIdx_value", "in", 8),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_bits_robIdx_isFormer", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_bits_sqIdx_first_flag", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_bits_sqIdx_second_flag", "in", 1),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_bits_sqIdx_value", "in", 6),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_bits_paddr", "in", 48),
    PortSpec("sta_s2head_nuke_query", "io_staS2HeadNukeQueryReq_1_bits_mask", "in", 16),
    # csr_trigger (34 ports, in)
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_0_matchType", "in", 2),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_0_select", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_0_timing", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_0_action", "in", 4),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_0_chain", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_0_load", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_0_tdata2", "in", 64),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_1_matchType", "in", 2),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_1_select", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_1_timing", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_1_action", "in", 4),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_1_chain", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_1_load", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_1_tdata2", "in", 64),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_2_matchType", "in", 2),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_2_select", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_2_timing", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_2_action", "in", 4),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_2_chain", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_2_load", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_2_tdata2", "in", 64),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_3_matchType", "in", 2),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_3_select", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_3_timing", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_3_action", "in", 4),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_3_chain", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_3_load", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tdataVec_3_tdata2", "in", 64),
    PortSpec("csr_trigger", "io_csrTrigger_tEnableVec_0", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tEnableVec_1", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tEnableVec_2", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_tEnableVec_3", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_debugMode", "in", 1),
    PortSpec("csr_trigger", "io_csrTrigger_triggerCanRaiseBpExp", "in", 1),
    # pipe_out (59 ports, out)
    PortSpec("pipe_out", "io_pipeOut_valid", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_entrance", "out", 8),
    PortSpec("pipe_out", "io_pipeOut_bits_accessType_instrType", "out", 3),
    PortSpec("pipe_out", "io_pipeOut_bits_accessType_pftType", "out", 2),
    PortSpec("pipe_out", "io_pipeOut_bits_accessType_pftCoh", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_23", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_21", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_19", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_15", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_13", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_7", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_6", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_5", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_exceptionVec_3", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_trigger", "out", 4),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_isRVC", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_ftqPtr_flag", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_ftqPtr_value", "out", 6),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_ftqOffset", "out", 5),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_fuOpType", "out", 12),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_rfWen", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_fpWen", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_vecWen", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_v0Wen", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_pdest", "out", 8),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_robIdx_flag", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_robIdx_value", "out", 8),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_robIdx_isFormer", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_storeSetHit", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_waitSqIdx_first_flag", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_waitSqIdx_second_flag", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_waitSqIdx_value", "out", 6),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_loadWaitBit", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_loadWaitStrict", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_lqIdx_flag", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_lqIdx_value", "out", 7),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_sqIdx_first_flag", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_sqIdx_second_flag", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uop_sqIdx_value", "out", 6),
    PortSpec("pipe_out", "io_pipeOut_bits_vaddr", "out", 50),
    PortSpec("pipe_out", "io_pipeOut_bits_fullva", "out", 64),
    PortSpec("pipe_out", "io_pipeOut_bits_size", "out", 3),
    PortSpec("pipe_out", "io_pipeOut_bits_mask", "out", 16),
    PortSpec("pipe_out", "io_pipeOut_bits_paddr", "out", 48),
    PortSpec("pipe_out", "io_pipeOut_bits_align", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_unalignHead", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_tlbAccessResult", "out", 3),
    PortSpec("pipe_out", "io_pipeOut_bits_tlbException_vaNeedExt", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_tlbException_isHyper", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_pbmt", "out", 2),
    PortSpec("pipe_out", "io_pipeOut_bits_gpaddr", "out", 64),
    PortSpec("pipe_out", "io_pipeOut_bits_isForVSnonLeafPTE", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_replayQueueIdx", "out", 6),
    PortSpec("pipe_out", "io_pipeOut_bits_cause_11", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_specialModeReplay", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_fastReplayNukeFirst", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_uncacheReplay", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_ncReplay", "out", 1),
    PortSpec("pipe_out", "io_pipeOut_bits_shouldFastReplay", "out", 1),
    # tlb_req_kill (1 port, out)
    PortSpec("tlb_req_kill", "io_tlbReqKill", "out", 1),
    # tlb_paddr (1 port, out)
    PortSpec("tlb_paddr", "io_tlbPAddr", "out", 48),
    # dcache (2 ports, out)
    PortSpec("dcache", "io_dcachePAddr", "out", 48),
    PortSpec("dcache", "io_dcacheKill", "out", 1),
    # forward (6 ports, out)
    PortSpec("forward", "io_storeForwardReq_paddr", "out", 48),
    PortSpec("forward", "io_mshrForwardReq_paddr", "out", 48),
    PortSpec("forward", "io_tldForwardReq_paddr", "out", 48),
    PortSpec("forward", "io_sqForwardKill", "out", 1),
    PortSpec("forward", "io_sbufferForwardKill", "out", 1),
    PortSpec("forward", "io_uncacheForwardKill", "out", 1),
    # data_path_meta (7 ports, out)
    PortSpec("data_path_meta", "io_dataPathMeta_valid", "out", 1),
    PortSpec("data_path_meta", "io_dataPathMeta_bits_bankOffset", "out", 4),
    PortSpec("data_path_meta", "io_dataPathMeta_bits_fuOpType", "out", 12),
    PortSpec("data_path_meta", "io_dataPathMeta_bits_fpWen", "out", 1),
    PortSpec("data_path_meta", "io_dataPathMeta_bits_isNCReplay", "out", 1),
    PortSpec("data_path_meta", "io_dataPathMeta_bits_isMMIOReplay", "out", 1),
    PortSpec("data_path_meta", "io_dataPathMeta_bits_isUnalignHead", "out", 1),
    # unalign_tail (41 ports, out)
    PortSpec("unalign_tail", "io_unalignTail_valid", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_accessType_instrType", "out", 3),
    PortSpec("unalign_tail", "io_unalignTail_bits_accessType_pftType", "out", 2),
    PortSpec("unalign_tail", "io_unalignTail_bits_accessType_pftCoh", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_exceptionVec_23", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_exceptionVec_19", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_exceptionVec_15", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_exceptionVec_7", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_exceptionVec_6", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_isRVC", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_ftqPtr_flag", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_ftqPtr_value", "out", 6),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_ftqOffset", "out", 5),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_fuOpType", "out", 12),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_rfWen", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_fpWen", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_vecWen", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_v0Wen", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_pdest", "out", 8),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_robIdx_flag", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_robIdx_value", "out", 8),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_robIdx_isFormer", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_storeSetHit", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_waitSqIdx_first_flag", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_waitSqIdx_second_flag", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_waitSqIdx_value", "out", 6),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_loadWaitBit", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_loadWaitStrict", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_lqIdx_flag", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_lqIdx_value", "out", 7),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_sqIdx_first_flag", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_sqIdx_second_flag", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_uop_sqIdx_value", "out", 6),
    PortSpec("unalign_tail", "io_unalignTail_bits_vaddr", "out", 50),
    PortSpec("unalign_tail", "io_unalignTail_bits_fullva", "out", 64),
    PortSpec("unalign_tail", "io_unalignTail_bits_mask", "out", 16),
    PortSpec("unalign_tail", "io_unalignTail_bits_paddr", "out", 48),
    PortSpec("unalign_tail", "io_unalignTail_bits_mshrId", "out", 4),
    PortSpec("unalign_tail", "io_unalignTail_bits_replayQueueIdx", "out", 6),
    PortSpec("unalign_tail", "io_unalignTail_bits_uncacheReplay", "out", 1),
    PortSpec("unalign_tail", "io_unalignTail_bits_ncReplay", "out", 1),
    # prefetch (3 ports, out)
    PortSpec("prefetch", "io_prefetchTrainHint", "out", 1),
    PortSpec("prefetch", "io_swInstrPrefetch_valid", "out", 1),
    PortSpec("prefetch", "io_swInstrPrefetch_bits_vaddr", "out", 50),
    # perf (2 ports, out)
    PortSpec("perf", "io_perf_0_value", "out", 6),
    PortSpec("perf", "io_perf_1_value", "out", 6),
)


def _build_channel_index() -> dict[str, tuple[PortSpec, ...]]:
    index: dict[str, list[PortSpec]] = {channel: [] for channel in CHANNELS}
    seen: dict[str, PortSpec] = {}
    for spec in PORT_SPECS:
        if spec.channel not in index:
            raise BundleMappingError(
                f"unknown channel {spec.channel!r} for port {spec.port!r}"
            )
        if spec.port in seen:
            raise BundleMappingError(
                f"duplicate bundle port declaration: {spec.port!r}"
            )
        seen[spec.port] = spec
        index[spec.channel].append(spec)
    for channel, specs in index.items():
        directions = {spec.direction for spec in specs}
        if len(directions) != 1:
            raise BundleMappingError(
                f"channel {channel!r} mixes directions: {sorted(directions)}"
            )
        if not specs:
            raise BundleMappingError(f"channel {channel!r} has no ports")
    return {channel: tuple(specs) for channel, specs in index.items()}


CHANNEL_SPECS: dict[str, tuple[PortSpec, ...]] = _build_channel_index()
DECLARED_PORTS: frozenset[str] = frozenset(spec.port for spec in PORT_SPECS)
CHANNEL_DIRECTION: dict[str, str] = {
    channel: specs[0].direction for channel, specs in CHANNEL_SPECS.items()
}


def _signal_width(signal: Any, port: str) -> int:
    getter = getattr(signal, "W", None)
    if not callable(getter):
        raise BundleMappingError(f"cannot determine width of port {port!r}")
    width = int(getter())
    return 1 if width == 0 else width


def dut_port_surface(dut: Any) -> dict[str, Any]:
    """Return the actual XData ports exported by the native DUT wrapper."""

    surface: dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if (
            callable(getattr(value, "IsInIO", None))
            and callable(getattr(value, "IsOutIO", None))
            and callable(getattr(value, "W", None))
        ):
            surface[name] = value
    return surface


def _actual_direction(signal: Any, port: str) -> str:
    is_in = bool(signal.IsInIO())
    is_out = bool(signal.IsOutIO())
    if is_in == is_out:
        raise PortDirectionError(
            f"port {port!r} is not exactly one of input/output "
            f"(IsInIO={is_in}, IsOutIO={is_out})"
        )
    return "out" if is_out else "in"


def validate_port_surface(
    dut: Any, specs: Iterable[PortSpec] = PORT_SPECS
) -> dict[str, Any]:
    """Validate the bundle schema against the real exported DUT ports.

    Raises on any declared port missing on the DUT, any exported DUT port left
    unmapped by the schema, a direction mismatch, or a width mismatch.
    """

    spec_tuple = tuple(specs)
    actual = dut_port_surface(dut)
    declared: dict[str, PortSpec] = {}
    for spec in spec_tuple:
        if spec.port in declared:
            raise BundleMappingError(
                f"duplicate declared bundle port: {spec.port!r}"
            )
        declared[spec.port] = spec

    missing_on_dut = sorted(set(declared) - set(actual))
    if missing_on_dut:
        raise BundleMappingError(
            f"declared bundle ports missing on DUT: {missing_on_dut}"
        )
    unmapped = sorted(set(actual) - set(declared))
    if unmapped:
        raise BundleMappingError(
            f"exported DUT ports missing from bundle schema: {unmapped}"
        )

    for spec in spec_tuple:
        signal = actual[spec.port]
        actual_dir = _actual_direction(signal, spec.port)
        if actual_dir != spec.direction:
            raise PortDirectionError(
                f"port {spec.port!r} direction mismatch: "
                f"declared={spec.direction}, actual={actual_dir}"
            )
        actual_width = _signal_width(signal, spec.port)
        if actual_width != spec.width:
            raise PortWidthError(
                f"port {spec.port!r} width mismatch: "
                f"declared={spec.width}, actual={actual_width}"
            )
    return actual


class PortOwnership:
    """Exclusive ownership ledger for physical DUT ports."""

    def __init__(self, ports: Iterable[str] = DECLARED_PORTS) -> None:
        self._known = frozenset(ports)
        self._owners: dict[str, str] = {}

    def claim(self, owner: str, ports: Iterable[str]) -> tuple[str, ...]:
        """Claim ports for one owner atomically; reject any conflict."""

        if not isinstance(owner, str) or not owner:
            raise PortOwnershipError("owner must be a non-empty string")
        requested = tuple(ports)
        if not requested:
            raise PortOwnershipError(
                f"owner {owner!r} claim must name at least one port"
            )
        if len(set(requested)) != len(requested):
            duplicates = sorted(
                port for port in set(requested) if requested.count(port) > 1
            )
            raise PortOwnershipError(
                f"owner {owner!r} claims duplicate ports: {duplicates}"
            )
        unknown = sorted(port for port in requested if port not in self._known)
        if unknown:
            raise PortOwnershipError(
                f"owner {owner!r} claims unknown ports: {unknown}"
            )
        conflicts = sorted(
            port for port in requested if port in self._owners
        )
        if conflicts:
            detail = ", ".join(
                f"{port} (owner={self._owners[port]!r})" for port in conflicts
            )
            raise PortOwnershipError(
                f"owner {owner!r} claim conflicts with existing ownership: {detail}"
            )
        for port in requested:
            self._owners[port] = owner
        return requested

    def release(self, owner: str) -> tuple[str, ...]:
        released = tuple(
            port for port, current in self._owners.items() if current == owner
        )
        for port in released:
            del self._owners[port]
        return released

    def owner_of(self, port: str) -> str | None:
        return self._owners.get(port)

    def owned_by(self, owner: str) -> tuple[str, ...]:
        return tuple(
            port for port, current in self._owners.items() if current == owner
        )

    def claims(self) -> dict[str, str]:
        return dict(self._owners)

    def unclaimed(self) -> tuple[str, ...]:
        return tuple(sorted(self._known - set(self._owners)))

    def require_owner(self, owner: str, ports: Iterable[str]) -> None:
        for port in ports:
            current = self._owners.get(port)
            if current != owner:
                raise PortOwnershipError(
                    f"port {port!r} is owned by {current!r}, not {owner!r}"
                )


class LoadUnitS1Bundles:
    """Channel Bundles bound to one real DUT with exclusive port ownership."""

    def __init__(self, dut: Any) -> None:
        self._dut = dut
        self._actual = validate_port_surface(dut)
        self._bundles: dict[str, Bundle] = {}
        for channel, specs in CHANNEL_SPECS.items():
            schema = {
                spec.port: Field(spec.port, width=spec.width)
                for spec in specs
            }
            bundle = Bundle.bind(dut, schema, path=f"loadunits1.{channel}")
            for spec in specs:
                bound = bundle[spec.port]
                if bound is not self._actual[spec.port]:
                    raise BundleMappingError(
                        f"bundle field {channel}.{spec.port} is not bound "
                        "to the actual DUT port object"
                    )
            self._bundles[channel] = bundle
        self._ownership = PortOwnership(DECLARED_PORTS)

    @property
    def dut(self) -> Any:
        return self._dut

    @property
    def ownership(self) -> PortOwnership:
        return self._ownership

    @property
    def channels(self) -> tuple[str, ...]:
        return CHANNELS

    def __getitem__(self, channel: str) -> Bundle:
        try:
            return self._bundles[channel]
        except KeyError as error:
            raise BundleMappingError(
                f"unknown bundle channel {channel!r}; known={CHANNELS}"
            ) from error

    def channel(self, channel: str) -> Bundle:
        return self[channel]

    def specs(self, channel: str) -> tuple[PortSpec, ...]:
        try:
            return CHANNEL_SPECS[channel]
        except KeyError as error:
            raise BundleMappingError(
                f"unknown bundle channel {channel!r}; known={CHANNELS}"
            ) from error

    def ports(self, channel: str) -> tuple[str, ...]:
        return tuple(spec.port for spec in self.specs(channel))

    def direction(self, channel: str) -> str:
        try:
            return CHANNEL_DIRECTION[channel]
        except KeyError as error:
            raise BundleMappingError(
                f"unknown bundle channel {channel!r}; known={CHANNELS}"
            ) from error

    def claim_channel(self, channel: str, owner: str) -> Bundle:
        specs = self.specs(channel)
        self._ownership.claim(owner, (spec.port for spec in specs))
        return self._bundles[channel]

    def driver_bundle(self, channel: str, owner: str) -> Bundle:
        if self.direction(channel) != "in":
            raise PortDirectionError(
                f"channel {channel!r} is output-only and cannot be claimed "
                f"by driver {owner!r}"
            )
        return self.claim_channel(channel, owner)

    def monitor_bundle(self, channel: str, owner: str) -> Bundle:
        if self.direction(channel) != "out":
            raise PortDirectionError(
                f"channel {channel!r} is input-only and cannot be claimed "
                f"by monitor {owner!r}"
            )
        return self.claim_channel(channel, owner)

    def claim_ports(self, owner: str, ports: Iterable[str]) -> tuple[str, ...]:
        return self._ownership.claim(owner, ports)

    def sample(self, channel: str):
        return self[channel].sample()

    def sample_all(self) -> dict[str, Any]:
        return {
            channel: bundle.sample()
            for channel, bundle in self._bundles.items()
        }


__all__ = [
    "BundleMappingError",
    "CHANNEL_DIRECTION",
    "CHANNEL_SPECS",
    "CHANNELS",
    "DECLARED_PORTS",
    "LoadUnitS1Bundles",
    "PORT_SPECS",
    "PortDirectionError",
    "PortOwnership",
    "PortOwnershipError",
    "PortSpec",
    "PortWidthError",
    "dut_port_surface",
    "validate_port_surface",
]
