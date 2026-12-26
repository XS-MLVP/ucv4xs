"""Functional coverage model for the LoadQueueReplay Toffee UT project.

This module implements the semantic functional coverage groups for the nine
behavior groups declared in docs/spec/design/LoadQueueReplay.md and the active
scenarios declared in docs/spec/verification/LoadQueueReplay.md.

Design rules:
- Every formal group maps to a behavior group and one or more checkpoints; each
  CoverPointDef description keeps the exact checkpoint and scenario identifiers
  so batch reconciliation can trace definitions back to the contract.
- A bin records an observed classified transaction/state; it is not a
  substitute for the independent expected-value comparison performed by the
  checker/model in the same consumption path. Bins are only hit from real DUT
  snapshots or pins.
- Signal-only groups are bound with
  bind(trigger=RisingEdge(clock), fields=..., strategy="auto") and registered
  in an Execution. Transaction-derived groups are sampled from immutable
  monitor snapshots in the single comparison path.
- Auxiliary self-check groups are explicitly instantiated with capture=False
  so local sampling/assertions work during selftest while the runner pauses
  managed formal sampling.

No class in this module drives DUT pins or advances simulation; it only
declares bins and exposes sampling adapters for the environment layer.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Execution,
    Iff,
    RisingEdge,
)

# ---------------------------------------------------------------------------
# Shared transaction classification codes
# ---------------------------------------------------------------------------

ALLOC_PATTERN_SINGLE = 1
ALLOC_PATTERN_TWO = 2
ALLOC_PATTERN_THREE = 3
ALLOC_PATTERN_SPARSE_GAP = 4

ALLOC_BAND_LOW = 0
ALLOC_BAND_MID = 1
ALLOC_BAND_HIGH = 2

ALLOC_OUTCOME_DISTINCT = 1
ALLOC_OUTCOME_SPARSE_SKIP = 2
ALLOC_OUTCOME_REFILL_WAIT = 3
ALLOC_OUTCOME_REUSE = 4

CAPACITY_PARTIAL = 0
CAPACITY_FULL_36 = 1
CAPACITY_AFTER_RELEASE_REFILL = 2

OWNER_FIRST_ENQUEUE = 1
OWNER_REPLAY_HANDSHAKE = 2
OWNER_REFEEDBACK_NEED_REP1 = 3
OWNER_COMPLETION_RELEASE = 4
OWNER_REFEEDBACK_KEEPS_AGE = 5
OWNER_NO_DUPLICATE_RELEASE = 6

SELECT_LANE_0 = 0
SELECT_LANE_1 = 1
SELECT_LANE_2 = 2

BANK_MAP_LANE0 = 0
BANK_MAP_LANE1 = 1
BANK_MAP_LANE2 = 2

PARALLEL_SINGLE_FIRE = 1
PARALLEL_TWO_LANES = 2
PARALLEL_THREE_LANES = 3
PARALLEL_BACKPRESSURE_OTHER_PROGRESS = 4
PARALLEL_ALL_BACKPRESSURED = 5

PRIORITY_HIGH = 1
PRIORITY_LOW = 2
PRIORITY_HIGH_OVER_OLDER_LOW = 3
PRIORITY_FLIP_CHANGES_WINNER = 4

WINDOW_EXACT = 1
WINDOW_PLUS1 = 2
WINDOW_PLUS2 = 3
WINDOW_PLUS3 = 4
WINDOW_OUTSIDE = 5
WINDOW_RING_WRAP = 6
WINDOW_SAME_MASK_LOW_INDEX = 7

AGE_OLDER_FIRST = 1
AGE_SAME_CYCLE_PORT_ORDER = 2
AGE_REFEEDBACK_KEEPS = 3
AGE_SLOT_ORDER_NOT_AGE = 4

HOLD_READY0_STABLE = 1
HOLD_FIRE_CLEARS = 2
HOLD_FIRE_RELOADS = 3
HOLD_REDIRECT_CANCELS = 4
HOLD_UNMATCHED_REDIRECT_KEEPS = 5

COOLDOWN_BELOW = 1
COOLDOWN_AT_12 = 2
COOLDOWN_S1_CLEARED = 3
COOLDOWN_WRAP_16 = 4
COOLDOWN_INTERRUPT_ZERO = 5
COOLDOWN_REDIRECT_RECOVERY = 6

SELECT_DOMAIN_HOLD = 1
SELECT_DOMAIN_COOLDOWN = 2

CAUSE_UNCACHE = 0
CAUSE_SMF = 1
CAUSE_MA = 2
CAUSE_TM = 3
CAUSE_FF = 4
CAUSE_DR = 5
CAUSE_DM = 6
CAUSE_WF = 7
CAUSE_BC = 8
CAUSE_RAR = 9
CAUSE_RAW = 10
CAUSE_NK = 11

UNLOCK_MA_PTR = 1
UNLOCK_MA_VEC = 2
UNLOCK_MA_WAKEUP = 3
UNLOCK_SQ_EMPTY = 4
UNLOCK_FF_PTR = 5
UNLOCK_FF_VEC = 6
UNLOCK_FF_WAKEUP = 7
UNLOCK_FF_WRITE_FAST = 8
UNLOCK_FF_ENQ_FAST = 9
UNLOCK_TM_FULL = 10
UNLOCK_TM_SLOW_HINT = 11
UNLOCK_TM_FAST_HINT = 12
UNLOCK_TM_UNALIGN_HISTORY = 13
UNLOCK_TM_SPECIAL_REQUEST = 14
UNLOCK_DM_LOAD_WAKEUP = 15
UNLOCK_DM_UNALIGN_HISTORY = 16
UNLOCK_DM_L2_CURRENT = 17
UNLOCK_DM_L2_OTHER_DELAYED = 18
UNLOCK_DIRECT_ENQ = 19
UNLOCK_RAR_FULL_RELEASE = 20
UNLOCK_RAW_FULL_RELEASE = 21
UNLOCK_SMF_SQ_DEQ = 22
UNLOCK_UNCACHE_MMIO = 23
UNLOCK_UNCACHE_NC = 24

NEG_WRONG_SQ_VALUE = 1
NEG_WRONG_SQ_FLAG = 2
NEG_OUTSIDE_PHYSICAL_WINDOW = 3
NEG_WRONG_MSHR_ID = 4
NEG_WRONG_TLB_ID = 5
NEG_WRONG_L2_BEAT = 6
NEG_WRONG_L2_KEYWORD = 7
NEG_STRICT_BLOCKS_VEC = 8
NEG_UPPER_EXCLUDES_VEC = 9
NEG_STALE_HISTORY = 10
NEG_INVALID_LANE = 11
NEG_DISABLED_PAYLOAD = 12
NEG_NONMATCHING_KEEPS_BLOCKED = 13

BLOCK_STAYS_THEN_LEGAL = 1
BLOCK_UNLOCK_AFTER_DELAY = 2
BLOCK_NON_MSHR_STAYS = 3
BLOCK_REDIRECT_CLEARS = 4

PAYLOAD_KIND_SCALAR = 0
PAYLOAD_KIND_VECTOR = 1

INSTR_TYPE_SCALAR = 1
INSTR_TYPE_VECTOR = 2

SCALAR_SIZE_1B = 0
SCALAR_SIZE_2B = 1
SCALAR_SIZE_4B = 2
SCALAR_SIZE_8B = 3
SCALAR_SIZE_16B = 4

SCALAR_MASK_ALIGNED = 0
SCALAR_MASK_CROSS_16B = 1

VECTOR_ALIGNED_LOW = 0
VECTOR_ALIGNED_MID = 1
VECTOR_ALIGNED_HIGH = 2

MASK_SOURCE_SCALAR = 0
MASK_SOURCE_VECTOR = 1

EXC_ZERO_TO_ZERO = 0
EXC_NONZERO_CLEARED = 1

ENTRANCE_HIGH_0X02 = 2
ENTRANCE_DEFAULT_0X08 = 8

FLAG_SET = 1
FLAG_CLEAR = 0

REDIRECT_STATE_PENDING = 1
REDIRECT_STATE_BLOCKED = 2
REDIRECT_STATE_S0 = 3
REDIRECT_STATE_S1_HELD = 4
REDIRECT_STATE_ISSUED = 5
REDIRECT_STATE_SAME_CYCLE_ALLOC = 6
REDIRECT_STATE_CURRENT_MATCH = 7
REDIRECT_STATE_LAST_MATCH = 8
REDIRECT_STATE_SURVIVOR = 9
REDIRECT_STATE_FORMER = 10
REDIRECT_STATE_LATTER = 11
REDIRECT_STATE_ROB_WRAP = 12

CANCEL_NO_REPLAY = 1
CANCEL_S1_SUPPRESSED = 2
CANCEL_OLD_UID_ABSENT = 3
CANCEL_SURVIVOR_COMPLETED = 4
CANCEL_RELEASE_ONCE = 5
CANCEL_ENQ_REJECTED = 6
CANCEL_RELEASE_OVERLAP_ONCE = 7
CANCEL_UNMATCHED_NO_EFFECT = 8

RECYCLE_PARTIAL_REFILL = 1
RECYCLE_FULL_POOL_REFILL = 2
RECYCLE_REUSED_SLOT_NEW_UID = 3
RECYCLE_MULTI_ROUND = 4
RECYCLE_SAME_CYCLE_BOUNDARY = 5
RECYCLE_NO_OLD_IDENTITY = 6
RECYCLE_REDIRECT_RELEASE = 7

SPECIAL_BELOW_2047 = 1
SPECIAL_ENTRY_2048 = 2
SPECIAL_EXIT_HEAD_MOVED = 3
SPECIAL_EXIT_NOT_LOAD = 4
SPECIAL_EXIT_REDIRECT = 5
SPECIAL_REFEEDBACK_KEEPS_COUNTER = 6
SPECIAL_PREMATURE_HEAD_MOVE = 7
SPECIAL_PREMATURE_NOT_LOAD = 8
SPECIAL_PREMATURE_REDIRECT = 9
SPECIAL_FORMER_LATTER_EXIT = 10
SPECIAL_ROB_HEAD_WRAP_EXIT = 11

SPECIAL_CTRL_LIMIT_LDWB_SELECTED = 1
SPECIAL_CTRL_LIMIT_NON_LDWB_BLOCKED = 2
SPECIAL_CTRL_LIMIT_LDWB_PROGRESSED = 3
SPECIAL_CTRL_LIMIT_NORMAL_AFTER_EXIT = 4
SPECIAL_CTRL_REQ_CTM_UNBLOCKED = 11
SPECIAL_CTRL_REQ_NORMAL_CTM_BLOCKED = 12
SPECIAL_CTRL_REQ_LDWB_SELECTED = 13
SPECIAL_CTRL_REQ_NORMAL_CTM_HINT_UNLOCKED = 14

IDLE_EMPTY_WINDOW = 1
IDLE_NEGATIVE_WINDOW = 2
IDLE_POSITIVE_PAIR = 3

IDLE_VALID_NEGATIVE_ZERO = 0
IDLE_VALID_POSITIVE_NONZERO = 1

NEG_INPUT_WRONG_ID_HINT = 1
NEG_INPUT_STALE_HISTORY_HINT = 2
NEG_INPUT_WRONG_FLAG_POINTER = 3
NEG_INPUT_WRONG_VALUE_POINTER = 4
NEG_INPUT_INVALID_LANE_WAKEUP = 5
NEG_INPUT_DISABLED_PAYLOAD = 6
NEG_INPUT_STALE_FEEDBACK_RELEASED = 7
NEG_INPUT_VALID0_ENQ_SWITCH = 8

ISOLATION_TARGET_BLOCKED = 1
ISOLATION_RELEASED_SLOT_QUIET = 2
ISOLATION_NO_FAKE_VALID = 3
ISOLATION_OCCUPANCY_UNCHANGED = 4
ISOLATION_LEGAL_UNLOCK_COMPLETES = 5

# ---------------------------------------------------------------------------
# G-RESET / C-RESET / LRQ-RESET
# Signal-bound group sampled on every rising edge of clock.
# Observed pins: reset, io_replay_0..2_valid, io_lqFull, io_replayAllocate,
# io_specialMode.
# ---------------------------------------------------------------------------

RESET_GROUP = CoverGroupDef(
    "G-RESET",
    (
        CoverPointDef(
            "reset_level",
            {"asserted": Bin.values(1), "released": Bin.values(0)},
            source="reset",
            description="C-RESET / SC-RESET-IDLE / SC-RESET-OUTSTANDING: async reset level at rising edge",
        ),
        CoverPointDef(
            "replay_valid_0",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="C-RESET / SC-RESET-IDLE / SC-RESET-OUTSTANDING: replay lane 0 valid",
        ),
        CoverPointDef(
            "replay_valid_1",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="C-RESET / SC-RESET-IDLE / SC-RESET-OUTSTANDING: replay lane 1 valid",
        ),
        CoverPointDef(
            "replay_valid_2",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="C-RESET / SC-RESET-IDLE / SC-RESET-OUTSTANDING: replay lane 2 valid",
        ),
        CoverPointDef(
            "lq_full",
            {"not_full": Bin.values(0), "full": Bin.values(1)},
            description="C-RESET / SC-RESET-IDLE / SC-RESET-OUTSTANDING: lqFull occupancy output",
        ),
        CoverPointDef(
            "replay_allocate",
            {"idle": Bin.values(0), "occupied": Bin.values(1)},
            description="C-RESET / SC-RESET-IDLE / SC-RESET-OUTSTANDING: replayAllocate occupancy output",
        ),
        CoverPointDef(
            "special_mode",
            {"normal": Bin.values(0), "special": Bin.values(1)},
            description="C-RESET / SC-RESET-OUTSTANDING: specialMode output after reset",
        ),
    ),
    crosses=(
        CrossDef(
            "reset_occupancy",
            ("reset_level", "replay_allocate"),
            include=(("asserted", "idle"), ("released", "idle"), ("released", "occupied")),
            illegal=(("asserted", "occupied"),),
            description="C-RESET / SC-RESET-OUTSTANDING: reset must clear occupancy",
        ),
        CrossDef(
            "reset_full",
            ("reset_level", "lq_full"),
            include=(("asserted", "not_full"), ("released", "not_full"), ("released", "full")),
            illegal=(("asserted", "full"),),
            description="C-RESET / SC-RESET-OUTSTANDING: reset must clear lqFull",
        ),
        CrossDef(
            "reset_special",
            ("reset_level", "special_mode"),
            include=(("asserted", "normal"), ("released", "normal"), ("released", "special")),
            illegal=(("asserted", "special"),),
            description="C-RESET / SC-RESET-OUTSTANDING: reset must clear specialMode",
        ),
    ),
    description="G-RESET / LRQ-RESET / C-RESET / SC-RESET-IDLE / SC-RESET-OUTSTANDING",
)

# ---------------------------------------------------------------------------
# G-STATUS / C-STATUS / LRQ-STATUS
# Signal-bound group sampled on every rising edge of clock.
# Observed pins: io_lqFull, io_replayAllocate, io_perf_0..12_value,
# io_creditUpdate_returned, io_creditUpdate_snapshot_valid,
# io_creditUpdate_snapshot_bits, io_creditUpdate_borrowAllowed.
# ---------------------------------------------------------------------------

STATUS_GROUP = CoverGroupDef(
    "G-STATUS",
    (
        CoverPointDef(
            "lq_full_state",
            {"empty_or_partial": Bin.values(0), "full": Bin.values(1)},
            source="lq_full",
            description="C-STATUS / SC-STATUS-OCCUPANCY: lqFull state",
        ),
        CoverPointDef(
            "replay_allocate_state",
            {"idle": Bin.values(0), "occupied": Bin.values(1)},
            source="replay_allocate",
            description="C-STATUS / SC-STATUS-OCCUPANCY: replayAllocate state",
        ),
        CoverPointDef(
            "perf_new_enq",
            {"none": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2), "three": Bin.values(3)},
            source="perf_0",
            description="C-STATUS / SC-STATUS-PERF: perf_0 new enq count per cycle",
        ),
        CoverPointDef(
            "perf_replay_fire",
            {"none": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2), "three": Bin.values(3)},
            source="perf_1",
            description="C-STATUS / SC-STATUS-PERF: perf_1 replay fire count per cycle",
        ),
        CoverPointDef(
            "perf_blocked",
            {"none": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2), "three": Bin.values(3)},
            source="perf_2",
            description="C-STATUS / SC-STATUS-PERF: perf_2 valid&&!ready blocked count per cycle",
        ),
        CoverPointDef(
            "perf_lqfull_flag",
            {"not_full": Bin.values(0), "full": Bin.values(1)},
            source="perf_3",
            description="C-STATUS / SC-STATUS-PERF: perf_3 lqFull event flag",
        ),
        CoverPointDef(
            "perf_cause_rar",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_4",
            description="C-STATUS / SC-STATUS-PERF: perf_4 cause_9 RAR enq event",
        ),
        CoverPointDef(
            "perf_cause_raw",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_5",
            description="C-STATUS / SC-STATUS-PERF: perf_5 cause_10 RAW enq event",
        ),
        CoverPointDef(
            "perf_cause_nk",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_6",
            description="C-STATUS / SC-STATUS-PERF: perf_6 cause_11 NK enq event",
        ),
        CoverPointDef(
            "perf_cause_ma",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_7",
            description="C-STATUS / SC-STATUS-PERF: perf_7 cause_2 MA enq event",
        ),
        CoverPointDef(
            "perf_cause_tm",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_8",
            description="C-STATUS / SC-STATUS-PERF: perf_8 cause_3 TM enq event",
        ),
        CoverPointDef(
            "perf_cause_bc",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_9",
            description="C-STATUS / SC-STATUS-PERF: perf_9 cause_8 BC enq event",
        ),
        CoverPointDef(
            "perf_cause_dr",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_10",
            description="C-STATUS / SC-STATUS-PERF: perf_10 cause_5 DR enq event",
        ),
        CoverPointDef(
            "perf_cause_ff",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_11",
            description="C-STATUS / SC-STATUS-PERF: perf_11 cause_4 FF enq event",
        ),
        CoverPointDef(
            "perf_cause_dm",
            {"idle": Bin.values(0), "event": Bin.values(1, 2, 3)},
            source="perf_12",
            description="C-STATUS / SC-STATUS-PERF: perf_12 cause_6 DM enq event",
        ),
        CoverPointDef(
            "credit_returned",
            {"zero": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2), "three": Bin.values(3)},
            description="C-STATUS / SC-STATUS-CREDIT: creditUpdate_returned previous-cycle completions",
        ),
        CoverPointDef(
            "credit_snapshot_valid",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="C-STATUS / SC-STATUS-CREDIT: creditUpdate_snapshot_valid",
        ),
        CoverPointDef(
            "credit_snapshot_bits",
            {"zero": Bin.values(0), "survivors": Bin.values(*range(1, 37))},
            description="C-STATUS / SC-STATUS-CREDIT: creditUpdate_snapshot_bits surviving occupancy",
        ),
        CoverPointDef(
            "credit_borrow_allowed",
            {"denied": Bin.values(0), "allowed": Bin.values(1)},
            description="C-STATUS / SC-STATUS-CREDIT: creditUpdate_borrowAllowed",
        ),
    ),
    crosses=(
        CrossDef(
            "occupancy_consistency",
            ("lq_full_state", "replay_allocate_state"),
            include=(
                ("empty_or_partial", "idle"),
                ("empty_or_partial", "occupied"),
                ("full", "occupied"),
            ),
            illegal=(("full", "idle"),),
            description="C-STATUS / SC-STATUS-OCCUPANCY: lqFull implies replayAllocate",
        ),
    ),
    description="G-STATUS / LRQ-STATUS / C-STATUS / SC-STATUS-PERF / SC-STATUS-CREDIT / SC-STATUS-OCCUPANCY",
)

# ---------------------------------------------------------------------------
# G-ADMIT / C-CAPACITY / C-ALLOC / C-OWNER
# Transaction-snapshot groups sampled by the monitor after the independent
# ownership/capacity ledger has classified the observed alloc/enq/feedback
# event. No DUT internal matrix is read.
# ---------------------------------------------------------------------------

ADMIT_ALLOC_GROUP = CoverGroupDef(
    "G-ADMIT.alloc",
    (
        CoverPointDef(
            "alloc_lane_pattern",
            {
                "single_lane": Bin.values(ALLOC_PATTERN_SINGLE),
                "two_lane": Bin.values(ALLOC_PATTERN_TWO),
                "three_lane": Bin.values(ALLOC_PATTERN_THREE),
                "sparse_gap": Bin.values(ALLOC_PATTERN_SPARSE_GAP),
            },
            description="C-ALLOC / SC-ALLOC-SPARSE: valid alloc lane combination with rank compaction",
        ),
        CoverPointDef(
            "alloc_slot_band",
            {
                "slots_0_11": Bin.values(ALLOC_BAND_LOW),
                "slots_12_23": Bin.values(ALLOC_BAND_MID),
                "slots_24_35": Bin.values(ALLOC_BAND_HIGH),
            },
            description="C-CAPACITY / SC-CAPACITY-FULL36: legal allocIndex bands 0..35",
        ),
        CoverPointDef(
            "alloc_outcome",
            {
                "distinct_valid_slots": Bin.values(ALLOC_OUTCOME_DISTINCT),
                "sparse_invalid_lane_skipped": Bin.values(ALLOC_OUTCOME_SPARSE_SKIP),
                "refill_wait_retry": Bin.values(ALLOC_OUTCOME_REFILL_WAIT),
                "reuse_after_release": Bin.values(ALLOC_OUTCOME_REUSE),
            },
            description="C-ALLOC / C-CAPACITY / SC-ALLOC-CONTIG-REFILL / SC-CAPACITY-FULL36 / SC-ALLOC-SPARSE",
        ),
        CoverPointDef(
            "capacity_state",
            {
                "partial": Bin.values(CAPACITY_PARTIAL),
                "full_36": Bin.values(CAPACITY_FULL_36),
                "after_release_refill": Bin.values(CAPACITY_AFTER_RELEASE_REFILL),
            },
            description="C-CAPACITY / SC-CAPACITY-FULL36 / SC-ALLOC-CONTIG-REFILL",
        ),
    ),
    description="G-ADMIT / LRQ-CAPACITY / LRQ-ALLOC / C-CAPACITY / C-ALLOC / SC-CAPACITY-FULL36 / SC-ALLOC-SPARSE / SC-ALLOC-CONTIG-REFILL",
)

ADMIT_OWNER_GROUP = CoverGroupDef(
    "G-ADMIT.owner",
    (
        CoverPointDef(
            "owner_lifecycle_event",
            {
                "first_enqueue": Bin.values(OWNER_FIRST_ENQUEUE),
                "replay_handshake_no_release": Bin.values(OWNER_REPLAY_HANDSHAKE),
                "refeedback_need_rep1": Bin.values(OWNER_REFEEDBACK_NEED_REP1),
                "completion_release_once": Bin.values(OWNER_COMPLETION_RELEASE),
                "refeedback_keeps_age": Bin.values(OWNER_REFEEDBACK_KEEPS_AGE),
                "no_duplicate_release": Bin.values(OWNER_NO_DUPLICATE_RELEASE),
            },
            description="C-OWNER / SC-OWNER-LIFECYCLE / SC-OWNER-REFEEDBACK-AGE: UID/slot ownership lifecycle events",
        ),
    ),
    description="G-ADMIT / LRQ-OWNER / C-OWNER / SC-OWNER-LIFECYCLE / SC-OWNER-REFEEDBACK-AGE",
)

# ---------------------------------------------------------------------------
# G-SELECT / C-BANK / C-ORDER / C-HOLD / C-COOLDOWN
# Transaction-snapshot groups sampled from the monitor's independent
# priority/age/handshake/cooldown model.
# ---------------------------------------------------------------------------

SELECT_ORDER_GROUP = CoverGroupDef(
    "G-SELECT.order",
    (
        CoverPointDef(
            "selected_lane",
            {"lane_0": Bin.values(SELECT_LANE_0), "lane_1": Bin.values(SELECT_LANE_1), "lane_2": Bin.values(SELECT_LANE_2)},
            description="C-BANK / SC-BANK-MOD3-ALL36 / SC-BANK-PARALLEL-3LANE: output lane index",
        ),
        CoverPointDef(
            "bank_mapping",
            {"bank0_lane0": Bin.values(BANK_MAP_LANE0), "bank1_lane1": Bin.values(BANK_MAP_LANE1), "bank2_lane2": Bin.values(BANK_MAP_LANE2)},
            description="C-BANK / SC-BANK-MOD3-ALL36: lane i only selects slots with slot % 3 == i",
        ),
        CoverPointDef(
            "parallel_activity",
            {
                "single_lane_fire": Bin.values(PARALLEL_SINGLE_FIRE),
                "two_lane_parallel": Bin.values(PARALLEL_TWO_LANES),
                "three_lane_parallel": Bin.values(PARALLEL_THREE_LANES),
                "single_lane_backpressure_others_progress": Bin.values(PARALLEL_BACKPRESSURE_OTHER_PROGRESS),
                "all_lanes_backpressured": Bin.values(PARALLEL_ALL_BACKPRESSURED),
            },
            description="C-BANK / SC-BANK-PARALLEL-3LANE: independent lane ready/valid handshakes",
        ),
        CoverPointDef(
            "priority_group",
            {
                "high_group": Bin.values(PRIORITY_HIGH),
                "low_group": Bin.values(PRIORITY_LOW),
                "high_over_older_low": Bin.values(PRIORITY_HIGH_OVER_OLDER_LOW),
                "flip_control_changes_winner": Bin.values(PRIORITY_FLIP_CHANGES_WINNER),
            },
            description="C-ORDER / SC-ORDER-GROUP-PRIORITY: high group DM/FF/UNCACHE priority over low group",
        ),
        CoverPointDef(
            "window_relation",
            {
                "exact_ldwb": Bin.values(WINDOW_EXACT),
                "plus1": Bin.values(WINDOW_PLUS1),
                "plus2": Bin.values(WINDOW_PLUS2),
                "plus3": Bin.values(WINDOW_PLUS3),
                "outside_window": Bin.values(WINDOW_OUTSIDE),
                "lq_ring_wrap_119_to_0": Bin.values(WINDOW_RING_WRAP),
                "same_mask_low_index": Bin.values(WINDOW_SAME_MASK_LOW_INDEX),
            },
            description="C-ORDER / SC-ORDER-WINDOW: ldWbPtr exact/+1..+3/window/120-entry wrap and low index",
        ),
        CoverPointDef(
            "age_order",
            {
                "older_first": Bin.values(AGE_OLDER_FIRST),
                "same_cycle_port_order": Bin.values(AGE_SAME_CYCLE_PORT_ORDER),
                "refeedback_keeps_age": Bin.values(AGE_REFEEDBACK_KEEPS),
                "slot_order_not_age": Bin.values(AGE_SLOT_ORDER_NOT_AGE),
            },
            description="C-ORDER / SC-ORDER-AGE-FIRST-ALLOC: first-allocation age and same-cycle port order",
        ),
    ),
    description="G-SELECT / LRQ-BANK / LRQ-ORDER / C-BANK / C-ORDER / SC-BANK-MOD3-ALL36 / SC-BANK-PARALLEL-3LANE / SC-ORDER-GROUP-PRIORITY / SC-ORDER-WINDOW / SC-ORDER-AGE-FIRST-ALLOC",
)

SELECT_CONTROL_GROUP = CoverGroupDef(
    "G-SELECT.control",
    (
        CoverPointDef(
            "event_domain",
            {
                "hold": Bin.values(SELECT_DOMAIN_HOLD),
                "cooldown": Bin.values(SELECT_DOMAIN_COOLDOWN),
            },
            description="C-HOLD / C-COOLDOWN: independent hold and cooldown observation domains",
        ),
        CoverPointDef(
            "hold_state",
            {
                "s1_valid_ready0_stable": Bin.values(HOLD_READY0_STABLE),
                "s1_fire_clears": Bin.values(HOLD_FIRE_CLEARS),
                "s1_fire_reloads_new_uid": Bin.values(HOLD_FIRE_RELOADS),
                "redirect_cancels_held": Bin.values(HOLD_REDIRECT_CANCELS),
                "unmatched_redirect_keeps_held": Bin.values(HOLD_UNMATCHED_REDIRECT_KEEPS),
            },
            iff=Iff.equals("event_domain", SELECT_DOMAIN_HOLD),
            description="C-HOLD / SC-HOLD-BACKPRESSURE-STABLE / SC-HOLD-SEND-AND-RELOAD",
        ),
        CoverPointDef(
            "cooldown_state",
            {
                "below_threshold": Bin.values(COOLDOWN_BELOW),
                "at_threshold_12": Bin.values(COOLDOWN_AT_12),
                "s1_cleared_after_fire": Bin.values(COOLDOWN_S1_CLEARED),
                "counter_wrap_16": Bin.values(COOLDOWN_WRAP_16),
                "interrupt_resets_zero": Bin.values(COOLDOWN_INTERRUPT_ZERO),
                "redirect_recovery": Bin.values(COOLDOWN_REDIRECT_RECOVERY),
            },
            iff=Iff.equals("event_domain", SELECT_DOMAIN_COOLDOWN),
            description="C-COOLDOWN / SC-COOLDOWN-THRESHOLD: 12/16 cooldown boundaries and s1 clear",
        ),
    ),
    description="G-SELECT / LRQ-HOLD / LRQ-COOLDOWN / C-HOLD / C-COOLDOWN / SC-HOLD-BACKPRESSURE-STABLE / SC-HOLD-SEND-AND-RELOAD / SC-COOLDOWN-THRESHOLD",
)

# ---------------------------------------------------------------------------
# G-CAUSE / C-CAUSE-MA / C-CAUSE-FF / C-CAUSE-TM / C-CAUSE-DM / C-CAUSE-OTHER
# Transaction-snapshot groups sampled after independent dependency/unlock
# classification. Out-of-domain causes (C_MF, multi-hot, zero cause with
# need_rep=1) and deleted full_fwd are intentionally not bins.
# ---------------------------------------------------------------------------

CAUSE_CODE_GROUP = CoverGroupDef(
    "G-CAUSE.code",
    (
        CoverPointDef(
            "cause_code",
            {
                "uncache": Bin.values(CAUSE_UNCACHE),
                "smf": Bin.values(CAUSE_SMF),
                "ma": Bin.values(CAUSE_MA),
                "tm": Bin.values(CAUSE_TM),
                "ff": Bin.values(CAUSE_FF),
                "dr": Bin.values(CAUSE_DR),
                "dm": Bin.values(CAUSE_DM),
                "wf": Bin.values(CAUSE_WF),
                "bc": Bin.values(CAUSE_BC),
                "rar": Bin.values(CAUSE_RAR),
                "raw": Bin.values(CAUSE_RAW),
                "nk": Bin.values(CAUSE_NK),
            },
            description="C-CAUSE-OTHER / C-CAUSE-MA / C-CAUSE-FF / C-CAUSE-TM / C-CAUSE-DM / SC-CAUSE-DIRECT / SC-CAUSE-RAR-RAW / SC-CAUSE-SMF / SC-CAUSE-UNCACHE: legal single-hot cause codes 0..11",
        ),
    ),
    description="G-CAUSE / LRQ-CAUSE-MA / LRQ-CAUSE-FF / LRQ-CAUSE-TM / LRQ-CAUSE-DM / LRQ-CAUSE-OTHER / C-CAUSE-MA / C-CAUSE-FF / C-CAUSE-TM / C-CAUSE-DM / C-CAUSE-OTHER / SC-CAUSE-MA-STORE-READY / SC-CAUSE-MA-WAKEUP / SC-CAUSE-FF-ENQ-FAST / SC-CAUSE-FF-RESIDENT / SC-CAUSE-TM-HINT-SLOW / SC-CAUSE-TM-FAST-AND-SPECIALREQ / SC-CAUSE-DM-REFILL / SC-CAUSE-DM-L2HINT / SC-CAUSE-DM-NONMSHR / SC-CAUSE-DIRECT / SC-CAUSE-RAR-RAW / SC-CAUSE-SMF / SC-CAUSE-UNCACHE",
)

CAUSE_UNLOCK_GROUP = CoverGroupDef(
    "G-CAUSE.unlock",
    (
        CoverPointDef(
            "unlock_path",
            {
                "store_addr_ptr": Bin.values(UNLOCK_MA_PTR),
                "store_addr_vec": Bin.values(UNLOCK_MA_VEC),
                "store_addr_wakeup": Bin.values(UNLOCK_MA_WAKEUP),
                "sq_empty": Bin.values(UNLOCK_SQ_EMPTY),
                "store_data_ptr": Bin.values(UNLOCK_FF_PTR),
                "store_data_vec": Bin.values(UNLOCK_FF_VEC),
                "store_data_wakeup": Bin.values(UNLOCK_FF_WAKEUP),
                "store_data_write_fast": Bin.values(UNLOCK_FF_WRITE_FAST),
                "enq_fast_data": Bin.values(UNLOCK_FF_ENQ_FAST),
                "tlb_full": Bin.values(UNLOCK_TM_FULL),
                "tlb_slow_hint": Bin.values(UNLOCK_TM_SLOW_HINT),
                "tlb_fast_hint": Bin.values(UNLOCK_TM_FAST_HINT),
                "tlb_unalign_history": Bin.values(UNLOCK_TM_UNALIGN_HISTORY),
                "special_mode_request": Bin.values(UNLOCK_TM_SPECIAL_REQUEST),
                "mshr_load_wakeup": Bin.values(UNLOCK_DM_LOAD_WAKEUP),
                "mshr_unalign_history": Bin.values(UNLOCK_DM_UNALIGN_HISTORY),
                "l2_hint_current_beat": Bin.values(UNLOCK_DM_L2_CURRENT),
                "l2_hint_other_beat_delayed": Bin.values(UNLOCK_DM_L2_OTHER_DELAYED),
                "direct_enq_unblocked": Bin.values(UNLOCK_DIRECT_ENQ),
                "rar_full_release": Bin.values(UNLOCK_RAR_FULL_RELEASE),
                "raw_full_release": Bin.values(UNLOCK_RAW_FULL_RELEASE),
                "smf_sq_deq": Bin.values(UNLOCK_SMF_SQ_DEQ),
                "uncache_mmio_wakeup": Bin.values(UNLOCK_UNCACHE_MMIO),
                "uncache_nc_wakeup": Bin.values(UNLOCK_UNCACHE_NC),
            },
            description="C-CAUSE-MA / C-CAUSE-FF / C-CAUSE-TM / C-CAUSE-DM / C-CAUSE-OTHER / SC-CAUSE-MA-STORE-READY / SC-CAUSE-MA-WAKEUP / SC-CAUSE-FF-ENQ-FAST / SC-CAUSE-FF-RESIDENT / SC-CAUSE-TM-HINT-SLOW / SC-CAUSE-TM-FAST-AND-SPECIALREQ / SC-CAUSE-DM-REFILL / SC-CAUSE-DM-L2HINT / SC-CAUSE-DIRECT / SC-CAUSE-RAR-RAW / SC-CAUSE-SMF / SC-CAUSE-UNCACHE",
        ),
    ),
    description="G-CAUSE / LRQ-CAUSE-MA / LRQ-CAUSE-FF / LRQ-CAUSE-TM / LRQ-CAUSE-DM / LRQ-CAUSE-OTHER / C-CAUSE-MA / C-CAUSE-FF / C-CAUSE-TM / C-CAUSE-DM / C-CAUSE-OTHER / SC-CAUSE-MA-STORE-READY / SC-CAUSE-MA-WAKEUP / SC-CAUSE-FF-ENQ-FAST / SC-CAUSE-FF-RESIDENT / SC-CAUSE-TM-HINT-SLOW / SC-CAUSE-TM-FAST-AND-SPECIALREQ / SC-CAUSE-DM-REFILL / SC-CAUSE-DM-L2HINT / SC-CAUSE-DM-NONMSHR / SC-CAUSE-DIRECT / SC-CAUSE-RAR-RAW / SC-CAUSE-SMF / SC-CAUSE-UNCACHE",
)

CAUSE_NEGATIVE_GROUP = CoverGroupDef(
    "G-CAUSE.negative",
    (
        CoverPointDef(
            "negative_control",
            {
                "wrong_sq_value": Bin.values(NEG_WRONG_SQ_VALUE),
                "wrong_sq_flag": Bin.values(NEG_WRONG_SQ_FLAG),
                "outside_physical_window": Bin.values(NEG_OUTSIDE_PHYSICAL_WINDOW),
                "wrong_mshr_id": Bin.values(NEG_WRONG_MSHR_ID),
                "wrong_tlb_id": Bin.values(NEG_WRONG_TLB_ID),
                "wrong_l2_beat": Bin.values(NEG_WRONG_L2_BEAT),
                "wrong_l2_keyword": Bin.values(NEG_WRONG_L2_KEYWORD),
                "strict_blocks_ready_vec": Bin.values(NEG_STRICT_BLOCKS_VEC),
                "upper_bound_excludes_vec": Bin.values(NEG_UPPER_EXCLUDES_VEC),
                "stale_hint_history": Bin.values(NEG_STALE_HISTORY),
                "invalid_lane_ignored": Bin.values(NEG_INVALID_LANE),
                "disabled_payload_ignored": Bin.values(NEG_DISABLED_PAYLOAD),
                "nonmatching_wakeup_keeps_blocked": Bin.values(NEG_NONMATCHING_KEEPS_BLOCKED),
            },
            description="C-CAUSE-MA / C-CAUSE-FF / C-CAUSE-TM / C-CAUSE-DM / C-CAUSE-OTHER / SC-CAUSE-MA-STORE-READY / SC-CAUSE-MA-WAKEUP / SC-CAUSE-FF-ENQ-FAST / SC-CAUSE-FF-RESIDENT / SC-CAUSE-TM-HINT-SLOW / SC-CAUSE-DM-REFILL / SC-CAUSE-DM-L2HINT / SC-CAUSE-DM-NONMSHR / SC-CAUSE-RAR-RAW / SC-CAUSE-SMF / SC-CAUSE-UNCACHE: paired negative controls",
        ),
        CoverPointDef(
            "blocking_outcome",
            {
                "stays_blocked_then_legal_unlock": Bin.values(BLOCK_STAYS_THEN_LEGAL),
                "unlocks_after_contract_delay": Bin.values(BLOCK_UNLOCK_AFTER_DELAY),
                "non_mshr_cdm_stays_blocked": Bin.values(BLOCK_NON_MSHR_STAYS),
                "redirect_clears_blocked": Bin.values(BLOCK_REDIRECT_CLEARS),
            },
            description="C-CAUSE-MA / C-CAUSE-FF / C-CAUSE-TM / C-CAUSE-DM / C-CAUSE-OTHER / SC-CAUSE-DM-NONMSHR: blocking outcome after legal/negative windows",
        ),
    ),
    description="G-CAUSE / LRQ-CAUSE-MA / LRQ-CAUSE-FF / LRQ-CAUSE-TM / LRQ-CAUSE-DM / LRQ-CAUSE-OTHER / C-CAUSE-MA / C-CAUSE-FF / C-CAUSE-TM / C-CAUSE-DM / C-CAUSE-OTHER / SC-CAUSE-MA-STORE-READY / SC-CAUSE-MA-WAKEUP / SC-CAUSE-FF-ENQ-FAST / SC-CAUSE-FF-RESIDENT / SC-CAUSE-TM-HINT-SLOW / SC-CAUSE-TM-FAST-AND-SPECIALREQ / SC-CAUSE-DM-REFILL / SC-CAUSE-DM-L2HINT / SC-CAUSE-DM-NONMSHR / SC-CAUSE-DIRECT / SC-CAUSE-RAR-RAW / SC-CAUSE-SMF / SC-CAUSE-UNCACHE",
)

# ---------------------------------------------------------------------------
# G-PAYLOAD / C-PAYLOAD / LRQ-PAYLOAD
# Transaction-snapshot group sampled at replay fire after the checker compared
# every exported payload field against the independent saved enq record.
# ---------------------------------------------------------------------------

PAYLOAD_GROUP = CoverGroupDef(
    "G-PAYLOAD",
    (
        CoverPointDef(
            "data_kind",
            {"scalar": Bin.values(PAYLOAD_KIND_SCALAR), "vector": Bin.values(PAYLOAD_KIND_VECTOR)},
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR / SC-PAYLOAD-VECTOR: isvec class",
        ),
        CoverPointDef(
            "instr_type",
            {"scalar_001": Bin.values(INSTR_TYPE_SCALAR), "vector_010": Bin.values(INSTR_TYPE_VECTOR)},
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR / SC-PAYLOAD-VECTOR: accessType_instrType derived from isvec",
        ),
        CoverPointDef(
            "scalar_size_class",
            {
                "size_1b": Bin.values(SCALAR_SIZE_1B),
                "size_2b": Bin.values(SCALAR_SIZE_2B),
                "size_4b": Bin.values(SCALAR_SIZE_4B),
                "size_8b": Bin.values(SCALAR_SIZE_8B),
                "size_16b": Bin.values(SCALAR_SIZE_16B),
            },
            iff=Iff.equals("data_kind", PAYLOAD_KIND_SCALAR),
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR: scalar size derived from fuOpType",
        ),
        CoverPointDef(
            "scalar_mask_derivation",
            {"aligned_mask": Bin.values(SCALAR_MASK_ALIGNED), "cross_16b_boundary": Bin.values(SCALAR_MASK_CROSS_16B)},
            iff=Iff.equals("data_kind", PAYLOAD_KIND_SCALAR),
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR: scalar mask generated from vaddr/size including 16B boundary",
        ),
        CoverPointDef(
            "vector_aligned_type_class",
            {"low": Bin.values(VECTOR_ALIGNED_LOW), "mid": Bin.values(VECTOR_ALIGNED_MID), "high": Bin.values(VECTOR_ALIGNED_HIGH)},
            iff=Iff.equals("data_kind", PAYLOAD_KIND_VECTOR),
            description="C-PAYLOAD / SC-PAYLOAD-VECTOR: vector alignedType class",
        ),
        CoverPointDef(
            "mask_source",
            {"scalar_generated": Bin.values(MASK_SOURCE_SCALAR), "vector_preserved": Bin.values(MASK_SOURCE_VECTOR)},
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR / SC-PAYLOAD-VECTOR: scalar generated mask versus vector saved mask",
        ),
        CoverPointDef(
            "exception_vec_cleared",
            {"input_zero_output_zero": Bin.values(EXC_ZERO_TO_ZERO), "input_nonzero_output_zero": Bin.values(EXC_NONZERO_CLEARED)},
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR: exported exceptionVec 5 bits are zero after save",
        ),
        CoverPointDef(
            "entrance_value",
            {"high_0x02": Bin.values(ENTRANCE_HIGH_0X02), "default_0x08": Bin.values(ENTRANCE_DEFAULT_0X08)},
            description="C-PAYLOAD / SC-PAYLOAD-ENTRANCE-FLAGS: entrance 0x02 only for C_DM/C_UNCACHE else 0x08",
        ),
        CoverPointDef(
            "forward_d_channel",
            {"clear": Bin.values(FLAG_CLEAR), "set_dm": Bin.values(FLAG_SET)},
            description="C-PAYLOAD / SC-PAYLOAD-ENTRANCE-FLAGS: forwardDChannel == (cause == C_DM)",
        ),
        CoverPointDef(
            "uncache_replay",
            {"clear": Bin.values(FLAG_CLEAR), "set_uncache": Bin.values(FLAG_SET)},
            description="C-PAYLOAD / SC-PAYLOAD-ENTRANCE-FLAGS: uncacheReplay == (cause == C_UNCACHE)",
        ),
        CoverPointDef(
            "nc_replay",
            {"clear": Bin.values(FLAG_CLEAR), "set_uncache_nc": Bin.values(FLAG_SET)},
            description="C-PAYLOAD / SC-PAYLOAD-ENTRANCE-FLAGS: ncReplay == (cause == C_UNCACHE && isNC)",
        ),
        CoverPointDef(
            "uop_subset_preserved",
            {"all_exported_uop_fields_match": Bin.values(1)},
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR / SC-PAYLOAD-VECTOR: exported uop fields equal saved enq record",
        ),
        CoverPointDef(
            "vaddr_fullva_derived",
            {"zero_extended_14b": Bin.values(1)},
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR / SC-PAYLOAD-VECTOR: fullva = {14'b0, vaddr}",
        ),
        CoverPointDef(
            "mshr_id_preserved",
            {"preserved_until_refeedback": Bin.values(1)},
            description="C-PAYLOAD / SC-PAYLOAD-ENTRANCE-FLAGS: mshrId matches saved feedback value",
        ),
        CoverPointDef(
            "replay_queue_idx_matches_slot",
            {"matches_allocated_slot": Bin.values(1)},
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR / SC-PAYLOAD-VECTOR: replayQueueIdx equals owned slot 0..35",
        ),
    ),
    crosses=(
        CrossDef(
            "payload_kind_mask_source",
            ("data_kind", "mask_source"),
            include=(
                ("scalar", "scalar_generated"),
                ("vector", "vector_preserved"),
            ),
            illegal=(
                ("scalar", "vector_preserved"),
                ("vector", "scalar_generated"),
            ),
            description="C-PAYLOAD / SC-PAYLOAD-SCALAR / SC-PAYLOAD-VECTOR: scalar/vector mask provenance consistency",
        ),
    ),
    description="G-PAYLOAD / LRQ-PAYLOAD / C-PAYLOAD / SC-PAYLOAD-SCALAR / SC-PAYLOAD-VECTOR / SC-PAYLOAD-ENTRANCE-FLAGS",
)

# ---------------------------------------------------------------------------
# G-REDIRECT / C-REDIRECT / C-RECYCLE / LRQ-REDIRECT / LRQ-RECYCLE
# Transaction-snapshot groups sampled after independent RobPtr flush/ownership
# and FreeList recycle accounting. Out-of-domain illegal RobPtr and deleted
# cancel ports are not bins.
# ---------------------------------------------------------------------------

REDIRECT_CANCEL_GROUP = CoverGroupDef(
    "G-REDIRECT.cancel",
    (
        CoverPointDef(
            "redirect_state",
            {
                "pending_not_enqueued": Bin.values(REDIRECT_STATE_PENDING),
                "blocked_cause": Bin.values(REDIRECT_STATE_BLOCKED),
                "s0_selected": Bin.values(REDIRECT_STATE_S0),
                "s1_held_backpressure": Bin.values(REDIRECT_STATE_S1_HELD),
                "issued_waiting_feedback": Bin.values(REDIRECT_STATE_ISSUED),
                "same_cycle_alloc_redirect": Bin.values(REDIRECT_STATE_SAME_CYCLE_ALLOC),
                "current_redirect_match": Bin.values(REDIRECT_STATE_CURRENT_MATCH),
                "last_redirect_match": Bin.values(REDIRECT_STATE_LAST_MATCH),
                "survivor_unmatched": Bin.values(REDIRECT_STATE_SURVIVOR),
                "former_ptr": Bin.values(REDIRECT_STATE_FORMER),
                "latter_ptr": Bin.values(REDIRECT_STATE_LATTER),
                "rob_wrap": Bin.values(REDIRECT_STATE_ROB_WRAP),
            },
            description="C-REDIRECT / SC-REDIRECT-CANCEL-STATES: in-flight state and RobPtr needFlush form",
        ),
        CoverPointDef(
            "cancel_outcome",
            {
                "cancelled_no_replay": Bin.values(CANCEL_NO_REPLAY),
                "s1_suppressed": Bin.values(CANCEL_S1_SUPPRESSED),
                "old_uid_not_reappears": Bin.values(CANCEL_OLD_UID_ABSENT),
                "survivor_completed": Bin.values(CANCEL_SURVIVOR_COMPLETED),
                "release_once": Bin.values(CANCEL_RELEASE_ONCE),
                "cancel_enq_rejected": Bin.values(CANCEL_ENQ_REJECTED),
                "release_redirect_overlap_single": Bin.values(CANCEL_RELEASE_OVERLAP_ONCE),
                "unmatched_redirect_no_effect": Bin.values(CANCEL_UNMATCHED_NO_EFFECT),
            },
            description="C-REDIRECT / SC-REDIRECT-CANCEL-STATES / SC-REDIRECT-RELEASE-OVERLAP: cancel and release outcomes",
        ),
    ),
    description="G-REDIRECT / LRQ-REDIRECT / C-REDIRECT / SC-REDIRECT-CANCEL-STATES / SC-REDIRECT-RELEASE-OVERLAP",
)

REDIRECT_RECYCLE_GROUP = CoverGroupDef(
    "G-REDIRECT.recycle",
    (
        CoverPointDef(
            "recycle_event",
            {
                "partial_release_refill": Bin.values(RECYCLE_PARTIAL_REFILL),
                "full_pool_release_refill": Bin.values(RECYCLE_FULL_POOL_REFILL),
                "reused_slot_new_uid": Bin.values(RECYCLE_REUSED_SLOT_NEW_UID),
                "multi_round_all_slots": Bin.values(RECYCLE_MULTI_ROUND),
                "same_cycle_release_alloc_boundary": Bin.values(RECYCLE_SAME_CYCLE_BOUNDARY),
                "no_old_identity_residue": Bin.values(RECYCLE_NO_OLD_IDENTITY),
                "redirect_release_recycle": Bin.values(RECYCLE_REDIRECT_RELEASE),
            },
            description="C-RECYCLE / SC-RECYCLE-MULTI-ROUND: real refill delay, multi-round slot reuse, no old identity",
        ),
    ),
    description="G-REDIRECT / LRQ-RECYCLE / C-RECYCLE / SC-RECYCLE-MULTI-ROUND",
)

# ---------------------------------------------------------------------------
# G-SPECIAL / C-SPECIAL / LRQ-SPECIAL
# Transaction-snapshot groups sampled from independent ROB-head residency,
# selection-limit and specialModeRequest classification. Threshold 2048 and
# one-cycle output register remain inferred until waveform confirmation.
# ---------------------------------------------------------------------------

SPECIAL_MODE_GROUP = CoverGroupDef(
    "G-SPECIAL.mode",
    (
        CoverPointDef(
            "special_event",
            {
                "below_threshold_2047_not_set": Bin.values(SPECIAL_BELOW_2047),
                "entry_2048_set": Bin.values(SPECIAL_ENTRY_2048),
                "exit_head_moved": Bin.values(SPECIAL_EXIT_HEAD_MOVED),
                "exit_not_load": Bin.values(SPECIAL_EXIT_NOT_LOAD),
                "exit_redirect_flush": Bin.values(SPECIAL_EXIT_REDIRECT),
                "same_slot_refeedback_keeps_counter": Bin.values(SPECIAL_REFEEDBACK_KEEPS_COUNTER),
                "premature_head_move_no_entry": Bin.values(SPECIAL_PREMATURE_HEAD_MOVE),
                "premature_not_load_no_entry": Bin.values(SPECIAL_PREMATURE_NOT_LOAD),
                "premature_redirect_no_entry": Bin.values(SPECIAL_PREMATURE_REDIRECT),
                "former_latter_change_exit": Bin.values(SPECIAL_FORMER_LATTER_EXIT),
                "rob_head_wrap_exit": Bin.values(SPECIAL_ROB_HEAD_WRAP_EXIT),
            },
            description="C-SPECIAL / SC-SPECIAL-ENTRY-EXIT: entry threshold, exit conditions and counter-preservation controls",
        ),
    ),
    description="G-SPECIAL / LRQ-SPECIAL / C-SPECIAL / SC-SPECIAL-ENTRY-EXIT",
)

SPECIAL_CONTROL_GROUP = CoverGroupDef(
    "G-SPECIAL.control",
    (
        CoverPointDef(
            "special_control",
            {
                "ldwb_match_selected_in_special": Bin.values(SPECIAL_CTRL_LIMIT_LDWB_SELECTED),
                "non_ldwb_blocked_in_special": Bin.values(SPECIAL_CTRL_LIMIT_NON_LDWB_BLOCKED),
                "ldwb_progressed_next_selected": Bin.values(SPECIAL_CTRL_LIMIT_LDWB_PROGRESSED),
                "normal_selection_after_exit": Bin.values(SPECIAL_CTRL_LIMIT_NORMAL_AFTER_EXIT),
                "special_request_ctm_unblocked": Bin.values(SPECIAL_CTRL_REQ_CTM_UNBLOCKED),
                "normal_ctm_stays_blocked": Bin.values(SPECIAL_CTRL_REQ_NORMAL_CTM_BLOCKED),
                "special_request_ldwb_selected": Bin.values(SPECIAL_CTRL_REQ_LDWB_SELECTED),
                "normal_ctm_unlocked_by_hint": Bin.values(SPECIAL_CTRL_REQ_NORMAL_CTM_HINT_UNLOCKED),
            },
            description="C-SPECIAL / SC-SPECIAL-SELECTION-LIMIT / SC-SPECIAL-REQUEST-CTM: selection limit and specialModeRequest controls",
        ),
    ),
    description="G-SPECIAL / LRQ-SPECIAL / C-SPECIAL / SC-SPECIAL-SELECTION-LIMIT / SC-SPECIAL-REQUEST-CTM",
)

# ---------------------------------------------------------------------------
# G-IDLE / C-IDLE / LRQ-IDLE
# Transaction-snapshot groups sampled by the monitor for empty windows and
# negative-isolation windows.
# ---------------------------------------------------------------------------

IDLE_WINDOW_GROUP = CoverGroupDef(
    "G-IDLE.window",
    (
        CoverPointDef(
            "idle_window_class",
            {
                "empty_idle_window": Bin.values(IDLE_EMPTY_WINDOW),
                "negative_isolation_window": Bin.values(IDLE_NEGATIVE_WINDOW),
                "positive_pair_after_negative": Bin.values(IDLE_POSITIVE_PAIR),
            },
            description="C-IDLE / SC-IDLE-EMPTY / SC-IDLE-NEGATIVE-ISOLATION: window class",
        ),
        CoverPointDef(
            "idle_replay_valid",
            {
                "no_valid_in_negative_window": Bin.values(IDLE_VALID_NEGATIVE_ZERO),
                "valid_in_positive_pair": Bin.values(IDLE_VALID_POSITIVE_NONZERO),
            },
            description="C-IDLE / SC-IDLE-EMPTY / SC-IDLE-NEGATIVE-ISOLATION: replay valid expectation by window",
        ),
    ),
    crosses=(
        CrossDef(
            "idle_window_valid_consistency",
            ("idle_window_class", "idle_replay_valid"),
            include=(
                ("empty_idle_window", "no_valid_in_negative_window"),
                ("negative_isolation_window", "no_valid_in_negative_window"),
                ("positive_pair_after_negative", "valid_in_positive_pair"),
            ),
            illegal=(
                ("empty_idle_window", "valid_in_positive_pair"),
                ("negative_isolation_window", "valid_in_positive_pair"),
                ("positive_pair_after_negative", "no_valid_in_negative_window"),
            ),
            description="C-IDLE / SC-IDLE-EMPTY / SC-IDLE-NEGATIVE-ISOLATION: empty/negative windows must not produce valid",
        ),
    ),
    description="G-IDLE / LRQ-IDLE / C-IDLE / SC-IDLE-EMPTY / SC-IDLE-NEGATIVE-ISOLATION",
)

IDLE_NEGATIVE_GROUP = CoverGroupDef(
    "G-IDLE.negative",
    (
        CoverPointDef(
            "negative_input_class",
            {
                "wrong_id_hint": Bin.values(NEG_INPUT_WRONG_ID_HINT),
                "stale_history_hint": Bin.values(NEG_INPUT_STALE_HISTORY_HINT),
                "wrong_flag_pointer": Bin.values(NEG_INPUT_WRONG_FLAG_POINTER),
                "wrong_value_pointer": Bin.values(NEG_INPUT_WRONG_VALUE_POINTER),
                "invalid_lane_wakeup": Bin.values(NEG_INPUT_INVALID_LANE_WAKEUP),
                "disabled_payload": Bin.values(NEG_INPUT_DISABLED_PAYLOAD),
                "stale_feedback_released_slot": Bin.values(NEG_INPUT_STALE_FEEDBACK_RELEASED),
                "valid0_enq_switch": Bin.values(NEG_INPUT_VALID0_ENQ_SWITCH),
            },
            description="C-IDLE / SC-IDLE-NEGATIVE-ISOLATION: negative input classes that must not unlock or pollute",
        ),
        CoverPointDef(
            "isolation_outcome",
            {
                "target_stays_blocked": Bin.values(ISOLATION_TARGET_BLOCKED),
                "released_slot_stays_quiet": Bin.values(ISOLATION_RELEASED_SLOT_QUIET),
                "no_fake_replay_valid": Bin.values(ISOLATION_NO_FAKE_VALID),
                "occupancy_unchanged": Bin.values(ISOLATION_OCCUPANCY_UNCHANGED),
                "legal_unlock_completes": Bin.values(ISOLATION_LEGAL_UNLOCK_COMPLETES),
            },
            description="C-IDLE / SC-IDLE-NEGATIVE-ISOLATION: observed isolation outcome and legal unlock cleanup",
        ),
    ),
    description="G-IDLE / LRQ-IDLE / C-IDLE / SC-IDLE-NEGATIVE-ISOLATION",
)

# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False, local sampling only)
# Proves coverage runtime sampling/illegal detection without contributing
# formal functional coverage.
# ---------------------------------------------------------------------------

AUX_SELFTEST_GROUP = CoverGroupDef(
    "AUX-SELFTEST",
    (
        CoverPointDef(
            "kind",
            {"scalar": Bin.values(0), "vector": Bin.values(1)},
            description="AUX-SELFTEST: local sampling of scalar/vector classification",
        ),
        CoverPointDef(
            "mask",
            {"generated": Bin.values(0), "preserved": Bin.values(1)},
            description="AUX-SELFTEST: local sampling of mask provenance",
        ),
        CoverPointDef(
            "illegal_probe",
            {"legal": Bin.values(0)},
            description="AUX-SELFTEST: legal value for local assertion",
        ),
    ),
    crosses=(
        CrossDef(
            "kind_mask",
            ("kind", "mask"),
            include=(("scalar", "generated"), ("vector", "preserved")),
            illegal=(("scalar", "preserved"), ("vector", "generated")),
            description="AUX-SELFTEST: local cross and illegal-bin detection",
        ),
    ),
    description="AUX-SELFTEST: capture=False local sampling/assertion group (not formal coverage)",
)

# ---------------------------------------------------------------------------
# Formal group registry and traceability metadata
# ---------------------------------------------------------------------------

FORMAL_GROUP_DEFS = {
    "lqr.reset": RESET_GROUP,
    "lqr.status": STATUS_GROUP,
    "lqr.admit.alloc": ADMIT_ALLOC_GROUP,
    "lqr.admit.owner": ADMIT_OWNER_GROUP,
    "lqr.select.order": SELECT_ORDER_GROUP,
    "lqr.select.control": SELECT_CONTROL_GROUP,
    "lqr.cause.code": CAUSE_CODE_GROUP,
    "lqr.cause.unlock": CAUSE_UNLOCK_GROUP,
    "lqr.cause.negative": CAUSE_NEGATIVE_GROUP,
    "lqr.payload": PAYLOAD_GROUP,
    "lqr.redirect.cancel": REDIRECT_CANCEL_GROUP,
    "lqr.redirect.recycle": REDIRECT_RECYCLE_GROUP,
    "lqr.special.mode": SPECIAL_MODE_GROUP,
    "lqr.special.control": SPECIAL_CONTROL_GROUP,
    "lqr.idle.window": IDLE_WINDOW_GROUP,
    "lqr.idle.negative": IDLE_NEGATIVE_GROUP,
}

SIGNAL_GROUP_NAMES = ("lqr.reset", "lqr.status")
TRANSACTION_GROUP_NAMES = tuple(
    name for name in FORMAL_GROUP_DEFS if name not in SIGNAL_GROUP_NAMES
)

EXPECTED_REQUIREMENTS = (
    "LRQ-RESET", "LRQ-CAPACITY", "LRQ-ALLOC", "LRQ-OWNER", "LRQ-BANK",
    "LRQ-ORDER", "LRQ-HOLD", "LRQ-COOLDOWN", "LRQ-CAUSE-MA", "LRQ-CAUSE-FF",
    "LRQ-CAUSE-TM", "LRQ-CAUSE-DM", "LRQ-CAUSE-OTHER", "LRQ-PAYLOAD",
    "LRQ-REDIRECT", "LRQ-RECYCLE", "LRQ-SPECIAL", "LRQ-STATUS", "LRQ-IDLE",
)

EXPECTED_CHECKPOINTS = (
    "C-RESET", "C-CAPACITY", "C-ALLOC", "C-OWNER", "C-BANK", "C-ORDER",
    "C-HOLD", "C-COOLDOWN", "C-CAUSE-MA", "C-CAUSE-FF", "C-CAUSE-TM",
    "C-CAUSE-DM", "C-CAUSE-OTHER", "C-PAYLOAD", "C-REDIRECT", "C-RECYCLE",
    "C-SPECIAL", "C-STATUS", "C-IDLE",
)

EXPECTED_ACTIVE_SCENARIOS = (
    "SC-RESET-IDLE", "SC-RESET-OUTSTANDING", "SC-CAPACITY-FULL36",
    "SC-ALLOC-SPARSE", "SC-ALLOC-CONTIG-REFILL", "SC-OWNER-LIFECYCLE",
    "SC-OWNER-REFEEDBACK-AGE", "SC-BANK-MOD3-ALL36",
    "SC-BANK-PARALLEL-3LANE", "SC-ORDER-GROUP-PRIORITY", "SC-ORDER-WINDOW",
    "SC-ORDER-AGE-FIRST-ALLOC", "SC-HOLD-BACKPRESSURE-STABLE",
    "SC-HOLD-SEND-AND-RELOAD", "SC-COOLDOWN-THRESHOLD",
    "SC-CAUSE-MA-STORE-READY", "SC-CAUSE-MA-WAKEUP", "SC-CAUSE-FF-ENQ-FAST",
    "SC-CAUSE-FF-RESIDENT", "SC-CAUSE-TM-HINT-SLOW",
    "SC-CAUSE-TM-FAST-AND-SPECIALREQ", "SC-CAUSE-DM-REFILL",
    "SC-CAUSE-DM-L2HINT", "SC-CAUSE-DM-NONMSHR", "SC-CAUSE-DIRECT",
    "SC-CAUSE-RAR-RAW", "SC-CAUSE-SMF", "SC-CAUSE-UNCACHE",
    "SC-PAYLOAD-SCALAR", "SC-PAYLOAD-VECTOR", "SC-PAYLOAD-ENTRANCE-FLAGS",
    "SC-REDIRECT-CANCEL-STATES", "SC-REDIRECT-RELEASE-OVERLAP",
    "SC-RECYCLE-MULTI-ROUND", "SC-SPECIAL-ENTRY-EXIT",
    "SC-SPECIAL-SELECTION-LIMIT", "SC-SPECIAL-REQUEST-CTM",
    "SC-STATUS-PERF", "SC-STATUS-CREDIT", "SC-STATUS-OCCUPANCY",
    "SC-IDLE-EMPTY", "SC-IDLE-NEGATIVE-ISOLATION",
)

GROUP_TRACEABILITY = {
    "lqr.reset": {
        "behavior_group": "G-RESET",
        "requirements": ["LRQ-RESET"],
        "checkpoints": ["C-RESET"],
        "scenarios": ["SC-RESET-IDLE", "SC-RESET-OUTSTANDING"],
        "observation": "reset, replay_0..2_valid, lqFull, replayAllocate, specialMode pins",
        "sampling_mode": "signal",
        "sampling_entry": "build_signal_coverage_execution",
        "sampling_phase": "RisingEdge(clock), every cycle including reset asserted/released",
        "comparison": "checker independent reset/ownership ledger; bins are observation only",
    },
    "lqr.status": {
        "behavior_group": "G-STATUS",
        "requirements": ["LRQ-STATUS"],
        "checkpoints": ["C-STATUS"],
        "scenarios": ["SC-STATUS-PERF", "SC-STATUS-CREDIT", "SC-STATUS-OCCUPANCY"],
        "observation": "lqFull, replayAllocate, perf_0..12_value, creditUpdate_* pins",
        "sampling_mode": "signal",
        "sampling_entry": "build_signal_coverage_execution",
        "sampling_phase": "RisingEdge(clock), every cycle",
        "comparison": "checker independent event/credit/occupancy ledger; bins are observation only",
    },
    "lqr.admit.alloc": {
        "behavior_group": "G-ADMIT",
        "requirements": ["LRQ-CAPACITY", "LRQ-ALLOC"],
        "checkpoints": ["C-CAPACITY", "C-ALLOC"],
        "scenarios": ["SC-CAPACITY-FULL36", "SC-ALLOC-SPARSE", "SC-ALLOC-CONTIG-REFILL"],
        "observation": "alloc lane pattern, allocIndex band, rank/refill outcome, capacity state",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_admit_alloc",
        "sampling_phase": "same-cycle allocIndex snapshot and post-edge ownership update",
        "comparison": "independent slot/capacity ledger in model/checker",
    },
    "lqr.admit.owner": {
        "behavior_group": "G-ADMIT",
        "requirements": ["LRQ-OWNER"],
        "checkpoints": ["C-OWNER"],
        "scenarios": ["SC-OWNER-LIFECYCLE", "SC-OWNER-REFEEDBACK-AGE"],
        "observation": "first enqueue, handshake without release, refeedback, completion release, age keep",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_admit_owner",
        "sampling_phase": "enqueue/feedback edge and replay fire edge",
        "comparison": "independent UID/slot ownership ledger in model/checker",
    },
    "lqr.select.order": {
        "behavior_group": "G-SELECT",
        "requirements": ["LRQ-BANK", "LRQ-ORDER"],
        "checkpoints": ["C-BANK", "C-ORDER"],
        "scenarios": ["SC-BANK-MOD3-ALL36", "SC-BANK-PARALLEL-3LANE", "SC-ORDER-GROUP-PRIORITY", "SC-ORDER-WINDOW", "SC-ORDER-AGE-FIRST-ALLOC"],
        "observation": "selected lane/slot, bank relation, parallel activity, priority, window, age order",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_select_order",
        "sampling_phase": "s0 selection observation and replay handshake edge",
        "comparison": "independent priority/age/ring-window model in model/checker",
    },
    "lqr.select.control": {
        "behavior_group": "G-SELECT",
        "requirements": ["LRQ-HOLD", "LRQ-COOLDOWN"],
        "checkpoints": ["C-HOLD", "C-COOLDOWN"],
        "scenarios": ["SC-HOLD-BACKPRESSURE-STABLE", "SC-HOLD-SEND-AND-RELOAD", "SC-COOLDOWN-THRESHOLD"],
        "observation": "s1 hold/reload/cancel state and coldCounter boundary state",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_select_control",
        "sampling_phase": "backpressure/handshake/redirect cycles",
        "comparison": "independent handshake/UID and cooldown history in model/checker",
    },
    "lqr.cause.code": {
        "behavior_group": "G-CAUSE",
        "requirements": ["LRQ-CAUSE-MA", "LRQ-CAUSE-FF", "LRQ-CAUSE-TM", "LRQ-CAUSE-DM", "LRQ-CAUSE-OTHER"],
        "checkpoints": ["C-CAUSE-MA", "C-CAUSE-FF", "C-CAUSE-TM", "C-CAUSE-DM", "C-CAUSE-OTHER"],
        "scenarios": ["SC-CAUSE-DIRECT", "SC-CAUSE-RAR-RAW", "SC-CAUSE-SMF", "SC-CAUSE-UNCACHE", "SC-CAUSE-MA-STORE-READY", "SC-CAUSE-FF-ENQ-FAST", "SC-CAUSE-TM-HINT-SLOW", "SC-CAUSE-DM-REFILL"],
        "observation": "legal single-hot cause code 0..11 on enq",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_cause_code",
        "sampling_phase": "enq acceptance edge",
        "comparison": "independent cause decode/dependency model in model/checker",
    },
    "lqr.cause.unlock": {
        "behavior_group": "G-CAUSE",
        "requirements": ["LRQ-CAUSE-MA", "LRQ-CAUSE-FF", "LRQ-CAUSE-TM", "LRQ-CAUSE-DM", "LRQ-CAUSE-OTHER"],
        "checkpoints": ["C-CAUSE-MA", "C-CAUSE-FF", "C-CAUSE-TM", "C-CAUSE-DM", "C-CAUSE-OTHER"],
        "scenarios": ["SC-CAUSE-MA-STORE-READY", "SC-CAUSE-MA-WAKEUP", "SC-CAUSE-FF-ENQ-FAST", "SC-CAUSE-FF-RESIDENT", "SC-CAUSE-TM-HINT-SLOW", "SC-CAUSE-TM-FAST-AND-SPECIALREQ", "SC-CAUSE-DM-REFILL", "SC-CAUSE-DM-L2HINT", "SC-CAUSE-DIRECT", "SC-CAUSE-RAR-RAW", "SC-CAUSE-SMF", "SC-CAUSE-UNCACHE"],
        "observation": "positive unlock path classified from independent dependency history",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_cause_unlock",
        "sampling_phase": "first cycle after legal unlock condition and local delay",
        "comparison": "independent store/TLB/MSHR/L2/uncache dependency model in model/checker",
    },
    "lqr.cause.negative": {
        "behavior_group": "G-CAUSE",
        "requirements": ["LRQ-CAUSE-MA", "LRQ-CAUSE-FF", "LRQ-CAUSE-TM", "LRQ-CAUSE-DM", "LRQ-CAUSE-OTHER"],
        "checkpoints": ["C-CAUSE-MA", "C-CAUSE-FF", "C-CAUSE-TM", "C-CAUSE-DM", "C-CAUSE-OTHER"],
        "scenarios": ["SC-CAUSE-MA-STORE-READY", "SC-CAUSE-MA-WAKEUP", "SC-CAUSE-FF-ENQ-FAST", "SC-CAUSE-FF-RESIDENT", "SC-CAUSE-TM-HINT-SLOW", "SC-CAUSE-DM-REFILL", "SC-CAUSE-DM-L2HINT", "SC-CAUSE-DM-NONMSHR", "SC-CAUSE-RAR-RAW", "SC-CAUSE-SMF", "SC-CAUSE-UNCACHE"],
        "observation": "negative control class and blocking outcome window",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_cause_negative",
        "sampling_phase": "full local-delay/history window after negative input",
        "comparison": "independent negative-control ledger in model/checker",
    },
    "lqr.payload": {
        "behavior_group": "G-PAYLOAD",
        "requirements": ["LRQ-PAYLOAD"],
        "checkpoints": ["C-PAYLOAD"],
        "scenarios": ["SC-PAYLOAD-SCALAR", "SC-PAYLOAD-VECTOR", "SC-PAYLOAD-ENTRANCE-FLAGS"],
        "observation": "all exported replay payload fields at fire edge",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_payload",
        "sampling_phase": "replay valid && ready rising edge after field-by-field comparison",
        "comparison": "independent saved enq record and derivation rules in model/checker",
    },
    "lqr.redirect.cancel": {
        "behavior_group": "G-REDIRECT",
        "requirements": ["LRQ-REDIRECT"],
        "checkpoints": ["C-REDIRECT"],
        "scenarios": ["SC-REDIRECT-CANCEL-STATES", "SC-REDIRECT-RELEASE-OVERLAP"],
        "observation": "in-flight state/RobPtr form and cancel outcome",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_redirect_cancel",
        "sampling_phase": "redirect cycle and subsequent bounded window",
        "comparison": "independent RobPtr needFlush and release-once ledger in model/checker",
    },
    "lqr.redirect.recycle": {
        "behavior_group": "G-REDIRECT",
        "requirements": ["LRQ-RECYCLE"],
        "checkpoints": ["C-RECYCLE"],
        "scenarios": ["SC-RECYCLE-MULTI-ROUND"],
        "observation": "refill/reuse/multi-round recycle events and identity freshness",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_redirect_recycle",
        "sampling_phase": "post-release refill window and new UID completion",
        "comparison": "independent pool/window/UID reuse ledger in model/checker",
    },
    "lqr.special.mode": {
        "behavior_group": "G-SPECIAL",
        "requirements": ["LRQ-SPECIAL"],
        "checkpoints": ["C-SPECIAL"],
        "scenarios": ["SC-SPECIAL-ENTRY-EXIT"],
        "observation": "specialMode entry/exit/threshold-preservation events",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_special_mode",
        "sampling_phase": "ROB-head residency boundary and exit cycles",
        "comparison": "independent residency counter model in model/checker",
    },
    "lqr.special.control": {
        "behavior_group": "G-SPECIAL",
        "requirements": ["LRQ-SPECIAL"],
        "checkpoints": ["C-SPECIAL"],
        "scenarios": ["SC-SPECIAL-SELECTION-LIMIT", "SC-SPECIAL-REQUEST-CTM"],
        "observation": "selection-limit and specialModeRequest C_TM outcomes",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_special_control",
        "sampling_phase": "selection observation and C_TM enqueue/hint window",
        "comparison": "independent specialMode selection/request model in model/checker",
    },
    "lqr.idle.window": {
        "behavior_group": "G-IDLE",
        "requirements": ["LRQ-IDLE"],
        "checkpoints": ["C-IDLE"],
        "scenarios": ["SC-IDLE-EMPTY", "SC-IDLE-NEGATIVE-ISOLATION"],
        "observation": "window class and replay valid presence",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_idle_window",
        "sampling_phase": "bounded empty/negative/positive-pair observation window",
        "comparison": "independent empty/negative isolation ledger in model/checker",
    },
    "lqr.idle.negative": {
        "behavior_group": "G-IDLE",
        "requirements": ["LRQ-IDLE"],
        "checkpoints": ["C-IDLE"],
        "scenarios": ["SC-IDLE-NEGATIVE-ISOLATION"],
        "observation": "negative input class and isolation outcome",
        "sampling_mode": "transaction",
        "sampling_entry": "sample_idle_negative",
        "sampling_phase": "after full local-delay/history window and legal cleanup",
        "comparison": "independent negative isolation ledger in model/checker",
    },
}

REQUIRED_FIELDS = {
    "lqr.admit.alloc": ("alloc_lane_pattern", "alloc_slot_band", "alloc_outcome", "capacity_state"),
    "lqr.admit.owner": ("owner_lifecycle_event",),
    "lqr.select.order": ("selected_lane", "bank_mapping", "parallel_activity", "priority_group", "window_relation", "age_order"),
    "lqr.select.control": ("event_domain", "hold_state", "cooldown_state"),
    "lqr.cause.code": ("cause_code",),
    "lqr.cause.unlock": ("unlock_path",),
    "lqr.cause.negative": ("negative_control", "blocking_outcome"),
    "lqr.payload": (
        "data_kind", "instr_type", "scalar_size_class", "scalar_mask_derivation",
        "vector_aligned_type_class", "mask_source", "exception_vec_cleared",
        "entrance_value", "forward_d_channel", "uncache_replay", "nc_replay",
        "uop_subset_preserved", "vaddr_fullva_derived", "mshr_id_preserved",
        "replay_queue_idx_matches_slot",
    ),
    "lqr.redirect.cancel": ("redirect_state", "cancel_outcome"),
    "lqr.redirect.recycle": ("recycle_event",),
    "lqr.special.mode": ("special_event",),
    "lqr.special.control": ("special_control",),
    "lqr.idle.window": ("idle_window_class", "idle_replay_valid"),
    "lqr.idle.negative": ("negative_input_class", "isolation_outcome"),
}

# ---------------------------------------------------------------------------
# Sampling adapters
# ---------------------------------------------------------------------------

def reset_fields_from_dut(dut):
    """Return the real reset-group pin mapping for bind()."""
    return {
        "reset": dut.reset,
        "replay_valid_0": dut.io_replay_0_valid,
        "replay_valid_1": dut.io_replay_1_valid,
        "replay_valid_2": dut.io_replay_2_valid,
        "lq_full": dut.io_lqFull,
        "replay_allocate": dut.io_replayAllocate,
        "special_mode": dut.io_specialMode,
    }


def status_fields_from_dut(dut):
    """Return the real status-group pin mapping for bind()."""
    fields = {
        "lq_full": dut.io_lqFull,
        "replay_allocate": dut.io_replayAllocate,
        "credit_returned": dut.io_creditUpdate_returned,
        "credit_snapshot_valid": dut.io_creditUpdate_snapshot_valid,
        "credit_snapshot_bits": dut.io_creditUpdate_snapshot_bits,
        "credit_borrow_allowed": dut.io_creditUpdate_borrowAllowed,
    }
    for index in range(13):
        fields[f"perf_{index}"] = getattr(dut, f"io_perf_{index}_value")
    return fields


def build_reset_coverage_group(dut, clock):
    """Instantiate and bind the formal reset group to real DUT pins."""
    group = RESET_GROUP.instantiate("lqr.reset")
    group.bind(
        trigger=RisingEdge(clock),
        fields=reset_fields_from_dut(dut),
        strategy="auto",
    )
    return group


def build_status_coverage_group(dut, clock):
    """Instantiate and bind the formal status group to real DUT pins."""
    group = STATUS_GROUP.instantiate("lqr.status")
    group.bind(
        trigger=RisingEdge(clock),
        fields=status_fields_from_dut(dut),
        strategy="auto",
    )
    return group


def build_signal_coverage_execution(backend, clock, dut, groups=("lqr.reset", "lqr.status")):
    """Build an Execution carrying the selected signal-bound formal groups."""
    selected = []
    if "lqr.reset" in groups:
        selected.append(build_reset_coverage_group(dut, clock))
    if "lqr.status" in groups:
        selected.append(build_status_coverage_group(dut, clock))
    unknown = [name for name in groups if name not in SIGNAL_GROUP_NAMES]
    if unknown:
        raise KeyError(f"not signal-bound coverage groups: {unknown!r}")
    return Execution(backend, coverage=selected)


def instantiate_transaction_groups(capture=True):
    """Instantiate all formal transaction-snapshot groups by instance name.

    Formal runtime uses capture=True (default). Selftests may pass
    capture=False for local sampling while managed formal sampling is paused.
    """
    return {
        name: FORMAL_GROUP_DEFS[name].instantiate(name, capture=capture)
        for name in TRANSACTION_GROUP_NAMES
    }


def instantiate_auxiliary_groups():
    """Instantiate auxiliary groups with capture=False for local self-checks."""
    return {
        "lqr.aux.selftest": AUX_SELFTEST_GROUP.instantiate(
            "lqr.aux.selftest", capture=False
        )
    }


def _normalized_snapshot(group_name, snapshot):
    required = REQUIRED_FIELDS[group_name]
    if not isinstance(snapshot, Mapping):
        raise TypeError(f"{group_name} snapshot must be a mapping")
    missing = [field for field in required if field not in snapshot]
    if missing:
        raise KeyError(f"{group_name} snapshot missing fields: {missing!r}")
    return {
        field: int(snapshot[field]) if isinstance(snapshot[field], bool) else snapshot[field]
        for field in required
    }


def _sample(group, group_name, snapshot):
    return group.sample(_normalized_snapshot(group_name, snapshot))


def sample_admit_alloc(group, snapshot):
    return _sample(group, "lqr.admit.alloc", snapshot)


def sample_admit_owner(group, snapshot):
    return _sample(group, "lqr.admit.owner", snapshot)


def sample_select_order(group, snapshot):
    return _sample(group, "lqr.select.order", snapshot)


def sample_select_control(group, snapshot):
    return _sample(group, "lqr.select.control", snapshot)


def sample_cause_code(group, snapshot):
    return _sample(group, "lqr.cause.code", snapshot)


def sample_cause_unlock(group, snapshot):
    return _sample(group, "lqr.cause.unlock", snapshot)


def sample_cause_negative(group, snapshot):
    return _sample(group, "lqr.cause.negative", snapshot)


def sample_payload(group, snapshot):
    return _sample(group, "lqr.payload", snapshot)


def sample_redirect_cancel(group, snapshot):
    return _sample(group, "lqr.redirect.cancel", snapshot)


def sample_redirect_recycle(group, snapshot):
    return _sample(group, "lqr.redirect.recycle", snapshot)


def sample_special_mode(group, snapshot):
    return _sample(group, "lqr.special.mode", snapshot)


def sample_special_control(group, snapshot):
    return _sample(group, "lqr.special.control", snapshot)


def sample_idle_window(group, snapshot):
    return _sample(group, "lqr.idle.window", snapshot)


def sample_idle_negative(group, snapshot):
    return _sample(group, "lqr.idle.negative", snapshot)


# ---------------------------------------------------------------------------
# Traceability and auxiliary self-check helpers
# ---------------------------------------------------------------------------

def _definition_text(definition):
    parts = [definition.description]
    for point in definition.points:
        parts.append(point.description)
    for cross in definition.crosses:
        parts.append(cross.description)
    return "\n".join(part for part in parts if part)


def validate_traceability():
    """Mechanically check group/checkpoint/requirement/scenario linkage.

    Passing this only proves the coverage document is internally linked; it is
    not a functional or hardware pass.
    """
    if set(GROUP_TRACEABILITY) != set(FORMAL_GROUP_DEFS):
        raise AssertionError(
            f"traceability keys mismatch: {sorted(set(GROUP_TRACEABILITY) ^ set(FORMAL_GROUP_DEFS))!r}"
        )
    text = "\n".join(_definition_text(defn) for defn in FORMAL_GROUP_DEFS.values())
    missing_checkpoints = [cid for cid in EXPECTED_CHECKPOINTS if cid not in text]
    missing_requirements = [rid for rid in EXPECTED_REQUIREMENTS if rid not in text]
    missing_scenarios = [sid for sid in EXPECTED_ACTIVE_SCENARIOS if sid not in text]
    if missing_checkpoints or missing_requirements or missing_scenarios:
        raise AssertionError(
            "traceability gaps: "
            f"checkpoints={missing_checkpoints!r} "
            f"requirements={missing_requirements!r} "
            f"scenarios={missing_scenarios!r}"
        )
    for name, meta in GROUP_TRACEABILITY.items():
        entry = meta["sampling_entry"]
        if not callable(globals().get(entry)):
            raise AssertionError(f"group {name} sampling entry {entry!r} is missing")
        for cid in meta["checkpoints"]:
            if cid not in EXPECTED_CHECKPOINTS:
                raise AssertionError(f"group {name} has unknown checkpoint {cid!r}")
        for rid in meta["requirements"]:
            if rid not in EXPECTED_REQUIREMENTS:
                raise AssertionError(f"group {name} has unknown requirement {rid!r}")
    return {
        "formal_groups": len(FORMAL_GROUP_DEFS),
        "signal_groups": len(SIGNAL_GROUP_NAMES),
        "transaction_groups": len(TRANSACTION_GROUP_NAMES),
        "requirements": len(EXPECTED_REQUIREMENTS),
        "checkpoints": len(EXPECTED_CHECKPOINTS),
        "active_scenarios": len(EXPECTED_ACTIVE_SCENARIOS),
    }


def selftest_auxiliary_sampling():
    """Local capture=False sampling check for the auxiliary group.

    This validates the coverage runtime wiring only; it is not DUT credit.
    """
    groups = instantiate_auxiliary_groups()
    group = groups["lqr.aux.selftest"]
    group.sample({"kind": 0, "mask": 0, "illegal_probe": 0})
    group.sample({"kind": 1, "mask": 1, "illegal_probe": 0})
    report = group.report()
    if report["samples"] != 2 or report["coverage"] != 100.0:
        raise AssertionError(
            f"auxiliary sampling mismatch: samples={report['samples']} coverage={report['coverage']}"
        )
    illegal_raised = False
    try:
        group.sample({"kind": 0, "mask": 1, "illegal_probe": 0})
    except Exception:
        illegal_raised = True
    if not illegal_raised:
        raise AssertionError("auxiliary illegal cross combination was not rejected")
    return {
        "samples": report["samples"],
        "coverage": report["coverage"],
        "illegal_raised": illegal_raised,
    }
