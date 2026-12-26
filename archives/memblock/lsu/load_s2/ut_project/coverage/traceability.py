"""Coverage-point design notes and per-group stimulus/phase/comparison traceability.

All formal CoverPointDef entries use weight=1, hit threshold at_least=1 and
goal=100%.  Normal bins cover every reachable legal observation category.
Structurally impossible or contract-violating outcomes are declared illegal
(they raise IllegalBinError if observed), and deferred conflict/known-defect
alternatives that the current RTL cannot produce are declared ignored with the
basis recorded in each point description (S-PIPE-HWPREF-END, S-PERF-PERF3
LSU-HWPF-MISS-001, and the unreachable fast_replay_other catch-all).  No
CrossDef is declared because the key pairwise/triple interactions required by
the checkpoints are explicitly encoded as joint categorical fields (for example
gating_combo, cause3_combo, fwd_sqinvalid_case and unalign_tail_combo); this
avoids sparse cartesian cross bins that are not legal combinations in the
scenario matrix.

Sampling resolves each request from snapshot t-1 inputs/combinational outputs
plus snapshot t registered outputs (one-cycle S2 latency), and perf alignment
compares snapshot t perf outputs with the two-cycle events of snapshot t-2.
The environment monitor owns this call site and clears history per DUT session;
comparison remains in the independent model/checker, never in coverage.py.
"""

from __future__ import annotations

GROUP_TRACEABILITY = {
    "G-PIPE": {
        "requirements": ("S2-PIPE-VALID",),
        "checkpoints": ("C-PIPE-ADVANCE", "C-PIPE-KILL", "C-PIPE-HWPREF"),
        "scenarios": ("S-PIPE-ADV-NORMAL", "S-PIPE-ADV-EXC-TRIGGER", "S-PIPE-KILL-MATCH",
                      "S-PIPE-KILL-CONTROL", "S-PIPE-HWPREF-END"),
        "legal_stimulus": "reset released; pipeIn_valid/bits and legal redirect/robIdx stable before posedge",
        "sampling_phase": "post-edge snapshot; kill from redirect/robIdx; combinational io_dcacheKill",
        "comparison_location": "environment independent model/checker (model.py/checker.py in later stage); coverage only classifies observations",
    },
    "G-PAYLOAD": {
        "requirements": ("S2-PIPE-PAYLOAD",),
        "checkpoints": ("C-PAYLOAD-LOAD", "C-PAYLOAD-HOLD", "C-PAYLOAD-KILLWRITE"),
        "scenarios": ("S-PAYLOAD-PASS-THROUGH", "S-PAYLOAD-HOLD-IDLE", "S-PAYLOAD-KILL-WRITE"),
        "legal_stimulus": "valid payload fields with distinct non-default values, idle cycles, valid+kill cycle",
        "sampling_phase": "post-edge snapshot compared with previous snapshot for hold/kill-write",
        "comparison_location": "field-level independent payload model in future env/model/checker",
    },
    "G-RESET": {
        "requirements": ("S2-RESET",),
        "checkpoints": ("C-RESET-VALID",),
        "scenarios": ("S-RESET-ASYNC-CLEAR", "S-RESET-PAYLOAD-PERF"),
        "legal_stimulus": "reset asserted from valid/idle state and released before next valid transaction",
        "sampling_phase": "snapshot at assertion/release boundaries; payload observation only (open)",
        "comparison_location": "independent reset contract check in env/model; deferred payload/perf window is not judged here",
    },
    "G-FWD": {
        "requirements": ("S2-FWD",),
        "checkpoints": ("C-FWD-COVER", "C-FWD-SQINVALID"),
        "scenarios": ("S-FWD-COVER-FULL", "S-FWD-PARTIAL-BOUNDARY", "S-FWD-SQINVALID"),
        "legal_stimulus": "legal five forward valid/mask responses and pipeIn mask; sq valid/dataInvalid combinations",
        "sampling_phase": "post-edge snapshot; model uses same-cycle forward inputs and registered/comb query outputs",
        "comparison_location": "independent fullForward/needDCacheAccess projection in future checker",
    },
    "G-CLASS": {
        "requirements": ("S2-CLASS",),
        "checkpoints": ("C-CLASS-NCMMIO", "C-CLASS-REPLAY"),
        "scenarios": ("S-CLASS-NCMMIO", "S-CLASS-FAULT-BLOCK", "S-CLASS-REPLAY-DERIVE"),
        "legal_stimulus": "inferred tlb/pbmt/pmp/fault inputs and uncacheReplay x ncReplay labels",
        "sampling_phase": "post-edge snapshot of registered nc/mmio/pmp_mmio/replay and cause_0",
        "comparison_location": "independent classification/replay formula in future checker (inferred/open encoding noted)",
    },
    "G-EXC": {
        "requirements": ("S2-AF", "S2-AM", "S2-HWE"),
        "checkpoints": ("C-AF-SOURCES", "C-AF-PMP", "C-AM", "C-HWE"),
        "scenarios": ("S-AF-SOURCES", "S-AF-PMP-LD", "S-AF-PMP-HLVX", "S-AM-TRUTH", "S-HWE-SOURCES"),
        "legal_stimulus": "isolated exception/forward/pmp/align/class inputs with controls; HLVX conflict kept open",
        "sampling_phase": "post-edge snapshot of exceptionVec_4/5/19 with same-cycle input classifiers",
        "comparison_location": "independent AF/AM/HWE model in future checker; conflict samples never judged as pass by coverage",
    },
    "G-CAUSE": {
        "requirements": ("S2-CAUSE-GATING", "S2-CAUSE-STORE", "S2-CAUSE-MEM", "S2-CAUSE-NUKE"),
        "checkpoints": ("C-CAUSE-GATING-HPREC", "C-CAUSE-GATING-SPECIAL", "C-CAUSE-STORE",
                         "C-CAUSE-MEM", "C-CAUSE-NUKE"),
        "scenarios": ("S-CAUSE-TROUBLEMAKER", "S-CAUSE-TRIGGER-CONFLICT", "S-CAUSE-SPECIAL-CAUSE3",
                      "S-CAUSE-STORE-PATHS", "S-CAUSE-STORE-UNCACHE0", "S-CAUSE-MEM-NEEDDC",
                      "S-CAUSE-NUKE-MATCH", "S-CAUSE-NUKE-AGE", "S-CAUSE-NACK-9-10"),
        "legal_stimulus": "cause sources and TM blockers with single-axis controls; trigger/nuke protocol open notes",
        "sampling_phase": "post-edge snapshot of troubleMaker/cause/causeOrR; query/nack from same-cycle comb outputs",
        "comparison_location": "independent cause formula model in future checker; open trigger conflict not pass-claimed",
    },
    "G-FAST": {
        "requirements": ("S2-FAST", "S2-RRBANK"),
        "checkpoints": ("C-FAST-ELIG", "C-FAST-PATHS", "C-RRBANK"),
        "scenarios": ("S-FAST-ELIG", "S-FAST-PATHS", "S-RRBANK-CANDIDATE"),
        "legal_stimulus": "eligibility factor flips, nukeFirst sources, stdDataWrite slots, grant=1/0",
        "sampling_phase": "same-cycle comb candidate snapshot and post-edge registered replay/grant fields",
        "comparison_location": "independent fast-replay/RR formula in future checker; grant-without-candidate only observed",
    },
    "G-QUERY": {
        "requirements": ("S2-QUERY",),
        "checkpoints": ("C-QUERY-REQ", "C-QUERY-NACK"),
        "scenarios": ("S-QUERY-REQ", "S-QUERY-NACK"),
        "legal_stimulus": "queryValid gate flips, dataValid sources, distinguishable bits, rar/raw ready combinations",
        "sampling_phase": "same-cycle combinational rar/raw query snapshot; next post-edge cause_9/10",
        "comparison_location": "independent query/nack formula in future checker; missing pc/perfDebugInfo stays open",
    },
    "G-STATUS": {
        "requirements": ("S2-STATUS",),
        "checkpoints": ("C-STATUS-WAKE", "C-STATUS-FIELDS"),
        "scenarios": ("S-STATUS-WAKE-COMMON", "S-STATUS-WAKE-CONFLICT", "S-STATUS-FIELDS"),
        "legal_stimulus": "each shouldWakeup/matchInvalid/status factor toggled; trigger/prefetch conflict samples recorded",
        "sampling_phase": "post-edge snapshot of shouldWakeup/shouldWriteback/matchInvalid/status fields",
        "comparison_location": "independent status model in future checker; summary/RTL conflict kept open",
    },
    "G-TRAIN": {
        "requirements": ("S2-TRAIN",),
        "checkpoints": ("C-TRAIN",),
        "scenarios": ("S-TRAIN-VALID-GATE", "S-TRAIN-BITS"),
        "legal_stimulus": "valid gate flips and distinguishable exported training bits",
        "sampling_phase": "same-cycle combinational io_prefetchTrain snapshot",
        "comparison_location": "independent training field model in future checker; pc/refillLatency not observed",
    },
    "G-COMB": {
        "requirements": ("S2-MISC",),
        "checkpoints": ("C-MISC",),
        "scenarios": ("S-MISC-UNALIGN-TAIL", "S-MISC-DCACHEKILL"),
        "legal_stimulus": "pipeIn_valid x entrance[0] and isolated kill/exception/uncache/replay sources",
        "sampling_phase": "same-cycle combinational io_unalignTailValid/io_dcacheKill snapshot",
        "comparison_location": "independent combinational OR/gate model in future checker; trigger ambiguity kept open",
    },
    "G-PERF": {
        "requirements": ("S2-PERF",),
        "checkpoints": ("C-PERF",),
        "scenarios": ("S-PERF-PULSES", "S-PERF-PERF3"),
        "legal_stimulus": "single/continuous valid events with kill/cause_6/isHwPrefetch combinations and reset boundary",
        "sampling_phase": "post-edge snapshot aligned against the 2-register event model of the preceding snapshot",
        "comparison_location": "independent 2-cycle event model in future checker; known LSU-HWPF-MISS-001 perf_3 observed not pass-claimed",
    },
}
