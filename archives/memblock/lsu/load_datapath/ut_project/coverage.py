"""Functional coverage model for LoadUnitDataPath.

The model is organized by the eight behavior families declared in
docs/spec/design/LoadUnitDataPath.md and docs/spec/verification/LoadUnitDataPath.md:

- G-CLK-RST / C-CLK-RST / LDP-CLK-RST
- G-PIPE    / C-PIPE    / LDP-PIPE
- G-MERGE   / C-MERGE   / LDP-MERGE
- G-SHIFT   / C-SHIFT   / LDP-SHIFT
- G-TAIL    / C-TAIL    / LDP-TAIL
- G-EXT     / C-EXT     / LDP-EXT
- G-UNKNOWN / C-UNKNOWN / LDP-UNKNOWN
- G-DOMAIN  / C-DOMAIN  / LDP-DOMAIN

Each formal cover group corresponds to one behavior family. Its scenario point
contains one bin per active verification scenario (S-*), and the remaining points
describe the public-port observations that the independent model/checker compares
on the shadow S3 valid beat:

- S1 metadata accepted on the rising edge where io_s1Meta_valid=1
- S2 responses aligned to the transaction in its S2 cycle
- S3 outputs io_s3ShiftData[127:0] and io_s3ShiftAndExtData[127:0]

Coverage bins only record sampling of observed transactions; they never replace
the independent expected-value comparison or the completion obligation. Deferred,
gap, na and out-of-domain scenarios are intentionally not turned into required
bins; they remain tracked in the verification specification.

Sampling is transaction-level: the monitor/checker consumption path captures one
immutable snapshot per transaction/beat, compares it against the independent
model, and only then calls the matching sample_* helper below. This keeps the
check and the coverage sample on the same observed data and on the same phase.

The auxiliary SELFTEST_COVERAGE_DEF group is instantiated with capture=False for
local sampling and report() assertions in self-tests; it is never part of the
formal functional coverage JSON.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bin, CoverGroup, CoverGroupDef, CoverPointDef, CrossDef


# ---------------------------------------------------------------------------
# Contract identifiers (kept verbatim from the design/verification specs)
# ---------------------------------------------------------------------------

BEHAVIOR_REQUIREMENTS = {
    "G-CLK-RST": "LDP-CLK-RST",
    "G-PIPE": "LDP-PIPE",
    "G-MERGE": "LDP-MERGE",
    "G-SHIFT": "LDP-SHIFT",
    "G-TAIL": "LDP-TAIL",
    "G-EXT": "LDP-EXT",
    "G-UNKNOWN": "LDP-UNKNOWN",
    "G-DOMAIN": "LDP-DOMAIN",
}

BEHAVIOR_CHECKPOINTS = {
    "G-CLK-RST": "C-CLK-RST",
    "G-PIPE": "C-PIPE",
    "G-MERGE": "C-MERGE",
    "G-SHIFT": "C-SHIFT",
    "G-TAIL": "C-TAIL",
    "G-EXT": "C-EXT",
    "G-UNKNOWN": "C-UNKNOWN",
    "G-DOMAIN": "C-DOMAIN",
}

ACTIVE_SCENARIOS = {
    "G-CLK-RST": ("S-RST-INFLIGHT", "S-RST-EMPTY"),
    "G-PIPE": ("S-PIPE-B2B", "S-PIPE-BUBBLE"),
    "G-MERGE": (
        "S-MERGE-PRIO",
        "S-MERGE-NC-MMIO",
        "S-MERGE-RAW-SEL",
        "S-MERGE-TLD",
        "S-MERGE-NO-RESP",
    ),
    "G-SHIFT": ("S-SHIFT-OFFSETS", "S-SHIFT-PATTERNS"),
    "G-TAIL": ("S-TAIL-PAIR",),
    "G-EXT": (
        "S-EXT-ZERO",
        "S-EXT-SIGN",
        "S-EXT-PASS64",
        "S-EXT-NANBOX",
        "S-EXT-FPWEN-PAIR",
    ),
    "G-UNKNOWN": ("S-UNKNOWN-OBS",),
    "G-DOMAIN": ("S-DOMAIN-LEGAL",),
}

# Globally unique integer codes used by the per-group scenario cover point.
SCENARIO_CODES = {
    scenario: index
    for index, scenario in enumerate(
        scenario
        for group in BEHAVIOR_REQUIREMENTS
        for scenario in ACTIVE_SCENARIOS[group]
    )
}

# Field value maps used by the sampling helpers. The values are the scalar
# values matched by the corresponding CoverPointDef bins.
RESET_CONTEXT = {"empty_idle": 0, "inflight": 1}
RESET_RECOVERY = {
    "pre_reset_valid_compared": 0,
    "shadow_valid_cleared": 1,
    "post_reset_new_txn_compared": 2,
}
TRAFFIC_PATTERN = {
    "back_to_back": 0,
    "single_bubble": 1,
    "multi_bubble": 2,
}
BEAT_KIND = {"valid_compared": 0, "bubble_no_compare": 1}
MERGE_CASE = {
    "sq_over_nc": 0,
    "nc_over_sbuffer": 1,
    "sbuffer_over_mshr": 2,
    "mshr_over_tld": 3,
    "tld_over_rawdata": 4,
    "raw_only_no_forward": 5,
    "other_gating_or_single_source": 6,
}
BYTE_BOUNDARY = {
    "byte_0": 0,
    "byte_7": 7,
    "byte_8": 8,
    "byte_15": 15,
    "all_16": 16,
}
REPLAY_COMBO = {
    "nc1_mmio0": 0,
    "nc0_mmio1": 1,
    "nc0_mmio0": 2,
    "nc1_mmio1": 3,
}
RAW_SELECT = {"dcache": 0, "uncache_bypass": 1}
TLD_CASE = {
    "tld_valid_whole": 0,
    "tld_valid_partial": 1,
    "tld_valid0_negative": 2,
}
NO_RESP_RAW = {
    "raw_only_dcache": 0,
    "raw_only_uncache": 1,
    "not_raw_only": 2,
}
DATA_PATTERN = {
    "alternating_aa": 0,
    "alternating_55": 1,
    "msb_set": 2,
    "msb_clear": 3,
    "unique_bytes": 4,
}
PAIR_PHASE = {"head": 0, "tail": 1}
TAIL_MERGE_MODE = {
    "head_beat_shift": 0,
    "tail_offset0_head_only": 1,
    "tail_offset1_15_shift": 2,
}
EXT_CLASS = {
    "zero8": 0,
    "zero16": 1,
    "zero32": 2,
    "pass64": 3,
    "sign8": 4,
    "sign16": 5,
    "sign32": 6,
    "nanbox16": 7,
    "nanbox32": 8,
}
FPWEN_PAIR = {
    "op_0x02_fp0": 0,
    "op_0x02_fp1": 1,
    "op_0x04_fp0": 2,
    "op_0x04_fp1": 3,
    "op_0x42_fp0": 4,
    "op_0x42_fp1": 5,
    "op_0x44_fp0": 6,
    "op_0x44_fp1": 7,
    "non_alias": 8,
}
TXN_KIND = {"mixed_response": 0, "rawdata_only": 1}


# ---------------------------------------------------------------------------
# Formal cover groups, one per behavior family
# ---------------------------------------------------------------------------

CLK_RST_COVERAGE = CoverGroupDef(
    "ldp_clk_rst",
    points=(
        CoverPointDef(
            "scenario",
            {
                "S-RST-INFLIGHT": Bin.values(SCENARIO_CODES["S-RST-INFLIGHT"]),
                "S-RST-EMPTY": Bin.values(SCENARIO_CODES["S-RST-EMPTY"]),
            },
            description="C-CLK-RST scenarios S-RST-INFLIGHT, S-RST-EMPTY",
        ),
        CoverPointDef(
            "reset_context",
            {
                "empty_idle": Bin.values(RESET_CONTEXT["empty_idle"]),
                "inflight": Bin.values(RESET_CONTEXT["inflight"]),
            },
            description=(
                "C-CLK-RST reset context observed on public valid history: "
                "empty/idle vs accepted transaction in flight"
            ),
        ),
        CoverPointDef(
            "reset_recovery",
            {
                "pre_reset_valid_compared": Bin.values(
                    RESET_RECOVERY["pre_reset_valid_compared"]
                ),
                "shadow_valid_cleared": Bin.values(RESET_RECOVERY["shadow_valid_cleared"]),
                "post_reset_new_txn_compared": Bin.values(
                    RESET_RECOVERY["post_reset_new_txn_compared"]
                ),
            },
            description=(
                "C-CLK-RST recovery observations: pre-reset valid beat, shadow "
                "S2/S3 valid cleared, post-reset new transaction compared"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "scenario_x_reset_context",
            ("scenario", "reset_context"),
            include=(
                ("S-RST-INFLIGHT", "inflight"),
                ("S-RST-EMPTY", "empty_idle"),
            ),
            description="C-CLK-RST each reset scenario in its legal history context",
        ),
    ),
    goal=100.0,
    description=(
        "G-CLK-RST / LDP-CLK-RST / C-CLK-RST: reset in flight or empty history; "
        "observes public io_s1Meta_valid/reset history and S3 outputs only on "
        "shadow S3 valid beats."
    ),
)


PIPE_COVERAGE = CoverGroupDef(
    "ldp_pipe",
    points=(
        CoverPointDef(
            "scenario",
            {
                "S-PIPE-B2B": Bin.values(SCENARIO_CODES["S-PIPE-B2B"]),
                "S-PIPE-BUBBLE": Bin.values(SCENARIO_CODES["S-PIPE-BUBBLE"]),
            },
            description="C-PIPE scenarios S-PIPE-B2B, S-PIPE-BUBBLE",
        ),
        CoverPointDef(
            "traffic_pattern",
            {
                "back_to_back": Bin.values(TRAFFIC_PATTERN["back_to_back"]),
                "single_bubble": Bin.values(TRAFFIC_PATTERN["single_bubble"]),
                "multi_bubble": Bin.values(TRAFFIC_PATTERN["multi_bubble"]),
            },
            description=(
                "C-PIPE accepted traffic pattern: consecutive valid beats, single "
                "bubble and multi-cycle bubble"
            ),
        ),
        CoverPointDef(
            "beat_kind",
            {
                "valid_compared": Bin.values(BEAT_KIND["valid_compared"]),
                "bubble_no_compare": Bin.values(BEAT_KIND["bubble_no_compare"]),
            },
            description=(
                "C-PIPE shadow pipeline beat classification: valid beat compared "
                "on fixed 2-cycle delay vs bubble beat with no payload compare"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "scenario_x_traffic_pattern",
            ("scenario", "traffic_pattern"),
            include=(
                ("S-PIPE-B2B", "back_to_back"),
                ("S-PIPE-BUBBLE", "single_bubble"),
                ("S-PIPE-BUBBLE", "multi_bubble"),
            ),
            description="C-PIPE scenario coverage of legal traffic histories",
        ),
        CrossDef(
            "scenario_x_beat_kind",
            ("scenario", "beat_kind"),
            include=(
                ("S-PIPE-B2B", "valid_compared"),
                ("S-PIPE-BUBBLE", "valid_compared"),
                ("S-PIPE-BUBBLE", "bubble_no_compare"),
            ),
            description="C-PIPE valid/bubble beat coverage per scenario",
        ),
    ),
    goal=100.0,
    description=(
        "G-PIPE / LDP-PIPE / C-PIPE: fixed 2-cycle S1->S2->S3 pipeline, "
        "accepted transaction identity and bubble holding; observes public "
        "io_s1Meta_valid history and S3 outputs on shadow S3 valid beats."
    ),
)


def _cross_include_only(name, points, dimensions, include, description):
    """Build a cross whose required bins are exactly include.

    Other combinations of the participating points are marked ignore so that
    legal samples outside the required subset are not reported as unmatched.
    """
    combos = [()]
    for names in dimensions:
        combos = [combo + (bin_name,) for combo in combos for bin_name in names]
    include_set = set(include)
    ignore = tuple(combo for combo in combos if combo not in include_set)
    return CrossDef(
        name,
        points,
        include=tuple(include),
        ignore=ignore,
        description=description,
    )


MERGE_COVERAGE = CoverGroupDef(
    "ldp_merge",
    points=(
        CoverPointDef(
            "scenario",
            {name: Bin.values(SCENARIO_CODES[name]) for name in ACTIVE_SCENARIOS["G-MERGE"]},
            description=(
                "C-MERGE scenarios S-MERGE-PRIO, S-MERGE-NC-MMIO, "
                "S-MERGE-RAW-SEL, S-MERGE-TLD, S-MERGE-NO-RESP"
            ),
        ),
        CoverPointDef(
            "merge_case",
            {
                "sq_over_nc": Bin.values(MERGE_CASE["sq_over_nc"]),
                "nc_over_sbuffer": Bin.values(MERGE_CASE["nc_over_sbuffer"]),
                "sbuffer_over_mshr": Bin.values(MERGE_CASE["sbuffer_over_mshr"]),
                "mshr_over_tld": Bin.values(MERGE_CASE["mshr_over_tld"]),
                "tld_over_rawdata": Bin.values(MERGE_CASE["tld_over_rawdata"]),
                "raw_only_no_forward": Bin.values(MERGE_CASE["raw_only_no_forward"]),
                "other_gating_or_single_source": Bin.values(
                    MERGE_CASE["other_gating_or_single_source"]
                ),
            },
            description=(
                "C-MERGE six-priority adjacent overlaps sq>nc>sbuffer>mshr>tld>rawData "
                "plus raw-only and NC/MMIO gating cases"
            ),
        ),
        CoverPointDef(
            "byte_boundary",
            {
                "byte_0": Bin.values(BYTE_BOUNDARY["byte_0"]),
                "byte_7": Bin.values(BYTE_BOUNDARY["byte_7"]),
                "byte_8": Bin.values(BYTE_BOUNDARY["byte_8"]),
                "byte_15": Bin.values(BYTE_BOUNDARY["byte_15"]),
                "all_16": Bin.values(BYTE_BOUNDARY["all_16"]),
            },
            description=(
                "C-MERGE byte boundaries j=0/7/8/15 and full 16-byte overlap; "
                "byte j maps to [8j+7:8j]"
            ),
        ),
        CoverPointDef(
            "replay_combo",
            {
                "nc1_mmio0": Bin.values(REPLAY_COMBO["nc1_mmio0"]),
                "nc0_mmio1": Bin.values(REPLAY_COMBO["nc0_mmio1"]),
                "nc0_mmio0": Bin.values(REPLAY_COMBO["nc0_mmio0"]),
                "nc1_mmio1": Bin.values(REPLAY_COMBO["nc1_mmio1"]),
            },
            description=(
                "C-MERGE isNCReplay/isMMIOReplay paired controls S-MERGE-NC-MMIO "
                "and S-MERGE-RAW-SEL"
            ),
        ),
        CoverPointDef(
            "raw_select",
            {
                "dcache": Bin.values(RAW_SELECT["dcache"]),
                "uncache_bypass": Bin.values(RAW_SELECT["uncache_bypass"]),
            },
            description=(
                "C-MERGE rawData selection (isNCReplay || isMMIOReplay) ? "
                "uncacheBypass : dcache"
            ),
        ),
        CoverPointDef(
            "tld_case",
            {
                "tld_valid_whole": Bin.values(TLD_CASE["tld_valid_whole"]),
                "tld_valid_partial": Bin.values(TLD_CASE["tld_valid_partial"]),
                "tld_valid0_negative": Bin.values(TLD_CASE["tld_valid0_negative"]),
            },
            description=(
                "C-MERGE TLD valid whole-beat select, higher-priority partial "
                "mask overlay, and valid=0 non-zero data negative control"
            ),
        ),
        CoverPointDef(
            "no_resp_raw",
            {
                "raw_only_dcache": Bin.values(NO_RESP_RAW["raw_only_dcache"]),
                "raw_only_uncache": Bin.values(NO_RESP_RAW["raw_only_uncache"]),
                "not_raw_only": Bin.values(NO_RESP_RAW["not_raw_only"]),
            },
            description=(
                "C-MERGE legal no-response mask=0 rawData-only domain "
                "(S-MERGE-NO-RESP) vs transactions with forward sources"
            ),
        ),
    ),
    crosses=(
        _cross_include_only(
            "scenario_x_merge_case",
            ("scenario", "merge_case"),
            (ACTIVE_SCENARIOS["G-MERGE"], tuple(MERGE_CASE)),
            include=(
                ("S-MERGE-PRIO", "sq_over_nc"),
                ("S-MERGE-PRIO", "nc_over_sbuffer"),
                ("S-MERGE-PRIO", "sbuffer_over_mshr"),
                ("S-MERGE-PRIO", "mshr_over_tld"),
                ("S-MERGE-PRIO", "tld_over_rawdata"),
                ("S-MERGE-NO-RESP", "raw_only_no_forward"),
                ("S-MERGE-NC-MMIO", "other_gating_or_single_source"),
                ("S-MERGE-RAW-SEL", "raw_only_no_forward"),
                ("S-MERGE-TLD", "tld_over_rawdata"),
                ("S-MERGE-TLD", "other_gating_or_single_source"),
            ),
            description="C-MERGE scenario-specific merge case obligations",
        ),
        _cross_include_only(
            "scenario_x_byte_boundary",
            ("scenario", "byte_boundary"),
            (ACTIVE_SCENARIOS["G-MERGE"], tuple(BYTE_BOUNDARY)),
            include=(
                ("S-MERGE-PRIO", "byte_0"),
                ("S-MERGE-PRIO", "byte_7"),
                ("S-MERGE-PRIO", "byte_8"),
                ("S-MERGE-PRIO", "byte_15"),
                ("S-MERGE-PRIO", "all_16"),
            ),
            description="C-MERGE priority overlap byte boundaries j=0/7/8/15 and all 16",
        ),
        _cross_include_only(
            "scenario_x_tld_case",
            ("scenario", "tld_case"),
            (ACTIVE_SCENARIOS["G-MERGE"], tuple(TLD_CASE)),
            include=(
                ("S-MERGE-TLD", "tld_valid_whole"),
                ("S-MERGE-TLD", "tld_valid_partial"),
                ("S-MERGE-TLD", "tld_valid0_negative"),
            ),
            description="C-MERGE TLD whole/partial/valid=0 negative controls",
        ),
        _cross_include_only(
            "scenario_x_no_resp_raw",
            ("scenario", "no_resp_raw"),
            (ACTIVE_SCENARIOS["G-MERGE"], tuple(NO_RESP_RAW)),
            include=(
                ("S-MERGE-NO-RESP", "raw_only_dcache"),
                ("S-MERGE-NO-RESP", "raw_only_uncache"),
            ),
            description="C-MERGE no-response domain covers both rawData selections",
        ),
        _cross_include_only(
            "scenario_x_replay_combo",
            ("scenario", "replay_combo"),
            (ACTIVE_SCENARIOS["G-MERGE"], tuple(REPLAY_COMBO)),
            include=(
                ("S-MERGE-NC-MMIO", "nc1_mmio0"),
                ("S-MERGE-NC-MMIO", "nc0_mmio1"),
                ("S-MERGE-NC-MMIO", "nc0_mmio0"),
                ("S-MERGE-RAW-SEL", "nc1_mmio0"),
                ("S-MERGE-RAW-SEL", "nc0_mmio1"),
                ("S-MERGE-RAW-SEL", "nc0_mmio0"),
                ("S-MERGE-RAW-SEL", "nc1_mmio1"),
            ),
            description="C-MERGE NC/MMIO paired controls and rawData selection replay combinations",
        ),
        _cross_include_only(
            "replay_combo_x_raw_select",
            ("replay_combo", "raw_select"),
            (tuple(REPLAY_COMBO), tuple(RAW_SELECT)),
            include=(
                ("nc1_mmio0", "uncache_bypass"),
                ("nc0_mmio1", "uncache_bypass"),
                ("nc0_mmio0", "dcache"),
                ("nc1_mmio1", "uncache_bypass"),
            ),
            description="C-MERGE rawData selection rule for every replay combination",
        ),
    ),
    goal=100.0,
    description=(
        "G-MERGE / LDP-MERGE / C-MERGE: S2 byte-wise six-priority merge and "
        "rawData selection; observes public S2 mask/data/valid/rawData inputs "
        "and S3 output bytes on shadow S3 valid beats."
    ),
)


SHIFT_COVERAGE = CoverGroupDef(
    "ldp_shift",
    points=(
        CoverPointDef(
            "scenario",
            {name: Bin.values(SCENARIO_CODES[name]) for name in ACTIVE_SCENARIOS["G-SHIFT"]},
            description="C-SHIFT scenarios S-SHIFT-OFFSETS, S-SHIFT-PATTERNS",
        ),
        CoverPointDef(
            "bank_offset",
            {f"offset_{offset}": Bin.values(offset) for offset in range(16)},
            description=(
                "C-SHIFT bankOffset 0..15 one-hot logical right shift by 8*bankOffset "
                "with high zero fill"
            ),
        ),
        CoverPointDef(
            "boundary_offset",
            {
                "offset_0": Bin.values(0),
                "offset_1": Bin.values(1),
                "offset_8": Bin.values(8),
                "offset_15": Bin.values(15),
            },
            source="bank_offset",
            description="C-SHIFT boundary bankOffset 0/1/8/15 for pattern differentiation",
        ),
        CoverPointDef(
            "data_pattern",
            {
                "alternating_aa": Bin.values(DATA_PATTERN["alternating_aa"]),
                "alternating_55": Bin.values(DATA_PATTERN["alternating_55"]),
                "msb_set": Bin.values(DATA_PATTERN["msb_set"]),
                "msb_clear": Bin.values(DATA_PATTERN["msb_clear"]),
                "unique_bytes": Bin.values(DATA_PATTERN["unique_bytes"]),
            },
            description=(
                "C-SHIFT data patterns: alternating 0xAA/0x55, msb set/clear, "
                "per-byte unique values"
            ),
        ),
    ),
    crosses=(
        _cross_include_only(
            "boundary_offset_x_data_pattern",
            ("boundary_offset", "data_pattern"),
            (
                ("offset_0", "offset_1", "offset_8", "offset_15"),
                tuple(DATA_PATTERN),
            ),
            include=tuple(
                (offset, pattern)
                for offset in ("offset_0", "offset_1", "offset_8", "offset_15")
                for pattern in DATA_PATTERN
            ),
            description="C-SHIFT boundary offsets 0/1/8/15 crossed with all data patterns",
        ),
    ),
    goal=100.0,
    description=(
        "G-SHIFT / LDP-SHIFT / C-SHIFT: non-tail logical right shift by "
        "8*bankOffset; observes public S3 output io_s3ShiftData on shadow S3 "
        "valid beats with independent shift formula."
    ),
)


TAIL_COVERAGE = CoverGroupDef(
    "ldp_tail",
    points=(
        CoverPointDef(
            "scenario",
            {name: Bin.values(SCENARIO_CODES[name]) for name in ACTIVE_SCENARIOS["G-TAIL"]},
            description="C-TAIL scenario S-TAIL-PAIR",
        ),
        CoverPointDef(
            "head_offset",
            {f"offset_{offset}": Bin.values(offset) for offset in range(16)},
            description=(
                "C-TAIL candidate head bankOffset 0/1/8/15 boundaries and 1..15 "
                "one-hot tail select scan"
            ),
        ),
        CoverPointDef(
            "pair_phase",
            {
                "head": Bin.values(PAIR_PHASE["head"]),
                "tail": Bin.values(PAIR_PHASE["tail"]),
            },
            description="C-TAIL head and tail S3 valid beats each compared independently",
        ),
        CoverPointDef(
            "merge_mode",
            {
                "head_beat_shift": Bin.values(TAIL_MERGE_MODE["head_beat_shift"]),
                "tail_offset0_head_only": Bin.values(
                    TAIL_MERGE_MODE["tail_offset0_head_only"]
                ),
                "tail_offset1_15_shift": Bin.values(
                    TAIL_MERGE_MODE["tail_offset1_15_shift"]
                ),
            },
            description=(
                "C-TAIL head shift vs tail head-only at offset 0 vs tail left-shift "
                "merge at offset 1..15"
            ),
        ),
    ),
    crosses=(
        _cross_include_only(
            "head_offset_x_pair_phase",
            ("head_offset", "pair_phase"),
            (tuple(f"offset_{offset}" for offset in range(16)), ("head", "tail")),
            include=tuple(
                (f"offset_{offset}", phase)
                for offset in range(16)
                for phase in ("head", "tail")
            ),
            description=(
                "C-TAIL head and tail valid beats for every candidate head bankOffset "
                "0..15"
            ),
        ),
        _cross_include_only(
            "pair_phase_x_merge_mode",
            ("pair_phase", "merge_mode"),
            (("head", "tail"), tuple(TAIL_MERGE_MODE)),
            include=(
                ("head", "head_beat_shift"),
                ("tail", "tail_offset0_head_only"),
                ("tail", "tail_offset1_15_shift"),
            ),
            description="C-TAIL head/tail phase merge modes",
        ),
    ),
    goal=100.0,
    description=(
        "G-TAIL / LDP-TAIL / C-TAIL: candidate head/tail pair merge using previous "
        "head s4ShiftHead and latched head bankOffset; observes public S3 outputs "
        "on each head/tail shadow S3 valid beat; pairing/range open items remain "
        "recorded in the verification spec."
    ),
)


EXT_FU_OP_VALUES = (
    0x00,
    0x02,
    0x04,
    0x06,
    0x10,
    0x12,
    0x14,
    0x40,
    0x42,
    0x44,
    0x46,
    0x50,
    0x52,
    0x54,
    0x72,
    0x74,
)


def _op_bin(op: int) -> str:
    return f"op_0x{op:02X}"


EXT_COVERAGE = CoverGroupDef(
    "ldp_ext",
    points=(
        CoverPointDef(
            "scenario",
            {name: Bin.values(SCENARIO_CODES[name]) for name in ACTIVE_SCENARIOS["G-EXT"]},
            description=(
                "C-EXT scenarios S-EXT-ZERO, S-EXT-SIGN, S-EXT-PASS64, "
                "S-EXT-NANBOX, S-EXT-FPWEN-PAIR"
            ),
        ),
        CoverPointDef(
            "ext_class",
            {name: Bin.values(code) for name, code in EXT_CLASS.items()},
            description=(
                "C-EXT nine extension classes: zero8/16/32, sign8/16/32, pass64, "
                "nanbox16/32"
            ),
        ),
        CoverPointDef(
            "fu_op_type",
            {_op_bin(op): Bin.values(op) for op in EXT_FU_OP_VALUES},
            description=(
                "C-EXT encoded fuOpType set {0x00,0x02,0x04,0x06,0x10,0x12,0x14,"
                "0x40,0x42,0x44,0x46,0x50,0x52,0x54,0x72,0x74}"
            ),
        ),
        CoverPointDef(
            "sign_bit",
            {"positive": Bin.values(0), "negative": Bin.values(1)},
            description="C-EXT data sign bit positive/negative boundary for extension classes",
        ),
        CoverPointDef(
            "high64_zero",
            {"zero": Bin.values(0)},
            description="C-EXT io_s3ShiftAndExtData[127:64] must be zero on valid beats",
        ),
        CoverPointDef(
            "fpwen_pair",
            {name: Bin.values(code) for name, code in FPWEN_PAIR.items()},
            description=(
                "C-EXT S-EXT-FPWEN-PAIR 0x02/0x04/0x42/0x44 x fpWen=0/1 paired "
                "controls plus non-alias operations"
            ),
        ),
    ),
    crosses=(
        _cross_include_only(
            "scenario_x_ext_class",
            ("scenario", "ext_class"),
            (ACTIVE_SCENARIOS["G-EXT"], tuple(EXT_CLASS)),
            include=(
                ("S-EXT-ZERO", "zero8"),
                ("S-EXT-ZERO", "zero16"),
                ("S-EXT-ZERO", "zero32"),
                ("S-EXT-SIGN", "sign8"),
                ("S-EXT-SIGN", "sign16"),
                ("S-EXT-SIGN", "sign32"),
                ("S-EXT-PASS64", "pass64"),
                ("S-EXT-NANBOX", "nanbox16"),
                ("S-EXT-NANBOX", "nanbox32"),
                ("S-EXT-FPWEN-PAIR", "sign16"),
                ("S-EXT-FPWEN-PAIR", "sign32"),
                ("S-EXT-FPWEN-PAIR", "nanbox16"),
                ("S-EXT-FPWEN-PAIR", "nanbox32"),
            ),
            description="C-EXT scenario extension class obligations",
        ),
        _cross_include_only(
            "ext_class_x_sign_bit",
            ("ext_class", "sign_bit"),
            (tuple(EXT_CLASS), ("positive", "negative")),
            include=tuple(
                (ext_class, sign)
                for ext_class in EXT_CLASS
                if ext_class != "pass64"
                for sign in ("positive", "negative")
            ),
            description=(
                "C-EXT zero/sign/nanbox classes with both data sign bit values; "
                "pass64 has no sign extension obligation"
            ),
        ),
        _cross_include_only(
            "scenario_x_fu_op_type",
            ("scenario", "fu_op_type"),
            (ACTIVE_SCENARIOS["G-EXT"], tuple(_op_bin(op) for op in EXT_FU_OP_VALUES)),
            include=(
                *(
                    ("S-EXT-ZERO", _op_bin(op))
                    for op in (0x10, 0x50, 0x12, 0x52, 0x72, 0x14, 0x54, 0x74)
                ),
                *(
                    ("S-EXT-SIGN", _op_bin(op))
                    for op in (0x00, 0x40, 0x02, 0x42, 0x04, 0x44)
                ),
                *(
                    ("S-EXT-PASS64", _op_bin(op))
                    for op in (0x06, 0x46)
                ),
                *(
                    ("S-EXT-NANBOX", _op_bin(op))
                    for op in (0x02, 0x04)
                ),
                *(
                    ("S-EXT-FPWEN-PAIR", _op_bin(op))
                    for op in (0x02, 0x04, 0x42, 0x44)
                ),
            ),
            description="C-EXT each encoded operation in its owning scenario",
        ),
    ),
    goal=100.0,
    description=(
        "G-EXT / LDP-EXT / C-EXT: 9-class extension and NaN boxing selected by "
        "fuOpType/fpWen; observes public io_s3ShiftAndExtData[127:0] and "
        "io_s3ShiftData on shadow S3 valid beats."
    ),
)


UNKNOWN_COVERAGE = CoverGroupDef(
    "ldp_unknown",
    points=(
        CoverPointDef(
            "scenario",
            {name: Bin.values(SCENARIO_CODES[name]) for name in ACTIVE_SCENARIOS["G-UNKNOWN"]},
            description="C-UNKNOWN scenario S-UNKNOWN-OBS",
        ),
        CoverPointDef(
            "unknown_op",
            {
                "unencoded_observed": Bin.values(0x0A, 0xFF, 0x7FF),
            },
            description=(
                "C-UNKNOWN unencoded fuOpType outside the 9-class encoded set, "
                "e.g. 0x0A/0xFF/0x7FF; legality remains open"
            ),
        ),
        CoverPointDef(
            "ext_result",
            {"all_zero_candidate": Bin.values(0)},
            description=(
                "C-UNKNOWN candidate observation that io_s3ShiftAndExtData high and "
                "low 64 bits are zero; out-of-domain observation, not confirmed PASS"
            ),
        ),
        CoverPointDef(
            "shift_result",
            {"independent_shift_compared": Bin.values(0)},
            description=(
                "C-UNKNOWN io_s3ShiftData compared with independent shift model on "
                "the unencoded transaction"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-UNKNOWN / LDP-UNKNOWN / C-UNKNOWN: unencoded fuOpType domain-outside "
        "observation; observes public S3 outputs on shadow S3 valid beats; "
        "legality stays open (S-UNKNOWN-LEGAL)."
    ),
)


DOMAIN_COVERAGE = CoverGroupDef(
    "ldp_domain",
    points=(
        CoverPointDef(
            "scenario",
            {name: Bin.values(SCENARIO_CODES[name]) for name in ACTIVE_SCENARIOS["G-DOMAIN"]},
            description="C-DOMAIN scenario S-DOMAIN-LEGAL",
        ),
        CoverPointDef(
            "txn_kind",
            {
                "mixed_response": Bin.values(TXN_KIND["mixed_response"]),
                "rawdata_only": Bin.values(TXN_KIND["rawdata_only"]),
            },
            description=(
                "C-DOMAIN two representative legal transactions: mixed response and "
                "rawData-only"
            ),
        ),
        CoverPointDef(
            "precondition_mask_zero",
            {"satisfied": Bin.values(1)},
            description=(
                "C-DOMAIN producer precondition: sq/sbuffer/uncache/MSHR masks are "
                "zero when no response is present"
            ),
        ),
        CoverPointDef(
            "precondition_s2_aligned",
            {"satisfied": Bin.values(1)},
            description=(
                "C-DOMAIN producer precondition: S2 responses are aligned with the "
                "transaction in its S2 cycle"
            ),
        ),
        CoverPointDef(
            "precondition_rawdata_same_cycle",
            {"satisfied": Bin.values(1)},
            description=(
                "C-DOMAIN producer precondition: rawData is provided in the S2 cycle"
            ),
        ),
        CoverPointDef(
            "public_observation",
            {"public_ports_only": Bin.values(0)},
            description=(
                "C-DOMAIN observation uses only public S1/S2 inputs and S3 outputs, "
                "never internal registers"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-DOMAIN / LDP-DOMAIN / C-DOMAIN: public-port responsibility boundary "
        "and legal producer preconditions; observes io_s1Meta_*, io_s2* inputs "
        "and io_s3ShiftData/io_s3ShiftAndExtData outputs."
    ),
)


# ---------------------------------------------------------------------------
# Traceability manifest and instantiation helpers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CoverageGroupSpec:
    behavior_group: str
    requirement: str
    checkpoint: str
    scenarios: tuple[str, ...]
    definition: CoverGroupDef
    instance: str
    observation: str


COVERAGE_SPECS: tuple[CoverageGroupSpec, ...] = (
    CoverageGroupSpec(
        behavior_group="G-CLK-RST",
        requirement="LDP-CLK-RST",
        checkpoint="C-CLK-RST",
        scenarios=ACTIVE_SCENARIOS["G-CLK-RST"],
        definition=CLK_RST_COVERAGE,
        instance="loadunitdatapath.clk_rst",
        observation=(
            "Public io_s1Meta_valid/io_reset history shadow S2/S3 valid and "
            "io_s3ShiftData/io_s3ShiftAndExtData on shadow S3 valid beats"
        ),
    ),
    CoverageGroupSpec(
        behavior_group="G-PIPE",
        requirement="LDP-PIPE",
        checkpoint="C-PIPE",
        scenarios=ACTIVE_SCENARIOS["G-PIPE"],
        definition=PIPE_COVERAGE,
        instance="loadunitdatapath.pipe",
        observation=(
            "Public io_s1Meta_valid accepted-beat history and S3 outputs on the "
            "second rising edge shadow S3 valid beat"
        ),
    ),
    CoverageGroupSpec(
        behavior_group="G-MERGE",
        requirement="LDP-MERGE",
        checkpoint="C-MERGE",
        scenarios=ACTIVE_SCENARIOS["G-MERGE"],
        definition=MERGE_COVERAGE,
        instance="loadunitdatapath.merge",
        observation=(
            "Public S2 forward masks/data, TLD valid/data, rawData and S1 replay "
            "metadata; S3 output bytes [8j+7:8j] on shadow S3 valid beats"
        ),
    ),
    CoverageGroupSpec(
        behavior_group="G-SHIFT",
        requirement="LDP-SHIFT",
        checkpoint="C-SHIFT",
        scenarios=ACTIVE_SCENARIOS["G-SHIFT"],
        definition=SHIFT_COVERAGE,
        instance="loadunitdatapath.shift",
        observation=(
            "Public S1 bankOffset and S2 rawData; non-tail io_s3ShiftData on shadow "
            "S3 valid beats compared with independent right-shift formula"
        ),
    ),
    CoverageGroupSpec(
        behavior_group="G-TAIL",
        requirement="LDP-TAIL",
        checkpoint="C-TAIL",
        scenarios=ACTIVE_SCENARIOS["G-TAIL"],
        definition=TAIL_COVERAGE,
        instance="loadunitdatapath.tail",
        observation=(
            "Public head/tail S1 metadata and S2 data history; head and tail "
            "io_s3ShiftData/io_s3ShiftAndExtData on their shadow S3 valid beats"
        ),
    ),
    CoverageGroupSpec(
        behavior_group="G-EXT",
        requirement="LDP-EXT",
        checkpoint="C-EXT",
        scenarios=ACTIVE_SCENARIOS["G-EXT"],
        definition=EXT_COVERAGE,
        instance="loadunitdatapath.ext",
        observation=(
            "Public S1 fuOpType/fpWen and S2 data; io_s3ShiftAndExtData[127:0] and "
            "io_s3ShiftData on shadow S3 valid beats"
        ),
    ),
    CoverageGroupSpec(
        behavior_group="G-UNKNOWN",
        requirement="LDP-UNKNOWN",
        checkpoint="C-UNKNOWN",
        scenarios=ACTIVE_SCENARIOS["G-UNKNOWN"],
        definition=UNKNOWN_COVERAGE,
        instance="loadunitdatapath.unknown",
        observation=(
            "Public unencoded fuOpType transaction; candidate extension zero and "
            "independent shift result on shadow S3 valid beat"
        ),
    ),
    CoverageGroupSpec(
        behavior_group="G-DOMAIN",
        requirement="LDP-DOMAIN",
        checkpoint="C-DOMAIN",
        scenarios=ACTIVE_SCENARIOS["G-DOMAIN"],
        definition=DOMAIN_COVERAGE,
        instance="loadunitdatapath.domain",
        observation=(
            "Public io_s1Meta_*, io_s2* inputs and io_s3ShiftData/"
            "io_s3ShiftAndExtData outputs only; no internal registers"
        ),
    ),
)

FORMAL_GROUPS_BY_BEHAVIOR = {spec.behavior_group: spec for spec in COVERAGE_SPECS}
FORMAL_GROUPS_BY_INSTANCE = {spec.instance: spec for spec in COVERAGE_SPECS}


SELFTEST_COVERAGE_DEF = CoverGroupDef(
    "ldp_coverage_selftest",
    points=(
        CoverPointDef(
            "check",
            {
                "schema_contract": Bin.values(0),
                "sampling_helper": Bin.values(1),
                "capture_isolation": Bin.values(2),
            },
            description=(
                "Auxiliary capture=False self-check group; never formal DUT "
                "functional coverage credit"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "Auxiliary coverage self-check group for LoadUnitDataPath local sampling "
        "and report() assertions; instantiated with capture=False"
    ),
)


def instantiate_formal_groups(*, capture: bool = True) -> dict[str, CoverGroup]:
    """Instantiate one formal CoverGroup per behavior family.

    The returned mapping is keyed by behavior group ID (G-*). The environment
    owns these instances and passes them to the single transaction consumption
    path, which compares against the independent model before sampling.
    """
    return {
        spec.behavior_group: spec.definition.instantiate(spec.instance, capture=capture)
        for spec in COVERAGE_SPECS
    }


def instantiate_selftest_group() -> CoverGroup:
    """Instantiate the auxiliary capture=False self-check group."""
    return SELFTEST_COVERAGE_DEF.instantiate("selftest.coverage", capture=False)


# ---------------------------------------------------------------------------
# Transaction-level sampling interface
# ---------------------------------------------------------------------------
#
# Each helper accepts string identifiers matching the verification spec and
# integer/boolean observed values, converts them to the bin scalars declared
# above, and calls CoverGroup.sample() on the caller's formal group instance.
# Callers must invoke these only on the same consumption path after the
# independent expected-value comparison has completed for the observed beat.


def sample_clk_rst(
    group: CoverGroup,
    *,
    scenario: str,
    reset_context: str,
    reset_recovery: str,
):
    return group.sample(
        {
            "scenario": SCENARIO_CODES[scenario],
            "reset_context": RESET_CONTEXT[reset_context],
            "reset_recovery": RESET_RECOVERY[reset_recovery],
        }
    )


def sample_pipe(
    group: CoverGroup,
    *,
    scenario: str,
    traffic_pattern: str,
    beat_kind: str,
):
    return group.sample(
        {
            "scenario": SCENARIO_CODES[scenario],
            "traffic_pattern": TRAFFIC_PATTERN[traffic_pattern],
            "beat_kind": BEAT_KIND[beat_kind],
        }
    )


def sample_merge(
    group: CoverGroup,
    *,
    scenario: str,
    merge_case: str,
    byte_boundary: str,
    replay_combo: str,
    raw_select: str,
    tld_case: str,
    no_resp_raw: str,
):
    return group.sample(
        {
            "scenario": SCENARIO_CODES[scenario],
            "merge_case": MERGE_CASE[merge_case],
            "byte_boundary": BYTE_BOUNDARY[byte_boundary],
            "replay_combo": REPLAY_COMBO[replay_combo],
            "raw_select": RAW_SELECT[raw_select],
            "tld_case": TLD_CASE[tld_case],
            "no_resp_raw": NO_RESP_RAW[no_resp_raw],
        }
    )


def sample_shift(
    group: CoverGroup,
    *,
    scenario: str,
    bank_offset: int,
    data_pattern: str,
):
    if not 0 <= bank_offset <= 15:
        raise ValueError(f"bank_offset out of range: {bank_offset}")
    return group.sample(
        {
            "scenario": SCENARIO_CODES[scenario],
            "bank_offset": bank_offset,
            "data_pattern": DATA_PATTERN[data_pattern],
        }
    )


def sample_tail(
    group: CoverGroup,
    *,
    scenario: str,
    head_offset: int,
    pair_phase: str,
    merge_mode: str,
):
    if not 0 <= head_offset <= 15:
        raise ValueError(f"head_offset out of range: {head_offset}")
    return group.sample(
        {
            "scenario": SCENARIO_CODES[scenario],
            "head_offset": head_offset,
            "pair_phase": PAIR_PHASE[pair_phase],
            "merge_mode": TAIL_MERGE_MODE[merge_mode],
        }
    )


def _fpwen_pair_value(fu_op_type: int, fpwen: int | bool) -> int:
    key = f"op_0x{fu_op_type:02X}_fp{int(bool(fpwen))}"
    return FPWEN_PAIR.get(key, FPWEN_PAIR["non_alias"])


def sample_ext(
    group: CoverGroup,
    *,
    scenario: str,
    ext_class: str,
    fu_op_type: int,
    fpwen: int | bool,
    sign_bit: int | str,
    high64_zero: bool,
):
    if isinstance(sign_bit, str):
        sign_value = 0 if sign_bit == "positive" else 1 if sign_bit == "negative" else -1
        if sign_value < 0:
            raise ValueError(f"unknown sign_bit label: {sign_bit!r}")
    else:
        sign_value = int(sign_bit)
    return group.sample(
        {
            "scenario": SCENARIO_CODES[scenario],
            "ext_class": EXT_CLASS[ext_class],
            "fu_op_type": int(fu_op_type),
            "sign_bit": sign_value,
            "high64_zero": 0 if high64_zero else 1,
            "fpwen_pair": _fpwen_pair_value(int(fu_op_type), fpwen),
        }
    )


def sample_unknown(
    group: CoverGroup,
    *,
    scenario: str,
    fu_op_type: int,
    ext_result_all_zero: bool,
    shift_compared: bool,
):
    return group.sample(
        {
            "scenario": SCENARIO_CODES[scenario],
            "unknown_op": int(fu_op_type),
            "ext_result": 0 if ext_result_all_zero else 1,
            "shift_result": 0 if shift_compared else 1,
        }
    )


def sample_domain(
    group: CoverGroup,
    *,
    scenario: str,
    txn_kind: str,
    mask_zero: bool,
    s2_aligned: bool,
    rawdata_same_cycle: bool,
    public_ports_only: bool = True,
):
    return group.sample(
        {
            "scenario": SCENARIO_CODES[scenario],
            "txn_kind": TXN_KIND[txn_kind],
            "precondition_mask_zero": 1 if mask_zero else 0,
            "precondition_s2_aligned": 1 if s2_aligned else 0,
            "precondition_rawdata_same_cycle": 1 if rawdata_same_cycle else 0,
            "public_observation": 0 if public_ports_only else 1,
        }
    )


SAMPLE_FUNCTIONS = {
    "G-CLK-RST": sample_clk_rst,
    "G-PIPE": sample_pipe,
    "G-MERGE": sample_merge,
    "G-SHIFT": sample_shift,
    "G-TAIL": sample_tail,
    "G-EXT": sample_ext,
    "G-UNKNOWN": sample_unknown,
    "G-DOMAIN": sample_domain,
}


# ---------------------------------------------------------------------------
# Executable consistency self-check and manifest
# ---------------------------------------------------------------------------


def coverage_manifest() -> dict[str, Any]:
    """Return the traceable group/requirement/checkpoint/scenario manifest."""
    return {
        "dut": "LoadUnitDataPath",
        "behavior_groups": [
            {
                "behavior_group": spec.behavior_group,
                "requirement": spec.requirement,
                "checkpoint": spec.checkpoint,
                "scenarios": list(spec.scenarios),
                "group_name": spec.definition.name,
                "instance": spec.instance,
                "observation": spec.observation,
                **COVERAGE_TRACEABILITY[spec.behavior_group],
                "goal": spec.definition.goal,
                "points": [
                    {
                        "name": point.name,
                        "bins": list(point.bins),
                        "source": point.name if point.source is None else point.source,
                        "description": point.description,
                    }
                    for point in spec.definition.points
                ],
                "crosses": [
                    {
                        "name": cross.name,
                        "points": list(cross.points),
                        "include": None if cross.include is None else [list(x) for x in cross.include],
                        "description": cross.description,
                    }
                    for cross in spec.definition.crosses
                ],
            }
            for spec in COVERAGE_SPECS
        ],
        "auxiliary_groups": [
            {
                "group_name": SELFTEST_COVERAGE_DEF.name,
                "instance": "selftest.coverage",
                "capture": False,
                "purpose": "local sampling and report() self-check only",
            }
        ],
    }


def validate_coverage_contract() -> dict[str, Any]:
    """Check coverage IDs, groups, bins and descriptions against the specs.

    This proves only that the coverage bookkeeping matches the declared
    behavior groups/checkpoints/active scenarios. It does not prove any DUT
    behavior, sampling execution, or independent comparison.
    """
    errors: list[str] = []

    if set(FORMAL_GROUPS_BY_BEHAVIOR) != set(BEHAVIOR_REQUIREMENTS):
        errors.append("behavior groups do not match BEHAVIOR_REQUIREMENTS")
    if len(COVERAGE_SPECS) != len(FORMAL_GROUPS_BY_INSTANCE):
        errors.append("duplicate formal coverage instance name")
    if len(set(SCENARIO_CODES.values())) != len(SCENARIO_CODES):
        errors.append("duplicate scenario code")

    expected_scenarios = {
        scenario for scenarios in ACTIVE_SCENARIOS.values() for scenario in scenarios
    }
    if set(SCENARIO_CODES) != expected_scenarios:
        errors.append("SCENARIO_CODES does not match ACTIVE_SCENARIOS")

    for spec in COVERAGE_SPECS:
        bg = spec.behavior_group
        if spec.requirement != BEHAVIOR_REQUIREMENTS.get(bg):
            errors.append(f"{bg}: requirement mismatch")
        if spec.checkpoint != BEHAVIOR_CHECKPOINTS.get(bg):
            errors.append(f"{bg}: checkpoint mismatch")
        if spec.scenarios != ACTIVE_SCENARIOS.get(bg):
            errors.append(f"{bg}: active scenarios mismatch")

        definition = spec.definition
        if definition.goal != 100.0:
            errors.append(f"{bg}: formal group goal must be 100.0")
        for token in (spec.behavior_group, spec.requirement, spec.checkpoint):
            if token not in definition.description:
                errors.append(f"{bg}: group description missing {token}")

        point_map = {point.name: point for point in definition.points}
        scenario_point = point_map.get("scenario")
        if scenario_point is None:
            errors.append(f"{bg}: missing scenario cover point")
        else:
            if set(scenario_point.bins) != set(spec.scenarios):
                errors.append(f"{bg}: scenario bins do not match active scenarios")
            for scenario in spec.scenarios:
                if (
                    scenario not in definition.description
                    and scenario not in scenario_point.description
                ):
                    errors.append(f"{bg}: scenario {scenario} missing from descriptions")

        for point in definition.points:
            if spec.checkpoint not in point.description:
                errors.append(f"{bg}.{point.name}: description missing {spec.checkpoint}")
            if not point.normal_bins:
                errors.append(f"{bg}.{point.name}: no normal bins")
            if point.goal != 100.0:
                errors.append(f"{bg}.{point.name}: point goal must be 100.0")
        for cross in definition.crosses:
            for point_name in cross.points:
                if point_name not in point_map:
                    errors.append(f"{bg}.{cross.name}: unknown point {point_name}")
            if spec.checkpoint not in cross.description:
                errors.append(f"{bg}.{cross.name}: description missing {spec.checkpoint}")

    traceability = coverage_traceability()
    if set(traceability) != set(BEHAVIOR_REQUIREMENTS):
        errors.append("coverage traceability does not match behavior groups")
    for behavior_group, fields in traceability.items():
        for key in (
            "legal_stimulus",
            "sampling_phase",
            "valid_condition",
            "comparison_location",
        ):
            if not fields.get(key):
                errors.append(f"{behavior_group}: missing traceability {key}")

    for spec in COVERAGE_SPECS:
        definition = spec.definition
        if not (
            any(point.weight > 0 for point in definition.points)
            or any(cross.weight > 0 for cross in definition.crosses)
        ):
            errors.append(f"{spec.behavior_group}: no positive-weight item")
        for point in definition.points:
            if point.weight < 0:
                errors.append(f"{spec.behavior_group}.{point.name}: negative weight")
            for item in point.normal_bins:
                if item.spec.at_least <= 0:
                    errors.append(f"{spec.behavior_group}.{point.name}: non-positive at_least")
        for cross in definition.crosses:
            if cross.weight < 0:
                errors.append(f"{spec.behavior_group}.{cross.name}: negative weight")
            if cross.at_least <= 0:
                errors.append(f"{spec.behavior_group}.{cross.name}: non-positive at_least")
            if cross.goal != 100.0:
                errors.append(f"{spec.behavior_group}.{cross.name}: cross goal must be 100.0")
            if cross.include is not None:
                included = set(cross.include)
                ignored = set(cross.ignore)
                illegal = set(cross.illegal)
                if included & ignored or included & illegal or ignored & illegal:
                    errors.append(f"{spec.behavior_group}.{cross.name}: overlapping cross bins")

    checkpoint_map = checkpoint_sampling_map()
    if set(checkpoint_map) != set(BEHAVIOR_CHECKPOINTS.values()):
        errors.append("checkpoint sampling map does not match declared checkpoints")
    for checkpoint, entry in checkpoint_map.items():
        if not entry["sample_function"].startswith("coverage.sample_"):
            errors.append(f"{checkpoint}: missing sample_* entry")
        if entry["sample_function"].split(".", 1)[1] not in {
            fn.__name__ for fn in SAMPLE_FUNCTIONS.values()
        }:
            errors.append(f"{checkpoint}: sample function not registered")

    selftest_group = instantiate_selftest_group()
    if getattr(selftest_group, "_capture", None) is not False:
        errors.append("auxiliary selftest group must be instantiated with capture=False")
    if selftest_group.report()["instance"] != "selftest.coverage":
        errors.append("auxiliary selftest instance name mismatch")

    if errors:
        raise AssertionError("coverage contract mismatch: " + "; ".join(errors))

    return {
        "ok": True,
        "behavior_groups": len(COVERAGE_SPECS),
        "active_scenarios": len(SCENARIO_CODES),
        "formal_instances": [spec.instance for spec in COVERAGE_SPECS],
        "selftest_group": SELFTEST_COVERAGE_DEF.name,
    }


def checkpoint_sampling_map() -> dict[str, dict[str, Any]]:
    """Map every design checkpoint ID to its coverage group and sampling entry."""
    mapping: dict[str, dict[str, Any]] = {}
    for spec in COVERAGE_SPECS:
        function = SAMPLE_FUNCTIONS[spec.behavior_group]
        mapping[spec.checkpoint] = {
            "behavior_group": spec.behavior_group,
            "requirement": spec.requirement,
            "instance": spec.instance,
            "group_name": spec.definition.name,
            "sample_function": f"coverage.{function.__name__}",
            "points": [point.name for point in spec.definition.points],
            "crosses": [cross.name for cross in spec.definition.crosses],
            "scenarios": list(spec.scenarios),
            "observation": spec.observation,
        }
    return mapping


COVERAGE_TRACEABILITY = {
    "G-CLK-RST": {
        "legal_stimulus": (
            "S-RST-INFLIGHT: legal s1Meta transaction accepted and in flight, "
            "async reset high between edges and released before next edge; "
            "S-RST-EMPTY: empty valid beats around reset then new legal transaction"
        ),
        "sampling_phase": (
            "reset/valid history observation plus shadow S3 valid=1 beats; invalid "
            "beats do not compare payload"
        ),
        "valid_condition": (
            "shadow S2/S3 valid model from public io_s1Meta_valid and io_reset; "
            "compare only shadow S3 valid=1 beats"
        ),
        "comparison_location": (
            "planned env/monitor consumption path after independent shadow-valid "
            "model comparison, then coverage.sample_clk_rst"
        ),
    },
    "G-PIPE": {
        "legal_stimulus": (
            "S1 producer drives consecutive valid s1Meta transactions and single or "
            "multi-cycle io_s1Meta_valid=0 bubbles with aligned S2 responses"
        ),
        "sampling_phase": (
            "rising-edge acceptance history and shadow S3 valid=1 beat two cycles "
            "after acceptance"
        ),
        "valid_condition": (
            "shadow S3 valid=1 for payload compare; bubble beats are tracked "
            "without payload compare"
        ),
        "comparison_location": (
            "planned env/checker consumption path after independent fixed 2-cycle "
            "shadow pipeline compare, then coverage.sample_pipe"
        ),
    },
    "G-MERGE": {
        "legal_stimulus": (
            "non-tail bankOffset=0 fuOpType=0x06 transactions; S2 producer drives "
            "six-priority overlaps, NC/MMIO paired controls, TLD valid/partial/"
            "negative and rawData selections with mask=0 when no response"
        ),
        "sampling_phase": (
            "S2-cycle aligned response capture and corresponding S3 shadow valid=1 "
            "beat"
        ),
        "valid_condition": (
            "shadow S3 valid=1; no-response sq/sbuffer/uncache/MSHR masks are zero; "
            "TLD valid selects the whole beat"
        ),
        "comparison_location": (
            "planned env/monitor consumption path after independent byte-wise "
            "six-priority model compare, then coverage.sample_merge"
        ),
    },
    "G-SHIFT": {
        "legal_stimulus": (
            "non-tail encoded fuOpType=0x06 transactions with bankOffset=0..15 and "
            "alternating/msb/unique 128-bit rawData patterns, mask=0 and TLD valid=0"
        ),
        "sampling_phase": "non-tail transaction shadow S3 valid=1 beat",
        "valid_condition": (
            "shadow S3 valid=1 and non-tail; compare io_s3ShiftData against "
            "data >> (8*bankOffset)"
        ),
        "comparison_location": (
            "planned env/checker consumption path after independent logical "
            "right-shift model compare, then coverage.sample_shift"
        ),
    },
    "G-TAIL": {
        "legal_stimulus": (
            "adjacent S1 valid head(isUnalignHead=1, bankOffset candidate "
            "0/1/8/15 and 1..15) then tail(isUnalignHead=0) with S2 rawData and "
            "no forward response"
        ),
        "sampling_phase": "head and tail respective shadow S3 valid=1 beats",
        "valid_condition": (
            "shadow S3 valid=1 for each head/tail beat; candidate pairing and head "
            "offset range remain open in the verification spec"
        ),
        "comparison_location": (
            "planned env/checker consumption path after independent head/tail merge "
            "model compare, then coverage.sample_tail"
        ),
    },
    "G-EXT": {
        "legal_stimulus": (
            "non-tail bankOffset=0 encoded fuOpType 9-class set with fpWen=0/1 "
            "paired controls, positive/negative sign data and rawData-only response"
        ),
        "sampling_phase": "transaction shadow S3 valid=1 beat",
        "valid_condition": (
            "shadow S3 valid=1; encoded fuOpType legality remains inferred; high "
            "64 bits must be zero"
        ),
        "comparison_location": (
            "planned env/checker consumption path after independent extension/"
            "NaN-box model compare, then coverage.sample_ext"
        ),
    },
    "G-UNKNOWN": {
        "legal_stimulus": (
            "non-tail bankOffset=0 unencoded fuOpType (e.g. 0x0A/0xFF/0x7FF) with "
            "distinguishable rawData and no forward response"
        ),
        "sampling_phase": "transaction shadow S3 valid=1 beat",
        "valid_condition": (
            "shadow S3 valid=1; domain-outside observation only, legality open"
        ),
        "comparison_location": (
            "planned env/checker consumption path after independent shift and "
            "candidate all-zero observation compare, then coverage.sample_unknown"
        ),
    },
    "G-DOMAIN": {
        "legal_stimulus": (
            "only public io_s1Meta_* and io_s2* ports construct legal pre-state: "
            "complete metadata, aligned S2 responses, mask=0 when no response, "
            "rawData same cycle; one mixed-response and one rawData-only transaction"
        ),
        "sampling_phase": "transaction shadow S3 valid=1 beat",
        "valid_condition": (
            "shadow S3 valid=1; observe public outputs only and no internal registers"
        ),
        "comparison_location": (
            "planned env/checker consumption path after independent public-input "
            "model compare, then coverage.sample_domain"
        ),
    },
}


def coverage_traceability() -> dict[str, dict[str, str]]:
    """Return legal stimulus/sampling phase/valid condition/comparison mapping."""
    return {group: dict(fields) for group, fields in COVERAGE_TRACEABILITY.items()}
