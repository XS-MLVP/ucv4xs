"""Functional coverage model for LsqEnqCtrl.

Sources of truth
----------------
* design: `ut_project/docs/spec/design/LsqEnqCtrl.md` section 10
  (10 behavior_groups, 13 requirements, 18 checkpoints).
* verification: `ut_project/docs/spec/verification/LsqEnqCtrl.md` section 8
  (51 scenarios, boundary / equivalence classes and their status).
* method: `Guide_Doc/ut-coverage.md`.

The groups below are *definitions and sampling interfaces only*.  A definition
is not behaviour evidence: bins are not hit until the environment drives the
real native DUT, the monitor captures the corresponding snapshot and the
checker has compared it independently.  No bin is keyed by a test title or by a
constant.

Sampling model
--------------
Every functional group is a transaction / decision group: the result depends on
several real DUT ports plus the previous-cycle history (tail/head pointer,
`recoverStall_REG`, reset phase) or on a classification derived from those
ports.  Per `Guide_Doc/ut-coverage.md`, such groups are sampled from a monitor
snapshot on the same consumption path that performs the comparison.  The point
name is the snapshot key; the point `source` records the real DUT port or
transaction field that the environment must read.  `sample_group()` rejects a
snapshot that is missing a required field, so a partial read cannot silently
produce coverage credit.

The auxiliary self-check group is built with `capture=False`; it is a local
consistency check of the definition bookkeeping and must not appear in the
formal functional-coverage JSON.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

DUT_NAME = "LsqEnqCtrl"

FUNCTIONAL_GROUP_IDS = (
    "G-CLASSIFY",
    "G-RENAME-PTR",
    "G-RENAME-ACCEPT",
    "G-DISPATCH-ACCEPT",
    "G-DISPATCH-ENQ",
    "G-ENQLSQ-FWD",
    "G-TAIL",
    "G-HEAD",
    "G-RECOVERY",
    "G-RESET",
)

REQUIREMENT_IDS = (
    "R-CLASSIFY",
    "R-RENAME-PTR",
    "R-RENAME-ACCEPT",
    "R-RENAME-CAPACITY",
    "R-DISPATCH-CANACCEPT",
    "R-DISPATCH-CANACCEPT-REDIRECT",
    "R-DISPATCH-ENQ",
    "R-ENQLSQ-FWD",
    "R-TAIL-ADV",
    "R-HEAD-ADV",
    "R-REDIRECT-RECOVER",
    "R-RESET",
    "R-RESET-REGOUT",
)

CHECKPOINT_IDS = (
    "C-CLASSIFY",
    "C-RENAME-PTR-LQ",
    "C-RENAME-PTR-SQ",
    "C-RENAME-ACCEPT",
    "C-RENAME-CAPACITY",
    "C-DISPATCH-CANACCEPT",
    "C-DISPATCH-CANACCEPT-REDIRECT",
    "C-DISPATCH-ENQ",
    "C-ENQLSQ-PAYLOAD",
    "C-ENQLSQ-NEEDALLOC",
    "C-TAIL-ADV",
    "C-TAIL-WRAP",
    "C-TAIL-REDIRECT",
    "C-HEAD-ADV",
    "C-HEAD-WRAP",
    "C-REDIRECT-RECOVER",
    "C-RESET",
    "C-RESET-REGOUT",
)

SCENARIO_STATUS = {
    "S-CLS-QUAD": "active",
    "S-CLS-INVALID": "active",
    "S-CLS-MIX": "active",
    "S-CLS-CONTROL": "active",
    "S-RPTR-LQ-PREFIX": "active",
    "S-RPTR-LQ-WRAP": "active",
    "S-RPTR-SQ-PREFIX": "active",
    "S-RPTR-SQ-WRAP": "active",
    "S-RPTR-NOALLOC": "active",
    "S-RPTR-SAMECYCLE": "active",
    "S-RACC-WINDOW": "active",
    "S-RACC-REDIRECTPTR": "active",
    "S-RACC-NEARFULL": "active",
    "S-RCAP-OVER": "gap",
    "S-DCAN-BASE": "active",
    "S-DCAN-LQ-FULL": "active",
    "S-DCAN-STATE": "active",
    "S-DCAN-REDIRECTUPDATE": "active",
    "S-DCAN-SQ-FULL": "gap",
    "S-DCAN-PHASE": "active",
    "S-DCR-WINDOW": "gap",
    "S-ENQ-TRUTH": "active",
    "S-ENQ-BLOCK": "active",
    "S-ENQ-LANES": "active",
    "S-ENQ-PHASE": "active",
    "S-FWD-NEEDALLOC": "active",
    "S-FWD-PAYLOAD": "active",
    "S-FWD-HOLD": "active",
    "S-FWD-PAYLOAD-COMPLETE": "gap",
    "S-TAIL-COUNT": "active",
    "S-TAIL-WRAP-LQ": "active",
    "S-TAIL-WRAP-SQ": "active",
    "S-TAIL-PRIORITY": "active",
    "S-TAIL-FULL": "gap",
    "S-HEAD-COUNT": "active",
    "S-HEAD-WRAP": "active",
    "S-HEAD-INDEP": "active",
    "S-HEAD-PHASE": "active",
    "S-REC-PTR": "active",
    "S-REC-WINDOW": "active",
    "S-REC-RELEASE": "active",
    "S-RESET-CLEAR": "active",
    "S-RESET-NONZERO": "active",
    "S-RESET-QUIET": "active",
    "S-RESET-FIRST": "gap",
    "S-RESET-REGOUT": "gap",
    "S-OOD-QUEUE": "out-of-domain",
    "S-OOD-IQACCEPT": "out-of-domain",
    "S-OOD-FUTYPE": "out-of-domain",
    "S-NA-FAULT": "na",  # verification status=na: error/fault result domain is not applicable; never credited
    "S-OOD-X": "out-of-domain",
}

# Which behaviour group owns each requirement, checkpoint and scenario.
# Keeping this table in one place lets the auxiliary self-check prove that the
# definitions and the verification specification did not drift apart.
GROUP_TRACE = {
    "G-CLASSIFY": {
        "requirements": ("R-CLASSIFY",),
        "checkpoints": ("C-CLASSIFY",),
        "scenarios": (
            "S-CLS-QUAD",
            "S-CLS-INVALID",
            "S-CLS-MIX",
            "S-CLS-CONTROL",
            "S-OOD-FUTYPE",
            "S-OOD-X",
        ),
        "observation": "rename.req fuType[17:16] per lane, rename.startPtr/endPtr LQ/SQ offsets",
        "sampling": "monitor snapshot at a stable rising-edge sample point",
    },
    "G-RENAME-PTR": {
        "requirements": ("R-RENAME-PTR",),
        "checkpoints": ("C-RENAME-PTR-LQ", "C-RENAME-PTR-SQ"),
        "scenarios": (
            "S-RPTR-LQ-PREFIX",
            "S-RPTR-LQ-WRAP",
            "S-RPTR-SQ-PREFIX",
            "S-RPTR-SQ-WRAP",
            "S-RPTR-NOALLOC",
            "S-RPTR-SAMECYCLE",
        ),
        "observation": "rename.startPtr/endPtr lane LQ{flag,value} and SQ{first,second,value}",
        "sampling": "monitor snapshot; the next-cycle tail is read from lane0 startPtr",
    },
    "G-RENAME-ACCEPT": {
        "requirements": ("R-RENAME-ACCEPT", "R-RENAME-CAPACITY"),
        "checkpoints": ("C-RENAME-ACCEPT", "C-RENAME-CAPACITY"),
        "scenarios": (
            "S-RACC-WINDOW",
            "S-RACC-REDIRECTPTR",
            "S-RACC-NEARFULL",
            "S-RCAP-OVER",
        ),
        "observation": "rename.canAccept plus the state window reconstructed from the per-cycle level",
        "sampling": "monitor snapshot every cycle (level signal, not a single-cycle event)",
    },
    "G-DISPATCH-ACCEPT": {
        "requirements": (
            "R-DISPATCH-CANACCEPT",
            "R-DISPATCH-CANACCEPT-REDIRECT",
        ),
        "checkpoints": (
            "C-DISPATCH-CANACCEPT",
            "C-DISPATCH-CANACCEPT-REDIRECT",
        ),
        "scenarios": (
            "S-DCAN-BASE",
            "S-DCAN-LQ-FULL",
            "S-DCAN-STATE",
            "S-DCAN-REDIRECTUPDATE",
            "S-DCAN-SQ-FULL",
            "S-DCAN-PHASE",
            "S-DCR-WINDOW",
        ),
        "observation": "dispatch.canAccept (registered), previous-cycle LQ/SQ occupancy, state and redirectUpdate",
        "sampling": "monitor snapshot; expected uses N-1 conditions, never the same-cycle condition",
    },
    "G-DISPATCH-ENQ": {
        "requirements": ("R-DISPATCH-ENQ",),
        "checkpoints": ("C-DISPATCH-ENQ", "C-ENQLSQ-PAYLOAD"),
        "scenarios": (
            "S-ENQ-TRUTH",
            "S-ENQ-BLOCK",
            "S-ENQ-LANES",
            "S-ENQ-PHASE",
            "S-FWD-PAYLOAD",
            "S-OOD-IQACCEPT",
        ),
        "observation": "dispatch.req valid/iqAccept/needAlloc/redirect and the next-cycle enqLsq.req.valid/payload",
        "sampling": "monitor snapshot aligned as input(N) -> enqLsq output(N+1)",
    },
    "G-ENQLSQ-FWD": {
        "requirements": ("R-ENQLSQ-FWD",),
        "checkpoints": ("C-ENQLSQ-NEEDALLOC",),
        "scenarios": (
            "S-FWD-NEEDALLOC",
            "S-FWD-HOLD",
            "S-FWD-PAYLOAD-COMPLETE",
        ),
        "observation": "enqLsq.req.valid and enqLsq.needAlloc per lane, interpreted together",
        "sampling": "monitor snapshot after the one-cycle forward register",
    },
    "G-TAIL": {
        "requirements": ("R-TAIL-ADV",),
        "checkpoints": ("C-TAIL-ADV", "C-TAIL-WRAP", "C-TAIL-REDIRECT"),
        "scenarios": (
            "S-TAIL-COUNT",
            "S-TAIL-WRAP-LQ",
            "S-TAIL-WRAP-SQ",
            "S-TAIL-PRIORITY",
            "S-TAIL-FULL",
        ),
        "observation": "next-cycle lane0 rename.startPtr lqIdx/sqIdx (tail pointer proxy)",
        "sampling": "monitor snapshot; same-cycle preview is only a control observation",
    },
    "G-HEAD": {
        "requirements": ("R-HEAD-ADV",),
        "checkpoints": ("C-HEAD-ADV", "C-HEAD-WRAP"),
        "scenarios": (
            "S-HEAD-COUNT",
            "S-HEAD-WRAP",
            "S-HEAD-INDEP",
            "S-HEAD-PHASE",
            "S-OOD-QUEUE",
        ),
        "observation": "toDispatch.headPtr lqIdx/sqIdx plus the two-edge deq phase",
        "sampling": "monitor snapshot every cycle; update expectation after the deq register edge",
    },
    "G-RECOVERY": {
        "requirements": ("R-REDIRECT-RECOVER",),
        "checkpoints": ("C-REDIRECT-RECOVER",),
        "scenarios": ("S-REC-PTR", "S-REC-WINDOW", "S-REC-RELEASE", "S-NA-FAULT"),
        "observation": "dispatch.recoverStall pulse, rename.canAccept window, next-cycle tail override/freeze",
        "sampling": "monitor snapshot per cycle; pulse and persistent window are separate bins",
    },
    "G-RESET": {
        "requirements": ("R-RESET", "R-RESET-REGOUT"),
        "checkpoints": ("C-RESET", "C-RESET-REGOUT"),
        "scenarios": (
            "S-RESET-CLEAR",
            "S-RESET-NONZERO",
            "S-RESET-QUIET",
            "S-RESET-FIRST",
            "S-RESET-REGOUT",
        ),
        "observation": "toDispatch.headPtr, rename.canAccept and pointer/minor state during reset and after release",
        "sampling": "monitor snapshot at reset high, release edge and the following defined cycles",
    },
}


def _type_bins() -> dict[str, Any]:
    """fuType[17:16] envelope: 10 load only, 01 store only, 11 both, 00 none."""
    return {
        "none": Bin.values(0),
        "load": Bin.values(1),
        "store": Bin.values(2),
        "both": Bin.values(3),
    }


def _zero_one_many_bins() -> dict[str, Any]:
    return {
        "zero": Bin.values(0),
        "one": Bin.values(1),
        "two_to_eight": Bin.range(2, 8),
    }


def _lq_occupancy_bins() -> dict[str, Any]:
    return {
        "empty": Bin.values(0),
        "one_to_117": Bin.range(1, 117),
        "118": Bin.values(118),
        "119": Bin.values(119),
        "full_120": Bin.values(120),
    }


def _sq_occupancy_bins() -> dict[str, Any]:
    # The 64/128 threshold is not defined by the delivered specification
    # (OPEN-SQFULL-01).  The high buckets are deliberate observation bins and
    # cannot be used as an independent "not full" expectation.
    return {
        "empty": Bin.values(0),
        "one_to_61": Bin.range(1, 61),
        "62": Bin.values(62),
        "63": Bin.values(63),
        "64_to_127": Bin.range(64, 127),
        "128_or_more": Bin.range(128, 255),
    }


def _lq_deq_count_bins() -> dict[str, Any]:
    return {
        "zero": Bin.values(0),
        "one": Bin.values(1),
        "two_to_fourteen": Bin.range(2, 14),
        "fifteen": Bin.values(15),
    }


def _sq_deq_count_bins() -> dict[str, Any]:
    return {
        "zero": Bin.values(0),
        "one": Bin.values(1),
        "two": Bin.values(2),
        "three": Bin.values(3),
    }


def _tail_event_bins() -> dict[str, Any]:
    return {
        "normal_advance": Bin.values(0),
        "lq_redirectptr": Bin.values(1),
        "sq_redirectptr": Bin.values(2),
        "both_redirectptr": Bin.values(3),
        "redirect_freeze": Bin.values(4),
        "priority_conflict": Bin.values(5),
    }


G_CLASSIFY = CoverGroupDef(
    "G-CLASSIFY",
    (
        CoverPointDef(
            "lane0_cls",
            _type_bins(),
            source="io_fromRename_req_0_valid & io_fromRename_req_0_bits_fuType[17:16]",
            description="C-CLASSIFY lane0 fuType[17:16] class (0 none,1 load,2 store,3 both); R-CLASSIFY",
        ),
        CoverPointDef(
            "lane1_cls",
            _type_bins(),
            source="io_fromRename_req_1_valid & io_fromRename_req_1_bits_fuType[17:16]",
            description="C-CLASSIFY lane1 fuType[17:16] class (0 none,1 load,2 store,3 both); R-CLASSIFY",
        ),
        CoverPointDef(
            "lane2_cls",
            _type_bins(),
            source="io_fromRename_req_2_valid & io_fromRename_req_2_bits_fuType[17:16]",
            description="C-CLASSIFY lane2 fuType[17:16] class (0 none,1 load,2 store,3 both); R-CLASSIFY",
        ),
        CoverPointDef(
            "lane3_cls",
            _type_bins(),
            source="io_fromRename_req_3_valid & io_fromRename_req_3_bits_fuType[17:16]",
            description="C-CLASSIFY lane3 fuType[17:16] class (0 none,1 load,2 store,3 both); R-CLASSIFY",
        ),
        CoverPointDef(
            "lane4_cls",
            _type_bins(),
            source="io_fromRename_req_4_valid & io_fromRename_req_4_bits_fuType[17:16]",
            description="C-CLASSIFY lane4 fuType[17:16] class (0 none,1 load,2 store,3 both); R-CLASSIFY",
        ),
        CoverPointDef(
            "lane5_cls",
            _type_bins(),
            source="io_fromRename_req_5_valid & io_fromRename_req_5_bits_fuType[17:16]",
            description="C-CLASSIFY lane5 fuType[17:16] class (0 none,1 load,2 store,3 both); R-CLASSIFY",
        ),
        CoverPointDef(
            "lane6_cls",
            _type_bins(),
            source="io_fromRename_req_6_valid & io_fromRename_req_6_bits_fuType[17:16]",
            description="C-CLASSIFY lane6 fuType[17:16] class (0 none,1 load,2 store,3 both); R-CLASSIFY",
        ),
        CoverPointDef(
            "lane7_cls",
            _type_bins(),
            source="io_fromRename_req_7_valid & io_fromRename_req_7_bits_fuType[17:16]",
            description="C-CLASSIFY lane7 fuType[17:16] class (0 none,1 load,2 store,3 both); R-CLASSIFY",
        ),
        CoverPointDef(
            "load_count",
            _zero_one_many_bins(),
            source="sum over lanes of (valid & fuType[16])",
            description="C-CLASSIFY per-cycle load allocation count 0/1/2..8; R-CLASSIFY",
        ),
        CoverPointDef(
            "store_count",
            _zero_one_many_bins(),
            source="sum over lanes of (valid & fuType[17])",
            description="C-CLASSIFY per-cycle store allocation count 0/1/2..8; R-CLASSIFY",
        ),
        CoverPointDef(
            "control_context",
            {
                "none": Bin.values(0),
                "redirect": Bin.values(1),
                "lq_redirectptr": Bin.values(2),
                "sq_redirectptr": Bin.values(3),
                "both_redirectptr": Bin.values(4),
            },
            source="io_redirect_valid, io_lqRedirectPtr_valid, io_sqRedirectPtr_valid",
            description="C-CLASSIFY same-cycle control context (classification is not masked); S-CLS-CONTROL",
        ),
    ),
    crosses=(
        CrossDef(
            "classify_count_context",
            ("load_count", "store_count", "control_context"),
            description="C-CLASSIFY load/store count x same-cycle control; R-CLASSIFY",
        ),
    ),
    description=(
        "behavior_group=G-CLASSIFY; requirements=R-CLASSIFY; checkpoints=C-CLASSIFY; "
        "scenarios=S-CLS-QUAD,S-CLS-INVALID,S-CLS-MIX,S-CLS-CONTROL,S-OOD-FUTYPE,S-OOD-X; "
        "observation=rename.req fuType[17:16] per lane plus startPtr/endPtr LQ/SQ offsets; "
        "sampling=monitor snapshot"
    ),
)


G_RENAME_PTR = CoverGroupDef(
    "G-RENAME-PTR",
    (
        CoverPointDef(
            "lq_start_flag",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            source="io_fromRename_respStartPtr_0_lqIdx_flag",
            description="C-RENAME-PTR-LQ lane0 LQ start flag; R-RENAME-PTR",
        ),
        CoverPointDef(
            "lq_start_value",
            {
                "zero_to_one": Bin.range(0, 1),
                "two_to_117": Bin.range(2, 117),
                "118": Bin.values(118),
                "119": Bin.values(119),
            },
            source="io_fromRename_respStartPtr_0_lqIdx_value",
            description="C-RENAME-PTR-LQ LQ start value boundary 0/1/..117/118/119; R-RENAME-PTR",
        ),
        CoverPointDef(
            "lq_wrap_kind",
            {
                "no_wrap": Bin.values(0),
                "exact_120": Bin.values(1),
                "over_120": Bin.values(2),
            },
            source="transaction field derived from the 120-ring lane prefix sums (no DUT internal read)",
            description="C-RENAME-PTR-LQ LQ 120-ring wrap class; exact and over boundary are separate; R-RENAME-PTR",
        ),
        CoverPointDef(
            "sq_start_first",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            source="io_fromRename_respStartPtr_0_sqIdx_first_flag",
            description="C-RENAME-PTR-SQ lane0 SQ first_flag; R-RENAME-PTR",
        ),
        CoverPointDef(
            "sq_start_second",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            source="io_fromRename_respStartPtr_0_sqIdx_second_flag",
            description="C-RENAME-PTR-SQ lane0 SQ second_flag; R-RENAME-PTR",
        ),
        CoverPointDef(
            "sq_start_value",
            {
                "zero_to_one": Bin.range(0, 1),
                "two_to_61": Bin.range(2, 61),
                "62": Bin.values(62),
                "63": Bin.values(63),
            },
            source="io_fromRename_respStartPtr_0_sqIdx_value",
            description="C-RENAME-PTR-SQ SQ start value boundary 0/1/..61/62/63; R-RENAME-PTR",
        ),
        CoverPointDef(
            "sq_carry_kind",
            {
                "none": Bin.values(0),
                "value_to_second": Bin.values(1),
                "second_to_first": Bin.values(2),
                "both": Bin.values(3),
            },
            source="transaction field derived from {first_flag,second_flag,value[5:0]} addition",
            description="C-RENAME-PTR-SQ two-level SQ carry class; R-RENAME-PTR",
        ),
        CoverPointDef(
            "lane_offset_kind",
            {
                "no_alloc": Bin.values(0),
                "prefix_only": Bin.values(1),
                "own_alloc": Bin.values(2),
                "prefix_and_own": Bin.values(3),
            },
            source="transaction field derived from per-lane startPtr/endPtr equality and prefix",
            description="C-RENAME-PTR-LQ/SQ start==end vs prefix vs own allocation; R-RENAME-PTR",
        ),
        CoverPointDef(
            "preview_phase",
            {
                "same_cycle_preview": Bin.values(0),
                "next_cycle_tail": Bin.values(1),
            },
            source="monitor sample phase field (same-cycle ports vs next-cycle lane0 startPtr)",
            description="C-RENAME-PTR-LQ/SQ same-cycle preview vs next-cycle tail boundary; R-RENAME-PTR",
        ),
        CoverPointDef(
            "same_cycle_control",
            {
                "none": Bin.values(0),
                "redirect": Bin.values(1),
                "lq_redirectptr": Bin.values(2),
                "sq_redirectptr": Bin.values(3),
            },
            source="io_redirect_valid, io_lqRedirectPtr_valid, io_sqRedirectPtr_valid",
            description="C-RENAME-PTR-LQ/SQ same-cycle redirect/redirectPtr context; S-RPTR-SAMECYCLE",
        ),
    ),
    description=(
        "behavior_group=G-RENAME-PTR; requirements=R-RENAME-PTR; "
        "checkpoints=C-RENAME-PTR-LQ,C-RENAME-PTR-SQ; "
        "scenarios=S-RPTR-LQ-PREFIX,S-RPTR-LQ-WRAP,S-RPTR-SQ-PREFIX,S-RPTR-SQ-WRAP,S-RPTR-NOALLOC,S-RPTR-SAMECYCLE; "
        "observation=rename.startPtr/endPtr lane LQ{flag,value}/SQ{first,second,value}; sampling=monitor snapshot"
    ),
)


G_RENAME_ACCEPT = CoverGroupDef(
    "G-RENAME-ACCEPT",
    (
        CoverPointDef(
            "can_accept",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="io_fromRename_canAccept",
            description="C-RENAME-ACCEPT rename.canAccept level; R-RENAME-ACCEPT",
        ),
        CoverPointDef(
            "state_window",
            {
                "idle": Bin.values(0),
                "redirected": Bin.values(1),
                "held_lq": Bin.values(2),
                "held_sq": Bin.values(3),
                "held_both": Bin.values(4),
                "released": Bin.values(5),
            },
            source="transaction state reconstructed from per-cycle canAccept and recoverStall inputs",
            description="C-RENAME-ACCEPT state window entry/hold/release; S-RACC-WINDOW",
        ),
        CoverPointDef(
            "lq_occupancy",
            _lq_occupancy_bins(),
            source="transaction occupancy derived from head/tail pointer history",
            description="C-RENAME-ACCEPT LQ occupancy independent of canAccept; S-RACC-NEARFULL",
        ),
        CoverPointDef(
            "redirectptr_in_window",
            {"no_redirectptr": Bin.values(0), "redirectptr": Bin.values(1)},
            source="io_lqRedirectPtr_valid | io_sqRedirectPtr_valid",
            description="C-RENAME-ACCEPT redirectPtr must not change the state window; S-RACC-REDIRECTPTR",
        ),
        CoverPointDef(
            "capacity_context",
            {"inside_capacity": Bin.values(0), "over_capacity": Bin.values(1)},
            source="transaction capacity context; over_capacity is OPEN-RENAME-01 gap observation",
            description="C-RENAME-CAPACITY capacity context; over-capacity is a gap, not pass evidence",
        ),
        CoverPointDef(
            "window_age",
            {"entry": Bin.values(0), "holding": Bin.values(1), "release_edge": Bin.values(2)},
            source="transaction phase field relative to the redirect/recoverStall sequence",
            description="C-RENAME-ACCEPT window age; entry/hold/release are different phases; S-RACC-WINDOW",
        ),
    ),
    description=(
        "behavior_group=G-RENAME-ACCEPT; requirements=R-RENAME-ACCEPT,R-RENAME-CAPACITY; "
        "checkpoints=C-RENAME-ACCEPT,C-RENAME-CAPACITY; "
        "scenarios=S-RACC-WINDOW,S-RACC-REDIRECTPTR,S-RACC-NEARFULL,S-RCAP-OVER; "
        "observation=rename.canAccept and state window; sampling=monitor snapshot"
    ),
)


G_DISPATCH_ACCEPT = CoverGroupDef(
    "G-DISPATCH-ACCEPT",
    (
        CoverPointDef(
            "can_accept",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="io_fromDispatch_canAccept",
            description="C-DISPATCH-CANACCEPT registered canAccept level; R-DISPATCH-CANACCEPT",
        ),
        CoverPointDef(
            "lq_occupancy",
            _lq_occupancy_bins(),
            source="transaction occupancy from previous-cycle head/tail history",
            description="C-DISPATCH-CANACCEPT previous-cycle LQ occupancy; S-DCAN-LQ-FULL",
        ),
        CoverPointDef(
            "sq_occupancy",
            _sq_occupancy_bins(),
            source="transaction occupancy from previous-cycle SQ pointer history",
            description="C-DISPATCH-CANACCEPT previous-cycle SQ occupancy; 64+ buckets are OPEN-SQFULL-01 gap observations",
        ),
        CoverPointDef(
            "state_level",
            {"state_zero": Bin.values(0), "state_one": Bin.values(1)},
            source="transaction state reconstructed from redirect and recoverStall history",
            description="C-DISPATCH-CANACCEPT previous-cycle state; S-DCAN-STATE",
        ),
        CoverPointDef(
            "redirect_update",
            {"no_update": Bin.values(0), "update": Bin.values(1)},
            source="io_lqRedirectPtr_valid | io_sqRedirectPtr_valid (previous cycle)",
            description="C-DISPATCH-CANACCEPT previous-cycle redirectUpdate; S-DCAN-REDIRECTUPDATE",
        ),
        CoverPointDef(
            "same_cycle_redirect",
            {"no_redirect": Bin.values(0), "redirect": Bin.values(1)},
            source="io_redirect_valid (same cycle)",
            description="C-DISPATCH-CANACCEPT-REDIRECT same-cycle redirect is not in this registered value; S-DCR-WINDOW",
        ),
        CoverPointDef(
            "condition_history",
            {
                "stable_true": Bin.values(0),
                "stable_false": Bin.values(1),
                "false_to_true": Bin.values(2),
                "true_to_false": Bin.values(3),
            },
            source="transaction previous-cycle condition comparison",
            description="C-DISPATCH-CANACCEPT 1-cycle register phase, condition N -> output N+1; S-DCAN-PHASE",
        ),
    ),
    crosses=(
        CrossDef(
            "dispatch_condition_cross",
            ("lq_occupancy", "state_level", "redirect_update"),
            description="C-DISPATCH-CANACCEPT LQ occupancy x state x redirectUpdate; R-DISPATCH-CANACCEPT",
        ),
    ),
    description=(
        "behavior_group=G-DISPATCH-ACCEPT; requirements=R-DISPATCH-CANACCEPT,R-DISPATCH-CANACCEPT-REDIRECT; "
        "checkpoints=C-DISPATCH-CANACCEPT,C-DISPATCH-CANACCEPT-REDIRECT; "
        "scenarios=S-DCAN-BASE,S-DCAN-LQ-FULL,S-DCAN-STATE,S-DCAN-REDIRECTUPDATE,S-DCAN-SQ-FULL,S-DCAN-PHASE,S-DCR-WINDOW; "
        "observation=dispatch.canAccept and previous-cycle conditions; sampling=monitor snapshot"
    ),
)


G_DISPATCH_ENQ = CoverGroupDef(
    "G-DISPATCH-ENQ",
    (
        CoverPointDef(
            "lane0_accept",
            {"reject": Bin.values(0), "accept": Bin.values(1)},
            source="io_enqLsq_req_0_valid",
            description="C-DISPATCH-ENQ lane0 accepted next-cycle valid; R-DISPATCH-ENQ",
        ),
        CoverPointDef(
            "lane1_accept",
            {"reject": Bin.values(0), "accept": Bin.values(1)},
            source="io_enqLsq_req_1_valid",
            description="C-DISPATCH-ENQ lane1 accepted next-cycle valid; R-DISPATCH-ENQ",
        ),
        CoverPointDef(
            "lane2_accept",
            {"reject": Bin.values(0), "accept": Bin.values(1)},
            source="io_enqLsq_req_2_valid",
            description="C-DISPATCH-ENQ lane2 accepted next-cycle valid; R-DISPATCH-ENQ",
        ),
        CoverPointDef(
            "lane3_accept",
            {"reject": Bin.values(0), "accept": Bin.values(1)},
            source="io_enqLsq_req_3_valid",
            description="C-DISPATCH-ENQ lane3 accepted next-cycle valid; R-DISPATCH-ENQ",
        ),
        CoverPointDef(
            "lane4_accept",
            {"reject": Bin.values(0), "accept": Bin.values(1)},
            source="io_enqLsq_req_4_valid",
            description="C-DISPATCH-ENQ lane4 accepted next-cycle valid; R-DISPATCH-ENQ",
        ),
        CoverPointDef(
            "lane5_accept",
            {"reject": Bin.values(0), "accept": Bin.values(1)},
            source="io_enqLsq_req_5_valid",
            description="C-DISPATCH-ENQ lane5 accepted next-cycle valid; R-DISPATCH-ENQ",
        ),
        CoverPointDef(
            "lane6_accept",
            {"reject": Bin.values(0), "accept": Bin.values(1)},
            source="io_enqLsq_req_6_valid",
            description="C-DISPATCH-ENQ lane6 accepted next-cycle valid; R-DISPATCH-ENQ",
        ),
        CoverPointDef(
            "lane7_accept",
            {"reject": Bin.values(0), "accept": Bin.values(1)},
            source="io_enqLsq_req_7_valid",
            description="C-DISPATCH-ENQ lane7 accepted next-cycle valid; R-DISPATCH-ENQ",
        ),
        CoverPointDef(
            "accepted_count",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two_to_seven": Bin.range(2, 7),
                "eight": Bin.values(8),
            },
            source="sum of the eight io_enqLsq_req_N_valid bits",
            description="C-DISPATCH-ENQ lane independence: 0/1/2..7/8 accepted; S-ENQ-LANES",
        ),
        CoverPointDef(
            "block_reason",
            {
                "accepted": Bin.values(0),
                "valid_low": Bin.values(1),
                "iqaccept_low": Bin.values(2),
                "needalloc_zero": Bin.values(3),
                "redirect": Bin.values(4),
                "recoverstall_reg": Bin.values(5),
                "multiple": Bin.values(6),
            },
            source="transaction decode of valid, iqAccept, needAlloc, redirect, recoverStall_REG",
            description="C-DISPATCH-ENQ accepted vs each blocking term; S-ENQ-BLOCK,S-ENQ-PHASE",
        ),
        CoverPointDef(
            "needalloc_value",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            source="io_fromDispatch_needAlloc_0 ... io_fromDispatch_needAlloc_7",
            description="C-DISPATCH-ENQ needAlloc 00/01/10/11; only non-zero affects acceptance; S-ENQ-TRUTH",
        ),
        CoverPointDef(
            "phase_context",
            {
                "clean": Bin.values(0),
                "current_redirect": Bin.values(1),
                "previous_recoverstall": Bin.values(2),
                "both": Bin.values(3),
            },
            source="io_redirect_valid and previous-cycle dispatch.recoverStall register",
            description="C-DISPATCH-ENQ current redirect vs previous-cycle recoverStall_REG; S-ENQ-PHASE",
        ),
        CoverPointDef(
            "payload_field_kind",
            {
                "robidx": Bin.values(0),
                "reqendptr_sqidx": Bin.values(1),
                "reqstartptr_lqidx": Bin.values(2),
                "all_exported_fields": Bin.values(3),
            },
            source="io_enqLsq_req_N_bits_uop_robIdx_*, _reqEndPtr_sqIdx_*, _reqStartPtr_lqIdx_*",
            description="C-ENQLSQ-PAYLOAD exported payload field identity; complete pointer pair is OPEN-PAYLOAD-01 gap",
        ),
    ),
    description=(
        "behavior_group=G-DISPATCH-ENQ; requirements=R-DISPATCH-ENQ; "
        "checkpoints=C-DISPATCH-ENQ,C-ENQLSQ-PAYLOAD; "
        "scenarios=S-ENQ-TRUTH,S-ENQ-BLOCK,S-ENQ-LANES,S-ENQ-PHASE,S-FWD-PAYLOAD,S-OOD-IQACCEPT; "
        "observation=enqLsq.req valid/payload next cycle; sampling=monitor snapshot"
    ),
)


G_ENQLSQ_FWD = CoverGroupDef(
    "G-ENQLSQ-FWD",
    (
        CoverPointDef(
            "enq_valid",
            {"invalid": Bin.values(0), "valid": Bin.values(1)},
            source="io_enqLsq_req_N_valid for the sampled lane",
            description="C-ENQLSQ-NEEDALLOC enqLsq.req.valid; R-ENQLSQ-FWD",
        ),
        CoverPointDef(
            "needalloc_value",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            source="io_enqLsq_needAlloc_N",
            description="C-ENQLSQ-NEEDALLOC exact 2-bit forwarded value; S-FWD-NEEDALLOC",
        ),
        CoverPointDef(
            "valid_needalloc_pair",
            {
                "valid_zero": Bin.values(0),
                "valid_nonzero": Bin.values(1),
                "invalid_zero": Bin.values(2),
                "invalid_nonzero": Bin.values(3),
            },
            source="io_enqLsq_req_N_valid paired with io_enqLsq_needAlloc_N",
            description="C-ENQLSQ-NEEDALLOC valid x needAlloc; invalid lane value is not a transaction; S-FWD-NEEDALLOC",
        ),
        CoverPointDef(
            "hold_stage",
            {
                "first_accept": Bin.values(0),
                "blocked_after_accept": Bin.values(1),
                "reaccept": Bin.values(2),
                "continuous_block": Bin.values(3),
            },
            source="transaction valid history (accept -> block -> accept)",
            description="C-ENQLSQ-NEEDALLOC stale payload/valid history; S-FWD-HOLD",
        ),
        CoverPointDef(
            "payload_export",
            {
                "exported_fields_present": Bin.values(0),
                "complete_pointer_pair_missing": Bin.values(1),
            },
            source="transaction field availability; complete LQ/SQ pointer pair is not exported",
            description="C-ENQLSQ-PAYLOAD completeness observation; S-FWD-PAYLOAD-COMPLETE is OPEN-PAYLOAD-01 gap",
        ),
    ),
    description=(
        "behavior_group=G-ENQLSQ-FWD; requirements=R-ENQLSQ-FWD; "
        "checkpoints=C-ENQLSQ-NEEDALLOC; "
        "scenarios=S-FWD-NEEDALLOC,S-FWD-HOLD,S-FWD-PAYLOAD-COMPLETE; "
        "observation=enqLsq.req.valid and enqLsq.needAlloc; sampling=monitor snapshot"
    ),
)


G_TAIL = CoverGroupDef(
    "G-TAIL",
    (
        CoverPointDef(
            "load_count",
            _zero_one_many_bins(),
            source="sum over lanes of (valid & fuType[16])",
            description="C-TAIL-ADV per-cycle load count 0/1/2..8; R-TAIL-ADV",
        ),
        CoverPointDef(
            "store_count",
            _zero_one_many_bins(),
            source="sum over lanes of (valid & fuType[17])",
            description="C-TAIL-ADV per-cycle store count 0/1/2..8; R-TAIL-ADV",
        ),
        CoverPointDef(
            "lq_tail_wrap",
            {
                "no_wrap": Bin.values(0),
                "exact_120": Bin.values(1),
                "over_120": Bin.values(2),
            },
            source="transaction field derived from old/new LQ tail by the 120-ring model",
            description="C-TAIL-WRAP LQ 119->0 exact/over boundary; S-TAIL-WRAP-LQ",
        ),
        CoverPointDef(
            "sq_tail_wrap",
            {
                "none": Bin.values(0),
                "value_to_second": Bin.values(1),
                "second_to_first": Bin.values(2),
                "both": Bin.values(3),
            },
            source="transaction field derived from old/new SQ {first,second,value} pointer",
            description="C-TAIL-WRAP SQ value/second/first carry boundary; S-TAIL-WRAP-SQ",
        ),
        CoverPointDef(
            "tail_event",
            _tail_event_bins(),
            source="io_redirect_valid, io_lqRedirectPtr_valid, io_sqRedirectPtr_valid and allocation history",
            description="C-TAIL-REDIRECT redirectPtr override vs redirect freeze vs normal advance; S-TAIL-PRIORITY",
        ),
        CoverPointDef(
            "full_context",
            {
                "below_full": Bin.values(0),
                "at_full": Bin.values(1),
            },
            source="transaction occupancy at the allocation edge",
            description="C-TAIL-ADV full context; S-TAIL-FULL is an illegal-input gap, not pass evidence",
        ),
    ),
    crosses=(
        CrossDef(
            "tail_count_wrap",
            ("load_count", "lq_tail_wrap"),
            description="C-TAIL-WRAP load count x LQ wrap boundary; R-TAIL-ADV",
        ),
    ),
    description=(
        "behavior_group=G-TAIL; requirements=R-TAIL-ADV; "
        "checkpoints=C-TAIL-ADV,C-TAIL-WRAP,C-TAIL-REDIRECT; "
        "scenarios=S-TAIL-COUNT,S-TAIL-WRAP-LQ,S-TAIL-WRAP-SQ,S-TAIL-PRIORITY,S-TAIL-FULL; "
        "observation=next-cycle lane0 startPtr lqIdx/sqIdx; sampling=monitor snapshot"
    ),
)


G_HEAD = CoverGroupDef(
    "G-HEAD",
    (
        CoverPointDef(
            "lq_deq_valid",
            {"invalid": Bin.values(0), "valid": Bin.values(1)},
            source="io_lqDeq_valid",
            description="C-HEAD-ADV LQ deq valid; R-HEAD-ADV",
        ),
        CoverPointDef(
            "lq_deq_count",
            _lq_deq_count_bins(),
            source="io_lqDeq_bits (4-bit, valid=0 counts as zero)",
            description="C-HEAD-ADV LQ deq count 0/1/2..14/15; S-HEAD-COUNT",
        ),
        CoverPointDef(
            "sq_deq_count",
            _sq_deq_count_bins(),
            source="io_sqDeq_bits (2-bit, valid=0 counts as zero)",
            description="C-HEAD-ADV SQ deq count 0/1/2/3; S-HEAD-COUNT",
        ),
        CoverPointDef(
            "head_wrap",
            {
                "none": Bin.values(0),
                "lq_wrap": Bin.values(1),
                "sq_wrap": Bin.values(2),
                "both_wrap": Bin.values(3),
            },
            source="transaction field derived from old/new toDispatch.headPtr by the 120/64 ring model",
            description="C-HEAD-WRAP LQ 119->0 / SQ 63->0 wrap class; S-HEAD-WRAP",
        ),
        CoverPointDef(
            "head_phase",
            {
                "pre_register": Bin.values(0),
                "after_register": Bin.values(1),
                "updated": Bin.values(2),
            },
            source="transaction sample phase relative to the deq register and the next clock edge",
            description="C-HEAD-ADV deq 1-cycle register + 1-edge update phase; S-HEAD-PHASE",
        ),
        CoverPointDef(
            "redirect_context",
            {
                "none": Bin.values(0),
                "redirect": Bin.values(1),
                "redirectptr": Bin.values(2),
            },
            source="io_redirect_valid, io_lqRedirectPtr_valid | io_sqRedirectPtr_valid",
            description="C-HEAD-WRAP head pointer must not be frozen by redirect; S-HEAD-WRAP",
        ),
        CoverPointDef(
            "concurrent_tail_path",
            {
                "head_only": Bin.values(0),
                "head_and_tail": Bin.values(1),
            },
            source="same-cycle deq and rename allocation history",
            description="C-HEAD-ADV head/tail path independence; S-HEAD-INDEP",
        ),
    ),
    crosses=(
        CrossDef(
            "head_count_wrap",
            ("lq_deq_count", "head_wrap"),
            description="C-HEAD-WRAP deq count x head wrap boundary; R-HEAD-ADV",
        ),
    ),
    description=(
        "behavior_group=G-HEAD; requirements=R-HEAD-ADV; "
        "checkpoints=C-HEAD-ADV,C-HEAD-WRAP; "
        "scenarios=S-HEAD-COUNT,S-HEAD-WRAP,S-HEAD-INDEP,S-HEAD-PHASE,S-OOD-QUEUE; "
        "observation=toDispatch.headPtr and 2-edge deq phase; sampling=monitor snapshot"
    ),
)


G_RECOVERY = CoverGroupDef(
    "G-RECOVERY",
    (
        CoverPointDef(
            "redirect_ptr_event",
            {
                "none": Bin.values(0),
                "lq_only": Bin.values(1),
                "sq_only": Bin.values(2),
                "both": Bin.values(3),
            },
            source="io_lqRedirectPtr_valid, io_sqRedirectPtr_valid",
            description="C-REDIRECT-RECOVER lq-only/sq-only/both redirectPtr; S-REC-PTR",
        ),
        CoverPointDef(
            "recover_stall_width",
            {
                "low": Bin.values(0),
                "one_cycle": Bin.values(1),
                "multi_cycle": Bin.values(2),
            },
            source="io_fromDispatch_recoverStall pulse width over consecutive cycles",
            description="C-REDIRECT-RECOVER registered recoverStall pulse width; S-REC-PTR",
        ),
        CoverPointDef(
            "state_window",
            {
                "idle": Bin.values(0),
                "established": Bin.values(1),
                "held_both": Bin.values(2),
                "held_one": Bin.values(3),
                "released": Bin.values(4),
            },
            source="transaction state reconstructed from io_fromRename_canAccept and recoverStall inputs",
            description="C-REDIRECT-RECOVER state window establishment/hold/release; S-REC-WINDOW",
        ),
        CoverPointDef(
            "release_order",
            {
                "none": Bin.values(0),
                "lq_first": Bin.values(1),
                "sq_first": Bin.values(2),
                "simultaneous": Bin.values(3),
            },
            source="io_lqRecoverStall, io_sqRecoverStall release order",
            description="C-REDIRECT-RECOVER only both-low releases the window; S-REC-RELEASE",
        ),
        CoverPointDef(
            "can_accept_during",
            {"high": Bin.values(0), "low": Bin.values(1)},
            source="io_fromRename_canAccept",
            description="C-REDIRECT-RECOVER canAccept level during recovery; R-REDIRECT-RECOVER",
        ),
        CoverPointDef(
            "tail_override",
            {
                "none": Bin.values(0),
                "lq": Bin.values(1),
                "sq": Bin.values(2),
                "both": Bin.values(3),
            },
            source="next-cycle lane0 startPtr compared with redirectPtr fields",
            description="C-REDIRECT-RECOVER tail override vs freeze; S-REC-PTR",
        ),
    ),
    crosses=(
        CrossDef(
            "recovery_event_release",
            ("redirect_ptr_event", "release_order"),
            description="C-REDIRECT-RECOVER redirectPtr event x recoverStall release order; R-REDIRECT-RECOVER",
        ),
    ),
    description=(
        "behavior_group=G-RECOVERY; requirements=R-REDIRECT-RECOVER; "
        "checkpoints=C-REDIRECT-RECOVER; "
        "scenarios=S-REC-PTR,S-REC-WINDOW,S-REC-RELEASE,S-NA-FAULT; "
        "observation=recoverStall pulse, canAccept window and tail override; sampling=monitor snapshot"
    ),
)


G_RESET = CoverGroupDef(
    "G-RESET",
    (
        CoverPointDef(
            "reset_level",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="reset",
            description="C-RESET reset level; R-RESET",
        ),
        CoverPointDef(
            "reset_phase",
            {
                "pre_reset": Bin.values(0),
                "during_reset": Bin.values(1),
                "release_first_edge": Bin.values(2),
                "after_release": Bin.values(3),
            },
            source="transaction sample phase relative to the asynchronous reset edge",
            description="C-RESET reset phase; first edge is separate from reset-high; S-RESET-CLEAR,S-RESET-FIRST",
        ),
        CoverPointDef(
            "prior_state",
            {
                "empty": Bin.values(0),
                "lq_nonzero": Bin.values(1),
                "sq_nonzero": Bin.values(2),
                "both_flags": Bin.values(3),
                "state_one": Bin.values(4),
                "deq_nonzero": Bin.values(5),
            },
            source="transaction pre-reset history of pointer/state/deq",
            description="C-RESET prior non-zero state class; S-RESET-NONZERO",
        ),
        CoverPointDef(
            "cleared_result",
            {
                "all_required_zero": Bin.values(0),
                "partial_mismatch": Bin.values(1),
            },
            source="io_toDispatch_* and io_fromRename_canAccept during reset",
            description="C-RESET required reset-cleared fields result; R-RESET",
        ),
        CoverPointDef(
            "regout_first_edge",
            {
                "first_edge_unchecked_gap": Bin.values(0),
                "defined_after_first_edge": Bin.values(1),
            },
            source="io_fromDispatch_canAccept, io_fromDispatch_recoverStall, io_enqLsq_req_*, io_enqLsq_needAlloc_*",
            description="C-RESET-REGOUT first-edge observation; OPEN-RESET-01 gap until independent criterion exists",
        ),
        CoverPointDef(
            "quiet_input_effect",
            {
                "no_effect": Bin.values(0),
                "effect": Bin.values(1),
            },
            source="transaction comparison of reset-high inputs against the cleared state",
            description="C-RESET reset-high input must not rewrite reset state; S-RESET-QUIET",
        ),
    ),
    description=(
        "behavior_group=G-RESET; requirements=R-RESET,R-RESET-REGOUT; "
        "checkpoints=C-RESET,C-RESET-REGOUT; "
        "scenarios=S-RESET-CLEAR,S-RESET-NONZERO,S-RESET-QUIET,S-RESET-FIRST,S-RESET-REGOUT; "
        "observation=toDispatch.headPtr, rename.canAccept, reset-cleared state; sampling=monitor snapshot"
    ),
)


COVER_GROUPS = (
    G_CLASSIFY,
    G_RENAME_PTR,
    G_RENAME_ACCEPT,
    G_DISPATCH_ACCEPT,
    G_DISPATCH_ENQ,
    G_ENQLSQ_FWD,
    G_TAIL,
    G_HEAD,
    G_RECOVERY,
    G_RESET,
)

# Convenient aliases for the environment stage; all point at the same objects.
GROUPS = COVER_GROUPS
FUNCTIONAL_COVER_GROUPS = COVER_GROUPS
COVER_GROUP_DEFS = {group.name: group for group in COVER_GROUPS}


# --- 7.2 coverage-point policy: goal / hit threshold / weight / ignore / cross ---
# This documents how the implemented points, bins and crosses are meant to be
# scored.  It does NOT change any bin or relax any target: every bin below is an
# equal-weight, non-ignored observation point.  A definition-complete model is not
# a behavioural pass; bin hit counts only exist after the environment drives the
# real frozen DUT and the monitor samples a complete snapshot in a later stage.
COVERAGE_POLICY = {
    "goal": (
        "Each functional group uses the Toffee default full-bin goal. No group or "
        "point lowers its goal; the goal orders later real-test sampling and does "
        "not assert a hit in this definition stage."
    ),
    "weight": (
        "All points and bins keep the default equal weight. No custom weight is "
        "assigned, so no observation is down-weighted to hide a gap."
    ),
    "ignore": (
        "No bin is marked ignore/disabled. gap and out-of-domain observations "
        "(OPEN-RESET-01/02, OPEN-ACCEPT-01, OPEN-RENAME-01, OPEN-SQFULL-01, "
        "OPEN-PAYLOAD-01, VERSION-MISMATCH-01, OPEN-VERIFY-01) stay visible so "
        "their unhit reasons are dispositioned in the later coverage review."
    ),
    "hit_threshold": (
        "Not asserted here. A bin is hit only when sample_group() receives a "
        "complete real monitor snapshot after the environment runs the frozen DUT; "
        "definition completeness or an auxiliary capture=False report is not a hit."
    ),
    "crosses": {
        "classify_count_context": "load_count x store_count x control_context; classification must not be masked by same-cycle redirect/redirectPtr.",
        "dispatch_condition_cross": "lq_occupancy x state_level x redirect_update; registered canAccept uses previous-cycle conditions.",
        "tail_count_wrap": "load_count x lq_tail_wrap; tail advance across the 120-ring boundary.",
        "head_count_wrap": "lq_deq_count x head_wrap; head advance across the 120/64-ring boundary.",
        "recovery_event_release": "redirect_ptr_event x release_order; redirectPtr pulse vs redirect window and recoverStall release order.",
    },
}


def point_sources(group_def: CoverGroupDef) -> dict[str, str]:
    """Return point-name -> real DUT port / transaction-field source map."""
    return {point.name: point.source or "" for point in group_def.points}


def snapshot_fields(group_def: CoverGroupDef) -> tuple[str, ...]:
    """Snapshot keys the environment must supply for one group."""
    return tuple(point.name for point in group_def.points)


def instantiate_groups(*, capture: bool = True) -> dict[str, Any]:
    """Instantiate every functional group for one native DUT execution."""
    return {
        group_def.name: group_def.instantiate(
            f"{DUT_NAME}.{group_def.name}", capture=capture
        )
        for group_def in COVER_GROUPS
    }


def sample_group(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample one instantiated group from a complete monitor snapshot.

    The point names are the snapshot keys.  A missing key is a verification
    infrastructure error, not a coverage miss and not a DUT failure, so this
    raises instead of silently sampling a partial or default value.
    """
    required = snapshot_fields(group.definition)
    missing = tuple(name for name in required if name not in snapshot)
    if missing:
        raise KeyError(
            f"coverage snapshot for {group.definition.name} is missing {missing}"
        )
    return group.sample({name: snapshot[name] for name in required})


def bind_group(
    group: Any,
    *,
    trigger: Any,
    fields: Mapping[str, Any],
    strategy: str = "auto",
) -> Any:
    """Bind a group to a real trigger when the environment uses native sampling.

    The current groups are transaction/decision groups and are normally fed by
    `sample_group()` from the monitor.  This helper is kept for a group whose
    snapshot is available as direct signal fields; `trigger` must be the real
    `RisingEdge(dut.clock)` and every field must come from a real DUT pin.
    """
    return group.bind(trigger=trigger, fields=dict(fields), strategy=strategy)


def aux_self_check_group() -> CoverGroupDef:
    """Local consistency covergroup; instantiate with capture=False only."""
    return CoverGroupDef(
        "AUX-COVERAGE-SELFCHECK",
        (
            CoverPointDef(
                "requirement_coverage",
                {"complete": Bin.values(0), "missing": Bin.values(1)},
                source="GROUP_TRACE requirement ids",
                description="AUX self-check: all 13 requirements are assigned; not DUT functional credit",
            ),
            CoverPointDef(
                "checkpoint_coverage",
                {"complete": Bin.values(0), "missing": Bin.values(1)},
                source="GROUP_TRACE checkpoint ids",
                description="AUX self-check: all 18 checkpoints are assigned; not DUT functional credit",
            ),
            CoverPointDef(
                "scenario_coverage",
                {"complete": Bin.values(0), "missing": Bin.values(1)},
                source="GROUP_TRACE scenario ids and SCENARIO_STATUS",
                description="AUX self-check: all 51 verification scenarios are assigned; not DUT functional credit",
            ),
            CoverPointDef(
                "group_metadata",
                {"complete": Bin.values(0), "missing": Bin.values(1)},
                source="COVER_GROUPS descriptions",
                description="AUX self-check: each group description names its behavior group and IDs",
            ),
            CoverPointDef(
                "sampling_contract",
                {"declared": Bin.values(0), "missing": Bin.values(1)},
                source="point source/description strings",
                description="AUX self-check: every point has a real observation source and ID description",
            ),
        ),
        description=(
            "auxiliary capture=False self-check for coverage definition bookkeeping; "
            "never part of the formal functional-coverage JSON"
        ),
    )


def definition_self_check() -> dict[str, Any]:
    """Check the definition graph against design and verification IDs.

    This proves only that the coverage bookkeeping is complete and internally
    consistent.  It is not a behavioural pass and must not be reported as one.
    """
    errors: list[str] = []
    group_names = tuple(group.name for group in COVER_GROUPS)
    if group_names != FUNCTIONAL_GROUP_IDS:
        errors.append(f"functional group ids mismatch: {group_names}")

    traced_requirements = {req for trace in GROUP_TRACE.values() for req in trace["requirements"]}
    traced_checkpoints = {cp for trace in GROUP_TRACE.values() for cp in trace["checkpoints"]}
    traced_scenarios = {sc for trace in GROUP_TRACE.values() for sc in trace["scenarios"]}
    if traced_requirements != set(REQUIREMENT_IDS):
        errors.append(
            "requirement trace mismatch: missing=%r extra=%r"
            % (sorted(set(REQUIREMENT_IDS) - traced_requirements), sorted(traced_requirements - set(REQUIREMENT_IDS)))
        )
    if traced_checkpoints != set(CHECKPOINT_IDS):
        errors.append(
            "checkpoint trace mismatch: missing=%r extra=%r"
            % (sorted(set(CHECKPOINT_IDS) - traced_checkpoints), sorted(traced_checkpoints - set(CHECKPOINT_IDS)))
        )
    if traced_scenarios != set(SCENARIO_STATUS):
        errors.append(
            "scenario trace mismatch: missing=%r extra=%r"
            % (sorted(set(SCENARIO_STATUS) - traced_scenarios), sorted(traced_scenarios - set(SCENARIO_STATUS)))
        )

    for group_def in COVER_GROUPS:
        trace = GROUP_TRACE.get(group_def.name)
        if trace is None:
            errors.append(f"{group_def.name}: missing GROUP_TRACE entry")
            continue
        for requirement in trace["requirements"]:
            if requirement not in REQUIREMENT_IDS:
                errors.append(f"{group_def.name}: unknown requirement {requirement}")
        for checkpoint in trace["checkpoints"]:
            if checkpoint not in CHECKPOINT_IDS:
                errors.append(f"{group_def.name}: unknown checkpoint {checkpoint}")
        for scenario in trace["scenarios"]:
            if scenario not in SCENARIO_STATUS:
                errors.append(f"{group_def.name}: unknown scenario {scenario}")
        description = group_def.description or ""
        for item in trace["requirements"] + trace["checkpoints"] + trace["scenarios"]:
            if item not in description:
                errors.append(f"{group_def.name}: description does not name {item}")

        names: set[str] = set()
        for point in group_def.points:
            if point.name in names:
                errors.append(f"{group_def.name}: duplicate point {point.name}")
            names.add(point.name)
            if not point.source:
                errors.append(f"{group_def.name}.{point.name}: empty source")
            if not point.description:
                errors.append(f"{group_def.name}.{point.name}: empty description")
            else:
                if not any(cp in point.description for cp in CHECKPOINT_IDS):
                    errors.append(f"{group_def.name}.{point.name}: description lacks checkpoint id")

    return {
        "ok": not errors,
        "errors": tuple(errors),
        "group_count": len(COVER_GROUPS),
        "requirement_count": len(REQUIREMENT_IDS),
        "checkpoint_count": len(CHECKPOINT_IDS),
        "scenario_count": len(SCENARIO_STATUS),
        "point_count": sum(len(group.points) for group in COVER_GROUPS),
    }


def assert_definition_consistency() -> dict[str, Any]:
    """Raise AssertionError with the exact broken ID if the definition drifts."""
    result = definition_self_check()
    if not result["ok"]:
        raise AssertionError("coverage definition self-check failed: " + "; ".join(result["errors"]))
    return result


def run_aux_self_check() -> dict[str, Any]:
    """Run the local self-check with capture=False and assert all aux bins hit."""
    result = assert_definition_consistency()
    group = aux_self_check_group().instantiate(
        f"{DUT_NAME}.AUX-COVERAGE-SELFCHECK", capture=False
    )
    group.sample(
        {
            "requirement_coverage": 0,
            "checkpoint_coverage": 0,
            "scenario_coverage": 0,
            "group_metadata": 0,
            "sampling_contract": 0,
        }
    )
    report = group.report()
    if report.get("coverage") != 100.0:
        raise AssertionError(f"auxiliary coverage self-check did not reach 100%: {report.get('coverage')}")
    return {"definition": result, "aux_coverage": report.get("coverage"), "aux_report": report}


# Import-time bookkeeping result; no DUT simulation and no functional credit.
DEFINITION_CHECK = definition_self_check()
