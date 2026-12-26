"""Functional coverage model for the real NewLoadUnit native DUT.

This module implements the 14 design behavior groups and all 26 checkpoints from
ut_project/docs/spec/design/NewLoadUnit.md and ut_project/docs/spec/verification/NewLoadUnit.md.
It only defines coverage groups, cover points, bins and sampling adapters; it does not
claim that any scenario or bin has executed or passed.  Functional bins, scenario tags
and actual field comparison remain separate evidence levels.

Sampling rules:
- Direct groups sample real exported top-level pins on RisingEdge(clock) through
  CoverGroupDef.instantiate(...).bind(trigger=..., fields=..., strategy="auto") and are
  registered through Execution(backend, coverage=[group]).
- Snapshot groups are sampled by the single monitor/checker consumption path after it
  captures a real transaction snapshot.  sample_snapshot() requires every declared field
  and never fills a missing field with zero.
- Auxiliary self-check coverage, if added later, must use capture=False so it stays
  separate from the formal functional coverage JSON.
"""

from __future__ import annotations

import inspect

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


# Traceability metadata copied from the structured design/verification specifications.
BEHAVIOR_GROUP_SPECS = {
    "G-RST": {
        "requirements": ("R-RST-01", "R-RST-02",),
        "checkpoints": ("C-RST-01", "C-RST-02",),
        "scenarios": ("S-RST-01-POR", "S-RST-01-INFLIGHT", "S-RST-02-PIPE",),
        "observation": "reset and exported control valid outputs during reset/release and pipeline advance",
        "sampling": "RisingEdge(clock) direct pin bind",
        "comparison": "reset and valid-output checker",
    },
    "G-PORT": {
        "requirements": ("R-PORT-01", "R-PORT-02", "R-PORT-03",),
        "checkpoints": ("C-PORT-01", "C-PORT-02", "C-PORT-03",),
        "scenarios": ("S-PORT-01-STATIC", "S-PORT-02-DIFF", "S-PORT-03-LEGAL",),
        "observation": "static port inventory diff, response phase legality and tldForward single-response constraint",
        "sampling": "monitor snapshot at scenario/self-check completion",
        "comparison": "static inventory/diff checker and response-phase legality checker",
    },
    "G-S0": {
        "requirements": ("R-S0-01", "R-S0-02", "R-S0-03",),
        "checkpoints": ("C-S0-01", "C-S0-02", "C-S0-03",),
        "scenarios": ("S-S0-01-ARB", "S-S0-01-LOPRIO", "S-S0-01-BACKPRESSURE", "S-S0-02-ADDR", "S-S0-03-REQ",),
        "observation": "S0 lane ready/valid, arbitration competition, request emission and wakeup outputs",
        "sampling": "RisingEdge(clock) direct pin bind",
        "comparison": "S0 arbitration/request/wakeup checker",
    },
    "G-WB": {
        "requirements": ("R-WB-01", "R-WB-02", "R-WB-03",),
        "checkpoints": ("C-WB-01", "C-WB-02", "C-WB-03",),
        "scenarios": ("S-WB-01-SCALAR", "S-WB-01-FP", "S-WB-01-EXC", "S-WB-01-WAKEUP", "S-WB-02-MERGE", "S-WB-02-EXT", "S-WB-03-DCERR",),
        "observation": "S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping",
        "sampling": "monitor snapshot at S3 writeback comparison path",
        "comparison": "writeback/LQ/exception/merge checker",
    },
    "G-TAIL": {
        "requirements": ("R-TAIL-01",),
        "checkpoints": ("C-TAIL-01",),
        "scenarios": ("S-TAIL-01",),
        "observation": "cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences",
        "sampling": "monitor snapshot at head/tail merge comparison path",
        "comparison": "head/tail merge and single-writeback checker",
    },
    "G-REPLAY": {
        "requirements": ("R-REPLAY-01", "R-REPLAY-02", "R-REPLAY-03",),
        "checkpoints": ("C-REPLAY-01", "C-REPLAY-02", "C-REPLAY-03",),
        "scenarios": ("S-REPLAY-01-HIPRIO", "S-REPLAY-01-LOPRIO", "S-REPLAY-02-FAST", "S-REPLAY-03-SPECIAL",),
        "observation": "replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression",
        "sampling": "RisingEdge(clock) direct pin bind",
        "comparison": "replay/fast-replay/special-mode checker",
    },
    "G-KILL": {
        "requirements": ("R-KILL-01",),
        "checkpoints": ("C-KILL-01",),
        "scenarios": ("S-KILL-01-BASIC", "S-KILL-01-NOMATCH", "S-KILL-01-DELAY", "S-KILL-01-KILLCOND",),
        "observation": "redirect attributes, writeback/LQ/exception cancellation and kill outputs",
        "sampling": "RisingEdge(clock) direct pin bind",
        "comparison": "redirect kill checker",
    },
    "G-TLB": {
        "requirements": ("R-TLB-01",),
        "checkpoints": ("C-TLB-01",),
        "scenarios": ("S-TLB-01-HIT", "S-TLB-01-MISS", "S-TLB-01-FAULT", "S-TLB-01-NOQUERY",),
        "observation": "TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields",
        "sampling": "monitor snapshot at S1 TLB response and S3 writeback comparison path",
        "comparison": "TLB response/address/exception checker",
    },
    "G-FWD": {
        "requirements": ("R-FWD-01", "R-UNCACHE-01",),
        "checkpoints": ("C-FWD-01", "C-UNCACHE-01",),
        "scenarios": ("S-FWD-01-CLASS", "S-FWD-01-FORWARD", "S-FWD-01-CAUSE", "S-FWD-01-ROLLBACK", "S-UNCACHE-01-NC", "S-UNCACHE-01-MMIO",),
        "observation": "S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass",
        "sampling": "monitor snapshot at S2 forward/classification and S3 writeback comparison path",
        "comparison": "forward/classification/cause/uncache checker",
    },
    "G-VEC": {
        "requirements": ("R-VEC-01",),
        "checkpoints": ("C-VEC-01",),
        "scenarios": ("S-VEC-01",),
        "observation": "vector load enable flags and exported vldout/v0Rf/vldS3WakeUp writeback outputs",
        "sampling": "RisingEdge(clock) direct pin bind",
        "comparison": "vector writeback checker",
    },
    "G-TRIG": {
        "requirements": ("R-TRIG-01",),
        "checkpoints": ("C-TRIG-01",),
        "scenarios": ("S-TRIG-01-MATCH", "S-TRIG-01-NOQUERY", "S-TRIG-01-ISVEC",),
        "observation": "CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs",
        "sampling": "RisingEdge(clock) direct pin bind",
        "comparison": "trigger matching and bp exception checker",
    },
    "G-NUKE": {
        "requirements": ("R-NUKE-01", "R-NUKE-02",),
        "checkpoints": ("C-NUKE-01", "C-NUKE-02",),
        "scenarios": ("S-NUKE-01-QUERY", "S-NUKE-02-STA",),
        "observation": "RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11",
        "sampling": "RisingEdge(clock) direct pin bind",
        "comparison": "nuke/rollback/revoke checker",
    },
    "G-PERF": {
        "requirements": ("R-PERF-01", "R-PREFETCH-01",),
        "checkpoints": ("C-PERF-01", "C-PREFETCH-01",),
        "scenarios": ("S-PERF-01-TRAIN", "S-PERF-01-SWINSTR", "S-PERF-01-PERF", "S-PREFETCH-01-HW", "S-PREFETCH-01-SW",),
        "observation": "prefetch training hints/valid, software prefetch classification and 8 perf counters",
        "sampling": "monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path",
        "comparison": "prefetch-training/prefetch-classification/performance-counter checker",
    },
    "G-OBS": {
        "requirements": ("R-OBS-01",),
        "checkpoints": ("C-OBS-01",),
        "scenarios": ("S-OBS-01-STATIC",),
        "observation": "static observation-precision audit of exported widths, unexported fields, unused cause bits and internal-only signals",
        "sampling": "static self-check snapshot at audit completion",
        "comparison": "static observation-precision checker",
    },
}

CHECKPOINT_GROUPS = {
    "C-RST-01": "G-RST",
    "C-RST-02": "G-RST",
    "C-PORT-01": "G-PORT",
    "C-PORT-02": "G-PORT",
    "C-PORT-03": "G-PORT",
    "C-S0-01": "G-S0",
    "C-S0-02": "G-S0",
    "C-S0-03": "G-S0",
    "C-WB-01": "G-WB",
    "C-WB-02": "G-WB",
    "C-WB-03": "G-WB",
    "C-TAIL-01": "G-TAIL",
    "C-REPLAY-01": "G-REPLAY",
    "C-REPLAY-02": "G-REPLAY",
    "C-REPLAY-03": "G-REPLAY",
    "C-KILL-01": "G-KILL",
    "C-TLB-01": "G-TLB",
    "C-FWD-01": "G-FWD",
    "C-UNCACHE-01": "G-FWD",
    "C-VEC-01": "G-VEC",
    "C-TRIG-01": "G-TRIG",
    "C-NUKE-01": "G-NUKE",
    "C-NUKE-02": "G-NUKE",
    "C-PERF-01": "G-PERF",
    "C-PREFETCH-01": "G-PERF",
    "C-OBS-01": "G-OBS",
}

CHECKPOINT_REQUIREMENTS = {
    "C-RST-01": "R-RST-01",
    "C-RST-02": "R-RST-02",
    "C-PORT-01": "R-PORT-01",
    "C-PORT-02": "R-PORT-02",
    "C-PORT-03": "R-PORT-03",
    "C-S0-01": "R-S0-01",
    "C-S0-02": "R-S0-02",
    "C-S0-03": "R-S0-03",
    "C-WB-01": "R-WB-01",
    "C-WB-02": "R-WB-02",
    "C-WB-03": "R-WB-03",
    "C-TAIL-01": "R-TAIL-01",
    "C-REPLAY-01": "R-REPLAY-01",
    "C-REPLAY-02": "R-REPLAY-02",
    "C-REPLAY-03": "R-REPLAY-03",
    "C-KILL-01": "R-KILL-01",
    "C-TLB-01": "R-TLB-01",
    "C-FWD-01": "R-FWD-01",
    "C-UNCACHE-01": "R-UNCACHE-01",
    "C-VEC-01": "R-VEC-01",
    "C-TRIG-01": "R-TRIG-01",
    "C-NUKE-01": "R-NUKE-01",
    "C-NUKE-02": "R-NUKE-02",
    "C-PERF-01": "R-PERF-01",
    "C-PREFETCH-01": "R-PREFETCH-01",
    "C-OBS-01": "R-OBS-01",
}

SCENARIO_COVERAGE = {
    "S-RST-01-POR": ("G-RST",),
    "S-RST-01-INFLIGHT": ("G-RST",),
    "S-RST-02-PIPE": ("G-RST",),
    "S-PORT-01-STATIC": ("G-PORT",),
    "S-PORT-02-DIFF": ("G-PORT",),
    "S-PORT-03-LEGAL": ("G-PORT",),
    "S-S0-01-ARB": ("G-S0",),
    "S-S0-01-LOPRIO": ("G-S0",),
    "S-S0-01-BACKPRESSURE": ("G-S0",),
    "S-S0-02-ADDR": ("G-S0",),
    "S-S0-03-REQ": ("G-S0",),
    "S-WB-01-SCALAR": ("G-WB",),
    "S-WB-01-FP": ("G-WB",),
    "S-WB-01-EXC": ("G-WB",),
    "S-WB-01-WAKEUP": ("G-WB",),
    "S-WB-02-MERGE": ("G-WB",),
    "S-WB-02-EXT": ("G-WB",),
    "S-WB-03-DCERR": ("G-WB",),
    "S-TAIL-01": ("G-TAIL",),
    "S-REPLAY-01-HIPRIO": ("G-REPLAY",),
    "S-REPLAY-01-LOPRIO": ("G-REPLAY",),
    "S-REPLAY-02-FAST": ("G-REPLAY",),
    "S-REPLAY-03-SPECIAL": ("G-REPLAY",),
    "S-KILL-01-BASIC": ("G-KILL",),
    "S-KILL-01-NOMATCH": ("G-KILL",),
    "S-KILL-01-DELAY": ("G-KILL",),
    "S-KILL-01-KILLCOND": ("G-KILL",),
    "S-TLB-01-HIT": ("G-TLB",),
    "S-TLB-01-MISS": ("G-TLB",),
    "S-TLB-01-FAULT": ("G-TLB",),
    "S-TLB-01-NOQUERY": ("G-TLB",),
    "S-FWD-01-CLASS": ("G-FWD",),
    "S-FWD-01-FORWARD": ("G-FWD",),
    "S-FWD-01-CAUSE": ("G-FWD",),
    "S-FWD-01-ROLLBACK": ("G-FWD",),
    "S-UNCACHE-01-NC": ("G-FWD",),
    "S-UNCACHE-01-MMIO": ("G-FWD",),
    "S-VEC-01": ("G-VEC",),
    "S-TRIG-01-MATCH": ("G-TRIG",),
    "S-TRIG-01-NOQUERY": ("G-TRIG",),
    "S-TRIG-01-ISVEC": ("G-TRIG",),
    "S-NUKE-01-QUERY": ("G-NUKE",),
    "S-NUKE-02-STA": ("G-NUKE",),
    "S-PERF-01-TRAIN": ("G-PERF",),
    "S-PERF-01-SWINSTR": ("G-PERF",),
    "S-PERF-01-PERF": ("G-PERF",),
    "S-PREFETCH-01-HW": ("G-PERF",),
    "S-PREFETCH-01-SW": ("G-PERF",),
    "S-OBS-01-STATIC": ("G-OBS",),
}


# Formal functional coverage groups.  Each description retains exact checkpoint IDs.

NEWLOADUNIT_RST = CoverGroupDef("newloadunit_rst", (
    CoverPointDef("reset_level", {"asserted": Bin.values(1), "released": Bin.values(0)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("ldout_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("vldout_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("lqwrite_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("exception_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("rollback_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("cancel", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("prefetch_train_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("vec_rf_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("v0_rf_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("vlds3_wakeup_wen", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-01 | group=G-RST | req=R-RST-01 | scenarios=S-RST-01-POR,S-RST-01-INFLIGHT | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("ldin_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-02 | group=G-RST | req=R-RST-02 | scenarios=S-RST-02-PIPE | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("replay_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-02 | group=G-RST | req=R-RST-02 | scenarios=S-RST-02-PIPE | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("tlb_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-02 | group=G-RST | req=R-RST-02 | scenarios=S-RST-02-PIPE | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("dcache_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-02 | group=G-RST | req=R-RST-02 | scenarios=S-RST-02-PIPE | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("wakeup_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-02 | group=G-RST | req=R-RST-02 | scenarios=S-RST-02-PIPE | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("int_rf_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-02 | group=G-RST | req=R-RST-02 | scenarios=S-RST-02-PIPE | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
    CoverPointDef("fp_rf_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-RST-02 | group=G-RST | req=R-RST-02 | scenarios=S-RST-02-PIPE | observation=reset and exported control valid outputs during reset/release and pipeline advance | sampling=RisingEdge(clock) direct pin bind | comparison=reset and valid-output checker"),
))

NEWLOADUNIT_PORT = CoverGroupDef("newloadunit_port", (
    # basis: inventory_mismatch is a negative control outcome (C-PORT-01 passes only when
    # the actual 672-port inventory matches); it cannot occur for the fixed RTL input.
    CoverPointDef("port_audit_status", {"inventory_mismatch": Bin.ignore(Bin.values(0)), "inventory_match": Bin.values(1)},
                  description="C-PORT-01 | group=G-PORT | req=R-PORT-01 | scenarios=S-PORT-01-STATIC | observation=static port inventory diff, response phase legality and tldForward single-response constraint | sampling=monitor snapshot at scenario/self-check completion | comparison=static inventory/diff checker and response-phase legality checker"),
    # basis: actual module header has 276 outputs (R-PORT-01); count_273 is the design
    # document claim (OBS-11 open), not an RTL outcome; other is a failure catch-all.
    CoverPointDef("port_output_count", {"other": Bin.ignore(Bin.values(0)), "count_276": Bin.values(1), "count_273": Bin.ignore(Bin.values(2))},
                  description="C-PORT-01 | group=G-PORT | req=R-PORT-01 | scenarios=S-PORT-01-STATIC | observation=static port inventory diff, response phase legality and tldForward single-response constraint | sampling=monitor snapshot at scenario/self-check completion | comparison=static inventory/diff checker and response-phase legality checker"),
    # basis: C-PORT-02 static diff is exactly the 8 documented fields; other is a mismatch control.
    CoverPointDef("scala_sv_diff_count", {"other": Bin.ignore(Bin.values(0)), "eight_fields": Bin.values(1)},
                  description="C-PORT-02 | group=G-PORT | req=R-PORT-02 | scenarios=S-PORT-02-DIFF | observation=static port inventory diff, response phase legality and tldForward single-response constraint | sampling=monitor snapshot at scenario/self-check completion | comparison=static inventory/diff checker and response-phase legality checker"),
    CoverPointDef("response_phase", {"other": Bin.values(0), "tlb_at_s1": Bin.values(1), "dcache_fwd_at_s2": Bin.values(2)},
                  description="C-PORT-03 | group=G-PORT | req=R-PORT-03 | scenarios=S-PORT-03-LEGAL | observation=static port inventory diff, response phase legality and tldForward single-response constraint | sampling=monitor snapshot at scenario/self-check completion | comparison=static inventory/diff checker and response-phase legality checker"),
    # basis: parent assertion NewLoadUnit.sv:1123-1126 (R-PORT-03) forbids two TLD
    # forward responses in one cycle; illegal_multi is an illegal input domain.
    CoverPointDef("tld_forward_valid_count", {"none": Bin.values(0), "single": Bin.values(1), "illegal_multi": Bin.illegal(Bin.values(2))},
                  description="C-PORT-03 | group=G-PORT | req=R-PORT-03 | scenarios=S-PORT-03-LEGAL | observation=static port inventory diff, response phase legality and tldForward single-response constraint | sampling=monitor snapshot at scenario/self-check completion | comparison=static inventory/diff checker and response-phase legality checker"),
    # basis: R-PORT-03 basis=open; no confirmed producer contract exists, so the current
    # evidence domain is port_pressure_only and legal_contract is not claimable (open residual).
    CoverPointDef("producer_domain", {"port_pressure_only": Bin.values(0), "legal_contract": Bin.ignore(Bin.values(1))},
                  description="C-PORT-03 | group=G-PORT | req=R-PORT-03 | scenarios=S-PORT-03-LEGAL | observation=static port inventory diff, response phase legality and tldForward single-response constraint | sampling=monitor snapshot at scenario/self-check completion | comparison=static inventory/diff checker and response-phase legality checker"),
))

NEWLOADUNIT_S0 = CoverGroupDef("newloadunit_s0", (
    CoverPointDef("ldin_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-01 | group=G-S0 | req=R-S0-01 | scenarios=S-S0-01-ARB,S-S0-01-LOPRIO,S-S0-01-BACKPRESSURE | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("ldin_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-01 | group=G-S0 | req=R-S0-01 | scenarios=S-S0-01-ARB,S-S0-01-LOPRIO,S-S0-01-BACKPRESSURE | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("replay_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-01 | group=G-S0 | req=R-S0-01 | scenarios=S-S0-01-ARB,S-S0-01-LOPRIO,S-S0-01-BACKPRESSURE | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("replay_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-01 | group=G-S0 | req=R-S0-01 | scenarios=S-S0-01-ARB,S-S0-01-LOPRIO,S-S0-01-BACKPRESSURE | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("dcache_req_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-01 | group=G-S0 | req=R-S0-01 | scenarios=S-S0-01-ARB,S-S0-01-LOPRIO,S-S0-01-BACKPRESSURE | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("is128_req", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-02 | group=G-S0 | req=R-S0-02 | scenarios=S-S0-02-ADDR | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("tlb_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("dcache_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("wakeup_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("lrqalloc_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("sq_forward_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("sbuffer_forward_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("uncache_forward_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("mshr_forward_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("tld0_forward_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("tld1_forward_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
    CoverPointDef("uncache_bypass_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-S0-03 | group=G-S0 | req=R-S0-03 | scenarios=S-S0-03-REQ | observation=S0 lane ready/valid, arbitration competition, request emission and wakeup outputs | sampling=RisingEdge(clock) direct pin bind | comparison=S0 arbitration/request/wakeup checker"),
))

NEWLOADUNIT_WB = CoverGroupDef("newloadunit_wb", (
    CoverPointDef("wb_kind", {"none": Bin.values(0), "scalar_int": Bin.values(1), "scalar_fp": Bin.values(2), "vector": Bin.values(3), "exception": Bin.values(4), "mmio_uncache": Bin.values(5), "fast_replay": Bin.values(6)},
                  description="C-WB-01 | group=G-WB | req=R-WB-01 | scenarios=S-WB-01-SCALAR,S-WB-01-FP,S-WB-01-EXC,S-WB-01-WAKEUP | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_ldout_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-WB-01 | group=G-WB | req=R-WB-01 | scenarios=S-WB-01-SCALAR,S-WB-01-FP,S-WB-01-EXC,S-WB-01-WAKEUP | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_vldout_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-WB-01 | group=G-WB | req=R-WB-01 | scenarios=S-WB-01-SCALAR,S-WB-01-FP,S-WB-01-EXC,S-WB-01-WAKEUP | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_lqwrite_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-WB-01 | group=G-WB | req=R-WB-01 | scenarios=S-WB-01-SCALAR,S-WB-01-FP,S-WB-01-EXC,S-WB-01-WAKEUP | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_exception_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-WB-01 | group=G-WB | req=R-WB-01 | scenarios=S-WB-01-SCALAR,S-WB-01-FP,S-WB-01-EXC,S-WB-01-WAKEUP | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_cancel", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-WB-01 | group=G-WB | req=R-WB-01 | scenarios=S-WB-01-SCALAR,S-WB-01-FP,S-WB-01-EXC,S-WB-01-WAKEUP | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_intrf_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-WB-01 | group=G-WB | req=R-WB-01 | scenarios=S-WB-01-SCALAR,S-WB-01-FP,S-WB-01-EXC,S-WB-01-WAKEUP | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_fprf_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-WB-01 | group=G-WB | req=R-WB-01 | scenarios=S-WB-01-SCALAR,S-WB-01-FP,S-WB-01-EXC,S-WB-01-WAKEUP | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_merge_source", {"none": Bin.values(0), "sq": Bin.values(1), "uncache_fwd": Bin.values(2), "sbuffer": Bin.values(3), "mshr": Bin.values(4), "tld": Bin.values(5), "raw_dcache": Bin.values(6), "raw_uncache_bypass": Bin.values(7)},
                  description="C-WB-02 | group=G-WB | req=R-WB-02 | scenarios=S-WB-02-MERGE,S-WB-02-EXT | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_ext_kind", {"other": Bin.values(0), "zero_ext": Bin.values(1), "sign_ext": Bin.values(2), "fp_nan_box": Bin.values(3)},
                  description="C-WB-02 | group=G-WB | req=R-WB-02 | scenarios=S-WB-02-MERGE,S-WB-02-EXT | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_dcache_error", {"none": Bin.values(0), "denied": Bin.values(1), "corrupt": Bin.values(2), "error": Bin.values(3), "ecc_replay": Bin.values(4)},
                  description="C-WB-03 | group=G-WB | req=R-WB-03 | scenarios=S-WB-03-DCERR | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_cache_error_enable", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-WB-03 | group=G-WB | req=R-WB-03 | scenarios=S-WB-03-DCERR | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
    CoverPointDef("wb_exception_vec_subset", {"none": Bin.values(0), "vec5": Bin.values(1), "vec19": Bin.values(2), "vec5_and_19": Bin.values(3)},
                  description="C-WB-03 | group=G-WB | req=R-WB-03 | scenarios=S-WB-03-DCERR | observation=S3 writeback/LQ/exception/cancel channels, data merge source and DCache error mapping | sampling=monitor snapshot at S3 writeback comparison path | comparison=writeback/LQ/exception/merge checker"),
))

NEWLOADUNIT_TAIL = CoverGroupDef("newloadunit_tail", (
    CoverPointDef("tail_cross_boundary", {"within": Bin.values(0), "cross": Bin.values(1)},
                  description="C-TAIL-01 | group=G-TAIL | req=R-TAIL-01 | scenarios=S-TAIL-01 | observation=cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences | sampling=monitor snapshot at head/tail merge comparison path | comparison=head/tail merge and single-writeback checker"),
    CoverPointDef("tail_merge_state", {"no_tail": Bin.values(0), "head_only": Bin.values(1), "head_tail_merged": Bin.values(2)},
                  description="C-TAIL-01 | group=G-TAIL | req=R-TAIL-01 | scenarios=S-TAIL-01 | observation=cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences | sampling=monitor snapshot at head/tail merge comparison path | comparison=head/tail merge and single-writeback checker"),
    # basis: duplicate writeback is a forbidden side effect (verification spec completion
    # obligation); it is an illegal outcome rather than a target behavior.
    CoverPointDef("tail_writeback_count", {"zero": Bin.values(0), "single": Bin.values(1), "duplicate": Bin.illegal(Bin.values(2))},
                  description="C-TAIL-01 | group=G-TAIL | req=R-TAIL-01 | scenarios=S-TAIL-01 | observation=cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences | sampling=monitor snapshot at head/tail merge comparison path | comparison=head/tail merge and single-writeback checker"),
    # basis: duplicate LQ write is a forbidden side effect (R-TAIL-01 single merged write).
    CoverPointDef("tail_lq_write_count", {"zero": Bin.values(0), "single": Bin.values(1), "duplicate": Bin.illegal(Bin.values(2))},
                  description="C-TAIL-01 | group=G-TAIL | req=R-TAIL-01 | scenarios=S-TAIL-01 | observation=cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences | sampling=monitor snapshot at head/tail merge comparison path | comparison=head/tail merge and single-writeback checker"),
    # basis: R-TAIL-01 defines need_rep=useS4HeadReplay|causeOrR and
    # rep_from_unalign_head=useS4HeadReplay, so from_head=1 implies need_rep=1;
    # from_unalign_head_0 (value 2) is structurally unreachable.
    CoverPointDef("tail_rep_info", {"need_rep_0": Bin.values(0), "need_rep_1": Bin.values(1), "from_unalign_head_0": Bin.ignore(Bin.values(2)), "from_unalign_head_1": Bin.values(3)},
                  description="C-TAIL-01 | group=G-TAIL | req=R-TAIL-01 | scenarios=S-TAIL-01 | observation=cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences | sampling=monitor snapshot at head/tail merge comparison path | comparison=head/tail merge and single-writeback checker"),
    CoverPointDef("tail_cancel", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TAIL-01 | group=G-TAIL | req=R-TAIL-01 | scenarios=S-TAIL-01 | observation=cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences | sampling=monitor snapshot at head/tail merge comparison path | comparison=head/tail merge and single-writeback checker"),
    CoverPointDef("tail_ldin_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TAIL-01 | group=G-TAIL | req=R-TAIL-01 | scenarios=S-TAIL-01 | observation=cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences | sampling=monitor snapshot at head/tail merge comparison path | comparison=head/tail merge and single-writeback checker"),
    CoverPointDef("tail_replay_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TAIL-01 | group=G-TAIL | req=R-TAIL-01 | scenarios=S-TAIL-01 | observation=cross-16B head/tail merge state, single writeback/LQ count and rep_info consequences | sampling=monitor snapshot at head/tail merge comparison path | comparison=head/tail merge and single-writeback checker"),
))

NEWLOADUNIT_REPLAY = CoverGroupDef("newloadunit_replay", (
    CoverPointDef("replay_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-01 | group=G-REPLAY | req=R-REPLAY-01 | scenarios=S-REPLAY-01-HIPRIO,S-REPLAY-01-LOPRIO | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("replay_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-01 | group=G-REPLAY | req=R-REPLAY-01 | scenarios=S-REPLAY-01-HIPRIO,S-REPLAY-01-LOPRIO | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("ldin_ready", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-01 | group=G-REPLAY | req=R-REPLAY-01 | scenarios=S-REPLAY-01-HIPRIO,S-REPLAY-01-LOPRIO | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("lqwrite_is_replay", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-01 | group=G-REPLAY | req=R-REPLAY-01 | scenarios=S-REPLAY-01-HIPRIO,S-REPLAY-01-LOPRIO | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("rr_candidate", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-02 | group=G-REPLAY | req=R-REPLAY-02 | scenarios=S-REPLAY-02-FAST | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("rr_grant", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-02 | group=G-REPLAY | req=R-REPLAY-02 | scenarios=S-REPLAY-02-FAST | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("lqwrite_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-02 | group=G-REPLAY | req=R-REPLAY-02 | scenarios=S-REPLAY-02-FAST | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("special_mode", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("lq_head_flag", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("lqwrite_cause3", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("lqwrite_special", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("dcache_s1_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("tlb_req_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("sq_forward_s1_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("sbuffer_forward_s1_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
    CoverPointDef("ldout_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-REPLAY-03 | group=G-REPLAY | req=R-REPLAY-03 | scenarios=S-REPLAY-03-SPECIAL | observation=replay accept/priority, fast replay candidate/grant, specialMode kill and LQ suppression | sampling=RisingEdge(clock) direct pin bind | comparison=replay/fast-replay/special-mode checker"),
))

NEWLOADUNIT_KILL = CoverGroupDef("newloadunit_kill", (
    CoverPointDef("redirect_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("redirect_level", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("redirect_is_former", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("ldout_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("vldout_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("lqwrite_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("exception_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("rollback_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("cancel", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("tlb_req_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("dcache_s1_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("dcache_s2_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("sq_forward_s1_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("sbuffer_forward_s1_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
    CoverPointDef("uncache_forward_s1_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-KILL-01 | group=G-KILL | req=R-KILL-01 | scenarios=S-KILL-01-BASIC,S-KILL-01-NOMATCH,S-KILL-01-DELAY,S-KILL-01-KILLCOND | observation=redirect attributes, writeback/LQ/exception cancellation and kill outputs | sampling=RisingEdge(clock) direct pin bind | comparison=redirect kill checker"),
))

NEWLOADUNIT_TLB = CoverGroupDef("newloadunit_tlb", (
    CoverPointDef("tlb_resp_kind", {"none": Bin.values(0), "hit": Bin.values(1), "miss": Bin.values(2), "noquery": Bin.values(3)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("tlb_fault_kind", {"none": Bin.values(0), "pf": Bin.values(1), "af": Bin.values(2), "gpf": Bin.values(3)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    # basis: R-TLB-01/R-FWD-01 and the sampling strategy define pbmt 0/1/2 only;
    # encoding 3 is reserved and has no independent contract.
    CoverPointDef("tlb_pbmt", {"p0": Bin.values(0), "p1": Bin.values(1), "p2": Bin.values(2), "other": Bin.ignore(Bin.values(3))},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("tlb_hint_full", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    # paddr0 is observed on the LQ writeback path, paddr1 on the S1 dcache duplicate
    # outputs, bypass_paddr/pipein_paddr on the noQuery paths; none covers idle cycles.
    CoverPointDef("tlb_paddr_select", {"paddr0": Bin.values(0), "paddr1": Bin.values(1), "bypass_paddr": Bin.values(2), "pipein_paddr": Bin.values(3), "none": Bin.values(4)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("tlb_cause3", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("tlb_exception_vec", {"none": Bin.values(0), "vec13_pf": Bin.values(1), "vec5_af": Bin.values(2), "vec21_gpf": Bin.values(3)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("tlb_req_kill", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("tlb_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("lqwrite_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("dcache_s1_paddr_dup_lsu", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("dcache_s1_paddr_dup_dcache", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
    CoverPointDef("lqwrite_rep_tlb_full", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TLB-01 | group=G-TLB | req=R-TLB-01 | scenarios=S-TLB-01-HIT,S-TLB-01-MISS,S-TLB-01-FAULT,S-TLB-01-NOQUERY | observation=TLB hit/miss/fault/noQuery response classification and exported paddr/exception/hint fields | sampling=monitor snapshot at S1 TLB response and S3 writeback comparison path | comparison=TLB response/address/exception checker"),
))

NEWLOADUNIT_FWD = CoverGroupDef("newloadunit_fwd", (
    CoverPointDef("fwd_source", {"none": Bin.values(0), "sq": Bin.values(1), "sbuffer": Bin.values(2), "uncache": Bin.values(3), "mshr": Bin.values(4), "tld": Bin.values(5), "multiple": Bin.values(6)},
                  description="C-FWD-01 | group=G-FWD | req=R-FWD-01 | scenarios=S-FWD-01-CLASS,S-FWD-01-FORWARD,S-FWD-01-CAUSE,S-FWD-01-ROLLBACK | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("fwd_invalid_kind", {"none": Bin.values(0), "match_invalid": Bin.values(1), "forward_invalid": Bin.values(2), "data_invalid": Bin.values(3), "addr_invalid": Bin.values(4)},
                  description="C-FWD-01 | group=G-FWD | req=R-FWD-01 | scenarios=S-FWD-01-CLASS,S-FWD-01-FORWARD,S-FWD-01-CAUSE,S-FWD-01-ROLLBACK | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("fwd_nc_mmio_class", {"normal": Bin.values(0), "nc": Bin.values(1), "mmio": Bin.values(2), "pmp_unaccessible": Bin.values(3)},
                  description="C-FWD-01,C-UNCACHE-01 | group=G-FWD | req=R-FWD-01,R-UNCACHE-01 | scenarios=S-FWD-01-CLASS,S-FWD-01-FORWARD,S-FWD-01-CAUSE,S-FWD-01-ROLLBACK,S-UNCACHE-01-NC,S-UNCACHE-01-MMIO | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    # basis: OBS-6/R-FWD-01: LQ cause is one-hot and the RTL encoder never sets bit 12
    # (cause_12 unreachable); multi-hot (other) violates the one-hot contract.
    CoverPointDef("fwd_cause", {"none": Bin.values(0), "cause_0": Bin.values(1), "cause_1": Bin.values(2), "cause_2": Bin.values(3), "cause_3": Bin.values(4), "cause_4": Bin.values(5), "cause_5": Bin.values(6), "cause_6": Bin.values(7), "cause_8": Bin.values(8), "cause_9": Bin.values(9), "cause_10": Bin.values(10), "cause_11": Bin.values(11), "cause_12": Bin.ignore(Bin.values(12)), "other": Bin.illegal(Bin.values(13))},
                  description="C-FWD-01 | group=G-FWD | req=R-FWD-01 | scenarios=S-FWD-01-CLASS,S-FWD-01-FORWARD,S-FWD-01-CAUSE,S-FWD-01-ROLLBACK | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("fwd_rollback_level", {"none": Bin.values(0), "level0": Bin.values(1), "level1": Bin.values(2)},
                  description="C-FWD-01 | group=G-FWD | req=R-FWD-01 | scenarios=S-FWD-01-CLASS,S-FWD-01-FORWARD,S-FWD-01-CAUSE,S-FWD-01-ROLLBACK | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("fwd_rar_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-FWD-01,C-NUKE-01 | group=G-FWD | req=R-FWD-01,R-NUKE-01 | scenarios=S-FWD-01-CLASS,S-FWD-01-FORWARD,S-FWD-01-CAUSE,S-FWD-01-ROLLBACK,S-NUKE-01-QUERY | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("fwd_raw_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-FWD-01,C-NUKE-01 | group=G-FWD | req=R-FWD-01,R-NUKE-01 | scenarios=S-FWD-01-CLASS,S-FWD-01-FORWARD,S-FWD-01-CAUSE,S-FWD-01-ROLLBACK,S-NUKE-01-QUERY | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("uncache_replay_kind", {"none": Bin.values(0), "nc": Bin.values(1), "mmio": Bin.values(2)},
                  description="C-UNCACHE-01 | group=G-FWD | req=R-UNCACHE-01 | scenarios=S-UNCACHE-01-NC,S-UNCACHE-01-MMIO | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("uncache_bypass_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-UNCACHE-01 | group=G-FWD | req=R-UNCACHE-01 | scenarios=S-UNCACHE-01-NC,S-UNCACHE-01-MMIO | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("uncache_nderr_derr", {"none": Bin.values(0), "nderr": Bin.values(1), "derr": Bin.values(2), "both": Bin.values(3)},
                  description="C-UNCACHE-01 | group=G-FWD | req=R-UNCACHE-01 | scenarios=S-UNCACHE-01-NC,S-UNCACHE-01-MMIO | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("uncache_pmp_mmio", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-UNCACHE-01 | group=G-FWD | req=R-UNCACHE-01 | scenarios=S-UNCACHE-01-NC,S-UNCACHE-01-MMIO | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("uncache_debug_is_ncio", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-UNCACHE-01 | group=G-FWD | req=R-UNCACHE-01 | scenarios=S-UNCACHE-01-NC,S-UNCACHE-01-MMIO | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
    CoverPointDef("uncache_debug_is_mmio", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-UNCACHE-01 | group=G-FWD | req=R-UNCACHE-01 | scenarios=S-UNCACHE-01-NC,S-UNCACHE-01-MMIO | observation=S2 forward source/valid, invalid kind, NC/MMIO class, cause encoding, rollback and uncache bypass | sampling=monitor snapshot at S2 forward/classification and S3 writeback comparison path | comparison=forward/classification/cause/uncache checker"),
))

NEWLOADUNIT_VEC = CoverGroupDef("newloadunit_vec", (
    CoverPointDef("vec_wen_in", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-VEC-01 | group=G-VEC | req=R-VEC-01 | scenarios=S-VEC-01 | observation=vector load enable flags and exported vldout/v0Rf/vldS3WakeUp writeback outputs | sampling=RisingEdge(clock) direct pin bind | comparison=vector writeback checker"),
    CoverPointDef("v0_wen_in", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-VEC-01 | group=G-VEC | req=R-VEC-01 | scenarios=S-VEC-01 | observation=vector load enable flags and exported vldout/v0Rf/vldS3WakeUp writeback outputs | sampling=RisingEdge(clock) direct pin bind | comparison=vector writeback checker"),
    CoverPointDef("vldout_rob_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-VEC-01 | group=G-VEC | req=R-VEC-01 | scenarios=S-VEC-01 | observation=vector load enable flags and exported vldout/v0Rf/vldS3WakeUp writeback outputs | sampling=RisingEdge(clock) direct pin bind | comparison=vector writeback checker"),
    CoverPointDef("vldout_to_vecrf_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-VEC-01 | group=G-VEC | req=R-VEC-01 | scenarios=S-VEC-01 | observation=vector load enable flags and exported vldout/v0Rf/vldS3WakeUp writeback outputs | sampling=RisingEdge(clock) direct pin bind | comparison=vector writeback checker"),
    CoverPointDef("vldout_to_v0rf_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-VEC-01 | group=G-VEC | req=R-VEC-01 | scenarios=S-VEC-01 | observation=vector load enable flags and exported vldout/v0Rf/vldS3WakeUp writeback outputs | sampling=RisingEdge(clock) direct pin bind | comparison=vector writeback checker"),
    CoverPointDef("vlds3_wakeup_wen", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-VEC-01 | group=G-VEC | req=R-VEC-01 | scenarios=S-VEC-01 | observation=vector load enable flags and exported vldout/v0Rf/vldS3WakeUp writeback outputs | sampling=RisingEdge(clock) direct pin bind | comparison=vector writeback checker"),
    CoverPointDef("ldout_to_rob_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-VEC-01 | group=G-VEC | req=R-VEC-01 | scenarios=S-VEC-01 | observation=vector load enable flags and exported vldout/v0Rf/vldS3WakeUp writeback outputs | sampling=RisingEdge(clock) direct pin bind | comparison=vector writeback checker"),
))

NEWLOADUNIT_TRIG = CoverGroupDef("newloadunit_trig", (
    CoverPointDef("trig_enable_0", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("trig_enable_1", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("trig_enable_2", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("trig_enable_3", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("trig_debug_mode", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("trig_bp_exp", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    # basis: MemTrigger.sv:143-155 emits only 1/A/F and noQuery forces F (R-TRIG-01);
    # triggerAction 0 is never produced by the current RTL, so action_0 is unreachable.
    CoverPointDef("ldout_trigger", {"action_0": Bin.ignore(Bin.values(0)), "action_1": Bin.values(1), "action_a": Bin.values(10), "action_noquery_f": Bin.values(15)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    # basis: same as ldout_trigger (MemTrigger outputs only 1/A/F).
    CoverPointDef("vldout_trigger", {"action_0": Bin.ignore(Bin.values(0)), "action_1": Bin.values(1), "action_a": Bin.values(10), "action_noquery_f": Bin.values(15)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("ldout_exc3", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("vldout_exc3", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("lqwrite_exc3", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
    CoverPointDef("swinstr_prefetch_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-TRIG-01 | group=G-TRIG | req=R-TRIG-01 | scenarios=S-TRIG-01-MATCH,S-TRIG-01-NOQUERY,S-TRIG-01-ISVEC | observation=CSR trigger configuration, ldout/vldout trigger actions and exceptionVec_3(bp) outputs | sampling=RisingEdge(clock) direct pin bind | comparison=trigger matching and bp exception checker"),
))

NEWLOADUNIT_NUKE = CoverGroupDef("newloadunit_nuke", (
    CoverPointDef("rar_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01,C-NUKE-02 | group=G-NUKE | req=R-NUKE-01,R-NUKE-02 | scenarios=S-NUKE-01-QUERY,S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("raw_req_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01,C-NUKE-02 | group=G-NUKE | req=R-NUKE-01,R-NUKE-02 | scenarios=S-NUKE-01-QUERY,S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("rar_resp_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("rar_resp_nuke", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("rollback_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("rollback_level", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("rar_revoke_last", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("rar_revoke_last_last", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("raw_revoke_last", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("raw_revoke_last_last", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("ldld_vio_check_enable", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-01 | group=G-NUKE | req=R-NUKE-01 | scenarios=S-NUKE-01-QUERY | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("sta0_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-02 | group=G-NUKE | req=R-NUKE-02 | scenarios=S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("sta1_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-02 | group=G-NUKE | req=R-NUKE-02 | scenarios=S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("sta_s2head0_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-02 | group=G-NUKE | req=R-NUKE-02 | scenarios=S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("sta_s2head1_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-02 | group=G-NUKE | req=R-NUKE-02 | scenarios=S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("sta0_match_type", {"match_0": Bin.values(0), "match_1": Bin.values(1), "match_2": Bin.values(2), "match_3": Bin.values(3)},
                  description="C-NUKE-02 | group=G-NUKE | req=R-NUKE-02 | scenarios=S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("lqwrite_cause11", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-02 | group=G-NUKE | req=R-NUKE-02 | scenarios=S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
    CoverPointDef("lqwrite_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-NUKE-02 | group=G-NUKE | req=R-NUKE-02 | scenarios=S-NUKE-02-STA | observation=RAR/RAW nuke query/response/revoke, rollback, StoreUnit nuke request matching and cause_11 | sampling=RisingEdge(clock) direct pin bind | comparison=nuke/rollback/revoke checker"),
))

NEWLOADUNIT_PERF = CoverGroupDef("newloadunit_perf", (
    # basis: R-S0-01 Arbiter7 rewrites lane entrance to 0x01/0x02/0x08/0x40 (or |0x04),
    # so entrance[5] (0x20) and both are unreachable at the top-level port surface;
    # entrance6 is reachable via ldin lane 0x40.
    CoverPointDef("perf_entrance_kind", {"none": Bin.values(0), "entrance5": Bin.ignore(Bin.values(1)), "entrance6": Bin.values(2), "both": Bin.ignore(Bin.values(3))},
                  description="C-PERF-01 | group=G-PERF | req=R-PERF-01 | scenarios=S-PERF-01-TRAIN,S-PERF-01-SWINSTR,S-PERF-01-PERF | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    CoverPointDef("perf_hint_s1", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-PERF-01 | group=G-PERF | req=R-PERF-01 | scenarios=S-PERF-01-TRAIN,S-PERF-01-SWINSTR,S-PERF-01-PERF | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    CoverPointDef("perf_hint_s2", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-PERF-01 | group=G-PERF | req=R-PERF-01 | scenarios=S-PERF-01-TRAIN,S-PERF-01-SWINSTR,S-PERF-01-PERF | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    CoverPointDef("perf_train_valid", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-PERF-01 | group=G-PERF | req=R-PERF-01 | scenarios=S-PERF-01-TRAIN,S-PERF-01-SWINSTR,S-PERF-01-PERF | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    # basis: ldin forces pftType[1]=1 (isHwPrefetch=0) and replay/fast lanes lack
    # entrance[5/6] (prefetchTrain_valid=0); prefetchTrain_valid&isHwPrefetch is
    # unreachable at the exported port surface (open OBS-1/OBS-13 residual).
    CoverPointDef("perf_train_is_hw", {"low": Bin.values(0), "high": Bin.ignore(Bin.values(1))},
                  description="C-PERF-01 | group=G-PERF | req=R-PERF-01 | scenarios=S-PERF-01-TRAIN,S-PERF-01-SWINSTR,S-PERF-01-PERF | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    CoverPointDef("perf_swinstr_prefetch", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-PERF-01,C-PREFETCH-01 | group=G-PERF | req=R-PERF-01,R-PREFETCH-01 | scenarios=S-PERF-01-TRAIN,S-PERF-01-SWINSTR,S-PERF-01-PERF,S-PREFETCH-01-HW,S-PREFETCH-01-SW | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    # basis: perf7 (S2 pipeIn_valid&isHwPrefetch&~kill&cause_6) is structurally
    # unreachable because cause_6 needs troubleMaker containing ~instrType[2] while
    # isHwPrefetch needs instrType[2]=1; historical LSU-HWPF-MISS-001 remains open.
    CoverPointDef("perf_counter_event", {"none": Bin.values(0), "perf0": Bin.values(1), "perf1": Bin.values(2), "perf2": Bin.values(3), "perf3": Bin.values(4), "perf4": Bin.values(5), "perf5": Bin.values(6), "perf6": Bin.values(7), "perf7": Bin.ignore(Bin.values(8))},
                  description="C-PERF-01 | group=G-PERF | req=R-PERF-01 | scenarios=S-PERF-01-TRAIN,S-PERF-01-SWINSTR,S-PERF-01-PERF | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    # basis: hw_prefetch is defined as prefetchTrain_valid&isHwPrefetch, which is
    # unreachable at the top-level port surface (see perf_train_is_hw basis).
    CoverPointDef("prefetch_kind", {"none": Bin.values(0), "hw_prefetch": Bin.ignore(Bin.values(1)), "sw_prefetch": Bin.values(2)},
                  description="C-PREFETCH-01 | group=G-PERF | req=R-PREFETCH-01 | scenarios=S-PREFETCH-01-HW,S-PREFETCH-01-SW | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    CoverPointDef("prefetch_pft_coh", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-PREFETCH-01 | group=G-PERF | req=R-PREFETCH-01 | scenarios=S-PREFETCH-01-HW,S-PREFETCH-01-SW | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
    CoverPointDef("prefetch_writeback_suppressed", {"low": Bin.values(0), "high": Bin.values(1)},
                  description="C-PREFETCH-01 | group=G-PERF | req=R-PREFETCH-01 | scenarios=S-PREFETCH-01-HW,S-PREFETCH-01-SW | observation=prefetch training hints/valid, software prefetch classification and 8 perf counters | sampling=monitor snapshot at S1/S2/parent prefetch-training and performance-counter comparison path | comparison=prefetch-training/prefetch-classification/performance-counter checker"),
))

NEWLOADUNIT_OBS = CoverGroupDef("newloadunit_obs", (
    # basis: R-OBS-01 basis=open; OBS-1..13 have no provider/consumer closing basis in
    # the provided inputs, so closed_with_basis cannot be claimed (unresolved is current).
    CoverPointDef("obs_audit_status", {"unresolved": Bin.values(0), "closed_with_basis": Bin.ignore(Bin.values(1))},
                  description="C-OBS-01 | group=G-OBS | req=R-OBS-01 | scenarios=S-OBS-01-STATIC | observation=static observation-precision audit of exported widths, unexported fields, unused cause bits and internal-only signals | sampling=static self-check snapshot at audit completion | comparison=static observation-precision checker"),
    CoverPointDef("obs_exported_width", {"exception_vec_10b": Bin.values(1), "v0rf_64b": Bin.values(2), "vlds3wakeup_7b": Bin.values(3)},
                  description="C-OBS-01 | group=G-OBS | req=R-OBS-01 | scenarios=S-OBS-01-STATIC | observation=static observation-precision audit of exported widths, unexported fields, unused cause bits and internal-only signals | sampling=static self-check snapshot at audit completion | comparison=static observation-precision checker"),
    # basis: C-PORT-02 diff is exactly these 8 unexported fields; other is a mismatch catch-all.
    CoverPointDef("obs_unexported_field", {"other": Bin.ignore(Bin.values(0)), "prefetchReq": Bin.values(1), "debugInfo": Bin.values(2), "topDownInfo": Bin.values(3), "perfRobHeadPtr": Bin.values(4), "perfLqHeadPtr": Bin.values(5), "perfLqFull": Bin.values(6), "perfMdpAddr": Bin.values(7), "sourceExecuteFailRobHead": Bin.values(8)},
                  description="C-OBS-01 | group=G-OBS | req=R-OBS-01 | scenarios=S-OBS-01-STATIC | observation=static observation-precision audit of exported widths, unexported fields, unused cause bits and internal-only signals | sampling=static self-check snapshot at audit completion | comparison=static observation-precision checker"),
    CoverPointDef("obs_cause_unused", {"bit7_zero": Bin.values(7), "bit12_zero": Bin.values(12)},
                  description="C-OBS-01 | group=G-OBS | req=R-OBS-01 | scenarios=S-OBS-01-STATIC | observation=static observation-precision audit of exported widths, unexported fields, unused cause bits and internal-only signals | sampling=static self-check snapshot at audit completion | comparison=static observation-precision checker"),
    # basis: OBS-13 static audit lists exactly these 7 internal-only signals; other is a catch-all.
    CoverPointDef("obs_internal_only", {"other": Bin.ignore(Bin.values(0)), "align": Bin.values(1), "unalignHead": Bin.values(2), "pbmt": Bin.values(3), "tlbAccessResult": Bin.values(4), "troubleMaker": Bin.values(5), "shouldFastReplay": Bin.values(6), "pipeOutValid": Bin.values(7)},
                  description="C-OBS-01 | group=G-OBS | req=R-OBS-01 | scenarios=S-OBS-01-STATIC | observation=static observation-precision audit of exported widths, unexported fields, unused cause bits and internal-only signals | sampling=static self-check snapshot at audit completion | comparison=static observation-precision checker"),
))

GROUP_DEFS = {
    "G-RST": NEWLOADUNIT_RST,
    "G-PORT": NEWLOADUNIT_PORT,
    "G-S0": NEWLOADUNIT_S0,
    "G-WB": NEWLOADUNIT_WB,
    "G-TAIL": NEWLOADUNIT_TAIL,
    "G-REPLAY": NEWLOADUNIT_REPLAY,
    "G-KILL": NEWLOADUNIT_KILL,
    "G-TLB": NEWLOADUNIT_TLB,
    "G-FWD": NEWLOADUNIT_FWD,
    "G-VEC": NEWLOADUNIT_VEC,
    "G-TRIG": NEWLOADUNIT_TRIG,
    "G-NUKE": NEWLOADUNIT_NUKE,
    "G-PERF": NEWLOADUNIT_PERF,
    "G-OBS": NEWLOADUNIT_OBS,
}

COVERAGE_GROUPS = tuple(GROUP_DEFS.values())

INSTANCE_NAMES = {
    "G-RST": "NewLoadUnit.G_RST",
    "G-PORT": "NewLoadUnit.G_PORT",
    "G-S0": "NewLoadUnit.G_S0",
    "G-WB": "NewLoadUnit.G_WB",
    "G-TAIL": "NewLoadUnit.G_TAIL",
    "G-REPLAY": "NewLoadUnit.G_REPLAY",
    "G-KILL": "NewLoadUnit.G_KILL",
    "G-TLB": "NewLoadUnit.G_TLB",
    "G-FWD": "NewLoadUnit.G_FWD",
    "G-VEC": "NewLoadUnit.G_VEC",
    "G-TRIG": "NewLoadUnit.G_TRIG",
    "G-NUKE": "NewLoadUnit.G_NUKE",
    "G-PERF": "NewLoadUnit.G_PERF",
    "G-OBS": "NewLoadUnit.G_OBS",
}

# Direct-pin bindings: field name used by the cover point -> real DUT pin name.
DIRECT_PIN_FIELDS = {
    "G-RST": {
        "reset_level": "reset",
        "ldout_valid": "io_ldout_toRob_valid",
        "vldout_valid": "io_vldout_toRob_valid",
        "lqwrite_valid": "io_lqWrite_valid",
        "exception_valid": "io_exceptionInfo_valid",
        "rollback_valid": "io_rollback_valid",
        "cancel": "io_cancel",
        "prefetch_train_valid": "io_prefetchTrain_valid",
        "ldin_ready": "io_ldin_ready",
        "replay_ready": "io_replay_ready",
        "tlb_req_valid": "io_tlb_req_valid",
        "dcache_req_valid": "io_dcache_req_valid",
        "wakeup_valid": "io_wakeup_valid",
        "int_rf_valid": "io_ldout_toIntRf_valid",
        "fp_rf_valid": "io_ldout_toFpRf_valid",
        "vec_rf_valid": "io_vldout_toVecRf_valid",
        "v0_rf_valid": "io_vldout_toV0Rf_valid",
        "vlds3_wakeup_wen": "io_vldS3WakeUp_wen",
    },
    "G-S0": {
        "ldin_valid": "io_ldin_valid",
        "ldin_ready": "io_ldin_ready",
        "replay_valid": "io_replay_valid",
        "replay_ready": "io_replay_ready",
        "dcache_req_ready": "io_dcache_req_ready",
        "tlb_req_valid": "io_tlb_req_valid",
        "dcache_req_valid": "io_dcache_req_valid",
        "wakeup_valid": "io_wakeup_valid",
        "lrqalloc_valid": "io_lrqAlloc_valid",
        "is128_req": "io_dcache_is128Req",
        "sq_forward_valid": "io_sqForward_s0Req_valid",
        "sbuffer_forward_valid": "io_sbufferForward_s0Req_valid",
        "uncache_forward_valid": "io_uncacheForward_s0Req_valid",
        "mshr_forward_valid": "io_mshrForward_s0Req_valid",
        "tld0_forward_valid": "io_tldForward_0_s0Req_valid",
        "tld1_forward_valid": "io_tldForward_1_s0Req_valid",
        "uncache_bypass_valid": "io_uncacheBypass_s0Req_valid",
    },
    "G-REPLAY": {
        "replay_valid": "io_replay_valid",
        "replay_ready": "io_replay_ready",
        "ldin_ready": "io_ldin_ready",
        "special_mode": "io_specialMode",
        "lq_head_flag": "io_lqHeadPtr_flag",
        "rr_candidate": "io_rrBankConflictFastReplay_candidate",
        "rr_grant": "io_rrBankConflictFastReplay_grant",
        "lqwrite_valid": "io_lqWrite_valid",
        "ldout_valid": "io_ldout_toRob_valid",
        "dcache_s1_kill": "io_dcache_s1_kill",
        "tlb_req_kill": "io_tlb_req_kill",
        "sq_forward_s1_kill": "io_sqForward_s1Kill",
        "sbuffer_forward_s1_kill": "io_sbufferForward_s1Kill",
        "lqwrite_cause3": "io_lqWrite_bits_rep_info_cause_3",
        "lqwrite_special": "io_lqWrite_bits_specialModeRequest",
        "lqwrite_is_replay": "io_lqWrite_bits_isLoadReplay",
    },
    "G-KILL": {
        "redirect_valid": "io_redirect_valid",
        "redirect_level": "io_redirect_bits_level",
        "redirect_is_former": "io_redirect_bits_robIdx_isFormer",
        "ldout_valid": "io_ldout_toRob_valid",
        "vldout_valid": "io_vldout_toRob_valid",
        "lqwrite_valid": "io_lqWrite_valid",
        "exception_valid": "io_exceptionInfo_valid",
        "rollback_valid": "io_rollback_valid",
        "cancel": "io_cancel",
        "tlb_req_kill": "io_tlb_req_kill",
        "dcache_s1_kill": "io_dcache_s1_kill",
        "dcache_s2_kill": "io_dcache_s2_kill",
        "sq_forward_s1_kill": "io_sqForward_s1Kill",
        "sbuffer_forward_s1_kill": "io_sbufferForward_s1Kill",
        "uncache_forward_s1_kill": "io_uncacheForward_s1Kill",
    },
    "G-VEC": {
        "vec_wen_in": "io_ldin_bits_vecWen",
        "v0_wen_in": "io_ldin_bits_v0Wen",
        "vldout_rob_valid": "io_vldout_toRob_valid",
        "vldout_to_vecrf_valid": "io_vldout_toVecRf_valid",
        "vldout_to_v0rf_valid": "io_vldout_toV0Rf_valid",
        "vlds3_wakeup_wen": "io_vldS3WakeUp_wen",
        "ldout_to_rob_valid": "io_ldout_toRob_valid",
    },
    "G-TRIG": {
        "trig_enable_0": "io_csrTrigger_tEnableVec_0",
        "trig_enable_1": "io_csrTrigger_tEnableVec_1",
        "trig_enable_2": "io_csrTrigger_tEnableVec_2",
        "trig_enable_3": "io_csrTrigger_tEnableVec_3",
        "trig_debug_mode": "io_csrTrigger_debugMode",
        "trig_bp_exp": "io_csrTrigger_triggerCanRaiseBpExp",
        "ldout_trigger": "io_ldout_toRob_bits_trigger",
        "vldout_trigger": "io_vldout_toRob_bits_trigger",
        "ldout_exc3": "io_ldout_toRob_bits_exceptionVec_3",
        "vldout_exc3": "io_vldout_toRob_bits_exceptionVec_3",
        "lqwrite_exc3": "io_lqWrite_bits_uop_exceptionVec_3",
        "swinstr_prefetch_valid": "io_swInstrPrefetch_valid",
    },
    "G-NUKE": {
        "rar_req_valid": "io_rarNukeQuery_req_valid",
        "raw_req_valid": "io_rawNukeQuery_req_valid",
        "rar_resp_valid": "io_rarNukeQuery_resp_valid",
        "rar_resp_nuke": "io_rarNukeQuery_resp_bits_nuke",
        "rollback_valid": "io_rollback_valid",
        "rollback_level": "io_rollback_bits_level",
        "rar_revoke_last": "io_rarNukeQuery_revokeLastCycle",
        "rar_revoke_last_last": "io_rarNukeQuery_revokeLastLastCycle",
        "raw_revoke_last": "io_rawNukeQuery_revokeLastCycle",
        "raw_revoke_last_last": "io_rawNukeQuery_revokeLastLastCycle",
        "lqwrite_cause11": "io_lqWrite_bits_rep_info_cause_11",
        "lqwrite_valid": "io_lqWrite_valid",
        "sta0_valid": "io_staNukeQueryReq_0_valid",
        "sta1_valid": "io_staNukeQueryReq_1_valid",
        "sta_s2head0_valid": "io_staS2HeadNukeQueryReq_0_valid",
        "sta_s2head1_valid": "io_staS2HeadNukeQueryReq_1_valid",
        "sta0_match_type": "io_staNukeQueryReq_0_bits_matchType",
        "ldld_vio_check_enable": "io_csrCtrl_ldldVioCheckEnable",
    },
}

# Snapshot-sampled groups: exact fields the monitor/checker must supply after comparison.
SNAPSHOT_FIELD_NAMES = {
    "G-PORT": (
        "port_audit_status",
        "port_output_count",
        "scala_sv_diff_count",
        "response_phase",
        "tld_forward_valid_count",
        "producer_domain",
    ),
    "G-WB": (
        "wb_kind",
        "wb_ldout_valid",
        "wb_vldout_valid",
        "wb_lqwrite_valid",
        "wb_exception_valid",
        "wb_cancel",
        "wb_intrf_valid",
        "wb_fprf_valid",
        "wb_merge_source",
        "wb_ext_kind",
        "wb_dcache_error",
        "wb_cache_error_enable",
        "wb_exception_vec_subset",
    ),
    "G-TAIL": (
        "tail_cross_boundary",
        "tail_merge_state",
        "tail_writeback_count",
        "tail_lq_write_count",
        "tail_rep_info",
        "tail_cancel",
        "tail_ldin_ready",
        "tail_replay_ready",
    ),
    "G-TLB": (
        "tlb_resp_kind",
        "tlb_fault_kind",
        "tlb_pbmt",
        "tlb_hint_full",
        "tlb_paddr_select",
        "tlb_cause3",
        "tlb_exception_vec",
        "tlb_req_kill",
        "tlb_req_valid",
        "lqwrite_valid",
        "dcache_s1_paddr_dup_lsu",
        "dcache_s1_paddr_dup_dcache",
        "lqwrite_rep_tlb_full",
    ),
    "G-FWD": (
        "fwd_source",
        "fwd_invalid_kind",
        "fwd_nc_mmio_class",
        "fwd_cause",
        "fwd_rollback_level",
        "fwd_rar_req_valid",
        "fwd_raw_req_valid",
        "uncache_replay_kind",
        "uncache_bypass_valid",
        "uncache_nderr_derr",
        "uncache_pmp_mmio",
        "uncache_debug_is_ncio",
        "uncache_debug_is_mmio",
    ),
    "G-PERF": (
        "perf_entrance_kind",
        "perf_hint_s1",
        "perf_hint_s2",
        "perf_train_valid",
        "perf_train_is_hw",
        "perf_swinstr_prefetch",
        "perf_counter_event",
        "prefetch_kind",
        "prefetch_pft_coh",
        "prefetch_writeback_suppressed",
    ),
    "G-OBS": (
        "obs_audit_status",
        "obs_exported_width",
        "obs_unexported_field",
        "obs_cause_unused",
        "obs_internal_only",
    ),
}

CHECKPOINT_COVERAGE = {
    "C-RST-01": {
        "group": "G-RST",
        "requirement": "R-RST-01",
        "scenarios": ("S-RST-01-POR", "S-RST-01-INFLIGHT",),
        "cover_points": ("reset_level", "ldout_valid", "vldout_valid", "lqwrite_valid", "exception_valid", "rollback_valid", "cancel", "prefetch_train_valid", "vec_rf_valid", "v0_rf_valid", "vlds3_wakeup_wen",),
    },
    "C-RST-02": {
        "group": "G-RST",
        "requirement": "R-RST-02",
        "scenarios": ("S-RST-02-PIPE",),
        "cover_points": ("ldin_ready", "replay_ready", "tlb_req_valid", "dcache_req_valid", "wakeup_valid", "int_rf_valid", "fp_rf_valid",),
    },
    "C-PORT-01": {
        "group": "G-PORT",
        "requirement": "R-PORT-01",
        "scenarios": ("S-PORT-01-STATIC",),
        "cover_points": ("port_audit_status", "port_output_count",),
    },
    "C-PORT-02": {
        "group": "G-PORT",
        "requirement": "R-PORT-02",
        "scenarios": ("S-PORT-02-DIFF",),
        "cover_points": ("scala_sv_diff_count",),
    },
    "C-PORT-03": {
        "group": "G-PORT",
        "requirement": "R-PORT-03",
        "scenarios": ("S-PORT-03-LEGAL",),
        "cover_points": ("response_phase", "tld_forward_valid_count", "producer_domain",),
    },
    "C-S0-01": {
        "group": "G-S0",
        "requirement": "R-S0-01",
        "scenarios": ("S-S0-01-ARB", "S-S0-01-LOPRIO", "S-S0-01-BACKPRESSURE",),
        "cover_points": ("ldin_valid", "ldin_ready", "replay_valid", "replay_ready", "dcache_req_ready",),
    },
    "C-S0-02": {
        "group": "G-S0",
        "requirement": "R-S0-02",
        "scenarios": ("S-S0-02-ADDR",),
        "cover_points": ("is128_req",),
    },
    "C-S0-03": {
        "group": "G-S0",
        "requirement": "R-S0-03",
        "scenarios": ("S-S0-03-REQ",),
        "cover_points": ("tlb_req_valid", "dcache_req_valid", "wakeup_valid", "lrqalloc_valid", "sq_forward_valid", "sbuffer_forward_valid", "uncache_forward_valid", "mshr_forward_valid", "tld0_forward_valid", "tld1_forward_valid", "uncache_bypass_valid",),
    },
    "C-WB-01": {
        "group": "G-WB",
        "requirement": "R-WB-01",
        "scenarios": ("S-WB-01-SCALAR", "S-WB-01-FP", "S-WB-01-EXC", "S-WB-01-WAKEUP",),
        "cover_points": ("wb_kind", "wb_ldout_valid", "wb_vldout_valid", "wb_lqwrite_valid", "wb_exception_valid", "wb_cancel", "wb_intrf_valid", "wb_fprf_valid",),
    },
    "C-WB-02": {
        "group": "G-WB",
        "requirement": "R-WB-02",
        "scenarios": ("S-WB-02-MERGE", "S-WB-02-EXT",),
        "cover_points": ("wb_merge_source", "wb_ext_kind",),
    },
    "C-WB-03": {
        "group": "G-WB",
        "requirement": "R-WB-03",
        "scenarios": ("S-WB-03-DCERR",),
        "cover_points": ("wb_dcache_error", "wb_cache_error_enable", "wb_exception_vec_subset",),
    },
    "C-TAIL-01": {
        "group": "G-TAIL",
        "requirement": "R-TAIL-01",
        "scenarios": ("S-TAIL-01",),
        "cover_points": ("tail_cross_boundary", "tail_merge_state", "tail_writeback_count", "tail_lq_write_count", "tail_rep_info", "tail_cancel", "tail_ldin_ready", "tail_replay_ready",),
    },
    "C-REPLAY-01": {
        "group": "G-REPLAY",
        "requirement": "R-REPLAY-01",
        "scenarios": ("S-REPLAY-01-HIPRIO", "S-REPLAY-01-LOPRIO",),
        "cover_points": ("replay_valid", "replay_ready", "ldin_ready", "lqwrite_is_replay",),
    },
    "C-REPLAY-02": {
        "group": "G-REPLAY",
        "requirement": "R-REPLAY-02",
        "scenarios": ("S-REPLAY-02-FAST",),
        "cover_points": ("rr_candidate", "rr_grant", "lqwrite_valid",),
    },
    "C-REPLAY-03": {
        "group": "G-REPLAY",
        "requirement": "R-REPLAY-03",
        "scenarios": ("S-REPLAY-03-SPECIAL",),
        "cover_points": ("special_mode", "lq_head_flag", "lqwrite_cause3", "lqwrite_special", "dcache_s1_kill", "tlb_req_kill", "sq_forward_s1_kill", "sbuffer_forward_s1_kill", "ldout_valid",),
    },
    "C-KILL-01": {
        "group": "G-KILL",
        "requirement": "R-KILL-01",
        "scenarios": ("S-KILL-01-BASIC", "S-KILL-01-NOMATCH", "S-KILL-01-DELAY", "S-KILL-01-KILLCOND",),
        "cover_points": ("redirect_valid", "redirect_level", "redirect_is_former", "ldout_valid", "vldout_valid", "lqwrite_valid", "exception_valid", "rollback_valid", "cancel", "tlb_req_kill", "dcache_s1_kill", "dcache_s2_kill", "sq_forward_s1_kill", "sbuffer_forward_s1_kill", "uncache_forward_s1_kill",),
    },
    "C-TLB-01": {
        "group": "G-TLB",
        "requirement": "R-TLB-01",
        "scenarios": ("S-TLB-01-HIT", "S-TLB-01-MISS", "S-TLB-01-FAULT", "S-TLB-01-NOQUERY",),
        "cover_points": ("tlb_resp_kind", "tlb_fault_kind", "tlb_pbmt", "tlb_hint_full", "tlb_paddr_select", "tlb_cause3", "tlb_exception_vec", "tlb_req_kill", "tlb_req_valid", "lqwrite_valid", "dcache_s1_paddr_dup_lsu", "dcache_s1_paddr_dup_dcache", "lqwrite_rep_tlb_full",),
    },
    "C-FWD-01": {
        "group": "G-FWD",
        "requirement": "R-FWD-01",
        "scenarios": ("S-FWD-01-CLASS", "S-FWD-01-FORWARD", "S-FWD-01-CAUSE", "S-FWD-01-ROLLBACK",),
        "cover_points": ("fwd_source", "fwd_invalid_kind", "fwd_nc_mmio_class", "fwd_cause", "fwd_rollback_level", "fwd_rar_req_valid", "fwd_raw_req_valid",),
    },
    "C-UNCACHE-01": {
        "group": "G-FWD",
        "requirement": "R-UNCACHE-01",
        "scenarios": ("S-UNCACHE-01-NC", "S-UNCACHE-01-MMIO",),
        "cover_points": ("fwd_nc_mmio_class", "uncache_replay_kind", "uncache_bypass_valid", "uncache_nderr_derr", "uncache_pmp_mmio", "uncache_debug_is_ncio", "uncache_debug_is_mmio",),
    },
    "C-VEC-01": {
        "group": "G-VEC",
        "requirement": "R-VEC-01",
        "scenarios": ("S-VEC-01",),
        "cover_points": ("vec_wen_in", "v0_wen_in", "vldout_rob_valid", "vldout_to_vecrf_valid", "vldout_to_v0rf_valid", "vlds3_wakeup_wen", "ldout_to_rob_valid",),
    },
    "C-TRIG-01": {
        "group": "G-TRIG",
        "requirement": "R-TRIG-01",
        "scenarios": ("S-TRIG-01-MATCH", "S-TRIG-01-NOQUERY", "S-TRIG-01-ISVEC",),
        "cover_points": ("trig_enable_0", "trig_enable_1", "trig_enable_2", "trig_enable_3", "trig_debug_mode", "trig_bp_exp", "ldout_trigger", "vldout_trigger", "ldout_exc3", "vldout_exc3", "lqwrite_exc3", "swinstr_prefetch_valid",),
    },
    "C-NUKE-01": {
        "group": "G-NUKE",
        "requirement": "R-NUKE-01",
        "scenarios": ("S-NUKE-01-QUERY",),
        "cover_points": ("rar_req_valid", "raw_req_valid", "rar_resp_valid", "rar_resp_nuke", "rollback_valid", "rollback_level", "rar_revoke_last", "rar_revoke_last_last", "raw_revoke_last", "raw_revoke_last_last", "ldld_vio_check_enable",),
    },
    "C-NUKE-02": {
        "group": "G-NUKE",
        "requirement": "R-NUKE-02",
        "scenarios": ("S-NUKE-02-STA",),
        "cover_points": ("rar_req_valid", "raw_req_valid", "sta0_valid", "sta1_valid", "sta_s2head0_valid", "sta_s2head1_valid", "sta0_match_type", "lqwrite_cause11", "lqwrite_valid",),
    },
    "C-PERF-01": {
        "group": "G-PERF",
        "requirement": "R-PERF-01",
        "scenarios": ("S-PERF-01-TRAIN", "S-PERF-01-SWINSTR", "S-PERF-01-PERF",),
        "cover_points": ("perf_entrance_kind", "perf_hint_s1", "perf_hint_s2", "perf_train_valid", "perf_train_is_hw", "perf_swinstr_prefetch", "perf_counter_event",),
    },
    "C-PREFETCH-01": {
        "group": "G-PERF",
        "requirement": "R-PREFETCH-01",
        "scenarios": ("S-PREFETCH-01-HW", "S-PREFETCH-01-SW",),
        "cover_points": ("perf_swinstr_prefetch", "prefetch_kind", "prefetch_pft_coh", "prefetch_writeback_suppressed",),
    },
    "C-OBS-01": {
        "group": "G-OBS",
        "requirement": "R-OBS-01",
        "scenarios": ("S-OBS-01-STATIC",),
        "cover_points": ("obs_audit_status", "obs_exported_width", "obs_unexported_field", "obs_cause_unused", "obs_internal_only",),
    },
}


def instantiate_group(group_id: str, instance_name: str | None = None):
    """Instantiate one formal NewLoadUnit coverage group by behavior-group ID."""
    definition = GROUP_DEFS[group_id]
    return definition.instantiate(instance_name or INSTANCE_NAMES[group_id])


def _resolve_pin(pins, pin_name: str):
    if isinstance(pins, dict):
        return pins[pin_name]
    return getattr(pins, pin_name)


def create_direct_execution(group_id: str, backend, clock, pins, strategy: str = "auto"):
    """Bind a direct-signal group on RisingEdge(clock) and return its Execution."""
    if group_id not in DIRECT_PIN_FIELDS:
        raise KeyError(f"{group_id} is not a direct-pin coverage group")
    group = instantiate_group(group_id)
    fields = {
        field: _resolve_pin(pins, pin_name)
        for field, pin_name in DIRECT_PIN_FIELDS[group_id].items()
    }
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy=strategy)
    return Execution(backend, coverage=[group])


def _call_group_sample(group, fields: dict):
    """Call Toffee group.sample with a captured field mapping."""
    sample = getattr(group, "sample")
    try:
        signature = inspect.signature(sample)
    except (TypeError, ValueError):
        return sample(**fields)
    required_positional = [
        parameter for parameter in signature.parameters.values()
        if parameter.kind in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD)
        and parameter.default is parameter.empty
    ]
    if len(required_positional) == 1:
        return sample(fields)
    return sample(**fields)


def sample_snapshot(group_id: str, group, snapshot: dict):
    """Sample one monitor-captured transaction snapshot for a snapshot group.

    The caller must pass the real snapshot captured on the same consumption path that
    performed the comparison.  Missing declared fields raise KeyError instead of being
    defaulted to zero.
    """
    if group_id not in SNAPSHOT_FIELD_NAMES:
        raise KeyError(f"{group_id} is not a snapshot coverage group")
    fields = {
        field: int(snapshot[field])
        for field in SNAPSHOT_FIELD_NAMES[group_id]
    }
    return _call_group_sample(group, fields)


def create_snapshot_execution(group_id: str, backend, instance_name: str | None = None):
    """Instantiate a snapshot group and return (group, Execution) for registration.

    The monitor/checker keeps the returned group handle and calls sample_snapshot()
    only after it captured and compared the real transaction snapshot.
    """
    if group_id not in SNAPSHOT_FIELD_NAMES:
        raise KeyError(f"{group_id} is not a snapshot coverage group")
    group = instantiate_group(group_id, instance_name=instance_name)
    execution = Execution(backend, coverage=[group])
    return group, execution


DIRECT_GROUP_IDS = tuple(DIRECT_PIN_FIELDS)
SNAPSHOT_GROUP_IDS = tuple(SNAPSHOT_FIELD_NAMES)


__all__ = [
    "BEHAVIOR_GROUP_SPECS",
    "CHECKPOINT_COVERAGE",
    "CHECKPOINT_GROUPS",
    "CHECKPOINT_REQUIREMENTS",
    "COVERAGE_GROUPS",
    "DIRECT_GROUP_IDS",
    "DIRECT_PIN_FIELDS",
    "GROUP_DEFS",
    "INSTANCE_NAMES",
    "SCENARIO_COVERAGE",
    "SNAPSHOT_FIELD_NAMES",
    "SNAPSHOT_GROUP_IDS",
    "create_direct_execution",
    "create_snapshot_execution",
    "instantiate_group",
    "sample_snapshot",
]
