"""Functional coverage model for the real IssueQueueFaluFmulFdiv_1 DUT.

The model is defined with Toffee ``CoverGroupDef`` / ``CoverPointDef`` so the
managed run can report real bin counts for the exact native build.  It is the
single source of truth for this DUT variant:

    variant: FltRegionModule/fp_region/iq_falu_fmul_fdiv_1
    RTL baseline: a0c2a26cb
    top module: IssueQueueFaluFmulFdiv_1

Traceability: every group lists the design requirement(s), design checkpoint(s)
and verification scenario(s) it observes.  The per-bin ``description`` carries
the exact checkpoint id (``C-*``) plus the requirement/scenario ids so batched
checks can match definitions to the accepted specs without guessing.

Two sampling styles are declared here, matching ``guide_doc/ut_coverage.md``:

* ``SIGNAL_GROUPS`` are bound to real exported ports; the environment passes
  the instantiated groups to ``Execution(backend, coverage=[...])`` and the
  native sampling phase triggers on the DUT clock rising edge.
* ``EVENT_GROUP`` is sampled by the environment monitor from one snapshot per
  accepted/issued/response event.  ``EVENT_FIELDS`` documents, for every
  snapshot field, which real ports it is derived from, so no bin is invented
  from non-observable internal state.

Definition only.  This module does not run the DUT, does not synthesise hits and
must not be read as a functional pass.  Real sampling and comparison happen in
the environment and test stages.

Coverage-goal semantics (audited for 7.2):

* ``goal=100`` on each group and point means every declared normal bin must be
  hit at least once (``at_least=1``) on the real DUT.  No ``ignore`` or
  ``illegal`` bins are declared and no bin is deleted to obtain a green result.
* ``weight=1`` everywhere: points contribute equally; changing a weight or goal
  would be a coverage-scope change, not a bug fix.
* Crosses are expressed as composite monitor coverpoints (``cross:*`` in the
  description) because the crossed dimensions (enq-vs-fast priority, response
  vs flush, reset vs event) are not single exported ports.  Their inputs are
  listed in ``EVENT_FIELDS`` and derived by the monitor from real ports plus
  legal input history, never from internal DUT state.
* The five task-required groups are ``cov_normal`` (COV-NORMAL),
  ``cov_capacity`` (COV-CAPACITY), ``cov_bypass`` (COV-BYPASS), ``cov_flush``
  (COV-FLUSH) and ``cov_reset`` (COV-RESET).  ``cov_events`` is supporting
  evidence for identity/outcome dimensions; ``cov_selftest`` is capture=False.
"""

from __future__ import annotations

from typing import Mapping

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    Execution,
    RisingEdge,
)

DUT = "IssueQueueFaluFmulFdiv_1"
VARIANT = "FltRegionModule/fp_region/iq_falu_fmul_fdiv_1"
RTL_BASELINE = "a0c2a26cb"

_CHECKPOINTS = (
    "C-ENQ-LATCH",
    "C-TRANSFER-SELECT",
    "C-DEQ-ORDER",
    "C-DEQ-SUPPRESS",
    "C-WAKEUP-READY",
    "C-RESP-RELEASE",
    "C-CAPACITY",
    "C-FLUSH",
    "C-RESET",
    "C-ENV-LEGAL",
)

_REQUIREMENTS = (
    "Q-ENQ",
    "Q-TRANSFER",
    "Q-DEQ",
    "Q-DEQ-SUPPRESS",
    "Q-WAKEUP",
    "Q-RESP",
    "Q-CAPACITY",
    "Q-FLUSH",
    "Q-RESET",
    "Q-ENV",
)

# C-ENV-LEGAL is an environment legality assertion (no DUT output), so it is
# covered by the environment self-check (S-ENV-LEGAL), not by a functional bin.
_NON_FUNCTIONAL_CHECKPOINTS = ("C-ENV-LEGAL",)


def _binary(name: str, low: str, high: str, description: str) -> CoverPointDef:
    return CoverPointDef(
        name,
        {low: Bin.values(0), high: Bin.values(1)},
        description=description,
    )


def _sparse_bits(prefix: str, width: int) -> dict[str, "Bin"]:
    """Bin a 4-bit index exactly: none, src0..2, ex0/1, then multi-lane OR."""
    del prefix  # kept for readable call sites; bin names are relative to the point
    bins = {
        "none": Bin.values(0),
        "src0": Bin.values(1),
        "src1": Bin.values(2),
        "src2": Bin.values(3),
        "ex0": Bin.values(4),
        "ex1": Bin.values(5),
    }
    if width > 6:
        bins["multi"] = Bin.ranges((6, (1 << width) - 1))
    return bins


# ---------------------------------------------------------------------------
# COV-NORMAL: enqueue / arbitration / payload / suppress / long-latency hold
# ---------------------------------------------------------------------------

COV_NORMAL = CoverGroupDef(
    "cov_normal",
    (
        _binary("enq0_valid", "idle", "accept", "C-ENQ-LATCH|Q-ENQ|S-ENQ-P0P1"),
        _binary("enq1_valid", "idle", "accept", "C-ENQ-LATCH|Q-ENQ|S-ENQ-P0P1"),
        _binary("flush_valid", "idle", "flush", "C-ENQ-LATCH|Q-ENQ|S-ENQ-FLUSH-SUP"),
        _binary("deq_valid", "idle", "issue", "C-DEQ-ORDER|Q-DEQ|S-DEQ-FASTPRI"),
        CoverPointDef(
            "valid_num",
            {
                "empty": Bin.values(0),
                "low": Bin.range(1, 2),
                "mid": Bin.range(3, 18),
                "high": Bin.range(19, 20),
            },
            description="C-CAPACITY|Q-CAPACITY|S-CAP-THRESHOLD",
        ),
        _binary("can_accept", "blocked", "ready", "C-CAPACITY|Q-CAPACITY|S-CAP-THRESHOLD"),
        CoverPointDef(
            "fu14",
            {
                "clear": Bin.masked(0, 1 << 14, width=32),
                "set": Bin.masked(1 << 14, 1 << 14, width=32),
            },
            description="C-DEQ-SUPPRESS|Q-DEQ-SUPPRESS|S-SUP-COMBO",
        ),
        CoverPointDef(
            "fu23",
            {
                "clear": Bin.masked(0, 1 << 23, width=32),
                "set": Bin.masked(1 << 23, 1 << 23, width=32),
            },
            description="C-DEQ-SUPPRESS|Q-DEQ-SUPPRESS|S-SUP-COMBO",
        ),
        CoverPointDef(
            "latency",
            {
                "lat_0": Bin.values(0),
                "lat_mid": Bin.range(1, 6),
                "lat_7": Bin.values(7),
            },
            description="C-DEQ-SUPPRESS|Q-DEQ-SUPPRESS|S-SUP-BUSYBITS",
        ),
        _binary("reset", "released", "active", "C-RESET|Q-RESET|S-RESET-ASYNC"),
    ),
    description=(
        "Normal enqueue/arbitration/payload/suppress observations. "
        "Observes C-ENQ-LATCH, C-DEQ-ORDER, C-DEQ-SUPPRESS, C-CAPACITY, C-RESET."
    ),
)

# ---------------------------------------------------------------------------
# COV-CAPACITY: occupancy, backpressure, busy-table outputs
# ---------------------------------------------------------------------------

COV_CAPACITY = CoverGroupDef(
    "cov_capacity",
    (
        CoverPointDef(
            "valid_num",
            {
                "empty": Bin.values(0),
                "low": Bin.range(1, 2),
                "mid": Bin.range(3, 18),
                "high": Bin.range(19, 20),
            },
            description="C-CAPACITY|Q-CAPACITY|S-CAP-THRESHOLD",
        ),
        _binary("can_accept", "blocked", "ready", "C-CAPACITY|Q-CAPACITY|S-CAP-RECOVER"),
        _binary(
            "busy_out_valid",
            "invalid",
            "valid",
            "C-DEQ-SUPPRESS|Q-DEQ-SUPPRESS|S-SUP-COMBO",
        ),
        CoverPointDef(
            "busy_bits",
            {
                # RTL IssueQueueFaluFmulFdiv_1.sv L26280:
                #   bits = valid ? (latency + 3) : 0 ; latency is [2:0].
                # Reachable bits are therefore {0} when invalid and 3..10 when
                # valid; 1,2 and 11..15 cannot occur for any legal latency.
                "idle_0": Bin.values(0),
                "min_3": Bin.values(3),
                "mid": Bin.range(4, 9),
                "max_10": Bin.values(10),
            },
            description="C-DEQ-SUPPRESS|Q-DEQ-SUPPRESS|S-SUP-BUSYBITS",
        ),
        _binary(
            "non_fixed_lat",
            "fixed",
            "nonfixed",
            "C-DEQ-SUPPRESS|Q-DEQ-SUPPRESS|S-SUP-COMBO",
        ),
    ),
    description=(
        "Capacity, backpressure and busy-table observations. "
        "Observes C-CAPACITY and C-DEQ-SUPPRESS."
    ),
)

# ---------------------------------------------------------------------------
# COV-BYPASS: wakeup / bypass fields / third source
# ---------------------------------------------------------------------------

COV_BYPASS = CoverGroupDef(
    "cov_bypass",
    (
        CoverPointDef(
            "bypass_delay_0",
            {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2), "sat": Bin.values(3)},
            description="C-WAKEUP-READY|Q-WAKEUP|S-WAKE-FIELDS",
        ),
        CoverPointDef(
            "bypass_delay_1",
            {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2), "sat": Bin.values(3)},
            description="C-WAKEUP-READY|Q-WAKEUP|S-WAKE-FIELDS",
        ),
        CoverPointDef(
            "bypass_delay_2",
            {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2), "sat": Bin.values(3)},
            description="C-WAKEUP-READY|Q-WAKEUP|S-WAKE-FIELDS",
        ),
        CoverPointDef(
            "bypass_source_0",
            _sparse_bits("bypass_source_0", 4),
            description="C-WAKEUP-READY|Q-WAKEUP|S-WAKE-FIELDS",
        ),
        CoverPointDef(
            "bypass_source_1",
            _sparse_bits("bypass_source_1", 4),
            description="C-WAKEUP-READY|Q-WAKEUP|S-WAKE-FIELDS",
        ),
        CoverPointDef(
            "bypass_source_2",
            _sparse_bits("bypass_source_2", 4),
            description="C-WAKEUP-READY|Q-WAKEUP|S-WAKE-FIELDS",
        ),
        CoverPointDef(
            "fma_src3_wait",
            # RTL IssueQueueFaluFmulFdiv_1.sv L10508-L10515: the registered
            # fmaSrc3Wait is set to 2 on an M4 third-source wake, decremented
            # 2->1->0, or cleared to 0.  3 is never produced.
            {"w0": Bin.values(0), "w1": Bin.values(1), "w2": Bin.values(2)},
            description="C-WAKEUP-READY|Q-WAKEUP|S-WAKE-M4",
        ),
        _binary("fma_src3_load_m4", "no_load", "load", "C-WAKEUP-READY|Q-WAKEUP|S-WAKE-M4"),
    ),
    description=(
        "Wakeup/bypass/third-source observations on deq bits. "
        "Observes C-WAKEUP-READY. Multi-lane same-psrc is out-of-domain (OPEN-WAKE-01)."
    ),
)

# ---------------------------------------------------------------------------
# COV-FLUSH: robIdx cancel dimensions that are real input ports
# ---------------------------------------------------------------------------

COV_FLUSH = CoverGroupDef(
    "cov_flush",
    (
        _binary("flush_valid", "idle", "flush", "C-FLUSH|Q-FLUSH|S-FLUSH-LEVEL"),
        _binary("flush_level", "low", "high", "C-FLUSH|Q-FLUSH|S-FLUSH-LEVEL"),
        _binary("flush_flag", "flag0", "flag1", "C-FLUSH|Q-FLUSH|S-FLUSH-DIFF"),
        _binary("flush_isformer", "not_former", "former", "C-FLUSH|Q-FLUSH|S-FLUSH-FORMER"),
        CoverPointDef(
            "flush_value",
            {
                "min_0": Bin.values(0),
                "mid": Bin.range(1, 126),
                "near_max_127": Bin.values(127),
                "high": Bin.range(128, 254),
                "max_255": Bin.values(255),
            },
            description="C-FLUSH|Q-FLUSH|S-FLUSH-SAME-Y",
        ),
    ),
    description=(
        "robIdx cancel and entry-suppression dimensions from flush input ports. "
        "Observes C-FLUSH / Q-FLUSH."
    ),
)

# ---------------------------------------------------------------------------
# COV-RESET: asynchronous reset observation
# ---------------------------------------------------------------------------

COV_RESET = CoverGroupDef(
    "cov_reset",
    (
        _binary("reset", "released", "active", "C-RESET|Q-RESET|S-RESET-ASYNC"),
        CoverPointDef(
            "valid_num",
            {"empty": Bin.values(0), "nonzero": Bin.range(1, 20)},
            description="C-RESET|Q-RESET|S-RESET-FULL",
        ),
        _binary("can_accept", "blocked", "ready", "C-RESET|Q-RESET|S-RESET-ASYNC"),
        _binary("deq_valid", "idle", "issue", "C-RESET|Q-RESET|S-RESET-PRI"),
        _binary("busy_out_valid", "invalid", "valid", "C-RESET|Q-RESET|S-RESET-PRI"),
    ),
    description=(
        "Asynchronous high-active reset observation. "
        "Observes C-RESET / Q-RESET."
    ),
)

# ---------------------------------------------------------------------------
# COV-EVENTS: monitor-sampled derived identity/outcome events
# ---------------------------------------------------------------------------

COV_EVENTS = CoverGroupDef(
    "cov_events",
    (
        CoverPointDef(
            "enq_pair",
            {
                "none": Bin.values(0),
                "p0_only": Bin.values(1),
                "p1_only": Bin.values(2),
                "both": Bin.values(3),
            },
            description="C-ENQ-LATCH|Q-ENQ|S-ENQ-BOTH",
        ),
        CoverPointDef(
            "flush_with_enq",
            {"none": Bin.values(0), "suppressed": Bin.values(1)},
            description="C-ENQ-LATCH|Q-ENQ|S-ENQ-FLUSH-SUP",
        ),
        CoverPointDef(
            "selected_source",
            {"none": Bin.values(0), "enq_entry": Bin.values(1), "fast_entry": Bin.values(2)},
            description="C-DEQ-ORDER|Q-DEQ|S-DEQ-FASTPRI",
        ),
        CoverPointDef(
            "fast_priority_suppressed",
            {"not_applicable": Bin.values(0), "enq_blocked_by_fast": Bin.values(1)},
            description="C-DEQ-ORDER|Q-DEQ|S-DEQ-FASTPRI",
        ),
        CoverPointDef(
            "issued_hold",
            {"not_issued": Bin.values(0), "held_ge1": Bin.values(1), "held_ge4": Bin.values(2)},
            description="C-DEQ-ORDER|Q-DEQ|S-DEQ-NOREPEAT",
        ),
        CoverPointDef(
            "transfer_free_slots",
            {
                "full_0": Bin.values(0),
                "one_1": Bin.values(1),
                "two_2": Bin.values(2),
                "three_plus": Bin.range(3, 18),
            },
            description="C-TRANSFER-SELECT|Q-TRANSFER|S-TRANS-DECOUPLE",
        ),
        CoverPointDef(
            "resp_result",
            {
                "none": Bin.values(0),
                "success": Bin.values(1),
                "fail": Bin.values(2),
                "src_cancel": Bin.values(3),
            },
            description="C-RESP-RELEASE|Q-RESP|S-RESP-SUCCESS",
        ),
        CoverPointDef(
            "resp_channel",
            {
                "none": Bin.values(0),
                "is0": Bin.values(1),
                "is1": Bin.values(2),
                "ex0": Bin.values(3),
                "ex1": Bin.values(4),
            },
            description="C-RESP-RELEASE|Q-RESP|S-RESP-WRONG-CH",
        ),
        CoverPointDef(
            "flush_match_class",
            {
                "none": Bin.values(0),
                "level": Bin.values(1),
                "same_flag_younger": Bin.values(2),
                "diff_flag": Bin.values(3),
                "former_promote": Bin.values(4),
                "keep": Bin.values(5),
            },
            description="C-FLUSH|Q-FLUSH|S-FLUSH-KEEP",
        ),
        CoverPointDef(
            "wakeup_lane",
            {
                "none": Bin.values(0),
                "m2": Bin.values(1),
                "m2d1": Bin.values(2),
                "m4": Bin.values(3),
            },
            description="C-WAKEUP-READY|Q-WAKEUP|S-WAKE-M2",
        ),
        CoverPointDef(
            "priority_conflict",
            {
                "none": Bin.values(0),
                "enq_only": Bin.values(1),
                "fast_only": Bin.values(2),
                "both_fast_wins": Bin.values(3),
            },
            description="C-DEQ-ORDER|Q-DEQ|S-DEQ-FASTPRI|cross:enq-vs-fast",
        ),
        CoverPointDef(
            "resp_flush_same",
            {
                "none": Bin.values(0),
                "success_and_flush": Bin.values(1),
                "other_and_flush": Bin.values(2),
            },
            description="C-RESP-RELEASE|Q-RESP|S-RESP-FLUSH-SAME|cross:resp-vs-flush",
        ),
        CoverPointDef(
            "reset_with_event",
            {
                "none": Bin.values(0),
                "reset_with_enq": Bin.values(1),
                "reset_with_flush": Bin.values(2),
                "reset_with_issue": Bin.values(3),
            },
            description="C-RESET|Q-RESET|S-RESET-PRI|cross:reset-vs-event",
        ),
        CoverPointDef(
            "reset_state",
            {"released": Bin.values(0), "active": Bin.values(1)},
            description="C-RESET|Q-RESET|S-RESET-DURING-ENQ",
        ),
    ),
    description=(
        "Monitor-sampled derived identity/outcome events. Fields are derived from "
        "real ports (see EVENT_FIELDS) inside the monitor; no internal DUT state is "
        "read as an oracle."
    ),
)

# ---------------------------------------------------------------------------
# Auxiliary self-check group: never enters the formal functional JSON.
# ---------------------------------------------------------------------------

COV_SELFTEST = CoverGroupDef(
    "cov_selftest",
    (
        CoverPointDef(
            "valid_num",
            {"empty": Bin.values(0), "low": Bin.range(1, 2), "high": Bin.range(3, 20)},
            description="SELFTEST|C-CAPACITY|Q-CAPACITY",
        ),
        _binary("can_accept", "blocked", "ready", "SELFTEST|C-CAPACITY|Q-CAPACITY"),
        _binary("deq_valid", "idle", "issue", "SELFTEST|C-DEQ-ORDER|Q-DEQ"),
    ),
    description="Local bind/sample self-check only; capture=False, not functional credit.",
)

SIGNAL_GROUPS = {
    "cov_normal": COV_NORMAL,
    "cov_capacity": COV_CAPACITY,
    "cov_flush": COV_FLUSH,
    "cov_reset": COV_RESET,
}

# cov_bypass observes the deq bypass fields only while a micro-op is actually
# issued.  Because the registered ``issued`` bit deasserts the deq mux right
# after the issuing edge, the bound rising-edge sampler does not see those
# values; this group is sampled by the monitor from the same issue-edge
# snapshot that the scenarios compare, so every bin reflects a real issue.
MONITOR_GROUPS = {
    "cov_bypass": COV_BYPASS,
}

EVENT_GROUP = COV_EVENTS
AUXILIARY_GROUPS = {"cov_selftest": COV_SELFTEST}

# group instance -> coverpoint name -> real DUT port attribute
SIGNAL_BINDINGS: Mapping[str, Mapping[str, str]] = {
    "cov_normal": {
        "enq0_valid": "in_enq_0_valid",
        "enq1_valid": "in_enq_1_valid",
        "flush_valid": "in_flush_valid",
        "deq_valid": "out_deq_0_valid",
        "valid_num": "out_validNum",
        "can_accept": "out_canAccept",
        "fu14": "out_deq_0_bits_fuType",
        "fu23": "out_deq_0_bits_fuType",
        "latency": "out_deq_0_bits_latency",
        "reset": "reset",
    },
    "cov_capacity": {
        "valid_num": "out_validNum",
        "can_accept": "out_canAccept",
        "busy_out_valid": "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid",
        "busy_bits": "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_bits",
        "non_fixed_lat": "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueueNonFixedLatFu_0",
    },
    "cov_bypass": {
        "bypass_delay_0": "out_deq_0_bits_bypassDelay_0",
        "bypass_delay_1": "out_deq_0_bits_bypassDelay_1",
        "bypass_delay_2": "out_deq_0_bits_bypassDelay_2",
        "bypass_source_0": "out_deq_0_bits_bypassSource_0_idx",
        "bypass_source_1": "out_deq_0_bits_bypassSource_1_idx",
        "bypass_source_2": "out_deq_0_bits_bypassSource_2_idx",
        "fma_src3_wait": "out_deq_0_bits_fmaSrc3Wait",
        "fma_src3_load_m4": "out_deq_0_bits_fmaSrc3LoadM4",
    },
    "cov_flush": {
        "flush_valid": "in_flush_valid",
        "flush_level": "in_flush_bits_level",
        "flush_flag": "in_flush_bits_robIdx_flag",
        "flush_isformer": "in_flush_bits_robIdx_isFormer",
        "flush_value": "in_flush_bits_robIdx_value",
    },
    "cov_reset": {
        "reset": "reset",
        "valid_num": "out_validNum",
        "can_accept": "out_canAccept",
        "deq_valid": "out_deq_0_valid",
        "busy_out_valid": "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid",
    },
}

# ---------------------------------------------------------------------------
# Traceability: group -> requirement / checkpoint / scenario / behavior family
# ---------------------------------------------------------------------------

GROUP_TRACEABILITY = (
    {
        "group": "cov_normal",
        "goal": "COV-NORMAL",
        "behavior_families": ("G-ENQ", "G-DEQ", "G-DEQ-SUPPRESS"),
        "requirements": ("Q-ENQ", "Q-DEQ", "Q-DEQ-SUPPRESS", "Q-CAPACITY"),
        "checkpoints": ("C-ENQ-LATCH", "C-DEQ-ORDER", "C-DEQ-SUPPRESS"),
        "scenarios": (
            "S-ENQ-P0P1",
            "S-ENQ-BOTH",
            "S-ENQ-FLUSH-SUP",
            "S-DEQ-FASTPRI",
            "S-DEQ-OLDEST",
            "S-DEQ-PAYLOAD",
            "S-SUP-COMBO",
            "S-SUP-BUSYBITS",
        ),
        "observer": "direct exported ports sampled on the rising edge",
    },
    {
        "group": "cov_capacity",
        "goal": "COV-CAPACITY",
        "behavior_families": ("G-CAPACITY", "G-DEQ-SUPPRESS"),
        "requirements": ("Q-CAPACITY", "Q-DEQ-SUPPRESS"),
        "checkpoints": ("C-CAPACITY", "C-DEQ-SUPPRESS"),
        "scenarios": (
            "S-CAP-THRESHOLD",
            "S-CAP-FULL",
            "S-CAP-RECOVER",
            "S-TRANS-DECOUPLE",
            "S-SUP-COMBO",
            "S-SUP-BUSYBITS",
        ),
        "observer": "out_canAccept / out_validNum / busy-table outputs",
    },
    {
        "group": "cov_bypass",
        "goal": "COV-BYPASS",
        "behavior_families": ("G-WAKEUP",),
        "requirements": ("Q-WAKEUP",),
        "checkpoints": ("C-WAKEUP-READY",),
        "scenarios": (
            "S-WAKE-M2",
            "S-WAKE-M2D1",
            "S-WAKE-M4",
            "S-WAKE-FIELDS",
            "S-WAKE-CANCEL-PRI",
            "S-WAKE-NORELEASE",
        ),
        "observer": "deq.bypassDelay/bypassSource/fmaSrc3 fields",
    },
    {
        "group": "cov_flush",
        "goal": "COV-FLUSH",
        "behavior_families": ("G-FLUSH", "G-ENQ"),
        "requirements": ("Q-FLUSH", "Q-ENQ"),
        "checkpoints": ("C-FLUSH", "C-ENQ-LATCH"),
        "scenarios": (
            "S-FLUSH-LEVEL",
            "S-FLUSH-SAME-Y",
            "S-FLUSH-DIFF",
            "S-FLUSH-FORMER",
            "S-FLUSH-KEEP",
            "S-FLUSH-SUPENQ",
            "S-FLUSH-PRI",
            "S-ENQ-FLUSH-SUP",
        ),
        "observer": "flush input dimensions at the sampled edge",
    },
    {
        "group": "cov_reset",
        "goal": "COV-RESET",
        "behavior_families": ("G-RESET",),
        "requirements": ("Q-RESET",),
        "checkpoints": ("C-RESET",),
        "scenarios": (
            "S-RESET-ASYNC",
            "S-RESET-FULL",
            "S-RESET-REACC",
            "S-RESET-DURING-ENQ",
            "S-RESET-PRI",
        ),
        "observer": "reset plus empty-state outputs",
    },
    {
        "group": "cov_events",
        "goal": "COV-EVENTS",
        "behavior_families": ("G-ENQ", "G-TRANSFER", "G-DEQ", "G-WAKEUP", "G-RESP", "G-FLUSH", "G-RESET"),
        "requirements": ("Q-ENQ", "Q-TRANSFER", "Q-DEQ", "Q-WAKEUP", "Q-RESP", "Q-FLUSH", "Q-RESET"),
        "checkpoints": (
            "C-ENQ-LATCH",
            "C-TRANSFER-SELECT",
            "C-DEQ-ORDER",
            "C-WAKEUP-READY",
            "C-RESP-RELEASE",
            "C-FLUSH",
            "C-RESET",
        ),
        "scenarios": (
            "S-ENQ-BOTH",
            "S-TRANS-FILL",
            "S-TRANS-DECOUPLE",
            "S-DEQ-FASTPRI",
            "S-DEQ-NOREPEAT",
            "S-WAKE-M2",
            "S-WAKE-M2D1",
            "S-WAKE-M4",
            "S-RESP-SUCCESS",
            "S-RESP-FAIL",
            "S-RESP-SRC-CANCEL",
            "S-RESP-WRONG-CH",
            "S-FLUSH-LEVEL",
            "S-FLUSH-SAME-Y",
            "S-FLUSH-DIFF",
            "S-FLUSH-FORMER",
            "S-FLUSH-KEEP",
            "S-RESET-DURING-ENQ",
        ),
        "observer": "monitor snapshot derived from real ports (see EVENT_FIELDS)",
    },
)

# Per-group legal stimulus / sampling phase / validity / comparison location.
COVERAGE_POINT_SEMANTICS = {
    "cov_normal": {
        "legal_stimulus": "S-ENQ-*, S-DEQ-*, S-SUP-* legal enq/wakeup/response history",
        "sample_phase": "every posedge clock; combinational outputs and deq bits read in-cycle",
        "valid_condition": "reset released, flush/enq/wakeup/response obey Q-ENV and timer channel rules",
        "comparison": "env checker + scenario tests assert deq payload/order/suppress per C-ENQ-LATCH/C-DEQ-*",
        "completion_obligation": "every accepted enq either issued with compared payload or legally flushed",
        "response_domain": "issue / suppress busy / long-latency no-repeat",
    },
    "cov_capacity": {
        "legal_stimulus": "S-CAP-THRESHOLD/FULL/RECOVER, S-TRANS-DECOUPLE fill/release history",
        "sample_phase": "every posedge clock; combinational status/busy outputs stable",
        "valid_condition": "reset released; occupancy built only by legal enq and released by matched responses",
        "comparison": "env occupancy model predicts validNum/canAccept/busy per C-CAPACITY",
        "completion_obligation": "occupancy and threshold agree with the independent model at 0/1/2 free slots and full",
        "response_domain": "normal occupancy / backpressure / recovery",
    },
    "cov_bypass": {
        "legal_stimulus": "S-WAKE-M2/M2D1/M4/FIELDS/NORELEASE with one lane per psrc per cycle",
        "sample_phase": "posedge clock for state updates; same-cycle deq bits for bypass fields",
        "valid_condition": "pdest matches psrc; per-psrc single lane (OPEN-WAKE-01); M4 only src2",
        "comparison": "independent readiness/bypass model checks bypassDelay/source/loadDependency/fmaSrc3",
        "completion_obligation": "all-sources-ready sequence settled; no issue before ready; wakeup releases nothing",
        "response_domain": "ready after wakeup / source-only update / multi-lane out-of-domain",
    },
    "cov_flush": {
        "legal_stimulus": "S-FLUSH-LEVEL/SAME-Y/DIFF/FORMER/KEEP/SUPENQ/PRI with varied robIdx",
        "sample_phase": "posedge clock of flush commit; inspect next-cycle deq and validNum",
        "valid_condition": "flush carries full robIdx/level; non-matching entries must be legal",
        "comparison": "independent robIdx cancel expression predicts cancelled/kept set per C-FLUSH",
        "completion_obligation": "matched entries gone, non-matched still issue, same-cycle enq suppressed",
        "response_domain": "cancel / keep / suppress / same-cycle priority",
    },
    "cov_reset": {
        "legal_stimulus": "S-RESET-ASYNC/FULL/REACC/DURING-ENQ/PRI, empty and full pre-states",
        "sample_phase": "asynchronous (no clock edge required) and first posedge after release",
        "valid_condition": "reset is high-active async; apply during idle/full and during enq/flush/issue",
        "comparison": "independent empty-state expectation checks deq.valid/busyOut/validNum/canAccept",
        "completion_obligation": "empty during reset, no residual old payload after release, new enq accepted",
        "response_domain": "async clear / release re-accept / reset priority",
    },
    "cov_events": {
        "legal_stimulus": "monitor snapshots from the legal histories of all S-* scenarios",
        "sample_phase": "one snapshot per accepted/issued/response/flush/reset event at posedge clock",
        "valid_condition": "snapshot fields derived only from real ports and legal input history (EVENT_FIELDS)",
        "comparison": "monitor/checker records the same event used for the independent expected result",
        "completion_obligation": "event classes reconcile with issued/compared or legally cancelled transactions",
        "response_domain": "identity, aging order, response result, cross-event priority",
    },
}

# Monitor snapshot field -> real ports it is derived from (no internal state).
EVENT_FIELDS: Mapping[str, tuple[str, ...]] = {
    "enq_pair": ("in_enq_0_valid", "in_enq_1_valid"),
    "flush_with_enq": ("in_flush_valid", "in_enq_0_valid", "in_enq_1_valid"),
    "selected_source": ("out_deq_0_valid", "out_deq_0_bits_psrc_0", "out_deq_0_bits_pdest"),
    "fast_priority_suppressed": ("out_deq_0_valid", "out_deq_0_bits_psrc_0"),
    "issued_hold": ("out_deq_0_valid", "out_validNum"),
    "transfer_free_slots": ("out_validNum", "out_canAccept"),
    "resp_result": (
        "in_resps_is0_0_success",
        "in_resps_is0_0_fail",
        "in_resps_is0_0_srcCancel_0",
        "in_resps_is1_0_success",
        "in_resps_is1_0_fail",
        "in_resps_is1_0_srcCancel_0",
        "in_resps_ex0_0_success",
        "in_resps_ex0_0_fail",
        "in_resps_ex0_0_srcCancel_0",
        "in_resps_ex1_0_success",
        "in_resps_ex1_0_fail",
        "in_resps_ex1_0_srcCancel_0",
    ),
    "resp_channel": (
        "in_resps_is0_0_success",
        "in_resps_is1_0_success",
        "in_resps_ex0_0_success",
        "in_resps_ex1_0_success",
    ),
    "flush_match_class": ("in_flush_valid", "in_flush_bits_robIdx_flag", "in_flush_bits_robIdx_value"),
    "priority_conflict": (
        "out_deq_0_valid",
        "in_enq_0_valid",
        "in_enq_1_valid",
        "in_flush_valid",
        "in_wakeup_fpWbM2Vec_0_wen",
        "out_validNum",
    ),
    "resp_flush_same": (
        "in_flush_valid",
        "in_resps_is0_0_success",
        "in_resps_is1_0_success",
        "in_resps_ex0_0_success",
        "in_resps_ex1_0_success",
        "in_resps_is0_0_fail",
        "in_resps_is1_0_fail",
        "in_resps_ex0_0_fail",
        "in_resps_ex1_0_fail",
    ),
    "reset_with_event": (
        "reset",
        "in_enq_0_valid",
        "in_enq_1_valid",
        "in_flush_valid",
        "out_deq_0_valid",
    ),
    "wakeup_lane": (
        "in_wakeup_fpWbM2Vec_0_wen",
        "in_wakeup_fpWbM2D1Vec_0_wen",
        "in_wakeup_fpWbM4Vec_0_wen",
    ),
    "reset_state": ("reset",),
}


def _instance_name(group_name: str, suffix: str) -> str:
    return f"{group_name}.{DUT}.{suffix}"


def instantiate_signal_groups(
    dut, clock, *, suffix: str = "default", capture: bool = True
) -> dict:
    """Instantiate and bind every formal signal group to real DUT ports.

    Returns ``{group_name: CoverGroup}``.  The caller hands the values to
    ``Execution(backend, coverage=list(values))`` so native sampling runs on the
    real DUT clock edge.  No bin is marked hit here.
    """
    groups = {}
    for group_name, definition in SIGNAL_GROUPS.items():
        group = definition.instantiate(
            _instance_name(group_name, suffix),
            capture=capture,
        )
        fields = {
            point: getattr(dut, port)
            for point, port in SIGNAL_BINDINGS[group_name].items()
        }
        group.bind(
            trigger=RisingEdge(clock),
            fields=fields,
            strategy="auto",
            contract=f"{DUT}:{VARIANT}:{RTL_BASELINE}:{group_name}",
        )
        groups[group_name] = group
    return groups


def make_event_group(*, suffix: str = "default"):
    """Instantiate the monitor-sampled event group (no port binding)."""
    return EVENT_GROUP.instantiate(_instance_name("cov_events", suffix), capture=True)


def sample_event(group, snapshot: Mapping[str, int]):
    """Feed one monitor snapshot (keys from ``EVENT_FIELDS``) to the event group."""
    unknown = set(snapshot) - set(EVENT_FIELDS)
    if unknown:
        raise ValueError(f"unknown event snapshot fields: {sorted(unknown)}")
    return group.sample(dict(snapshot))


# cov_bypass coverpoint -> real deq.bits field observed on an issuing edge.
_BYPASS_FIELDS: Mapping[str, str] = {
    "bypass_delay_0": "bypassDelay_0",
    "bypass_delay_1": "bypassDelay_1",
    "bypass_delay_2": "bypassDelay_2",
    "bypass_source_0": "bypassSource_0_idx",
    "bypass_source_1": "bypassSource_1_idx",
    "bypass_source_2": "bypassSource_2_idx",
    "fma_src3_wait": "fmaSrc3Wait",
    "fma_src3_load_m4": "fmaSrc3LoadM4",
}


def make_bypass_group(*, suffix: str = "default"):
    """Instantiate the monitor-sampled cov_bypass group (no port binding)."""
    return COV_BYPASS.instantiate(_instance_name("cov_bypass", suffix), capture=True)


def sample_bypass(group, bits: Mapping[str, int]):
    """Feed one issued deq ``bits`` snapshot to the cov_bypass group."""
    values = {point: int(bits.get(key, 0)) for point, key in _BYPASS_FIELDS.items()}
    return group.sample(values)


def make_selftest_group(dut, clock, *, suffix: str = "default"):
    """Instantiate the capture=False auxiliary group bound to the real DUT."""
    group = COV_SELFTEST.instantiate(
        _instance_name("cov_selftest", suffix),
        capture=False,
    )
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "valid_num": dut.out_validNum,
            "can_accept": dut.out_canAccept,
            "deq_valid": dut.out_deq_0_valid,
        },
        strategy="auto",
        contract=f"{DUT}:{VARIANT}:{RTL_BASELINE}:cov_selftest",
    )
    return group


def build_execution(backend, dut, clock, *, suffix: str = "default") -> Execution:
    """Return the Execution wiring formal signal groups for the environment."""
    return Execution(
        backend,
        coverage=list(instantiate_signal_groups(dut, clock, suffix=suffix).values()),
    )


def definition_consistency_errors() -> list[str]:
    """Static self-check of group/bin/traceability bookkeeping.

    This only proves the model's IDs and bins are internally consistent; it does
    not prove any bin was observed or that the DUT behaves correctly.
    """
    errors: list[str] = []
    formal = {**SIGNAL_GROUPS, **MONITOR_GROUPS, EVENT_GROUP.name: EVENT_GROUP}
    for name in set(formal) | set(AUXILIARY_GROUPS):
        if not name:
            errors.append("empty group name")
    covered_points = {cp.name for cps in formal.values() for cp in cps.points}
    for group_name, definition in formal.items():
        if not definition.points:
            errors.append(f"{group_name}: no coverpoints")
        for cp in definition.points:
            if not cp.bins:
                errors.append(f"{group_name}.{cp.name}: no bins")
            if not (cp.description or "").strip():
                errors.append(f"{group_name}.{cp.name}: missing description")
    trace_groups = {entry["group"] for entry in GROUP_TRACEABILITY}
    if trace_groups != set(formal):
        errors.append(
            f"traceability groups {sorted(trace_groups)} != formal groups {sorted(formal)}"
        )
    covered_checkpoints: set[str] = set()
    for entry in GROUP_TRACEABILITY:
        for cid in entry["checkpoints"]:
            if cid not in _CHECKPOINTS:
                errors.append(f"{entry['group']}: unknown checkpoint {cid}")
            covered_checkpoints.add(cid)
        for rid in entry["requirements"]:
            if rid not in _REQUIREMENTS:
                errors.append(f"{entry['group']}: unknown requirement {rid}")
    missing_checkpoints = (
        set(_CHECKPOINTS) - set(_NON_FUNCTIONAL_CHECKPOINTS) - covered_checkpoints
    )
    if missing_checkpoints:
        errors.append(f"checkpoints without a group: {sorted(missing_checkpoints)}")
    for field, ports in EVENT_FIELDS.items():
        if not ports:
            errors.append(f"event field {field}: no port provenance")
    required_semantics = (
        "legal_stimulus",
        "sample_phase",
        "valid_condition",
        "comparison",
        "completion_obligation",
        "response_domain",
    )
    for group_name in formal:
        entry = COVERAGE_POINT_SEMANTICS.get(group_name)
        if not entry:
            errors.append(f"{group_name}: missing COVERAGE_POINT_SEMANTICS")
            continue
        for key in required_semantics:
            if not str(entry.get(key, "")).strip():
                errors.append(f"{group_name}: missing semantics {key}")
    cross_points = {
        cp.name
        for definition in formal.values()
        for cp in definition.points
        if "cross:" in (cp.description or "")
    }
    if not cross_points:
        errors.append("no declared cross coverpoints")
    if not covered_points:
        errors.append("no coverpoints declared")
    return errors


__all__ = [
    "DUT",
    "VARIANT",
    "RTL_BASELINE",
    "COV_NORMAL",
    "COV_CAPACITY",
    "COV_BYPASS",
    "COV_FLUSH",
    "COV_RESET",
    "COV_EVENTS",
    "COV_SELFTEST",
    "SIGNAL_GROUPS",
    "MONITOR_GROUPS",
    "AUXILIARY_GROUPS",
    "SIGNAL_BINDINGS",
    "GROUP_TRACEABILITY",
    "COVERAGE_POINT_SEMANTICS",
    "EVENT_FIELDS",
    "EVENT_GROUP",
    "instantiate_signal_groups",
    "make_event_group",
    "sample_event",
    "make_bypass_group",
    "sample_bypass",
    "make_selftest_group",
    "build_execution",
    "definition_consistency_errors",
]
