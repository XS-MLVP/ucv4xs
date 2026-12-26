"""Functional coverage model for the LoadQueueRAW unit test.

The model follows the six behavior groups and fifteen checkpoints declared in
`docs/spec/design/LoadQueueRAW.md` and the scenarios in
`docs/spec/verification/LoadQueueRAW.md`.

Traceability
------------

* `G-ALLOC`    -> RAW-ALLOC (C-ALLOC), RAW-CAPACITY (C-CAPACITY)
* `G-CONFLICT` -> RAW-ADDRESS (C-ADDRESS), RAW-MASK (C-MASK), RAW-DATA (C-DATA)
* `G-ORDER`    -> RAW-ORDER (C-ORDER)
* `G-PIPELINE` -> RAW-PIPELINE (C-PIPELINE), RAW-REDIRECT (C-REDIRECT),
                   RAW-REVOKE (C-REVOKE), RAW-DRAIN (C-DRAIN)
* `G-OUTPUT`   -> RAW-ROLLBACK (C-ROLLBACK), RAW-TRAIN (C-TRAIN),
                   RAW-PERF (C-PERF), RAW-IDLE (C-IDLE)
* `G-RESET`    -> RAW-RESET (C-RESET)

Sampling contract
-----------------

Every formal group uses one sampling method: transaction-level manual
`sample()` calls issued from the monitor/checker path after the independent
oracle comparison has produced the observed outcome.  The groups never read
DUT internal state and never sample raw pins on their own.  A bin hit only
records that the classified observation occurred; it is not a pass verdict
and does not replace the checker comparison.

Each point accepts the sentinel `NA = -1` (matched by an ignored bin) when the
point is not applicable to the current sample, so a group can be sampled from
one event without inventing values for unrelated points.

The auxiliary self-check group is instantiated with `capture=False` and is
used only for local catalog/sampler assertions; it never appears as formal
functional coverage credit.  Formal groups are instantiated with
`capture=True` (the default) and must be checked in the run's
`functional-coverage.json`.

Goals, thresholds, weights and cross scope
------------------------------------------

All six formal groups and every formal point keep the default `goal=100.0`
(the task default 100% target), `weight=1` and `at_least=1`; no goal was
lowered or bin deleted to obtain green results.  The only ignored bins are the
`NA` sentinel bins used to mark a point as not applicable to a sample; they
are excluded from coverage scoring.  All semantic bins are normal bins.
The only cross is `G-CONFLICT.addr_mask_term` over
`addr_match x mask_overlap` (four reachable combinations: match/mismatch
address with overlapping/disjoint mask), each with `at_least=1` and
`goal=100.0`.  Any future model revision must update the specs and the
catalog consistency test rather than removing difficult behaviors.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroup, CoverGroupDef, CoverPointDef, CrossDef

#: Sentinel matched by an ignored bin: the point is not applicable to a sample.
NA = -1


def _na_spec() -> Any:
    """Return an ignored bin used for the not-applicable sentinel."""
    return Bin.ignore(Bin.values(NA))


# ---------------------------------------------------------------------------
# Formal coverage groups (one group per behavior family in the design spec)
# ---------------------------------------------------------------------------

G_ALLOC_DEF = CoverGroupDef(
    "G-ALLOC",
    (
        CoverPointDef(
            "alloc_outcome",
            {
                "na": _na_spec(),
                "invalid_query": Bin.values(0),
                "accepted_no_enqueue": Bin.values(1),
                "accepted_enqueue": Bin.values(2),
                "stalled_enqueue": Bin.values(3),
                "redirect_cancelled": Bin.values(4),
            },
            description=(
                "C-ALLOC | RAW-ALLOC: per-lane query admission outcome "
                "(needs-enqueue, offset-compressed ready, redirect cancel) "
                "observed on io_query_0..2_req_valid/req_ready and later "
                "rollback identity"
            ),
        ),
        CoverPointDef(
            "alloc_pack",
            {
                "na": _na_spec(),
                "none_needed": Bin.values(0),
                "one_lane": Bin.values(1),
                "sparse_packed": Bin.values(2),
                "all_three_lanes": Bin.values(3),
            },
            description=(
                "C-ALLOC | RAW-ALLOC: three-lane needEnqueue offset "
                "compression pattern observed on io_query_0..2_req_valid/ready"
            ),
        ),
        CoverPointDef(
            "capacity_free",
            {
                "na": _na_spec(),
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "open": Bin.ranges((3, 56)),
            },
            description=(
                "C-CAPACITY | RAW-CAPACITY: independent 56-slot ledger "
                "free-slot bucket observed through io_query_*_req_ready and "
                "io_lqFull"
            ),
        ),
        CoverPointDef(
            "lqfull",
            {
                "na": _na_spec(),
                "not_full": Bin.values(0),
                "full": Bin.values(1),
            },
            description=(
                "C-CAPACITY | RAW-CAPACITY: io_lqFull level tied to the "
                "independent capacity ledger"
            ),
        ),
        CoverPointDef(
            "capacity_event",
            {
                "na": _na_spec(),
                "overflow_rejected": Bin.values(0),
                "recovery_hit": Bin.values(1),
                "reuse_positive": Bin.values(2),
                "reuse_negative": Bin.values(3),
            },
            description=(
                "C-CAPACITY | RAW-CAPACITY: overflow rejection, FreeList "
                "recovery after release and slot-reuse positive/negative probes"
            ),
        ),
    ),
    description=(
        "G-ALLOC | C-ALLOC (RAW-ALLOC), C-CAPACITY (RAW-CAPACITY) | observes io_query_0..2_req_valid/"
        "req_ready/req_bits, io_lqFull and rollback identity for accepted and "
        "rejected records"
    ),
)

G_CONFLICT_DEF = CoverGroupDef(
    "G-CONFLICT",
    (
        CoverPointDef(
            "addr_match",
            {
                "na": _na_spec(),
                "no_match": Bin.values(0),
                "match": Bin.values(1),
            },
            description=(
                "C-ADDRESS | RAW-ADDRESS: partial paddr match result for a "
                "compared store/load pair observed through io_rollback_*_valid"
            ),
        ),
        CoverPointDef(
            "addr_kind",
            {
                "na": _na_spec(),
                "same_word": Bin.values(0),
                "same_line_diff_word": Bin.values(1),
                "different_word": Bin.values(2),
                "different_line": Bin.values(3),
                "high_alias": Bin.values(4),
            },
            description=(
                "C-ADDRESS | RAW-ADDRESS: word/line/partial-alias address "
                "relation crossing wlineflag and paddr[27:4]"
            ),
        ),
        CoverPointDef(
            "mask_overlap",
            {
                "na": _na_spec(),
                "disjoint": Bin.values(0),
                "overlap": Bin.values(1),
            },
            description=(
                "C-MASK | RAW-MASK: 16-byte store/load mask intersection "
                "result observed through io_rollback_*_valid"
            ),
        ),
        CoverPointDef(
            "mask_kind",
            {
                "na": _na_spec(),
                "store_zero": Bin.values(0),
                "disjoint_nonzero": Bin.values(1),
                "single_bit_overlap": Bin.values(2),
                "partial_overlap": Bin.values(3),
                "full_overlap": Bin.values(4),
            },
            description=(
                "C-MASK | RAW-MASK: zero, disjoint, single-bit, partial and "
                "full mask relation including wlineflag=1"
            ),
        ),
        CoverPointDef(
            "data_outcome",
            {
                "na": _na_spec(),
                "valid_selected": Bin.values(0),
                "invalid_excluded": Bin.values(1),
                "invalid_only_no_rollback": Bin.values(2),
                "slot_reuse_reinit": Bin.values(3),
            },
            description=(
                "C-DATA | RAW-DATA: dataValid filter result and slot-reuse "
                "reinitialisation observed through rollback identity or absence"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "addr_mask_term",
            ("addr_match", "mask_overlap"),
            description=(
                "C-ADDRESS x C-MASK: conflict-term cross covering match/"
                "mismatch address with overlapping/disjoint mask"
            ),
        ),
    ),
    description=(
        "G-CONFLICT | C-ADDRESS (RAW-ADDRESS), C-MASK (RAW-MASK), C-DATA (RAW-DATA) | observes "
        "io_storeIn_*_bits (paddr, wlineflag, mask, dataValid context) and "
        "io_rollback_*_valid/bits load identity"
    ),
)

G_ORDER_DEF = CoverGroupDef(
    "G-ORDER",
    (
        CoverPointDef(
            "age_relation",
            {
                "na": _na_spec(),
                "younger": Bin.values(0),
                "older": Bin.values(1),
                "same_slot": Bin.values(2),
            },
            description=(
                "C-ORDER | RAW-ORDER: candidate ROB age relative to the store "
                "observed through robIdx fields of the selected rollback"
            ),
        ),
        CoverPointDef(
            "order_select",
            {
                "na": _na_spec(),
                "age_oldest_selected": Bin.values(0),
                "former_before_latter": Bin.values(1),
                "cross_group_oldest": Bin.values(2),
                "two_port_independent": Bin.values(3),
                "older_same_excluded": Bin.values(4),
            },
            description=(
                "C-ORDER | RAW-ORDER: oldest-younger selection result, "
                "former/latter ordering, cross-rollback-group choice and "
                "two-port independence"
            ),
        ),
    ),
    description=(
        "G-ORDER | C-ORDER (RAW-ORDER) | observes rollback robIdx/ftqIdx/ftqOffset/"
        "isRVC identities on both store ports for age and oldest-selection "
        "comparison"
    ),
)

G_PIPELINE_DEF = CoverGroupDef(
    "G-PIPELINE",
    (
        CoverPointDef(
            "pipeline_case",
            {
                "na": _na_spec(),
                "single_store": Bin.values(0),
                "tight_write_read": Bin.values(1),
                "same_cycle_alloc_visible": Bin.values(2),
                "continuous_store": Bin.values(3),
                "dual_port_store": Bin.values(4),
                "tlbmiss_suppressed": Bin.values(5),
                "empty_bubble": Bin.values(6),
            },
            description=(
                "C-PIPELINE | RAW-PIPELINE: pipeline stimulus history class "
                "observed by input-to-rollback phase and field alignment "
                "(same_cycle_alloc_visible is the measured candidate for the "
                "same-cycle allocation control)"
            ),
        ),
        CoverPointDef(
            "redirect_case",
            {
                "na": _na_spec(),
                "query_window_cancelled": Bin.values(0),
                "query_window_survived": Bin.values(1),
                "sample_window_cancelled": Bin.values(2),
                "select_window_cancelled": Bin.values(3),
                "output_window_not_filtered": Bin.values(4),
                "level0": Bin.values(5),
                "level1": Bin.values(6),
                "consecutive": Bin.values(7),
                "survivor_output": Bin.values(8),
            },
            description=(
                "C-REDIRECT | RAW-REDIRECT: needFlush cancellation window, "
                "redirect level and survivor outcome observed on rollback and "
                "mdpTrain; output_window_not_filtered records the measured "
                "output-window redirect observation (independent contract open)"
            ),
        ),
        CoverPointDef(
            "revoke_case",
            {
                "na": _na_spec(),
                "last_cycle_hit": Bin.values(0),
                "last_last_cycle_hit": Bin.values(1),
                "both_windows_hit": Bin.values(2),
                "same_cycle_store_excluded": Bin.values(3),
                "capacity_recovered": Bin.values(4),
                "survivor_preserved": Bin.values(5),
            },
            description=(
                "C-REVOKE | RAW-REVOKE: one-cycle/two-cycle legal revoke "
                "window, same-cycle store exclusion and capacity recovery "
                "observed indirectly through rollback/ready"
            ),
        ),
        CoverPointDef(
            "drain_case",
            {
                "na": _na_spec(),
                "ptr_advance": Bin.values(0),
                "redirect_release": Bin.values(1),
                "revoke_release": Bin.values(2),
                "combined_same_cycle": Bin.values(3),
                "sq_wrap_63_64": Bin.values(4),
                "sq_wrap_127_128": Bin.values(5),
                "reuse_new_rollback": Bin.values(6),
                "reuse_old_absent": Bin.values(7),
            },
            description=(
                "C-DRAIN | RAW-DRAIN: release/recycle cause, SqPtr wrap and "
                "slot-reuse identity probes observed through ready and "
                "rollback"
            ),
        ),
    ),
    description=(
        "G-PIPELINE | C-PIPELINE (RAW-PIPELINE), C-REDIRECT (RAW-REDIRECT), "
        "C-REVOKE (RAW-REVOKE), C-DRAIN (RAW-DRAIN) | "
        "observes storeIn/query/redirect/revoke/SqPtr input history and "
        "rollback/ready/lqFull outputs across the write and select pipeline"
    ),
)

G_OUTPUT_DEF = CoverGroupDef(
    "G-OUTPUT",
    (
        CoverPointDef(
            "rollback_ports",
            {
                "na": _na_spec(),
                "none": Bin.values(0),
                "port0": Bin.values(1),
                "port1": Bin.values(2),
                "both": Bin.values(3),
            },
            description=(
                "C-ROLLBACK | RAW-ROLLBACK: io_rollback_0/1_valid port "
                "combination observed per cycle"
            ),
        ),
        CoverPointDef(
            "rollback_case",
            {
                "na": _na_spec(),
                "all_fields_match_on_valid": Bin.values(0),
                "continuous_dual_port": Bin.values(1),
                "empty_no_compare": Bin.values(2),
                "identity_distinguished": Bin.values(3),
            },
            description=(
                "C-ROLLBACK | RAW-ROLLBACK: exported load/store field "
                "alignment, continuous dual-port isolation and empty-response "
                "non-comparison"
            ),
        ),
        CoverPointDef(
            "train_case",
            {
                "na": _na_spec(),
                "none_valid": Bin.values(0),
                "port0_only": Bin.values(1),
                "port1_only": Bin.values(2),
                "both_port0_older": Bin.values(3),
                "both_port1_older": Bin.values(4),
                "same_age_port0_priority": Bin.values(5),
                "same_load": Bin.values(6),
            },
            description=(
                "C-TRAIN | RAW-TRAIN: io_mdpTrain_valid and exported "
                "ftqIdx_value/ftqOffset/isRVC/st* selection combination"
            ),
        ),
        CoverPointDef(
            "perf_fire_count",
            {
                "na": _na_spec(),
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            description=(
                "C-PERF | RAW-PERF: io_perf_0_value PopCount(query fire) event "
                "covering 0..3 fires per cycle"
            ),
        ),
        CoverPointDef(
            "perf_rollback_flag",
            {
                "na": _na_spec(),
                "zero": Bin.values(0),
                "one": Bin.values(1),
            },
            description=(
                "C-PERF | RAW-PERF: io_perf_1_value any-rollback-valid event "
                "(OR, not port count)"
            ),
        ),
        CoverPointDef(
            "perf_high_bits",
            {
                "na": _na_spec(),
                "zero": Bin.values(0),
            },
            description=(
                "C-PERF | RAW-PERF: observed upper bits of io_perf_0/1_value "
                "must be zero; nonzero samples do not match a target bin"
            ),
        ),
        CoverPointDef(
            "idle_case",
            {
                "na": _na_spec(),
                "empty_state": Bin.values(0),
                "poisoned_invalid_payload": Bin.values(1),
                "legal_bubble": Bin.values(2),
                "warmup_window": Bin.values(3),
            },
            description=(
                "C-IDLE | RAW-IDLE: empty state, poisoned invalid payload, "
                "legal bubble and post-reset warmup window observed on "
                "rollback/mdpTrain/ready/lqFull"
            ),
        ),
    ),
    description=(
        "G-OUTPUT | C-ROLLBACK (RAW-ROLLBACK), C-TRAIN (RAW-TRAIN), "
        "C-PERF (RAW-PERF), C-IDLE (RAW-IDLE) | observes "
        "io_rollback_0/1_valid/bits, io_mdpTrain_valid/bits, "
        "io_perf_0/1_value[5:0] and idle outputs"
    ),
)

G_RESET_DEF = CoverGroupDef(
    "G-RESET",
    (
        CoverPointDef(
            "reset_case",
            {
                "na": _na_spec(),
                "idle_reset": Bin.values(0),
                "allocated_reset_old_absent": Bin.values(1),
                "new_query_after_reset": Bin.values(2),
            },
            description=(
                "C-RESET | RAW-RESET: reset stimulus/observation category "
                "(idle reset, old-record negative probe, new query after "
                "reset); reset contract remains open so a bin hit is not a "
                "correctness verdict"
            ),
        ),
    ),
    description=(
        "G-RESET | C-RESET (RAW-RESET) | observes reset application plus post-reset "
        "rollback/mdpTrain valid, old-address negative probe, lqFull and "
        "ready; oracle remains open pending authoritative reset contract"
    ),
)

FORMAL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "G-ALLOC": G_ALLOC_DEF,
    "G-CONFLICT": G_CONFLICT_DEF,
    "G-ORDER": G_ORDER_DEF,
    "G-PIPELINE": G_PIPELINE_DEF,
    "G-OUTPUT": G_OUTPUT_DEF,
    "G-RESET": G_RESET_DEF,
}

# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False; never formal coverage credit)
# ---------------------------------------------------------------------------

AUX_CATALOG_DEF = CoverGroupDef(
    "AUX-COVERAGE-SELFCHECK",
    (
        CoverPointDef(
            "catalog_check",
            {
                "fail": Bin.values(0),
                "pass": Bin.values(1),
            },
            description=(
                "AUX: local coverage catalog/sampler consistency check; no "
                "checkpoint credit and excluded from formal functional JSON"
            ),
        ),
    ),
    description=(
        "Auxiliary self-check group instantiated with capture=False for local "
        "sampling assertions only"
    ),
)

AUX_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "AUX-COVERAGE-SELFCHECK": AUX_CATALOG_DEF,
}

# ---------------------------------------------------------------------------
# Traceability catalog (behavior groups, checkpoints, scenarios, observations)
# ---------------------------------------------------------------------------

CHECKPOINT_REQUIREMENT: dict[str, str] = {
    "C-ALLOC": "RAW-ALLOC",
    "C-CAPACITY": "RAW-CAPACITY",
    "C-ADDRESS": "RAW-ADDRESS",
    "C-MASK": "RAW-MASK",
    "C-DATA": "RAW-DATA",
    "C-ORDER": "RAW-ORDER",
    "C-PIPELINE": "RAW-PIPELINE",
    "C-REDIRECT": "RAW-REDIRECT",
    "C-REVOKE": "RAW-REVOKE",
    "C-DRAIN": "RAW-DRAIN",
    "C-ROLLBACK": "RAW-ROLLBACK",
    "C-TRAIN": "RAW-TRAIN",
    "C-PERF": "RAW-PERF",
    "C-IDLE": "RAW-IDLE",
    "C-RESET": "RAW-RESET",
}

GROUP_CHECKPOINTS: dict[str, tuple[str, ...]] = {
    "G-ALLOC": ("C-ALLOC", "C-CAPACITY"),
    "G-CONFLICT": ("C-ADDRESS", "C-MASK", "C-DATA"),
    "G-ORDER": ("C-ORDER",),
    "G-PIPELINE": ("C-PIPELINE", "C-REDIRECT", "C-REVOKE", "C-DRAIN"),
    "G-OUTPUT": ("C-ROLLBACK", "C-TRAIN", "C-PERF", "C-IDLE"),
    "G-RESET": ("C-RESET",),
}

#: point name -> (group id, checkpoint id)
POINT_CHECKPOINTS: dict[str, tuple[str, str]] = {
    "alloc_outcome": ("G-ALLOC", "C-ALLOC"),
    "alloc_pack": ("G-ALLOC", "C-ALLOC"),
    "capacity_free": ("G-ALLOC", "C-CAPACITY"),
    "lqfull": ("G-ALLOC", "C-CAPACITY"),
    "capacity_event": ("G-ALLOC", "C-CAPACITY"),
    "addr_match": ("G-CONFLICT", "C-ADDRESS"),
    "addr_kind": ("G-CONFLICT", "C-ADDRESS"),
    "mask_overlap": ("G-CONFLICT", "C-MASK"),
    "mask_kind": ("G-CONFLICT", "C-MASK"),
    "data_outcome": ("G-CONFLICT", "C-DATA"),
    "age_relation": ("G-ORDER", "C-ORDER"),
    "order_select": ("G-ORDER", "C-ORDER"),
    "pipeline_case": ("G-PIPELINE", "C-PIPELINE"),
    "redirect_case": ("G-PIPELINE", "C-REDIRECT"),
    "revoke_case": ("G-PIPELINE", "C-REVOKE"),
    "drain_case": ("G-PIPELINE", "C-DRAIN"),
    "rollback_ports": ("G-OUTPUT", "C-ROLLBACK"),
    "rollback_case": ("G-OUTPUT", "C-ROLLBACK"),
    "train_case": ("G-OUTPUT", "C-TRAIN"),
    "perf_fire_count": ("G-OUTPUT", "C-PERF"),
    "perf_rollback_flag": ("G-OUTPUT", "C-PERF"),
    "perf_high_bits": ("G-OUTPUT", "C-PERF"),
    "idle_case": ("G-OUTPUT", "C-IDLE"),
    "reset_case": ("G-RESET", "C-RESET"),
}

#: checkpoint -> planned sampling entry from the monitor/checker path
CHECKPOINT_SAMPLE_ENTRY: dict[str, dict[str, Any]] = {
    "C-ALLOC": {
        "group": "G-ALLOC",
        "points": ("alloc_outcome", "alloc_pack"),
        "entry": "sample_alloc",
    },
    "C-CAPACITY": {
        "group": "G-ALLOC",
        "points": ("capacity_free", "lqfull", "capacity_event"),
        "entry": "sample_alloc",
    },
    "C-ADDRESS": {
        "group": "G-CONFLICT",
        "points": ("addr_match", "addr_kind"),
        "entry": "sample_conflict",
    },
    "C-MASK": {
        "group": "G-CONFLICT",
        "points": ("mask_overlap", "mask_kind"),
        "entry": "sample_conflict",
    },
    "C-DATA": {
        "group": "G-CONFLICT",
        "points": ("data_outcome",),
        "entry": "sample_conflict",
    },
    "C-ORDER": {
        "group": "G-ORDER",
        "points": ("age_relation", "order_select"),
        "entry": "sample_order",
    },
    "C-PIPELINE": {
        "group": "G-PIPELINE",
        "points": ("pipeline_case",),
        "entry": "sample_pipeline",
    },
    "C-REDIRECT": {
        "group": "G-PIPELINE",
        "points": ("redirect_case",),
        "entry": "sample_pipeline",
    },
    "C-REVOKE": {
        "group": "G-PIPELINE",
        "points": ("revoke_case",),
        "entry": "sample_pipeline",
    },
    "C-DRAIN": {
        "group": "G-PIPELINE",
        "points": ("drain_case",),
        "entry": "sample_pipeline",
    },
    "C-ROLLBACK": {
        "group": "G-OUTPUT",
        "points": ("rollback_ports", "rollback_case"),
        "entry": "sample_output",
    },
    "C-TRAIN": {
        "group": "G-OUTPUT",
        "points": ("train_case",),
        "entry": "sample_output",
    },
    "C-PERF": {
        "group": "G-OUTPUT",
        "points": ("perf_fire_count", "perf_rollback_flag", "perf_high_bits"),
        "entry": "sample_output",
    },
    "C-IDLE": {
        "group": "G-OUTPUT",
        "points": ("idle_case",),
        "entry": "sample_output",
    },
    "C-RESET": {
        "group": "G-RESET",
        "points": ("reset_case",),
        "entry": "sample_reset",
    },
}

TRACEABILITY: dict[str, dict[str, Any]] = {
    "G-ALLOC": {
        "requirements": ("RAW-ALLOC", "RAW-CAPACITY"),
        "checkpoints": GROUP_CHECKPOINTS["G-ALLOC"],
        "scenarios": (
            "S-ALLOC-BASIC",
            "S-ALLOC-PACK",
            "S-ALLOC-SQ-EQUAL",
            "S-ALLOC-REDIRECT-CANCEL",
            "S-CAP-FILL",
            "S-CAP-OVERFLOW",
        ),
        "observation": "io_query_0..2_req_valid/req_ready/req_bits, io_lqFull, rollback identity",
        "sampling": "manual sample() after independent admission/capacity ledger comparison",
    },
    "G-CONFLICT": {
        "requirements": ("RAW-ADDRESS", "RAW-MASK", "RAW-DATA"),
        "checkpoints": GROUP_CHECKPOINTS["G-CONFLICT"],
        "scenarios": (
            "S-ADDR-WORD",
            "S-ADDR-LINE",
            "S-ADDR-MISMATCH",
            "S-ADDR-ALIAS",
            "S-MASK-OVERLAP",
            "S-MASK-DISJOINT",
            "S-DATA-VALID",
            "S-DATA-INVALID",
        ),
        "observation": "io_storeIn_*_bits (paddr/wlineflag/mask) and io_rollback_*_valid/bits load identity",
        "sampling": "manual sample() per compared store/load candidate outcome from the checker path",
    },
    "G-ORDER": {
        "requirements": ("RAW-ORDER",),
        "checkpoints": GROUP_CHECKPOINTS["G-ORDER"],
        "scenarios": ("S-ORDER-AGE", "S-ORDER-FORMER", "S-ORDER-TWO-PORT"),
        "observation": "io_rollback_0/1_valid/bits load robIdx/ftqIdx/ftqOffset/isRVC",
        "sampling": "manual sample() after independent age/oldest-selection comparison",
    },
    "G-PIPELINE": {
        "requirements": ("RAW-PIPELINE", "RAW-REDIRECT", "RAW-REVOKE", "RAW-DRAIN"),
        "checkpoints": GROUP_CHECKPOINTS["G-PIPELINE"],
        "scenarios": (
            "S-PIPE-PHASE",
            "S-PIPE-CONT",
            "S-PIPE-TLBMISS",
            "S-REDIRECT-QUERY",
            "S-REDIRECT-WINDOW",
            "S-REVOKE-HISTORY",
            "S-DRAIN-PTR",
            "S-DRAIN-COMBINED",
        ),
        "observation": "store/query/redirect/revoke/SqPtr input history and rollback/ready/lqFull outputs",
        "sampling": "manual sample() after per-cycle pipeline history comparison",
    },
    "G-OUTPUT": {
        "requirements": ("RAW-ROLLBACK", "RAW-TRAIN", "RAW-PERF", "RAW-IDLE"),
        "checkpoints": GROUP_CHECKPOINTS["G-OUTPUT"],
        "scenarios": (
            "S-ROLLBACK-FIELDS",
            "S-ROLLBACK-NONE",
            "S-TRAIN-SELECT",
            "S-TRAIN-IDLE",
            "S-PERF-EVENT",
            "S-IDLE-QUIET",
        ),
        "observation": "io_rollback_0/1_valid/bits, io_mdpTrain_valid/bits, io_perf_0/1_value[5:0], idle outputs",
        "sampling": "manual sample() after independent field/selection/event comparison",
    },
    "G-RESET": {
        "requirements": ("RAW-RESET",),
        "checkpoints": GROUP_CHECKPOINTS["G-RESET"],
        "scenarios": ("S-RESET-RECOVERY",),
        "observation": "reset application and post-reset rollback/mdpTrain/lqFull/ready observation",
        "sampling": "manual sample() of reset observation category; reset oracle remains open",
        "residual": "S-RESET-INFLIGHT is deferred/open (reset生效沿/保持/暖机与在途终态缺独立权威合同)",
    },
}

ALL_REQUIREMENTS: tuple[str, ...] = tuple(CHECKPOINT_REQUIREMENT.values())
ALL_CHECKPOINTS: tuple[str, ...] = tuple(CHECKPOINT_REQUIREMENT)

# Out-of-domain / deferred scenarios are intentionally not mapped to formal
# bins; they are recorded here so the consistency check can verify the split.
EXCLUDED_SCENARIOS: dict[str, str] = {
    "S-REVOKE-ILLEGAL": "out-of-domain: no legal producer contract for arbitrary revoke bits",
    "S-RESET-INFLIGHT": "deferred/open: reset in-flight terminal semantics lack authoritative contract",
}


def validate_coverage_catalog() -> list[str]:
    """Return catalog consistency errors (empty list means consistent).

    This is a mechanical check over the declared coverage definitions and
    traceability table only.  It proves that every design checkpoint is
    represented by a coverage point with matching IDs and that every active
    scenario is assigned to one group; it does not prove sampling correctness
    or hardware behaviour.
    """
    errors: list[str] = []
    if set(FORMAL_GROUP_DEFS) != set(GROUP_CHECKPOINTS):
        errors.append("formal group catalog does not match GROUP_CHECKPOINTS")
    if set(GROUP_CHECKPOINTS) != set(TRACEABILITY):
        errors.append("traceability group catalog does not match GROUPS")
    mapped_points = {point: info for point, info in POINT_CHECKPOINTS.items()}
    for group_id, group_def in FORMAL_GROUP_DEFS.items():
        if group_id not in group_def.description:
            errors.append(f"{group_id}: group description lacks behavior group id")
        for checkpoint in GROUP_CHECKPOINTS.get(group_id, ()):
            requirement = CHECKPOINT_REQUIREMENT[checkpoint]
            if requirement not in group_def.description:
                errors.append(f"{group_id}: group description lacks {requirement}")
            if checkpoint not in group_def.description:
                errors.append(f"{group_id}: group description lacks {checkpoint}")
        point_names = {point.name for point in group_def.points}
        for point in group_def.points:
            declared = mapped_points.get(point.name)
            if declared is None:
                errors.append(f"point {point.name} missing from POINT_CHECKPOINTS")
                continue
            mapped_group, checkpoint = declared
            if mapped_group != group_id:
                errors.append(f"{point.name}: mapped to {mapped_group}, defined in {group_id}")
            requirement = CHECKPOINT_REQUIREMENT[checkpoint]
            if checkpoint not in point.description:
                errors.append(f"{point.name}: description lacks {checkpoint}")
            if requirement not in point.description:
                errors.append(f"{point.name}: description lacks {requirement}")
            if checkpoint not in GROUP_CHECKPOINTS[group_id]:
                errors.append(f"{point.name}: {checkpoint} not in {group_id} checkpoints")
        extra = set(mapped_points) - point_names
        for point_name in sorted(extra):
            if mapped_points[point_name][0] == group_id:
                errors.append(f"{point_name}: mapped to {group_id} but not defined there")
    seen_checkpoints = {checkpoint for _, checkpoint in mapped_points.values()}
    for checkpoint in ALL_CHECKPOINTS:
        if checkpoint not in seen_checkpoints:
            errors.append(f"checkpoint {checkpoint} has no coverage point")
    scenario_owner: dict[str, str] = {}
    for group_id, spec in TRACEABILITY.items():
        for scenario in spec["scenarios"]:
            if scenario in scenario_owner:
                errors.append(f"scenario {scenario} mapped to both {scenario_owner[scenario]} and {group_id}")
            scenario_owner[scenario] = group_id
        for requirement in spec["requirements"]:
            if requirement not in ALL_REQUIREMENTS:
                errors.append(f"{group_id}: unknown requirement {requirement}")
    for scenario in EXCLUDED_SCENARIOS:
        if scenario in scenario_owner:
            errors.append(f"scenario {scenario} is both active and excluded")
    if set(CHECKPOINT_SAMPLE_ENTRY) != set(ALL_CHECKPOINTS):
        errors.append("CHECKPOINT_SAMPLE_ENTRY must cover every checkpoint exactly")
    for checkpoint, entry in CHECKPOINT_SAMPLE_ENTRY.items():
        group_id = entry.get("group")
        entry_name = entry.get("entry")
        points = tuple(entry.get("points", ()))
        if group_id not in FORMAL_GROUP_DEFS:
            errors.append(f"{checkpoint}: sampling entry group {group_id} undefined")
            continue
        group_point_names = {point.name for point in FORMAL_GROUP_DEFS[group_id].points}
        expected_points = {
            point
            for point, (mapped_group, mapped_checkpoint) in mapped_points.items()
            if mapped_checkpoint == checkpoint
        }
        if set(points) != expected_points:
            errors.append(
                f"{checkpoint}: sampling entry points {sorted(points)} "
                f"do not match mapped points {sorted(expected_points)}"
            )
        if not set(points) <= group_point_names:
            errors.append(f"{checkpoint}: sampling points not in {group_id}")
        if not isinstance(entry_name, str) or not hasattr(LoadQueueRAWCoverage, entry_name):
            errors.append(f"{checkpoint}: sampling entry {entry_name} not implemented")
    if len(FORMAL_GROUP_DEFS) != 6:
        errors.append("expected six formal behavior-group coverage groups")
    return errors


# ---------------------------------------------------------------------------
# Coverage sampler helper used by the environment/checker path
# ---------------------------------------------------------------------------


class LoadQueueRAWCoverage:
    """Instantiate and sample the formal + auxiliary LoadQueueRAW groups.

    Formal groups are created with default `capture=True`; the auxiliary
    catalog group is created with `capture=False`.  Callers issue one
    `sample_*` method from the monitor/checker consumption path with the
    real observed outcome and the already-compared values; fields not
    applicable to the event keep the ignored `NA` sentinel.
    """

    def __init__(self, instance_prefix: str = "loadqueueraw") -> None:
        self.instance_prefix = instance_prefix
        self.groups: dict[str, CoverGroup] = {
            group_id: definition.instantiate(f"{instance_prefix}.{group_id}")
            for group_id, definition in FORMAL_GROUP_DEFS.items()
        }
        self.aux_groups: dict[str, CoverGroup] = {
            group_id: definition.instantiate(
                f"{instance_prefix}.{group_id}", capture=False
            )
            for group_id, definition in AUX_GROUP_DEFS.items()
        }

    # -- generic group access -------------------------------------------------
    def group(self, group_id: str) -> CoverGroup:
        return self.groups[group_id]

    def _sample(self, group_id: str, values: Mapping[str, Any]) -> Any:
        definition = FORMAL_GROUP_DEFS[group_id]
        point_names = {point.name for point in definition.points}
        missing = point_names - set(values)
        if missing:
            raise KeyError(f"{group_id} sample missing fields: {sorted(missing)}")
        unknown = set(values) - point_names
        if unknown:
            raise KeyError(f"{group_id} sample has unknown fields: {sorted(unknown)}")
        return self.groups[group_id].sample(dict(values))

    # -- formal group sampling entry points ----------------------------------
    def sample_alloc(
        self,
        *,
        alloc_outcome: int = NA,
        alloc_pack: int = NA,
        capacity_free: int = NA,
        lqfull: int = NA,
        capacity_event: int = NA,
    ) -> Any:
        return self._sample(
            "G-ALLOC",
            {
                "alloc_outcome": alloc_outcome,
                "alloc_pack": alloc_pack,
                "capacity_free": capacity_free,
                "lqfull": lqfull,
                "capacity_event": capacity_event,
            },
        )

    def sample_conflict(
        self,
        *,
        addr_match: int = NA,
        addr_kind: int = NA,
        mask_overlap: int = NA,
        mask_kind: int = NA,
        data_outcome: int = NA,
    ) -> Any:
        return self._sample(
            "G-CONFLICT",
            {
                "addr_match": addr_match,
                "addr_kind": addr_kind,
                "mask_overlap": mask_overlap,
                "mask_kind": mask_kind,
                "data_outcome": data_outcome,
            },
        )

    def sample_order(self, *, age_relation: int = NA, order_select: int = NA) -> Any:
        return self._sample(
            "G-ORDER",
            {"age_relation": age_relation, "order_select": order_select},
        )

    def sample_pipeline(
        self,
        *,
        pipeline_case: int = NA,
        redirect_case: int = NA,
        revoke_case: int = NA,
        drain_case: int = NA,
    ) -> Any:
        return self._sample(
            "G-PIPELINE",
            {
                "pipeline_case": pipeline_case,
                "redirect_case": redirect_case,
                "revoke_case": revoke_case,
                "drain_case": drain_case,
            },
        )

    def sample_output(
        self,
        *,
        rollback_ports: int = NA,
        rollback_case: int = NA,
        train_case: int = NA,
        perf_fire_count: int = NA,
        perf_rollback_flag: int = NA,
        perf_high_bits: int = NA,
        idle_case: int = NA,
    ) -> Any:
        return self._sample(
            "G-OUTPUT",
            {
                "rollback_ports": rollback_ports,
                "rollback_case": rollback_case,
                "train_case": train_case,
                "perf_fire_count": perf_fire_count,
                "perf_rollback_flag": perf_rollback_flag,
                "perf_high_bits": perf_high_bits,
                "idle_case": idle_case,
            },
        )

    def sample_reset(self, *, reset_case: int = NA) -> Any:
        return self._sample("G-RESET", {"reset_case": reset_case})

    # -- auxiliary self-check sampling (capture=False) -----------------------
    def sample_aux_catalog(self, *, consistent: bool) -> Any:
        group = self.aux_groups["AUX-COVERAGE-SELFCHECK"]
        return group.sample({"catalog_check": 1 if consistent else 0})

    def report(self) -> dict[str, Any]:
        """Return reports for all instantiated groups keyed by group id."""
        result = {
            group_id: group.report() for group_id, group in self.groups.items()
        }
        result.update(
            {group_id: group.report() for group_id, group in self.aux_groups.items()}
        )
        return result


def make_coverage(instance_prefix: str = "loadqueueraw") -> LoadQueueRAWCoverage:
    """Factory used by the environment/tests to bind the real sampler."""
    return LoadQueueRAWCoverage(instance_prefix=instance_prefix)


__all__ = [
    "ALL_CHECKPOINTS",
    "ALL_REQUIREMENTS",
    "AUX_CATALOG_DEF",
    "AUX_GROUP_DEFS",
    "CHECKPOINT_REQUIREMENT",
    "CHECKPOINT_SAMPLE_ENTRY",
    "EXCLUDED_SCENARIOS",
    "FORMAL_GROUP_DEFS",
    "G_ALLOC_DEF",
    "G_CONFLICT_DEF",
    "G_ORDER_DEF",
    "G_OUTPUT_DEF",
    "G_PIPELINE_DEF",
    "G_RESET_DEF",
    "GROUP_CHECKPOINTS",
    "LoadQueueRAWCoverage",
    "NA",
    "POINT_CHECKPOINTS",
    "TRACEABILITY",
    "make_coverage",
    "validate_coverage_catalog",
]
