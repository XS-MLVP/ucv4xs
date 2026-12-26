"""Functional coverage model and real-snapshot sampling interface for LoadQueueRAR.

This module is the single source of functional coverage definitions for the
registered LoadQueueRAR Toffee UT project. It is written against the 12
behavior_groups, 27 checkpoints and 27 scenarios declared in
`docs/spec/design/LoadQueueRAR.md` and
`docs/spec/verification/LoadQueueRAR.md`.

Design constraints:

* Every formal coverage group maps 1:1 to a declared behavior group
  (G-RESET ... G-PERF); every coverage point maps 1:1 to a declared
  checkpoint ID (C-...); the checkpoint ID is preserved in the point
  `description` for batch traceability checks.
* Bins describe observable outcome classes (normal accept, capacity nack,
  non-allocating query, nuke hit/clean, cancel/release/revoke, reset/warmup,
  perf events). They are sampled only from values captured from the real DUT
  exported ports by `capture_snapshot` or from an immutable monitor snapshot
  built from those ports.
* Coverage bins are not correctness evidence: a reached bin still requires the
  independent oracle comparison performed by the checker/monitor path.
* No internal DUT state (allocated, enqIndex, FreeList bitmap, CAM data_i) is
  read here; only the exported ports listed in `RAW_OUTPUT_PORTS` and
  `RAW_INPUT_PORTS` are observed.

Traceability summary (group -> requirement -> checkpoints -> scenarios):

  G-RESET    RAR-RESET    C-RESET-POOL, C-RESET-WARMUP
             S-RESET-POOL, S-RESET-WARMUP
  G-ALLOC    RAR-ALLOC    C-ALLOC-NEED, C-ALLOC-READY, C-ALLOC-WRITE
             S-ALLOC-NEED, S-ALLOC-READY, S-ALLOC-WRITE
  G-NUKE     RAR-NUKE     C-NUKE-RESP, C-NUKE-MATCH, C-NUKE-DC
             S-NUKE-RESP, S-NUKE-MATCH, S-NUKE-DC
  G-HASH     RAR-HASH     C-HASH-ENCODE, C-HASH-COLLISION
             S-HASH-ENCODE, S-HASH-COLLISION
  G-RELEASE  RAR-RELEASE  C-RELEASE-EXISTING, C-RELEASE-INIT
             S-RELEASE-EXISTING, S-RELEASE-INIT
  G-AGE      RAR-AGE      C-AGE-ROB, C-AGE-LQ
             S-AGE-ROB, S-AGE-LQ
  G-DRAIN    RAR-DRAIN    C-DRAIN-LDWBP, C-DRAIN-REDIRECT, C-DRAIN-REUSE
             S-DRAIN-LDWBP, S-DRAIN-REDIRECT, S-DRAIN-REUSE
  G-REVOKE   RAR-REVOKE   C-REVOKE-HIST, C-REVOKE-NOOP
             S-REVOKE-HIST, S-REVOKE-NOOP
  G-CAPACITY RAR-CAPACITY C-CAP-LQFULL, C-CAP-READY
             S-CAP-LQFULL, S-CAP-READY
  G-RACE     RAR-RACE     C-RACE-SAMECYCLE, C-RACE-REUSE
             S-RACE-SAMECYCLE, S-RACE-REUSE
  G-IDLE     RAR-IDLE     C-IDLE-HOLD, C-IDLE-WARMUP
             S-IDLE-HOLD, S-IDLE-WARMUP
  G-PERF     RAR-PERF     C-PERF-0, C-PERF-1
             S-PERF-0, S-PERF-1
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


# ---------------------------------------------------------------------------
# Real exported port names of DUTLoadQueueRAR (see dut/LoadQueueRAR/__init__.py
# and LoadQueueRAR/LoadQueueRAR.sv:46-103). Only these ports are observed.
# ---------------------------------------------------------------------------

RAW_OUTPUT_PORTS: tuple[str, ...] = (
    "io_query_0_req_ready",
    "io_query_1_req_ready",
    "io_query_2_req_ready",
    "io_query_0_resp_valid",
    "io_query_1_resp_valid",
    "io_query_2_resp_valid",
    "io_query_0_resp_bits_nuke",
    "io_query_1_resp_bits_nuke",
    "io_query_2_resp_bits_nuke",
    "io_lqFull",
    "io_perf_0_value",
    "io_perf_1_value",
)

RAW_INPUT_PORTS: tuple[str, ...] = (
    "reset",
    "io_redirect_valid",
    "io_redirect_bits_level",
    "io_redirect_bits_robIdx_flag",
    "io_redirect_bits_robIdx_value",
    "io_redirect_bits_robIdx_isFormer",
    "io_query_0_req_valid",
    "io_query_1_req_valid",
    "io_query_2_req_valid",
    "io_query_0_req_bits_robIdx_flag",
    "io_query_0_req_bits_robIdx_value",
    "io_query_0_req_bits_robIdx_isFormer",
    "io_query_0_req_bits_paddr",
    "io_query_0_req_bits_lqIdx_flag",
    "io_query_0_req_bits_lqIdx_value",
    "io_query_0_req_bits_dataValid",
    "io_query_0_req_bits_nc",
    "io_query_1_req_bits_robIdx_flag",
    "io_query_1_req_bits_robIdx_value",
    "io_query_1_req_bits_robIdx_isFormer",
    "io_query_1_req_bits_paddr",
    "io_query_1_req_bits_lqIdx_flag",
    "io_query_1_req_bits_lqIdx_value",
    "io_query_1_req_bits_dataValid",
    "io_query_1_req_bits_nc",
    "io_query_2_req_bits_robIdx_flag",
    "io_query_2_req_bits_robIdx_value",
    "io_query_2_req_bits_robIdx_isFormer",
    "io_query_2_req_bits_paddr",
    "io_query_2_req_bits_lqIdx_flag",
    "io_query_2_req_bits_lqIdx_value",
    "io_query_2_req_bits_dataValid",
    "io_query_2_req_bits_nc",
    "io_query_0_revokeLastCycle",
    "io_query_0_revokeLastLastCycle",
    "io_query_1_revokeLastCycle",
    "io_query_1_revokeLastLastCycle",
    "io_query_2_revokeLastCycle",
    "io_query_2_revokeLastLastCycle",
    "io_release_valid",
    "io_release_bits_paddr",
    "io_ldWbPtr_flag",
    "io_ldWbPtr_value",
)


# ---------------------------------------------------------------------------
# Traceability tables (literal IDs keep static and runtime reconciliation
# against the design/verification contracts unambiguous).
# ---------------------------------------------------------------------------

BEHAVIOR_GROUP_REQUIREMENT: dict[str, str] = {
    "G-RESET": "RAR-RESET",
    "G-ALLOC": "RAR-ALLOC",
    "G-NUKE": "RAR-NUKE",
    "G-HASH": "RAR-HASH",
    "G-RELEASE": "RAR-RELEASE",
    "G-AGE": "RAR-AGE",
    "G-DRAIN": "RAR-DRAIN",
    "G-REVOKE": "RAR-REVOKE",
    "G-CAPACITY": "RAR-CAPACITY",
    "G-RACE": "RAR-RACE",
    "G-IDLE": "RAR-IDLE",
    "G-PERF": "RAR-PERF",
}

CHECKPOINT_TO_GROUP: dict[str, str] = {
    "C-RESET-POOL": "G-RESET",
    "C-RESET-WARMUP": "G-RESET",
    "C-ALLOC-NEED": "G-ALLOC",
    "C-ALLOC-READY": "G-ALLOC",
    "C-ALLOC-WRITE": "G-ALLOC",
    "C-NUKE-RESP": "G-NUKE",
    "C-NUKE-MATCH": "G-NUKE",
    "C-NUKE-DC": "G-NUKE",
    "C-HASH-ENCODE": "G-HASH",
    "C-HASH-COLLISION": "G-HASH",
    "C-RELEASE-EXISTING": "G-RELEASE",
    "C-RELEASE-INIT": "G-RELEASE",
    "C-AGE-ROB": "G-AGE",
    "C-AGE-LQ": "G-AGE",
    "C-DRAIN-LDWBP": "G-DRAIN",
    "C-DRAIN-REDIRECT": "G-DRAIN",
    "C-DRAIN-REUSE": "G-DRAIN",
    "C-REVOKE-HIST": "G-REVOKE",
    "C-REVOKE-NOOP": "G-REVOKE",
    "C-CAP-LQFULL": "G-CAPACITY",
    "C-CAP-READY": "G-CAPACITY",
    "C-RACE-SAMECYCLE": "G-RACE",
    "C-RACE-REUSE": "G-RACE",
    "C-IDLE-HOLD": "G-IDLE",
    "C-IDLE-WARMUP": "G-IDLE",
    "C-PERF-0": "G-PERF",
    "C-PERF-1": "G-PERF",
}

SCENARIO_TO_CHECKPOINT: dict[str, str] = {
    "S-RESET-POOL": "C-RESET-POOL",
    "S-RESET-WARMUP": "C-RESET-WARMUP",
    "S-ALLOC-NEED": "C-ALLOC-NEED",
    "S-ALLOC-READY": "C-ALLOC-READY",
    "S-ALLOC-WRITE": "C-ALLOC-WRITE",
    "S-NUKE-RESP": "C-NUKE-RESP",
    "S-NUKE-MATCH": "C-NUKE-MATCH",
    "S-NUKE-DC": "C-NUKE-DC",
    "S-HASH-ENCODE": "C-HASH-ENCODE",
    "S-HASH-COLLISION": "C-HASH-COLLISION",
    "S-RELEASE-EXISTING": "C-RELEASE-EXISTING",
    "S-RELEASE-INIT": "C-RELEASE-INIT",
    "S-AGE-ROB": "C-AGE-ROB",
    "S-AGE-LQ": "C-AGE-LQ",
    "S-DRAIN-LDWBP": "C-DRAIN-LDWBP",
    "S-DRAIN-REDIRECT": "C-DRAIN-REDIRECT",
    "S-DRAIN-REUSE": "C-DRAIN-REUSE",
    "S-REVOKE-HIST": "C-REVOKE-HIST",
    "S-REVOKE-NOOP": "C-REVOKE-NOOP",
    "S-CAP-LQFULL": "C-CAP-LQFULL",
    "S-CAP-READY": "C-CAP-READY",
    "S-RACE-SAMECYCLE": "C-RACE-SAMECYCLE",
    "S-RACE-REUSE": "C-RACE-REUSE",
    "S-IDLE-HOLD": "C-IDLE-HOLD",
    "S-IDLE-WARMUP": "C-IDLE-WARMUP",
    "S-PERF-0": "C-PERF-0",
    "S-PERF-1": "C-PERF-1",
}

CHECKPOINT_TO_SCENARIO: dict[str, str] = {
    checkpoint: scenario for scenario, checkpoint in SCENARIO_TO_CHECKPOINT.items()
}

# Observation objects and valid sample phase per behavior group.
GROUP_OBSERVATION: dict[str, str] = {
    "G-RESET": (
        "ports=io_lqFull,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid,"
        "io_query_{0,1,2}_resp_bits_nuke,io_perf_0_value,io_perf_1_value; "
        "phase=async reset, first rising edge after release, N+1 response"
    ),
    "G-ALLOC": (
        "ports=io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke,"
        "io_lqFull; phase=combinational ready at input sample edge N, "
        "N+1 response/probe"
    ),
    "G-NUKE": (
        "ports=io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke; "
        "phase=N+1 response, compare nuke only when resp_valid=1"
    ),
    "G-HASH": (
        "ports=io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke,"
        "io_release_valid,io_release_bits_paddr; phase=allocation edge CAM "
        "write, next sample edge query match, release window edge"
    ),
    "G-RELEASE": (
        "ports=io_release_valid,io_release_bits_paddr,io_query_{0,1,2}_resp_valid,"
        "io_query_{0,1,2}_resp_bits_nuke; phase=N release sample, N+1 visible "
        "check, N+2 visible, allocation edge initial value"
    ),
    "G-AGE": (
        "ports=io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke,"
        "io_lqFull,io_ldWbPtr_flag,io_ldWbPtr_value; phase=query sample edge N "
        "with old uop state, ldWbPtr release edge"
    ),
    "G-DRAIN": (
        "ports=io_ldWbPtr_flag,io_ldWbPtr_value,io_redirect_valid,"
        "io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke,io_lqFull; "
        "phase=edge N old snapshot for same-cycle query, post-edge release"
    ),
    "G-REVOKE": (
        "ports=io_query_{0,1,2}_revokeLastCycle,io_query_{0,1,2}_revokeLastLastCycle,"
        "io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke,io_lqFull; "
        "phase=N acceptance, N+1/N+2 revoke sample"
    ),
    "G-CAPACITY": (
        "ports=io_lqFull,io_query_{0,1,2}_req_ready; phase=combinational every "
        "cycle, allocated threshold 91 and FreeList canAllocate(offset)"
    ),
    "G-RACE": (
        "ports=io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke,"
        "io_lqFull,io_release_valid,io_redirect_valid,io_ldWbPtr_flag/value,"
        "io_query_{0,1,2}_revokeLastCycle/LastLastCycle; phase=same-cycle old "
        "snapshot, post-edge identity probe"
    ),
    "G-IDLE": (
        "ports=io_query_{0,1,2}_req_valid,io_query_{0,1,2}_resp_valid,"
        "io_lqFull,io_perf_0_value,io_perf_1_value; phase=idle sample edges, "
        "N+1 resp, N+1/N+2 perf"
    ),
    "G-PERF": (
        "ports=io_query_{0,1,2}_req_valid,io_query_{0,1,2}_req_ready,"
        "io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke,"
        "io_perf_0_value,io_perf_1_value; phase=perf0 N+1, perf1 N+2, "
        "high 4 bits checked every cycle"
    ),
}


def _point(
    field_name: str,
    checkpoint: str,
    bins: Mapping[str, Any],
    ports: str,
    phase: str,
    comparison: str,
) -> CoverPointDef:
    """Build one checkpoint coverage point with its ID preserved."""
    requirement = BEHAVIOR_GROUP_REQUIREMENT[CHECKPOINT_TO_GROUP[checkpoint]]
    scenario = CHECKPOINT_TO_SCENARIO[checkpoint]
    description = (
        f"{checkpoint} | requirement={requirement} | scenario={scenario} | "
        f"ports={ports} | phase={phase} | compare={comparison}"
    )
    return CoverPointDef(field_name, dict(bins), description=description)


# ---------------------------------------------------------------------------
# 12 formal coverage groups, one per declared behavior group.
# Each outcome-class field is an integer code produced by the monitor/checker
# from an immutable snapshot of the real exported DUT ports.
# ---------------------------------------------------------------------------

G_RESET = CoverGroupDef(
    "G-RESET",
    (
        _point(
            "reset_pool_state",
            "C-RESET-POOL",
            {
                "in_flight_before_reset": Bin.values(0),
                "post_reset_empty_lqfull0": Bin.values(1),
                "old_record_negative_probe": Bin.values(2),
                "new_alloc_ready_accepted": Bin.values(3),
                "new_record_positive_probe": Bin.values(4),
            },
            "io_lqFull,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke",
            "async reset assertion and first rising edge after release; N+1 response",
            "independent reset/pool ledger + positive/negative probe checker",
        ),
        _point(
            "reset_warmup_first_cycle",
            "C-RESET-WARMUP",
            {
                "idle_during_reset": Bin.values(0),
                "first_idle_after_release": Bin.values(1),
                "first_query_ready_observed": Bin.values(2),
                "first_query_response_observed": Bin.values(3),
                "warmup_perf_observed": Bin.values(4),
            },
            "io_lqFull,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid,io_perf_0_value,io_perf_1_value",
            "reset-idle >=2 edges, post-release warmup edges, first valid query edge",
            "candidate reset-idle warmup model; OPEN-7 remains gap",
        ),
    ),
)

G_ALLOC = CoverGroupDef(
    "G-ALLOC",
    (
        _point(
            "alloc_need_class",
            "C-ALLOC-NEED",
            {
                "need_after_wb_ready1_accept": Bin.values(0),
                "need_before_wb_noadd_ready1": Bin.values(1),
                "redirect_cancel_noadd_ready1": Bin.values(2),
                "need_capacity_insufficient_nack": Bin.values(3),
                "accepted_record_positive_probe": Bin.values(4),
                "nonaccepted_record_negative_probe": Bin.values(5),
            },
            "io_query_{0,1,2}_req_valid,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_req_bits_lqIdx_flag/value,io_ldWbPtr_flag/value,io_redirect_valid,io_query_{0,1,2}_resp_bits_nuke",
            "combinational ready at sample edge N; N+1 response and later probe",
            "independent needEnqueue/isAfter120/needFlush160 + record ledger",
        ),
        _point(
            "alloc_ready_class",
            "C-ALLOC-READY",
            {
                "three_lane_packed_offset0": Bin.values(0),
                "three_lane_packed_offset1": Bin.values(1),
                "three_lane_packed_offset2": Bin.values(2),
                "mixed_noneed_lane_ready1": Bin.values(3),
                "capacity_short_offset_nack": Bin.values(4),
                "accept_count_0": Bin.values(5),
                "accept_count_1": Bin.values(6),
                "accept_count_2": Bin.values(7),
                "accept_count_3": Bin.values(8),
            },
            "io_query_{0,1,2}_req_valid,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke",
            "same-cycle three-lane req_ready; post-cycle probe accept count",
            "lane 0->1->2 packed offset + independent canAllocate ledger",
        ),
        _point(
            "alloc_write_class",
            "C-ALLOC-WRITE",
            {
                "accepted_record_positive_probe_nuke": Bin.values(0),
                "hash_mismatch_negative_probe_clean": Bin.values(1),
                "lqfull_unchanged_below_threshold": Bin.values(2),
                "record_lifecycle_settled": Bin.values(3),
            },
            "io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke,io_lqFull",
            "allocation sample edge N; N+1 probe response; finite settle window",
            "independent record ledger + O-HASH + O-ROBAGE probe prediction",
        ),
    ),
)

G_NUKE = CoverGroupDef(
    "G-NUKE",
    (
        _point(
            "nuke_resp_class",
            "C-NUKE-RESP",
            {
                "req_valid1_next_resp_valid1": Bin.values(0),
                "ready0_still_resp_valid1": Bin.values(1),
                "redirect_cancel_still_resp_valid1": Bin.values(2),
                "nonalloc_query_still_resp_valid1": Bin.values(3),
                "req_valid0_next_resp_valid0": Bin.values(4),
            },
            "io_query_{0,1,2}_req_valid,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid,io_redirect_valid",
            "input sample edge N; resp_valid checked at N+1",
            "independent one-cycle delay model of req_valid",
        ),
        _point(
            "nuke_match_class",
            "C-NUKE-MATCH",
            {
                "full_match_hash_age_released_nuke1": Bin.values(0),
                "hash_mismatch_clean0": Bin.values(1),
                "age_not_younger_clean0": Bin.values(2),
                "released_false_clean0": Bin.values(3),
                "datavalid0_nc0_clean0": Bin.values(4),
                "positive_control_nuke1": Bin.values(5),
            },
            "io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke,io_query_{0,1,2}_req_bits_paddr/robIdx/dataValid/nc",
            "N+1 response; compare nuke only when resp_valid=1; old state at edge N",
            "independent match predicate O-HASH + O-ROBAGE + released ledger",
        ),
        _point(
            "nuke_dc_class",
            "C-NUKE-DC",
            {
                "invalid_resp_payload_ignored": Bin.values(0),
                "valid_resp_nuke_compared": Bin.values(1),
                "valid_seq_before_and_after_invalid": Bin.values(2),
            },
            "io_query_{0,1,2}_req_valid,io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke",
            "N+1 response; resp_valid=0 payload don't-care (OBS-4)",
            "compare nuke only when resp_valid=1; valid checked every cycle",
        ),
    ),
)

G_HASH = CoverGroupDef(
    "G-HASH",
    (
        _point(
            "hash_encode_class",
            "C-HASH-ENCODE",
            {
                "same_line_low6_offset_variant_hit": Bin.values(0),
                "high_bit_flip_match_nuke1": Bin.values(1),
                "high_bit_flip_miss_nuke0": Bin.values(2),
                "offset_ignored_control": Bin.values(3),
            },
            "io_query_{0,1,2}_req_bits_paddr,io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke",
            "allocation edge CAM write; next sample edge query match",
            "independent 16-bit partial hash (stride=6, bits=16); CAM delay OPEN-7",
        ),
        _point(
            "hash_collision_class",
            "C-HASH-COLLISION",
            {
                "same_hash_diff_line_existing_nuke1": Bin.values(0),
                "hash_diff_control_clean0": Bin.values(1),
                "alloc_window_full_line_match": Bin.values(2),
                "alloc_window_same_hash_diff_line_miss": Bin.values(3),
            },
            "io_release_valid,io_release_bits_paddr,io_query_{0,1,2}_req_bits_paddr,io_query_{0,1,2}_resp_valid/nuke",
            "existing entry query N+1; allocation window current/previous release",
            "independent 16-bit hash + full cacheline compare; OPEN-4 gap",
        ),
    ),
)

G_RELEASE = CoverGroupDef(
    "G-RELEASE",
    (
        _point(
            "release_existing_class",
            "C-RELEASE-EXISTING",
            {
                "release_n1_not_visible_clean0": Bin.values(0),
                "release_n2_visible_nuke1": Bin.values(1),
                "release_sticky_held_nuke1": Bin.values(2),
                "reallocation_overwrites_released": Bin.values(3),
            },
            "io_release_valid,io_release_bits_paddr,io_query_{0,1,2}_resp_valid/nuke",
            "release edge N; query probe at N+1, N+2 and later; reallocation edge",
            "independent release timing ledger (N sample, N+1 set, N+2 visible)",
        ),
        _point(
            "release_init_class",
            "C-RELEASE-INIT",
            {
                "nc1_initial_released_nuke1": Bin.values(0),
                "datavalid0_nc0_not_released_clean0": Bin.values(1),
                "release_distance_0_window_hit": Bin.values(2),
                "release_distance_1_window_hit": Bin.values(3),
                "release_distance_2_window_miss": Bin.values(4),
                "release_distance_3_window_miss": Bin.values(5),
            },
            "io_release_valid,io_release_bits_paddr,io_query_{0,1,2}_req_bits_paddr/dataValid/nc,io_query_{0,1,2}_resp_valid/nuke",
            "allocation edge with release distance 0/1/2/3; later probe response",
            "candidate release initial-window model; OPEN-4 gap remains",
        ),
    ),
)

G_AGE = CoverGroupDef(
    "G-AGE",
    (
        _point(
            "age_rob_class",
            "C-AGE-ROB",
            {
                "wrap_flag_younger_nuke1": Bin.values(0),
                "same_slot_former_vs_latter_nuke1": Bin.values(1),
                "same_slot_latter_vs_former_clean0": Bin.values(2),
                "same_slot_same_type_clean0": Bin.values(3),
            },
            "io_query_{0,1,2}_req_bits_robIdx_flag/value/isFormer,io_query_{0,1,2}_resp_valid/nuke",
            "query sample edge N with old record robIdx; N+1 response",
            "independent 160-entry ROB ring comparison with former/latter",
        ),
        _point(
            "age_lq_class",
            "C-AGE-LQ",
            {
                "wrap_119_to_0_need_enqueue": Bin.values(0),
                "wrap_119_to_118_no_need_enqueue": Bin.values(1),
                "wb_releases_not_after_record": Bin.values(2),
                "numeric_truncation_distinguishing": Bin.values(3),
            },
            "io_ldWbPtr_flag/value,io_query_{0,1,2}_req_bits_lqIdx_flag/value,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke",
            "combinational ready and ldWbPtr release edge; post-edge probe",
            "independent 120-entry non-power-of-two LQ ring isAfter/isBefore",
        ),
    ),
)

G_DRAIN = CoverGroupDef(
    "G-DRAIN",
    (
        _point(
            "drain_ldwb_class",
            "C-DRAIN-LDWBP",
            {
                "same_cycle_old_snapshot_nuke1": Bin.values(0),
                "after_advance_released_probe_clean0": Bin.values(1),
                "after_advance_kept_probe_nuke1": Bin.values(2),
                "capacity_recovery_observed": Bin.values(3),
            },
            "io_ldWbPtr_flag/value,io_query_{0,1,2}_resp_valid/nuke,io_query_{0,1,2}_req_ready,io_lqFull",
            "same-cycle query uses old allocated; post-edge negative/positive probe",
            "independent record ledger + 120-entry ring + old-state snapshot",
        ),
        _point(
            "drain_redirect_class",
            "C-DRAIN-REDIRECT",
            {
                "redirect_releases_record": Bin.values(0),
                "same_rob_query_blocked_alloc": Bin.values(1),
                "same_cycle_old_record_participates": Bin.values(2),
                "redirect_query_response_valid": Bin.values(3),
            },
            "io_redirect_valid,io_redirect_bits_level/robIdx,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke",
            "redirect sample edge N; same-cycle query old snapshot; later probe",
            "independent needFlush160 + record ledger + old-state snapshot",
        ),
        _point(
            "drain_reuse_class",
            "C-DRAIN-REUSE",
            {
                "freelist_recovery_latency_observed": Bin.values(0),
                "reused_slot_reinitialized": Bin.values(1),
                "old_identity_negative_probe_clean0": Bin.values(2),
                "new_identity_positive_probe_nuke1": Bin.values(3),
            },
            "io_query_{0,1,2}_req_ready,io_lqFull,io_query_{0,1,2}_resp_valid/nuke",
            "post-release allocation edges; capacity recovery edges; probe responses",
            "independent lifecycle/generation ledger; FreeList delay candidate gap",
        ),
    ),
)

G_REVOKE = CoverGroupDef(
    "G-REVOKE",
    (
        _point(
            "revoke_hist_class",
            "C-REVOKE-HIST",
            {
                "revoke_last_cycle_hit": Bin.values(0),
                "revoke_last_last_cycle_hit": Bin.values(1),
                "revoked_record_negative_probe_clean0": Bin.values(2),
                "capacity_recovered_after_revoke": Bin.values(3),
            },
            "io_query_{0,1,2}_revokeLastCycle,io_query_{0,1,2}_revokeLastLastCycle,io_query_{0,1,2}_resp_valid/nuke,io_query_{0,1,2}_req_ready,io_lqFull",
            "accept edge N; revokeLastCycle sampled N+1, revokeLastLastCycle N+2",
            "independent per-lane acceptance history + record ledger",
        ),
        _point(
            "revoke_noop_class",
            "C-REVOKE-NOOP",
            {
                "no_history_accept_noop": Bin.values(0),
                "already_recycled_slot_noop": Bin.values(1),
                "duplicate_revoke_noop": Bin.values(2),
                "overlap_current_alloc_candidate": Bin.values(3),
            },
            "io_query_{0,1,2}_revokeLastCycle/LastLastCycle,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke,io_lqFull",
            "revoke event sample edges with no-history/recycled/overlap contexts",
            "independent history/ledger + multi-reason merge model; overlap gap",
        ),
    ),
)

G_CAPACITY = CoverGroupDef(
    "G-CAPACITY",
    (
        _point(
            "cap_lqfull_class",
            "C-CAP-LQFULL",
            {
                "allocated_89_lqfull0": Bin.values(0),
                "allocated_90_lqfull0": Bin.values(1),
                "allocated_91_lqfull1": Bin.values(2),
                "allocated_92_lqfull1": Bin.values(3),
                "after_release_lqfull_drop": Bin.values(4),
                "lqfull1_ready_still_accepts": Bin.values(5),
            },
            "io_lqFull,io_query_{0,1,2}_req_ready",
            "combinational io_lqFull every cycle around allocated 89/90/91/92",
            "independent allocated ledger threshold 6; validCount not observable (OBS-1)",
        ),
        _point(
            "cap_ready_class",
            "C-CAP-READY",
            {
                "near_full_ready1": Bin.values(0),
                "near_full_ready0_nack": Bin.values(1),
                "recovery_inflight_ready_observed": Bin.values(2),
                "three_lane_offset_short_nack": Bin.values(3),
            },
            "io_query_{0,1,2}_req_ready,io_lqFull",
            "combinational three-lane ready at near-full/recovery-inflight edges",
            "independent canAllocate(offset) + parameterized recovery ledger",
        ),
    ),
)

G_RACE = CoverGroupDef(
    "G-RACE",
    (
        _point(
            "race_samecycle_class",
            "C-RACE-SAMECYCLE",
            {
                "new_alloc_not_visible_same_cycle": Bin.values(0),
                "old_release_still_participates_same_cycle": Bin.values(1),
                "multi_reason_single_recycle": Bin.values(2),
                "same_slot_reasons_merged": Bin.values(3),
                "no_cross_slot_recycle": Bin.values(4),
            },
            "io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke,io_release_valid,io_redirect_valid,io_ldWbPtr_flag/value,io_query_{0,1,2}_revokeLastCycle/LastLastCycle,io_lqFull",
            "same-cycle edge N old snapshot; post-edge identity probe and capacity",
            "independent old-state snapshot + multi-reason release merge model",
        ),
        _point(
            "race_reuse_class",
            "C-RACE-REUSE",
            {
                "reused_slot_new_identity": Bin.values(0),
                "old_release_pipeline_no_pollution": Bin.values(1),
                "old_record_negative_probe_clean0": Bin.values(2),
                "capacity_identity_reconciled": Bin.values(3),
            },
            "io_release_valid,io_release_bits_paddr,io_query_{0,1,2}_req_ready,io_query_{0,1,2}_resp_valid/nuke,io_lqFull",
            "post-wrap allocation edge overlapping old release pipeline; later probe",
            "independent generation/lifecycle ledger + release window model",
        ),
    ),
)

G_IDLE = CoverGroupDef(
    "G-IDLE",
    (
        _point(
            "idle_hold_class",
            "C-IDLE-HOLD",
            {
                "empty_pool_idle_hold": Bin.values(0),
                "partial_pool_idle_hold": Bin.values(1),
                "full_pool_idle_hold": Bin.values(2),
                "post_idle_probe_still_hits": Bin.values(3),
                "idle_resp_valid_zero": Bin.values(4),
            },
            "io_query_{0,1,2}_req_valid,io_query_{0,1,2}_resp_valid/nuke,io_lqFull,io_perf_0_value,io_perf_1_value",
            "idle sample edges; N+1 resp_valid=0; post-idle probe response",
            "independent record ledger + one-cycle resp/two-stage perf model",
        ),
        _point(
            "idle_warmup_class",
            "C-IDLE-WARMUP",
            {
                "warmup_perf0_zero": Bin.values(0),
                "warmup_perf1_zero": Bin.values(1),
                "warmup_resp_valid_zero": Bin.values(2),
                "first_valid_query_response": Bin.values(3),
            },
            "io_perf_0_value,io_perf_1_value,io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke,io_lqFull",
            "post-reset idle warmup edges and first valid query edge",
            "candidate two-stage zero model; warmup count OPEN-7 gap",
        ),
    ),
)

G_PERF = CoverGroupDef(
    "G-PERF",
    (
        _point(
            "perf0_class",
            "C-PERF-0",
            {
                "fire_count_0": Bin.values(0),
                "fire_count_1": Bin.values(1),
                "fire_count_2": Bin.values(2),
                "fire_count_3": Bin.values(3),
                "ready0_not_counted": Bin.values(4),
                "fire_not_accepted_counted": Bin.values(5),
                "high4_bits_zero_verified": Bin.values(6),
            },
            "io_perf_0_value,io_query_{0,1,2}_req_valid,io_query_{0,1,2}_req_ready",
            "perf0 observed at N+1 after input sample edge N; high 4 bits checked",
            "independent two-stage fire count model (req_valid && req_ready)",
        ),
        _point(
            "perf1_class",
            "C-PERF-1",
            {
                "nuke_count_0": Bin.values(0),
                "nuke_count_1": Bin.values(1),
                "nuke_count_2": Bin.values(2),
                "nuke_count_3": Bin.values(3),
                "resp_valid0_not_counted": Bin.values(4),
                "consecutive_nuke_counted": Bin.values(5),
                "high4_bits_zero_verified": Bin.values(6),
            },
            "io_perf_1_value,io_query_{0,1,2}_resp_valid,io_query_{0,1,2}_resp_bits_nuke",
            "perf1 observed at N+2 after input sample edge N; high 4 bits checked",
            "independent two-stage valid-nuke count model (resp_valid && nuke)",
        ),
    ),
)

GROUP_DEFS: dict[str, CoverGroupDef] = {
    "G-RESET": G_RESET,
    "G-ALLOC": G_ALLOC,
    "G-NUKE": G_NUKE,
    "G-HASH": G_HASH,
    "G-RELEASE": G_RELEASE,
    "G-AGE": G_AGE,
    "G-DRAIN": G_DRAIN,
    "G-REVOKE": G_REVOKE,
    "G-CAPACITY": G_CAPACITY,
    "G-RACE": G_RACE,
    "G-IDLE": G_IDLE,
    "G-PERF": G_PERF,
}

CHECKPOINT_FIELD: dict[str, tuple[str, str]] = {
    "C-RESET-POOL": ("G-RESET", "reset_pool_state"),
    "C-RESET-WARMUP": ("G-RESET", "reset_warmup_first_cycle"),
    "C-ALLOC-NEED": ("G-ALLOC", "alloc_need_class"),
    "C-ALLOC-READY": ("G-ALLOC", "alloc_ready_class"),
    "C-ALLOC-WRITE": ("G-ALLOC", "alloc_write_class"),
    "C-NUKE-RESP": ("G-NUKE", "nuke_resp_class"),
    "C-NUKE-MATCH": ("G-NUKE", "nuke_match_class"),
    "C-NUKE-DC": ("G-NUKE", "nuke_dc_class"),
    "C-HASH-ENCODE": ("G-HASH", "hash_encode_class"),
    "C-HASH-COLLISION": ("G-HASH", "hash_collision_class"),
    "C-RELEASE-EXISTING": ("G-RELEASE", "release_existing_class"),
    "C-RELEASE-INIT": ("G-RELEASE", "release_init_class"),
    "C-AGE-ROB": ("G-AGE", "age_rob_class"),
    "C-AGE-LQ": ("G-AGE", "age_lq_class"),
    "C-DRAIN-LDWBP": ("G-DRAIN", "drain_ldwb_class"),
    "C-DRAIN-REDIRECT": ("G-DRAIN", "drain_redirect_class"),
    "C-DRAIN-REUSE": ("G-DRAIN", "drain_reuse_class"),
    "C-REVOKE-HIST": ("G-REVOKE", "revoke_hist_class"),
    "C-REVOKE-NOOP": ("G-REVOKE", "revoke_noop_class"),
    "C-CAP-LQFULL": ("G-CAPACITY", "cap_lqfull_class"),
    "C-CAP-READY": ("G-CAPACITY", "cap_ready_class"),
    "C-RACE-SAMECYCLE": ("G-RACE", "race_samecycle_class"),
    "C-RACE-REUSE": ("G-RACE", "race_reuse_class"),
    "C-IDLE-HOLD": ("G-IDLE", "idle_hold_class"),
    "C-IDLE-WARMUP": ("G-IDLE", "idle_warmup_class"),
    "C-PERF-0": ("G-PERF", "perf0_class"),
    "C-PERF-1": ("G-PERF", "perf1_class"),
}


# ---------------------------------------------------------------------------
# Real DUT snapshot capture and sampling interfaces
# ---------------------------------------------------------------------------

def _read_signal(dut: Any, name: str) -> int:
    signal = getattr(dut, name)
    value = signal.value
    if isinstance(value, bool):
        return int(value)
    return int(value)


@dataclass(frozen=True)
class DutSnapshot:
    """Immutable snapshot of exported DUT ports at one observed cycle.

    All fields come from real DUTLoadQueueRAR pins read by
    `capture_snapshot`. No internal RTL state is included.
    """

    cycle: int
    inputs: Mapping[str, int]
    outputs: Mapping[str, int]


def capture_snapshot(dut: Any, cycle: int = 0) -> DutSnapshot:
    """Read all exported input/output ports into an immutable snapshot."""
    inputs = {name: _read_signal(dut, name) for name in RAW_INPUT_PORTS}
    outputs = {name: _read_signal(dut, name) for name in RAW_OUTPUT_PORTS}
    return DutSnapshot(cycle=cycle, inputs=inputs, outputs=outputs)


class CoverageSampler:
    """Sampling entry for the 12 formal groups on a transaction path.

    The monitor/checker computes the integer outcome class for each checkpoint
    from the real snapshot plus its independent comparison result, then calls
    `sample_checkpoint` (single checkpoint) or `sample_group` (all points of a
    group) on the same consumption path used for checking. Bins are never
    inferred from expected values.
    """

    def __init__(self) -> None:
        self._groups: dict[str, Any] = {}

    def group(self, group_id: str) -> Any:
        if group_id not in GROUP_DEFS:
            raise KeyError(f"unknown behavior coverage group: {group_id}")
        if group_id not in self._groups:
            self._groups[group_id] = GROUP_DEFS[group_id].instantiate(
                f"loadqueuerar.{group_id}"
            )
        return self._groups[group_id]

    def sample_checkpoint(self, checkpoint_id: str, outcome_code: int) -> None:
        if checkpoint_id not in CHECKPOINT_FIELD:
            raise KeyError(f"unknown checkpoint: {checkpoint_id}")
        group_id, field_name = CHECKPOINT_FIELD[checkpoint_id]
        self._sample(self.group(group_id), {field_name: int(outcome_code)})

    def sample_group(self, group_id: str, values: Mapping[str, int]) -> None:
        group = self.group(group_id)
        self._sample(group, {name: int(value) for name, value in values.items()})

    @staticmethod
    def _sample(group: Any, values: Mapping[str, int]) -> None:
        """Sample one group with an explicit outcome code per point.

        Every point of the group must receive a value (or MISSING) because the
        Toffee group extracts each point field from the same mapping.  Missing
        points use -1, which matches no declared bin and increments nothing.
        """
        sampler = getattr(group, "sample", None)
        if sampler is None:
            raise RuntimeError(
                "coverage group does not expose sample(); use bind()+Execution "
                "for direct-signal groups or upgrade Toffee"
            )
        complete: dict[str, int] = {
            point.name: -1 for point in group.definition.points
        }
        for name, code in values.items():
            if name in complete:
                complete[name] = int(code)
        sampler(complete)


def bind_signal_group(
    dut: Any,
    group_id: str,
    field_map: Mapping[str, Any],
    *,
    strategy: str = "auto",
    instance_name: str | None = None,
) -> Any:
    """Instantiate and bind one formal group to real DUT port fields.

    `field_map` maps each coverage field name to a real DUT signal (for
    example `dut.io_lqFull` or a snapshot field view) and is sampled on
    `RisingEdge(dut.clock)`. Derived transaction attributes must instead be
    sampled through `CoverageSampler` on the monitor snapshot path.
    """
    if group_id not in GROUP_DEFS:
        raise KeyError(f"unknown behavior coverage group: {group_id}")
    group = GROUP_DEFS[group_id].instantiate(
        instance_name or f"loadqueuerar.{group_id}"
    )
    group.bind(
        trigger=RisingEdge(dut.clock),
        fields=dict(field_map),
        strategy=strategy,
    )
    return group


def execution_with_coverage(backend: Any, bound_groups: Sequence[Any]) -> Execution:
    """Register bound formal coverage groups with the single Execution."""
    return Execution(backend, coverage=list(bound_groups))


# ---------------------------------------------------------------------------
# Executable contract consistency self-check (behavior-equivalence step 7).
# This only checks traceability accounting; it is not DUT execution evidence.
# ---------------------------------------------------------------------------

_DEFAULT_DESIGN = Path("docs/spec/design/LoadQueueRAR.md")
_DEFAULT_VERIFICATION = Path("docs/spec/verification/LoadQueueRAR.md")


def _extract_ids(text: str, prefix: str) -> list[str]:
    return sorted(set(re.findall(rf"\b{re.escape(prefix)}[A-Z0-9-]+\b", text)))


def validate_traceability(
    design_path: str | Path = _DEFAULT_DESIGN,
    verification_path: str | Path = _DEFAULT_VERIFICATION,
) -> list[str]:
    """Return a list of traceability inconsistencies (empty means consistent)."""
    errors: list[str] = []
    design = Path(design_path)
    verification = Path(verification_path)
    if not design.exists():
        errors.append(f"missing design spec: {design}")
    if not verification.exists():
        errors.append(f"missing verification spec: {verification}")
    if errors:
        return errors

    design_text = design.read_text(encoding="utf-8")
    verification_text = verification.read_text(encoding="utf-8")

    design_groups = _extract_ids(design_text, "G-")
    design_checkpoints = _extract_ids(design_text, "C-")
    verification_scenarios = _extract_ids(verification_text, "S-")

    if design_groups != sorted(BEHAVIOR_GROUP_REQUIREMENT):
        errors.append(
            f"behavior group mismatch: spec={design_groups} "
            f"coverage={sorted(BEHAVIOR_GROUP_REQUIREMENT)}"
        )
    if design_checkpoints != sorted(CHECKPOINT_TO_GROUP):
        errors.append(
            f"checkpoint mismatch: spec={design_checkpoints} "
            f"coverage={sorted(CHECKPOINT_TO_GROUP)}"
        )
    if verification_scenarios != sorted(SCENARIO_TO_CHECKPOINT):
        errors.append(
            f"scenario mismatch: spec={verification_scenarios} "
            f"coverage={sorted(SCENARIO_TO_CHECKPOINT)}"
        )

    for checkpoint, group_id in CHECKPOINT_TO_GROUP.items():
        if BEHAVIOR_GROUP_REQUIREMENT.get(group_id) is None:
            errors.append(f"{checkpoint} references unknown group {group_id}")
        if CHECKPOINT_FIELD.get(checkpoint, (None, None))[0] != group_id:
            errors.append(f"{checkpoint} field/group mapping disagrees")
        if checkpoint not in CHECKPOINT_TO_SCENARIO:
            errors.append(f"{checkpoint} missing scenario mapping")
        description_ok = False
        group_def = GROUP_DEFS.get(group_id)
        if group_def is not None:
            text = repr(group_def)
            description_ok = checkpoint in text
        if not description_ok:
            errors.append(f"{checkpoint} ID missing from coverage group description")
    return errors


def assert_traceability(
    design_path: str | Path = _DEFAULT_DESIGN,
    verification_path: str | Path = _DEFAULT_VERIFICATION,
) -> None:
    """Raise AssertionError if contract/coverage traceability is inconsistent."""
    errors = validate_traceability(design_path, verification_path)
    if errors:
        raise AssertionError("coverage traceability errors:\n- " + "\n- ".join(errors))
