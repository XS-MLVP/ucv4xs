"""Functional coverage model for the MainPipe Toffee UT project.

This module owns the declarative functional coverage groups and the sampling
interface consumed by the transaction monitor.  It is intentionally independent
of the RTL implementation: every sample is a semantic snapshot produced by the
environment monitor *after* the checker has compared the observed transaction
with the independent oracle.

Formal groups (``capture=True``, the default) are collected by the ToffeeUT
runner into the signed run's ``functional-coverage.json``.  Auxiliary
self-check groups are created with ``capture=False`` and are only used by
``run_coverage_selfcheck()`` for local assertions; they never contribute to
formal coverage.

Traceability: every ``CoverPointDef.description`` carries the exact checkpoint
ID (``C-FP-xxx``) plus the requirement/scenario IDs from
``docs/spec/verification/MainPipe.md``.  Deferred/gap matrix cells (LR/SC, ECC,
extra-meta error io_error, reset boundary, unclassified paths, probe_resp
field/id gaps, store_hit_resp.miss gap) have no functional bin because they
lack an independent expected value/comparator; they stay in the verification
spec residual table until their contracts are confirmed.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


# ---------------------------------------------------------------------------
# Formal functional coverage groups (behavior family x outcome domain)
# ---------------------------------------------------------------------------

STORE_COVERAGE = CoverGroupDef(
    "store",
    (
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
                "replay": Bin.values("replay"),
            },
            source="outcome",
            description="C-FP-001",
        ),
        CoverPointDef(
            "mask_form",
            {
                "full_line": Bin.values("full_line"),
                "aligned_word": Bin.values("aligned_word"),
                "low_8b": Bin.values("low_8b"),
                "single_byte": Bin.values("single_byte"),
                "partial_bank": Bin.values("partial_bank"),
            },
            source="mask_form",
            description="C-FP-002",
        ),
        CoverPointDef(
            "hit_coh",
            {"trunk": Bin.values("trunk"), "dirty": Bin.values("dirty")},
            source="hit_coh",
            iff=Iff("outcome", ("hit",)),
            description="C-FP-001",
        ),
        CoverPointDef(
            "miss_reason",
            {
                "tag_miss": Bin.values("tag_miss"),
                "coh_no_permission": Bin.values("coh_no_permission"),
            },
            source="miss_reason",
            iff=Iff("outcome", ("miss",)),
            description="C-FP-003",
        ),
        CoverPointDef(
            "full_overwrite",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            source="full_overwrite",
            iff=Iff("outcome", ("miss",)),
            description="C-FP-003",
        ),
        CoverPointDef(
            "replay_cause",
            {
                "miss_ready_low": Bin.values("miss_ready_low"),
                "wbq_block": Bin.values("wbq_block"),
            },
            source="replay_cause",
            iff=Iff("outcome", ("replay",)),
            description="C-FP-004",
        ),
        CoverPointDef(
            "readline",
            {
                "readline_issued": Bin.values("issued"),
                "no_readline": Bin.values("not_issued"),
            },
            source="readline",
            iff=Iff("outcome", ("hit",)),
            description="C-FP-002",
        ),
    ),
    crosses=(
        CrossDef(
            "outcome_x_mask",
            ("outcome", "mask_form"),
            include=(
                ("hit", "full_line"),
                ("hit", "aligned_word"),
                ("hit", "low_8b"),
                ("hit", "single_byte"),
                ("hit", "partial_bank"),
                ("miss", "full_line"),
                ("miss", "single_byte"),
                ("replay", "single_byte"),
            ),
            description=(
                "C-FP-001/C-FP-002/C-FP-003/C-FP-004: key store outcome x mask "
                "cross from active scenarios S-FP-001/002/003/004"
            ),
        ),
        CrossDef(
            "outcome_x_full_overwrite",
            ("outcome", "full_overwrite"),
            include=(("miss", "no"), ("miss", "yes")),
            description=(
                "C-FP-003 (MP-FP-003): store miss full_overwrite paired control; "
                "scenario S-FP-003-STORE-MISS"
            ),
        ),
    ),
    description=(
        "G-STORE / MP-FP-001..004 / C-FP-001..004; active scenarios "
        "S-FP-001-STORE-HIT, S-FP-002-STORE-MASK, S-FP-003-STORE-MISS, "
        "S-FP-004-STORE-REPLAY. Sampled from monitor snapshot at S3 response/"
        "handshake after checker comparison. store_hit_resp.miss field gap "
        "(OBS-V-04) has no bin."
    ),
)


ATOMIC_COVERAGE = CoverGroupDef(
    "atomic",
    (
        CoverPointDef(
            "outcome",
            {
                "amo_hit": Bin.values("amo_hit"),
                "amo_miss_refill": Bin.values("amo_miss_refill"),
                "amo_replay": Bin.values("amo_replay"),
                "cas_match": Bin.values("cas_match"),
                "cas_mismatch": Bin.values("cas_mismatch"),
            },
            source="outcome",
            description="C-FP-005",
        ),
        CoverPointDef(
            "amo_cmd",
            {"swap": Bin.values("swap"), "add": Bin.values("add")},
            source="amo_cmd",
            iff=Iff("outcome", ("amo_hit", "amo_miss_refill", "amo_replay")),
            description="C-FP-005",
        ),
        CoverPointDef(
            "cas_width",
            {
                "b": Bin.values("b"),
                "h": Bin.values("h"),
                "w": Bin.values("w"),
                "d": Bin.values("d"),
                "q": Bin.values("q"),
            },
            source="cas_width",
            iff=Iff("outcome", ("cas_match", "cas_mismatch")),
            description="C-FP-014",
        ),
        CoverPointDef(
            "word_idx",
            {"w0": Bin.values(0), "w1": Bin.values(1), "w7": Bin.values(7)},
            source="word_idx",
            description="C-FP-005",
        ),
        CoverPointDef(
            "mask_form",
            {"full": Bin.values("full"), "partial": Bin.values("partial")},
            source="mask_form",
            description="C-FP-005",
        ),
        CoverPointDef(
            "replay_cause",
            {
                "miss_ready_low": Bin.values("miss_ready_low"),
                "wbq_block": Bin.values("wbq_block"),
            },
            source="replay_cause",
            iff=Iff("outcome", ("amo_replay",)),
            description="C-FP-006",
        ),
        CoverPointDef(
            "write_enable",
            {"not_written": Bin.values(0), "written": Bin.values(1)},
            source="write_enable",
            description="C-FP-014",
        ),
    ),
    crosses=(
        CrossDef(
            "cas_outcome_x_width",
            ("outcome", "cas_width"),
            include=(
                ("cas_match", "b"),
                ("cas_match", "h"),
                ("cas_match", "w"),
                ("cas_match", "d"),
                ("cas_match", "q"),
                ("cas_mismatch", "b"),
                ("cas_mismatch", "h"),
                ("cas_mismatch", "w"),
                ("cas_mismatch", "d"),
                ("cas_mismatch", "q"),
            ),
            description=(
                "C-FP-014 (MP-FP-014): AMOCAS width x match/mismatch cross; "
                "scenarios S-FP-014-AMOCAS-MATCH, S-FP-014-AMOCAS-MISMATCH"
            ),
        ),
        CrossDef(
            "amo_outcome_x_cmd",
            ("outcome", "amo_cmd"),
            include=(
                ("amo_hit", "swap"),
                ("amo_hit", "add"),
                ("amo_miss_refill", "swap"),
                ("amo_replay", "swap"),
            ),
            description=(
                "C-FP-005/C-FP-006: AMO outcome x command key cross; scenarios "
                "S-FP-005-AMO-HIT, S-FP-006-AMO-MISS-REFILL, S-FP-006-AMO-REPLAY"
            ),
        ),
    ),
    description=(
        "G-ATOMIC / MP-FP-005, MP-FP-006, MP-FP-014 / C-FP-005, C-FP-006, "
        "C-FP-014; active scenarios S-FP-005-AMO-HIT, S-FP-006-AMO-MISS-REFILL, "
        "S-FP-006-AMO-REPLAY, S-FP-014-AMOCAS-MATCH, S-FP-014-AMOCAS-MISMATCH. "
        "atomic_resp id/width observation gaps stay in verification spec."
    ),
)


PROBE_COVERAGE = CoverGroupDef(
    "probe",
    (
        CoverPointDef(
            "outcome",
            {
                "hit_dirty": Bin.values("hit_dirty"),
                "hit_clean": Bin.values("hit_clean"),
                "miss": Bin.values("miss"),
            },
            source="outcome",
            description="C-FP-007",
        ),
        CoverPointDef(
            "old_coh",
            {
                "dirty": Bin.values("dirty"),
                "trunk": Bin.values("trunk"),
                "branch": Bin.values("branch"),
            },
            source="old_coh",
            iff=Iff("outcome", ("hit_dirty", "hit_clean")),
            description="C-FP-007",
        ),
        CoverPointDef(
            "probe_param",
            {
                "toT": Bin.values("toT"),
                "toB": Bin.values("toB"),
                "toN": Bin.values("toN"),
            },
            source="probe_param",
            iff=Iff("outcome", ("hit_dirty", "hit_clean")),
            description="C-FP-007",
        ),
        CoverPointDef(
            "need_data",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            source="need_data",
            iff=Iff("outcome", ("hit_dirty", "hit_clean")),
            description="C-FP-007",
        ),
        CoverPointDef(
            "wb_param",
            {
                "TtoT": Bin.values("TtoT"),
                "TtoB": Bin.values("TtoB"),
                "TtoN": Bin.values("TtoN"),
                "NtoN": Bin.values("NtoN"),
            },
            source="wb_param",
            description="C-FP-008",
        ),
        CoverPointDef(
            "has_data",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            source="has_data",
            description="C-FP-008",
        ),
        CoverPointDef(
            "wb_backpressure",
            {"no_stall": Bin.values(0), "stalled": Bin.values(1)},
            source="wb_backpressure",
            iff=Iff("outcome", ("hit_dirty", "hit_clean")),
            description="C-FP-007",
        ),
        CoverPointDef(
            "meta_write",
            {"unchanged": Bin.values(0), "written": Bin.values(1)},
            source="meta_write",
            iff=Iff("outcome", ("hit_dirty", "hit_clean")),
            description="C-FP-007",
        ),
    ),
    crosses=(
        CrossDef(
            "coh_x_param",
            ("old_coh", "probe_param"),
            include=(
                ("dirty", "toT"),
                ("dirty", "toB"),
                ("dirty", "toN"),
                ("trunk", "toT"),
                ("trunk", "toB"),
                ("trunk", "toN"),
                ("branch", "toB"),
                ("branch", "toN"),
            ),
            description=(
                "C-FP-007 (MP-FP-007): legal probe coh x probe_param downgrade/same "
                "combinations (inferred); scenarios S-FP-007-PROBE-DIRTY, "
                "S-FP-007-PROBE-CLEAN-DATA"
            ),
        ),
        CrossDef(
            "coh_x_need_data",
            ("old_coh", "need_data"),
            include=(
                ("dirty", "no"),
                ("dirty", "yes"),
                ("trunk", "no"),
                ("trunk", "yes"),
                ("branch", "no"),
                ("branch", "yes"),
            ),
            description=(
                "C-FP-007 (MP-FP-007): probe coh x need_data cross; scenarios "
                "S-FP-007-PROBE-DIRTY, S-FP-007-PROBE-CLEAN-DATA"
            ),
        ),
    ),
    description=(
        "G-PROBE / MP-FP-007, MP-FP-008 / C-FP-007, C-FP-008; active scenarios "
        "S-FP-007-PROBE-DIRTY, S-FP-007-PROBE-CLEAN-DATA, "
        "S-FP-007-WB-BACKPRESSURE, S-FP-008-PROBE-MISS. probe_resp coh/data and "
        "id mapping gaps (OBS-05/OBS-V-03) have no bin."
    ),
)


REFILL_COVERAGE = CoverGroupDef(
    "refill",
    (
        CoverPointDef(
            "kind",
            {
                "load_refill": Bin.values("load_refill"),
                "store_refill": Bin.values("store_refill"),
                "prefetch_hit": Bin.values("prefetch_hit"),
                "prefetch_miss": Bin.values("prefetch_miss"),
            },
            source="kind",
            description="C-FP-009",
        ),
        CoverPointDef(
            "new_coh",
            {"trunk": Bin.values("trunk"), "dirty": Bin.values("dirty")},
            source="new_coh",
            iff=Iff("kind", ("load_refill", "store_refill")),
            description="C-FP-009",
        ),
        CoverPointDef(
            "error_flag",
            {
                "none": Bin.values("none"),
                "denied": Bin.values("denied"),
                "corrupt": Bin.values("corrupt"),
            },
            source="error_flag",
            iff=Iff("kind", ("load_refill", "store_refill")),
            description="C-FP-010",
        ),
        CoverPointDef(
            "pf_source",
            {"zero": Bin.values(0), "nonzero": Bin.values(1, 2, 3, 4, 5, 6, 7)},
            source="pf_source",
            iff=Iff("kind", ("prefetch_miss",)),
            description="C-FP-011",
        ),
        CoverPointDef(
            "access_flag",
            {"written": Bin.values(1)},
            source="access_flag",
            iff=Iff("kind", ("prefetch_hit", "prefetch_miss")),
            description="C-FP-011",
        ),
        CoverPointDef(
            "tag_data_write",
            {"not_written": Bin.values(0), "written": Bin.values(1)},
            source="tag_data_write",
            description="C-FP-009",
        ),
    ),
    crosses=(
        CrossDef(
            "kind_x_new_coh",
            ("kind", "new_coh"),
            include=(("load_refill", "trunk"), ("store_refill", "dirty")),
            description=(
                "C-FP-009 (MP-FP-009): load/store refill coh paired control; "
                "scenarios S-FP-009-REFILL-LOAD, S-FP-009-REFILL-STORE"
            ),
        ),
        CrossDef(
            "refill_x_error_flag",
            ("kind", "error_flag"),
            include=(
                ("load_refill", "none"),
                ("load_refill", "denied"),
                ("load_refill", "corrupt"),
                ("store_refill", "none"),
            ),
            description=(
                "C-FP-010 (MP-FP-010): refill error flag passthrough/clear control; "
                "scenario S-FP-010-ERROR-FLAG"
            ),
        ),
        CrossDef(
            "prefetch_kind_x_access_flag",
            ("kind", "access_flag"),
            include=(("prefetch_hit", "written"), ("prefetch_miss", "written")),
            description=(
                "C-FP-011 (MP-FP-011): prefetch hit/miss access flag write; "
                "scenarios S-FP-011-PREFETCH-HIT, S-FP-011-PREFETCH-MISS"
            ),
        ),
    ),
    description=(
        "G-REFILL / MP-FP-009, MP-FP-010, MP-FP-011 / C-FP-009, C-FP-010, "
        "C-FP-011; active scenarios S-FP-009-REFILL-LOAD, S-FP-009-REFILL-STORE, "
        "S-FP-010-ERROR-FLAG, S-FP-011-PREFETCH-HIT, S-FP-011-PREFETCH-MISS. "
        "Deferred S-FP-010-IO-ERROR and ECC recovery gating have no bin."
    ),
)


ADDRESS_COVERAGE = CoverGroupDef(
    "address",
    (
        CoverPointDef(
            "request_kind",
            {
                "store_hit": Bin.values("store_hit"),
                "amo_hit": Bin.values("amo_hit"),
                "refill": Bin.values("refill"),
            },
            source="request_kind",
            description="C-FP-012",
        ),
        CoverPointDef(
            "set_index",
            {
                "zero": Bin.values(0),
                "low": Bin.ranges((1, 15)),
                "high": Bin.ranges((240, 254)),
                "max": Bin.values(255),
            },
            source="set_index",
            description="C-FP-012",
        ),
        CoverPointDef(
            "hit_way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            source="hit_way",
            iff=Iff("request_kind", ("store_hit", "amo_hit")),
            description="C-FP-012",
        ),
        CoverPointDef(
            "replace_way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            source="replace_way",
            iff=Iff("request_kind", ("refill",)),
            description="C-FP-012",
        ),
        CoverPointDef(
            "way_en",
            {
                "w0": Bin.values(1),
                "w1": Bin.values(2),
                "w2": Bin.values(4),
                "w3": Bin.values(8),
            },
            source="way_en",
            description="C-FP-012",
        ),
    ),
    description=(
        "G-REFILL / MP-FP-012 / C-FP-012; active scenario S-FP-012-ADDR-WAY. "
        "get_dcache_idx hash independent contract gap (OPEN-05) has no bin."
    ),
)


GROWTH_COVERAGE = CoverGroupDef(
    "growth",
    (
        CoverPointDef(
            "outcome",
            {"grow": Bin.values("grow"), "saturate": Bin.values("saturate")},
            source="outcome",
            description="C-FP-015",
        ),
        CoverPointDef(
            "btot_count",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "four": Bin.values(4),
            },
            source="btot_count",
            description="C-FP-015",
        ),
        CoverPointDef(
            "next_evict_way",
            {
                "way0": Bin.values(1),
                "way1": Bin.values(2),
                "way2": Bin.values(4),
                "way3": Bin.values(8),
            },
            source="next_evict_way",
            # s2_next_evict_way = PriorityEncoderOH(~btot_ways_for_set) is
            # driven in both grow and saturate outcomes; way3 is only reachable
            # when 3 ways are BtoT (saturate), so the observation must not be
            # gated on grow alone (C-FP-015 observes the port in both).
            iff=Iff("outcome", ("grow", "saturate")),
            description="C-FP-015",
        ),
        CoverPointDef(
            "cancel",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            source="cancel",
            description="C-FP-015",
        ),
    ),
    crosses=(
        CrossDef(
            "outcome_x_cancel",
            ("outcome", "cancel"),
            include=(("grow", "no"), ("saturate", "yes")),
            description=(
                "C-FP-015 (MP-FP-015): grow vs saturate cancel paired control; "
                "scenarios S-FP-015-BTOT-GROW, S-FP-015-BTOT-SATURATE"
            ),
        ),
        CrossDef(
            "btot_count_x_outcome",
            ("btot_count", "outcome"),
            include=(
                ("zero", "grow"),
                ("one", "grow"),
                ("two", "grow"),
                ("three", "saturate"),
                ("four", "saturate"),
            ),
            description=(
                "C-FP-015 (MP-FP-015): BtoT count threshold 3 boundary cross; "
                "scenarios S-FP-015-BTOT-GROW, S-FP-015-BTOT-SATURATE"
            ),
        ),
    ),
    description=(
        "G-GROWTH / MP-FP-015 / C-FP-015; active scenarios S-FP-015-BTOT-GROW, "
        "S-FP-015-BTOT-SATURATE. Replacer/refill policy remains upper-layer."
    ),
)


PIPELINE_COVERAGE = CoverGroupDef(
    "pipeline",
    (
        CoverPointDef(
            "conflict",
            {"no_conflict": Bin.values(0), "same_set_conflict": Bin.values(1)},
            source="conflict",
            description="C-FP-018",
        ),
        CoverPointDef(
            "order",
            {"in_order": Bin.values("in_order")},
            source="order",
            description="C-FP-018",
        ),
    ),
    description=(
        "G-PIPELINE / MP-FP-018 / C-FP-018; active scenario S-FP-018-SET-CONFLICT. "
        "Skid depth/timing remains inferred."
    ),
)


DEFERRED_DISPOSITION = CoverGroupDef(
    "deferred_disposition",
    (
        CoverPointDef(
            "lrsc",
            {
                "match_open": Bin.values("match_open"),
                "mismatch_invalidate_open": Bin.values("mismatch_invalidate_open"),
            },
            source="lrsc",
            description="C-FP-013",
        ),
        CoverPointDef(
            "extra_meta_error",
            {"open_contract": Bin.values("open_contract")},
            source="extra_meta_error",
            description="C-FP-016",
        ),
        CoverPointDef(
            "ecc_error",
            {"open_contract": Bin.values("open_contract")},
            source="ecc_error",
            description="C-FP-017",
        ),
        CoverPointDef(
            "reset_boundary",
            {"open_contract": Bin.values("open_contract")},
            source="reset_boundary",
            description="C-RESET",
        ),
        CoverPointDef(
            "unclassified",
            {"open_contract": Bin.values("open_contract")},
            source="unclassified",
            description="C-EXTRA-001",
        ),
    ),
    description=(
        "Auxiliary deferred-checkpoint disposition group (capture=False, no formal "
        "functional coverage credit): open/gap checkpoints C-FP-013, C-FP-016, "
        "C-FP-017, C-RESET, C-EXTRA-001 and scenarios S-FP-013-LRSC-MATCH, "
        "S-FP-013-LRSC-MISMATCH-INVALIDATE, S-FP-016-EXTRA-META-ERROR, "
        "S-FP-017-ECC-ERROR, S-RESET-BOUNDARY, S-EXTRA-001-UNCLASSIFIED, "
        "S-FP-010-IO-ERROR have no DUT comparator/expected until independent "
        "contracts are confirmed."
    ),
)


FORMAL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "store": STORE_COVERAGE,
    "atomic": ATOMIC_COVERAGE,
    "probe": PROBE_COVERAGE,
    "refill": REFILL_COVERAGE,
    "address": ADDRESS_COVERAGE,
    "growth": GROWTH_COVERAGE,
    "pipeline": PIPELINE_COVERAGE,
}


# ---------------------------------------------------------------------------
# Snapshot schema and sampling interface (monitor -> coverage)
# ---------------------------------------------------------------------------

# Required keys for each formal group snapshot.  Values are semantic
# (strings/int) derived from observed DUT outputs and the independent model,
# never from RTL internals.  Gated fields may be None when their Iff is false.
SNAPSHOT_FIELDS: dict[str, tuple[str, ...]] = {
    "store": (
        "outcome",
        "mask_form",
        "hit_coh",
        "miss_reason",
        "full_overwrite",
        "replay_cause",
        "readline",
    ),
    "atomic": (
        "outcome",
        "amo_cmd",
        "cas_width",
        "word_idx",
        "mask_form",
        "replay_cause",
        "write_enable",
    ),
    "probe": (
        "outcome",
        "old_coh",
        "probe_param",
        "need_data",
        "wb_param",
        "has_data",
        "wb_backpressure",
        "meta_write",
    ),
    "refill": (
        "kind",
        "new_coh",
        "error_flag",
        "pf_source",
        "access_flag",
        "tag_data_write",
    ),
    "address": (
        "request_kind",
        "set_index",
        "hit_way",
        "replace_way",
        "way_en",
    ),
    "growth": (
        "outcome",
        "btot_count",
        "next_evict_way",
        "cancel",
    ),
    "pipeline": (
        "conflict",
        "order",
    ),
}

PRIMARY_FIELD: dict[str, str] = {
    "store": "outcome",
    "atomic": "outcome",
    "probe": "outcome",
    "refill": "kind",
    "address": "request_kind",
    "growth": "outcome",
    "pipeline": "order",
}

ACTIVE_SCENARIOS: frozenset[str] = frozenset(
    {
        "S-FP-001-STORE-HIT",
        "S-FP-002-STORE-MASK",
        "S-FP-003-STORE-MISS",
        "S-FP-004-STORE-REPLAY",
        "S-FP-005-AMO-HIT",
        "S-FP-006-AMO-MISS-REFILL",
        "S-FP-006-AMO-REPLAY",
        "S-FP-014-AMOCAS-MATCH",
        "S-FP-014-AMOCAS-MISMATCH",
        "S-FP-007-PROBE-DIRTY",
        "S-FP-007-PROBE-CLEAN-DATA",
        "S-FP-007-WB-BACKPRESSURE",
        "S-FP-008-PROBE-MISS",
        "S-FP-009-REFILL-LOAD",
        "S-FP-009-REFILL-STORE",
        "S-FP-010-ERROR-FLAG",
        "S-FP-011-PREFETCH-HIT",
        "S-FP-011-PREFETCH-MISS",
        "S-FP-012-ADDR-WAY",
        "S-FP-015-BTOT-GROW",
        "S-FP-015-BTOT-SATURATE",
        "S-FP-018-SET-CONFLICT",
    }
)

DEFERRED_SCENARIOS: frozenset[str] = frozenset(
    {
        "S-FP-010-IO-ERROR",
        "S-FP-013-LRSC-MATCH",
        "S-FP-013-LRSC-MISMATCH-INVALIDATE",
        "S-FP-016-EXTRA-META-ERROR",
        "S-FP-017-ECC-ERROR",
        "S-RESET-BOUNDARY",
        "S-EXTRA-001-UNCLASSIFIED",
    }
)

ACTIVE_BEHAVIOR_GROUPS: tuple[str, ...] = (
    "G-STORE",
    "G-ATOMIC",
    "G-PROBE",
    "G-REFILL",
    "G-GROWTH",
    "G-PIPELINE",
)

DEFERRED_BEHAVIOR_GROUPS: tuple[str, ...] = (
    "G-LRSC",
    "G-ERROR",
    "G-RESET",
    "G-UNCLASSIFIED",
)


def _validate_snapshot(group_name: str, snapshot: Mapping[str, Any]) -> dict[str, Any]:
    if group_name not in FORMAL_GROUP_DEFS:
        raise KeyError(f"unknown MainPipe coverage group: {group_name!r}")
    missing = [key for key in SNAPSHOT_FIELDS[group_name] if key not in snapshot]
    if missing:
        raise KeyError(
            f"snapshot for coverage group {group_name!r} missing fields: {missing}"
        )
    return dict(snapshot)


class MainPipeCoverage:
    """Formal coverage holder and sampling API used by the env monitor.

    Formal groups are instantiated with ``capture=True`` so the ToffeeUT
    runner records them in the signed run's functional coverage report.  The
    monitor must call the matching ``sample_*`` method only after the
    checker has compared the observed transaction with the independent oracle.
    """

    def __init__(self) -> None:
        self.groups: dict[str, Any] = {
            name: definition.instantiate(f"mainpipe.{name}", capture=True)
            for name, definition in FORMAL_GROUP_DEFS.items()
        }
        self.sampled: dict[str, int] = {name: 0 for name in FORMAL_GROUP_DEFS}

    def sample(self, group_name: str, snapshot: Mapping[str, Any]) -> None:
        payload = _validate_snapshot(group_name, snapshot)
        self.groups[group_name].sample(payload)
        self.sampled[group_name] += 1

    def sample_store(self, snapshot: Mapping[str, Any]) -> None:
        self.sample("store", snapshot)

    def sample_atomic(self, snapshot: Mapping[str, Any]) -> None:
        self.sample("atomic", snapshot)

    def sample_probe(self, snapshot: Mapping[str, Any]) -> None:
        self.sample("probe", snapshot)

    def sample_refill(self, snapshot: Mapping[str, Any]) -> None:
        self.sample("refill", snapshot)

    def sample_address(self, snapshot: Mapping[str, Any]) -> None:
        self.sample("address", snapshot)

    def sample_growth(self, snapshot: Mapping[str, Any]) -> None:
        self.sample("growth", snapshot)

    def sample_pipeline(self, snapshot: Mapping[str, Any]) -> None:
        self.sample("pipeline", snapshot)

    def report(self) -> dict[str, Any]:
        return {name: group.report() for name, group in self.groups.items()}

    def reset(self) -> None:
        for group in self.groups.values():
            group.reset()
        for name in self.sampled:
            self.sampled[name] = 0


# ---------------------------------------------------------------------------
# Auxiliary self-check (capture=False groups) and consistency assertions
# ---------------------------------------------------------------------------

_SAMPLE_VECTORS: dict[str, tuple[dict[str, Any], ...]] = {
    "store": (
        {"outcome": "hit", "mask_form": "full_line", "hit_coh": "trunk", "miss_reason": None, "full_overwrite": None, "replay_cause": None, "readline": "not_issued"},
        {"outcome": "hit", "mask_form": "aligned_word", "hit_coh": "dirty", "miss_reason": None, "full_overwrite": None, "replay_cause": None, "readline": "not_issued"},
        {"outcome": "hit", "mask_form": "low_8b", "hit_coh": "trunk", "miss_reason": None, "full_overwrite": None, "replay_cause": None, "readline": "not_issued"},
        {"outcome": "hit", "mask_form": "single_byte", "hit_coh": "dirty", "miss_reason": None, "full_overwrite": None, "replay_cause": None, "readline": "issued"},
        {"outcome": "hit", "mask_form": "partial_bank", "hit_coh": "dirty", "miss_reason": None, "full_overwrite": None, "replay_cause": None, "readline": "issued"},
        {"outcome": "miss", "mask_form": "full_line", "hit_coh": None, "miss_reason": "tag_miss", "full_overwrite": 1, "replay_cause": None, "readline": None},
        {"outcome": "miss", "mask_form": "single_byte", "hit_coh": None, "miss_reason": "coh_no_permission", "full_overwrite": 0, "replay_cause": None, "readline": None},
        {"outcome": "replay", "mask_form": "single_byte", "hit_coh": None, "miss_reason": None, "full_overwrite": None, "replay_cause": "miss_ready_low", "readline": None},
        {"outcome": "replay", "mask_form": "single_byte", "hit_coh": None, "miss_reason": None, "full_overwrite": None, "replay_cause": "wbq_block", "readline": None},
    ),
    "atomic": (
        {"outcome": "amo_hit", "amo_cmd": "swap", "cas_width": None, "word_idx": 0, "mask_form": "full", "replay_cause": None, "write_enable": 1},
        {"outcome": "amo_hit", "amo_cmd": "add", "cas_width": None, "word_idx": 1, "mask_form": "partial", "replay_cause": None, "write_enable": 1},
        {"outcome": "amo_miss_refill", "amo_cmd": "swap", "cas_width": None, "word_idx": 7, "mask_form": "full", "replay_cause": None, "write_enable": 1},
        {"outcome": "amo_replay", "amo_cmd": "swap", "cas_width": None, "word_idx": 0, "mask_form": "partial", "replay_cause": "miss_ready_low", "write_enable": 0},
        {"outcome": "amo_replay", "amo_cmd": "add", "cas_width": None, "word_idx": 1, "mask_form": "full", "replay_cause": "wbq_block", "write_enable": 0},
        {"outcome": "cas_match", "amo_cmd": None, "cas_width": "b", "word_idx": 0, "mask_form": "full", "replay_cause": None, "write_enable": 1},
        {"outcome": "cas_match", "amo_cmd": None, "cas_width": "h", "word_idx": 1, "mask_form": "full", "replay_cause": None, "write_enable": 1},
        {"outcome": "cas_match", "amo_cmd": None, "cas_width": "w", "word_idx": 7, "mask_form": "full", "replay_cause": None, "write_enable": 1},
        {"outcome": "cas_match", "amo_cmd": None, "cas_width": "d", "word_idx": 3, "mask_form": "partial", "replay_cause": None, "write_enable": 1},
        {"outcome": "cas_match", "amo_cmd": None, "cas_width": "q", "word_idx": 0, "mask_form": "full", "replay_cause": None, "write_enable": 1},
        {"outcome": "cas_mismatch", "amo_cmd": None, "cas_width": "b", "word_idx": 0, "mask_form": "full", "replay_cause": None, "write_enable": 0},
        {"outcome": "cas_mismatch", "amo_cmd": None, "cas_width": "h", "word_idx": 1, "mask_form": "full", "replay_cause": None, "write_enable": 0},
        {"outcome": "cas_mismatch", "amo_cmd": None, "cas_width": "w", "word_idx": 7, "mask_form": "full", "replay_cause": None, "write_enable": 0},
        {"outcome": "cas_mismatch", "amo_cmd": None, "cas_width": "d", "word_idx": 3, "mask_form": "partial", "replay_cause": None, "write_enable": 0},
        {"outcome": "cas_mismatch", "amo_cmd": None, "cas_width": "q", "word_idx": 0, "mask_form": "full", "replay_cause": None, "write_enable": 0},
    ),
    "probe": (
        {"outcome": "hit_dirty", "old_coh": "dirty", "probe_param": "toT", "need_data": 0, "wb_param": "TtoT", "has_data": 1, "wb_backpressure": 0, "meta_write": 1},
        {"outcome": "hit_dirty", "old_coh": "dirty", "probe_param": "toB", "need_data": 1, "wb_param": "TtoB", "has_data": 1, "wb_backpressure": 1, "meta_write": 1},
        {"outcome": "hit_dirty", "old_coh": "dirty", "probe_param": "toN", "need_data": 0, "wb_param": "TtoN", "has_data": 1, "wb_backpressure": 0, "meta_write": 1},
        {"outcome": "hit_clean", "old_coh": "trunk", "probe_param": "toT", "need_data": 1, "wb_param": "TtoT", "has_data": 1, "wb_backpressure": 0, "meta_write": 0},
        {"outcome": "hit_clean", "old_coh": "trunk", "probe_param": "toB", "need_data": 0, "wb_param": "TtoB", "has_data": 0, "wb_backpressure": 0, "meta_write": 1},
        {"outcome": "hit_clean", "old_coh": "trunk", "probe_param": "toN", "need_data": 1, "wb_param": "TtoN", "has_data": 1, "wb_backpressure": 0, "meta_write": 1},
        {"outcome": "hit_clean", "old_coh": "branch", "probe_param": "toB", "need_data": 0, "wb_param": "TtoB", "has_data": 0, "wb_backpressure": 0, "meta_write": 0},
        {"outcome": "hit_clean", "old_coh": "branch", "probe_param": "toN", "need_data": 1, "wb_param": "TtoN", "has_data": 1, "wb_backpressure": 0, "meta_write": 1},
        {"outcome": "miss", "old_coh": None, "probe_param": None, "need_data": None, "wb_param": "NtoN", "has_data": 0, "wb_backpressure": None, "meta_write": None},
    ),
    "refill": (
        {"kind": "load_refill", "new_coh": "trunk", "error_flag": "none", "pf_source": None, "access_flag": None, "tag_data_write": 1},
        {"kind": "load_refill", "new_coh": "trunk", "error_flag": "denied", "pf_source": None, "access_flag": None, "tag_data_write": 1},
        {"kind": "load_refill", "new_coh": "trunk", "error_flag": "corrupt", "pf_source": None, "access_flag": None, "tag_data_write": 1},
        {"kind": "store_refill", "new_coh": "dirty", "error_flag": "none", "pf_source": None, "access_flag": None, "tag_data_write": 1},
        {"kind": "prefetch_hit", "new_coh": None, "error_flag": None, "pf_source": None, "access_flag": 1, "tag_data_write": 0},
        {"kind": "prefetch_miss", "new_coh": None, "error_flag": None, "pf_source": 1, "access_flag": 1, "tag_data_write": 1},
        {"kind": "prefetch_miss", "new_coh": None, "error_flag": None, "pf_source": 0, "access_flag": 1, "tag_data_write": 1},
    ),
    "address": (
        {"request_kind": "store_hit", "set_index": 0, "hit_way": 0, "replace_way": None, "way_en": 1},
        {"request_kind": "store_hit", "set_index": 5, "hit_way": 1, "replace_way": None, "way_en": 2},
        {"request_kind": "amo_hit", "set_index": 250, "hit_way": 2, "replace_way": None, "way_en": 4},
        {"request_kind": "amo_hit", "set_index": 255, "hit_way": 3, "replace_way": None, "way_en": 8},
        {"request_kind": "refill", "set_index": 0, "hit_way": None, "replace_way": 0, "way_en": 1},
        {"request_kind": "refill", "set_index": 5, "hit_way": None, "replace_way": 1, "way_en": 2},
        {"request_kind": "refill", "set_index": 250, "hit_way": None, "replace_way": 2, "way_en": 4},
        {"request_kind": "refill", "set_index": 255, "hit_way": None, "replace_way": 3, "way_en": 8},
    ),
    "growth": (
        {"outcome": "grow", "btot_count": 0, "next_evict_way": 1, "cancel": 0},
        {"outcome": "grow", "btot_count": 1, "next_evict_way": 2, "cancel": 0},
        {"outcome": "grow", "btot_count": 2, "next_evict_way": 4, "cancel": 0},
        {"outcome": "grow", "btot_count": 2, "next_evict_way": 2, "cancel": 0},
        {"outcome": "saturate", "btot_count": 3, "next_evict_way": 8, "cancel": 1},
        {"outcome": "saturate", "btot_count": 4, "next_evict_way": 0, "cancel": 1},
    ),
    "pipeline": (
        {"conflict": 0, "order": "in_order"},
        {"conflict": 1, "order": "in_order"},
    ),
}


def _parse_spec_scenarios() -> tuple[set[str], set[str]]:
    """Parse active/deferred scenario IDs from the verification spec YAML."""
    path = Path(__file__).resolve().parent / "docs/spec/verification/MainPipe.md"
    text = path.read_text(encoding="utf-8")
    active: set[str] = set()
    deferred: set[str] = set()
    in_scenarios = False
    current: str | None = None
    for line in text.splitlines():
        if line.startswith("scenarios:"):
            in_scenarios = True
            continue
        if in_scenarios and line and not line.startswith(" "):
            in_scenarios = False
        if not in_scenarios:
            continue
        match = re.match(r"^  - id:\s*(\S+)\s*$", line)
        if match:
            current = match.group(1)
            continue
        match = re.match(r"^    status:\s*(\S+)\s*$", line)
        if match and current:
            if match.group(1) == "active":
                active.add(current)
            elif match.group(1) == "deferred":
                deferred.add(current)
            current = None
    return active, deferred


def _parse_design_checkpoints() -> set[str]:
    """Parse checkpoint IDs from the design spec YAML."""
    path = Path(__file__).resolve().parent / "docs/spec/design/MainPipe.md"
    text = path.read_text(encoding="utf-8")
    checkpoints: set[str] = set()
    in_checkpoints = False
    for line in text.splitlines():
        if line.startswith("checkpoints:"):
            in_checkpoints = True
            continue
        if in_checkpoints and line and not line.startswith(" "):
            in_checkpoints = False
        if not in_checkpoints:
            continue
        match = re.match(r"^  - id:\s*(\S+)\s*$", line)
        if match:
            checkpoints.add(match.group(1))
    return checkpoints


def _all_group_defs() -> list[CoverGroupDef]:
    return list(FORMAL_GROUP_DEFS.values()) + [DEFERRED_DISPOSITION]


def _check_traceability() -> None:
    active, deferred = _parse_spec_scenarios()
    if active != set(ACTIVE_SCENARIOS):
        raise AssertionError(
            f"active scenario set mismatch: spec-only={sorted(active - set(ACTIVE_SCENARIOS))} "
            f"coverage-only={sorted(set(ACTIVE_SCENARIOS) - active)}"
        )
    if deferred != set(DEFERRED_SCENARIOS):
        raise AssertionError(
            f"deferred scenario set mismatch: spec-only={sorted(deferred - set(DEFERRED_SCENARIOS))} "
            f"coverage-only={sorted(set(DEFERRED_SCENARIOS) - deferred)}"
        )
    all_group_text = " ".join(
        [definition.description for definition in _all_group_defs()]
        + [
            point.description
            for definition in _all_group_defs()
            for point in definition.points
        ]
    )
    missing = sorted(scenario for scenario in ACTIVE_SCENARIOS if scenario not in all_group_text)
    if missing:
        raise AssertionError(f"active scenarios missing from coverage descriptions: {missing}")
    missing_deferred = sorted(
        scenario for scenario in DEFERRED_SCENARIOS if scenario not in all_group_text
    )
    if missing_deferred:
        raise AssertionError(
            f"deferred scenarios missing from coverage descriptions: {missing_deferred}"
        )
    design_checkpoints = _parse_design_checkpoints()
    point_checkpoints: set[str] = set()
    id_pattern = re.compile(r"^(?:C-FP-\d+|C-RESET|C-EXTRA-\d+)$")
    for definition in _all_group_defs():
        if not definition.points:
            raise AssertionError(f"group {definition.name!r} has no cover points")
        for point in definition.points:
            description = point.description or ""
            if not id_pattern.match(description):
                raise AssertionError(
                    f"point {definition.name}.{point.name} description {description!r} "
                    "must be an exact checkpoint ID"
                )
            point_checkpoints.add(description)
            if not point.bins:
                raise AssertionError(
                    f"point {definition.name}.{point.name} has no bins"
                )
    if point_checkpoints != design_checkpoints:
        raise AssertionError(
            "checkpoint mapping mismatch: "
            f"design-only={sorted(design_checkpoints - point_checkpoints)} "
            f"coverage-only={sorted(point_checkpoints - design_checkpoints)}"
        )
    for definition in _all_group_defs():
        if definition.goal != 100.0:
            raise AssertionError(
                f"group {definition.name!r} goal must stay 100.0, got {definition.goal}"
            )
        for point in definition.points:
            if point.goal != 100.0:
                raise AssertionError(
                    f"point {definition.name}.{point.name} goal must stay 100.0, got {point.goal}"
                )
            if point.weight != 1:
                raise AssertionError(
                    f"point {definition.name}.{point.name} weight must stay 1, got {point.weight}"
                )
        for cross in definition.crosses:
            if cross.goal != 100.0 or cross.weight != 1 or cross.at_least != 1:
                raise AssertionError(
                    f"cross {definition.name}.{cross.name} goal/weight/at_least changed: "
                    f"{cross.goal}/{cross.weight}/{cross.at_least}"
                )


def run_coverage_selfcheck() -> dict[str, Any]:
    """Run local capture=False coverage self-checks and consistency assertions.

    Returns a small summary dict; raises AssertionError on any mismatch.  The
    auxiliary groups are isolated from formal capture and never contribute to
    the signed run's functional coverage JSON.
    """
    _check_traceability()
    summary: dict[str, Any] = {}
    for name, definition in FORMAL_GROUP_DEFS.items():
        vectors = _SAMPLE_VECTORS[name]
        group = definition.instantiate(f"mainpipe.selfcheck.{name}", capture=False)
        for vector in vectors:
            payload = _validate_snapshot(name, vector)
            group.sample(payload)
        report = group.report()
        if not report["goal_met"]:
            raise AssertionError(
                f"selfcheck group {name!r} not 100%: coverage={report['coverage']}"
            )
        if report["illegal_hits"]:
            raise AssertionError(f"selfcheck group {name!r} has illegal hits")
        if report["samples"] != len(vectors):
            raise AssertionError(
                f"selfcheck group {name!r} sample count {report['samples']} != {len(vectors)}"
            )
        # Negative control: a wrong/out-of-domain value must not hit any bin of
        # the primary point (proves the bin matcher distinguishes correct from
        # representative wrong input).
        primary = PRIMARY_FIELD[name]
        before = {
            point["name"]: dict(point["counts"]) for point in report["points"]
        }[primary]
        bad = dict(vectors[0])
        bad[primary] = "__selfcheck_out_of_domain__"
        group.sample(bad)
        after_report = group.report()
        after = {
            point["name"]: dict(point["counts"]) for point in after_report["points"]
        }[primary]
        if after != before:
            raise AssertionError(
                f"selfcheck negative control failed for {name!r}.{primary}: {before} -> {after}"
            )
        summary[name] = {
            "vectors": len(vectors),
            "coverage": report["coverage"],
            "goal_met": report["goal_met"],
            "negative_control": "rejected",
        }
    deferred_group = DEFERRED_DISPOSITION.instantiate(
        "mainpipe.selfcheck.deferred_disposition", capture=False
    )
    deferred_vectors = (
        {
            "lrsc": "match_open",
            "extra_meta_error": "open_contract",
            "ecc_error": "open_contract",
            "reset_boundary": "open_contract",
            "unclassified": "open_contract",
        },
        {
            "lrsc": "mismatch_invalidate_open",
            "extra_meta_error": "open_contract",
            "ecc_error": "open_contract",
            "reset_boundary": "open_contract",
            "unclassified": "open_contract",
        },
    )
    for vector in deferred_vectors:
        deferred_group.sample(vector)
    deferred_report = deferred_group.report()
    if not deferred_report["goal_met"] or deferred_report["illegal_hits"]:
        raise AssertionError("selfcheck deferred disposition group failed")
    summary["deferred_disposition"] = {
        "vectors": len(deferred_vectors),
        "coverage": deferred_report["coverage"],
        "goal_met": deferred_report["goal_met"],
        "negative_control": "not_applicable",
    }
    return summary


__all__ = [
    "FORMAL_GROUP_DEFS",
    "DEFERRED_DISPOSITION",
    "SNAPSHOT_FIELDS",
    "ACTIVE_SCENARIOS",
    "DEFERRED_SCENARIOS",
    "MainPipeCoverage",
    "run_coverage_selfcheck",
]
