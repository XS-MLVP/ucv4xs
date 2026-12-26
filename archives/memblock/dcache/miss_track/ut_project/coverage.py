"""Functional coverage model for the MissTrack DUT.

Traceability (design: `docs/spec/design/MissTrack.md`; verification:
`docs/spec/verification/MissTrack.md`):

- G-INTERFACE -> `interface` group: C-001, C-002; MT-SC-001, MT-SC-002
- G-QUERY     -> `query` group: C-003, C-004, C-005; MT-SC-003, MT-SC-004, MT-SC-005
- G-EVENTS    -> `events` group: C-006, C-007, C-008; MT-SC-006, MT-SC-007, MT-SC-008
- G-TABLE     -> `table` group: C-009, C-010, C-011, C-012, C-016;
  MT-SC-009, MT-SC-010, MT-SC-011, MT-SC-012, MT-SC-016
- G-LIFECYCLE -> `lifecycle` group: C-013, C-014, C-015;
  MT-SC-013, MT-SC-014, MT-SC-015

Observation boundary and sampling rules
---------------------------------------

The only exported DUT output is `io_spec_0..2`. All formal groups use the
transaction/checker sampling path: the monitor captures the immutable input and
output snapshot at the contract sampling phase, the independent model derives
the expected result, the checker compares the whole snapshot, and only then the
same consumption path calls the matching `sample_*` function with
`checked=True`. A group therefore classifies an actually compared observation;
a bin hit or a test scenario tag alone is never a correctness claim.

Goal and bin semantics: the task convention uses the Toffee default goal of
100% for every cover point and cross point; weights stay at the default 1 and
no point or bin is marked ignore to hide a gap. Key crosses are modelled as
explicit cross points (query_cross, event_cross, arbiter_cross,
lifecycle_cross) so the required combinations are tracked separately from the
single-dimension points.

No group reads internal DUT state (`entries`, `nextVictim`, `lastGrant`,
`filterHit`) as expected data. Those fields are only indirectly visible through
later `io_spec` responses, so the transaction attributes below are derived from
the checked input history and the compared `io_spec` result.

Every `CoverPointDef.description` is exactly the checkpoint ID from the design
specification so the batch checkpoint-to-coverage audit can reconcile all 16
checkpoints; requirement, scenario and observation notes live in the adjacent
comments and in the traceability dictionaries below.

The auxiliary `selftest` group is instantiated with `capture=False` so local
sampling and `report()` assertions remain available during environment/model
self-checks without contributing to the formal functional coverage JSON.
"""

from __future__ import annotations

import inspect

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


# ---------------------------------------------------------------------------
# Formal groups (one per behavior family in design/MissTrack.md section 7.7)
# ---------------------------------------------------------------------------

# G-INTERFACE / MT-SC-001 / MT-REQ-001.
# Observation: compared port-level snapshot: one-hot way decoding, load lane,
# address segment that distinguishes the sample, and the exported io_spec bit.
INTERFACE_COVERAGE = CoverGroupDef(
    "interface",
    (
        # C-001: way OHToUInt encoding and one-hot legality, MT-SC-001.
        # "no_way" classifies compared cycles with no one-hot event/matched
        # entry (query-only or reset observations); it is not a way encoding.
        CoverPointDef(
            "way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
                "no_way": Bin.values(4),
            },
            description="C-001",
        ),
        # C-001: three load lanes compared, MT-SC-001.
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "no_lane": Bin.values(3),
            },
            description="C-001",
        ),
        # C-001: vaddr[5:0], vaddr[11:6], vaddr[47:12] XOR fold and vaddr[49:6].
        CoverPointDef(
            "addr_segment",
            {
                "offset_5_0": Bin.values(0),
                "idx_11_6": Bin.values(1),
                "fold_47_12": Bin.values(2),
                "vline_49_6": Bin.values(3),
            },
            description="C-001",
        ),
        # C-002: only exported io_spec_0..2 observed, MT-SC-002, MT-REQ-002.
        CoverPointDef(
            "io_spec",
            {
                "spec0": Bin.values(0),
                "spec1": Bin.values(1),
            },
            description="C-002",
        ),
    ),
)


# G-QUERY / MT-SC-003, MT-SC-004, MT-SC-005 / MT-REQ-003, MT-REQ-004, MT-REQ-005.
# Observation: checked s0 query snapshot and the t+1 io_spec response for the
# queried lane, including t+1 io_clear gating and s0_valid bubble history.
QUERY_COVERAGE = CoverGroupDef(
    "query",
    (
        # C-003: full src_vline match count none/unique/multi, MT-SC-003/004.
        # "no_query" classifies the compared output of a s0_valid=0 bubble edge
        # (no accepted query); it does not credit a query match count.
        CoverPointDef(
            "match_count",
            {
                "none": Bin.values(0),
                "unique": Bin.values(1),
                "multi": Bin.values(2),
                "no_query": Bin.values(3),
            },
            description="C-003",
        ),
        # C-003: compared t+1 io_spec for the queried lane (0/1), MT-SC-003.
        CoverPointDef(
            "response",
            {
                "suppress": Bin.values(0),
                "speculate": Bin.values(1),
            },
            description="C-003",
        ),
        # C-003: t+1 io_clear value combined with the compared response.
        CoverPointDef(
            "clear_next",
            {
                "clear0": Bin.values(0),
                "clear1": Bin.values(1),
            },
            description="C-003",
        ),
        # C-004: multi-match (>=2) observation, MT-SC-004, MT-REQ-004.
        # The open RTL-vs-old-document conflict is recorded in the spec/review;
        # this point only distinguishes a compared multi-match observation from
        # all normal queries (a competing-spec value would be an unreachable
        # bin on this RTL and must not require a fabricated hit).
        CoverPointDef(
            "multi_match",
            {
                "normal": Bin.values(0),
                "observed": Bin.values(1),
            },
            description="C-004",
        ),
        # C-005: s0_valid sampled high or the no-retained bubble cycle, MT-SC-005.
        CoverPointDef(
            "bubble",
            {
                "valid": Bin.values(0),
                "bubble": Bin.values(1),
            },
            description="C-005",
        ),
        # C-005: query after a bubble compared against the independent model.
        CoverPointDef(
            "recovery",
            {
                "none": Bin.values(0),
                "after_bubble": Bin.values(1),
            },
            description="C-005",
        ),
        # C-003: per-lane comparison.
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
            },
            description="C-003",
        ),
        # C-003/C-004: key query cross (match_count x response x clear_next).
        # 0=unique_suppress_clear0, 1=none_speculate_clear0,
        # 2=hit_clear_gate, 3=miss_clear_gate, 4=multi_observed,
        # 5=bubble_no_query.
        CoverPointDef(
            "query_cross",
            {
                "unique_suppress_clear0": Bin.values(0),
                "none_speculate_clear0": Bin.values(1),
                "hit_clear_gate": Bin.values(2),
                "miss_clear_gate": Bin.values(3),
                "multi_observed": Bin.values(4),
                "bubble_no_query": Bin.values(5),
            },
            description="C-003",
        ),
    ),
)


# G-EVENTS / MT-SC-006, MT-SC-007, MT-SC-008 / MT-REQ-006, MT-REQ-007, MT-REQ-008.
# Observation: each compared candidate event (install or s2 training) at the
# sampling edge, its legality/filter outcome, same-slot merge and priority.
EVENTS_COVERAGE = CoverGroupDef(
    "events",
    (
        # C-006: install legality and filter outcome, MT-SC-006, MT-REQ-006.
        # "illegal_way" classifies multi-bit/all-zero installs; "not_install"
        # classifies s2-only event cycles.
        CoverPointDef(
            "install_filter",
            {
                "accepted": Bin.values(0),
                "invalidate_overlap": Bin.values(1),
                "clear": Bin.values(2),
                "illegal_way": Bin.values(3),
                "not_install": Bin.values(4),
            },
            description="C-006",
        ),
        # C-006: install way one-hot versus multi-bit/all-zero ignore.
        CoverPointDef(
            "install_way_class",
            {
                "one_hot": Bin.values(0),
                "multi_bit": Bin.values(1),
                "all_zero": Bin.values(2),
                "not_install": Bin.values(3),
            },
            description="C-006",
        ),
        # C-007: s2 training filter outcome per lane, MT-SC-007, MT-REQ-007.
        # "clear" is same-cycle clear blocking the event; "not_train" is an
        # install-only event cycle.
        CoverPointDef(
            "train_filter",
            {
                "accepted": Bin.values(0),
                "prev_clear": Bin.values(1),
                "invalidate_overlap": Bin.values(2),
                "prev_invalidate": Bin.values(3),
                "illegal_way": Bin.values(4),
                "not_train": Bin.values(5),
                "clear": Bin.values(6),
            },
            description="C-007",
        ),
        # C-007: candidate channel 0=install, 1..3=lane0..2 s2 training.
        CoverPointDef(
            "source",
            {
                "install": Bin.values(0),
                "lane0_s2": Bin.values(1),
                "lane1_s2": Bin.values(2),
                "lane2_s2": Bin.values(3),
            },
            description="C-007",
        ),
        # C-008: same-slot canonical winner priority, MT-SC-008, MT-REQ-008.
        # lane2 is the last channel in the fixed install>lane0>lane1>lane2
        # order and cannot mask a later same-slot event, so no lane2 priority
        # winner bin exists; single_event/no_event classify non-conflict cycles.
        CoverPointDef(
            "priority_winner",
            {
                "install": Bin.values(0),
                "lane0": Bin.values(1),
                "lane1": Bin.values(2),
                "distinct_slots": Bin.values(3),
                "single_event": Bin.values(4),
                "no_event": Bin.values(5),
            },
            description="C-008",
        ),
        # C-008: canonical update performed versus masked same-slot no-side-effect.
        CoverPointDef(
            "merge_effect",
            {
                "canonical_effect": Bin.values(0),
                "masked_loser": Bin.values(1),
                "filtered_no_event": Bin.values(2),
            },
            description="C-008",
        ),
        # C-006/C-007: key event cross (source x filter condition).
        # 0=install_accept, 1=install_invalidate_filter,
        # 2=install_clear_filter, 3=train_accept, 4=train_prev_clear,
        # 5=train_invalidate_filter, 6=train_prev_invalidate,
        # 7=train_illegal_way, 8=install_illegal_way, 9=train_clear_filter.
        CoverPointDef(
            "event_cross",
            {
                "install_accept": Bin.values(0),
                "install_invalidate_filter": Bin.values(1),
                "install_clear_filter": Bin.values(2),
                "train_accept": Bin.values(3),
                "train_prev_clear": Bin.values(4),
                "train_invalidate_filter": Bin.values(5),
                "train_prev_invalidate": Bin.values(6),
                "train_illegal_way": Bin.values(7),
                "install_illegal_way": Bin.values(8),
                "train_clear_filter": Bin.values(9),
            },
            description="C-007",
        ),
    ),
)


# G-TABLE / MT-SC-009..012, MT-SC-016 / MT-REQ-009..012, MT-REQ-016.
# Observation: checked table-maintenance result inferred through subsequent
# s0 queries, victim selection rule, and RRArbiter4 rotation state/winner.
TABLE_COVERAGE = CoverGroupDef(
    "table",
    (
        # C-009: existing-slot refresh and refresh+invalidate, MT-SC-009.
        CoverPointDef(
            "refresh_action",
            {
                "refresh": Bin.values(0),
                "refresh_with_invalidate": Bin.values(1),
                "none": Bin.values(2),
            },
            description="C-009",
        ),
        # C-010: single-port insert and dropped loser, MT-SC-010, MT-REQ-010.
        CoverPointDef(
            "insert_action",
            {
                "insert": Bin.values(0),
                "drop_loser": Bin.values(1),
                "none": Bin.values(2),
            },
            description="C-010",
        ),
        # C-011: known lastGrant versus open post-reset initial grant.
        CoverPointDef(
            "arbiter_initial",
            {
                "known_last_grant": Bin.values(0),
                "reset_open": Bin.values(1),
                "none": Bin.values(2),
            },
            description="C-011",
        ),
        # C-012: lowest invalid slot, nextVictim rotation, 15->0 wrap,
        # clear/reset zero and refresh no-move, MT-SC-012, MT-REQ-012.
        CoverPointDef(
            "victim_rule",
            {
                "lowest_invalid": Bin.values(0),
                "next_victim": Bin.values(1),
                "wrap_15_to_0": Bin.values(2),
                "clear_reset_zero": Bin.values(3),
                "refresh_no_move": Bin.values(4),
                "none": Bin.values(5),
            },
            description="C-012",
        ),
        # C-016: four known lastGrant starting positions, MT-SC-016.
        CoverPointDef(
            "last_grant",
            {
                "lg0": Bin.values(0),
                "lg1": Bin.values(1),
                "lg2": Bin.values(2),
                "lg3": Bin.values(3),
                "unknown": Bin.values(4),
            },
            description="C-016",
        ),
        # C-016: single, partial, all-four and no-request arbitration sets.
        CoverPointDef(
            "grant_set",
            {
                "single": Bin.values(0),
                "partial": Bin.values(1),
                "all4": Bin.values(2),
                "none": Bin.values(3),
            },
            description="C-016",
        ),
        # C-016: compared winning channel of the single-port insert arbiter.
        CoverPointDef(
            "grant_winner",
            {
                "install": Bin.values(0),
                "lane0": Bin.values(1),
                "lane1": Bin.values(2),
                "lane2": Bin.values(3),
                "none": Bin.values(4),
                "unknown": Bin.values(5),
            },
            description="C-016",
        ),
        # C-016: key arbiter cross (known lastGrant x request set).
        # 0..3=all4 with lg0..3, 4=partial_set, 5=single_set, 6=none_hold,
        # 7=open_initial_all4 (post-reset unknown lastGrant).
        CoverPointDef(
            "arbiter_cross",
            {
                "lg0_all4": Bin.values(0),
                "lg1_all4": Bin.values(1),
                "lg2_all4": Bin.values(2),
                "lg3_all4": Bin.values(3),
                "partial_set": Bin.values(4),
                "single_set": Bin.values(5),
                "none_hold": Bin.values(6),
                "open_initial_all4": Bin.values(7),
            },
            description="C-016",
        ),
    ),
)


# G-LIFECYCLE / MT-SC-013..015 / MT-REQ-013..015.
# Observation: checked invalidate/clear/async-reset outcome and the compared
# io_spec response (including current-cycle clear gating).
LIFECYCLE_COVERAGE = CoverGroupDef(
    "lifecycle",
    (
        # C-013: single-bit and multi-bit way mask hits, wrong idx, no-match.
        CoverPointDef(
            "invalidate_way",
            {
                "single_bit": Bin.values(0),
                "multi_bit": Bin.values(1),
                "wrong_idx": Bin.values(2),
                "no_match": Bin.values(3),
                "none": Bin.values(4),
            },
            description="C-013",
        ),
        # C-013: overlapping s2 training suppressed same cycle or next cycle.
        CoverPointDef(
            "suppress_window",
            {
                "none": Bin.values(0),
                "same_cycle": Bin.values(1),
                "next_cycle": Bin.values(2),
                "not_applicable": Bin.values(3),
            },
            description="C-013",
        ),
        # C-014: single/consecutive clear and clear with s0/s2/install.
        CoverPointDef(
            "clear_case",
            {
                "single": Bin.values(0),
                "consecutive": Bin.values(1),
                "with_s0": Bin.values(2),
                "with_s2_install": Bin.values(3),
                "none": Bin.values(4),
            },
            description="C-014",
        ),
        # C-015: asynchronous reset assertion, post-release query/install and
        # lastGrant retention observation.
        CoverPointDef(
            "reset_case",
            {
                "async_assert": Bin.values(0),
                "released_query": Bin.values(1),
                "released_install": Bin.values(2),
                "lastgrant_retained": Bin.values(3),
                "none": Bin.values(4),
            },
            description="C-015",
        ),
        # C-014/C-015: compared invalidate/clear/reset outcome on io_spec.
        CoverPointDef(
            "lifecycle_outcome",
            {
                "table_cleared": Bin.values(0),
                "entry_invalidated": Bin.values(1),
                "kept": Bin.values(2),
                "spec_suppressed": Bin.values(3),
                "spec_speculated": Bin.values(4),
                "none": Bin.values(5),
            },
            description="C-015",
        ),
        # C-013: key invalidate cross (way mask case x suppression window).
        # 0=single_bit_hit, 1=multi_bit_hit, 2=wrong_idx_kept,
        # 3=no_match_kept, 4=same_cycle_suppress, 5=next_cycle_suppress,
        # 6=not_applicable.
        CoverPointDef(
            "lifecycle_cross",
            {
                "single_bit_hit": Bin.values(0),
                "multi_bit_hit": Bin.values(1),
                "wrong_idx_kept": Bin.values(2),
                "no_match_kept": Bin.values(3),
                "same_cycle_suppress": Bin.values(4),
                "next_cycle_suppress": Bin.values(5),
                "not_applicable": Bin.values(6),
            },
            description="C-013",
        ),
    ),
)


# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False, not formal functional credit)
# ---------------------------------------------------------------------------

SELFTEST_COVERAGE = CoverGroupDef(
    "selftest",
    (
        CoverPointDef(
            "probe_kind",
            {
                "driver_accept": Bin.values(0),
                "monitor_capture": Bin.values(1),
                "checker_compare": Bin.values(2),
                "report_assert": Bin.values(3),
            },
            description="SELFTEST",
        ),
    ),
)


FORMAL_GROUP_DEFS = {
    "interface": INTERFACE_COVERAGE,
    "query": QUERY_COVERAGE,
    "events": EVENTS_COVERAGE,
    "table": TABLE_COVERAGE,
    "lifecycle": LIFECYCLE_COVERAGE,
}

# Traceability indexes used by coverage consistency self-checks and by the
# stage checkpoint batch audit.
CHECKPOINT_GROUPS = {
    "C-001": "interface",
    "C-002": "interface",
    "C-003": "query",
    "C-004": "query",
    "C-005": "query",
    "C-006": "events",
    "C-007": "events",
    "C-008": "events",
    "C-009": "table",
    "C-010": "table",
    "C-011": "table",
    "C-012": "table",
    "C-013": "lifecycle",
    "C-014": "lifecycle",
    "C-015": "lifecycle",
    "C-016": "table",
}

# Planned sampling entry for each checkpoint: maps the checkpoint ID to the
# sample function and the CoverPointDef field names it feeds. This is the
# "planned sampling entry" association checked before the environment stage
# binds the groups to Execution and the real transaction path.
CHECKPOINT_SAMPLING = {
    "C-001": ("sample_interface", ("way", "lane", "addr_segment")),
    "C-002": ("sample_interface", ("io_spec",)),
    "C-003": ("sample_query", ("match_count", "response", "clear_next", "lane", "query_cross")),
    "C-004": ("sample_query", ("multi_match",)),
    "C-005": ("sample_query", ("bubble", "recovery")),
    "C-006": ("sample_events", ("install_filter", "install_way_class")),
    "C-007": ("sample_events", ("train_filter", "source", "event_cross")),
    "C-008": ("sample_events", ("priority_winner", "merge_effect")),
    "C-009": ("sample_table", ("refresh_action",)),
    "C-010": ("sample_table", ("insert_action",)),
    "C-011": ("sample_table", ("arbiter_initial",)),
    "C-012": ("sample_table", ("victim_rule",)),
    "C-013": ("sample_lifecycle", ("invalidate_way", "suppress_window", "lifecycle_cross")),
    "C-014": ("sample_lifecycle", ("clear_case",)),
    "C-015": ("sample_lifecycle", ("reset_case", "lifecycle_outcome")),
    "C-016": ("sample_table", ("last_grant", "grant_set", "grant_winner", "arbiter_cross")),
}

REQUIREMENT_GROUPS = {
    "MT-REQ-001": "interface",
    "MT-REQ-002": "interface",
    "MT-REQ-003": "query",
    "MT-REQ-004": "query",
    "MT-REQ-005": "query",
    "MT-REQ-006": "events",
    "MT-REQ-007": "events",
    "MT-REQ-008": "events",
    "MT-REQ-009": "table",
    "MT-REQ-010": "table",
    "MT-REQ-011": "table",
    "MT-REQ-012": "table",
    "MT-REQ-013": "lifecycle",
    "MT-REQ-014": "lifecycle",
    "MT-REQ-015": "lifecycle",
    "MT-REQ-016": "table",
}

SCENARIO_GROUPS = {
    "MT-SC-001": "interface",
    "MT-SC-002": "interface",
    "MT-SC-003": "query",
    "MT-SC-004": "query",
    "MT-SC-005": "query",
    "MT-SC-006": "events",
    "MT-SC-007": "events",
    "MT-SC-008": "events",
    "MT-SC-009": "table",
    "MT-SC-010": "table",
    "MT-SC-011": "table",
    "MT-SC-012": "table",
    "MT-SC-013": "lifecycle",
    "MT-SC-014": "lifecycle",
    "MT-SC-015": "lifecycle",
    "MT-SC-016": "table",
}


# ---------------------------------------------------------------------------
# Instantiation and sampling helpers
# ---------------------------------------------------------------------------


def _instantiate(group_def, name, *, capture=True):
    """Instantiate a coverage group with optional formal capture control."""
    if capture:
        return group_def.instantiate(name)
    try:
        return group_def.instantiate(name, capture=False)
    except TypeError:
        # Older/alternate Toffee exports may expose capture as an attribute.
        group = group_def.instantiate(name)
        if hasattr(group, "capture"):
            group.capture = False
        return group


def _sample(group, fields):
    """Call the group sample() entry with the supported argument shape."""
    sample = getattr(group, "sample", None)
    if sample is None:
        raise AttributeError(f"coverage group {group!r} has no sample() method")
    # Toffee CoverGroup.sample(sample: Any, *, metadata=None, details=True)
    # accepts one mapping/object carrying the per-coverpoint values.
    return sample(fields)


def _query_cross(match_count, response, clear_next):
    """Map the checked query result to the query_cross bin code."""
    if match_count == 3:
        return 5
    if match_count is not None and match_count >= 2:
        return 4
    if clear_next == 1:
        return 2 if match_count == 1 else 3
    if match_count == 1 and response == 0:
        return 0
    if match_count == 0 and response == 1:
        return 1
    return 0


def _event_cross(source, install_filter, train_filter):
    """Map the checked event result to the event_cross bin code."""
    if source == 0:
        if install_filter == 1:
            return 1
        if install_filter == 2:
            return 2
        if install_filter == 3:
            return 8
        return 0
    if train_filter == 1:
        return 4
    if train_filter == 2:
        return 5
    if train_filter == 3:
        return 6
    if train_filter == 4:
        return 7
    if train_filter == 6:
        return 9
    return 3


def _arbiter_cross(last_grant, grant_set):
    """Map known lastGrant and request set to the arbiter_cross bin code."""
    if grant_set == 2:
        if last_grant is None or int(last_grant) >= 4:
            return 7
        return int(last_grant) % 4
    if grant_set == 1:
        return 4
    if grant_set == 0:
        return 5
    return 6


def _lifecycle_cross(invalidate_way, suppress_window):
    """Map invalidate mask case and suppression window to lifecycle_cross."""
    if suppress_window == 1:
        return 4
    if suppress_window == 2:
        return 5
    if invalidate_way == 0:
        return 0
    if invalidate_way == 1:
        return 1
    if invalidate_way == 2:
        return 2
    if invalidate_way == 3:
        return 3
    return 6


class MissTrackCoverage:
    """Instantiated formal groups owned by one environment Execution.

    The environment registers ``model.groups()`` in
    ``Execution(backend, coverage=model.groups())``. Checker/monitor code calls
    the ``sample_*`` methods only after comparing the same snapshot against
    the independent model (``checked=True``).
    """

    def __init__(self):
        self.interface = _instantiate(INTERFACE_COVERAGE, "misstrack.interface")
        self.query = _instantiate(QUERY_COVERAGE, "misstrack.query")
        self.events = _instantiate(EVENTS_COVERAGE, "misstrack.events")
        self.table = _instantiate(TABLE_COVERAGE, "misstrack.table")
        self.lifecycle = _instantiate(LIFECYCLE_COVERAGE, "misstrack.lifecycle")

    def groups(self):
        return [self.interface, self.query, self.events, self.table, self.lifecycle]

    def sample_interface(self, *, checked, way, lane, addr_segment, io_spec):
        return sample_interface(
            self.interface,
            checked=checked,
            way=way,
            lane=lane,
            addr_segment=addr_segment,
            io_spec=io_spec,
        )

    def sample_query(
        self,
        *,
        checked,
        match_count,
        response,
        clear_next,
        multi_match,
        bubble,
        recovery,
        lane,
    ):
        return sample_query(
            self.query,
            checked=checked,
            match_count=match_count,
            response=response,
            clear_next=clear_next,
            multi_match=multi_match,
            bubble=bubble,
            recovery=recovery,
            lane=lane,
        )

    def sample_events(
        self,
        *,
        checked,
        install_filter,
        install_way_class,
        train_filter,
        source,
        priority_winner,
        merge_effect,
    ):
        return sample_events(
            self.events,
            checked=checked,
            install_filter=install_filter,
            install_way_class=install_way_class,
            train_filter=train_filter,
            source=source,
            priority_winner=priority_winner,
            merge_effect=merge_effect,
        )

    def sample_table(
        self,
        *,
        checked,
        refresh_action,
        insert_action,
        arbiter_initial,
        victim_rule,
        last_grant,
        grant_set,
        grant_winner,
    ):
        return sample_table(
            self.table,
            checked=checked,
            refresh_action=refresh_action,
            insert_action=insert_action,
            arbiter_initial=arbiter_initial,
            victim_rule=victim_rule,
            last_grant=last_grant,
            grant_set=grant_set,
            grant_winner=grant_winner,
        )

    def sample_lifecycle(
        self,
        *,
        checked,
        invalidate_way,
        suppress_window,
        clear_case,
        reset_case,
        lifecycle_outcome,
    ):
        return sample_lifecycle(
            self.lifecycle,
            checked=checked,
            invalidate_way=invalidate_way,
            suppress_window=suppress_window,
            clear_case=clear_case,
            reset_case=reset_case,
            lifecycle_outcome=lifecycle_outcome,
        )


def sample_interface(group, *, checked, way, lane, addr_segment, io_spec):
    """Sample G-INTERFACE after the port snapshot was compared (C-001/C-002)."""
    if not checked:
        return False
    _sample(
        group,
        {
            "way": way,
            "lane": lane,
            "addr_segment": addr_segment,
            "io_spec": io_spec,
        },
    )
    return True


def sample_query(
    group,
    *,
    checked,
    match_count,
    response,
    clear_next,
    multi_match,
    bubble,
    recovery,
    lane,
):
    """Sample G-QUERY after the t+1 io_spec comparison (C-003/C-004/C-005)."""
    if not checked:
        return False
    _sample(
        group,
        {
            "match_count": match_count,
            "response": response,
            "clear_next": clear_next,
            "multi_match": multi_match,
            "bubble": bubble,
            "recovery": recovery,
            "lane": lane,
            "query_cross": _query_cross(match_count, response, clear_next),
        },
    )
    return True


def sample_events(
    group,
    *,
    checked,
    install_filter,
    install_way_class,
    train_filter,
    source,
    priority_winner,
    merge_effect,
):
    """Sample G-EVENTS after the event's effect was checked (C-006/C-007/C-008)."""
    if not checked:
        return False
    _sample(
        group,
        {
            "install_filter": install_filter,
            "install_way_class": install_way_class,
            "train_filter": train_filter,
            "source": source,
            "priority_winner": priority_winner,
            "merge_effect": merge_effect,
            "event_cross": _event_cross(source, install_filter, train_filter),
        },
    )
    return True


def sample_table(
    group,
    *,
    checked,
    refresh_action,
    insert_action,
    arbiter_initial,
    victim_rule,
    last_grant,
    grant_set,
    grant_winner,
):
    """Sample G-TABLE after the table/arbiter effect was checked (C-009..012/016)."""
    if not checked:
        return False
    _sample(
        group,
        {
            "refresh_action": refresh_action,
            "insert_action": insert_action,
            "arbiter_initial": arbiter_initial,
            "victim_rule": victim_rule,
            "last_grant": last_grant,
            "grant_set": grant_set,
            "grant_winner": grant_winner,
            "arbiter_cross": _arbiter_cross(last_grant, grant_set),
        },
    )
    return True


def sample_lifecycle(
    group,
    *,
    checked,
    invalidate_way,
    suppress_window,
    clear_case,
    reset_case,
    lifecycle_outcome,
):
    """Sample G-LIFECYCLE after the clear/invalidate/reset check (C-013..015)."""
    if not checked:
        return False
    _sample(
        group,
        {
            "invalidate_way": invalidate_way,
            "suppress_window": suppress_window,
            "clear_case": clear_case,
            "reset_case": reset_case,
            "lifecycle_outcome": lifecycle_outcome,
            "lifecycle_cross": _lifecycle_cross(invalidate_way, suppress_window),
        },
    )
    return True


def instantiate_selftest_group(name="misstrack.selftest"):
    """Return the auxiliary self-check group with capture=False."""
    return _instantiate(SELFTEST_COVERAGE, name, capture=False)


def sample_selftest(group, *, probe_kind):
    """Local self-check sample; never contributes to formal functional JSON."""
    _sample(group, {"probe_kind": probe_kind})
    return True


# ---------------------------------------------------------------------------
# Observation-path connection (planned sampling entry for the environment)
# ---------------------------------------------------------------------------


def bind_group(group, *, trigger, fields, strategy="auto"):
    """Bind a coverage group to the real DUT observation phase and fields."""
    group.bind(trigger=trigger, fields=fields, strategy=strategy)
    return group


def build_coverage_execution(backend, *, model=None, monitors=None, drivers=None):
    """Register the formal groups with one Execution covering the DUT path.

    The environment stage calls this with the real XCommClockBackend and the
    monitor that captures immutable snapshots. The monitor/checker consumption
    path then calls the sample_* functions after independent comparison.
    """
    if model is None:
        model = MissTrackCoverage()
    return Execution(
        backend,
        coverage=model.groups(),
        monitors=list(monitors or ()),
        drivers=list(drivers or ()),
    )


def sample_snapshot(model, snapshot, *, checked):
    """Sample all formal groups from one immutable monitor snapshot.

    snapshot must provide the checked transaction attributes documented in
    this module (interface/query/events/table/lifecycle dicts or attributes).
    Sampling is a no-op unless the checker already compared this snapshot.
    """
    if not checked:
        return False
    if isinstance(snapshot, dict):
        get = snapshot.get
    else:
        get = lambda key, default=None: getattr(snapshot, key, default)
    interface = get("interface")
    if interface:
        model.sample_interface(checked=True, **interface)
    query = get("query")
    if query:
        model.sample_query(checked=True, **query)
    events = get("events")
    if events:
        if isinstance(events, dict):
            events = [events]
        for event in events:
            model.sample_events(checked=True, **event)
    table = get("table")
    if table:
        model.sample_table(checked=True, **table)
    lifecycle = get("lifecycle")
    if lifecycle:
        model.sample_lifecycle(checked=True, **lifecycle)
    return True
