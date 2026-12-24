"""Functional coverage model for the WbDataPath two-stage write-back slice.

Frozen RTL baseline: ``a0c2a26cb``
(``rtl_sha256=94eede47ba3a6bac5ea3b20e62534b8b1aa5733d2890fb26c5616b2a2099c724``).

Source of truth
---------------
* Design contract: ``docs/spec/design/WbDataPath.md``
  (behavior groups ``G-WEN``/``G-LANE``/``G-PAYLOAD``/``G-WB1``/``G-RESET``/
  ``G-INPUT`` and checkpoints ``C-*``).
* Verification contract: ``docs/spec/verification/WbDataPath.md``
  (scenarios ``S-*`` and the B1-B16 category/outcome matrix).

This module only declares coverage groups, bins and the sampling/reporting
interfaces.  It does not run the DUT, does not compare transactions and does
not claim that any bin was actually hit.  Hits are produced later when the
environment/monitor feeds real snapshots and the formal coverage report is
read from a signed full run.

Binding model (one sampling path per group)
-------------------------------------------
* Every cover point is expressed over a *derived monitor field* (an integer
  code).  The environment monitor owns the legal stimulus history and computes
  these codes from the real input/output snapshot at ``posedge clock`` (or
  immediately after an asynchronous reset assertion).  It then calls
  :func:`sample_transaction`.  This keeps a single transaction-snapshot
  sampling path for the formal groups.
* ``AUX_GROUPS`` are self-check groups.  They are always instantiated with
  ``capture=False`` through :func:`instantiate_aux` so they never enter the
  formal functional coverage JSON.  They are used by the environment for local
  assertions (``group.report()``) only.
* Signal-level groups (for example a future input-contract sampler) can be
  bound with ``RisingEdge(clock)`` via :func:`bind_signal_group` and wrapped in
  :func:`build_execution`; no such binding is claimed here.

Open / non-dynamic obligations
------------------------------
* ``R-RESET-EDGE`` / ``C-RESET-EDGE`` stays *open*.  It is modeled only by the
  auxiliary group ``wb0_reset_edge_aux`` (``capture=False``) and is listed in
  :data:`EXCLUDED_FROM_FORMAL_GOAL`; it must never be counted as formal
  functional coverage credit.
* ``R-OPEN-WEN-FACT`` / ``C-OPEN-WEN-FACT`` is a non-dynamic source fact
  (formal / manual review of the dual-edge ``wb0`` write-enable block).  It has
  no dynamic coverage group and is recorded as excluded in
  :data:`EXCLUDED_FROM_FORMAL_GOAL`.
* ``S-INPUT-CONTRACT`` is a producer/input assumption.  It is sampled only by
  the auxiliary group ``wb0_input_contract_aux`` (``capture=False``) and is not
  DUT output coverage credit.

Lane identity is fixed by the independent document and is *not* re-derived
from RTL scan order: ``L0<-in_fromExus_0_6_0``, ``L1<-0_7_0``, ``L2<-0_8_0``,
``L3<-2_0_0``, ``L4<-2_1_0``, ``L5<-2_2_0``, ``L6<-2_3_0``.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

# ---------------------------------------------------------------------------
# Shared field code books (consumed by the environment monitor/checker)
# ---------------------------------------------------------------------------

LANE_CODES = {f"L{i}": i for i in range(7)}

# Derived write-enable transition codes.
WEN_HOLD = 0
WEN_RISE = 1
WEN_FALL = 2

# Derived payload / wb1 data classification codes.
DATA_ZERO = 0
DATA_ONES = 1
DATA_ALTERNATING = 2
DATA_OTHER = 3

# Derived hold-window span codes.
HOLD_SINGLE = 1
HOLD_MULTI = 2

# Derived back-to-back pattern codes.
B2B_BACK_TO_BACK = 1
B2B_SINGLE = 2
B2B_IDLE = 3

# Derived lane isolation event codes.
LANE_SINGLE_UPDATE = 1
LANE_OTHER_HOLD = 2
LANE_MULTI_SAME_CYCLE = 3

# Derived reset assertion phase codes (same-cycle belongs to the open aux group).
RESET_BEFORE_EDGE = 1
RESET_AFTER_EDGE = 2

# Derived recovery write codes.
RECOVERY_FIRST = 1
RECOVERY_LATER = 2

# Derived "unchanged by reset" codes.
RESET_VALUE_KEPT = 1
RESET_VALUE_CHANGED = 0


def _lane_bins():
    return {name: Bin.values(code) for name, code in LANE_CODES.items()}


def _bins(mapping):
    """Build ``{bin_name: BinSpec}`` from ``{bin_name: integer_code}``."""
    return {name: Bin.values(code) for name, code in mapping.items()}


# ---------------------------------------------------------------------------
# Formal functional coverage groups (one per behavior family)
# ---------------------------------------------------------------------------

WEN_REG_DEF = CoverGroupDef(
    "wb0_wen_reg",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-WEN-REG: fixed lane identity L0..L6",
        ),
        CoverPointDef(
            "wen_level",
            _bins({"low": 0, "high": 1}),
            description="C-WEN-REG/S-WEN-REG: registered out_wb0_*_wen level",
        ),
        CoverPointDef(
            "wen_delta",
            _bins({"hold": WEN_HOLD, "rise": WEN_RISE, "fall": WEN_FALL}),
            description="C-WEN-REG/S-WEN-REG: 0->1, 1->0 and hold at a sampled edge",
        ),
    ),
)

PAYLOAD_CAPTURE_DEF = CoverGroupDef(
    "wb0_payload_capture",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-PAYLOAD-CAPTURE: fixed lane identity L0..L6",
        ),
        CoverPointDef(
            "capture",
            _bins({"captured": 1, "not_captured": 0}),
            description="C-PAYLOAD-CAPTURE/S-PAYLOAD-CAPTURE: input wen=1 capture window",
        ),
        CoverPointDef(
            "pdest_class",
            _bins({"pdest_zero": 0, "pdest_max": 0x7F}),
            description="C-PAYLOAD-CAPTURE/S-PAYLOAD-B2B-BOUNDARY: pdest 0 and 0x7f",
        ),
        CoverPointDef(
            "data_class",
            _bins(
                {
                    "zero": DATA_ZERO,
                    "ones": DATA_ONES,
                    "alternating": DATA_ALTERNATING,
                    "other": DATA_OTHER,
                }
            ),
            description="C-PAYLOAD-CAPTURE/S-PAYLOAD-B2B-BOUNDARY: 128-bit data patterns",
        ),
    ),
)

PAYLOAD_HOLD_DEF = CoverGroupDef(
    "wb0_payload_hold",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-PAYLOAD-HOLD: fixed lane identity L0..L6",
        ),
        CoverPointDef(
            "hold_span",
            _bins({"single": HOLD_SINGLE, "multi": HOLD_MULTI}),
            description="C-PAYLOAD-HOLD/S-PAYLOAD-HOLD: single and multi empty cycles",
        ),
    ),
)

WB1_UPDATE_DEF = CoverGroupDef(
    "wb1_data_update",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-WB1-UPDATE: fixed lane identity L0..L6",
        ),
        CoverPointDef(
            "wb1_event",
            _bins({"update": 1, "hold": 0}),
            description="C-WB1-UPDATE/S-WB1-UPDATE: wb1 updates only from prior wb0 wen=1",
        ),
        CoverPointDef(
            "data_class",
            _bins(
                {
                    "zero": DATA_ZERO,
                    "ones": DATA_ONES,
                    "alternating": DATA_ALTERNATING,
                    "other": DATA_OTHER,
                }
            ),
            description="C-WB1-UPDATE/S-WB1-B2B-BOUNDARY: 128-bit wb1 data patterns",
        ),
    ),
)

WB1_HOLD_DEF = CoverGroupDef(
    "wb1_data_hold",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-WB1-HOLD: fixed lane identity L0..L6",
        ),
        CoverPointDef(
            "hold_span",
            _bins({"single": HOLD_SINGLE, "multi": HOLD_MULTI}),
            description="C-WB1-HOLD/S-WB1-HOLD: single and multi wb0-wen=0 cycles",
        ),
    ),
)

LANE_MAP_DEF = CoverGroupDef(
    "lane_map",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-LANE-MAP/S-LANE-MAP: L0..L6 fixed input-to-output mapping",
        ),
        CoverPointDef(
            "inject",
            _bins({"injected": 1, "idle": 0}),
            description="C-LANE-MAP/S-LANE-MAP: single-lane injection and idle windows",
        ),
    ),
)

LANE_INDEP_DEF = CoverGroupDef(
    "lane_independent",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-LANE-INDEP: every lane checked independently",
        ),
        CoverPointDef(
            "isolation",
            _bins(
                {
                    "single_update": LANE_SINGLE_UPDATE,
                    "other_hold": LANE_OTHER_HOLD,
                    "multi_same_cycle": LANE_MULTI_SAME_CYCLE,
                }
            ),
            description="C-LANE-INDEP/S-LANE-INDEP: single update, other hold, 7-lane same cycle",
        ),
    ),
)

B2B_BOUNDARY_DEF = CoverGroupDef(
    "b2b_boundary",
    (
        CoverPointDef(
            "pattern",
            _bins(
                {
                    "back_to_back": B2B_BACK_TO_BACK,
                    "single": B2B_SINGLE,
                    "idle": B2B_IDLE,
                }
            ),
            description="C-PAYLOAD-CAPTURE,C-WB1-UPDATE: back-to-back and empty-cycle boundary",
        ),
        CoverPointDef(
            "payload_class",
            _bins(
                {
                    "zero": DATA_ZERO,
                    "ones": DATA_ONES,
                    "alternating": DATA_ALTERNATING,
                    "other": DATA_OTHER,
                }
            ),
            description="S-PAYLOAD-B2B-BOUNDARY,S-WB1-B2B-BOUNDARY: 128-bit all-zero/all-one/alt",
        ),
    ),
)

RESET_WEN_DEF = CoverGroupDef(
    "reset_wen",
    (
        CoverPointDef(
            "assert_phase",
            _bins({"before_edge": RESET_BEFORE_EDGE, "after_edge": RESET_AFTER_EDGE}),
            description="C-RESET-WEN/S-RESET-WEN: reset assertion phase (same-cycle -> open aux)",
        ),
        CoverPointDef(
            "wen_cleared",
            _bins({"cleared": 1}),
            description=(
                "C-RESET-WEN: all 7 out_wb0_*_wen immediately cleared.  The opposite "
                "outcome is a contract violation enforced by WbDataPathChecker."
                "check_reset_assert, not a legal stimulus bin (a correct DUT can "
                "never reach it, so it is not a cover bin)."
            ),
        ),
    ),
)

RESET_RECOVERY_DEF = CoverGroupDef(
    "reset_recovery",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-RESET-RECOVERY: fixed lane identity L0..L6",
        ),
        CoverPointDef(
            "recovery_write",
            _bins({"first": RECOVERY_FIRST, "later": RECOVERY_LATER}),
            description="C-RESET-RECOVERY/S-RESET-RECOVERY: first and later writes after release",
        ),
    ),
)

RESET_DATA_WB0_DEF = CoverGroupDef(
    "reset_data_wb0",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-RESET-DATA-WB0: fixed lane identity L0..L6",
        ),
        CoverPointDef(
            "payload_kept",
            _bins({"kept": RESET_VALUE_KEPT}),
            description=(
                "C-RESET-DATA-WB0/S-RESET-DATA-WB0: wb0 payload not reset-modified. "
                "A rewrite is a contract violation asserted by the scenario and is "
                "not a legal stimulus bin."
            ),
        ),
    ),
)

RESET_DATA_WB1_DEF = CoverGroupDef(
    "reset_data_wb1",
    (
        CoverPointDef(
            "lane",
            _lane_bins(),
            description="C-RESET-DATA-WB1: fixed lane identity L0..L6",
        ),
        CoverPointDef(
            "data_kept",
            _bins({"kept": RESET_VALUE_KEPT}),
            description=(
                "C-RESET-DATA-WB1/S-RESET-DATA-WB1: wb1 data not reset-modified. "
                "A rewrite is a contract violation asserted by the scenario and is "
                "not a legal stimulus bin."
            ),
        ),
    ),
)

FORMAL_GROUPS = (
    WEN_REG_DEF,
    PAYLOAD_CAPTURE_DEF,
    PAYLOAD_HOLD_DEF,
    WB1_UPDATE_DEF,
    WB1_HOLD_DEF,
    LANE_MAP_DEF,
    LANE_INDEP_DEF,
    B2B_BOUNDARY_DEF,
    RESET_WEN_DEF,
    RESET_RECOVERY_DEF,
    RESET_DATA_WB0_DEF,
    RESET_DATA_WB1_DEF,
)


# ---------------------------------------------------------------------------
# Auxiliary self-check groups (capture=False, isolated from formal goal)
# ---------------------------------------------------------------------------

RESET_EDGE_AUX_DEF = CoverGroupDef(
    "wb0_reset_edge_aux",
    (
        CoverPointDef(
            "phase",
            _bins({"before": 1, "same_cycle": 2, "after": 3}),
            description="C-RESET-EDGE (OPEN): reset assertion phase record only",
        ),
        CoverPointDef(
            "wb1_result",
            _bins({"updated": 1, "held": 0}),
            description="C-RESET-EDGE (OPEN): observed wb1 update/hold, no oracle",
        ),
    ),
)

INPUT_CONTRACT_AUX_DEF = CoverGroupDef(
    "wb0_input_contract_aux",
    (
        CoverPointDef(
            "input_legal",
            _bins(
                {
                    "stable_wen1": 1,
                    "reset_wen0": 2,
                    "unstable": 3,
                    "reset_wen1": 4,
                }
            ),
            description="C-INPUT-CONTRACT: producer input assumption audit, not DUT output credit",
        ),
    ),
)

AUX_GROUPS = (
    RESET_EDGE_AUX_DEF,
    INPUT_CONTRACT_AUX_DEF,
)


# ---------------------------------------------------------------------------
# Explicit exclusions from the formal functional-coverage goal
# ---------------------------------------------------------------------------

EXCLUDED_FROM_FORMAL_GOAL = {
    "wb0_reset_edge_aux": {
        "requirement": "R-RESET-EDGE",
        "checkpoint": "C-RESET-EDGE",
        "scenario": "S-RESET-EDGE",
        "status": "open",
        "reason": (
            "Same-cycle reset versus clock-edge wb1 behaviour has no independent "
            "oracle; recorded only by the capture=False auxiliary group until the "
            "interface owner confirms or a directed phase experiment is closed."
        ),
        "next_action": (
            "Keep as open/deferred; do not count as formal functional coverage credit."
        ),
    },
    "wen_fact_static": {
        "requirement": "R-OPEN-WEN-FACT",
        "checkpoint": "C-OPEN-WEN-FACT",
        "scenario": "S-OPEN-WEN-FACT",
        "status": "out-of-domain",
        "reason": (
            "Deterministic-assignment review of the dual-edge wb0 write-enable block "
            "is a formal/manual source-fact obligation, not a dynamic transaction "
            "outcome; no dynamic coverage group is declared."
        ),
        "next_action": (
            "Close OPEN-FACT-WEN-01 with formal assertions or a manual checklist; "
            "never infer it from functional bin hits."
        ),
    },
    "wb0_input_contract_aux": {
        "requirement": "R-INPUT-CONTRACT",
        "checkpoint": "C-INPUT-CONTRACT",
        "scenario": "S-INPUT-CONTRACT",
        "status": "input-assumption",
        "reason": (
            "Producer input stability and reset-period wen=0 are input assumptions, "
            "not DUT output guarantees; sampled only by a capture=False auxiliary group."
        ),
        "next_action": "Keep out of formal DUT output coverage credit.",
    },
}


# ---------------------------------------------------------------------------
# Requirement <-> checkpoint <-> scenario traceability
# ---------------------------------------------------------------------------

TRACEABILITY = {
    "wb0_wen_reg": {
        "behavior_group": "G-WEN",
        "requirements": ["R-WEN-REG"],
        "checkpoints": ["C-WEN-REG"],
        "scenarios": ["S-WEN-REG"],
        "sampling": "transaction snapshot at posedge clock (per lane)",
    },
    "wb0_payload_capture": {
        "behavior_group": "G-PAYLOAD",
        "requirements": ["R-PAYLOAD-CAPTURE"],
        "checkpoints": ["C-PAYLOAD-CAPTURE"],
        "scenarios": ["S-PAYLOAD-CAPTURE", "S-PAYLOAD-B2B-BOUNDARY"],
        "sampling": "transaction snapshot at posedge clock (per lane)",
    },
    "wb0_payload_hold": {
        "behavior_group": "G-PAYLOAD",
        "requirements": ["R-PAYLOAD-HOLD"],
        "checkpoints": ["C-PAYLOAD-HOLD"],
        "scenarios": ["S-PAYLOAD-HOLD"],
        "sampling": "transaction snapshot at posedge clock (per lane)",
    },
    "wb1_data_update": {
        "behavior_group": "G-WB1",
        "requirements": ["R-WB1-UPDATE"],
        "checkpoints": ["C-WB1-UPDATE"],
        "scenarios": ["S-WB1-UPDATE", "S-WB1-B2B-BOUNDARY"],
        "sampling": "transaction snapshot at posedge clock (per lane)",
    },
    "wb1_data_hold": {
        "behavior_group": "G-WB1",
        "requirements": ["R-WB1-HOLD"],
        "checkpoints": ["C-WB1-HOLD"],
        "scenarios": ["S-WB1-HOLD"],
        "sampling": "transaction snapshot at posedge clock (per lane)",
    },
    "lane_map": {
        "behavior_group": "G-LANE",
        "requirements": ["R-LANE-MAP"],
        "checkpoints": ["C-LANE-MAP"],
        "scenarios": ["S-LANE-MAP"],
        "sampling": "transaction snapshot at posedge clock (per lane)",
    },
    "lane_independent": {
        "behavior_group": "G-LANE",
        "requirements": ["R-LANE-INDEP"],
        "checkpoints": ["C-LANE-INDEP"],
        "scenarios": ["S-LANE-INDEP"],
        "sampling": "transaction snapshot at posedge clock (per lane)",
    },
    "b2b_boundary": {
        "behavior_group": "G-PAYLOAD,G-WB1",
        "requirements": ["R-PAYLOAD-CAPTURE", "R-WB1-UPDATE"],
        "checkpoints": ["C-PAYLOAD-CAPTURE", "C-WB1-UPDATE"],
        "scenarios": ["S-PAYLOAD-B2B-BOUNDARY", "S-WB1-B2B-BOUNDARY"],
        "sampling": "transaction snapshot at posedge clock",
    },
    "reset_wen": {
        "behavior_group": "G-RESET",
        "requirements": ["R-RESET-WEN"],
        "checkpoints": ["C-RESET-WEN"],
        "scenarios": ["S-RESET-WEN"],
        "sampling": "asynchronous assertion snapshot (immediate, no clock wait)",
    },
    "reset_recovery": {
        "behavior_group": "G-RESET",
        "requirements": ["R-RESET-RECOVERY"],
        "checkpoints": ["C-RESET-RECOVERY"],
        "scenarios": ["S-RESET-RECOVERY"],
        "sampling": "transaction snapshot at posedge clock after release (per lane)",
    },
    "reset_data_wb0": {
        "behavior_group": "G-RESET",
        "requirements": ["R-RESET-DATA-WB0"],
        "checkpoints": ["C-RESET-DATA-WB0"],
        "scenarios": ["S-RESET-DATA-WB0"],
        "sampling": "transaction snapshot around reset (per lane)",
    },
    "reset_data_wb1": {
        "behavior_group": "G-RESET",
        "requirements": ["R-RESET-DATA-WB1"],
        "checkpoints": ["C-RESET-DATA-WB1"],
        "scenarios": ["S-RESET-DATA-WB1"],
        "sampling": "transaction snapshot around reset (per lane)",
    },
    "wb0_reset_edge_aux": {
        "behavior_group": "G-RESET",
        "requirements": ["R-RESET-EDGE"],
        "checkpoints": ["C-RESET-EDGE"],
        "scenarios": ["S-RESET-EDGE"],
        "sampling": "auxiliary capture=False record; OPEN, no formal credit",
    },
    "wb0_input_contract_aux": {
        "behavior_group": "G-INPUT",
        "requirements": ["R-INPUT-CONTRACT"],
        "checkpoints": ["C-INPUT-CONTRACT"],
        "scenarios": ["S-INPUT-CONTRACT"],
        "sampling": "auxiliary capture=False input-assumption audit",
    },
}


# ---------------------------------------------------------------------------
# Explicit formal sampling field schema (one entry per formal group)
# ---------------------------------------------------------------------------
# The environment monitor must supply exactly these derived fields (integer
# codes) in one transaction snapshot.  Keeping the schema explicit lets the
# batch reconciliation prove that every declared cover point has a sampling
# entry and that no field is silently renamed.
SAMPLE_FIELDS = {
    "wb0_wen_reg": ("lane", "wen_level", "wen_delta"),
    "wb0_payload_capture": ("lane", "capture", "pdest_class", "data_class"),
    "wb0_payload_hold": ("lane", "hold_span"),
    "wb1_data_update": ("lane", "wb1_event", "data_class"),
    "wb1_data_hold": ("lane", "hold_span"),
    "lane_map": ("lane", "inject"),
    "lane_independent": ("lane", "isolation"),
    "b2b_boundary": ("pattern", "payload_class"),
    "reset_wen": ("assert_phase", "wen_cleared"),
    "reset_recovery": ("lane", "recovery_write"),
    "reset_data_wb0": ("lane", "payload_kept"),
    "reset_data_wb1": ("lane", "data_kept"),
}


# ---------------------------------------------------------------------------
# Per-group point specification: legal stimulus, sampling phase, validity and
# the planned independent comparison.  Comparison is NOT performed here; the
# entries name the contract the environment/checker must satisfy later.
# ---------------------------------------------------------------------------

POINT_SPECS = {
    "wb0_wen_reg": {
        "legal_stimulus": (
            "S-WEN-REG: reset=0; drive wb_req.Lk_wen 0->1, 1->0, hold-1 and hold-0 "
            "with pdest/data stable before posedge; k=0..6 in fixed mapping "
            "L0<-in_fromExus_0_6_0, L1<-0_7_0, L2<-0_8_0, L3<-2_0_0, "
            "L4<-2_1_0, L5<-2_2_0, L6<-2_3_0."
        ),
        "sampling_phase": "posedge clock after registered outputs settle, before next input change",
        "valid_condition": "reset=0; compare out_wb0_k_wen with edge-before wb_req.Lk_wen",
        "comparison": "C-WEN-REG: independent 7-lane one-cycle shift oracle; completion closes each injected edge and an wen=0 tail",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "wb0_payload_capture": {
        "legal_stimulus": (
            "S-PAYLOAD-CAPTURE/S-PAYLOAD-B2B-BOUNDARY: reset=0; wb_req.Lk_wen=1 with "
            "distinct pdest (0, 0x7f) and data (zero, ones, alternating, other) stable "
            "before posedge; include back-to-back writes; wen=0 otherwise."
        ),
        "sampling_phase": "posedge clock after capture, aligned with out_wb0_k_wen=1",
        "valid_condition": "reset=0 and input wen=1 at the capture edge; compare pdest/data bit-exact",
        "comparison": "C-PAYLOAD-CAPTURE: independent conditional-capture model; all injected writes compared before empty-cycle close",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "wb0_payload_hold": {
        "legal_stimulus": (
            "S-PAYLOAD-HOLD: reset=0; capture a known pdest/data with wen=1, then hold "
            "wen=0 for one and for several posedges while changing pdest/data at the "
            "input, then end with a new write."
        ),
        "sampling_phase": "each posedge clock inside the wen=0 hold window",
        "valid_condition": "reset=0 and input wen=0; compare held out_wb0 payload only",
        "comparison": "C-PAYLOAD-HOLD: independent hold model; every hold cycle compared, not masked by the next write",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "wb1_data_update": {
        "legal_stimulus": (
            "S-WB1-UPDATE/S-WB1-B2B-BOUNDARY: reset=0; submit wb=1 transactions followed "
            "by an empty cycle, with distinct data values (zero/ones/alternating/other) "
            "and changing pdest; 7 lanes covered."
        ),
        "sampling_phase": "posedge clock one cycle after the qualified wb0 transaction",
        "valid_condition": "reset=0 and prior-cycle out_wb0_k_wen=1; compare out_wb1_k_data only",
        "comparison": "C-WB1-UPDATE: two-stage independent model drives wb1 from prior wb0 history; drain two cycles after the last write",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "wb1_data_hold": {
        "legal_stimulus": (
            "S-WB1-HOLD: reset=0; load a known wb1 value, then keep prior wb0 wen=0 for "
            "one and for several cycles while input data changes, then submit a new write."
        ),
        "sampling_phase": "each posedge clock while the prior wb0 wen is 0",
        "valid_condition": "reset=0 and prior-cycle out_wb0_k_wen=0; compare held out_wb1_k_data",
        "comparison": "C-WB1-HOLD: independent prior-wen hold model; full window compared",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "lane_map": {
        "legal_stimulus": (
            "S-LANE-MAP: reset=0; inject one unique pdest/data on exactly one of "
            "L0..L6 at a time while the other six lanes stay idle with known values."
        ),
        "sampling_phase": "posedge clock after the injected wb0/wb1 values are visible",
        "valid_condition": "reset=0; only the fixed mapped out_wb0_k/out_wb1_k may change",
        "comparison": "C-LANE-MAP: independent fixed mapping table by port name; each lane injected and compared, then drained",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "lane_independent": {
        "legal_stimulus": (
            "S-LANE-INDEP: reset=0; preload all 7 lanes with distinct values, inject a "
            "single lane, then assert wen=1 on all 7 lanes in the same posedge with "
            "distinct pdest/data."
        ),
        "sampling_phase": "posedge clock after single and 7-lane same-cycle injections",
        "valid_condition": "reset=0; injected lanes update, the other six keep known payload",
        "comparison": "C-LANE-INDEP: seven independent lane models; compare all 7 outputs after each round and drain",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "b2b_boundary": {
        "legal_stimulus": (
            "S-PAYLOAD-B2B-BOUNDARY/S-WB1-B2B-BOUNDARY: reset=0; same lane back-to-back "
            "wen=1 for two posedges, then one wen=0 cycle; data includes zero, ones and "
            "alternating; also 7-lane same-cycle different data."
        ),
        "sampling_phase": "posedge clock for both back-to-back writes and the following empty cycle",
        "valid_condition": "reset=0; 128-bit data compared bit-exact; empty cycle holds last value",
        "comparison": "C-PAYLOAD-CAPTURE/C-WB1-UPDATE: transaction-sequence oracle, not a bin-only check",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "reset_wen": {
        "legal_stimulus": (
            "S-RESET-WEN: reset=0 with an in-flight write; asynchronously assert reset "
            "before and after a posedge (same-cycle is deferred to the open aux group) "
            "while holding all input wen=0."
        ),
        "sampling_phase": "immediately after reset assertion, without waiting for a clock edge",
        "valid_condition": "reset=1; expect all seven out_wb0_*_wen immediately 0",
        "comparison": "C-RESET-WEN: independent asynchronous-clear clause; assert phase recorded, hold reset for a full cycle",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "reset_recovery": {
        "legal_stimulus": (
            "S-RESET-RECOVERY: reset held high with all input wen=0, release at a known "
            "phase, then submit a first write and later writes on the first and "
            "subsequent posedges (single lane and 7-lane same cycle)."
        ),
        "sampling_phase": "posedge clock after release, first and later writes",
        "valid_condition": "reset=0 after release; normal one-cycle wb0 and two-cycle wb1 delays expected",
        "comparison": "C-RESET-RECOVERY: release-phase + input-history model; first and later writes both compared",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "reset_data_wb0": {
        "legal_stimulus": (
            "S-RESET-DATA-WB0: reset=0; capture a known wb0 payload with wen=1, then keep "
            "all input wen=0 while asserting and releasing reset for at least one cycle."
        ),
        "sampling_phase": "before reset, during reset, and the first posedge after release",
        "valid_condition": "reset active; wb0 payload must not be rewritten to a fixed value; not a valid transaction",
        "comparison": "C-RESET-DATA-WB0: last-captured-payload history vs no-reset clause; only keep/never-rewritten checked",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
    "reset_data_wb1": {
        "legal_stimulus": (
            "S-RESET-DATA-WB1: reset=0; drive a known value into wb1, then keep the "
            "corresponding wb0 wen=0 while asserting and releasing reset for at least "
            "one cycle."
        ),
        "sampling_phase": "before reset, during reset, and the first posedge after release",
        "valid_condition": "reset active; wb1 data must not be cleared or rewritten to a fixed value",
        "comparison": "C-RESET-DATA-WB1: prior-valid-transaction history vs no-reset clause; same-cycle semantics stay with the open aux group",
        "goal": 100.0,
        "weight": 1,
        "overlap": "warn",
    },
}


# No CoverGroupDef.crosses are declared on purpose:
# * the 7-lane x 128-bit x 7-bit space is not exhaustively crossed;
# * the key combinations live in dedicated groups (b2b_boundary for
#   back-to-back x payload class, lane_independent for lane x isolation event,
#   reset_wen/recovery/data for reset phases);
# * crossing these small groups would create redundant or empty products and
#   would not add a distinguishing, independently comparable outcome.
CROSS_POLICY = {
    "declared_crosses": 0,
    "reason": (
        "Key category x outcome combinations are modeled as dedicated groups and "
        "per-lane bins rather than a full Cartesian product, following the "
        "verification spec's explicit no-exhaustive-cross statement."
    ),
}


# ---------------------------------------------------------------------------
# Sampling / assembly interfaces (no stimulation, no comparison here)
# ---------------------------------------------------------------------------

def instantiate_formal(group_def, instance):
    """Instantiate a formal group that contributes to functional coverage."""
    return group_def.instantiate(instance, capture=True)


def instantiate_aux(group_def, instance):
    """Instantiate an auxiliary self-check group, isolated from formal coverage."""
    return group_def.instantiate(instance, capture=False)


def sample_transaction(group, fields):
    """Feed one monitor-owned snapshot (a mapping of field name to code)."""
    return group.sample(dict(fields))


def bind_signal_group(group, clock, fields):
    """Bind a signal-level group to ``RisingEdge(clock)`` for Execution sampling."""
    return group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")


def build_execution(backend, groups):
    """Wrap already-bound coverage groups in a Toffee ``Execution``."""
    return Execution(backend, coverage=list(groups))


def unused_exports_guard():
    """Keep static linters aware that the documented helpers are the public API."""
    return (
        instantiate_formal,
        instantiate_aux,
        sample_transaction,
        bind_signal_group,
        build_execution,
        FORMAL_GROUPS,
        AUX_GROUPS,
        EXCLUDED_FROM_FORMAL_GOAL,
        TRACEABILITY,
        SAMPLE_FIELDS,
        POINT_SPECS,
        CROSS_POLICY,
    )
