"""Functional coverage model for the MissReadyGen combinational DUT.

The DUT has four independent combinational channels.  Each channel forwards
`io_in_i_valid` and its payload fields to `io_queryMQ_i_req_*` and forwards
`io_queryMQ_i_ready` back to `io_in_i_ready`.  The formal coverage groups keep
the historical names required by the verification entry:

* `miss_ready_gen.channel`     - requirement MRG-FP-001/002/004 (C-PASS/C-READY/C-FIELD)
* `miss_ready_gen.field`       - requirement MRG-FP-004 (C-FIELD)
* `miss_ready_gen.independence` - requirement MRG-FP-003/005 (C-INDEP/C-COMB)

Sampling is manual and must be invoked only after the independent comparison
of the same evaluation snapshot succeeds.  The auxiliary self-check group uses
`capture=False` so it can be sampled locally and asserted through `report()`
without contributing to the formal functional coverage JSON.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

DUT_NAME = "MissReadyGen"
CHANNEL_COUNT = 4

FORMAL_CHANNEL_GROUP = "miss_ready_gen.channel"
FORMAL_FIELD_GROUP = "miss_ready_gen.field"
FORMAL_INDEPENDENCE_GROUP = "miss_ready_gen.independence"
AUX_SELFTEST_GROUP = "miss_ready_gen.aux_selftest"

# ---------------------------------------------------------------------------
# Exported port schema (source: ut_project/docs/spec/design/MissReadyGen.md)
# ---------------------------------------------------------------------------

CHANNEL0_FIELDS: tuple[str, ...] = (
    "source",
    "pf_source",
    "cmd",
    "addr",
    "vaddr",
    "vaddrAlias",
    "vaddrSet",
    "full_overwrite",
    "word_idx",
    "amo_data",
    "amo_mask",
    "amo_cmp",
    "req_coh_state",
    "id",
    "isBtoT",
    "occupy_way",
    "cancel",
    "store_data",
    "store_mask",
)

CHANNEL1_3_FIELDS: tuple[str, ...] = (
    "source",
    "cmd",
    "addr",
    "vaddr",
    "vaddrAlias",
    "vaddrSet",
    "req_coh_state",
    "id",
    "isBtoT",
    "occupy_way",
    "cancel",
    "isSpecMiss",
)

CHANNEL_FIELDS: dict[int, tuple[str, ...]] = {
    0: CHANNEL0_FIELDS,
    1: CHANNEL1_3_FIELDS,
    2: CHANNEL1_3_FIELDS,
    3: CHANNEL1_3_FIELDS,
}

FIELD_WIDTHS: dict[str, int] = {
    "source": 4,
    "pf_source": 3,
    "cmd": 5,
    "addr": 48,
    "vaddr": 50,
    "vaddrAlias": 2,
    "vaddrSet": 8,
    "full_overwrite": 1,
    "word_idx": 3,
    "amo_data": 128,
    "amo_mask": 16,
    "amo_cmp": 128,
    "req_coh_state": 2,
    "id": 6,
    "isBtoT": 1,
    "occupy_way": 4,
    "cancel": 1,
    "store_data": 512,
    "store_mask": 64,
    "isSpecMiss": 1,
}

# Field identity: unique integer per (channel, field) pair.
FIELD_IDS: dict[tuple[int, str], int] = {}
FIELD_ID_TO_NAME: dict[int, str] = {}
FIELD_ID_TO_BIN: dict[int, str] = {}
_next_fid = 0
for _ch in range(CHANNEL_COUNT):
    for _field in CHANNEL_FIELDS[_ch]:
        FIELD_IDS[(_ch, _field)] = _next_fid
        _name = f"ch{_ch}_{_field}"
        FIELD_ID_TO_NAME[_next_fid] = _name
        FIELD_ID_TO_BIN[_next_fid] = _name
        _next_fid += 1

# Field classes capture width/purpose categories and channel asymmetry.
FIELD_CLASS_NAMES: dict[int, str] = {
    0: "ch0_wide_store",
    1: "ch0_amo",
    2: "ch0_addr",
    3: "ch0_ctrl",
    4: "ch1_3_addr",
    5: "ch1_3_ctrl",
    6: "ch1_3_specmiss",
}

CH0_WIDE_STORE_FIELDS = frozenset({"store_data", "store_mask"})
CH0_AMO_FIELDS = frozenset({"amo_data", "amo_cmp", "amo_mask"})
CH0_ADDR_FIELDS = frozenset({"addr", "vaddr"})
CH13_ADDR_FIELDS = frozenset({"addr", "vaddr"})


def field_class(channel: int, field: str) -> int:
    """Return the category id of one exported field on the given channel."""

    if channel == 0:
        if field in CH0_WIDE_STORE_FIELDS:
            return 0
        if field in CH0_AMO_FIELDS:
            return 1
        if field in CH0_ADDR_FIELDS:
            return 2
        return 3
    if field in CH13_ADDR_FIELDS:
        return 4
    if field == "isSpecMiss":
        return 6
    return 5


WIDTH_VALUES: tuple[int, ...] = tuple(sorted(set(FIELD_WIDTHS.values())))
WIDTH_CLASS_BINS: dict[str, Any] = {
    f"w{width}": Bin.values(width) for width in WIDTH_VALUES
}

# Field value shapes used by the field scenarios.
SHAPE_ZERO = 0
SHAPE_ONES = 1
SHAPE_WALKING = 2
SHAPE_RANDOM = 3
SHAPE_BINS: dict[str, Any] = {
    "zero": Bin.values(SHAPE_ZERO),
    "ones": Bin.values(SHAPE_ONES),
    "walking": Bin.values(SHAPE_WALKING),
    "random": Bin.values(SHAPE_RANDOM),
}

# Walking-bit region within a field's width.
WALK_NOT_WALKING = 0
WALK_LOW = 1
WALK_MID = 2
WALK_HIGH = 3
WALK_TOP = 4
WALK_REGION_BINS: dict[str, Any] = {
    "not_walking": Bin.values(WALK_NOT_WALKING),
    "low": Bin.values(WALK_LOW),
    "mid": Bin.values(WALK_MID),
    "high": Bin.values(WALK_HIGH),
    "top": Bin.values(WALK_TOP),
}

# Raw payload shape of one channel on one evaluation.
PAYLOAD_ZERO = 0
PAYLOAD_ONES = 1
PAYLOAD_WALKING = 2
PAYLOAD_RANDOM = 3
PAYLOAD_SHAPE_BINS: dict[str, Any] = {
    "zero": Bin.values(PAYLOAD_ZERO),
    "all_ones": Bin.values(PAYLOAD_ONES),
    "single_walking_field": Bin.values(PAYLOAD_WALKING),
    "random_mixed": Bin.values(PAYLOAD_RANDOM),
}

# Valid/ready pattern classes.
PATTERN_NONE = 0
PATTERN_SINGLE = 1
PATTERN_MULTI = 2
PATTERN_ALL = 3
PATTERN_BINS: dict[str, Any] = {
    "none": Bin.values(PATTERN_NONE),
    "single": Bin.values(PATTERN_SINGLE),
    "multi": Bin.values(PATTERN_MULTI),
    "all": Bin.values(PATTERN_ALL),
}

# Change scope between consecutive evaluated input vectors.
CHANGE_FIRST = 0
CHANGE_HOLD = 1
CHANGE_SINGLE_CHANNEL = 2
CHANGE_MULTI_CHANNEL = 3
CHANGE_ALL_CHANNELS = 4
CHANGE_SCOPE_BINS: dict[str, Any] = {
    "first": Bin.values(CHANGE_FIRST),
    "hold": Bin.values(CHANGE_HOLD),
    "single_channel": Bin.values(CHANGE_SINGLE_CHANNEL),
    "multi_channel": Bin.values(CHANGE_MULTI_CHANNEL),
    "all_channels": Bin.values(CHANGE_ALL_CHANNELS),
}

# Bitmap transitions between consecutive evaluated input vectors.
TRANSITION_NO_CHANGE = 0
TRANSITION_ASSERT = 1
TRANSITION_DEASSERT = 2
TRANSITION_MIXED = 3
TRANSITION_BINS: dict[str, Any] = {
    "no_change": Bin.values(TRANSITION_NO_CHANGE),
    "assert": Bin.values(TRANSITION_ASSERT),
    "deassert": Bin.values(TRANSITION_DEASSERT),
    "mixed": Bin.values(TRANSITION_MIXED),
}

# Combinational evaluation event kind.
COMB_FIRST = 0
COMB_HOLD = 1
COMB_CHANGE = 2
COMB_EVENT_BINS: dict[str, Any] = {
    "first": Bin.values(COMB_FIRST),
    "hold": Bin.values(COMB_HOLD),
    "immediate_change": Bin.values(COMB_CHANGE),
}

CHANNEL_BINS: dict[str, Any] = {
    f"ch{channel}": Bin.values(channel) for channel in range(CHANNEL_COUNT)
}

BITMAP_BINS: dict[str, Any] = {
    f"bm_{value:04b}": Bin.values(value) for value in range(1 << 4)
}

ACTIVE_COUNT_BINS: dict[str, Any] = {
    f"n{count}": Bin.values(count) for count in range(5)
}

DISTINGUISH_BINS: dict[str, Any] = {
    "not_distinct": Bin.values(0),
    "distinct_four_channels": Bin.values(1),
}

BINARY_BINS: dict[str, Any] = {
    "zero": Bin.values(0),
    "one": Bin.values(1),
}

# ---------------------------------------------------------------------------
# Formal functional coverage group definitions
# ---------------------------------------------------------------------------

CHANNEL_GROUP_DEF = CoverGroupDef(
    FORMAL_CHANNEL_GROUP,
    (
        CoverPointDef(
            "channel",
            CHANNEL_BINS,
            description="C-PASS/C-READY/C-FIELD MRG-FP-001..004: channel identity 0..3",
        ),
        CoverPointDef(
            "in_valid",
            BINARY_BINS,
            description="C-PASS MRG-FP-001: io_in_i_valid input value",
        ),
        CoverPointDef(
            "query_ready",
            BINARY_BINS,
            description="C-READY MRG-FP-002: io_queryMQ_i_ready input value",
        ),
        CoverPointDef(
            "req_valid",
            BINARY_BINS,
            description="C-PASS MRG-FP-001: observed io_queryMQ_i_req_valid output",
        ),
        CoverPointDef(
            "in_ready",
            BINARY_BINS,
            description="C-READY MRG-FP-002: observed io_in_i_ready output",
        ),
        CoverPointDef(
            "payload_shape",
            PAYLOAD_SHAPE_BINS,
            description="C-FIELD MRG-FP-004: per-channel payload shape class",
        ),
    ),
    crosses=(
        CrossDef(
            "channel_x_valid",
            ("channel", "in_valid"),
            description="C-PASS MRG-FP-001: every channel with valid 0 and 1",
        ),
        CrossDef(
            "channel_x_ready",
            ("channel", "query_ready"),
            description="C-READY MRG-FP-002: every channel with ready 0 and 1",
        ),
        CrossDef(
            "channel_x_payload_shape",
            ("channel", "payload_shape"),
            description="C-FIELD MRG-FP-004: every channel with every payload shape",
        ),
    ),
    description=(
        "MRG-FP-001/002/004 C-PASS/C-READY/C-FIELD: "
        "4 channels x valid, ready and payload shape"
    ),
)

FIELD_GROUP_DEF = CoverGroupDef(
    FORMAL_FIELD_GROUP,
    (
        CoverPointDef(
            "channel",
            CHANNEL_BINS,
            description="C-FIELD MRG-FP-004: field owner channel 0..3",
        ),
        CoverPointDef(
            "field",
            {FIELD_ID_TO_BIN[fid]: Bin.values(fid) for fid in sorted(FIELD_ID_TO_BIN)},
            description="C-FIELD MRG-FP-004: every exported (channel, field) identity",
        ),
        CoverPointDef(
            "field_class",
            {name: Bin.values(cid) for cid, name in FIELD_CLASS_NAMES.items()},
            description=(
                "C-FIELD MRG-FP-004: channel-0 wide/amo/addr/ctrl and "
                "channel-1..3 addr/ctrl/isSpecMiss classes"
            ),
        ),
        CoverPointDef(
            "width_class",
            WIDTH_CLASS_BINS,
            description="C-FIELD MRG-FP-004: exported field width boundary classes",
        ),
        CoverPointDef(
            "shape",
            SHAPE_BINS,
            description="C-FIELD MRG-FP-004: zero/ones/walking/random field values",
        ),
        CoverPointDef(
            "walking_region",
            WALK_REGION_BINS,
            description=(
                "C-FIELD MRG-FP-004: walking bit region including low/mid/high/top"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "channel_x_shape",
            ("channel", "shape"),
            description="C-FIELD MRG-FP-004: every channel with all field shapes",
        ),
    ),
    description=(
        "MRG-FP-004 C-FIELD: every exported field, width class, shape and walking "
        "bit region, preserving channel-0 vs channel-1..3 asymmetry"
    ),
)

INDEPENDENCE_GROUP_DEF = CoverGroupDef(
    FORMAL_INDEPENDENCE_GROUP,
    (
        CoverPointDef(
            "valid_bitmap",
            BITMAP_BINS,
            description="C-PASS/C-INDEP MRG-FP-001/003: input valid 4-bit bitmap",
        ),
        CoverPointDef(
            "ready_bitmap",
            BITMAP_BINS,
            description="C-READY/C-INDEP MRG-FP-002/003: query ready 4-bit bitmap",
        ),
        CoverPointDef(
            "active_channels",
            ACTIVE_COUNT_BINS,
            description="C-INDEP MRG-FP-003: number of channels with valid=1",
        ),
        CoverPointDef(
            "ready_high_channels",
            ACTIVE_COUNT_BINS,
            description="C-READY MRG-FP-002: number of ready inputs at 1",
        ),
        CoverPointDef(
            "valid_pattern",
            PATTERN_BINS,
            description="C-PASS/C-INDEP MRG-FP-001/003: none/single/multi/all valid",
        ),
        CoverPointDef(
            "ready_pattern",
            PATTERN_BINS,
            description="C-READY MRG-FP-002: none/single/multi/all ready",
        ),
        CoverPointDef(
            "distinguish_channels",
            DISTINGUISH_BINS,
            description=(
                "C-INDEP MRG-FP-003: four channels simultaneously distinct "
                "valid/ready/payload signatures"
            ),
        ),
        CoverPointDef(
            "change_scope",
            CHANGE_SCOPE_BINS,
            description=(
                "C-INDEP/C-COMB MRG-FP-003/005: first/hold/single/multi/all input change"
            ),
        ),
        CoverPointDef(
            "valid_transition",
            TRANSITION_BINS,
            description="C-COMB MRG-FP-005: valid bitmap hold/assert/deassert/mixed",
        ),
        CoverPointDef(
            "ready_transition",
            TRANSITION_BINS,
            description="C-COMB/C-READY MRG-FP-005/002: ready bitmap transition",
        ),
        CoverPointDef(
            "comb_event",
            COMB_EVENT_BINS,
            description=(
                "C-COMB MRG-FP-005: first/hold/immediate-change combinational evaluation"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "valid_x_ready",
            ("valid_bitmap", "ready_bitmap"),
            description=(
                "C-READY/C-INDEP MRG-FP-002/003: exhaustive 16x16 valid x ready bitmap"
            ),
        ),
    ),
    description=(
        "MRG-FP-001/002/003/005 C-PASS/C-READY/C-INDEP/C-COMB: channel independence, "
        "exhaustive valid/ready bitmap cross, distinct-channel identity and "
        "combinational hold/change"
    ),
)

# Auxiliary self-check group: capture=False, excluded from formal JSON.
AUX_SELFTEST_GROUP_DEF = CoverGroupDef(
    AUX_SELFTEST_GROUP,
    (
        CoverPointDef(
            "probe_kind",
            {
                "channel": Bin.values(0),
                "field": Bin.values(1),
                "independence": Bin.values(2),
                "consistency": Bin.values(3),
            },
            description="aux capture=False selftest probe category",
        ),
        CoverPointDef(
            "outcome",
            {"mismatch": Bin.values(0), "ok": Bin.values(1)},
            description="aux capture=False selftest local assertion outcome",
        ),
    ),
    description="auxiliary capture=False selftest group for local report assertions",
)

FORMAL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    FORMAL_CHANNEL_GROUP: CHANNEL_GROUP_DEF,
    FORMAL_FIELD_GROUP: FIELD_GROUP_DEF,
    FORMAL_INDEPENDENCE_GROUP: INDEPENDENCE_GROUP_DEF,
}

# Traceability ledger used by consistency self-checks.
REQUIREMENT_TRACEABILITY: dict[str, dict[str, Any]] = {
    "MRG-FP-001": {
        "checkpoint": "C-PASS",
        "scenarios": ("S-PASS-VALID-PAYLOAD", "S-PASS-NO-READY-GATING"),
        "groups": (FORMAL_CHANNEL_GROUP, FORMAL_INDEPENDENCE_GROUP),
    },
    "MRG-FP-002": {
        "checkpoint": "C-READY",
        "scenarios": ("S-READY-BITMAP",),
        "groups": (FORMAL_CHANNEL_GROUP, FORMAL_INDEPENDENCE_GROUP),
    },
    "MRG-FP-003": {
        "checkpoint": "C-INDEP",
        "scenarios": (
            "S-INDEP-SINGLE",
            "S-INDEP-MULTI",
            "S-INDEP-DISTINGUISH",
        ),
        "groups": (FORMAL_INDEPENDENCE_GROUP,),
    },
    "MRG-FP-004": {
        "checkpoint": "C-FIELD",
        "scenarios": (
            "S-FIELD-CH0-SHAPES",
            "S-FIELD-CH1-SHAPES",
            "S-FIELD-CH2-SHAPES",
            "S-FIELD-CH3-SHAPES",
            "S-FIELD-ASYMMETRY",
            "S-FIELD-UNEXPORTED",
        ),
        "groups": (FORMAL_CHANNEL_GROUP, FORMAL_FIELD_GROUP),
    },
    "MRG-FP-005": {
        "checkpoint": "C-COMB",
        "scenarios": ("S-COMB-HOLD", "S-COMB-CHANGE", "S-DOMAIN-PHYSICAL"),
        "groups": (FORMAL_INDEPENDENCE_GROUP,),
    },
    "MRG-CONFIG": {
        "checkpoint": "C-CONFIG",
        "scenarios": ("S-CONFIG-EXPORTED-4CH",),
        "groups": (),
    },
}

# ---------------------------------------------------------------------------
# Sampling helpers
# ---------------------------------------------------------------------------


def _field_mask(field: str) -> int:
    return (1 << FIELD_WIDTHS[field]) - 1


def classify_walking_region(bit: int, width: int) -> int:
    """Classify a walking-bit position into low/mid/high/top regions."""

    if width <= 1:
        return WALK_TOP
    if bit == width - 1:
        return WALK_TOP
    if bit < max(1, width // 4):
        return WALK_LOW
    if bit < max(2, width // 2):
        return WALK_MID
    return WALK_HIGH


def classify_field_shape(value: int, width: int) -> tuple[int, int]:
    """Return (shape, walking_region) from an observed field value."""

    mask = (1 << width) - 1
    value &= mask
    if value == 0:
        return SHAPE_ZERO, WALK_NOT_WALKING
    if value == mask:
        return SHAPE_ONES, WALK_NOT_WALKING
    if value & (value - 1) == 0:
        bit = value.bit_length() - 1
        return SHAPE_WALKING, classify_walking_region(bit, width)
    return SHAPE_RANDOM, WALK_NOT_WALKING


def classify_channel_payload(channel: int, payload: Mapping[str, int]) -> int:
    """Classify the payload of one channel for the channel coverage group."""

    fields = CHANNEL_FIELDS[channel]
    values = []
    for field in fields:
        mask = _field_mask(field)
        values.append(int(payload[field]) & mask)
    if all(value == 0 for value in values):
        return PAYLOAD_ZERO
    if all(
        value == _field_mask(field)
        for field, value in zip(fields, values)
    ):
        return PAYLOAD_ONES
    nonzero = [value for value in values if value != 0]
    if len(nonzero) == 1 and nonzero[0] & (nonzero[0] - 1) == 0:
        return PAYLOAD_WALKING
    return PAYLOAD_RANDOM


def _popcount(value: int) -> int:
    return bin(value).count("1")


def _pattern_class(bitmap: int) -> int:
    count = _popcount(bitmap)
    if count == 0:
        return PATTERN_NONE
    if count == 1:
        return PATTERN_SINGLE
    if count == CHANNEL_COUNT:
        return PATTERN_ALL
    return PATTERN_MULTI


def _transition_class(prev_bitmap: int, cur_bitmap: int, mask: int = 0xF) -> int:
    rise = cur_bitmap & (~prev_bitmap & mask)
    fall = (~cur_bitmap & mask) & prev_bitmap
    if rise == 0 and fall == 0:
        return TRANSITION_NO_CHANGE
    if rise != 0 and fall == 0:
        return TRANSITION_ASSERT
    if fall != 0 and rise == 0:
        return TRANSITION_DEASSERT
    return TRANSITION_MIXED


def _channel_changed_mask(
    prev_valid: Sequence[int],
    prev_ready: Sequence[int],
    prev_payloads: Sequence[Mapping[str, int]],
    cur_valid: Sequence[int],
    cur_ready: Sequence[int],
    cur_payloads: Sequence[Mapping[str, int]],
) -> int:
    changed = 0
    for channel in range(CHANNEL_COUNT):
        if (
            int(prev_valid[channel]) != int(cur_valid[channel])
            or int(prev_ready[channel]) != int(cur_ready[channel])
        ):
            changed |= 1 << channel
            continue
        for field in CHANNEL_FIELDS[channel]:
            mask = _field_mask(field)
            if (int(prev_payloads[channel][field]) & mask) != (
                int(cur_payloads[channel][field]) & mask
            ):
                changed |= 1 << channel
                break
    return changed


def _distinct_channels(
    in_valid: Sequence[int],
    in_ready: Sequence[int],
    payloads: Sequence[Mapping[str, int]],
) -> int:
    observed = []
    for channel in range(CHANNEL_COUNT):
        fields = CHANNEL_FIELDS[channel]
        payload_values = {
            field: int(payloads[channel][field]) & _field_mask(field)
            for field in fields
        }
        observed.append(
            (
                int(in_valid[channel]) & 1,
                int(in_ready[channel]) & 1,
                tuple(sorted(payload_values.items())),
            )
        )
    return 1 if len(set(observed)) == CHANNEL_COUNT else 0


@dataclass(frozen=True)
class EvalSnapshot:
    """Frozen observable snapshot of one combinational evaluation."""

    in_valid: tuple[int, int, int, int]
    in_ready: tuple[int, int, int, int]
    in_payloads: tuple[Mapping[str, int], ...]
    req_valid: tuple[int, int, int, int]
    in_ready_out: tuple[int, int, int, int]
    req_payloads: tuple[Mapping[str, int], ...] | None = None


class CoverageRecorder:
    """Samples the formal groups from compared observable snapshots.

    The caller owns the independent comparison and must call
    :meth:`sample_verified_vector` only after that comparison passed.  The
    recorder never reads DUT internals and never decides compare outcomes.
    """

    def __init__(self, *, capture: bool = True) -> None:
        self.capture = capture
        self.channel_group = CHANNEL_GROUP_DEF.instantiate(
            FORMAL_CHANNEL_GROUP, capture=capture
        )
        self.field_group = FIELD_GROUP_DEF.instantiate(
            FORMAL_FIELD_GROUP, capture=capture
        )
        self.independence_group = INDEPENDENCE_GROUP_DEF.instantiate(
            FORMAL_INDEPENDENCE_GROUP, capture=capture
        )
        self._prev: tuple[
            tuple[int, ...], tuple[int, ...], tuple[Mapping[str, int], ...]
        ] | None = None

    def reset(self) -> None:
        self._prev = None

    def sample_verified_vector(self, snapshot: EvalSnapshot) -> None:
        """Sample all formal groups after an independent compare passed."""

        in_valid = tuple(int(v) & 1 for v in snapshot.in_valid)
        in_ready = tuple(int(v) & 1 for v in snapshot.in_ready)
        req_valid = tuple(int(v) & 1 for v in snapshot.req_valid)
        in_ready_out = tuple(int(v) & 1 for v in snapshot.in_ready_out)
        if len(in_valid) != CHANNEL_COUNT or any(
            len(bits) != CHANNEL_COUNT
            for bits in (in_ready, req_valid, in_ready_out)
        ):
            raise ValueError("snapshot must contain exactly 4 channels")
        if len(snapshot.in_payloads) != CHANNEL_COUNT:
            raise ValueError("snapshot must contain exactly 4 input payloads")

        # Channel and field sampling, one event per channel/field.
        for channel in range(CHANNEL_COUNT):
            payload = snapshot.in_payloads[channel]
            payload_shape = classify_channel_payload(channel, payload)
            self.channel_group.sample(
                {
                    "channel": channel,
                    "in_valid": in_valid[channel],
                    "query_ready": in_ready[channel],
                    "req_valid": req_valid[channel],
                    "in_ready": in_ready_out[channel],
                    "payload_shape": payload_shape,
                }
            )
            for field in CHANNEL_FIELDS[channel]:
                width = FIELD_WIDTHS[field]
                value = int(payload[field]) & ((1 << width) - 1)
                shape, region = classify_field_shape(value, width)
                self.field_group.sample(
                    {
                        "channel": channel,
                        "field": FIELD_IDS[(channel, field)],
                        "field_class": field_class(channel, field),
                        "width_class": width,
                        "shape": shape,
                        "walking_region": region,
                    }
                )

        # Independence and combinational sampling, one event per evaluation.
        valid_bitmap = sum(in_valid[i] << i for i in range(CHANNEL_COUNT))
        ready_bitmap = sum(in_ready[i] << i for i in range(CHANNEL_COUNT))
        current_state = (
            in_valid,
            in_ready,
            tuple(dict(p) for p in snapshot.in_payloads),
        )
        if self._prev is None:
            change_scope = CHANGE_FIRST
            valid_transition = TRANSITION_NO_CHANGE
            ready_transition = TRANSITION_NO_CHANGE
            comb_event = COMB_FIRST
        else:
            prev_valid, prev_ready, prev_payloads = self._prev
            changed = _channel_changed_mask(
                prev_valid,
                prev_ready,
                prev_payloads,
                in_valid,
                in_ready,
                snapshot.in_payloads,
            )
            changed_count = _popcount(changed)
            if changed == 0:
                change_scope = CHANGE_HOLD
                comb_event = COMB_HOLD
            else:
                comb_event = COMB_CHANGE
                if changed_count == 1:
                    change_scope = CHANGE_SINGLE_CHANNEL
                elif changed_count == CHANNEL_COUNT:
                    change_scope = CHANGE_ALL_CHANNELS
                else:
                    change_scope = CHANGE_MULTI_CHANNEL
            prev_valid_bm = sum(prev_valid[i] << i for i in range(CHANNEL_COUNT))
            prev_ready_bm = sum(prev_ready[i] << i for i in range(CHANNEL_COUNT))
            valid_transition = _transition_class(prev_valid_bm, valid_bitmap)
            ready_transition = _transition_class(prev_ready_bm, ready_bitmap)

        self.independence_group.sample(
            {
                "valid_bitmap": valid_bitmap,
                "ready_bitmap": ready_bitmap,
                "active_channels": _popcount(valid_bitmap),
                "ready_high_channels": _popcount(ready_bitmap),
                "valid_pattern": _pattern_class(valid_bitmap),
                "ready_pattern": _pattern_class(ready_bitmap),
                "distinguish_channels": _distinct_channels(
                    in_valid, in_ready, snapshot.in_payloads
                ),
                "change_scope": change_scope,
                "valid_transition": valid_transition,
                "ready_transition": ready_transition,
                "comb_event": comb_event,
            }
        )
        self._prev = current_state


def new_aux_selftest_group():
    """Create the auxiliary capture=False self-check group."""

    return AUX_SELFTEST_GROUP_DEF.instantiate(
        AUX_SELFTEST_GROUP,
        capture=False,
    )


def sample_aux_selftest(group, probe_kind: int, ok: bool) -> None:
    """Sample one local self-check outcome on the capture=False group."""

    group.sample({"probe_kind": int(probe_kind), "outcome": 1 if ok else 0})


def traceability_errors() -> list[str]:
    """Mechanical ledger self-check for requirement/group/checkpoint linkage."""

    errors: list[str] = []
    for requirement, record in REQUIREMENT_TRACEABILITY.items():
        checkpoint = record.get("checkpoint")
        scenarios = record.get("scenarios", ())
        groups = record.get("groups", ())
        if not isinstance(checkpoint, str) or not checkpoint:
            errors.append(f"{requirement}: missing checkpoint")
        if not scenarios:
            errors.append(f"{requirement}: missing scenarios")
        if len(set(scenarios)) != len(scenarios):
            errors.append(f"{requirement}: duplicate scenarios")
        for group in groups:
            if group not in FORMAL_GROUP_DEFS:
                errors.append(f"{requirement}: unknown group {group}")
            else:
                definition = FORMAL_GROUP_DEFS[group]
                if checkpoint and checkpoint not in definition.description:
                    errors.append(
                        f"{requirement}: group {group} description misses {checkpoint}"
                    )
    return errors
