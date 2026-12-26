"""Minimal independent model/oracle for the LoadUnitS1 basic API.

This module is intentionally small: it supplies the independent criterion the
stage-9 basic API needs before the optional full reference-model stage is
enabled.  It never reads DUT internals or DUT outputs to form an expectation;
all formulas come from the candidate design/verification specification
(inferred basis):

  * Redirect pipeline and kill predicate: S1-REDIR-PIPE, S1-KILL.
  * Minimal legal noQuery transaction expected outputs: S1-PADDR, S1-TLB,
    S1-EXC, S1-TRIG, S1-KILLPATH, S1-TAIL, S1-REPLAY, S1-META, S1-PREF,
    S1-PIPEOUT-PASS, S1-REG.
  * Idle cycle control outputs: S1-REG, S1-KILLPATH.

Scope limits (kept explicit):
  * Perf outputs are not compared until two cycles of known input history exist
    (S1-PERF); they are outside this minimal oracle.
  * unalignTail payload bits are outside the minimal oracle (unalignHead=0).
  * pbmt=0 on non-hit relies on the OBS-PBMT constant assumption.
  * Producer encodings for entrance/accessType are not confirmed; the minimal
    transaction uses neutral zero encodings and does not claim producer
    reachability (SC-LEGAL-DOMAIN remains open).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Mapping

from transactions import (
    CsrTriggerConfig,
    CycleRequest,
    PipeInRequest,
    RedirectRequest,
    StaNukeQuerySlot,
    StaS2HeadNukeQuerySlot,
    TlbResponse,
    UnalignTailReady,
    UncacheBypassResponse,
    SpecialModeRequest,
)


@dataclass(frozen=True)
class RedirectBits:
    """Redirect payload bits compared against a pipeIn request."""

    level: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0


@dataclass(frozen=True)
class RedirectPipeState:
    """Post-edge two-stage redirect valid/bits pipeline state (S1-REDIR-PIPE)."""

    next_valid: int = 0
    next_bits: RedirectBits = RedirectBits()
    next_next_valid: int = 0
    next_next_bits: RedirectBits = RedirectBits()


def initial_redirect_state() -> RedirectPipeState:
    """State after power-on/clear: both valid stages are 0, bits unused."""
    return RedirectPipeState()


def clear_redirect_valid(state: RedirectPipeState) -> RedirectPipeState:
    """Asynchronous reset clears only the two valid stages; bits are preserved."""
    return replace(state, next_valid=0, next_next_valid=0)


def _bits_of(redirect: RedirectRequest) -> RedirectBits:
    return RedirectBits(
        level=redirect.level,
        robIdx_flag=redirect.robIdx_flag,
        robIdx_value=redirect.robIdx_value,
        robIdx_isFormer=redirect.robIdx_isFormer,
    )


def advance_redirect(
    state: RedirectPipeState, redirect: RedirectRequest
) -> RedirectPipeState:
    """Advance the two-stage redirect pipeline by one rising edge.

    redirectNext_valid <= io_redirect_valid; redirectNextNext_valid <= old
    redirectNext_valid.  Bits load only when the corresponding valid condition
    is satisfied, otherwise they hold the previous value.
    """
    current_bits = _bits_of(redirect)
    new_next_valid = 1 if redirect.valid else 0
    new_next_bits = current_bits if redirect.valid else state.next_bits
    new_next_next_valid = state.next_valid
    new_next_next_bits = (
        state.next_bits if state.next_valid else state.next_next_bits
    )
    return RedirectPipeState(
        next_valid=new_next_valid,
        next_bits=new_next_bits,
        next_next_valid=new_next_next_valid,
        next_next_bits=new_next_next_bits,
    )


def _match(pipe_in: PipeInRequest, bits: RedirectBits) -> int:
    same = int(
        pipe_in.uop_robIdx_flag == bits.robIdx_flag
        and pipe_in.uop_robIdx_value == bits.robIdx_value
    )
    level_term = int(
        bits.level == 1
        and same
        and pipe_in.uop_robIdx_isFormer == bits.robIdx_isFormer
    )
    age_term = (
        pipe_in.uop_robIdx_flag
        ^ bits.robIdx_flag
        ^ int(pipe_in.uop_robIdx_value > bits.robIdx_value)
    )
    former_term = int(
        same == 1
        and pipe_in.uop_robIdx_isFormer == 0
        and bits.robIdx_isFormer == 1
    )
    return int(level_term | age_term | former_term)


def kill_for(
    pipe_in: PipeInRequest,
    redirect: RedirectRequest,
    post_edge_state: RedirectPipeState,
) -> int:
    """Independent kill predicate (S1-KILL) using post-edge redirect state.

    The caller supplies the pipeline state *after* the current edge has loaded
    the current redirect input, matching the sampling phase where combinational
    kill outputs use the updated redirectNext/redirectNextNext registers.
    """
    if not pipe_in.valid:
        return 1
    if redirect.valid and _match(pipe_in, _bits_of(redirect)):
        return 1
    if post_edge_state.next_valid and _match(pipe_in, post_edge_state.next_bits):
        return 1
    if (
        post_edge_state.next_next_valid
        and _match(pipe_in, post_edge_state.next_next_bits)
        and (pipe_in.entrance & 1)
    ):
        return 1
    return 0


def _is_idle_channel(payload: Mapping[str, int]) -> bool:
    return all(value == 0 for value in payload.values())


def is_minimal_noquery(request: CycleRequest) -> bool:
    """True when request is inside the minimal noQuery oracle scope.

    Restricted to features whose candidate formulas are unambiguous in the
    verification spec; avoids open/conflicting behaviors (bp/special/nuke/
    sw-prefetch/uncacheReplay/tail).  Redirect pipeline state must also be
    idle (checked by the environment before using this oracle).
    """
    pipe_in = request.pipe_in
    if not (
        pipe_in.valid == 1
        and pipe_in.noQuery == 1
        and pipe_in.unalignHead == 0
        and pipe_in.uncacheReplay == 0
        and pipe_in.ncReplay == 0
        and pipe_in.accessType_instrType == 0
        and pipe_in.accessType_pftType == 0
        and pipe_in.entrance == 0
    ):
        return False
    if request.redirect.valid != 0:
        return False
    if not _is_idle_channel(request.redirect):
        return False
    if request.special.specialMode != 0:
        return False
    if request.uncache_bypass.valid != 0:
        return False
    if request.unalign_tail_ready.ready != 0:
        return False
    if request.tlb_resp.miss != 0:
        return False
    if not _is_idle_channel(request.csr_trigger):
        return False
    for slot in request.sta_nuke_query:
        if slot.valid != 0:
            return False
    for slot in request.sta_s2head_nuke_query:
        if slot.valid != 0:
            return False
    return True


def expected_minimal_noquery(request: CycleRequest) -> dict[str, int]:
    """Independent fixed-form expected ports for a minimal legal noQuery cycle.

    Derivation (all candidate inferred formulas from the spec):
      kill=0 because valid=1 and redirect pipeline idle.
      tlbHit=0 (noQuery), tlbMiss=0 (miss=0), tlbException=0.
      paddr=pipeIn.paddr (noQuery, bypass.valid=0); forward/tlb/dcache paddr same.
      pipeOut payload passes through pipeIn fields per S1-PIPEOUT-PASS.
    """
    if not is_minimal_noquery(request):
        raise ValueError(
            "expected_minimal_noquery only covers the minimal legal noQuery "
            "transaction; supply an explicit independent expected mapping"
        )
    pi = request.pipe_in
    tlb = request.tlb_resp
    paddr = pi.paddr
    expected: dict[str, int] = {
        # Register valid / computed control flags
        "io_pipeOut_valid": 1,
        "io_pipeOut_bits_uop_exceptionVec_13": 0,
        "io_pipeOut_bits_uop_exceptionVec_5": 0,
        "io_pipeOut_bits_uop_exceptionVec_21": 0,
        "io_pipeOut_bits_uop_exceptionVec_3": 0,
        "io_pipeOut_bits_uop_trigger": 0xF,
        "io_pipeOut_bits_paddr": paddr,
        "io_pipeOut_bits_fullva": tlb.fullva,
        "io_pipeOut_bits_gpaddr": tlb.gpaddr_0,
        "io_pipeOut_bits_tlbAccessResult": 1,
        "io_pipeOut_bits_pbmt": 0,
        "io_pipeOut_bits_tlbException_vaNeedExt": tlb.excp_0_vaNeedExt,
        "io_pipeOut_bits_tlbException_isHyper": tlb.excp_0_isHyper,
        "io_pipeOut_bits_isForVSnonLeafPTE": tlb.isForVSnonLeafPTE,
        "io_pipeOut_bits_cause_11": 0,
        "io_pipeOut_bits_specialModeReplay": 0,
        "io_pipeOut_bits_fastReplayNukeFirst": 0,
        "io_pipeOut_bits_shouldFastReplay": 0,
        # Combinational kill / paddr / metadata / prefetch outputs
        "io_tlbReqKill": 0,
        "io_tlbPAddr": paddr,
        "io_dcachePAddr": paddr,
        "io_dcacheKill": 0,
        "io_storeForwardReq_paddr": paddr,
        "io_mshrForwardReq_paddr": paddr,
        "io_tldForwardReq_paddr": paddr,
        "io_sqForwardKill": 0,
        "io_sbufferForwardKill": 0,
        "io_uncacheForwardKill": 0,
        "io_dataPathMeta_valid": 1,
        "io_dataPathMeta_bits_bankOffset": paddr & 0xF,
        "io_dataPathMeta_bits_fuOpType": pi.uop_fuOpType,
        "io_dataPathMeta_bits_fpWen": pi.uop_fpWen,
        "io_dataPathMeta_bits_isNCReplay": 0,
        "io_dataPathMeta_bits_isMMIOReplay": 0,
        "io_dataPathMeta_bits_isUnalignHead": 0,
        "io_unalignTail_valid": 0,
        "io_prefetchTrainHint": 0,
        "io_swInstrPrefetch_valid": 0,
        "io_swInstrPrefetch_bits_vaddr": pi.vaddr,
    }
    # Pass-through pipeOut fields (S1-PIPEOUT-PASS + exceptionVec subset).
    passthrough = (
        "entrance",
        "accessType_instrType",
        "accessType_pftType",
        "accessType_pftCoh",
        "uop_exceptionVec_23",
        "uop_exceptionVec_19",
        "uop_exceptionVec_15",
        "uop_exceptionVec_7",
        "uop_exceptionVec_6",
        "uop_isRVC",
        "uop_ftqPtr_flag",
        "uop_ftqPtr_value",
        "uop_ftqOffset",
        "uop_fuOpType",
        "uop_rfWen",
        "uop_fpWen",
        "uop_vecWen",
        "uop_v0Wen",
        "uop_pdest",
        "uop_robIdx_flag",
        "uop_robIdx_value",
        "uop_robIdx_isFormer",
        "uop_storeSetHit",
        "uop_waitSqIdx_first_flag",
        "uop_waitSqIdx_second_flag",
        "uop_waitSqIdx_value",
        "uop_loadWaitBit",
        "uop_loadWaitStrict",
        "uop_lqIdx_flag",
        "uop_lqIdx_value",
        "uop_sqIdx_first_flag",
        "uop_sqIdx_second_flag",
        "uop_sqIdx_value",
        "vaddr",
        "size",
        "mask",
        "align",
        "unalignHead",
        "replayQueueIdx",
        "uncacheReplay",
        "ncReplay",
    )
    for name in passthrough:
        expected[f"io_pipeOut_bits_{name}"] = int(pi[name])
    return expected


def expected_idle_cycle() -> dict[str, int]:
    """Independent expected control outputs for a pipeIn.valid=0 empty cycle.

    S1-REG/S1-KILLPATH: kill=1 because ~pipeIn.valid, so all downstream kill
    outputs are 1 and dataPathMeta_valid=0; pipeOutValid=0; tail/prefetch/
    swInstrPrefetch valids are 0.  Payload/perf hold old values and are not
    compared here.
    """
    return {
        "io_pipeOut_valid": 0,
        "io_tlbReqKill": 1,
        "io_dcacheKill": 1,
        "io_sqForwardKill": 1,
        "io_sbufferForwardKill": 1,
        "io_uncacheForwardKill": 1,
        "io_dataPathMeta_valid": 0,
        "io_unalignTail_valid": 0,
        "io_prefetchTrainHint": 0,
        "io_swInstrPrefetch_valid": 0,
    }


TAIL_PASS_FIELDS = (
    "accessType_instrType",
    "accessType_pftType",
    "accessType_pftCoh",
    "uop_exceptionVec_23",
    "uop_exceptionVec_19",
    "uop_exceptionVec_15",
    "uop_exceptionVec_7",
    "uop_exceptionVec_6",
    "uop_isRVC",
    "uop_ftqPtr_flag",
    "uop_ftqPtr_value",
    "uop_ftqOffset",
    "uop_fuOpType",
    "uop_rfWen",
    "uop_fpWen",
    "uop_vecWen",
    "uop_v0Wen",
    "uop_pdest",
    "uop_robIdx_flag",
    "uop_robIdx_value",
    "uop_robIdx_isFormer",
    "uop_storeSetHit",
    "uop_waitSqIdx_first_flag",
    "uop_waitSqIdx_second_flag",
    "uop_waitSqIdx_value",
    "uop_loadWaitBit",
    "uop_loadWaitStrict",
    "uop_lqIdx_flag",
    "uop_lqIdx_value",
    "uop_sqIdx_first_flag",
    "uop_sqIdx_second_flag",
    "uop_sqIdx_value",
    "paddr",
    "mshrId",
    "replayQueueIdx",
    "uncacheReplay",
    "ncReplay",
)


def expected_control_cycle(
    request: CycleRequest,
    pre_state: RedirectPipeState,
    post_edge_state: RedirectPipeState,
) -> dict[str, int]:
    """Independent control-output expectation for an active-scenario cycle.

    Uses the S1-KILL predicate twice with the correct sampling phase:
      * kill_pre  = kill_for(request.pipe_in, request.redirect, pre_state)
        drives the registered io_pipeOut_valid (~kill & pipeIn.valid);
      * kill_post = kill_for(request.pipe_in, request.redirect, post_edge_state)
        drives the post-edge combinational kill/meta outputs.
    The caller must keep specialMode=0 and the open sw-prefetch extension
    disabled (instrType[2]=0 or pftType[1]=0) so tlbReqKill == kill under the
    active S1-KILLPATH formula.
    """
    pi = request.pipe_in
    tlb = request.tlb_resp
    if request.special.specialMode:
        raise ValueError("specialModeReplay is open (S1-SPECIAL); not in active oracle scope")
    instr_type = pi.accessType_instrType
    pft_type = pi.accessType_pftType
    if ((instr_type >> 2) & 1) and ((pft_type >> 1) & 1):
        raise ValueError(
            "sw-prefetch tlbReqKill extension is open (S1-TLBREQKILL); disable instrType[2]/pftType[1]"
        )
    kill_pre = kill_for(pi, request.redirect, pre_state)
    kill_post = kill_for(pi, request.redirect, post_edge_state)
    tlb_hit = int(bool(tlb.valid and not tlb.miss and not pi.noQuery))
    tlb_miss = int(bool(tlb.valid and tlb.miss))
    pf = int(bool(tlb_hit and tlb.excp_0_pf_ld))
    af = int(bool(tlb_hit and tlb.excp_0_af_ld))
    gpf = int(bool(tlb_hit and tlb.excp_0_gpf_ld))
    tlb_exception = int(bool(pf or af or gpf))
    kill_dcache = int(bool(kill_post or tlb_miss or tlb_exception))
    return {
        "io_pipeOut_valid": int(bool(pi.valid and not kill_pre)),
        "io_tlbReqKill": kill_post,
        "io_dcacheKill": kill_dcache,
        "io_sqForwardKill": kill_dcache,
        "io_sbufferForwardKill": kill_dcache,
        "io_uncacheForwardKill": kill_post,
        "io_dataPathMeta_valid": int(bool(pi.valid and not kill_post)),
    }


def expected_tail(pipe_in: PipeInRequest) -> dict[str, int]:
    """Independent S1-TAIL/S1-TAIL-PASS combinational expectation.

    Includes valid, next-line vaddr/fullva, overflow mask and every exported
    pass-through field.  Formulas are the candidate inferred design-spec ones
    (bit15 of mask is 0; low 4 bits may be non-zero).
    """
    vaddr_next = ((((pipe_in.vaddr >> 4) + 1) & ((1 << 46) - 1)) << 4)
    fullva_next = ((((pipe_in.fullva >> 4) + 1) & ((1 << 60) - 1)) << 4)
    fu_op = pipe_in.uop_fuOpType
    if (fu_op >> 3) & 1:
        base = 0xFFFF
    else:
        size_code = (fu_op >> 1) & 0x7
        base = (1 << (1 << size_code)) - 1
    mask = ((base << (pipe_in.vaddr & 0xF)) >> 16) & 0x7FFF
    expected: dict[str, int] = {
        "io_unalignTail_valid": int(bool(pipe_in.valid and pipe_in.unalignHead)),
        "io_unalignTail_bits_vaddr": vaddr_next,
        "io_unalignTail_bits_fullva": fullva_next,
        "io_unalignTail_bits_mask": mask,
    }
    for name in TAIL_PASS_FIELDS:
        expected[f"io_unalignTail_bits_{name}"] = int(pipe_in[name])
    return expected


def expected_trigger_action(request: CycleRequest) -> int:
    """Independent S1-TRIG triggerAction expectation (scalar/vector/chain).

    Returns the 4-bit action written to io_pipeOut_bits_uop_trigger on the
    next edge.  MatchType=1 is treated as no-match (deferred SC-TRIG-UNKNOWN is
    not exercised by active scenarios).  Only legal chain combinations with
    chain_i=0 for i>0 are intended by SC-TRIG-CHAIN.
    """
    pi = request.pipe_in
    tlb = request.tlb_resp
    csr = request.csr_trigger
    if pi.noQuery:
        return 0xF
    vaddr = tlb.fullva & ((1 << 50) - 1)
    instr_type = pi.accessType_instrType
    is_vector_unit_stride = bool(((instr_type >> 1) & 1) and (((pi.uop_fuOpType >> 5) & 0x3) == 0))
    is_prf = bool((instr_type >> 2) & 1)
    debug_mode = bool(csr.debugMode)
    hits: list[int] = []
    for index in range(4):
        enabled = bool(
            not getattr(csr, f"tdataVec_{index}_select")
            and not debug_mode
            and getattr(csr, f"tEnableVec_{index}")
            and getattr(csr, f"tdataVec_{index}_load")
        )
        tdata2 = int(getattr(csr, f"tdataVec_{index}_tdata2"))
        if is_vector_unit_stride:
            hit = (
                enabled
                and ((vaddr >> 4) == (tdata2 >> 4))
                and bool((pi.mask >> (tdata2 & 0xF)) & 1)
            )
        else:
            match_type = int(getattr(csr, f"tdataVec_{index}_matchType"))
            target = tdata2 & ((1 << 50) - 1)
            if match_type == 3:
                condition = vaddr < target
            elif match_type == 2:
                condition = vaddr >= target
            elif match_type == 0:
                condition = vaddr == target
            else:
                condition = False
            hit = enabled and (not is_prf) and condition
        hits.append(int(bool(hit)))
    fires: list[int] = []
    for index in range(4):
        chain_i = bool(getattr(csr, f"tdataVec_{index}_chain"))
        if index == 0:
            fire = bool(hits[0] and not chain_i)
        else:
            chain_prev = bool(getattr(csr, f"tdataVec_{index - 1}_chain"))
            timing_prev = int(getattr(csr, f"tdataVec_{index - 1}_timing"))
            timing_i = int(getattr(csr, f"tdataVec_{index}_timing"))
            linked_ok = (not chain_prev) or bool(
                hits[index - 1] and (timing_prev == timing_i)
            )
            fire = bool(hits[index] and (not chain_i) and linked_ok)
        fires.append(int(fire))
    action_one = any(
        fires[index] and int(getattr(csr, f"tdataVec_{index}_action")) == 1
        for index in range(4)
    )
    action_zero = any(
        fires[index] and int(getattr(csr, f"tdataVec_{index}_action")) == 0
        for index in range(4)
    )
    if action_one:
        return 0x1
    if action_zero and csr.triggerCanRaiseBpExp:
        return 0xA
    return 0xF


def expected_should_fast_replay(request: CycleRequest, *, bp: int = 0) -> int:
    """Independent S1-REPLAY shouldFastReplay expectation (bp fixed to 0)."""
    pi = request.pipe_in
    tlb = request.tlb_resp
    inject_valid = bool(pi.valid and pi.unalignHead)
    tlb_hit = bool(tlb.valid and not tlb.miss and not pi.noQuery)
    tlb_miss = bool(tlb.valid and tlb.miss)
    tlb_exception = bool(
        tlb_hit
        and (tlb.excp_0_pf_ld or tlb.excp_0_af_ld or tlb.excp_0_gpf_ld)
    )
    ready = bool(request.unalign_tail_ready.ready)
    return int(
        bool(inject_valid and not ready and not tlb_miss and not (tlb_exception or bp))
    )


def expected_perf(prev_valid: int, prev_miss: int) -> dict[str, int]:
    """Independent S1-PERF two-stage shift expectation for the next snapshot.

    Outputs are 6 bits with bits[5:1] always zero; the second register presents
    the previous snapshot cycle's (pipeIn.valid) and (pipeIn.valid & miss).
    """
    return {
        "io_perf_0_value": int(bool(prev_valid)),
        "io_perf_1_value": int(bool(prev_valid and prev_miss)),
    }


PIPEOUT_PASSTHROUGH_FIELDS = (
    "entrance",
    "accessType_instrType",
    "accessType_pftType",
    "accessType_pftCoh",
    "uop_exceptionVec_23",
    "uop_exceptionVec_19",
    "uop_exceptionVec_15",
    "uop_exceptionVec_7",
    "uop_exceptionVec_6",
    "uop_isRVC",
    "uop_ftqPtr_flag",
    "uop_ftqPtr_value",
    "uop_ftqOffset",
    "uop_fuOpType",
    "uop_rfWen",
    "uop_fpWen",
    "uop_vecWen",
    "uop_v0Wen",
    "uop_pdest",
    "uop_robIdx_flag",
    "uop_robIdx_value",
    "uop_robIdx_isFormer",
    "uop_storeSetHit",
    "uop_waitSqIdx_first_flag",
    "uop_waitSqIdx_second_flag",
    "uop_waitSqIdx_value",
    "uop_loadWaitBit",
    "uop_loadWaitStrict",
    "uop_lqIdx_flag",
    "uop_lqIdx_value",
    "uop_sqIdx_first_flag",
    "uop_sqIdx_second_flag",
    "uop_sqIdx_value",
    "vaddr",
    "size",
    "mask",
    "align",
    "unalignHead",
    "replayQueueIdx",
    "uncacheReplay",
    "ncReplay",
)


def _paddr_terms(request: CycleRequest) -> tuple[int, int]:
    """Public-input paddr selection (S1-PADDR): (noQueryPAddr, paddr)."""
    pi = request.pipe_in
    bypass = request.uncache_bypass
    no_query_paddr = bypass.paddr if bypass.valid else pi.paddr
    paddr = no_query_paddr if pi.noQuery else request.tlb_resp.paddr_0
    return no_query_paddr, paddr


def _pref_expected(request: CycleRequest, kill_post: int) -> dict[str, int]:
    """Independent S1-PREF combinational outputs from current public inputs."""
    pi = request.pipe_in
    instr_type = pi.accessType_instrType
    pft_type = pi.accessType_pftType
    is_sw_instr_prefetch = bool(
        ((instr_type >> 2) & 1) and ((pft_type >> 1) & 1) and (pft_type & 1)
    )
    hint = int(
        bool(
            pi.valid
            and not kill_post
            and (((pi.entrance >> 6) & 1) or ((pi.entrance >> 5) & 1))
            and not is_sw_instr_prefetch
        )
    )
    return {
        "io_prefetchTrainHint": hint,
        "io_swInstrPrefetch_valid": int(bool(pi.valid and is_sw_instr_prefetch)),
        "io_swInstrPrefetch_bits_vaddr": int(pi.vaddr),
    }


def expected_active_cycle(
    request: CycleRequest,
    pre_state: RedirectPipeState,
    post_edge_state: RedirectPipeState,
) -> dict[str, int]:
    """Independent expectation for an active (non-open) valid pipeIn cycle.

    Covers S1-KILL/S1-KILLPATH control outputs, S1-PADDR/S1-TLB/S1-EXC merged
    fields, S1-META metadata/forward paddr, S1-TAIL/S1-TAIL-PASS outputs,
    S1-PREF outputs, S1-TRIG trigger action and S1-PIPEOUT-PASS pass-through
    fields.  Open/conflicting behaviors (specialModeReplay when specialMode=1,
    nuke match outputs when a nuke query slot is valid, bp when trigger action
    is not 0xF, 6-bit perf counting) are omitted or handled by their explicit
    observation-only helpers.  The caller must supply a valid pipeIn cycle
    with specialMode=0 and the sw-prefetch tlbReqKill extension disabled.
    """
    pi = request.pipe_in
    tlb = request.tlb_resp
    if pi.valid != 1:
        raise ValueError("expected_active_cycle requires pipeIn.valid=1")
    control = expected_control_cycle(request, pre_state, post_edge_state)
    kill_post = kill_for(pi, request.redirect, post_edge_state)
    no_query_paddr, paddr = _paddr_terms(request)
    tlb_hit = int(bool(tlb.valid and not tlb.miss and not pi.noQuery))
    tlb_miss = int(bool(tlb.valid and tlb.miss))
    pf = int(bool(tlb_hit and tlb.excp_0_pf_ld))
    af = int(bool(tlb_hit and tlb.excp_0_af_ld))
    gpf = int(bool(tlb_hit and tlb.excp_0_gpf_ld))
    expected: dict[str, int] = dict(control)
    expected.update(
        {
            "io_tlbPAddr": no_query_paddr,
            "io_dcachePAddr": no_query_paddr if pi.noQuery else tlb.paddr_1,
            "io_storeForwardReq_paddr": paddr,
            "io_mshrForwardReq_paddr": paddr,
            "io_tldForwardReq_paddr": paddr,
            "io_dataPathMeta_valid": int(bool(pi.valid and not kill_post)),
            "io_dataPathMeta_bits_bankOffset": paddr & 0xF,
            "io_dataPathMeta_bits_fuOpType": pi.uop_fuOpType,
            "io_dataPathMeta_bits_fpWen": pi.uop_fpWen,
            "io_dataPathMeta_bits_isNCReplay": int(
                bool(pi.uncacheReplay and pi.ncReplay)
            ),
            "io_dataPathMeta_bits_isMMIOReplay": int(
                bool(pi.uncacheReplay and not pi.ncReplay)
            ),
            "io_dataPathMeta_bits_isUnalignHead": pi.unalignHead,
        }
    )
    expected.update(expected_tail(pi))
    expected.update(_pref_expected(request, kill_post))
    expected.update(
        {
            "io_pipeOut_bits_paddr": paddr,
            "io_pipeOut_bits_fullva": tlb.fullva,
            "io_pipeOut_bits_gpaddr": tlb.gpaddr_0,
            "io_pipeOut_bits_tlbAccessResult": (
                1 if pi.noQuery else (2 if tlb_hit else 4)
            ),
            "io_pipeOut_bits_pbmt": tlb.pbmt_0 if tlb_hit else 0,
            "io_pipeOut_bits_tlbException_vaNeedExt": tlb.excp_0_vaNeedExt,
            "io_pipeOut_bits_tlbException_isHyper": tlb.excp_0_isHyper,
            "io_pipeOut_bits_isForVSnonLeafPTE": tlb.isForVSnonLeafPTE,
            "io_pipeOut_bits_uop_exceptionVec_13": pf,
            "io_pipeOut_bits_uop_exceptionVec_5": af,
            "io_pipeOut_bits_uop_exceptionVec_21": gpf,
        }
    )
    trigger_action = expected_trigger_action(request)
    expected["io_pipeOut_bits_uop_trigger"] = trigger_action
    if trigger_action == 0xF:
        expected["io_pipeOut_bits_uop_exceptionVec_3"] = 0
        expected["io_pipeOut_bits_shouldFastReplay"] = expected_should_fast_replay(
            request, bp=0
        )
    if request.special.specialMode == 0:
        expected["io_pipeOut_bits_specialModeReplay"] = 0
    any_nuke_valid = any(slot.valid for slot in request.sta_nuke_query) or any(
        slot.valid for slot in request.sta_s2head_nuke_query
    )
    if not any_nuke_valid:
        expected["io_pipeOut_bits_cause_11"] = 0
        expected["io_pipeOut_bits_fastReplayNukeFirst"] = 0
    for name in PIPEOUT_PASSTHROUGH_FIELDS:
        expected[f"io_pipeOut_bits_{name}"] = int(pi[name])
    return expected


def expected_open_special_observation(
    request: CycleRequest,
    post_edge_state: RedirectPipeState,
) -> dict[str, int]:
    """Candidate observation expectation for open S1-SPECIAL/S1-TLBREQKILL.

    Basis=open (source/RTL candidate formula; the verification spec keeps
    S1-SPECIAL and S1-TLBREQKILL open until the design owner confirms the
    comparison field and extension term).  This helper exists only to record
    observation-only functional coverage of legal input cycles; it grants no
    correctness credit to the open requirement.
    """
    pi = request.pipe_in
    tlb = request.tlb_resp
    special = request.special
    if pi.valid != 1:
        raise ValueError(
            "expected_open_special_observation requires pipeIn.valid=1"
        )
    kill_post = kill_for(pi, request.redirect, post_edge_state)
    lq_matches_head = bool(
        pi.uop_lqIdx_flag == special.lqHeadPtr_flag
        and pi.uop_lqIdx_value == special.lqHeadPtr_value
    )
    special_mode_replay = int(bool(special.specialMode and not lq_matches_head))
    tlb_hit = int(bool(tlb.valid and not tlb.miss and not pi.noQuery))
    tlb_miss = int(bool(tlb.valid and tlb.miss))
    pf = int(bool(tlb_hit and tlb.excp_0_pf_ld))
    af = int(bool(tlb_hit and tlb.excp_0_af_ld))
    gpf = int(bool(tlb_hit and tlb.excp_0_gpf_ld))
    tlb_exception = int(bool(pf or af or gpf))
    kill_dcache = int(
        bool(kill_post or tlb_miss or tlb_exception or special_mode_replay)
    )
    instr_type = pi.accessType_instrType
    pft_type = pi.accessType_pftType
    sw_prefetch_extension = bool(
        ((instr_type >> 2) & 1)
        and ((pft_type >> 1) & 1)
        and not (pi.valid and tlb.valid and tlb.fastMiss)
    )
    tlb_req_kill = int(
        bool(kill_post or special_mode_replay or sw_prefetch_extension)
    )
    return {
        "io_pipeOut_bits_specialModeReplay": special_mode_replay,
        "io_tlbReqKill": tlb_req_kill,
        "io_dcacheKill": kill_dcache,
        "io_sqForwardKill": kill_dcache,
        "io_sbufferForwardKill": kill_dcache,
    }


def _nuke_rob_age(pipe_in: PipeInRequest, slot: object) -> int:
    flag_diff = int(pipe_in.uop_robIdx_flag) ^ int(getattr(slot, "robIdx_flag"))
    value_greater = int(
        pipe_in.uop_robIdx_value > getattr(slot, "robIdx_value")
    )
    same_entry_former = int(
        pipe_in.uop_robIdx_flag == getattr(slot, "robIdx_flag")
        and pipe_in.uop_robIdx_value == getattr(slot, "robIdx_value")
        and not pipe_in.uop_robIdx_isFormer
        and getattr(slot, "robIdx_isFormer")
    )
    return int(bool(flag_diff ^ value_greater) or bool(same_entry_former))


def expected_open_nuke_observation(request: CycleRequest) -> dict[str, int]:
    """Candidate observation expectation for open S1-NUKE-CAUSE/FAST outputs.

    Basis=open: the query slot range and S2Head matchType rule conflict
    between design summary, source and RTL (OBS-S2NUKE-MT).  The formula here
    follows the generated RTL candidate only to observe legal input cycles and
    carries no correctness credit for the open requirements.
    """
    pi = request.pipe_in
    tlb = request.tlb_resp
    if pi.valid != 1:
        raise ValueError("expected_open_nuke_observation requires pipeIn.valid=1")
    _, paddr = _paddr_terms(request)
    paddr48 = int(paddr) & ((1 << 48) - 1)
    tlb_hit = int(bool(tlb.valid and not tlb.miss and not pi.noQuery))

    def slot_match(slot: object, *, s2head: bool) -> bool:
        if not getattr(slot, "valid"):
            return False
        slot_paddr = int(getattr(slot, "paddr")) & ((1 << 48) - 1)
        if s2head or int(getattr(slot, "matchType", 0)) != 2:
            paddr_match = (slot_paddr >> 4) == (paddr48 >> 4)
        else:
            paddr_match = (slot_paddr >> 6) == (paddr48 >> 6)
        mask_overlap = bool(
            (int(getattr(slot, "mask")) & int(pi.mask)) & 0xFFFF
        )
        return bool(
            paddr_match
            and _nuke_rob_age(pi, slot)
            and mask_overlap
        )

    slots = [
        (request.sta_nuke_query[0], False),
        (request.sta_nuke_query[1], False),
        (request.sta_s2head_nuke_query[0], True),
        (request.sta_s2head_nuke_query[1], True),
    ]
    any_match = any(slot_match(slot, s2head=is_s2head) for slot, is_s2head in slots)
    cause_11 = int(bool(any_match and (tlb_hit or pi.noQuery)))
    wait_sq = (
        pi.uop_waitSqIdx_first_flag,
        pi.uop_waitSqIdx_second_flag,
        pi.uop_waitSqIdx_value,
    )
    fast_match = False
    for slot, _ in slots:
        if not getattr(slot, "valid"):
            continue
        slot_sq = (
            getattr(slot, "sqIdx_first_flag"),
            getattr(slot, "sqIdx_second_flag"),
            getattr(slot, "sqIdx_value"),
        )
        if slot_sq == wait_sq:
            fast_match = True
    fast_replay_nuke_first = int(bool(pi.uop_storeSetHit and fast_match))
    return {
        "io_pipeOut_bits_cause_11": cause_11,
        "io_pipeOut_bits_fastReplayNukeFirst": fast_replay_nuke_first,
    }


__all__ = [
    "PIPEOUT_PASSTHROUGH_FIELDS",
    "RedirectBits",
    "RedirectPipeState",
    "TAIL_PASS_FIELDS",
    "advance_redirect",
    "clear_redirect_valid",
    "expected_active_cycle",
    "expected_control_cycle",
    "expected_idle_cycle",
    "expected_minimal_noquery",
    "expected_open_nuke_observation",
    "expected_open_special_observation",
    "expected_perf",
    "expected_should_fast_replay",
    "expected_tail",
    "expected_trigger_action",
    "initial_redirect_state",
    "is_minimal_noquery",
    "kill_for",
]

