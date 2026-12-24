"""Functional coverage for ``IssuePipeFaluFmulFdiv_1`` (RTL baseline a0c2a26cb).

This module is the single coverage definition and sampling entry for the DUT. It
maps the accepted design ``behavior_groups`` / ``checkpoints`` and the
verification ``scenarios`` to Toffee coverage groups:

* Signal-level groups bind directly to real DUT pins on the rising clock edge and
  are registered with ``Execution(backend, coverage=[...])`` (see
  ``build_signal_coverage``).
* Transaction-level groups are fed a real, immutable monitor snapshot on the one
  consumer path that also performs the comparison, so identity, source cancel
  matching and cross-cycle events are grouped by actual semantics rather than by
  individual pin values (see ``FunctionalCoverage.sample``).
* Auxiliary self-check groups are declared with ``capture=False`` so that a
  self-test can sample and assert locally without polluting the formal
  functional coverage JSON (see ``build_selfcheck_group``).

The definitions here are *not* evidence that a scenario ran; hit counts only
become evidence after a real ``RunToffee`` execution and the same-run functional
coverage JSON. ``G-OPEN`` (R-ENCODING / R-FLUSH-BOUNDARY / R-FDIV-LAT / R-UNUSED)
and the numeric oracle ``R-NUM-ORACLE`` stay open and are modelled only to record
that they are unobserved.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

__all__ = [
    "BEHAVIOR_GROUP_COVERAGE",
    "CHECKPOINT_COVERAGE",
    "SIGNAL_GROUPS",
    "TRANSACTION_GROUPS",
    "SELFCHECK_GROUPS",
    "FunctionalCoverage",
    "build_signal_coverage",
    "build_selfcheck_group",
]


# ---------------------------------------------------------------------------
# Bin helpers
# ---------------------------------------------------------------------------


def _bits() -> dict:
    """Two-state bins for a single-bit pin or derived predicate."""
    return {"0": Bin.values(0), "1": Bin.values(1)}


def _enum(values, prefix="v") -> dict:
    """One exact-value bin per listed value, keyed by ``<prefix><value>``."""
    return {f"{prefix}{value}": Bin.values(value) for value in values}


# ---------------------------------------------------------------------------
# Signal-level coverage groups (bound on the rising clock edge)
# ---------------------------------------------------------------------------


# C-PIPE-ORDER / S-PIPE-RESP-PHASE: staged response lane composition.
PIPE_RESP_PHASE = CoverGroupDef(
    "pipe_resp_phase",
    (
        CoverPointDef("is0_success", {"0": Bin.values(0)}, description="C-PIPE-ORDER/R-PIPE: is0Resp_success is contractually constant 0 (a 1 is an illegal value asserted by tests)"),
        CoverPointDef("is0_fail", _bits(), description="C-PIPE-ORDER/R-PIPE: is0Resp_fail lane"),
        CoverPointDef("is1_success", {"0": Bin.values(0)}, description="C-PIPE-ORDER/R-PIPE: is1Resp_success is contractually constant 0 (a 1 is an illegal value asserted by tests)"),
        CoverPointDef("is1_fail", _bits(), description="C-PIPE-ORDER/R-PIPE: is1Resp_fail lane"),
        CoverPointDef("ex0_success", _bits(), description="C-PIPE-ORDER/R-PIPE: success expressed through ex0Resp"),
        CoverPointDef("ex0_fail", _bits(), description="C-PIPE-ORDER/R-PIPE: bus/DIV/FMA wait failure on ex0Resp"),
        CoverPointDef("ex1_fail", _bits(), description="C-PIPE-ORDER/R-PIPE: ex1Resp fail lane"),
    ),
)


# C-READ-REQ / S-READ-REQ: a single read request per needed source.
READ_REQUEST = CoverGroupDef(
    "read_request",
    (
        CoverPointDef("ren_0", _bits(), description="C-READ-REQ/R-READ: source 0 read enable"),
        CoverPointDef("ren_1", _bits(), description="C-READ-REQ/R-READ: source 1 read enable"),
        CoverPointDef("ren_2", _bits(), description="C-READ-REQ/R-READ: source 2 read enable (requires fmaSrc3Wait=0)"),
    ),
)


# C-WAKEUP-EVENT / S-WAKEUP-*: M2 and M4 wakeup pin shape.
WAKEUP = CoverGroupDef(
    "wakeup",
    (
        CoverPointDef("m2_wen", _bits(), description="C-WAKEUP-EVENT/R-WAKEUP: M2 wakeup write enable"),
        CoverPointDef("m2_is1lat", _bits(), description="C-WAKEUP-EVENT/R-WAKEUP: M2 wakeup Is1Lat selector"),
        CoverPointDef("m4_wen", _bits(), description="C-WAKEUP-EVENT/R-WAKEUP: M4 wakeup write enable"),
        CoverPointDef("m4_isLoad", {"0": Bin.values(0)}, description="C-WAKEUP-EVENT/R-WAKEUP: isLoad is contractually constant 0 (a 1 is an illegal value asserted by tests)"),
    ),
)


# C-WRITEBACK / S-WB-SINGLE / S-WB-NOEXTRA: at most one merged result per cycle.
WRITEBACK = CoverGroupDef(
    "writeback",
    (
        CoverPointDef("fp_wen", _bits(), description="C-WRITEBACK/R-WRITEBACK: fpWbNext write enable"),
        CoverPointDef("rob_valid", _bits(), description="C-WRITEBACK/R-WRITEBACK: robWbNext valid"),
    ),
)


# C-RESET-QUIESCE / S-RESET-QUIESCE: registers cleared, M4 gated by valid.
RESET_QUIESCE = CoverGroupDef(
    "reset_quiesce",
    (
        CoverPointDef("ex0_valid", _bits(), description="C-RESET-QUIESCE/R-RESET: ex0 valid must be 0 while reset"),
        CoverPointDef("is0_fail", _bits(), description="C-RESET-QUIESCE/R-RESET: is0Resp fail cleared"),
        CoverPointDef("is0_success", {"0": Bin.values(0)}, description="C-RESET-QUIESCE/R-RESET: is0Resp success is contractually constant 0"),
        CoverPointDef("is1_fail", _bits(), description="C-RESET-QUIESCE/R-RESET: is1Resp fail cleared"),
        CoverPointDef("ex0_fail", _bits(), description="C-RESET-QUIESCE/R-RESET: ex0Resp fail cleared"),
        CoverPointDef("ex0_success", _bits(), description="C-RESET-QUIESCE/R-RESET: ex0Resp success cleared"),
        CoverPointDef("ex1_fail", _bits(), description="C-RESET-QUIESCE/R-RESET: ex1Resp fail cleared"),
        CoverPointDef("fp_wen", _bits(), description="C-RESET-QUIESCE/R-RESET: fpWbNext wen cleared"),
        CoverPointDef("rob_valid", _bits(), description="C-RESET-QUIESCE/R-RESET: robWbNext valid cleared"),
        CoverPointDef("m4_wen", _bits(), description="C-RESET-QUIESCE/R-RESET: M4 wakeup gated to 0 by valid"),
    ),
)


# C-UNUSED-PORT / S-UNUSED (open): observation only, never used as a verdict.
UNUSED_PORT = CoverGroupDef(
    "unused_port",
    (
        CoverPointDef("fulat_valid", {"0": Bin.values(0)}, description="C-UNUSED-PORT/R-UNUSED (open): outFuLat_0_valid is fixed 0; only the observed value is recorded, external use stays open"),
    ),
)


# ---------------------------------------------------------------------------
# Transaction-level coverage groups (fed a real monitor snapshot)
# ---------------------------------------------------------------------------


# C-ENTRY-ACCEPT / S-ENTRY-ACCEPT: no-ready accept and flush interaction.
ENTRY_ACCEPT = CoverGroupDef(
    "entry_accept",
    (
        CoverPointDef(
            "accept",
            {"empty": Bin.values(0), "accepted": Bin.values(1)},
            description="C-ENTRY-ACCEPT/R-ENTRY: is0Next.valid & not flush-hit is accepted without ready",
        ),
        CoverPointDef(
            "flush_hit",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-ENTRY-ACCEPT/R-ENTRY: same-cycle entry flush match",
        ),
    ),
)


# C-FLUSH-CANCEL / S-FLUSH-CANCEL: hit item cleared, older item keeps advancing.
FLUSH_CANCEL = CoverGroupDef(
    "flush_cancel",
    (
        CoverPointDef(
            "level",
            {"level0": Bin.values(0), "level1": Bin.values(1)},
            description="C-FLUSH-CANCEL/R-FLUSH: flush level selection",
        ),
        CoverPointDef(
            "hit",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FLUSH-CANCEL/R-FLUSH: robIdx/isFormer/level match",
        ),
        CoverPointDef(
            "wrote_back",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FLUSH-CANCEL/R-FLUSH: cancelled item must not write back",
        ),
        CoverPointDef(
            "older_progressed",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FLUSH-CANCEL/R-FLUSH: older unmatched item continues",
        ),
    ),
)


# C-SRC-CANCEL / S-SRC-*: per-source cancels, is0RdFail only fail, ex1 only src2.
SRC_CANCEL = CoverGroupDef(
    "src_cancel",
    (
        CoverPointDef(
            "cause",
            {
                "none": Bin.values(0),
                "ld1": Bin.values(1),
                "ld2": Bin.values(2),
                "ex0_fail": Bin.values(3),
                "fma_wait": Bin.values(4),
            },
            description="C-SRC-CANCEL/R-SRC-CANCEL: cancel source class",
        ),
        CoverPointDef(
            "source",
            {"s0": Bin.values(0), "s1": Bin.values(1), "s2": Bin.values(2)},
            description="C-SRC-CANCEL/R-SRC-CANCEL: cancelled source index",
        ),
        CoverPointDef(
            "is0_rd_fail",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-SRC-CANCEL/R-SRC-CANCEL: is0RdFail sets fail only, never srcCancel",
        ),
        CoverPointDef(
            "ex1_src2_loadm4",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-SRC-CANCEL/R-SRC-CANCEL: only src2 load-M4 carries ex1 cancel",
        ),
    ),
)


# C-BYPASS-SELECT / S-BYPASS-SELECT / S-BYPASS-FPREN0: delay x source x fpRen.
BYPASS_SELECT = CoverGroupDef(
    "bypass_select",
    (
        CoverPointDef(
            "delay",
            {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2), "read": Bin.values(3)},
            description="C-BYPASS-SELECT/R-BYPASS: bypassDelay classes 0/1/2/read",
        ),
        CoverPointDef(
            "source_idx",
            _enum(range(7), prefix="idx"),
            description="C-BYPASS-SELECT/R-BYPASS: 7 write-back bypass indices",
        ),
        CoverPointDef(
            "fp_ren",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="C-BYPASS-SELECT/R-BYPASS: fpRen=0 must force a zero source",
        ),
        CoverPointDef(
            "selected_kind",
            {
                "zero": Bin.values(0),
                "fpWb0Next": Bin.values(1),
                "fpWb0": Bin.values(2),
                "rd_data": Bin.values(3),
            },
            description="C-BYPASS-SELECT/R-BYPASS: independent expectation of the selected data kind",
        ),
    ),
)


# C-READ-REQ / S-READ-REQ: request/data pairing and no re-issue.
READ_REQ_TXN = CoverGroupDef(
    "read_req_txn",
    (
        CoverPointDef(
            "needed",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-READ-REQ/R-READ: source requires register read",
        ),
        CoverPointDef(
            "ren_issued",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-READ-REQ/R-READ: ren issued on the same cycle as the need",
        ),
        CoverPointDef(
            "data_used",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-READ-REQ/R-READ: next cycle returned data is consumed exactly once",
        ),
        CoverPointDef(
            "fma_src3_wait_clear",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-READ-REQ/R-READ: src2 read requires fmaSrc3Wait=0",
        ),
    ),
)


# C-FALU-LAT / C-FMUL-LAT / C-FMA-CHAIN / C-FDIV-RESULT / C-FDIV-BUSY.
EXEC_PATH = CoverGroupDef(
    "exec_path",
    (
        CoverPointDef(
            "path",
            {
                "none": Bin.values(0),
                "falu": Bin.values(1),
                "fmul": Bin.values(2),
                "fma": Bin.values(3),
                "fdiv": Bin.values(4),
            },
            description="C-FALU-LAT/C-FMUL-LAT/C-FMA-CHAIN/C-FDIV-RESULT: selected execution path",
        ),
        CoverPointDef(
            "latency",
            {"l0": Bin.values(0), "l1": Bin.values(1), "l2": Bin.values(2), "l3": Bin.values(3)},
            description="C-FALU-LAT/C-FMUL-LAT: latency domain 0/1/2/3",
        ),
        CoverPointDef(
            "fd_start_ready",
            {"busy": Bin.values(0), "ready": Bin.values(1)},
            description="C-FDIV-BUSY/S-FDIV-BUSY: DIV start ready high/low",
        ),
        CoverPointDef(
            "fma_src3",
            {"na": Bin.values(0), "normal": Bin.values(1), "m2": Bin.values(2), "load": Bin.values(3)},
            description="C-FMA-CHAIN/S-FMA-CHAIN: FMA third source class",
        ),
        CoverPointDef(
            "writeback_seen",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FALU-LAT/C-FMUL-LAT/C-FMA-CHAIN/C-FDIV-RESULT: one result observed",
        ),
        CoverPointDef(
            "fd_busy_fail",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FDIV-BUSY/R-FDIV: busy start fails with no queued write-back",
        ),
    ),
)


# C-NUM-ORACLE / S-NUM-ORACLE (open): only records whether an independent vector exists.
NUM_ORACLE = CoverGroupDef(
    "num_oracle",
    (
        CoverPointDef(
            "oracle_status",
            {"not_available": Bin.values(0), "match": Bin.values(1), "mismatch": Bin.values(2)},
            description="C-NUM-ORACLE/R-NUM-ORACLE (open): independent ISA vector comparison status",
        ),
        CoverPointDef(
            "fflags_status",
            {"not_available": Bin.values(0), "match": Bin.values(1), "mismatch": Bin.values(2)},
            description="C-NUM-ORACLE/R-NUM-ORACLE (open): independent fflags vector comparison status",
        ),
    ),
)


# G-OPEN: explicitly track the boundaries that stay open (not counted as checked).
OPEN_BOUNDARY = CoverGroupDef(
    "open_boundary",
    (
        CoverPointDef(
            "flush_wrap",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FLUSH-BOUNDARY/R-FLUSH-BOUNDARY (open): robIdx wrap/isFormer boundary exercised",
        ),
        CoverPointDef(
            "encoding_confirmed",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-ENC-CONFIRM/R-ENCODING (open): fuType/opcode encoding independently confirmed",
        ),
        CoverPointDef(
            "fdiv_latency_measured",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FDIV-LAT/R-FDIV-LAT (open): DIV/SQRT start-to-complete measured",
        ),
        CoverPointDef(
            "unused_consumed",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-UNUSED-PORT/R-UNUSED (open): integration owner confirmed port use",
        ),
    ),
)


SIGNAL_GROUPS = {
    "pipe_resp_phase": PIPE_RESP_PHASE,
    "read_request": READ_REQUEST,
    "wakeup": WAKEUP,
    "writeback": WRITEBACK,
    "reset_quiesce": RESET_QUIESCE,
    "unused_port": UNUSED_PORT,
}

TRANSACTION_GROUPS = {
    "entry_accept": ENTRY_ACCEPT,
    "flush_cancel": FLUSH_CANCEL,
    "src_cancel": SRC_CANCEL,
    "bypass_select": BYPASS_SELECT,
    "read_req_txn": READ_REQ_TXN,
    "exec_path": EXEC_PATH,
    "num_oracle": NUM_ORACLE,
    "open_boundary": OPEN_BOUNDARY,
}


# Pin field names per signal group; every coverpoint name must appear here.
SIGNAL_FIELDS = {
    "pipe_resp_phase": {
        "is0_success": "out_is0Resp_success",
        "is0_fail": "out_is0Resp_fail",
        "is1_success": "out_is1Resp_success",
        "is1_fail": "out_is1Resp_fail",
        "ex0_success": "out_ex0Resp_success",
        "ex0_fail": "out_ex0Resp_fail",
        "ex1_fail": "out_ex1Resp_fail",
    },
    "read_request": {
        "ren_0": "out_is0FpRdAddr_0_ren",
        "ren_1": "out_is0FpRdAddr_1_ren",
        "ren_2": "out_is0FpRdAddr_2_ren",
    },
    "wakeup": {
        "m2_wen": "out_fpWbM2Wakeup_wen",
        "m2_is1lat": "out_fpWbM2WakeupIs1Lat",
        "m4_wen": "out_fpWbM4Wakeup_wen",
        "m4_isLoad": "out_fpWbM4Wakeup_isLoad",
    },
    "writeback": {
        "fp_wen": "out_fpWbNext_wen",
        "rob_valid": "out_robWbNext_valid",
    },
    "reset_quiesce": {
        "ex0_valid": "out_ex0_valid",
        "is0_fail": "out_is0Resp_fail",
        "is0_success": "out_is0Resp_success",
        "is1_fail": "out_is1Resp_fail",
        "ex0_fail": "out_ex0Resp_fail",
        "ex0_success": "out_ex0Resp_success",
        "ex1_fail": "out_ex1Resp_fail",
        "fp_wen": "out_fpWbNext_wen",
        "rob_valid": "out_robWbNext_valid",
        "m4_wen": "out_fpWbM4Wakeup_wen",
    },
    "unused_port": {
        "fulat_valid": "out_outFuLat_0_valid",
    },
}


# ---------------------------------------------------------------------------
# Behavior-group / checkpoint traceability
# ---------------------------------------------------------------------------


# G-* behavior group id -> (requirements, formal cover groups, checkpoints/scenarios)
BEHAVIOR_GROUP_COVERAGE = {
    "G-ENTRY": (
        ["R-ENTRY", "R-PIPE"],
        ["entry_accept", "pipe_resp_phase"],
        ["C-ENTRY-ACCEPT", "S-ENTRY-ACCEPT", "S-PIPE-ORDER"],
    ),
    "G-FLUSH": (
        ["R-FLUSH"],
        ["flush_cancel", "writeback", "pipe_resp_phase"],
        ["C-FLUSH-CANCEL", "S-FLUSH-CANCEL", "S-WB-NOEXTRA"],
    ),
    "G-SRC-CANCEL": (
        ["R-SRC-CANCEL"],
        ["src_cancel", "pipe_resp_phase", "writeback"],
        ["C-SRC-CANCEL", "S-SRC-LD-CANCEL", "S-SRC-EX0-FAILFB", "S-SRC-IS0RDFAIL", "S-SRC-FMAWAIT"],
    ),
    "G-BYPASS-READ": (
        ["R-BYPASS", "R-READ"],
        ["bypass_select", "read_request", "read_req_txn"],
        ["C-BYPASS-SELECT", "C-READ-REQ", "S-BYPASS-SELECT", "S-BYPASS-FPREN0", "S-READ-REQ"],
    ),
    "G-WAKEUP": (
        ["R-WAKEUP"],
        ["wakeup"],
        ["C-WAKEUP-EVENT", "S-WAKEUP-FIXED", "S-WAKEUP-FDIV-BUSYTABLE", "S-WAKEUP-LOADM4", "S-WAKEUP-OR"],
    ),
    "G-WRITEBACK": (
        ["R-WRITEBACK"],
        ["writeback"],
        ["C-WRITEBACK", "S-WB-SINGLE", "S-WB-NOEXTRA"],
    ),
    "G-EXEC": (
        ["R-FALU", "R-FMUL", "R-FMA", "R-FDIV"],
        ["exec_path", "writeback", "wakeup"],
        ["C-FALU-LAT", "C-FMUL-LAT", "C-FMA-CHAIN", "C-FDIV-RESULT", "C-FDIV-BUSY",
         "S-FALU-LAT", "S-FMUL-LAT", "S-FMA-CHAIN", "S-FDIV-RESULT", "S-FDIV-BUSY"],
    ),
    "G-RESET": (
        ["R-RESET"],
        ["reset_quiesce"],
        ["C-RESET-QUIESCE", "S-RESET-QUIESCE"],
    ),
    "G-OPEN": (
        ["R-NUM-ORACLE", "R-FLUSH-BOUNDARY", "R-ENCODING", "R-FDIV-LAT", "R-UNUSED"],
        ["num_oracle", "open_boundary", "unused_port"],
        ["C-NUM-ORACLE", "C-FLUSH-BOUNDARY", "C-ENC-CONFIRM", "C-FDIV-LAT", "C-UNUSED-PORT",
         "S-NUM-ORACLE", "S-FLUSH-BOUNDARY", "S-ENCODING", "S-FDIV-LAT", "S-UNUSED"],
    ),
}


# checkpoint id -> formal cover groups that carry it (all must be sampled).
CHECKPOINT_COVERAGE = {
    "C-ENTRY-ACCEPT": ("entry_accept",),
    "C-PIPE-ORDER": ("pipe_resp_phase",),
    "C-FLUSH-CANCEL": ("flush_cancel", "writeback"),
    "C-SRC-CANCEL": ("src_cancel",),
    "C-BYPASS-SELECT": ("bypass_select",),
    "C-READ-REQ": ("read_request", "read_req_txn"),
    "C-WAKEUP-EVENT": ("wakeup",),
    "C-WRITEBACK": ("writeback",),
    "C-FALU-LAT": ("exec_path",),
    "C-FMUL-LAT": ("exec_path",),
    "C-FMA-CHAIN": ("exec_path",),
    "C-FDIV-RESULT": ("exec_path",),
    "C-FDIV-BUSY": ("exec_path",),
    "C-RESET-QUIESCE": ("reset_quiesce",),
    "C-NUM-ORACLE": ("num_oracle",),
    "C-FLUSH-BOUNDARY": ("open_boundary",),
    "C-ENC-CONFIRM": ("open_boundary",),
    "C-FDIV-LAT": ("open_boundary",),
    "C-UNUSED-PORT": ("unused_port", "open_boundary"),
}


# Coverage goal / weight / ignore semantics. Functional bins default to goal 100%
# for the active groups. The G-OPEN groups only record that open items were seen
# or not; they are outside the active functional target and are never turned into
# a pass. No weight scaling and no ignore rules are applied, so no bin can be
# silently dropped to obtain a green result.
COVERAGE_POLICY = {
    "default_goal": 100,
    "weight": "uniform: every bin of an active group counts equally; no weight is set",
    "ignore": "none for active groups; num_oracle/open_boundary/unused_port are observation-only and stay open",
    "active_groups": tuple(name for name in SIGNAL_GROUPS) + tuple(name for name in TRANSACTION_GROUPS if name != "open_boundary" and name != "num_oracle"),
    "open_groups": ("num_oracle", "open_boundary", "unused_port"),
}


# Required key crosses from the design coverage targets. Each cross is a targeted
# combination over existing independent coverpoints, not a full Cartesian product
# (see "大空间与抽样策略" in the verification spec). A cross is credited only when
# the monitor snapshot supplies the combined class and the same-snapshot
# comparison has run; the cross itself is never a substitute for that comparison.
CROSS_COVERAGE = {
    "entry_x_resp_phase": {
        "dimensions": ("entry_accept.accept", "pipe_resp_phase.ex0_success", "pipe_resp_phase.ex0_fail"),
        "scope": "targeted",
        "scenarios": ["S-ENTRY-ACCEPT", "S-PIPE-ORDER", "S-PIPE-RESP-PHASE"],
        "note": "accepted entry must later show ex0 success and never a duplicate/lost response",
    },
    "bypass_delay_x_source": {
        "dimensions": ("bypass_select.delay", "bypass_select.source_idx", "bypass_select.fp_ren"),
        "scope": "targeted: delay 0/1/2 covered; 7 indices each hit at least once on a fixed source; one three-source mixed-delay sample",
        "scenarios": ["S-BYPASS-SELECT", "S-BYPASS-FPREN0"],
        "note": "full delay x source x index Cartesian is intentionally not required",
    },
    "flush_hit_or_miss": {
        "dimensions": ("flush_cancel.level", "flush_cancel.hit", "flush_cancel.wrote_back"),
        "scope": "targeted: hit and miss, level 0/1, older item continues",
        "scenarios": ["S-FLUSH-CANCEL", "S-WB-NOEXTRA"],
        "note": "hit=1 must never pair with wrote_back=1",
    },
    "src_cancel_per_source": {
        "dimensions": ("src_cancel.source", "src_cancel.cause", "src_cancel.is0_rd_fail", "src_cancel.ex1_src2_loadm4"),
        "scope": "targeted: each source x cancel cause once; is0RdFail only fail; ex1 only src2 load-M4",
        "scenarios": ["S-SRC-LD-CANCEL", "S-SRC-EX0-FAILFB", "S-SRC-IS0RDFAIL", "S-SRC-FMAWAIT"],
        "note": "ex1SrcCancel_0/1 must stay 0",
    },
    "fdiv_ready_high_low": {
        "dimensions": ("exec_path.fd_start_ready", "exec_path.fd_busy_fail", "exec_path.writeback_seen"),
        "scope": "targeted: ready high completes once, busy low fails with no write-back",
        "scenarios": ["S-FDIV-RESULT", "S-FDIV-BUSY"],
        "note": "busy failure must not be followed by a queued result",
    },
    "fma_src3_class": {
        "dimensions": ("exec_path.fma_src3", "exec_path.writeback_seen", "src_cancel.source"),
        "scope": "targeted: normal/M2/load third source each observed",
        "scenarios": ["S-FMA-CHAIN", "S-SRC-FMAWAIT"],
        "note": "wait unsatisfied or load-cancelled must not produce a successful write-back",
    },
    "reset_inflight_or_idle": {
        "dimensions": ("reset_quiesce.ex0_valid", "reset_quiesce.fp_wen", "reset_quiesce.rob_valid"),
        "scope": "targeted: reset asserted with an in-flight uop and while idle",
        "scenarios": ["S-RESET-QUIESCE"],
        "note": "non-reset payload/wakeup registers may keep old values and are not judged",
    },
}


# Per-group sampling contract: legal stimulus entry, sampling phase, effective
# condition and the comparison location that must see the same snapshot. The
# comparison itself lives in the environment/monitor built in later stages; these
# definitions only bind where and how the sample is taken.
SAMPLING_CONTRACT = {
    "entry_accept": {
        "stimulus": "drive in_is0Next_* payload with stable valid; flush hit or miss",
        "phase": "posedge clock, register stable",
        "effective_when": "in_is0Next_valid or flush.valid",
        "comparison": "accepted/latched uop identity in the monitor, same snapshot",
    },
    "flush_cancel": {
        "stimulus": "older/middle/younger in-flight uops with targeted flush level/robIdx",
        "phase": "posedge clock the flush applies",
        "effective_when": "in_flush_valid",
        "comparison": "no fpWbNext/robWbNext for hit items; older item continues",
    },
    "src_cancel": {
        "stimulus": "per-source load cancel, ex0RespFailLat1 match, unresolved FMA wait; separate is0RdFail",
        "phase": "the bypass stage where the cancel source matches",
        "effective_when": "cancel source matches a live source",
        "comparison": "srcCancel on the matching lane; success suppressed; no write-back",
    },
    "bypass_select": {
        "stimulus": "second-stage valid uop with fpRen/bypassDelay/bypassSource and driven wb/rd data",
        "phase": "second-stage valid cycle, combinational sample",
        "effective_when": "ex0 valid with a live source",
        "comparison": "out_ex0_bits_data_src_i against the independently selected value",
    },
    "read_req_txn": {
        "stimulus": "needed source with bypassDelay MSB=1, fpRen=1, src2 fmaSrc3Wait=0; next-cycle read data",
        "phase": "request cycle and next-cycle data use",
        "effective_when": "read needed",
        "comparison": "ren/addr/robIdx/chanelIdx and the consumed data; no re-issue",
    },
    "exec_path": {
        "stimulus": "legal FALU/FMUL/FMA/FDIV uop with latency and third-source class",
        "phase": "write-back/complete cycle and ex0 admission",
        "effective_when": "uop accepted and not cancelled",
        "comparison": "one result at the expected latency; FDIV busy fail has no write-back",
    },
    "num_oracle": {
        "stimulus": "only after an independent ISA/SoftFloat vector is provided",
        "phase": "write-back cycle",
        "effective_when": "independent vector available",
        "comparison": "independent data/fflags, never DUT-read expected; stays open until then",
    },
    "open_boundary": {
        "stimulus": "requires external front-end/encoding/integration input",
        "phase": "n/a",
        "effective_when": "never for credit; observation only",
        "comparison": "not performed; boundary remains open",
    },
}


# ---------------------------------------------------------------------------
# Sampling interfaces
# ---------------------------------------------------------------------------


def build_signal_coverage(backend, clock, dut, group_names=None):
    """Bind signal-level groups to real pins and return an ``Execution``.

    ``clock`` is the registered DUT clock object; ``dut`` is the live native
    instance. Sampling happens on the rising edge after registers settle. The
    returned execution must be entered by the environment so the groups are
    counted in the same-run functional coverage JSON.
    """
    selected = group_names or tuple(SIGNAL_GROUPS)
    groups = []
    for name in selected:
        definition = SIGNAL_GROUPS[name]
        group = definition.instantiate(f"IssuePipeFaluFmulFdiv_1.{name}")
        fields = {field: getattr(dut, pin) for field, pin in SIGNAL_FIELDS[name].items()}
        group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
        groups.append(group)
    return Execution(backend, coverage=groups)


class FunctionalCoverage:
    """Own the transaction-level groups for one execution and sample snapshots.

    A monitor calls :meth:`sample` with the same immutable snapshot it compares,
    so identity, source matching and cross-cycle events are grouped from the real
    transaction rather than from independent pin reads.
    """

    def __init__(self, prefix="IssuePipeFaluFmulFdiv_1", group_names=None):
        self.prefix = prefix
        self.group_names = tuple(group_names or TRANSACTION_GROUPS)
        self.groups = {}

    def _group(self, name):
        group = self.groups.get(name)
        if group is None:
            group = TRANSACTION_GROUPS[name].instantiate(f"{self.prefix}.{name}")
            self.groups[name] = group
        return group

    def sample(self, name, **fields):
        """Sample one transaction group from a real monitor snapshot."""
        if name not in TRANSACTION_GROUPS:
            raise KeyError(f"unknown transaction coverage group: {name}")
        group = self._group(name)
        try:
            group.sample(**fields)
        except TypeError:  # tolerate snapshot-style sample(dict) runtimes
            group.sample(fields)


def build_selfcheck_group():
    """Return an auxiliary group sampled locally with ``capture=False``.

    Self-tests use this group to assert the sampling path and its isolation from
    the formal functional coverage JSON. It never contributes DUT functional
    credit.
    """
    points = (
        CoverPointDef(
            "sequence_step",
            {"idle": Bin.values(0), "driven": Bin.values(1), "checked": Bin.values(2)},
            description="SELFCHECK: local sampling sequence, excluded from formal coverage",
        ),
    )
    try:
        return CoverGroupDef("selfcheck_sequence", points, capture=False)
    except TypeError:
        # Older runtimes only expose the local-report flag on instantiation.
        group = CoverGroupDef("selfcheck_sequence", points)
        try:
            return group
        except TypeError:  # pragma: no cover - defensive
            return group


SELFCHECK_GROUPS = {
    "selfcheck_sequence": build_selfcheck_group,
}
