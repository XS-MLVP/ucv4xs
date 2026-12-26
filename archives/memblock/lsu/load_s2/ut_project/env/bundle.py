"""Toffee Bundle binding and exclusive port ownership for LoadUnitS2.

The actual `LoadUnitS2` export table has 331 ports (205 inputs and 126
outputs; `LoadUnitS2/LoadUnitS2.sv:46-378`, source sha256
`0f2dc36d60fb2620bfce24e42fec7de0bf5d88be99ca372aa43fa5042f319c66`).  This
module maps every one of those ports exactly once into a channel-scoped Toffee
`Bundle`.  `bind_loadunits2` validates the real DUT before returning any
bound object:

* every declared port must exist and no unexpected exported port is allowed;
* every port direction and width must match the RTL contract (1-bit signals
  use XData width 0 -> signal_width() == 1);
* no physical signal may be bound twice (duplicate identity or duplicate
  field/name);
* channel claims form a complete, disjoint partition of the 331 ports.

Missing fields, extra fields, wrong direction/width, duplicate bindings and
ownership claim conflicts raise a `BundleContractError` subclass instead of
silently filling zeros.  `LoadUnitS2Bundles.drive()` accepts only a complete
mapping for an input channel; Toffee `Bundle.drive()` performs the same
missing/extra shape check before writing any leaf.

Channel grouping is by interface/producer contract (the channels in
`ut_project/coverage/snapshot.py` and design spec behavior groups), never by
test scenario.  All channels are direction-homogeneous: input channels may be
driven by one owner, output channels are observed by one consumer.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee import Bundle, BundleValue, Field
from toffee.signals import signal_identity, signal_width


class BundleContractError(ValueError):
    """Base error for a LoadUnitS2 bundle contract violation."""


class MissingPortError(BundleContractError):
    """A required exported port is missing or left unclaimed."""


class ExtraPortError(BundleContractError):
    """The DUT exports a port not covered by the declared contract."""


class DuplicatePortError(BundleContractError):
    """A physical port or field name is bound more than once."""


class DirectionMismatchError(BundleContractError):
    """A port direction disagrees with the contract or drive channel."""


class WidthMismatchError(BundleContractError):
    """An exported port width disagrees with the contract."""


class UnknownPortError(BundleContractError):
    """A port or channel name is not part of the declared contract."""


class PortClaimConflictError(BundleContractError):
    """A physical port is already claimed by another owner/claim."""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One exported LoadUnitS2 port and its single owning channel field."""

    port: str
    channel: str
    field: str
    direction: str
    width: int

    def __post_init__(self) -> None:
        if not isinstance(self.port, str) or not self.port.isidentifier():
            raise ValueError(f"invalid physical port name: {self.port!r}")
        if not isinstance(self.channel, str) or not self.channel.isidentifier():
            raise ValueError(f"invalid channel name: {self.channel!r}")
        if not isinstance(self.field, str) or not self.field.isidentifier():
            raise ValueError(f"invalid bundle field name: {self.field!r}")
        if self.direction not in ("input", "output"):
            raise ValueError(f"invalid direction for {self.port}: {self.direction!r}")
        if not isinstance(self.width, int) or self.width < 1:
            raise ValueError(f"invalid width for {self.port}: {self.width!r}")


# Declarative contract: channel -> ((physical port, bundle field, direction, width), ...).
# Generated from LoadUnitS2/LoadUnitS2.sv:46-378 and verified against the real
# exported XData table in bind_loadunits2().
_PORT_TABLE: Mapping[str, tuple[tuple[str, str, str, int], ...]] = {
    "clock_reset": (
        ("clock", "clock", "input", 1),
        ("reset", "reset", "input", 1),
    ),
    "pipe_in": (
        ("io_pipeIn_valid", "valid", "input", 1),
        ("io_pipeIn_bits_entrance", "bits_entrance", "input", 8),
        ("io_pipeIn_bits_accessType_instrType", "bits_accessType_instrType", "input", 3),
        ("io_pipeIn_bits_accessType_pftType", "bits_accessType_pftType", "input", 2),
        ("io_pipeIn_bits_accessType_pftCoh", "bits_accessType_pftCoh", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_23", "bits_uop_exceptionVec_23", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_21", "bits_uop_exceptionVec_21", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_19", "bits_uop_exceptionVec_19", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_15", "bits_uop_exceptionVec_15", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_13", "bits_uop_exceptionVec_13", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_7", "bits_uop_exceptionVec_7", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_6", "bits_uop_exceptionVec_6", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_5", "bits_uop_exceptionVec_5", "input", 1),
        ("io_pipeIn_bits_uop_exceptionVec_3", "bits_uop_exceptionVec_3", "input", 1),
        ("io_pipeIn_bits_uop_trigger", "bits_uop_trigger", "input", 4),
        ("io_pipeIn_bits_uop_isRVC", "bits_uop_isRVC", "input", 1),
        ("io_pipeIn_bits_uop_ftqPtr_flag", "bits_uop_ftqPtr_flag", "input", 1),
        ("io_pipeIn_bits_uop_ftqPtr_value", "bits_uop_ftqPtr_value", "input", 6),
        ("io_pipeIn_bits_uop_ftqOffset", "bits_uop_ftqOffset", "input", 5),
        ("io_pipeIn_bits_uop_fuOpType", "bits_uop_fuOpType", "input", 12),
        ("io_pipeIn_bits_uop_rfWen", "bits_uop_rfWen", "input", 1),
        ("io_pipeIn_bits_uop_fpWen", "bits_uop_fpWen", "input", 1),
        ("io_pipeIn_bits_uop_vecWen", "bits_uop_vecWen", "input", 1),
        ("io_pipeIn_bits_uop_v0Wen", "bits_uop_v0Wen", "input", 1),
        ("io_pipeIn_bits_uop_pdest", "bits_uop_pdest", "input", 8),
        ("io_pipeIn_bits_uop_robIdx_flag", "bits_uop_robIdx_flag", "input", 1),
        ("io_pipeIn_bits_uop_robIdx_value", "bits_uop_robIdx_value", "input", 8),
        ("io_pipeIn_bits_uop_robIdx_isFormer", "bits_uop_robIdx_isFormer", "input", 1),
        ("io_pipeIn_bits_uop_storeSetHit", "bits_uop_storeSetHit", "input", 1),
        ("io_pipeIn_bits_uop_waitSqIdx_first_flag", "bits_uop_waitSqIdx_first_flag", "input", 1),
        ("io_pipeIn_bits_uop_waitSqIdx_second_flag", "bits_uop_waitSqIdx_second_flag", "input", 1),
        ("io_pipeIn_bits_uop_waitSqIdx_value", "bits_uop_waitSqIdx_value", "input", 6),
        ("io_pipeIn_bits_uop_loadWaitBit", "bits_uop_loadWaitBit", "input", 1),
        ("io_pipeIn_bits_uop_loadWaitStrict", "bits_uop_loadWaitStrict", "input", 1),
        ("io_pipeIn_bits_uop_lqIdx_flag", "bits_uop_lqIdx_flag", "input", 1),
        ("io_pipeIn_bits_uop_lqIdx_value", "bits_uop_lqIdx_value", "input", 7),
        ("io_pipeIn_bits_uop_sqIdx_first_flag", "bits_uop_sqIdx_first_flag", "input", 1),
        ("io_pipeIn_bits_uop_sqIdx_second_flag", "bits_uop_sqIdx_second_flag", "input", 1),
        ("io_pipeIn_bits_uop_sqIdx_value", "bits_uop_sqIdx_value", "input", 6),
        ("io_pipeIn_bits_vaddr", "bits_vaddr", "input", 50),
        ("io_pipeIn_bits_fullva", "bits_fullva", "input", 64),
        ("io_pipeIn_bits_size", "bits_size", "input", 3),
        ("io_pipeIn_bits_mask", "bits_mask", "input", 16),
        ("io_pipeIn_bits_paddr", "bits_paddr", "input", 48),
        ("io_pipeIn_bits_align", "bits_align", "input", 1),
        ("io_pipeIn_bits_unalignHead", "bits_unalignHead", "input", 1),
        ("io_pipeIn_bits_tlbAccessResult", "bits_tlbAccessResult", "input", 3),
        ("io_pipeIn_bits_tlbException_vaNeedExt", "bits_tlbException_vaNeedExt", "input", 1),
        ("io_pipeIn_bits_tlbException_isHyper", "bits_tlbException_isHyper", "input", 1),
        ("io_pipeIn_bits_pbmt", "bits_pbmt", "input", 2),
        ("io_pipeIn_bits_gpaddr", "bits_gpaddr", "input", 64),
        ("io_pipeIn_bits_isForVSnonLeafPTE", "bits_isForVSnonLeafPTE", "input", 1),
        ("io_pipeIn_bits_replayQueueIdx", "bits_replayQueueIdx", "input", 6),
        ("io_pipeIn_bits_cause_11", "bits_cause_11", "input", 1),
        ("io_pipeIn_bits_specialModeReplay", "bits_specialModeReplay", "input", 1),
        ("io_pipeIn_bits_fastReplayNukeFirst", "bits_fastReplayNukeFirst", "input", 1),
        ("io_pipeIn_bits_uncacheReplay", "bits_uncacheReplay", "input", 1),
        ("io_pipeIn_bits_ncReplay", "bits_ncReplay", "input", 1),
        ("io_pipeIn_bits_shouldFastReplay", "bits_shouldFastReplay", "input", 1),
    ),
    "pipe_out": (
        ("io_pipeOut_valid", "valid", "output", 1),
        ("io_pipeOut_bits_entrance", "bits_entrance", "output", 8),
        ("io_pipeOut_bits_accessType_instrType", "bits_accessType_instrType", "output", 3),
        ("io_pipeOut_bits_accessType_pftType", "bits_accessType_pftType", "output", 2),
        ("io_pipeOut_bits_accessType_pftCoh", "bits_accessType_pftCoh", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_23", "bits_uop_exceptionVec_23", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_21", "bits_uop_exceptionVec_21", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_19", "bits_uop_exceptionVec_19", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_15", "bits_uop_exceptionVec_15", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_13", "bits_uop_exceptionVec_13", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_7", "bits_uop_exceptionVec_7", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_6", "bits_uop_exceptionVec_6", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_5", "bits_uop_exceptionVec_5", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_4", "bits_uop_exceptionVec_4", "output", 1),
        ("io_pipeOut_bits_uop_exceptionVec_3", "bits_uop_exceptionVec_3", "output", 1),
        ("io_pipeOut_bits_uop_trigger", "bits_uop_trigger", "output", 4),
        ("io_pipeOut_bits_uop_isRVC", "bits_uop_isRVC", "output", 1),
        ("io_pipeOut_bits_uop_ftqPtr_flag", "bits_uop_ftqPtr_flag", "output", 1),
        ("io_pipeOut_bits_uop_ftqPtr_value", "bits_uop_ftqPtr_value", "output", 6),
        ("io_pipeOut_bits_uop_ftqOffset", "bits_uop_ftqOffset", "output", 5),
        ("io_pipeOut_bits_uop_fuOpType", "bits_uop_fuOpType", "output", 12),
        ("io_pipeOut_bits_uop_rfWen", "bits_uop_rfWen", "output", 1),
        ("io_pipeOut_bits_uop_fpWen", "bits_uop_fpWen", "output", 1),
        ("io_pipeOut_bits_uop_vecWen", "bits_uop_vecWen", "output", 1),
        ("io_pipeOut_bits_uop_v0Wen", "bits_uop_v0Wen", "output", 1),
        ("io_pipeOut_bits_uop_pdest", "bits_uop_pdest", "output", 8),
        ("io_pipeOut_bits_uop_robIdx_flag", "bits_uop_robIdx_flag", "output", 1),
        ("io_pipeOut_bits_uop_robIdx_value", "bits_uop_robIdx_value", "output", 8),
        ("io_pipeOut_bits_uop_robIdx_isFormer", "bits_uop_robIdx_isFormer", "output", 1),
        ("io_pipeOut_bits_uop_storeSetHit", "bits_uop_storeSetHit", "output", 1),
        ("io_pipeOut_bits_uop_waitSqIdx_first_flag", "bits_uop_waitSqIdx_first_flag", "output", 1),
        ("io_pipeOut_bits_uop_waitSqIdx_second_flag", "bits_uop_waitSqIdx_second_flag", "output", 1),
        ("io_pipeOut_bits_uop_waitSqIdx_value", "bits_uop_waitSqIdx_value", "output", 6),
        ("io_pipeOut_bits_uop_loadWaitBit", "bits_uop_loadWaitBit", "output", 1),
        ("io_pipeOut_bits_uop_loadWaitStrict", "bits_uop_loadWaitStrict", "output", 1),
        ("io_pipeOut_bits_uop_lqIdx_flag", "bits_uop_lqIdx_flag", "output", 1),
        ("io_pipeOut_bits_uop_lqIdx_value", "bits_uop_lqIdx_value", "output", 7),
        ("io_pipeOut_bits_uop_sqIdx_first_flag", "bits_uop_sqIdx_first_flag", "output", 1),
        ("io_pipeOut_bits_uop_sqIdx_second_flag", "bits_uop_sqIdx_second_flag", "output", 1),
        ("io_pipeOut_bits_uop_sqIdx_value", "bits_uop_sqIdx_value", "output", 6),
        ("io_pipeOut_bits_vaddr", "bits_vaddr", "output", 50),
        ("io_pipeOut_bits_fullva", "bits_fullva", "output", 64),
        ("io_pipeOut_bits_size", "bits_size", "output", 3),
        ("io_pipeOut_bits_mask", "bits_mask", "output", 16),
        ("io_pipeOut_bits_paddr", "bits_paddr", "output", 48),
        ("io_pipeOut_bits_unalignHead", "bits_unalignHead", "output", 1),
        ("io_pipeOut_bits_tlbException_vaNeedExt", "bits_tlbException_vaNeedExt", "output", 1),
        ("io_pipeOut_bits_tlbException_isHyper", "bits_tlbException_isHyper", "output", 1),
        ("io_pipeOut_bits_gpaddr", "bits_gpaddr", "output", 64),
        ("io_pipeOut_bits_isForVSnonLeafPTE", "bits_isForVSnonLeafPTE", "output", 1),
        ("io_pipeOut_bits_pmp_mmio", "bits_pmp_mmio", "output", 1),
        ("io_pipeOut_bits_nc", "bits_nc", "output", 1),
        ("io_pipeOut_bits_mmio", "bits_mmio", "output", 1),
        ("io_pipeOut_bits_mshrId", "bits_mshrId", "output", 4),
        ("io_pipeOut_bits_replayQueueIdx", "bits_replayQueueIdx", "output", 6),
        ("io_pipeOut_bits_cause_0", "bits_cause_0", "output", 1),
        ("io_pipeOut_bits_cause_1", "bits_cause_1", "output", 1),
        ("io_pipeOut_bits_cause_2", "bits_cause_2", "output", 1),
        ("io_pipeOut_bits_cause_3", "bits_cause_3", "output", 1),
        ("io_pipeOut_bits_cause_4", "bits_cause_4", "output", 1),
        ("io_pipeOut_bits_cause_5", "bits_cause_5", "output", 1),
        ("io_pipeOut_bits_cause_6", "bits_cause_6", "output", 1),
        ("io_pipeOut_bits_cause_8", "bits_cause_8", "output", 1),
        ("io_pipeOut_bits_cause_9", "bits_cause_9", "output", 1),
        ("io_pipeOut_bits_cause_10", "bits_cause_10", "output", 1),
        ("io_pipeOut_bits_cause_11", "bits_cause_11", "output", 1),
        ("io_pipeOut_bits_specialModeReplay", "bits_specialModeReplay", "output", 1),
        ("io_pipeOut_bits_handledByMSHR", "bits_handledByMSHR", "output", 1),
        ("io_pipeOut_bits_dataInvalidSqIdx_first_flag", "bits_dataInvalidSqIdx_first_flag", "output", 1),
        ("io_pipeOut_bits_dataInvalidSqIdx_second_flag", "bits_dataInvalidSqIdx_second_flag", "output", 1),
        ("io_pipeOut_bits_dataInvalidSqIdx_value", "bits_dataInvalidSqIdx_value", "output", 6),
        ("io_pipeOut_bits_addrInvalidSqIdx_first_flag", "bits_addrInvalidSqIdx_first_flag", "output", 1),
        ("io_pipeOut_bits_addrInvalidSqIdx_second_flag", "bits_addrInvalidSqIdx_second_flag", "output", 1),
        ("io_pipeOut_bits_addrInvalidSqIdx_value", "bits_addrInvalidSqIdx_value", "output", 6),
        ("io_pipeOut_bits_tlbId", "bits_tlbId", "output", 4),
        ("io_pipeOut_bits_tlbFull", "bits_tlbFull", "output", 1),
        ("io_pipeOut_bits_uncacheReplay", "bits_uncacheReplay", "output", 1),
        ("io_pipeOut_bits_ncReplay", "bits_ncReplay", "output", 1),
        ("io_pipeOut_bits_shouldFastReplay", "bits_shouldFastReplay", "output", 1),
        ("io_pipeOut_bits_causeOrR", "bits_causeOrR", "output", 1),
        ("io_pipeOut_bits_troubleMaker", "bits_troubleMaker", "output", 1),
        ("io_pipeOut_bits_rrBankConflictFastReplay", "bits_rrBankConflictFastReplay", "output", 1),
        ("io_pipeOut_bits_rrBankConflictFastReplayGrant", "bits_rrBankConflictFastReplayGrant", "output", 1),
        ("io_pipeOut_bits_matchInvalid", "bits_matchInvalid", "output", 1),
        ("io_pipeOut_bits_shouldWakeup", "bits_shouldWakeup", "output", 1),
        ("io_pipeOut_bits_shouldWriteback", "bits_shouldWriteback", "output", 1),
    ),
    "redirect": (
        ("io_redirect_valid", "valid", "input", 1),
        ("io_redirect_bits_level", "bits_level", "input", 1),
        ("io_redirect_bits_robIdx_flag", "bits_robIdx_flag", "input", 1),
        ("io_redirect_bits_robIdx_value", "bits_robIdx_value", "input", 8),
        ("io_redirect_bits_robIdx_isFormer", "bits_robIdx_isFormer", "input", 1),
    ),
    "comb": (
        ("io_unalignTailValid", "unalignTailValid", "output", 1),
        ("io_dcacheKill", "dcacheKill", "output", 1),
        ("io_rrBankConflictFastReplayCandidate", "rrBankConflictFastReplayCandidate", "output", 1),
    ),
    "pmp": (
        ("io_pmp_ld", "ld", "input", 1),
        ("io_pmp_instr", "instr", "input", 1),
        ("io_pmp_mmio", "mmio", "input", 1),
    ),
    "tlb_hint": (
        ("io_tlbHint_id", "id", "input", 4),
        ("io_tlbHint_full", "full", "input", 1),
    ),
    "dcache_resp": (
        ("io_dcacheResp_bits_miss", "bits_miss", "input", 1),
        ("io_dcacheResp_bits_mshr_id", "bits_mshr_id", "input", 4),
        ("io_dcacheResp_bits_meta_prefetch", "bits_meta_prefetch", "input", 3),
        ("io_dcacheResp_bits_handled", "bits_handled", "input", 1),
    ),
    "dcache_ctrl": (
        ("io_dcacheBankConflict", "bankConflict", "input", 1),
        ("io_dcacheRRBankConflict", "rrBankConflict", "input", 1),
        ("io_dcacheMSHRNack", "mshrNack", "input", 1),
    ),
    "rr_bank": (
        ("io_rrBankConflictFastReplayGrant", "grant", "input", 1),
    ),
    "sq_forward": (
        ("io_sqForwardResp_valid", "valid", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_0", "bits_forwardMask_0", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_1", "bits_forwardMask_1", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_2", "bits_forwardMask_2", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_3", "bits_forwardMask_3", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_4", "bits_forwardMask_4", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_5", "bits_forwardMask_5", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_6", "bits_forwardMask_6", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_7", "bits_forwardMask_7", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_8", "bits_forwardMask_8", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_9", "bits_forwardMask_9", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_10", "bits_forwardMask_10", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_11", "bits_forwardMask_11", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_12", "bits_forwardMask_12", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_13", "bits_forwardMask_13", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_14", "bits_forwardMask_14", "input", 1),
        ("io_sqForwardResp_bits_forwardMask_15", "bits_forwardMask_15", "input", 1),
        ("io_sqForwardResp_bits_forwardInvalid", "bits_forwardInvalid", "input", 1),
        ("io_sqForwardResp_bits_matchInvalid", "bits_matchInvalid", "input", 1),
        ("io_sqForwardResp_bits_addrInvalid_valid", "bits_addrInvalid_valid", "input", 1),
        ("io_sqForwardResp_bits_addrInvalid_bits_first_flag", "bits_addrInvalid_bits_first_flag", "input", 1),
        ("io_sqForwardResp_bits_addrInvalid_bits_second_flag", "bits_addrInvalid_bits_second_flag", "input", 1),
        ("io_sqForwardResp_bits_addrInvalid_bits_value", "bits_addrInvalid_bits_value", "input", 6),
        ("io_sqForwardResp_bits_dataInvalid_valid", "bits_dataInvalid_valid", "input", 1),
        ("io_sqForwardResp_bits_dataInvalid_bits_first_flag", "bits_dataInvalid_bits_first_flag", "input", 1),
        ("io_sqForwardResp_bits_dataInvalid_bits_second_flag", "bits_dataInvalid_bits_second_flag", "input", 1),
        ("io_sqForwardResp_bits_dataInvalid_bits_value", "bits_dataInvalid_bits_value", "input", 6),
    ),
    "sbuffer_forward": (
        ("io_sbufferForwardResp_valid", "valid", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_0", "bits_forwardMask_0", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_1", "bits_forwardMask_1", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_2", "bits_forwardMask_2", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_3", "bits_forwardMask_3", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_4", "bits_forwardMask_4", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_5", "bits_forwardMask_5", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_6", "bits_forwardMask_6", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_7", "bits_forwardMask_7", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_8", "bits_forwardMask_8", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_9", "bits_forwardMask_9", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_10", "bits_forwardMask_10", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_11", "bits_forwardMask_11", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_12", "bits_forwardMask_12", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_13", "bits_forwardMask_13", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_14", "bits_forwardMask_14", "input", 1),
        ("io_sbufferForwardResp_bits_forwardMask_15", "bits_forwardMask_15", "input", 1),
        ("io_sbufferForwardResp_bits_matchInvalid", "bits_matchInvalid", "input", 1),
    ),
    "uncache_forward": (
        ("io_uncacheForwardResp_valid", "valid", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_0", "bits_forwardMask_0", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_1", "bits_forwardMask_1", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_2", "bits_forwardMask_2", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_3", "bits_forwardMask_3", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_4", "bits_forwardMask_4", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_5", "bits_forwardMask_5", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_6", "bits_forwardMask_6", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_7", "bits_forwardMask_7", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_8", "bits_forwardMask_8", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_9", "bits_forwardMask_9", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_10", "bits_forwardMask_10", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_11", "bits_forwardMask_11", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_12", "bits_forwardMask_12", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_13", "bits_forwardMask_13", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_14", "bits_forwardMask_14", "input", 1),
        ("io_uncacheForwardResp_bits_forwardMask_15", "bits_forwardMask_15", "input", 1),
        ("io_uncacheForwardResp_bits_matchInvalid", "bits_matchInvalid", "input", 1),
    ),
    "mshr_forward": (
        ("io_mshrForwardResp_valid", "valid", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_0", "bits_forwardMask_0", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_1", "bits_forwardMask_1", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_2", "bits_forwardMask_2", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_3", "bits_forwardMask_3", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_4", "bits_forwardMask_4", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_5", "bits_forwardMask_5", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_6", "bits_forwardMask_6", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_7", "bits_forwardMask_7", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_8", "bits_forwardMask_8", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_9", "bits_forwardMask_9", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_10", "bits_forwardMask_10", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_11", "bits_forwardMask_11", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_12", "bits_forwardMask_12", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_13", "bits_forwardMask_13", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_14", "bits_forwardMask_14", "input", 1),
        ("io_mshrForwardResp_bits_forwardMask_15", "bits_forwardMask_15", "input", 1),
        ("io_mshrForwardResp_bits_denied", "bits_denied", "input", 1),
        ("io_mshrForwardResp_bits_corrupt", "bits_corrupt", "input", 1),
    ),
    "tld_forward": (
        ("io_tldForwardResp_valid", "valid", "input", 1),
        ("io_tldForwardResp_bits_denied", "bits_denied", "input", 1),
        ("io_tldForwardResp_bits_corrupt", "bits_corrupt", "input", 1),
    ),
    "uncache_bypass": (
        ("io_uncacheBypassResp_valid", "valid", "input", 1),
        ("io_uncacheBypassResp_bits_nderr", "bits_nderr", "input", 1),
        ("io_uncacheBypassResp_bits_derr", "bits_derr", "input", 1),
    ),
    "std_data_write": (
        ("io_stdDataWrite_current_0_valid", "current_0_valid", "input", 1),
        ("io_stdDataWrite_current_0_bits_first_flag", "current_0_bits_first_flag", "input", 1),
        ("io_stdDataWrite_current_0_bits_second_flag", "current_0_bits_second_flag", "input", 1),
        ("io_stdDataWrite_current_0_bits_value", "current_0_bits_value", "input", 6),
        ("io_stdDataWrite_current_1_valid", "current_1_valid", "input", 1),
        ("io_stdDataWrite_current_1_bits_first_flag", "current_1_bits_first_flag", "input", 1),
        ("io_stdDataWrite_current_1_bits_second_flag", "current_1_bits_second_flag", "input", 1),
        ("io_stdDataWrite_current_1_bits_value", "current_1_bits_value", "input", 6),
        ("io_stdDataWrite_previous_0_valid", "previous_0_valid", "input", 1),
        ("io_stdDataWrite_previous_0_bits_first_flag", "previous_0_bits_first_flag", "input", 1),
        ("io_stdDataWrite_previous_0_bits_second_flag", "previous_0_bits_second_flag", "input", 1),
        ("io_stdDataWrite_previous_0_bits_value", "previous_0_bits_value", "input", 6),
        ("io_stdDataWrite_previous_1_valid", "previous_1_valid", "input", 1),
        ("io_stdDataWrite_previous_1_bits_first_flag", "previous_1_bits_first_flag", "input", 1),
        ("io_stdDataWrite_previous_1_bits_second_flag", "previous_1_bits_second_flag", "input", 1),
        ("io_stdDataWrite_previous_1_bits_value", "previous_1_bits_value", "input", 6),
    ),
    "sta_nuke_query": (
        ("io_staNukeQueryReq_0_valid", "req0_valid", "input", 1),
        ("io_staNukeQueryReq_0_bits_robIdx_flag", "req0_bits_robIdx_flag", "input", 1),
        ("io_staNukeQueryReq_0_bits_robIdx_value", "req0_bits_robIdx_value", "input", 8),
        ("io_staNukeQueryReq_0_bits_robIdx_isFormer", "req0_bits_robIdx_isFormer", "input", 1),
        ("io_staNukeQueryReq_0_bits_sqIdx_first_flag", "req0_bits_sqIdx_first_flag", "input", 1),
        ("io_staNukeQueryReq_0_bits_sqIdx_second_flag", "req0_bits_sqIdx_second_flag", "input", 1),
        ("io_staNukeQueryReq_0_bits_sqIdx_value", "req0_bits_sqIdx_value", "input", 6),
        ("io_staNukeQueryReq_0_bits_paddr", "req0_bits_paddr", "input", 48),
        ("io_staNukeQueryReq_0_bits_mask", "req0_bits_mask", "input", 16),
        ("io_staNukeQueryReq_0_bits_matchType", "req0_bits_matchType", "input", 2),
        ("io_staNukeQueryReq_1_valid", "req1_valid", "input", 1),
        ("io_staNukeQueryReq_1_bits_robIdx_flag", "req1_bits_robIdx_flag", "input", 1),
        ("io_staNukeQueryReq_1_bits_robIdx_value", "req1_bits_robIdx_value", "input", 8),
        ("io_staNukeQueryReq_1_bits_robIdx_isFormer", "req1_bits_robIdx_isFormer", "input", 1),
        ("io_staNukeQueryReq_1_bits_sqIdx_first_flag", "req1_bits_sqIdx_first_flag", "input", 1),
        ("io_staNukeQueryReq_1_bits_sqIdx_second_flag", "req1_bits_sqIdx_second_flag", "input", 1),
        ("io_staNukeQueryReq_1_bits_sqIdx_value", "req1_bits_sqIdx_value", "input", 6),
        ("io_staNukeQueryReq_1_bits_paddr", "req1_bits_paddr", "input", 48),
        ("io_staNukeQueryReq_1_bits_mask", "req1_bits_mask", "input", 16),
        ("io_staNukeQueryReq_1_bits_matchType", "req1_bits_matchType", "input", 2),
    ),
    "rar_query_ready": (
        ("io_rarNukeQueryReq_ready", "ready", "input", 1),
    ),
    "rar_nuke_query": (
        ("io_rarNukeQueryReq_valid", "valid", "output", 1),
        ("io_rarNukeQueryReq_bits_robIdx_flag", "bits_robIdx_flag", "output", 1),
        ("io_rarNukeQueryReq_bits_robIdx_value", "bits_robIdx_value", "output", 8),
        ("io_rarNukeQueryReq_bits_robIdx_isFormer", "bits_robIdx_isFormer", "output", 1),
        ("io_rarNukeQueryReq_bits_paddr", "bits_paddr", "output", 48),
        ("io_rarNukeQueryReq_bits_lqIdx_flag", "bits_lqIdx_flag", "output", 1),
        ("io_rarNukeQueryReq_bits_lqIdx_value", "bits_lqIdx_value", "output", 7),
        ("io_rarNukeQueryReq_bits_dataValid", "bits_dataValid", "output", 1),
        ("io_rarNukeQueryReq_bits_nc", "bits_nc", "output", 1),
    ),
    "raw_query_ready": (
        ("io_rawNukeQueryReq_ready", "ready", "input", 1),
    ),
    "raw_nuke_query": (
        ("io_rawNukeQueryReq_valid", "valid", "output", 1),
        ("io_rawNukeQueryReq_bits_robIdx_flag", "bits_robIdx_flag", "output", 1),
        ("io_rawNukeQueryReq_bits_robIdx_value", "bits_robIdx_value", "output", 8),
        ("io_rawNukeQueryReq_bits_robIdx_isFormer", "bits_robIdx_isFormer", "output", 1),
        ("io_rawNukeQueryReq_bits_paddr", "bits_paddr", "output", 48),
        ("io_rawNukeQueryReq_bits_sqIdx_first_flag", "bits_sqIdx_first_flag", "output", 1),
        ("io_rawNukeQueryReq_bits_sqIdx_second_flag", "bits_sqIdx_second_flag", "output", 1),
        ("io_rawNukeQueryReq_bits_sqIdx_value", "bits_sqIdx_value", "output", 6),
        ("io_rawNukeQueryReq_bits_dataValid", "bits_dataValid", "output", 1),
        ("io_rawNukeQueryReq_bits_mask", "bits_mask", "output", 16),
        ("io_rawNukeQueryReq_bits_isRVC", "bits_isRVC", "output", 1),
        ("io_rawNukeQueryReq_bits_ftqPtr_flag", "bits_ftqPtr_flag", "output", 1),
        ("io_rawNukeQueryReq_bits_ftqPtr_value", "bits_ftqPtr_value", "output", 6),
        ("io_rawNukeQueryReq_bits_ftqOffset", "bits_ftqOffset", "output", 5),
    ),
    "prefetch_train": (
        ("io_prefetchTrain_valid", "valid", "output", 1),
        ("io_prefetchTrain_bits_robIdx_flag", "bits_robIdx_flag", "output", 1),
        ("io_prefetchTrain_bits_robIdx_value", "bits_robIdx_value", "output", 8),
        ("io_prefetchTrain_bits_robIdx_isFormer", "bits_robIdx_isFormer", "output", 1),
        ("io_prefetchTrain_bits_vaddr", "bits_vaddr", "output", 50),
        ("io_prefetchTrain_bits_paddr", "bits_paddr", "output", 48),
        ("io_prefetchTrain_bits_miss", "bits_miss", "output", 1),
        ("io_prefetchTrain_bits_metaSource", "bits_metaSource", "output", 3),
        ("io_prefetchTrain_bits_isFirstIssue", "bits_isFirstIssue", "output", 1),
        ("io_prefetchTrain_bits_isHwPrefetch", "bits_isHwPrefetch", "output", 1),
    ),
    "perf": (
        ("io_perf_0_value", "event_0_value", "output", 6),
        ("io_perf_1_value", "event_1_value", "output", 6),
        ("io_perf_2_value", "event_2_value", "output", 6),
        ("io_perf_3_value", "event_3_value", "output", 6),
    ),
}

EXPECTED_PORT_COUNT = 331
EXPECTED_INPUT_COUNT = 205
EXPECTED_OUTPUT_COUNT = 126


def _build_contract():
    specs = tuple(
        PortSpec(port, channel, field, direction, width)
        for channel, rows in _PORT_TABLE.items()
        for port, field, direction, width in rows
    )
    if len(specs) != EXPECTED_PORT_COUNT:
        raise RuntimeError(
            f"LoadUnitS2 port contract has {len(specs)} rows, expected {EXPECTED_PORT_COUNT}"
        )
    by_port: dict[str, PortSpec] = {}
    by_channel: dict[str, dict[str, PortSpec]] = {}
    for spec in specs:
        if spec.port in by_port:
            raise RuntimeError(f"duplicate port in contract table: {spec.port}")
        by_port[spec.port] = spec
        fields = by_channel.setdefault(spec.channel, {})
        if spec.field in fields:
            raise RuntimeError(
                f"duplicate field in contract channel {spec.channel}: {spec.field}"
            )
        fields[spec.field] = spec
    for channel, fields in by_channel.items():
        directions = {spec.direction for spec in fields.values()}
        if len(directions) != 1:
            raise RuntimeError(
                f"channel {channel} mixes directions: {sorted(directions)}"
            )
    if sum(1 for spec in specs if spec.direction == "input") != EXPECTED_INPUT_COUNT:
        raise RuntimeError("LoadUnitS2 input port count disagrees with contract")
    if sum(1 for spec in specs if spec.direction == "output") != EXPECTED_OUTPUT_COUNT:
        raise RuntimeError("LoadUnitS2 output port count disagrees with contract")
    return specs, by_port, by_channel


PORT_SPECS, PORT_BY_NAME, FIELD_BY_CHANNEL = _build_contract()
PORT_NAMES = frozenset(PORT_BY_NAME)
CHANNELS = tuple(_PORT_TABLE)
INPUT_CHANNELS = tuple(
    channel for channel in CHANNELS
    if next(iter(FIELD_BY_CHANNEL[channel].values())).direction == "input"
)
OUTPUT_CHANNELS = tuple(
    channel for channel in CHANNELS
    if next(iter(FIELD_BY_CHANNEL[channel].values())).direction == "output"
)
CHANNEL_PORT_NAMES = MappingProxyType({
    channel: tuple(spec.port for spec in FIELD_BY_CHANNEL[channel].values())
    for channel in CHANNELS
})


def _is_port_signal(value: Any) -> bool:
    """Return True for a directly exported picker XData-like port leaf."""
    return all(callable(getattr(value, method, None))
               for method in ("IsInIO", "IsOutIO", "W", "U"))


def discover_exported_ports(root: Any) -> dict[str, Any]:
    """Return the real DUT's directly exported port leaves keyed by name."""
    ports: dict[str, Any] = {}
    for name in sorted(dir(root)):
        try:
            value = getattr(root, name)
        except Exception:
            continue
        if _is_port_signal(value):
            ports[name] = value
    return ports


def _validate_one_port(spec: PortSpec, signal: Any) -> None:
    is_in = bool(signal.IsInIO())
    is_out = bool(signal.IsOutIO())
    if is_in == is_out:
        raise DirectionMismatchError(
            f"{spec.port}: DUT direction is ambiguous (IsInIO={is_in}, IsOutIO={is_out}); "
            f"contract expects {spec.direction}"
        )
    actual_direction = "input" if is_in else "output"
    if actual_direction != spec.direction:
        raise DirectionMismatchError(
            f"{spec.port}: direction mismatch: expected={spec.direction}, "
            f"actual={actual_direction}"
        )
    actual_width = signal_width(signal)
    if actual_width != spec.width:
        raise WidthMismatchError(
            f"{spec.port}: width mismatch: expected={spec.width}, actual={actual_width}"
        )


def validate_exported_ports(root: Any) -> dict[str, Any]:
    """Validate the real DUT export table against the 331-port contract.

    Returns the discovered port objects only after missing, extra, direction,
    width and duplicate-identity checks all pass.
    """
    actual = discover_exported_ports(root)
    expected = set(PORT_BY_NAME)
    found = set(actual)
    missing = sorted(expected - found)
    if missing:
        raise MissingPortError(
            f"missing {len(missing)} exported LoadUnitS2 port(s): {missing}"
        )
    extra = sorted(found - expected)
    if extra:
        raise ExtraPortError(
            f"unexpected {len(extra)} exported LoadUnitS2 port(s): {extra}"
        )
    for port_name, spec in PORT_BY_NAME.items():
        _validate_one_port(spec, actual[port_name])
    identities: dict[tuple[str, int], str] = {}
    for port_name in sorted(actual):
        identity = signal_identity(actual[port_name])
        if identity in identities:
            raise DuplicatePortError(
                f"physical signal identity {identity} is exported by both "
                f"{identities[identity]} and {port_name}"
            )
        identities[identity] = port_name
    return actual


class PortOwnership:
    """Exclusive static ownership registry over LoadUnitS2 physical port names."""

    __slots__ = ("_owners",)

    def __init__(self, claims: Mapping[str, Iterable[str]] | None = None):
        self._owners: dict[str, str] = {}
        if claims is not None:
            for owner, ports in claims.items():
                self.claim(owner, ports)

    def claim(self, owner: str, ports: Iterable[str]) -> None:
        """Assign every named input/output port to exactly one owner/channel."""
        if not isinstance(owner, str) or not owner:
            raise ValueError("owner must be a nonempty string")
        names = tuple(ports)
        if not names:
            raise BundleContractError(f"owner {owner!r} cannot claim an empty port set")
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise DuplicatePortError(
                f"owner {owner!r} lists duplicate port(s): {duplicates}"
            )
        unknown = sorted(name for name in names if name not in PORT_BY_NAME)
        if unknown:
            raise UnknownPortError(f"owner {owner!r} claimed unknown port(s): {unknown}")
        conflicts = [(name, self._owners[name]) for name in names if name in self._owners]
        if conflicts:
            details = ", ".join(f"{port}<-{current}" for port, current in conflicts)
            raise PortClaimConflictError(
                f"owner {owner!r} cannot claim already-owned port(s): {details}"
            )
        for name in names:
            self._owners[name] = owner

    def release(self, owner: str) -> None:
        """Release all ports owned by one owner (for explicit lifecycle cleanup)."""
        for port in [p for p, current in self._owners.items() if current == owner]:
            del self._owners[port]

    def owner_of(self, port: str) -> str | None:
        return self._owners.get(port)

    @property
    def owners(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._owners))

    def validate_complete(self) -> None:
        missing = sorted(set(PORT_BY_NAME) - set(self._owners))
        if missing:
            raise MissingPortError(
                f"{len(missing)} LoadUnitS2 port(s) are not claimed by any owner: {missing}"
            )


class LoadUnitS2Bundles:
    """Root/channel Bundle collection plus its verified port ownership."""

    __slots__ = ("_root", "_channels", "_ownership", "_actual_ports")

    def __init__(
        self,
        root: Bundle,
        channels: Mapping[str, Bundle],
        ownership: PortOwnership,
        actual_ports: Mapping[str, Any],
    ) -> None:
        self._root = root
        self._channels = MappingProxyType(dict(channels))
        self._ownership = ownership
        self._actual_ports = MappingProxyType(dict(actual_ports))

    @property
    def root(self) -> Bundle:
        return self._root

    @property
    def channels(self) -> Mapping[str, Bundle]:
        return self._channels

    @property
    def ownership(self) -> PortOwnership:
        return self._ownership

    @property
    def actual_ports(self) -> Mapping[str, Any]:
        return self._actual_ports

    def channel(self, name: str) -> Bundle:
        try:
            return self._channels[name]
        except KeyError as error:
            raise UnknownPortError(f"unknown LoadUnitS2 channel: {name!r}") from error

    def signals(self, channel: str) -> tuple[Any, ...]:
        """Return the real DUT port objects bound to one channel bundle."""
        return tuple(signal for _, signal in self.channel(channel).leaves())

    def drive(self, channel: str, values: Mapping[str, Any]) -> None:
        """Drive one complete input channel; reject output and missing/extra fields."""
        bundle = self.channel(channel)
        if channel not in INPUT_CHANNELS:
            raise DirectionMismatchError(
                f"channel {channel!r} is {next(iter(FIELD_BY_CHANNEL[channel].values())).direction}; "
                "only input channels can be driven"
            )
        bundle.drive(values)

    def sample(self) -> BundleValue:
        """Sample the full 331-port bundle tree into immutable values."""
        return self._root.sample()

    def sample_channel(self, channel: str) -> BundleValue:
        return self.channel(channel).sample()


def bind_loadunits2(root: Any) -> LoadUnitS2Bundles:
    """Bind all 331 real LoadUnitS2 ports through Toffee Bundles with unique ownership."""
    actual_ports = validate_exported_ports(root)
    ownership = PortOwnership()
    channels: dict[str, Bundle] = {}
    for channel in CHANNELS:
        fields = FIELD_BY_CHANNEL[channel]
        specs = tuple(fields.values())
        ownership.claim(channel, (spec.port for spec in specs))
        schema = {
            spec.field: Field(spec.port, width=spec.width)
            for spec in specs
        }
        bundle = Bundle.bind(root, schema, path=f"LoadUnitS2.{channel}")
        bound_signals = dict(bundle.leaves())
        for field_name, spec in fields.items():
            leaf_path = f"LoadUnitS2.{channel}.{field_name}"
            if leaf_path not in bound_signals:
                raise MissingPortError(f"bound bundle is missing leaf {leaf_path}")
            if bound_signals[leaf_path] is not actual_ports[spec.port]:
                raise DuplicatePortError(
                    f"bundle leaf {leaf_path} does not reference real port {spec.port}"
                )
        channels[channel] = bundle
    ownership.validate_complete()
    bound_leaf_count = sum(1 for bundle in channels.values() for _ in bundle.leaves())
    if bound_leaf_count != EXPECTED_PORT_COUNT:
        raise DuplicatePortError(
            f"bound bundle exposes {bound_leaf_count} leaves, expected {EXPECTED_PORT_COUNT}"
        )
    root_bundle = Bundle(
        {channel: channels[channel] for channel in CHANNELS},
        path="LoadUnitS2",
    )
    return LoadUnitS2Bundles(root_bundle, channels, ownership, actual_ports)
