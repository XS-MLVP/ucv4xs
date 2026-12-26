"""Functional coverage model for LoadUnitS1.

This module is the single source of truth for the DUT's declarative functional
coverage groups.  It is intentionally limited to observable LoadUnitS1 public
ports (and derived transaction predicates built only from those ports and
input history).  It never reads DUT internal registers or MemTrigger internals.

Traceability contract
---------------------
* Design contract: ut_project/docs/spec/design/LoadUnitS1.md
  - 15 behavior_groups: G-KILL, G-TLB, G-EXC, G-TRIG, G-BP, G-KILLPATH,
    G-SPECIAL, G-TLBREQKILL, G-TAIL, G-REPLAY, G-NUKE, G-META, G-PREF,
    G-REG, G-LEGAL.
  - 22 requirements: S1-KILL ... S1-LEGAL.
  - 22 checkpoints: C-KILL ... C-LEGAL.
* Verification contract: ut_project/docs/spec/verification/LoadUnitS1.md
  - 19 active scenarios, plus deferred/gap and out-of-domain dispositions.

Coverage semantics
------------------
A bin hit is only evidence that the observed public-port category occurred.
It is never a substitute for the independent oracle comparison, a reached
requirement, or a hardware PASS.  Open/gap behavior groups (G-BP, G-SPECIAL,
G-TLBREQKILL, G-NUKE, G-LEGAL) are still modeled for observation traceability
but their descriptions explicitly say basis=open and they carry no correctness
credit until the design owner confirms the authoritative contract.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

# ---------------------------------------------------------------------------
# Traceability metadata (also used by the executable consistency self-check)
# ---------------------------------------------------------------------------

BEHAVIOR_GROUPS: tuple[str, ...] = (
    "G-KILL",
    "G-TLB",
    "G-EXC",
    "G-TRIG",
    "G-BP",
    "G-KILLPATH",
    "G-SPECIAL",
    "G-TLBREQKILL",
    "G-TAIL",
    "G-REPLAY",
    "G-NUKE",
    "G-META",
    "G-PREF",
    "G-REG",
    "G-LEGAL",
)

REQUIREMENTS: tuple[str, ...] = (
    "S1-KILL",
    "S1-REDIR-PIPE",
    "S1-PADDR",
    "S1-TLB",
    "S1-EXC",
    "S1-TRIG",
    "S1-BP",
    "S1-KILLPATH",
    "S1-SPECIAL",
    "S1-TLBREQKILL",
    "S1-TAIL",
    "S1-TAIL-PASS",
    "S1-REPLAY",
    "S1-NUKE-CAUSE",
    "S1-NUKE-FAST",
    "S1-META",
    "S1-PREF",
    "S1-PIPEOUT-PASS",
    "S1-REG",
    "S1-PERF",
    "S1-RESET",
    "S1-LEGAL",
)

CHECKPOINTS: tuple[str, ...] = (
    "C-KILL",
    "C-REDIR-PIPE",
    "C-PADDR",
    "C-TLB",
    "C-EXC",
    "C-TRIG",
    "C-BP",
    "C-KILLPATH",
    "C-SPECIAL",
    "C-TLBREQKILL",
    "C-TAIL",
    "C-TAIL-PASS",
    "C-REPLAY",
    "C-NUKE-CAUSE",
    "C-NUKE-FAST",
    "C-META",
    "C-PREF",
    "C-PIPEOUT-PASS",
    "C-REG",
    "C-PERF",
    "C-RESET",
    "C-LEGAL",
)

# Scenario -> (requirement, status).  Mirrors the verification spec behavior_matrix.
SCENARIO_STATUS: dict[str, tuple[str, str]] = {
    "SC-KILL-REDIR": ("S1-KILL", "active"),
    "SC-KILL-BOUNDARY": ("S1-KILL", "active"),
    "SC-REDIR-PIPE": ("S1-REDIR-PIPE", "active"),
    "SC-PADDR-SELECT": ("S1-PADDR", "active"),
    "SC-TLB-MERGE": ("S1-TLB", "active"),
    "SC-TLB-TRACE-RTL": ("S1-TLB", "deferred"),
    "SC-EXC-FLAGS": ("S1-EXC", "active"),
    "SC-TRIG-SCALAR": ("S1-TRIG", "active"),
    "SC-TRIG-VECTOR": ("S1-TRIG", "active"),
    "SC-TRIG-CHAIN": ("S1-TRIG", "active"),
    "SC-TRIG-UNKNOWN": ("S1-TRIG", "deferred"),
    "SC-TRIG-VEC-PORT": ("S1-TRIG", "deferred"),
    "SC-BP-ACTION": ("S1-BP", "deferred"),
    "SC-KILLPATH-COMB": ("S1-KILLPATH", "active"),
    "SC-KILLPATH-FWDKILL": ("S1-KILLPATH", "deferred"),
    "SC-SPECIAL-REPLAY": ("S1-SPECIAL", "deferred"),
    "SC-TLBREQKILL-EXT": ("S1-TLBREQKILL", "deferred"),
    "SC-TAIL-ADDR-MASK": ("S1-TAIL", "active"),
    "SC-TAIL-META-GAP": ("S1-TAIL", "deferred"),
    "SC-TAIL-PASS": ("S1-TAIL-PASS", "active"),
    "SC-REPLAY": ("S1-REPLAY", "active"),
    "SC-REPLAY-BP": ("S1-REPLAY", "deferred"),
    "SC-NUKE-CAUSE-MATCH": ("S1-NUKE-CAUSE", "deferred"),
    "SC-NUKE-FAST-MATCH": ("S1-NUKE-FAST", "deferred"),
    "SC-META": ("S1-META", "active"),
    "SC-PREF": ("S1-PREF", "active"),
    "SC-PIPEOUT-PASS": ("S1-PIPEOUT-PASS", "active"),
    "SC-REG": ("S1-REG", "active"),
    "SC-PERF": ("S1-PERF", "active"),
    "SC-PERF-WIDTH": ("S1-PERF", "deferred"),
    "SC-RESET": ("S1-RESET", "active"),
    "SC-LEGAL-DOMAIN": ("S1-LEGAL", "deferred"),
    "SC-LEGAL-READY": ("S1-LEGAL", "out-of-domain"),
}

# Group -> metadata required for traceability and review.
GROUP_METADATA: dict[str, dict[str, Any]] = {
    "G-KILL": {
        "requirements": ("S1-KILL", "S1-REDIR-PIPE"),
        "checkpoints": ("C-KILL", "C-REDIR-PIPE"),
        "scenarios": ("SC-KILL-REDIR", "SC-KILL-BOUNDARY", "SC-REDIR-PIPE"),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_entrance",
            "io_pipeIn_bits_uop_robIdx_flag",
            "io_pipeIn_bits_uop_robIdx_value",
            "io_pipeIn_bits_uop_robIdx_isFormer",
            "io_redirect_valid",
            "io_redirect_bits_level",
            "io_redirect_bits_robIdx_flag",
            "io_redirect_bits_robIdx_value",
            "io_redirect_bits_robIdx_isFormer",
            "io_tlbReqKill",
            "io_dcacheKill",
            "io_sqForwardKill",
            "io_sbufferForwardKill",
            "io_uncacheForwardKill",
            "io_dataPathMeta_valid",
            "io_pipeOut_valid",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "Three-level redirect kill and redirect pipeline; external io.kill has no port (OBS-KILL-IN).",
    },
    "G-TLB": {
        "requirements": ("S1-PADDR", "S1-TLB"),
        "checkpoints": ("C-PADDR", "C-TLB"),
        "scenarios": ("SC-PADDR-SELECT", "SC-TLB-MERGE"),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_noQuery",
            "io_pipeIn_bits_paddr",
            "io_uncacheBypassResp_valid",
            "io_uncacheBypassResp_bits_paddr",
            "io_tlbResp_valid",
            "io_tlbResp_bits_miss",
            "io_tlbResp_bits_paddr_0",
            "io_tlbResp_bits_paddr_1",
            "io_tlbResp_bits_fullva",
            "io_tlbResp_bits_gpaddr_0",
            "io_tlbResp_bits_pbmt_0",
            "io_tlbResp_bits_excp_0_vaNeedExt",
            "io_tlbResp_bits_excp_0_isHyper",
            "io_tlbResp_bits_isForVSnonLeafPTE",
            "io_tlbPAddr",
            "io_dcachePAddr",
            "io_storeForwardReq_paddr",
            "io_mshrForwardReq_paddr",
            "io_tldForwardReq_paddr",
            "io_pipeOut_bits_paddr",
            "io_pipeOut_bits_fullva",
            "io_pipeOut_bits_tlbAccessResult",
            "io_pipeOut_bits_pbmt",
            "io_pipeOut_bits_gpaddr",
            "io_pipeOut_bits_tlbException_vaNeedExt",
            "io_pipeOut_bits_tlbException_isHyper",
            "io_pipeOut_bits_isForVSnonLeafPTE",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "paddr selection and TLB response merge; traceRTL branch has no port (OBS-TRACERTL, OBS-PBMT).",
    },
    "G-EXC": {
        "requirements": ("S1-EXC",),
        "checkpoints": ("C-EXC",),
        "scenarios": ("SC-EXC-FLAGS",),
        "observed_ports": (
            "io_tlbResp_valid",
            "io_tlbResp_bits_miss",
            "io_pipeIn_bits_noQuery",
            "io_tlbResp_bits_excp_0_pf_ld",
            "io_tlbResp_bits_excp_0_af_ld",
            "io_tlbResp_bits_excp_0_gpf_ld",
            "io_pipeIn_bits_uop_exceptionVec_23",
            "io_pipeIn_bits_uop_exceptionVec_19",
            "io_pipeIn_bits_uop_exceptionVec_15",
            "io_pipeIn_bits_uop_exceptionVec_7",
            "io_pipeIn_bits_uop_exceptionVec_6",
            "io_pipeOut_bits_uop_exceptionVec_23",
            "io_pipeOut_bits_uop_exceptionVec_21",
            "io_pipeOut_bits_uop_exceptionVec_19",
            "io_pipeOut_bits_uop_exceptionVec_15",
            "io_pipeOut_bits_uop_exceptionVec_13",
            "io_pipeOut_bits_uop_exceptionVec_7",
            "io_pipeOut_bits_uop_exceptionVec_6",
            "io_pipeOut_bits_uop_exceptionVec_5",
            "io_pipeOut_bits_uop_exceptionVec_3",
            "io_unalignTail_bits_uop_exceptionVec_23",
            "io_unalignTail_bits_uop_exceptionVec_19",
            "io_unalignTail_bits_uop_exceptionVec_15",
            "io_unalignTail_bits_uop_exceptionVec_7",
            "io_unalignTail_bits_uop_exceptionVec_6",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "pf/af/gpf generation and exported exceptionVec pass-through; other bits unexported (OBS-EXCVEC).",
    },
    "G-TRIG": {
        "requirements": ("S1-TRIG",),
        "checkpoints": ("C-TRIG",),
        "scenarios": ("SC-TRIG-SCALAR", "SC-TRIG-VECTOR", "SC-TRIG-CHAIN"),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_noQuery",
            "io_pipeIn_bits_accessType_instrType",
            "io_pipeIn_bits_uop_fuOpType",
            "io_pipeIn_bits_mask",
            "io_tlbResp_bits_fullva",
            "io_csrTrigger_tdataVec_0_matchType",
            "io_csrTrigger_tdataVec_0_select",
            "io_csrTrigger_tdataVec_0_timing",
            "io_csrTrigger_tdataVec_0_action",
            "io_csrTrigger_tdataVec_0_chain",
            "io_csrTrigger_tdataVec_0_load",
            "io_csrTrigger_tdataVec_0_tdata2",
            "io_csrTrigger_tEnableVec_0",
            "io_csrTrigger_debugMode",
            "io_csrTrigger_triggerCanRaiseBpExp",
            "io_pipeOut_bits_uop_trigger",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "Real MemTrigger integration; matchType=1 and illegal chain remain deferred (SC-TRIG-UNKNOWN); OBS-VEC gap.",
    },
    "G-BP": {
        "requirements": ("S1-BP",),
        "checkpoints": ("C-BP",),
        "scenarios": ("SC-BP-ACTION",),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_csrTrigger_tdataVec_0_action",
            "io_csrTrigger_triggerCanRaiseBpExp",
            "io_pipeOut_bits_uop_trigger",
            "io_pipeOut_bits_uop_exceptionVec_3",
            "io_pipeOut_bits_shouldFastReplay",
        ),
        "basis": "open",
        "status": "deferred",
        "note": "Observation-only: bp action set conflicts between document and RTL; bin hits are not correctness credit.",
    },
    "G-KILLPATH": {
        "requirements": ("S1-KILLPATH",),
        "checkpoints": ("C-KILLPATH",),
        "scenarios": ("SC-KILLPATH-COMB",),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_tlbResp_valid",
            "io_tlbResp_bits_miss",
            "io_tlbResp_bits_excp_0_pf_ld",
            "io_tlbResp_bits_excp_0_af_ld",
            "io_tlbResp_bits_excp_0_gpf_ld",
            "io_tlbReqKill",
            "io_dcacheKill",
            "io_sqForwardKill",
            "io_sbufferForwardKill",
            "io_uncacheForwardKill",
            "io_dataPathMeta_valid",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "Downstream kill set differences; mshr/tld forward kill have no ports (OBS-FWDKILL); specialModeReplay is deferred.",
    },
    "G-SPECIAL": {
        "requirements": ("S1-SPECIAL",),
        "checkpoints": ("C-SPECIAL",),
        "scenarios": ("SC-SPECIAL-REPLAY",),
        "observed_ports": (
            "io_specialMode",
            "io_lqHeadPtr_flag",
            "io_lqHeadPtr_value",
            "io_pipeIn_bits_uop_lqIdx_flag",
            "io_pipeIn_bits_uop_lqIdx_value",
            "io_pipeOut_bits_specialModeReplay",
            "io_tlbReqKill",
            "io_dcacheKill",
            "io_sqForwardKill",
            "io_sbufferForwardKill",
        ),
        "basis": "open",
        "status": "deferred",
        "note": "Observation-only: document robIdx/robHeadPtr conflicts with source/RTL lqIdx/lqHeadPtr; no correctness credit.",
    },
    "G-TLBREQKILL": {
        "requirements": ("S1-TLBREQKILL",),
        "checkpoints": ("C-TLBREQKILL",),
        "scenarios": ("SC-TLBREQKILL-EXT",),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_accessType_instrType",
            "io_pipeIn_bits_accessType_pftType",
            "io_tlbResp_valid",
            "io_tlbResp_bits_fastMiss",
            "io_specialMode",
            "io_tlbReqKill",
        ),
        "basis": "open",
        "status": "deferred",
        "note": "Observation-only: software-prefetch/fastMiss extension authority is unconfirmed; no correctness credit.",
    },
    "G-TAIL": {
        "requirements": ("S1-TAIL", "S1-TAIL-PASS"),
        "checkpoints": ("C-TAIL", "C-TAIL-PASS"),
        "scenarios": ("SC-TAIL-ADDR-MASK", "SC-TAIL-PASS"),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_unalignHead",
            "io_pipeIn_bits_vaddr",
            "io_pipeIn_bits_fullva",
            "io_pipeIn_bits_uop_fuOpType",
            "io_pipeIn_bits_accessType_instrType",
            "io_pipeIn_bits_accessType_pftType",
            "io_pipeIn_bits_accessType_pftCoh",
            "io_pipeIn_bits_paddr",
            "io_pipeIn_bits_mshrId",
            "io_pipeIn_bits_replayQueueIdx",
            "io_pipeIn_bits_uncacheReplay",
            "io_pipeIn_bits_ncReplay",
            "io_unalignTail_valid",
            "io_unalignTail_bits_vaddr",
            "io_unalignTail_bits_fullva",
            "io_unalignTail_bits_mask",
            "io_unalignTail_bits_paddr",
            "io_unalignTail_bits_mshrId",
            "io_unalignTail_bits_replayQueueIdx",
            "io_unalignTail_bits_uncacheReplay",
            "io_unalignTail_bits_ncReplay",
            "io_unalignTail_bits_accessType_instrType",
            "io_unalignTail_bits_accessType_pftType",
            "io_unalignTail_bits_accessType_pftCoh",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "Next-line address/mask and exported pass-through; tail entrance/size/noQuery fields absent (OBS-TAIL-META).",
    },
    "G-REPLAY": {
        "requirements": ("S1-REPLAY",),
        "checkpoints": ("C-REPLAY",),
        "scenarios": ("SC-REPLAY",),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_unalignHead",
            "io_pipeIn_bits_noQuery",
            "io_unalignTail_ready",
            "io_tlbResp_valid",
            "io_tlbResp_bits_miss",
            "io_tlbResp_bits_excp_0_pf_ld",
            "io_tlbResp_bits_excp_0_af_ld",
            "io_tlbResp_bits_excp_0_gpf_ld",
            "io_pipeOut_bits_shouldFastReplay",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "shouldFastReplay with bp fixed to 0 in active scenario; bp term is deferred (SC-REPLAY-BP).",
    },
    "G-NUKE": {
        "requirements": ("S1-NUKE-CAUSE", "S1-NUKE-FAST"),
        "checkpoints": ("C-NUKE-CAUSE", "C-NUKE-FAST"),
        "scenarios": ("SC-NUKE-CAUSE-MATCH", "SC-NUKE-FAST-MATCH"),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_noQuery",
            "io_pipeIn_bits_paddr",
            "io_pipeIn_bits_mask",
            "io_pipeIn_bits_uop_robIdx_flag",
            "io_pipeIn_bits_uop_robIdx_value",
            "io_pipeIn_bits_uop_robIdx_isFormer",
            "io_pipeIn_bits_uop_storeSetHit",
            "io_pipeIn_bits_uop_waitSqIdx_first_flag",
            "io_pipeIn_bits_uop_waitSqIdx_second_flag",
            "io_pipeIn_bits_uop_waitSqIdx_value",
            "io_staNukeQueryReq_0_valid",
            "io_staNukeQueryReq_0_bits_matchType",
            "io_staNukeQueryReq_0_bits_paddr",
            "io_staNukeQueryReq_0_bits_mask",
            "io_staNukeQueryReq_1_valid",
            "io_staS2HeadNukeQueryReq_0_valid",
            "io_staS2HeadNukeQueryReq_0_bits_paddr",
            "io_staS2HeadNukeQueryReq_0_bits_mask",
            "io_staS2HeadNukeQueryReq_1_valid",
            "io_pipeOut_bits_cause_11",
            "io_pipeOut_bits_fastReplayNukeFirst",
        ),
        "basis": "open",
        "status": "deferred",
        "note": "Observation-only: query slot range and S2Head matchType conflict; no correctness credit.",
    },
    "G-META": {
        "requirements": ("S1-META",),
        "checkpoints": ("C-META",),
        "scenarios": ("SC-META",),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_noQuery",
            "io_pipeIn_bits_paddr",
            "io_pipeIn_bits_uncacheReplay",
            "io_pipeIn_bits_ncReplay",
            "io_pipeIn_bits_uop_fuOpType",
            "io_pipeIn_bits_uop_fpWen",
            "io_pipeIn_bits_unalignHead",
            "io_uncacheBypassResp_valid",
            "io_uncacheBypassResp_bits_paddr",
            "io_tlbResp_bits_paddr_0",
            "io_tlbResp_bits_paddr_1",
            "io_dataPathMeta_valid",
            "io_dataPathMeta_bits_bankOffset",
            "io_dataPathMeta_bits_fuOpType",
            "io_dataPathMeta_bits_fpWen",
            "io_dataPathMeta_bits_isNCReplay",
            "io_dataPathMeta_bits_isMMIOReplay",
            "io_dataPathMeta_bits_isUnalignHead",
            "io_storeForwardReq_paddr",
            "io_mshrForwardReq_paddr",
            "io_tldForwardReq_paddr",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "dataPathMeta fields and forward paddr; traceRTL and missing forward kill remain gaps.",
    },
    "G-PREF": {
        "requirements": ("S1-PREF",),
        "checkpoints": ("C-PREF",),
        "scenarios": ("SC-PREF",),
        "observed_ports": (
            "io_pipeIn_valid",
            "io_pipeIn_bits_entrance",
            "io_pipeIn_bits_accessType_instrType",
            "io_pipeIn_bits_accessType_pftType",
            "io_pipeIn_bits_vaddr",
            "io_prefetchTrainHint",
            "io_swInstrPrefetch_valid",
            "io_swInstrPrefetch_bits_vaddr",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "Prefetch hint and software prefetch; entrance/accessType producer reachability remains open.",
    },
    "G-REG": {
        "requirements": ("S1-REG", "S1-PIPEOUT-PASS", "S1-PERF", "S1-RESET"),
        "checkpoints": ("C-REG", "C-PIPEOUT-PASS", "C-PERF", "C-RESET"),
        "scenarios": ("SC-REG", "SC-PIPEOUT-PASS", "SC-PERF", "SC-RESET"),
        "observed_ports": (
            "reset",
            "io_pipeIn_valid",
            "io_pipeOut_valid",
            "io_pipeIn_bits_entrance",
            "io_pipeOut_bits_entrance",
            "io_pipeIn_bits_accessType_instrType",
            "io_pipeOut_bits_accessType_instrType",
            "io_pipeIn_bits_vaddr",
            "io_pipeOut_bits_vaddr",
            "io_pipeIn_bits_size",
            "io_pipeOut_bits_size",
            "io_pipeIn_bits_mask",
            "io_pipeOut_bits_mask",
            "io_pipeIn_bits_replayQueueIdx",
            "io_pipeOut_bits_replayQueueIdx",
            "io_tlbResp_valid",
            "io_tlbResp_bits_miss",
            "io_perf_0_value",
            "io_perf_1_value",
        ),
        "basis": "inferred",
        "status": "active",
        "note": "Register timing, pipeOut pass-through, perf two-cycle pulse and async reset; perf width semantics gap (OBS-PERF).",
    },
    "G-LEGAL": {
        "requirements": ("S1-LEGAL",),
        "checkpoints": ("C-LEGAL",),
        "scenarios": ("SC-LEGAL-DOMAIN", "SC-LEGAL-READY"),
        "observed_ports": (
            "reset",
            "io_pipeIn_valid",
            "io_pipeIn_bits_noQuery",
            "io_tlbResp_valid",
            "io_pipeIn_bits_uncacheReplay",
            "io_uncacheBypassResp_valid",
        ),
        "basis": "open",
        "status": "deferred",
        "note": "Observation-only legal-domain bins; illegal/unknown probes are not formal bins or correctness evidence.",
    },
}

# ---------------------------------------------------------------------------
# Declarative coverage groups
# ---------------------------------------------------------------------------

G_KILL = CoverGroupDef(
    "G-KILL",
    (
        CoverPointDef(
            "pipe_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILL C-REDIR-PIPE: io_pipeIn_valid",
        ),
        CoverPointDef(
            "redirect_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILL C-REDIR-PIPE: io_redirect_valid",
        ),
        CoverPointDef(
            "redirect_level",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILL: io_redirect_bits_level",
        ),
        CoverPointDef(
            "isformer_pair",
            {
                "00": Bin.values(0),
                "01": Bin.values(1),
                "10": Bin.values(2),
                "11": Bin.values(3),
            },
            description="C-KILL: derived {pipeIn.isFormer, redirect.isFormer} pair",
        ),
        CoverPointDef(
            "rob_same",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILL: derived same(robIdx flag/value) against redirect",
        ),
        CoverPointDef(
            "entrance0",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILL: io_pipeIn_bits_entrance[0]",
        ),
        CoverPointDef(
            "kill_out",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILL: observed io_uncacheForwardKill (equals kill under public ports)",
        ),
        CoverPointDef(
            "pipeout_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILL C-REG: observed io_pipeOut_valid",
        ),
        CoverPointDef(
            "reset",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REDIR-PIPE C-RESET: reset",
        ),
    ),
    description="G-KILL requirements S1-KILL,S1-REDIR-PIPE checkpoints C-KILL,C-REDIR-PIPE scenarios SC-KILL-REDIR,SC-KILL-BOUNDARY,SC-REDIR-PIPE",
)

G_TLB = CoverGroupDef(
    "G-TLB",
    (
        CoverPointDef(
            "no_query",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PADDR C-TLB: io_pipeIn_bits_noQuery",
        ),
        CoverPointDef(
            "bypass_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PADDR: io_uncacheBypassResp_valid",
        ),
        CoverPointDef(
            "tlb_resp_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PADDR C-TLB: io_tlbResp_valid",
        ),
        CoverPointDef(
            "tlb_miss",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLB: io_tlbResp_bits_miss",
        ),
        CoverPointDef(
            "paddr_select",
            {
                "bypass": Bin.values(0),
                "pipe_in": Bin.values(1),
                "tlb_paddr0": Bin.values(2),
            },
            description="C-PADDR: derived public-input paddr selector (bypass/pipeIn/tlbResp.paddr_0)",
        ),
        CoverPointDef(
            "tlb_access_result",
            {"noquery_1": Bin.values(1), "hit_2": Bin.values(2), "miss_4": Bin.values(4)},
            description="C-TLB: observed io_pipeOut_bits_tlbAccessResult",
        ),
        CoverPointDef(
            "pbmt",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            description="C-TLB: observed io_pipeOut_bits_pbmt",
        ),
        CoverPointDef(
            "va_need_ext",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLB: io_tlbResp_bits_excp_0_vaNeedExt -> pipeOut",
        ),
        CoverPointDef(
            "is_hyper",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLB: io_tlbResp_bits_excp_0_isHyper -> pipeOut",
        ),
        CoverPointDef(
            "is_for_vs_nonleaf",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLB: io_tlbResp_bits_isForVSnonLeafPTE -> pipeOut",
        ),
        CoverPointDef(
            "pipe_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PADDR C-TLB: io_pipeIn_valid",
        ),
    ),
    description="G-TLB requirements S1-PADDR,S1-TLB checkpoints C-PADDR,C-TLB scenarios SC-PADDR-SELECT,SC-TLB-MERGE",
)

G_EXC = CoverGroupDef(
    "G-EXC",
    (
        CoverPointDef(
            "tlb_hit",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: derived tlbResp.valid & ~miss & ~noQuery",
        ),
        CoverPointDef(
            "pf_ld",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: io_tlbResp_bits_excp_0_pf_ld",
        ),
        CoverPointDef(
            "af_ld",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: io_tlbResp_bits_excp_0_af_ld",
        ),
        CoverPointDef(
            "gpf_ld",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: io_tlbResp_bits_excp_0_gpf_ld",
        ),
        CoverPointDef(
            "out_pf_13",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: observed io_pipeOut_bits_uop_exceptionVec_13",
        ),
        CoverPointDef(
            "out_af_5",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: observed io_pipeOut_bits_uop_exceptionVec_5",
        ),
        CoverPointDef(
            "out_gpf_21",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: observed io_pipeOut_bits_uop_exceptionVec_21",
        ),
        CoverPointDef(
            "pass_vec23",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: io_pipeIn_bits_uop_exceptionVec_23 -> pipeOut/tail",
        ),
        CoverPointDef(
            "pass_vec19",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: io_pipeIn_bits_uop_exceptionVec_19 -> pipeOut/tail",
        ),
        CoverPointDef(
            "pass_vec15",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: io_pipeIn_bits_uop_exceptionVec_15 -> pipeOut/tail",
        ),
        CoverPointDef(
            "pass_vec7",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: io_pipeIn_bits_uop_exceptionVec_7 -> pipeOut/tail",
        ),
        CoverPointDef(
            "pass_vec6",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-EXC: io_pipeIn_bits_uop_exceptionVec_6 -> pipeOut/tail",
        ),
    ),
    description="G-EXC requirements S1-EXC checkpoints C-EXC scenarios SC-EXC-FLAGS",
)

G_TRIG = CoverGroupDef(
    "G-TRIG",
    (
        CoverPointDef(
            "no_query",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TRIG: io_pipeIn_bits_noQuery",
        ),
        CoverPointDef(
            "debug_mode",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TRIG: io_csrTrigger_debugMode",
        ),
        CoverPointDef(
            "raise_bp_exp",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TRIG: io_csrTrigger_triggerCanRaiseBpExp",
        ),
        CoverPointDef(
            "trigger_action",
            {
                "no_match_F": Bin.values(15),
                "action1_1": Bin.values(1),
                "action0_raised_A": Bin.values(10),
            },
            description="C-TRIG: observed io_pipeOut_bits_uop_trigger (legal generated actions F/1/A)",
        ),
        CoverPointDef(
            "match_type",
            {
                "eq_0": Bin.values(0),
                "ge_2": Bin.values(2),
                "lt_3": Bin.values(3),
            },
            description="C-TRIG: io_csrTrigger_tdataVec_0_matchType (matchType=1 deferred)",
        ),
        CoverPointDef(
            "vector_unit_stride",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TRIG: derived instrType[1] & (fuOpType[6:5]==0)",
        ),
        CoverPointDef(
            "is_prf",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TRIG: io_pipeIn_bits_accessType_instrType[2]",
        ),
        CoverPointDef(
            "slot0_action",
            {"action0": Bin.values(0), "action1": Bin.values(1)},
            description="C-TRIG: io_csrTrigger_tdataVec_0_action low bit",
        ),
        CoverPointDef(
            "slot0_chain",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TRIG: io_csrTrigger_tdataVec_0_chain",
        ),
        CoverPointDef(
            "slot0_select",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TRIG: io_csrTrigger_tdataVec_0_select",
        ),
        CoverPointDef(
            "slot0_load",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TRIG: io_csrTrigger_tdataVec_0_load",
        ),
    ),
    description="G-TRIG requirements S1-TRIG checkpoints C-TRIG scenarios SC-TRIG-SCALAR,SC-TRIG-VECTOR,SC-TRIG-CHAIN",
)

G_BP = CoverGroupDef(
    "G-BP",
    (
        CoverPointDef(
            "trigger_action",
            {
                "no_match_F": Bin.values(15),
                "action1_1": Bin.values(1),
                "action0_raised_A": Bin.values(10),
            },
            description="C-BP observation-only (basis=open): observed io_pipeOut_bits_uop_trigger",
        ),
        CoverPointDef(
            "bp_bit",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-BP observation-only (basis=open): observed io_pipeOut_bits_uop_exceptionVec_3",
        ),
        CoverPointDef(
            "raise_bp_exp",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-BP observation-only (basis=open): io_csrTrigger_triggerCanRaiseBpExp",
        ),
    ),
    description="G-BP requirements S1-BP checkpoints C-BP scenarios SC-BP-ACTION (observation-only, basis=open, no correctness credit)",
)

G_KILLPATH = CoverGroupDef(
    "G-KILLPATH",
    (
        CoverPointDef(
            "pipe_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: io_pipeIn_valid",
        ),
        CoverPointDef(
            "tlb_miss",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: derived io_tlbResp_valid & io_tlbResp_bits_miss",
        ),
        CoverPointDef(
            "tlb_exception",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: derived tlbHit & (pf|af|gpf)",
        ),
        CoverPointDef(
            "dcache_kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: observed io_dcacheKill",
        ),
        CoverPointDef(
            "tlb_req_kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: observed io_tlbReqKill",
        ),
        CoverPointDef(
            "sq_forward_kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: observed io_sqForwardKill",
        ),
        CoverPointDef(
            "sbuffer_forward_kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: observed io_sbufferForwardKill",
        ),
        CoverPointDef(
            "uncache_forward_kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: observed io_uncacheForwardKill",
        ),
        CoverPointDef(
            "data_path_meta_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-KILLPATH: observed io_dataPathMeta_valid",
        ),
    ),
    description="G-KILLPATH requirements S1-KILLPATH checkpoints C-KILLPATH scenarios SC-KILLPATH-COMB",
)

G_SPECIAL = CoverGroupDef(
    "G-SPECIAL",
    (
        CoverPointDef(
            "special_mode",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-SPECIAL observation-only (basis=open): io_specialMode",
        ),
        CoverPointDef(
            "lq_eq_head",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-SPECIAL observation-only (basis=open): derived lqIdx == lqHeadPtr",
        ),
        CoverPointDef(
            "special_mode_replay",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-SPECIAL observation-only (basis=open): observed io_pipeOut_bits_specialModeReplay",
        ),
        CoverPointDef(
            "dcache_kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-SPECIAL observation-only (basis=open): observed io_dcacheKill",
        ),
        CoverPointDef(
            "tlb_req_kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-SPECIAL observation-only (basis=open): observed io_tlbReqKill",
        ),
    ),
    description="G-SPECIAL requirements S1-SPECIAL checkpoints C-SPECIAL scenarios SC-SPECIAL-REPLAY (observation-only, basis=open, no correctness credit)",
)

G_TLBREQKILL = CoverGroupDef(
    "G-TLBREQKILL",
    (
        CoverPointDef(
            "instr_type2",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLBREQKILL observation-only (basis=open): io_pipeIn_bits_accessType_instrType[2]",
        ),
        CoverPointDef(
            "pft_type1",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLBREQKILL observation-only (basis=open): io_pipeIn_bits_accessType_pftType[1]",
        ),
        CoverPointDef(
            "pipe_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLBREQKILL observation-only (basis=open): io_pipeIn_valid",
        ),
        CoverPointDef(
            "tlb_resp_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLBREQKILL observation-only (basis=open): io_tlbResp_valid",
        ),
        CoverPointDef(
            "tlb_fast_miss",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLBREQKILL observation-only (basis=open): io_tlbResp_bits_fastMiss",
        ),
        CoverPointDef(
            "special_mode",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLBREQKILL observation-only (basis=open): io_specialMode",
        ),
        CoverPointDef(
            "tlb_req_kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TLBREQKILL observation-only (basis=open): observed io_tlbReqKill",
        ),
    ),
    description="G-TLBREQKILL requirements S1-TLBREQKILL checkpoints C-TLBREQKILL scenarios SC-TLBREQKILL-EXT (observation-only, basis=open, no correctness credit)",
)

G_TAIL = CoverGroupDef(
    "G-TAIL",
    (
        CoverPointDef(
            "tail_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TAIL: observed io_unalignTail_valid",
        ),
        CoverPointDef(
            "pipe_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TAIL: io_pipeIn_valid",
        ),
        CoverPointDef(
            "unalign_head",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TAIL C-TAIL-PASS: io_pipeIn_bits_unalignHead",
        ),
        CoverPointDef(
            "fuop_b3",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TAIL: io_pipeIn_bits_uop_fuOpType[3]",
        ),
        CoverPointDef(
            "size_code",
            {
                "s0": Bin.values(0),
                "s1": Bin.values(1),
                "s2": Bin.values(2),
                "s3": Bin.values(3),
                "s4": Bin.values(4),
                "s5": Bin.values(5),
                "s6": Bin.values(6),
                "s7": Bin.values(7),
            },
            description="C-TAIL: io_pipeIn_bits_uop_fuOpType[3:1] size code",
        ),
        CoverPointDef(
            "vaddr_low4",
            {
                "v0": Bin.values(0),
                "v1": Bin.values(1),
                "v12": Bin.values(12),
                "v15": Bin.values(15),
            },
            description="C-TAIL: io_pipeIn_bits_vaddr[3:0] boundary values",
        ),
        CoverPointDef(
            "tail_mask_bit15",
            {"zero": Bin.values(0)},
            description="C-TAIL: observed io_unalignTail_bits_mask[15] (contract: always 0)",
        ),
        CoverPointDef(
            "tail_mask_low4_nonzero",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-TAIL: observed io_unalignTail_bits_mask[3:0] != 0 (document conflict: low 4 bits may be nonzero)",
        ),
    ),
    description="G-TAIL requirements S1-TAIL,S1-TAIL-PASS checkpoints C-TAIL,C-TAIL-PASS scenarios SC-TAIL-ADDR-MASK,SC-TAIL-PASS",
)

G_REPLAY = CoverGroupDef(
    "G-REPLAY",
    (
        CoverPointDef(
            "tail_inject_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REPLAY: derived io_pipeIn_valid & io_pipeIn_bits_unalignHead",
        ),
        CoverPointDef(
            "tail_ready",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REPLAY: io_unalignTail_ready",
        ),
        CoverPointDef(
            "tlb_miss",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REPLAY: derived io_tlbResp_valid & io_tlbResp_bits_miss",
        ),
        CoverPointDef(
            "tlb_exception",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REPLAY: derived tlbHit & (pf|af|gpf)",
        ),
        CoverPointDef(
            "pipe_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REPLAY: io_pipeIn_valid",
        ),
        CoverPointDef(
            "no_query",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REPLAY: io_pipeIn_bits_noQuery",
        ),
        CoverPointDef(
            "should_fast_replay",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REPLAY: observed io_pipeOut_bits_shouldFastReplay",
        ),
    ),
    description="G-REPLAY requirements S1-REPLAY checkpoints C-REPLAY scenarios SC-REPLAY",
)

G_NUKE = CoverGroupDef(
    "G-NUKE",
    (
        CoverPointDef(
            "any_nuke_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-NUKE-CAUSE C-NUKE-FAST observation-only (basis=open): any of four nuke query valid inputs",
        ),
        CoverPointDef(
            "sta0_match_type",
            {
                "mt0": Bin.values(0),
                "mt1": Bin.values(1),
                "mt2": Bin.values(2),
                "mt3": Bin.values(3),
            },
            description="C-NUKE-CAUSE observation-only (basis=open): io_staNukeQueryReq_0_bits_matchType",
        ),
        CoverPointDef(
            "tlb_hit",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-NUKE-CAUSE observation-only (basis=open): derived tlbHit",
        ),
        CoverPointDef(
            "no_query",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-NUKE-CAUSE observation-only (basis=open): io_pipeIn_bits_noQuery",
        ),
        CoverPointDef(
            "store_set_hit",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-NUKE-FAST observation-only (basis=open): io_pipeIn_bits_uop_storeSetHit",
        ),
        CoverPointDef(
            "cause_11",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-NUKE-CAUSE observation-only (basis=open): observed io_pipeOut_bits_cause_11",
        ),
        CoverPointDef(
            "fast_replay_nuke_first",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-NUKE-FAST observation-only (basis=open): observed io_pipeOut_bits_fastReplayNukeFirst",
        ),
    ),
    description="G-NUKE requirements S1-NUKE-CAUSE,S1-NUKE-FAST checkpoints C-NUKE-CAUSE,C-NUKE-FAST scenarios SC-NUKE-CAUSE-MATCH,SC-NUKE-FAST-MATCH (observation-only, basis=open, no correctness credit)",
)

G_META = CoverGroupDef(
    "G-META",
    (
        CoverPointDef(
            "data_path_meta_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-META: observed io_dataPathMeta_valid",
        ),
        CoverPointDef(
            "uncache_replay",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-META: io_pipeIn_bits_uncacheReplay",
        ),
        CoverPointDef(
            "nc_replay",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-META: io_pipeIn_bits_ncReplay",
        ),
        CoverPointDef(
            "is_nc_replay",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-META: observed io_dataPathMeta_bits_isNCReplay",
        ),
        CoverPointDef(
            "is_mmio_replay",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-META: observed io_dataPathMeta_bits_isMMIOReplay",
        ),
        CoverPointDef(
            "is_unalign_head",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-META: observed io_dataPathMeta_bits_isUnalignHead",
        ),
        CoverPointDef(
            "no_query",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-META: io_pipeIn_bits_noQuery",
        ),
        CoverPointDef(
            "bank_offset",
            {str(v): Bin.values(v) for v in range(16)},
            description="C-META: observed io_dataPathMeta_bits_bankOffset (paddr[3:0])",
        ),
        CoverPointDef(
            "forward_paddr_select",
            {
                "bypass": Bin.values(0),
                "pipe_in": Bin.values(1),
                "tlb_paddr0": Bin.values(2),
            },
            description="C-META: derived public-input paddr selector for forward paddr",
        ),
    ),
    description="G-META requirements S1-META checkpoints C-META scenarios SC-META",
)

G_PREF = CoverGroupDef(
    "G-PREF",
    (
        CoverPointDef(
            "entrance_65",
            {
                "00": Bin.values(0),
                "01": Bin.values(1),
                "10": Bin.values(2),
                "11": Bin.values(3),
            },
            description="C-PREF: io_pipeIn_bits_entrance[6:5]",
        ),
        CoverPointDef(
            "instr_type2",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PREF: io_pipeIn_bits_accessType_instrType[2]",
        ),
        CoverPointDef(
            "pft_type",
            {
                "00": Bin.values(0),
                "01": Bin.values(1),
                "10": Bin.values(2),
                "11": Bin.values(3),
            },
            description="C-PREF: io_pipeIn_bits_accessType_pftType[1:0]",
        ),
        CoverPointDef(
            "pipe_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PREF: io_pipeIn_valid",
        ),
        CoverPointDef(
            "kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PREF: observed io_dcacheKill",
        ),
        CoverPointDef(
            "prefetch_train_hint",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PREF: observed io_prefetchTrainHint",
        ),
        CoverPointDef(
            "sw_instr_prefetch_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PREF: observed io_swInstrPrefetch_valid",
        ),
    ),
    description="G-PREF requirements S1-PREF checkpoints C-PREF scenarios SC-PREF",
)

G_REG = CoverGroupDef(
    "G-REG",
    (
        CoverPointDef(
            "reset",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-RESET: reset",
        ),
        CoverPointDef(
            "pipe_in_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REG C-PIPEOUT-PASS: io_pipeIn_valid",
        ),
        CoverPointDef(
            "kill",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REG C-PIPEOUT-PASS: observed io_dcacheKill",
        ),
        CoverPointDef(
            "pipe_out_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-REG C-RESET: observed io_pipeOut_valid",
        ),
        CoverPointDef(
            "payload_write_case",
            {
                "idle_hold": Bin.values(0),
                "valid_write": Bin.values(1),
                "kill_write": Bin.values(2),
                "reset_active": Bin.values(3),
            },
            description="C-REG C-PIPEOUT-PASS: derived public-input write/hold case (valid/kill/reset)",
        ),
        CoverPointDef(
            "tlb_resp_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PERF C-REG: io_tlbResp_valid",
        ),
        CoverPointDef(
            "tlb_resp_miss",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PERF: io_tlbResp_bits_miss",
        ),
        CoverPointDef(
            "perf0_bit0",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PERF: observed io_perf_0_value[0]",
        ),
        CoverPointDef(
            "perf1_bit0",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-PERF: observed io_perf_1_value[0]",
        ),
        CoverPointDef(
            "perf_upper_zero",
            {"zero": Bin.values(0)},
            description="C-PERF: observed io_perf_0_value[5:1] == 0 and io_perf_1_value[5:1] == 0",
        ),
    ),
    description="G-REG requirements S1-REG,S1-PIPEOUT-PASS,S1-PERF,S1-RESET checkpoints C-REG,C-PIPEOUT-PASS,C-PERF,C-RESET scenarios SC-REG,SC-PIPEOUT-PASS,SC-PERF,SC-RESET",
)

G_LEGAL = CoverGroupDef(
    "G-LEGAL",
    (
        CoverPointDef(
            "reset",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-LEGAL observation-only (basis=open): reset",
        ),
        CoverPointDef(
            "pipe_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-LEGAL observation-only (basis=open): io_pipeIn_valid",
        ),
        CoverPointDef(
            "no_query",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-LEGAL observation-only (basis=open): io_pipeIn_bits_noQuery",
        ),
        CoverPointDef(
            "tlb_resp_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-LEGAL observation-only (basis=open): io_tlbResp_valid",
        ),
        CoverPointDef(
            "uncache_replay",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-LEGAL observation-only (basis=open): io_pipeIn_bits_uncacheReplay",
        ),
        CoverPointDef(
            "uncache_bypass_valid",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="C-LEGAL observation-only (basis=open): io_uncacheBypassResp_valid",
        ),
        CoverPointDef(
            "legal_tlb_combination",
            {
                "idle": Bin.values(0),
                "valid_noquery": Bin.values(1),
                "valid_tlb_resp": Bin.values(2),
            },
            description="C-LEGAL observation-only (basis=open): legal input combination class (illegal probes excluded from formal bins)",
        ),
    ),
    description="G-LEGAL requirements S1-LEGAL checkpoints C-LEGAL scenarios SC-LEGAL-DOMAIN,SC-LEGAL-READY (observation-only, basis=open, no correctness credit)",
)

GROUP_DEFS: dict[str, CoverGroupDef] = {
    "G-KILL": G_KILL,
    "G-TLB": G_TLB,
    "G-EXC": G_EXC,
    "G-TRIG": G_TRIG,
    "G-BP": G_BP,
    "G-KILLPATH": G_KILLPATH,
    "G-SPECIAL": G_SPECIAL,
    "G-TLBREQKILL": G_TLBREQKILL,
    "G-TAIL": G_TAIL,
    "G-REPLAY": G_REPLAY,
    "G-NUKE": G_NUKE,
    "G-META": G_META,
    "G-PREF": G_PREF,
    "G-REG": G_REG,
    "G-LEGAL": G_LEGAL,
}

# Public names that sampling paths should bind; kept here so later environment
# and test code has one authoritative list and does not reach into DUT internals.
FORMAL_GROUPS: tuple[str, ...] = tuple(GROUP_DEFS)
OPEN_OBSERVATION_GROUPS: tuple[str, ...] = (
    "G-BP",
    "G-SPECIAL",
    "G-TLBREQKILL",
    "G-NUKE",
    "G-LEGAL",
)


def instantiate_groups() -> dict[str, Any]:
    """Instantiate all formal groups using the canonical DUT-qualified names."""
    return {
        name: definition.instantiate(f"LoadUnitS1.{name}")
        for name, definition in GROUP_DEFS.items()
    }


def group_descriptions() -> dict[str, str]:
    """Return the checkpoint/requirement description string for each group."""
    return {
        name: getattr(definition, "description", "")
        for name, definition in GROUP_DEFS.items()
    }


def validate_traceability() -> list[str]:
    """Executable consistency check for requirement/group/checkpoint/scenario IDs.

    This checks bookkeeping only.  It does not prove oracle correctness, sample
    execution, or hardware behavior.
    """
    errors: list[str] = []

    if tuple(GROUP_DEFS) != BEHAVIOR_GROUPS:
        errors.append("GROUP_DEFS does not match BEHAVIOR_GROUPS order/content")
    if len(set(SCENARIO_STATUS)) != len(SCENARIO_STATUS):
        errors.append("duplicate scenario id in SCENARIO_STATUS")

    for requirement in REQUIREMENTS:
        scenarios = [sid for sid, (req, _status) in SCENARIO_STATUS.items() if req == requirement]
        if not scenarios:
            errors.append(f"requirement {requirement} has no scenario disposition")
    for scenario, (requirement, status) in SCENARIO_STATUS.items():
        if requirement not in REQUIREMENTS:
            errors.append(f"scenario {scenario} references unknown requirement {requirement}")
        if status not in {"active", "deferred", "out-of-domain"}:
            errors.append(f"scenario {scenario} has invalid status {status}")

    covered_requirements: set[str] = set()
    covered_checkpoints: set[str] = set()
    for group, metadata in GROUP_METADATA.items():
        if group not in GROUP_DEFS:
            errors.append(f"metadata for unknown group {group}")
            continue
        if not metadata.get("requirements"):
            errors.append(f"group {group} has no requirement mapping")
        if not metadata.get("checkpoints"):
            errors.append(f"group {group} has no checkpoint mapping")
        if not metadata.get("observed_ports"):
            errors.append(f"group {group} has no observed port mapping")
        for req in metadata.get("requirements", ()):
            if req not in REQUIREMENTS:
                errors.append(f"group {group} references unknown requirement {req}")
            covered_requirements.add(req)
        for ckpt in metadata.get("checkpoints", ()):
            if ckpt not in CHECKPOINTS:
                errors.append(f"group {group} references unknown checkpoint {ckpt}")
            covered_checkpoints.add(ckpt)
        for sid in metadata.get("scenarios", ()):
            if sid not in SCENARIO_STATUS:
                errors.append(f"group {group} references unknown scenario {sid}")
        description = getattr(GROUP_DEFS[group], "description", "")
        for ckpt in metadata.get("checkpoints", ()):
            if ckpt not in description:
                errors.append(f"group {group} description lacks checkpoint id {ckpt}")
    for requirement in REQUIREMENTS:
        if requirement not in covered_requirements:
            errors.append(f"requirement {requirement} is not mapped by any coverage group")
    for checkpoint in CHECKPOINTS:
        if checkpoint not in covered_checkpoints:
            errors.append(f"checkpoint {checkpoint} is not mapped by any coverage group")

    return errors


def _extract_yaml_block(path: Path, kind: str) -> dict[str, Any]:
    """Load one kind: design/verification YAML block from a spec markdown file."""
    import yaml  # imported lazily so importing coverage.py stays lightweight

    text = path.read_text(encoding="utf-8")
    marker = f"kind: {kind}"
    blocks: list[str] = []
    cursor = 0
    while True:
        start = text.find(marker, cursor)
        if start < 0:
            break
        fence_start = text.rfind("```yaml", 0, start)
        if fence_start < 0:
            break
        fence_end = text.find("```", start)
        if fence_end < 0:
            break
        blocks.append(text[fence_start + len("```yaml"):fence_end])
        cursor = fence_end + 3
    if len(blocks) != 1:
        raise RuntimeError(f"expected one {kind} YAML block in {path}, found {len(blocks)}")
    return yaml.safe_load(blocks[0])


def validate_spec_contracts(project_root: str | Path | None = None) -> list[str]:
    """Cross-check module metadata against the signed design/verification specs."""
    root = Path(project_root) if project_root is not None else Path(__file__).resolve().parent
    design_path = root / "docs" / "spec" / "design" / "LoadUnitS1.md"
    verification_path = root / "docs" / "spec" / "verification" / "LoadUnitS1.md"
    errors: list[str] = []

    design = _extract_yaml_block(design_path, "design")
    verification = _extract_yaml_block(verification_path, "verification")

    design_groups = [entry["id"] for entry in design.get("behavior_groups", [])]
    if design_groups != list(BEHAVIOR_GROUPS):
        errors.append(f"design behavior_groups mismatch: {design_groups}")
    design_requirements = [entry["id"] for entry in design.get("requirements", [])]
    if design_requirements != list(REQUIREMENTS):
        errors.append(f"design requirements mismatch: {design_requirements}")
    design_checkpoints = [entry["id"] for entry in design.get("checkpoints", [])]
    if design_checkpoints != list(CHECKPOINTS):
        errors.append(f"design checkpoints mismatch: {design_checkpoints}")

    verification_scenarios = {
        entry["id"]: (entry.get("requirement"), entry.get("status"))
        for entry in verification.get("scenarios", [])
    }
    if set(verification_scenarios) != set(SCENARIO_STATUS):
        errors.append(
            "verification scenarios mismatch: "
            f"module-only={sorted(set(SCENARIO_STATUS) - set(verification_scenarios))}, "
            f"spec-only={sorted(set(verification_scenarios) - set(SCENARIO_STATUS))}"
        )
    for sid, (req, status) in verification_scenarios.items():
        if sid in SCENARIO_STATUS and SCENARIO_STATUS[sid] != (req, status):
            errors.append(f"scenario {sid} status/requirement mismatch: spec={(req, status)} module={SCENARIO_STATUS[sid]}")
    matrix = verification.get("behavior_matrix", [])
    matrix_ids = [entry["scenario"] for entry in matrix]
    if len(matrix_ids) != len(set(matrix_ids)):
        errors.append("verification behavior_matrix has duplicate scenario ids")
    for entry in matrix:
        sid = entry.get("scenario")
        if sid not in verification_scenarios:
            errors.append(f"behavior_matrix references missing scenario {sid}")
        if entry.get("status") in {"gap", "na", "out-of-domain"} and not entry.get("reason"):
            errors.append(f"behavior_matrix scenario {sid} lacks reason for status {entry.get('status')}")
    for entry in verification.get("scenarios", []):
        if entry.get("status") in {"deferred", "out-of-domain"} and not entry.get("reason"):
            errors.append(f"scenario {entry.get('id')} lacks reason for status {entry.get('status')}")

    return errors


# ---------------------------------------------------------------------------
# Real sampling entry points
# ---------------------------------------------------------------------------
# Each group uses exactly one sampling style:
#   * direct signal binding to Execution for groups whose coverpoints map 1:1
#     to public DUT pins (G-BP);
#   * monitor transaction snapshot -> sample() for groups that classify public
#     port values or input-history predicates (all other groups).
# Every helper reads only LoadUnitS1 public ports passed in the snapshot dict;
# no internal register or MemTrigger internal signal is read or inferred here.

TRANSACTION_SNAPSHOT_GROUPS: tuple[str, ...] = tuple(
    name for name in FORMAL_GROUPS if name != "G-BP"
)

ACTIVE_SNAPSHOT_GROUPS: dict[str, Any] = {}


def _bit(value: Any, index: int) -> int:
    return (int(value) >> index) & 1


def _emit_sample(group: Any, fields: dict[str, Any]) -> Any:
    """Call the declarative group sample API with either kwargs or a dict."""
    sampler = getattr(group, "sample", None)
    if sampler is None:
        raise AttributeError(f"group {group!r} has no sample() method")
    try:
        return sampler(**fields)
    except TypeError as first_error:
        try:
            return sampler(fields)
        except TypeError:
            try:
                return sampler(fields=fields)
            except TypeError:
                raise first_error


def build_bp_execution(backend: Any, clock: Any, *, trigger_action: Any, bp_bit: Any, raise_bp_exp: Any) -> Any:
    """Bind G-BP direct public pins to Execution (C-BP)."""
    group = G_BP.instantiate("LoadUnitS1.G-BP")
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "trigger_action": trigger_action,
            "bp_bit": bp_bit,
            "raise_bp_exp": raise_bp_exp,
        },
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


def _tlb_hit(snapshot: dict[str, Any]) -> int:
    return int(
        int(snapshot["io_tlbResp_valid"])
        and not int(snapshot["io_tlbResp_bits_miss"])
        and not int(snapshot["io_pipeIn_bits_noQuery"])
    )


def _tlb_exception(snapshot: dict[str, Any]) -> int:
    if not _tlb_hit(snapshot):
        return 0
    return int(
        int(snapshot["io_tlbResp_bits_excp_0_pf_ld"])
        or int(snapshot["io_tlbResp_bits_excp_0_af_ld"])
        or int(snapshot["io_tlbResp_bits_excp_0_gpf_ld"])
    )


def _paddr_select(snapshot: dict[str, Any]) -> int:
    if int(snapshot["io_pipeIn_bits_noQuery"]):
        return 0 if int(snapshot["io_uncacheBypassResp_valid"]) else 1
    return 2


def sample_g_kill(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-KILL / C-KILL and C-REDIR-PIPE from public ports."""
    fields = {
        "pipe_valid": int(snapshot["io_pipeIn_valid"]),
        "redirect_valid": int(snapshot["io_redirect_valid"]),
        "redirect_level": int(snapshot["io_redirect_bits_level"]),
        "isformer_pair": (
            (int(snapshot["io_pipeIn_bits_uop_robIdx_isFormer"]) << 1)
            | int(snapshot["io_redirect_bits_robIdx_isFormer"])
        ),
        "rob_same": int(
            int(snapshot["io_pipeIn_bits_uop_robIdx_flag"])
            == int(snapshot["io_redirect_bits_robIdx_flag"])
            and int(snapshot["io_pipeIn_bits_uop_robIdx_value"])
            == int(snapshot["io_redirect_bits_robIdx_value"])
        ),
        "entrance0": _bit(snapshot["io_pipeIn_bits_entrance"], 0),
        "kill_out": int(snapshot["io_uncacheForwardKill"]),
        "pipeout_valid": int(snapshot["io_pipeOut_valid"]),
        "reset": int(snapshot["reset"]),
    }
    return _emit_sample(group, fields)


def sample_g_tlb(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-TLB / C-PADDR and C-TLB from public ports."""
    fields = {
        "no_query": int(snapshot["io_pipeIn_bits_noQuery"]),
        "bypass_valid": int(snapshot["io_uncacheBypassResp_valid"]),
        "tlb_resp_valid": int(snapshot["io_tlbResp_valid"]),
        "tlb_miss": int(snapshot["io_tlbResp_bits_miss"]),
        "paddr_select": _paddr_select(snapshot),
        "tlb_access_result": int(snapshot["io_pipeOut_bits_tlbAccessResult"]),
        "pbmt": int(snapshot["io_pipeOut_bits_pbmt"]),
        "va_need_ext": int(snapshot["io_pipeOut_bits_tlbException_vaNeedExt"]),
        "is_hyper": int(snapshot["io_pipeOut_bits_tlbException_isHyper"]),
        "is_for_vs_nonleaf": int(snapshot["io_pipeOut_bits_isForVSnonLeafPTE"]),
        "pipe_valid": int(snapshot["io_pipeIn_valid"]),
    }
    return _emit_sample(group, fields)


def sample_g_exc(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-EXC / C-EXC from public ports."""
    fields = {
        "tlb_hit": _tlb_hit(snapshot),
        "pf_ld": int(snapshot["io_tlbResp_bits_excp_0_pf_ld"]),
        "af_ld": int(snapshot["io_tlbResp_bits_excp_0_af_ld"]),
        "gpf_ld": int(snapshot["io_tlbResp_bits_excp_0_gpf_ld"]),
        "out_pf_13": int(snapshot["io_pipeOut_bits_uop_exceptionVec_13"]),
        "out_af_5": int(snapshot["io_pipeOut_bits_uop_exceptionVec_5"]),
        "out_gpf_21": int(snapshot["io_pipeOut_bits_uop_exceptionVec_21"]),
        "pass_vec23": int(snapshot["io_pipeIn_bits_uop_exceptionVec_23"]),
        "pass_vec19": int(snapshot["io_pipeIn_bits_uop_exceptionVec_19"]),
        "pass_vec15": int(snapshot["io_pipeIn_bits_uop_exceptionVec_15"]),
        "pass_vec7": int(snapshot["io_pipeIn_bits_uop_exceptionVec_7"]),
        "pass_vec6": int(snapshot["io_pipeIn_bits_uop_exceptionVec_6"]),
    }
    return _emit_sample(group, fields)


def sample_g_trig(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-TRIG / C-TRIG from public ports."""
    instr_type = int(snapshot["io_pipeIn_bits_accessType_instrType"])
    fu_op_type = int(snapshot["io_pipeIn_bits_uop_fuOpType"])
    fields = {
        "no_query": int(snapshot["io_pipeIn_bits_noQuery"]),
        "debug_mode": int(snapshot["io_csrTrigger_debugMode"]),
        "raise_bp_exp": int(snapshot["io_csrTrigger_triggerCanRaiseBpExp"]),
        "trigger_action": int(snapshot["io_pipeOut_bits_uop_trigger"]),
        "match_type": int(snapshot["io_csrTrigger_tdataVec_0_matchType"]),
        "vector_unit_stride": int(_bit(instr_type, 1) and ((fu_op_type >> 5) & 3) == 0),
        "is_prf": _bit(instr_type, 2),
        "slot0_action": _bit(snapshot["io_csrTrigger_tdataVec_0_action"], 0),
        "slot0_chain": int(snapshot["io_csrTrigger_tdataVec_0_chain"]),
        "slot0_select": int(snapshot["io_csrTrigger_tdataVec_0_select"]),
        "slot0_load": int(snapshot["io_csrTrigger_tdataVec_0_load"]),
    }
    return _emit_sample(group, fields)


def sample_g_bp_snapshot(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-BP / C-BP from a transaction snapshot (observation-only, open)."""
    fields = {
        "trigger_action": int(snapshot["io_pipeOut_bits_uop_trigger"]),
        "bp_bit": int(snapshot["io_pipeOut_bits_uop_exceptionVec_3"]),
        "raise_bp_exp": int(snapshot["io_csrTrigger_triggerCanRaiseBpExp"]),
    }
    return _emit_sample(group, fields)


def sample_g_killpath(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-KILLPATH / C-KILLPATH from public ports."""
    fields = {
        "pipe_valid": int(snapshot["io_pipeIn_valid"]),
        "tlb_miss": int(int(snapshot["io_tlbResp_valid"]) and int(snapshot["io_tlbResp_bits_miss"])),
        "tlb_exception": _tlb_exception(snapshot),
        "dcache_kill": int(snapshot["io_dcacheKill"]),
        "tlb_req_kill": int(snapshot["io_tlbReqKill"]),
        "sq_forward_kill": int(snapshot["io_sqForwardKill"]),
        "sbuffer_forward_kill": int(snapshot["io_sbufferForwardKill"]),
        "uncache_forward_kill": int(snapshot["io_uncacheForwardKill"]),
        "data_path_meta_valid": int(snapshot["io_dataPathMeta_valid"]),
    }
    return _emit_sample(group, fields)


def sample_g_special(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-SPECIAL / C-SPECIAL from public ports (observation-only, open)."""
    lq_flag = int(snapshot["io_pipeIn_bits_uop_lqIdx_flag"])
    lq_value = int(snapshot["io_pipeIn_bits_uop_lqIdx_value"])
    head_flag = int(snapshot["io_lqHeadPtr_flag"])
    head_value = int(snapshot["io_lqHeadPtr_value"])
    fields = {
        "special_mode": int(snapshot["io_specialMode"]),
        "lq_eq_head": int(lq_flag == head_flag and lq_value == head_value),
        "special_mode_replay": int(snapshot["io_pipeOut_bits_specialModeReplay"]),
        "dcache_kill": int(snapshot["io_dcacheKill"]),
        "tlb_req_kill": int(snapshot["io_tlbReqKill"]),
    }
    return _emit_sample(group, fields)


def sample_g_tlbreqkill(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-TLBREQKILL / C-TLBREQKILL from public ports (observation-only, open)."""
    fields = {
        "instr_type2": _bit(snapshot["io_pipeIn_bits_accessType_instrType"], 2),
        "pft_type1": _bit(snapshot["io_pipeIn_bits_accessType_pftType"], 1),
        "pipe_valid": int(snapshot["io_pipeIn_valid"]),
        "tlb_resp_valid": int(snapshot["io_tlbResp_valid"]),
        "tlb_fast_miss": int(snapshot["io_tlbResp_bits_fastMiss"]),
        "special_mode": int(snapshot["io_specialMode"]),
        "tlb_req_kill": int(snapshot["io_tlbReqKill"]),
    }
    return _emit_sample(group, fields)


def sample_g_tail(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-TAIL / C-TAIL and C-TAIL-PASS from public ports."""
    fu_op_type = int(snapshot["io_pipeIn_bits_uop_fuOpType"])
    tail_mask = int(snapshot["io_unalignTail_bits_mask"])
    fields = {
        "tail_valid": int(snapshot["io_unalignTail_valid"]),
        "pipe_valid": int(snapshot["io_pipeIn_valid"]),
        "unalign_head": int(snapshot["io_pipeIn_bits_unalignHead"]),
        "fuop_b3": _bit(fu_op_type, 3),
        "size_code": (fu_op_type >> 1) & 7,
        "vaddr_low4": int(snapshot["io_pipeIn_bits_vaddr"]) & 0xF,
        "tail_mask_bit15": _bit(tail_mask, 15),
        "tail_mask_low4_nonzero": int((tail_mask & 0xF) != 0),
    }
    return _emit_sample(group, fields)


def sample_g_replay(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-REPLAY / C-REPLAY from public ports."""
    fields = {
        "tail_inject_valid": int(
            int(snapshot["io_pipeIn_valid"]) and int(snapshot["io_pipeIn_bits_unalignHead"])
        ),
        "tail_ready": int(snapshot["io_unalignTail_ready"]),
        "tlb_miss": int(int(snapshot["io_tlbResp_valid"]) and int(snapshot["io_tlbResp_bits_miss"])),
        "tlb_exception": _tlb_exception(snapshot),
        "pipe_valid": int(snapshot["io_pipeIn_valid"]),
        "no_query": int(snapshot["io_pipeIn_bits_noQuery"]),
        "should_fast_replay": int(snapshot["io_pipeOut_bits_shouldFastReplay"]),
    }
    return _emit_sample(group, fields)


def sample_g_nuke(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-NUKE / C-NUKE-CAUSE and C-NUKE-FAST from public ports (observation-only, open)."""
    any_valid = int(
        int(snapshot["io_staNukeQueryReq_0_valid"])
        or int(snapshot["io_staNukeQueryReq_1_valid"])
        or int(snapshot["io_staS2HeadNukeQueryReq_0_valid"])
        or int(snapshot["io_staS2HeadNukeQueryReq_1_valid"])
    )
    fields = {
        "any_nuke_valid": any_valid,
        "sta0_match_type": int(snapshot["io_staNukeQueryReq_0_bits_matchType"]),
        "tlb_hit": _tlb_hit(snapshot),
        "no_query": int(snapshot["io_pipeIn_bits_noQuery"]),
        "store_set_hit": int(snapshot["io_pipeIn_bits_uop_storeSetHit"]),
        "cause_11": int(snapshot["io_pipeOut_bits_cause_11"]),
        "fast_replay_nuke_first": int(snapshot["io_pipeOut_bits_fastReplayNukeFirst"]),
    }
    return _emit_sample(group, fields)


def sample_g_meta(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-META / C-META from public ports."""
    fields = {
        "data_path_meta_valid": int(snapshot["io_dataPathMeta_valid"]),
        "uncache_replay": int(snapshot["io_pipeIn_bits_uncacheReplay"]),
        "nc_replay": int(snapshot["io_pipeIn_bits_ncReplay"]),
        "is_nc_replay": int(snapshot["io_dataPathMeta_bits_isNCReplay"]),
        "is_mmio_replay": int(snapshot["io_dataPathMeta_bits_isMMIOReplay"]),
        "is_unalign_head": int(snapshot["io_dataPathMeta_bits_isUnalignHead"]),
        "no_query": int(snapshot["io_pipeIn_bits_noQuery"]),
        "bank_offset": int(snapshot["io_dataPathMeta_bits_bankOffset"]),
        "forward_paddr_select": _paddr_select(snapshot),
    }
    return _emit_sample(group, fields)


def sample_g_pref(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-PREF / C-PREF from public ports."""
    fields = {
        "entrance_65": (int(snapshot["io_pipeIn_bits_entrance"]) >> 5) & 3,
        "instr_type2": _bit(snapshot["io_pipeIn_bits_accessType_instrType"], 2),
        "pft_type": int(snapshot["io_pipeIn_bits_accessType_pftType"]) & 3,
        "pipe_valid": int(snapshot["io_pipeIn_valid"]),
        "kill": int(snapshot["io_dcacheKill"]),
        "prefetch_train_hint": int(snapshot["io_prefetchTrainHint"]),
        "sw_instr_prefetch_valid": int(snapshot["io_swInstrPrefetch_valid"]),
    }
    return _emit_sample(group, fields)


def sample_g_reg(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-REG / C-REG, C-PIPEOUT-PASS, C-PERF and C-RESET from public ports."""
    reset = int(snapshot["reset"])
    pipe_valid = int(snapshot["io_pipeIn_valid"])
    kill = int(snapshot["io_dcacheKill"])
    if reset:
        write_case = 3
    elif not pipe_valid:
        write_case = 0
    elif kill:
        write_case = 2
    else:
        write_case = 1
    perf0 = int(snapshot["io_perf_0_value"])
    perf1 = int(snapshot["io_perf_1_value"])
    fields = {
        "reset": reset,
        "pipe_in_valid": pipe_valid,
        "kill": kill,
        "pipe_out_valid": int(snapshot["io_pipeOut_valid"]),
        "payload_write_case": write_case,
        "tlb_resp_valid": int(snapshot["io_tlbResp_valid"]),
        "tlb_resp_miss": int(snapshot["io_tlbResp_bits_miss"]),
        "perf0_bit0": _bit(perf0, 0),
        "perf1_bit0": _bit(perf1, 0),
        "perf_upper_zero": (perf0 >> 1) | (perf1 >> 1),
    }
    return _emit_sample(group, fields)


def sample_g_legal(group: Any, snapshot: dict[str, Any]) -> Any:
    """Sample G-LEGAL / C-LEGAL from public ports (observation-only, open)."""
    pipe_valid = int(snapshot["io_pipeIn_valid"])
    no_query = int(snapshot["io_pipeIn_bits_noQuery"])
    tlb_resp_valid = int(snapshot["io_tlbResp_valid"])
    if not pipe_valid:
        legal_case = 0
    elif no_query:
        legal_case = 1
    elif tlb_resp_valid:
        legal_case = 2
    else:
        legal_case = 3  # outside formal bins: illegal/unknown probe, not correctness evidence
    fields = {
        "reset": int(snapshot["reset"]),
        "pipe_valid": pipe_valid,
        "no_query": no_query,
        "tlb_resp_valid": tlb_resp_valid,
        "uncache_replay": int(snapshot["io_pipeIn_bits_uncacheReplay"]),
        "uncache_bypass_valid": int(snapshot["io_uncacheBypassResp_valid"]),
        "legal_tlb_combination": legal_case,
    }
    return _emit_sample(group, fields)


GROUP_SAMPLERS: dict[str, Any] = {
    "G-KILL": sample_g_kill,
    "G-TLB": sample_g_tlb,
    "G-EXC": sample_g_exc,
    "G-TRIG": sample_g_trig,
    "G-BP": sample_g_bp_snapshot,
    "G-KILLPATH": sample_g_killpath,
    "G-SPECIAL": sample_g_special,
    "G-TLBREQKILL": sample_g_tlbreqkill,
    "G-TAIL": sample_g_tail,
    "G-REPLAY": sample_g_replay,
    "G-NUKE": sample_g_nuke,
    "G-META": sample_g_meta,
    "G-PREF": sample_g_pref,
    "G-REG": sample_g_reg,
    "G-LEGAL": sample_g_legal,
}

GROUP_SAMPLING_MODE: dict[str, str] = {
    name: ("execution_bind" if name == "G-BP" else "transaction_snapshot")
    for name in FORMAL_GROUPS
}


def instantiate_snapshot_groups() -> dict[str, Any]:
    """Instantiate all groups that use the monitor snapshot sampling path."""
    return {
        name: GROUP_DEFS[name].instantiate(f"LoadUnitS1.{name}")
        for name in TRANSACTION_SNAPSHOT_GROUPS
    }


def sample_snapshot_group(group: Any, group_name: str, snapshot: dict[str, Any]) -> Any:
    """Sample one group from a public-port snapshot captured by a monitor."""
    return GROUP_SAMPLERS[group_name](group, snapshot)


def sample_all_snapshots(groups: dict[str, Any], snapshot: dict[str, Any]) -> dict[str, Any]:
    """Sample every snapshot group from one real transaction snapshot."""
    results: dict[str, Any] = {}
    for name, group in groups.items():
        results[name] = GROUP_SAMPLERS[name](group, snapshot)
    return results


# Checkpoint -> coverage group / sampling entry / comparison location.
# This table is traceability metadata; it does not assert that any check passed.
COVERAGE_CHECK_ENTRIES: dict[str, dict[str, str]] = {
    "C-KILL": {
        "group": "G-KILL",
        "sampling_entry": "sample_g_kill / transaction_snapshot",
        "comparison": "checker: kill model outputs vs io_uncacheForwardKill/io_dcacheKill/io_pipeOut_valid",
        "completion": "finite window covering current/delay1/delay2/idle; drain 2 cycles; no residual kill/valid",
    },
    "C-REDIR-PIPE": {
        "group": "G-KILL",
        "sampling_entry": "sample_g_kill / transaction_snapshot",
        "comparison": "checker: redirect valid/bits pipeline model observed through delayed kill outputs and reset",
        "completion": "valid=0 hold, async reset clear, >=3 post-release cycles, no stale redirect kill",
    },
    "C-PADDR": {
        "group": "G-TLB",
        "sampling_entry": "sample_g_tlb / transaction_snapshot",
        "comparison": "checker: noQuery/bypass/tlb paddr selection model vs tlbPAddr/dcachePAddr/forward paddr/pipeOut paddr",
        "completion": "representative combos incl tlbResp.valid=0; valid=0 payload hold; no extra update",
    },
    "C-TLB": {
        "group": "G-TLB",
        "sampling_entry": "sample_g_tlb / transaction_snapshot",
        "comparison": "checker: TLB field merge model vs fullva/tlbAccessResult/pbmt/gpaddr/exceptions/isForVSnonLeafPTE",
        "completion": "all exported fields, tlbAccessResult 1/2/4, pbmt hit/non-hit, no compare before first valid write",
    },
    "C-EXC": {
        "group": "G-EXC",
        "sampling_entry": "sample_g_exc / transaction_snapshot",
        "comparison": "checker: pf/af/gpf generation and pass-through model vs exported exceptionVec and tail subset",
        "completion": "all exported bits, tlbHit=0 clears generated bits, unexported bits remain unproven",
    },
    "C-TRIG": {
        "group": "G-TRIG",
        "sampling_entry": "sample_g_trig / transaction_snapshot",
        "comparison": "checker: independent MemTrigger model from public CSR/load inputs vs io_pipeOut_bits_uop_trigger",
        "completion": "scalar/vector/chain/action/raise/debug/noQuery branches; matchType=1 and illegal chain deferred",
    },
    "C-BP": {
        "group": "G-BP",
        "sampling_entry": "build_bp_execution / execution_bind; sample_g_bp_snapshot / transaction_snapshot",
        "comparison": "open/gap: bp action set conflict; observation only, no independent oracle yet",
        "completion": "authoritative bp contract required before correctness comparison",
    },
    "C-KILLPATH": {
        "group": "G-KILLPATH",
        "sampling_entry": "sample_g_killpath / transaction_snapshot",
        "comparison": "checker: killDCache/tlbReqKill/forward kills/dataPathMeta_valid set model vs outputs",
        "completion": "each kill source true/false, idle and reset; mshr/tld forward kill remain unproven",
    },
    "C-SPECIAL": {
        "group": "G-SPECIAL",
        "sampling_entry": "sample_g_special / transaction_snapshot",
        "comparison": "open/gap: robIdx/robHeadPtr vs lqIdx/lqHeadPtr conflict; observation only",
        "completion": "design owner must confirm comparison fields before independent oracle",
    },
    "C-TLBREQKILL": {
        "group": "G-TLBREQKILL",
        "sampling_entry": "sample_g_tlbreqkill / transaction_snapshot",
        "comparison": "open/gap: software-prefetch/fastMiss extension authority unconfirmed; observation only",
        "completion": "design owner must confirm extension term and encoding before independent oracle",
    },
    "C-TAIL": {
        "group": "G-TAIL",
        "sampling_entry": "sample_g_tail / transaction_snapshot",
        "comparison": "checker: next-line vaddr/fullva and overflow mask model vs io_unalignTail_valid/bits",
        "completion": "all size codes, vaddr low boundaries, wrap, killed head still produces tail; OBS-TAIL-META gap",
    },
    "C-TAIL-PASS": {
        "group": "G-TAIL",
        "sampling_entry": "sample_g_tail / transaction_snapshot",
        "comparison": "checker: exported tail pass-through fields vs pre-edge pipeIn fields",
        "completion": "all exported fields, paddr untranslated, not kill-gated; missing metadata fields unproven",
    },
    "C-REPLAY": {
        "group": "G-REPLAY",
        "sampling_entry": "sample_g_replay / transaction_snapshot",
        "comparison": "checker: shouldFastReplay boolean model (bp=0 in active scenario) vs io_pipeOut_bits_shouldFastReplay",
        "completion": "condition true/false combos, noQuery=0/1, valid=0; bp term deferred",
    },
    "C-NUKE-CAUSE": {
        "group": "G-NUKE",
        "sampling_entry": "sample_g_nuke / transaction_snapshot",
        "comparison": "open/gap: slot range and S2Head matchType conflict; observation only",
        "completion": "design owner/StoreUnit must confirm query slot range and match rule",
    },
    "C-NUKE-FAST": {
        "group": "G-NUKE",
        "sampling_entry": "sample_g_nuke / transaction_snapshot",
        "comparison": "open/gap: query slot range and SQ identity semantics unconfirmed; observation only",
        "completion": "design owner/StoreUnit must confirm query slot range before independent oracle",
    },
    "C-META": {
        "group": "G-META",
        "sampling_entry": "sample_g_meta / transaction_snapshot",
        "comparison": "checker: dataPathMeta/forward paddr mapping model vs public outputs",
        "completion": "all uncache/nc combos, paddr low bits, fuOpType/fpWen/unalignHead, valid=0/kill=1",
    },
    "C-PREF": {
        "group": "G-PREF",
        "sampling_entry": "sample_g_pref / transaction_snapshot",
        "comparison": "checker: prefetchTrainHint/swInstrPrefetch model vs public outputs",
        "completion": "entrance[6:5]/instrType[2]/pftType all combos and kill gating; encoding reachability gap",
    },
    "C-PIPEOUT-PASS": {
        "group": "G-REG",
        "sampling_entry": "sample_g_reg / transaction_snapshot",
        "comparison": "checker: exported pipeOut pass-through fields vs pre-edge pipeIn fields",
        "completion": "all exported fields, idle hold, kill-write, no compare before first valid write",
    },
    "C-REG": {
        "group": "G-REG",
        "sampling_entry": "sample_g_reg / transaction_snapshot",
        "comparison": "checker: pipeOutValid/payload write/hold register timing model vs public outputs",
        "completion": "valid-idle-kill sequence, payload hold, first valid write guard, no residual valid",
    },
    "C-PERF": {
        "group": "G-REG",
        "sampling_entry": "sample_g_reg / transaction_snapshot",
        "comparison": "checker: two-cycle shift model Reg2(valid) and Reg2(valid&miss) vs io_perf_0/1_value",
        "completion": "valid/miss patterns incl valid=0&miss=1, bits[5:1]=0, no compare before two known cycles",
    },
    "C-RESET": {
        "group": "G-REG",
        "sampling_entry": "sample_g_reg / transaction_snapshot",
        "comparison": "checker: async reset clears three valid bits, payload unchanged, comb outputs follow cleared valids",
        "completion": "assert/hold/release, post-release idle and first valid write, no residual valid",
    },
    "C-LEGAL": {
        "group": "G-LEGAL",
        "sampling_entry": "sample_g_legal / transaction_snapshot",
        "comparison": "open/gap: legal-domain contract and source assertions unconfirmed; observation only",
        "completion": "parent/S0/StoreUnit/CSR must confirm legal input contract and assertion enforcement",
    },
}

# Ensure every checkpoint in the design contract has one explicit coverage entry.
for _checkpoint in CHECKPOINTS:
    if _checkpoint not in COVERAGE_CHECK_ENTRIES:
        raise RuntimeError(f"missing coverage check entry for {_checkpoint}")


# ---------------------------------------------------------------------------
# Coverage policy and cross semantics
# ---------------------------------------------------------------------------
# The task contract uses the default functional coverage goal of 100% for all
# formal groups.  We do not lower goals, delete bins, set ignore, or shrink a
# cross to obtain a green result.  The installed declarative CoverGroupDef /
# CoverPointDef API exposes named coverpoints with explicit bin dictionaries;
# key crosses are therefore represented as explicit combined-category
# coverpoints whose fields are derived only from public ports and input history
# (for example isformer_pair, entrance_65, pft_type, paddr_select,
# payload_write_case, legal_tlb_combination).  No cross range is silently
# ignored; open/gap behavior groups remain observation-only with basis=open.
COVERAGE_POLICY: dict[str, Any] = {
    "goal_percent": 100,
    "weight": 1,
    "ignore": False,
    "cross_modeling": "explicit combined-category coverpoints over public-port derived fields",
    "open_group_credit": "none: G-BP, G-SPECIAL, G-TLBREQKILL, G-NUKE, G-LEGAL are observation-only until design owner confirms",
    "revision_note": (
        "Initial model only; no bin or goal was reduced. "
        "Consistency self-check validates requirement/group/checkpoint/scenario IDs "
        "and the signed spec contracts without claiming behavioral PASS."
    ),
}
