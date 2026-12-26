"""Functional coverage model for the CounterFilter Toffee UT project.

This module owns the formal functional covergroups declared in the design and
verification specs:

    counter_filter.query     (checkpoints C-QUERY, C-SAME-CYCLE, C-RESET-EMPTY)
    counter_filter.enq       (checkpoints C-ENQ, C-LEGAL-DOMAIN, C-CAPACITY)
    counter_filter.lifetime  (checkpoints C-LIFETIME, C-CAPACITY, C-RESET-EMPTY)

Each group is built with `CoverGroupDef`/`CoverPointDef` and is sampled only
from an already-compared immutable transaction snapshot in the unique monitor
consume path.  Coverage never reads DUT internal state to form an expected
value: callers pass values derived from the public ports and the independent
input history.  Keep the following mapping explicit for traceability:

    group                  requirements                  checkpoints
    counter_filter.query   CF-QUERY, CF-SAME-CYCLE,      C-QUERY, C-SAME-CYCLE,
                           CF-RESET-EMPTY                C-RESET-EMPTY
    counter_filter.enq     CF-ENQ, CF-LEGAL-DOMAIN,      C-ENQ, C-LEGAL-DOMAIN
                           CF-CAPACITY
    counter_filter.lifetime CF-LIFETIME, CF-CAPACITY,    C-LIFETIME, C-CAPACITY,
                           CF-RESET-EMPTY                C-RESET-EMPTY

Open/deferred checkpoints that do not receive legal functional bins:
C-RESET-PIPELINE (short-reset pipeline residual is basis=open) and the
same-slot dequeue/enqueue collision portion of C-SAME-CYCLE (CF-FP-006 vs
RTL conflict, reachability unconfirmed), plus C-CAPACITY/C-LEGAL-DOMAIN
overflow occupancy (13..15/full) which has no public observable port.  Those
remain documented gaps in the verification spec and must not be turned into
bins to obtain a green result.

Auxiliary self-check groups explicitly use `capture=False` (see
`create_selftest_group`) so local assertions can sample and inspect
`report()` without adding formal-run coverage credit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

DUT_NAME = "CounterFilter"
COVERAGE_PREFIX = "counter_filter"

# ---------------------------------------------------------------------------
# Traceability metadata (also checked by the stage self-check)
# ---------------------------------------------------------------------------

GROUP_TRACEABILITY: dict[str, dict[str, Any]] = {
    "counter_filter.query": {
        "definition": "query",
        "requirements": ("CF-QUERY", "CF-SAME-CYCLE", "CF-RESET-EMPTY"),
        "checkpoints": ("C-QUERY", "C-SAME-CYCLE", "C-RESET-EMPTY"),
        "scenarios": (
            "SC-QUERY-HIT-MISS",
            "SC-QUERY-PARALLEL-IND",
            "SC-QUERY-COMBINATIONAL",
            "SC-SAME-CYCLE-ENQ-QUERY",
            "SC-RESET-EMPTY-CLEAN",
            "SC-RESET-ASYNC-CLEAR",
        ),
        "legal_stimulus": (
            "clean reset; legal io_ld_in_0..2 history with occupancy <= 12; "
            "io_query_i_req_valid in {0,1}; req_bits_idx 0..255; req_bits_way 0..3; "
            "all three query ports may be valid in the same cycle"
        ),
        "sampling_phase": (
            "same combinational cycle before the next rising edge after the monitor "
            "captures all three query requests and responses; next-cycle sample after "
            "the enqueue rising edge for next_cycle_visible"
        ),
        "valid_condition": (
            "DUT non-reset and the independent committed-set comparison succeeded for "
            "the sampled snapshot; req_valid=0 requires resp=0; sampling only occurs "
            "in the single monitor consume path that performed comparison"
        ),
        "observation": (
            "same-cycle io_query_{0,1,2}_req_valid/bits_idx/bits_way and "
            "io_query_{0,1,2}_resp snapshot plus independent committed-entry history"
        ),
        "comparison_location": (
            "environment monitor/checker consume path for C-QUERY/C-SAME-CYCLE/"
            "C-RESET-EMPTY (to be implemented in environment stage; not direct pin "
            "coverage and not sampled before comparison)"
        ),
        "sampling_entry": (
            "CounterFilterCoverage.sample_query / sample_query_cycle on compared "
            "QueryObservation snapshots (transaction sampling; no direct signal bind)"
        ),
    },
    "counter_filter.enq": {
        "definition": "enq",
        "requirements": ("CF-ENQ", "CF-LEGAL-DOMAIN", "CF-CAPACITY"),
        "checkpoints": ("C-ENQ", "C-LEGAL-DOMAIN", "C-CAPACITY"),
        "scenarios": (
            "SC-ENQ-SINGLE-PORT",
            "SC-ENQ-MULTI-PORT",
            "SC-ENQ-PAYLOAD-BOUNDARY",
            "SC-ENQ-INVALID-PORT",
            "SC-LEGAL-DOMAIN-MAX",
            "SC-CAPACITY-WRAP",
        ),
        "legal_stimulus": (
            "clean reset; 0..3 io_ld_in_i_valid ports driven per rising edge; idx in "
            "0..255 and way in 0..3 on valid ports; invalid-port payloads must not be "
            "written; independent occupancy <= 12"
        ),
        "sampling_phase": (
            "rising edge of clock on which io_ld_in_i_valid is sampled (after the "
            "monitor captures the pre-edge valid/idx/way and independent history)"
        ),
        "valid_condition": (
            "DUT non-reset; snapshot comparison/acceptance history succeeded; "
            "occupancy_before in 0..12 and enq pointer transition matches independent "
            "15-slot history; overflow occupancy >12 rejected rather than sampled"
        ),
        "observation": (
            "io_ld_in_{0,1,2}_valid/bits_idx/bits_way on the sampled rising edge "
            "plus independent FIFO occupancy and enqueue pointer before/after the edge"
        ),
        "comparison_location": (
            "environment monitor/checker consume path for C-ENQ/C-LEGAL-DOMAIN/"
            "C-CAPACITY using independent input history (to be implemented in "
            "environment stage)"
        ),
        "sampling_entry": (
            "CounterFilterCoverage.sample_enq on a compared rising-edge enqueue batch "
            "snapshot (transaction sampling; no direct signal bind)"
        ),
    },
    "counter_filter.lifetime": {
        "definition": "lifetime",
        "requirements": ("CF-LIFETIME", "CF-CAPACITY", "CF-RESET-EMPTY"),
        "checkpoints": ("C-LIFETIME", "C-CAPACITY", "C-RESET-EMPTY"),
        "scenarios": (
            "SC-LIFETIME-SINGLE",
            "SC-LIFETIME-BATCH",
            "SC-CAPACITY-WRAP",
            "SC-CAPACITY-DUP",
            "SC-RESET-LONG-CONTROL",
        ),
        "legal_stimulus": (
            "clean reset; unique and duplicate (idx, way) lines enqueued in 1..3-port "
            "batches within the candidate legal occupancy <= 12; queries observe each "
            "tracked line across age 0..3 and expiration"
        ),
        "sampling_phase": (
            "per combinational query observation cycle for a tracked line, with age "
            "counted from its enqueue rising edge (age 0 immediately after E0, age 4+ "
            "after the fourth following rising edge)"
        ),
        "valid_condition": (
            "DUT non-reset; independent multi-set lifecycle model and actual query "
            "response comparison succeeded; reset-cleared samples require occupancy 0 "
            "and a witnessed miss after reset"
        ),
        "observation": (
            "per-line age/result history from the independent lifecycle model "
            "crossed with actual io_query_{0,1,2}_resp comparisons; no internal entry read"
        ),
        "comparison_location": (
            "environment monitor/checker consume path for C-LIFETIME/C-CAPACITY/"
            "C-RESET-EMPTY using independent batch-lifetime history (to be implemented "
            "in environment stage)"
        ),
        "sampling_entry": (
            "CounterFilterCoverage.sample_lifetime on a compared per-line lifecycle "
            "snapshot (transaction sampling; no direct signal bind)"
        ),
    },
}

ALL_CHECKPOINTS = (
    "C-RESET-EMPTY",
    "C-ENQ",
    "C-QUERY",
    "C-LIFETIME",
    "C-CAPACITY",
    "C-SAME-CYCLE",
    "C-RESET-PIPELINE",
    "C-LEGAL-DOMAIN",
)

# Every design-spec checkpoint is accounted for here.  Checkpoints with
# bins=True are represented in the named formal groups; checkpoints with
# bins=False document exactly why no legal coverage bin may be created yet.
CHECKPOINT_TRACEABILITY = {
    "C-RESET-EMPTY": {
        "groups": ("counter_filter.query", "counter_filter.lifetime"),
        "bins": True,
    },
    "C-ENQ": {
        "groups": ("counter_filter.enq",),
        "bins": True,
    },
    "C-QUERY": {
        "groups": ("counter_filter.query",),
        "bins": True,
    },
    "C-LIFETIME": {
        "groups": ("counter_filter.lifetime",),
        "bins": True,
    },
    "C-CAPACITY": {
        "groups": ("counter_filter.enq", "counter_filter.lifetime"),
        "bins": True,
    },
    "C-SAME-CYCLE": {
        "groups": ("counter_filter.query",),
        "bins": True,
    },
    "C-LEGAL-DOMAIN": {
        "groups": ("counter_filter.enq",),
        "bins": True,
    },
    "C-RESET-PIPELINE": {
        "groups": (),
        "bins": False,
        "reason": (
            "CF-RESET-PIPELINE remains basis=open; short-reset residual behavior has no "
            "confirmed independent expected value and is not a legal coverage bin."
        ),
    },
}

# Deferred sub-portions of binned checkpoints that must stay explicit gaps.
OPEN_CHECKPOINTS_NOT_BINNED = {
    "C-SAME-CYCLE:same-slot-collision": (
        "CF-FP-006 and CounterFilter.sv#L500-L574 disagree on same-slot priority and "
        "reachability is unconfirmed at legal occupancy <= 12; only same-cycle "
        "visibility is binned, collision stays deferred."
    ),
    "C-CAPACITY:occupancy-overflow": (
        "Occupancy 13..15 / full silent-drop or same-slot collision is outside the "
        "confirmed legal domain and has no public observable feedback."
    ),
    "C-LEGAL-DOMAIN:overflow": (
        "Overflow acceptance/silent drop has no public ready/error/occupancy port and "
        "producer contract basis=open; only legal occupancy <= 12 is binned."
    ),
}


# Coverage quality policy (documented so the model can be audited without
# lowering goals or hiding reachable legal behavior).
COVERAGE_QUALITY_POLICY = {
    "goals": {
        "counter_filter.query": 100.0,
        "counter_filter.enq": 100.0,
        "counter_filter.lifetime": 100.0,
    },
    "bin_thresholds": (
        "All normal bins keep the default at_least=1; no bin is deleted, ignored "
        "or excluded to obtain a green result."
    ),
    "weights": "All coverpoints and crosses keep the default weight=1.",
    "ignore_policy": {
        "counter_filter.enq.batch_line": (
            "Ignored tuples are only combinations impossible for the recorded active "
            "port count and payload pattern (for example batch_0 with non-idle, or "
            "batch_1 with duplicate/distinct/mixed patterns); all reachable legal "
            "batch-size x line-pattern bins remain normal bins."
        ),
        "counter_filter.lifetime.age_result": (
            "Ignored tuples are erroneous lifetime combinations (age0..age3 with miss "
            "and age4_plus with hit) that indicate a failed comparison; the correct "
            "boundary bins age0..age3 hit and age4_plus miss remain normal bins."
        ),
    },
    "cross_scope": {
        "query": "port x outcome and outcome x way cover the three query result domains and all four ways.",
        "enq": "batch_size x line_pattern and occupancy x full_bandwidth cover duplicate/distinct batches and legal occupancy boundaries.",
        "lifetime": "age x result covers the exact visible/expired boundary; duplicate/masked/reset classes are tracked by scenario and line_kind points.",
    },
    "excluded_from_formal": (
        "SELFTEST_GROUP_DEF is always instantiated with capture=False for local "
        "report() assertions and is not part of formal-run coverage totals."
    ),
}

REQUIRED_TRACEABILITY_FIELDS = (
    "definition",
    "requirements",
    "checkpoints",
    "scenarios",
    "legal_stimulus",
    "sampling_phase",
    "valid_condition",
    "observation",
    "comparison_location",
    "sampling_entry",
)


# ---------------------------------------------------------------------------
# Classification helpers shared by the sampling API and self-checks
# ---------------------------------------------------------------------------

QUERY_OUTCOME_BINS = ("hit", "miss", "invalid_zero")
QUERY_PHASE_BINS = ("reset_empty", "steady", "expired")
SAME_CYCLE_BINS = ("same_cycle_invisible", "next_cycle_visible", "not_enq_query_pair")
IDX_REGION_BINS = ("idx_zero", "idx_low", "idx_high", "idx_max")
OCCUPANCY_BINS = ("occ_empty", "occ_active", "occ_max_legal")
LINE_PATTERN_BINS = ("idle", "single", "duplicate_same_line", "distinct_lines", "mixed_duplicate")
LIFETIME_SCENARIO_BINS = (
    "unique_active_hit",
    "unique_expired_miss",
    "duplicate_active_hit",
    "duplicate_masked_hit",
    "duplicate_final_expire_miss",
    "reset_cleared_miss",
)

MAX_LEGAL_INFLIGHT = 12
PHYSICAL_SLOTS = 15


def _check_int(name: str, value: Any, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if value < low or value > high:
        raise ValueError(f"{name} out of range [{low}, {high}]: {value}")
    return value


def classify_query(req_valid: int, resp: int) -> str:
    """Classify one compared query result into the fixed result-domain bins."""
    _check_int("req_valid", req_valid, 0, 1)
    _check_int("resp", resp, 0, 1)
    if req_valid == 0:
        if resp != 0:
            raise ValueError("req_valid=0 must force resp=0 before coverage sampling")
        return "invalid_zero"
    return "hit" if resp == 1 else "miss"


def classify_idx_region(idx: int) -> str:
    """Partition the 8-bit index space into boundary and interior classes."""
    _check_int("idx", idx, 0, 255)
    if idx == 0x00:
        return "idx_zero"
    if idx == 0xFF:
        return "idx_max"
    if idx <= 0x7F:
        return "idx_low"
    return "idx_high"


def classify_way(way: int) -> int:
    return _check_int("way", way, 0, 3)


def classify_occupancy(occupancy: int) -> str:
    """Classify legal in-flight occupancy; overflow is an open domain gap."""
    _check_int("occupancy", occupancy, 0, MAX_LEGAL_INFLIGHT)
    if occupancy == 0:
        return "occ_empty"
    if occupancy == MAX_LEGAL_INFLIGHT:
        return "occ_max_legal"
    return "occ_active"


def classify_line_pattern(identities: Sequence[tuple[int, int]]) -> str:
    """Classify active enqueue payloads in one rising-edge batch."""
    count = len(identities)
    if count == 0:
        return "idle"
    if count == 1:
        return "single"
    unique = len(set(identities))
    if unique == 1:
        return "duplicate_same_line"
    if unique == count:
        return "distinct_lines"
    return "mixed_duplicate"


def classify_age(age: int) -> str:
    _check_int("age", age, 0, 1_000_000)
    return f"age{age}" if age <= 3 else "age4_plus"


def classify_ptr_transition(before: int, after: int, batch_size: int) -> str:
    """Classify the independent model's enqueue pointer transition."""
    _check_int("enq_ptr_before", before, 0, PHYSICAL_SLOTS - 1)
    _check_int("enq_ptr_after", after, 0, PHYSICAL_SLOTS - 1)
    _check_int("batch_size", batch_size, 0, 3)
    expected_after = (before + batch_size) % PHYSICAL_SLOTS
    if after != expected_after:
        raise ValueError(
            "enqueue pointer transition disagrees with independent slot history: "
            f"before={before}, batch_size={batch_size}, after={after}, expected={expected_after}"
        )
    return "enq_wrap" if before + batch_size >= PHYSICAL_SLOTS else "no_wrap"


def classify_lifetime_scenario(
    *,
    age: int,
    hit: int,
    duplicate_count: int,
    cleared_by_reset: bool = False,
) -> str:
    """Derive a default lifetime scenario from independent history facts."""
    _check_int("hit", hit, 0, 1)
    _check_int("duplicate_count", duplicate_count, 0, 15)
    if cleared_by_reset:
        if hit != 0:
            raise ValueError("a reset-cleared entry cannot be reported as hit")
        return "reset_cleared_miss"
    if hit == 1:
        if duplicate_count > 1:
            return "duplicate_active_hit"
        return "unique_active_hit"
    if duplicate_count > 1:
        return "duplicate_final_expire_miss"
    if age >= 4:
        return "unique_expired_miss"
    raise ValueError(
        f"miss at age {age} with a single active copy is inconsistent with the "
        "independent lifecycle model; check comparison before sampling"
    )


# ---------------------------------------------------------------------------
# Covergroup definitions
# ---------------------------------------------------------------------------

QUERY_GROUP_DEF = CoverGroupDef(
    "query",
    (
        CoverPointDef(
            "port",
            {
                "q0": Bin.values(0),
                "q1": Bin.values(1),
                "q2": Bin.values(2),
            },
            description=(
                "C-QUERY: query port index for independent three-port comparison "
                "(io_query_0..2_resp)"
            ),
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
                "invalid_zero": Bin.values("invalid_zero"),
            },
            description=(
                "C-QUERY/C-RESET-EMPTY: response result domain hit=1, miss=0, "
                "req_valid=0 forced 0"
            ),
        ),
        CoverPointDef(
            "way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="C-QUERY: requested 2-bit way value (all four legal ways)",
        ),
        CoverPointDef(
            "idx_region",
            {
                "idx_zero": Bin.values("idx_zero"),
                "idx_low": Bin.values("idx_low"),
                "idx_high": Bin.values("idx_high"),
                "idx_max": Bin.values("idx_max"),
            },
            description="C-QUERY/C-ENQ: 8-bit index boundary and interior regions",
        ),
        CoverPointDef(
            "phase",
            {
                "reset_empty": Bin.values("reset_empty"),
                "steady": Bin.values("steady"),
                "expired": Bin.values("expired"),
            },
            description=(
                "C-RESET-EMPTY/C-LIFETIME: reset-empty miss, normal steady query, "
                "or post-expiry miss observation context"
            ),
        ),
        CoverPointDef(
            "same_cycle",
            {
                "same_cycle_invisible": Bin.values("same_cycle_invisible"),
                "next_cycle_visible": Bin.values("next_cycle_visible"),
                "not_enq_query_pair": Bin.values("not_enq_query_pair"),
            },
            description=(
                "C-SAME-CYCLE: same-cycle enqueue is invisible to the same-cycle "
                "query; the next-cycle query observes the committed line"
            ),
        ),
        CoverPointDef(
            "parallel_valid_count",
            {
                "count_0": Bin.values(0),
                "count_1": Bin.values(1),
                "count_2": Bin.values(2),
                "count_3": Bin.values(3),
            },
            description=(
                "C-QUERY: number of simultaneously valid query ports in the sampled "
                "combinational cycle (shared committed set, independent ports)"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "port_outcome",
            ("port", "outcome"),
            description="C-QUERY: every query port covers hit/miss/req_valid=0 result domains",
        ),
        CrossDef(
            "outcome_way",
            ("outcome", "way"),
            description="C-QUERY: every result domain exercised across all four ways",
        ),
    ),
    goal=100.0,
    description=(
        "counter_filter.query | requirements CF-QUERY, CF-SAME-CYCLE, CF-RESET-EMPTY | "
        "checkpoints C-QUERY, C-SAME-CYCLE, C-RESET-EMPTY | observed on same-cycle "
        "three-port query snapshots and io_query_0..2_resp"
    ),
)

ENQ_GROUP_DEF = CoverGroupDef(
    "enq",
    (
        CoverPointDef(
            "port_mask",
            {
                "mask_none": Bin.values(0),
                "mask_p0": Bin.values(1),
                "mask_p1": Bin.values(2),
                "mask_p0_p1": Bin.values(3),
                "mask_p2": Bin.values(4),
                "mask_p0_p2": Bin.values(5),
                "mask_p1_p2": Bin.values(6),
                "mask_p0_p1_p2": Bin.values(7),
            },
            description=(
                "C-ENQ: every valid-port subset over io_ld_in_0..2; invalid ports "
                "do not occupy slots or enter the committed set"
            ),
        ),
        CoverPointDef(
            "batch_size",
            {
                "batch_0": Bin.values(0),
                "batch_1": Bin.values(1),
                "batch_2": Bin.values(2),
                "batch_3": Bin.values(3),
            },
            description="C-ENQ: number of valid enqueue ports sampled on the rising edge",
        ),
        CoverPointDef(
            "line_pattern",
            {
                "idle": Bin.values("idle"),
                "single": Bin.values("single"),
                "duplicate_same_line": Bin.values("duplicate_same_line"),
                "distinct_lines": Bin.values("distinct_lines"),
                "mixed_duplicate": Bin.values("mixed_duplicate"),
            },
            description=(
                "C-ENQ/C-CAPACITY: batch payload pattern (single, duplicate same "
                "line, distinct lines, or mixed duplicate) from valid-port identities"
            ),
        ),
        CoverPointDef(
            "occupancy",
            {
                "occ_empty": Bin.values("occ_empty"),
                "occ_active": Bin.values("occ_active"),
                "occ_max_legal": Bin.values("occ_max_legal"),
            },
            description=(
                "C-LEGAL-DOMAIN: independent legal-domain occupancy before the edge "
                "(0, interior 1..11, or candidate legal maximum 12)"
            ),
        ),
        CoverPointDef(
            "full_bandwidth",
            {
                "sparse": Bin.values("sparse"),
                "full_bw": Bin.values("full_bw"),
            },
            description="C-CAPACITY/C-LEGAL-DOMAIN: 3-port full-bandwidth versus sparse batch",
        ),
        CoverPointDef(
            "ptr_wrap",
            {
                "no_wrap": Bin.values("no_wrap"),
                "enq_wrap": Bin.values("enq_wrap"),
            },
            description=(
                "C-CAPACITY: independent enqueue pointer transitions across the 15-slot "
                "wrap boundary"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "batch_line",
            ("batch_size", "line_pattern"),
            ignore=(
                # Only batch sizes compatible with the line pattern are legal bins.
                ("batch_0", "single"),
                ("batch_0", "duplicate_same_line"),
                ("batch_0", "distinct_lines"),
                ("batch_0", "mixed_duplicate"),
                ("batch_1", "idle"),
                ("batch_1", "duplicate_same_line"),
                ("batch_1", "distinct_lines"),
                ("batch_1", "mixed_duplicate"),
                ("batch_2", "idle"),
                ("batch_2", "single"),
                ("batch_2", "mixed_duplicate"),
                ("batch_3", "idle"),
                ("batch_3", "single"),
            ),
            description="C-ENQ/C-CAPACITY: batch size crossed with duplicate/distinct patterns",
        ),
        CrossDef(
            "occupancy_bandwidth",
            ("occupancy", "full_bandwidth"),
            description="C-LEGAL-DOMAIN/C-CAPACITY: occupancy classes at sparse and full bandwidth",
        ),
    ),
    goal=100.0,
    description=(
        "counter_filter.enq | requirements CF-ENQ, CF-LEGAL-DOMAIN, CF-CAPACITY | "
        "checkpoints C-ENQ, C-LEGAL-DOMAIN, C-CAPACITY | observed on io_ld_in_0..2 "
        "valid/payload at sampled rising edge plus independent FIFO occupancy/pointer history"
    ),
)

LIFETIME_GROUP_DEF = CoverGroupDef(
    "lifetime",
    (
        CoverPointDef(
            "age",
            {
                "age0": Bin.values("age0"),
                "age1": Bin.values("age1"),
                "age2": Bin.values("age2"),
                "age3": Bin.values("age3"),
                "age4_plus": Bin.values("age4_plus"),
            },
            description=(
                "C-LIFETIME: visible age 0..3 and expired age 4+ relative to the "
                "enqueue rising edge"
            ),
        ),
        CoverPointDef(
            "result",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="C-LIFETIME/C-RESET-EMPTY: compared query result for the tracked line",
        ),
        CoverPointDef(
            "batch_size",
            {
                "batch_1": Bin.values(1),
                "batch_2": Bin.values(2),
                "batch_3": Bin.values(3),
            },
            description="C-LIFETIME: enqueue batch size that created the tracked entry",
        ),
        CoverPointDef(
            "line_kind",
            {
                "unique": Bin.values("unique"),
                "duplicate": Bin.values("duplicate"),
            },
            description=(
                "C-CAPACITY: unique line or duplicate identity with multiple copies "
                "in independent multiple-set history"
            ),
        ),
        CoverPointDef(
            "scenario",
            {
                "unique_active_hit": Bin.values("unique_active_hit"),
                "unique_expired_miss": Bin.values("unique_expired_miss"),
                "duplicate_active_hit": Bin.values("duplicate_active_hit"),
                "duplicate_masked_hit": Bin.values("duplicate_masked_hit"),
                "duplicate_final_expire_miss": Bin.values("duplicate_final_expire_miss"),
                "reset_cleared_miss": Bin.values("reset_cleared_miss"),
            },
            description=(
                "C-LIFETIME/C-CAPACITY/C-RESET-EMPTY: unique active/expired, duplicate "
                "active/masked/final-expiry, and reset-cleared lifecycle classes"
            ),
        ),
        CoverPointDef(
            "occupancy",
            {
                "occ_empty": Bin.values("occ_empty"),
                "occ_active": Bin.values("occ_active"),
                "occ_max_legal": Bin.values("occ_max_legal"),
            },
            description="C-CAPACITY/C-LEGAL-DOMAIN: occupancy class during lifecycle observation",
        ),
        CoverPointDef(
            "ptr_wrap",
            {
                "no_wrap": Bin.values("no_wrap"),
                "enq_wrap": Bin.values("enq_wrap"),
            },
            description="C-CAPACITY: enqueue pointer wrap state associated with the tracked batch",
        ),
    ),
    crosses=(
        CrossDef(
            "age_result",
            ("age", "result"),
            ignore=(
                ("age0", "miss"),
                ("age1", "miss"),
                ("age2", "miss"),
                ("age3", "miss"),
                ("age4_plus", "hit"),
            ),
            description=(
                "C-LIFETIME: legal lifetime boundary combinations age0..3 hit and "
                "age4_plus miss (error combinations ignored)"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "counter_filter.lifetime | requirements CF-LIFETIME, CF-CAPACITY, "
        "CF-RESET-EMPTY | checkpoints C-LIFETIME, C-CAPACITY, C-RESET-EMPTY | "
        "observed on per-line independent age/result history after io_query comparison"
    ),
)

# Auxiliary self-check group: instantiated with capture=False so local sampling
# and report() assertions stay out of the formal functional coverage totals.
SELFTEST_GROUP_DEF = CoverGroupDef(
    "coverage_check",
    (
        CoverPointDef(
            "outcome_domain",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
                "invalid_zero": Bin.values("invalid_zero"),
            },
            description="Self-check: query result-domain classification mapping",
        ),
        CoverPointDef(
            "occupancy_domain",
            {
                "occ_empty": Bin.values("occ_empty"),
                "occ_active": Bin.values("occ_active"),
                "occ_max_legal": Bin.values("occ_max_legal"),
            },
            description="Self-check: legal occupancy classification mapping",
        ),
    ),
    goal=100.0,
    description=(
        "Auxiliary capture=False self-check group for CounterFilter coverage "
        "classification helpers; excluded from formal functional coverage"
    ),
)


FORMAL_GROUP_DEFS = (QUERY_GROUP_DEF, ENQ_GROUP_DEF, LIFETIME_GROUP_DEF)
FORMAL_INSTANCE_NAMES = (
    "counter_filter.query",
    "counter_filter.enq",
    "counter_filter.lifetime",
)


# ---------------------------------------------------------------------------
# Transaction-level sampling API
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class QueryObservation:
    """Immutable same-cycle snapshot of one public query port."""

    port: int
    req_valid: int
    req_idx: int
    req_way: int
    resp: int


class CounterFilterCoverage:
    """Own the formal functional covergroups and sample compared snapshots.

    One instance is normally owned by the environment/agent for the lifetime
    of a test.  Sampling methods accept only compared observations derived
    from public ports and the independent input history.  They never read
    DUT internals.
    """

    def __init__(self, *, capture: bool = True, run_id: str | None = None) -> None:
        self.capture = bool(capture)
        self.query = QUERY_GROUP_DEF.instantiate(
            "counter_filter.query", capture=self.capture, run_id=run_id
        )
        self.enq = ENQ_GROUP_DEF.instantiate(
            "counter_filter.enq", capture=self.capture, run_id=run_id
        )
        self.lifetime = LIFETIME_GROUP_DEF.instantiate(
            "counter_filter.lifetime", capture=self.capture, run_id=run_id
        )

    @property
    def groups(self) -> dict[str, Any]:
        return {
            "counter_filter.query": self.query,
            "counter_filter.enq": self.enq,
            "counter_filter.lifetime": self.lifetime,
        }

    def sample_query(
        self,
        *,
        port: int,
        req_valid: int,
        req_idx: int,
        req_way: int,
        resp: int,
        phase: str = "steady",
        same_cycle: str = "not_enq_query_pair",
        parallel_valid_count: int = 1,
    ):
        """Sample one compared query-port observation.

        phase is one of reset_empty/steady/expired.  same_cycle classifies a
        same-cycle enqueue/query pair as same_cycle_invisible or
        next_cycle_visible; unrelated queries use not_enq_query_pair.
        parallel_valid_count is the number of valid query ports in this cycle.
        """
        _check_int("port", port, 0, 2)
        _check_int("req_valid", req_valid, 0, 1)
        _check_int("req_idx", req_idx, 0, 255)
        _check_int("req_way", req_way, 0, 3)
        _check_int("resp", resp, 0, 1)
        _check_int("parallel_valid_count", parallel_valid_count, 0, 3)
        if phase not in QUERY_PHASE_BINS:
            raise ValueError(f"unknown query phase: {phase!r}")
        if same_cycle not in SAME_CYCLE_BINS:
            raise ValueError(f"unknown same-cycle class: {same_cycle!r}")
        outcome = classify_query(req_valid, resp)
        return self.query.sample(
            {
                "port": port,
                "outcome": outcome,
                "way": req_way,
                "idx_region": classify_idx_region(req_idx),
                "phase": phase,
                "same_cycle": same_cycle,
                "parallel_valid_count": parallel_valid_count,
            }
        )

    def sample_query_cycle(
        self,
        observations: Sequence[QueryObservation | Mapping[str, Any]],
        *,
        phase: str = "steady",
        same_cycle: Mapping[int, str] | None = None,
    ) -> list[Any]:
        """Sample a full same-cycle snapshot for all three query ports.

        observations must contain exactly one entry per port 0, 1 and 2.
        """
        normalized: dict[int, dict[str, Any]] = {}
        for item in observations:
            if isinstance(item, QueryObservation):
                row = {
                    "port": item.port,
                    "req_valid": item.req_valid,
                    "req_idx": item.req_idx,
                    "req_way": item.req_way,
                    "resp": item.resp,
                }
            else:
                row = {key: item[key] for key in (
                    "port", "req_valid", "req_idx", "req_way", "resp"
                )}
            port = row["port"]
            if port in normalized:
                raise ValueError(f"duplicate query port observation: {port}")
            normalized[port] = row
        if set(normalized) != {0, 1, 2}:
            raise ValueError(
                f"query cycle snapshot must cover ports 0,1,2; got {sorted(normalized)}"
            )
        parallel_valid_count = sum(1 for row in normalized.values() if row["req_valid"] == 1)
        results = []
        for port in (0, 1, 2):
            row = normalized[port]
            results.append(
                self.sample_query(
                    port=port,
                    req_valid=row["req_valid"],
                    req_idx=row["req_idx"],
                    req_way=row["req_way"],
                    resp=row["resp"],
                    phase=phase,
                    same_cycle=(same_cycle or {}).get(port, "not_enq_query_pair"),
                    parallel_valid_count=parallel_valid_count,
                )
            )
        return results

    def sample_enq(
        self,
        *,
        valid_ports: Iterable[int],
        payloads: Mapping[int, tuple[int, int]],
        occupancy_before: int,
        enq_ptr_before: int,
        enq_ptr_after: int,
    ):
        """Sample one compared enqueue rising-edge batch.

        valid_ports lists the ports whose io_ld_in_i_valid=1 on the edge;
        payloads maps every valid port to its (idx, way).  occupancy_before,
        enq_ptr_before and enq_ptr_after come from the independent input
        history (not from DUT internals).  occupancy_before above the
        candidate legal maximum 12 is an open overflow domain and is rejected
        here rather than counted as legal coverage.
        """
        ports = sorted(set(_check_int("valid_port", p, 0, 2) for p in valid_ports))
        missing = [p for p in ports if p not in payloads]
        if missing:
            raise ValueError(f"missing payload for valid ports: {missing}")
        identities: list[tuple[int, int]] = []
        mask = 0
        for port in ports:
            idx, way = payloads[port]
            _check_int(f"payloads[{port}][0] idx", idx, 0, 255)
            _check_int(f"payloads[{port}][1] way", way, 0, 3)
            identities.append((idx, way))
            mask |= 1 << port
        batch_size = len(ports)
        pattern = classify_line_pattern(identities)
        occupancy_class = classify_occupancy(occupancy_before)
        ptr_wrap = classify_ptr_transition(enq_ptr_before, enq_ptr_after, batch_size)
        full_bandwidth = "full_bw" if batch_size == 3 else "sparse"
        return self.enq.sample(
            {
                "port_mask": mask,
                "batch_size": batch_size,
                "line_pattern": pattern,
                "occupancy": occupancy_class,
                "full_bandwidth": full_bandwidth,
                "ptr_wrap": ptr_wrap,
            }
        )

    def sample_lifetime(
        self,
        *,
        age: int,
        hit: int,
        batch_size: int,
        duplicate_count: int,
        occupancy: int,
        scenario: str | None = None,
        cleared_by_reset: bool = False,
        enq_ptr_before: int | None = None,
        enq_ptr_after: int | None = None,
    ):
        """Sample one compared per-line lifecycle observation.

        age is measured from the enqueue rising edge (0..3 visible, >=4
        expired).  duplicate_count is the number of active copies of the
        same (idx, way) identity in the independent multi-set history.
        scenario defaults to classify_lifetime_scenario; callers may pass
        duplicate_masked_hit explicitly when a later copy keeps the line hit
        after an earlier copy expired.
        """
        age_class = classify_age(age)
        _check_int("hit", hit, 0, 1)
        _check_int("batch_size", batch_size, 1, 3)
        _check_int("duplicate_count", duplicate_count, 0, 15)
        if scenario is None:
            scenario = classify_lifetime_scenario(
                age=age,
                hit=hit,
                duplicate_count=duplicate_count,
                cleared_by_reset=cleared_by_reset,
            )
        if scenario not in LIFETIME_SCENARIO_BINS:
            raise ValueError(f"unknown lifetime scenario: {scenario!r}")
        if cleared_by_reset:
            occupancy_class = classify_occupancy(occupancy)
            ptr_wrap = "no_wrap"
        else:
            occupancy_class = classify_occupancy(occupancy)
            if enq_ptr_before is None or enq_ptr_after is None:
                ptr_wrap = "no_wrap"
            else:
                ptr_wrap = classify_ptr_transition(
                    enq_ptr_before, enq_ptr_after, batch_size
                )
        line_kind = (
            "duplicate"
            if duplicate_count > 1 or scenario in (
                "duplicate_active_hit",
                "duplicate_masked_hit",
                "duplicate_final_expire_miss",
            )
            else "unique"
        )
        result = "hit" if hit == 1 else "miss"
        return self.lifetime.sample(
            {
                "age": age_class,
                "result": result,
                "batch_size": batch_size,
                "line_kind": line_kind,
                "scenario": scenario,
                "occupancy": occupancy_class,
                "ptr_wrap": ptr_wrap,
            }
        )


def audit_traceability(checkpoint_ids: Iterable[str] | None = None) -> list[str]:
    """Check coverage model <-> design-spec checkpoint linkage consistency.

    This is a structural self-check only; it does not prove DUT behavior or
    that any bin was hit in a real run.
    """
    expected = tuple(ALL_CHECKPOINTS if checkpoint_ids is None else checkpoint_ids)
    issues: list[str] = []
    expected_set = set(expected)
    if len(expected_set) != len(expected):
        issues.append("duplicate checkpoint ids supplied")
    missing = sorted(expected_set - set(CHECKPOINT_TRACEABILITY))
    extra = sorted(set(CHECKPOINT_TRACEABILITY) - expected_set)
    if missing:
        issues.append(f"checkpoints missing from CHECKPOINT_TRACEABILITY: {missing}")
    if extra:
        issues.append(f"unknown checkpoints in CHECKPOINT_TRACEABILITY: {extra}")
    defs = {
        "counter_filter.query": QUERY_GROUP_DEF,
        "counter_filter.enq": ENQ_GROUP_DEF,
        "counter_filter.lifetime": LIFETIME_GROUP_DEF,
    }
    if tuple(GROUP_TRACEABILITY) != FORMAL_INSTANCE_NAMES:
        issues.append("GROUP_TRACEABILITY keys differ from FORMAL_INSTANCE_NAMES")
    for name, gdef in defs.items():
        meta = GROUP_TRACEABILITY.get(name)
        if meta is None:
            issues.append(f"group traceability missing for {name}")
            continue
        for field in REQUIRED_TRACEABILITY_FIELDS:
            if not str(meta.get(field, "")).strip():
                issues.append(f"{name} traceability lacks nonempty {field}")
        expected_goal = COVERAGE_QUALITY_POLICY["goals"].get(name)
        if expected_goal != 100.0:
            issues.append(f"quality policy goal for {name} is {expected_goal!r}, expected 100.0")
        if gdef.name != meta.get("definition"):
            issues.append(
                f"{name} definition name mismatch: {gdef.name!r} vs {meta.get('definition')!r}"
            )
        if gdef.goal != 100.0:
            issues.append(f"{name} goal is {gdef.goal}, expected 100.0")
        if not gdef.points:
            issues.append(f"{name} has no points")
        for cp in meta.get("checkpoints", ()):
            if cp not in gdef.description:
                issues.append(f"{name} description omits checkpoint {cp}")
    for cp in expected:
        meta = CHECKPOINT_TRACEABILITY.get(cp)
        if meta is None:
            continue
        groups = meta.get("groups", ())
        if meta.get("bins"):
            if not groups:
                issues.append(f"binned checkpoint {cp} names no group")
            for group_name in groups:
                if group_name not in defs:
                    issues.append(f"checkpoint {cp} references unknown group {group_name}")
                    continue
                group_meta = GROUP_TRACEABILITY.get(group_name, {})
                if cp not in group_meta.get("checkpoints", ()):
                    issues.append(
                        f"checkpoint {cp} missing from GROUP_TRACEABILITY[{group_name}]"
                    )
                if cp not in defs[group_name].description:
                    issues.append(
                        f"checkpoint {cp} missing from {group_name} definition description"
                    )
        else:
            if not str(meta.get("reason", "")).strip():
                issues.append(f"unbinned checkpoint {cp} lacks a reason")
    for key, reason in OPEN_CHECKPOINTS_NOT_BINNED.items():
        if not str(reason).strip():
            issues.append(f"deferred note {key} lacks a reason")
    return issues


def create_coverage(*, capture: bool = True, run_id: str | None = None) -> CounterFilterCoverage:
    """Create the formal functional coverage model for CounterFilter."""
    return CounterFilterCoverage(capture=capture, run_id=run_id)


def create_selftest_group(instance: str = "counter_filter.coverage_check"):
    """Create the auxiliary capture=False group for local self-check assertions."""
    return SELFTEST_GROUP_DEF.instantiate(instance, capture=False)
