"""Functional coverage model for the MemTrigger combinational load-trigger unit.

The model follows ut_project/docs/spec/design/MemTrigger.md and
ut_project/docs/spec/verification/MemTrigger.md.  MemTrigger is a purely
combinational module with no clock, reset, handshake or backpressure ports, so
every cover group is sampled from a stable observation of the real DUT port
values (inputs and the single exported output
tdataVec_io_toLoadStore_triggerAction).  No internal RTL signal is read or used
as an answer.

Sampling must happen on the same consumption path as the independent checker:
the monitor snapshots the real port values after the combinational output is
stable, the checker evaluates triggerAction with the independent oracle
(checked value comparison or explicit open classification for the unresolved
breakpoint encoding), and then coverage.sample_snapshot(snapshot,
compared=True) records the observed scenario.  A bin hit records that the
scenario was reached; an open classification is never counted as checked or
passed.

Formal groups (capture=True by default) cover the four behavior families:

* memtrigger.scalar - G-SCALAR / R-SCALAR-MATCH, R-SCALAR-SUPPRESS
* memtrigger.vector - G-VEC / R-VEC-MATCH, R-VEC-SUPPRESS
* memtrigger.chain  - G-CHAIN / R-CHAIN-GATE
* memtrigger.action - G-ACTION / R-ACTION-DMODE, R-ACTION-BP, R-ACTION-NONE

An auxiliary self-check group (SELFTEST_COVERAGE, always instantiated with
capture=False) is provided for local sampling assertions and must never appear
in the formal functional-coverage JSON.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CoverageDatabase,
    CoverGroup,
    CrossDef,
)


# ---------------------------------------------------------------------------
# Traceability constants copied from the signed design / verification specs.
# ---------------------------------------------------------------------------

DUT_NAME = "MemTrigger"
OUTPUT_PORT = "tdataVec_io_toLoadStore_triggerAction"

# Traceability anchors for legal stimulus, sampling phase, validity condition
# and comparison location.  They are used by the environment/checker stages.
LEGAL_STIMULUS_ENTRY = (
    "environment transaction producer A/B drives the real wrapper input ports "
    "then env.evaluate()/RefreshComb settles the combinational output"
)
SAMPLING_PHASE = (
    "combinational stable observation after RefreshComb; MemTrigger has no "
    "clock, reset, handshake or backpressure port"
)
VALIDITY_CONDITION = (
    "snapshot_from_dut/snapshot_from_ports reads all real input ports and "
    "tdataVec_io_toLoadStore_triggerAction; sample_snapshot(compared=True) "
    "is called only after the independent checker comparison"
)
COMPARISON_LOCATION = (
    "independent checker compares triggerAction against the specification "
    "formula before coverage sampling (checker module in the environment stage)"
)

CHECKPOINT_IDS = (
    "C-SCALAR-MATCH",
    "C-SCALAR-SUPPRESS",
    "C-VEC-MATCH",
    "C-VEC-SUPPRESS",
    "C-CHAIN-GATE",
    "C-ACTION-DMODE",
    "C-ACTION-BP",
    "C-ACTION-NONE",
)

REQUIREMENT_IDS = (
    "R-SCALAR-MATCH",
    "R-SCALAR-SUPPRESS",
    "R-VEC-MATCH",
    "R-VEC-SUPPRESS",
    "R-CHAIN-GATE",
    "R-ACTION-DMODE",
    "R-ACTION-BP",
    "R-ACTION-NONE",
)

SCENARIO_IDS = (
    "S-SCALAR-MATCH-EQ",
    "S-SCALAR-MATCH-GE",
    "S-SCALAR-MATCH-LT",
    "S-SCALAR-MATCH-NAPOT",
    "S-SCALAR-MATCH-HIGHBITS",
    "S-SCALAR-SUPPRESS-SELECT",
    "S-SCALAR-SUPPRESS-DEBUGMODE",
    "S-SCALAR-SUPPRESS-ISPRF",
    "S-SCALAR-SUPPRESS-TENABLE",
    "S-SCALAR-SUPPRESS-LOAD",
    "S-VEC-MATCH-HIGH60",
    "S-VEC-MATCH-MASK-BITS",
    "S-VEC-MATCH-ISPRF",
    "S-VEC-MISMATCH-HIGH60-TRUNC",
    "S-VEC-MISMATCH-MASK",
    "S-VEC-SUPPRESS-SELECT",
    "S-VEC-SUPPRESS-DEBUGMODE",
    "S-VEC-SUPPRESS-TENABLE",
    "S-VEC-SUPPRESS-LOAD",
    "S-CHAIN-SELF",
    "S-CHAIN-PREV-TIMING",
    "S-CHAIN-RAW-NOT-CANFIRE",
    "S-ACTION-DMODE",
    "S-ACTION-DMODE-PRIORITY",
    "S-ACTION-MULTI-SLOT",
    "S-ACTION-BP-ENABLED",
    "S-ACTION-BP-PRECONDITION",
    "S-ACTION-NONE-DEFAULT",
    "S-ACTION-NONE-BP-DISABLED",
    "S-ACTION-NONE-UNSUPPORTED",
)

# Exact wrapper port names observed by the coverage monitor.
INPUT_PORT_NAMES = (
    "tdataVec_io_fromCsrTrigger_tdataVec_0_matchType",
    "tdataVec_io_fromCsrTrigger_tdataVec_0_select",
    "tdataVec_io_fromCsrTrigger_tdataVec_0_timing",
    "tdataVec_io_fromCsrTrigger_tdataVec_0_action",
    "tdataVec_io_fromCsrTrigger_tdataVec_0_chain",
    "tdataVec_io_fromCsrTrigger_tdataVec_0_load",
    "tdataVec_io_fromCsrTrigger_tdataVec_0_tdata2",
    "tdataVec_io_fromCsrTrigger_tdataVec_1_matchType",
    "tdataVec_io_fromCsrTrigger_tdataVec_1_select",
    "tdataVec_io_fromCsrTrigger_tdataVec_1_timing",
    "tdataVec_io_fromCsrTrigger_tdataVec_1_action",
    "tdataVec_io_fromCsrTrigger_tdataVec_1_chain",
    "tdataVec_io_fromCsrTrigger_tdataVec_1_load",
    "tdataVec_io_fromCsrTrigger_tdataVec_1_tdata2",
    "tdataVec_io_fromCsrTrigger_tdataVec_2_matchType",
    "tdataVec_io_fromCsrTrigger_tdataVec_2_select",
    "tdataVec_io_fromCsrTrigger_tdataVec_2_timing",
    "tdataVec_io_fromCsrTrigger_tdataVec_2_action",
    "tdataVec_io_fromCsrTrigger_tdataVec_2_chain",
    "tdataVec_io_fromCsrTrigger_tdataVec_2_load",
    "tdataVec_io_fromCsrTrigger_tdataVec_2_tdata2",
    "tdataVec_io_fromCsrTrigger_tdataVec_3_matchType",
    "tdataVec_io_fromCsrTrigger_tdataVec_3_select",
    "tdataVec_io_fromCsrTrigger_tdataVec_3_timing",
    "tdataVec_io_fromCsrTrigger_tdataVec_3_action",
    "tdataVec_io_fromCsrTrigger_tdataVec_3_chain",
    "tdataVec_io_fromCsrTrigger_tdataVec_3_load",
    "tdataVec_io_fromCsrTrigger_tdataVec_3_tdata2",
    "tdataVec_io_fromCsrTrigger_tEnableVec_0",
    "tdataVec_io_fromCsrTrigger_tEnableVec_1",
    "tdataVec_io_fromCsrTrigger_tEnableVec_2",
    "tdataVec_io_fromCsrTrigger_tEnableVec_3",
    "tdataVec_io_fromCsrTrigger_debugMode",
    "tdataVec_io_fromCsrTrigger_triggerCanRaiseBpExp",
    "tdataVec_io_fromLoadStore_vaddr",
    "tdataVec_io_fromLoadStore_isVectorUnitStride",
    "tdataVec_io_fromLoadStore_mask",
    "tdataVec_io_isPrf",
)

VADDR_MAX = (1 << 50) - 1
TDATA2_LOW_MASK = (1 << 50) - 1


def _slot_prefix(slot: int) -> str:
    return f"tdataVec_io_fromCsrTrigger_tdataVec_{slot}_"


# ---------------------------------------------------------------------------
# Immutable observation snapshot built from real DUT port values.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SlotConfig:
    match_type: int
    select: int
    timing: int
    action: int
    chain: int
    load: int
    tdata2: int
    enable: int


@dataclass(frozen=True)
class MemTriggerSnapshot:
    """One stable combinational observation of all real MemTrigger ports."""

    slots: tuple[SlotConfig, ...]
    debug_mode: int
    trigger_can_raise_bp_exp: int
    vaddr: int
    is_vector_unit_stride: int
    mask: int
    is_prf: int
    trigger_action: int
    source_ports: Mapping[str, int] = field(default_factory=dict)

    @property
    def path_name(self) -> str:
        return "vector" if self.is_vector_unit_stride else "scalar"


def _read_port(source: Any, name: str) -> int:
    if isinstance(source, Mapping):
        if name not in source:
            raise KeyError(f"missing MemTrigger port {name!r}")
        value = source[name]
    else:
        if not hasattr(source, name):
            raise AttributeError(f"source has no MemTrigger port {name!r}")
        value = getattr(source, name)
    if hasattr(value, "value"):
        value = value.value
    return int(value)


def snapshot_from_ports(ports: Mapping[str, int]) -> MemTriggerSnapshot:
    """Build a snapshot from an exact-name mapping of real port values."""

    raw: dict[str, int] = {}
    for name in INPUT_PORT_NAMES:
        raw[name] = _read_port(ports, name)
    raw[OUTPUT_PORT] = _read_port(ports, OUTPUT_PORT)

    slots = []
    for slot in range(4):
        prefix = _slot_prefix(slot)
        slots.append(
            SlotConfig(
                match_type=raw[prefix + "matchType"],
                select=raw[prefix + "select"],
                timing=raw[prefix + "timing"],
                action=raw[prefix + "action"],
                chain=raw[prefix + "chain"],
                load=raw[prefix + "load"],
                tdata2=raw[prefix + "tdata2"],
                enable=raw[f"tdataVec_io_fromCsrTrigger_tEnableVec_{slot}"],
            )
        )
    return MemTriggerSnapshot(
        slots=tuple(slots),
        debug_mode=raw["tdataVec_io_fromCsrTrigger_debugMode"],
        trigger_can_raise_bp_exp=raw[
            "tdataVec_io_fromCsrTrigger_triggerCanRaiseBpExp"
        ],
        vaddr=raw["tdataVec_io_fromLoadStore_vaddr"],
        is_vector_unit_stride=raw["tdataVec_io_fromLoadStore_isVectorUnitStride"],
        mask=raw["tdataVec_io_fromLoadStore_mask"],
        is_prf=raw["tdataVec_io_isPrf"],
        trigger_action=raw[OUTPUT_PORT],
        source_ports=raw,
    )


def snapshot_from_dut(source: Any) -> MemTriggerSnapshot:
    """Read the current real DUT port values (dut wrapper or env exposing .dut).

    The caller must have refreshed the combinational output before this call.
    This function only reads ports; it never changes clocks, pins or internal
    signals.
    """

    if not isinstance(source, Mapping):
        if not hasattr(source, INPUT_PORT_NAMES[0]) and hasattr(source, "dut"):
            source = source.dut
    ports = {name: _read_port(source, name) for name in INPUT_PORT_NAMES}
    ports[OUTPUT_PORT] = _read_port(source, OUTPUT_PORT)
    return snapshot_from_ports(ports)


# ---------------------------------------------------------------------------
# Independent observation classification used only for coverage sampling.
# ---------------------------------------------------------------------------


def _scalar_raw_hit(slot: SlotConfig, snapshot: MemTriggerSnapshot) -> bool:
    if slot.select or snapshot.debug_mode or snapshot.is_prf:
        return False
    if not slot.enable or not slot.load:
        return False
    tdata2_low = slot.tdata2 & TDATA2_LOW_MASK
    if slot.match_type == 3:
        return snapshot.vaddr < tdata2_low
    if slot.match_type == 2:
        return snapshot.vaddr >= tdata2_low
    if slot.match_type == 0:
        return snapshot.vaddr == tdata2_low
    return False


def _vector_raw_hit(slot: SlotConfig, snapshot: MemTriggerSnapshot) -> bool:
    if slot.select or snapshot.debug_mode:
        return False
    if not slot.enable or not slot.load:
        return False
    vaddr_high = (snapshot.vaddr >> 4) & ((1 << 46) - 1)
    tdata2_high = (slot.tdata2 >> 4) & ((1 << 60) - 1)
    if vaddr_high != tdata2_high:
        return False
    select_bit = slot.tdata2 & 0xF
    return bool(((1 << select_bit) & snapshot.mask & 0xFFFF) != 0)


def _raw_hits(snapshot: MemTriggerSnapshot) -> list[bool]:
    if snapshot.is_vector_unit_stride:
        return [_vector_raw_hit(slot, snapshot) for slot in snapshot.slots]
    return [_scalar_raw_hit(slot, snapshot) for slot in snapshot.slots]


def _can_fire(snapshot: MemTriggerSnapshot) -> list[bool]:
    raw = _raw_hits(snapshot)
    result = [False] * 4
    result[0] = raw[0] and not snapshot.slots[0].chain
    for index in range(1, 4):
        current = snapshot.slots[index]
        previous = snapshot.slots[index - 1]
        gate = True
        if previous.chain:
            gate = bool(raw[index - 1]) and (
                previous.timing == current.timing
            )
        result[index] = bool(raw[index] and not current.chain and gate)
    return result


def _boundary_class(value: int, maximum: int) -> int:
    if value == 0:
        return 0
    if value == maximum:
        return 2
    return 1


def _scalar_addr_relation(vaddr: int, tdata2_low: int) -> int:
    if vaddr == tdata2_low:
        return 0
    if vaddr < tdata2_low:
        return 1
    return 2


def _vector_addr_match_class(
    slot: SlotConfig, snapshot: MemTriggerSnapshot
) -> int:
    high_bits_nonzero = (slot.tdata2 >> 50) != 0
    vaddr_high = (snapshot.vaddr >> 4) & ((1 << 46) - 1)
    tdata2_high = (slot.tdata2 >> 4) & ((1 << 60) - 1)
    if high_bits_nonzero:
        return 1  # mismatch_high_nonzero
    if vaddr_high == tdata2_high:
        return 0  # match_high_zero
    return 2  # mismatch_high_zero


def _chain_outcome(
    index: int,
    snapshot: MemTriggerSnapshot,
    raw: list[bool],
    can_fire: list[bool],
) -> int:
    slot = snapshot.slots[index]
    if can_fire[index]:
        return 0  # fired
    if raw[index] and slot.chain:
        return 1  # blocked_self_chain
    if index > 0:
        previous = snapshot.slots[index - 1]
        if (
            raw[index]
            and not slot.chain
            and previous.chain
            and not (
                raw[index - 1]
                and previous.timing == slot.timing
            )
        ):
            return 2  # blocked_prev_gate
    if not raw[index]:
        return 3  # no_raw_hit
    return 4  # defensive residual class (should not be reachable)


# ---------------------------------------------------------------------------
# Formal cover group definitions.
# ---------------------------------------------------------------------------

_SELECT_SUPPRESS = CoverPointDef(
    "suppress_select",
    {"inactive": Bin.values(0), "active": Bin.values(1)},
    description=(
        "C-SCALAR-SUPPRESS/C-VEC-SUPPRESS select suppression: select=0 vs 1 "
        "for the observed slot; scenarios S-SCALAR-SUPPRESS-SELECT, "
        "S-VEC-SUPPRESS-SELECT"
    ),
)

_DEBUGMODE_SUPPRESS = CoverPointDef(
    "suppress_debug_mode",
    {"inactive": Bin.values(0), "active": Bin.values(1)},
    description=(
        "C-SCALAR-SUPPRESS/C-VEC-SUPPRESS debugMode suppression: debugMode=0 vs 1; "
        "scenarios S-SCALAR-SUPPRESS-DEBUGMODE, S-VEC-SUPPRESS-DEBUGMODE"
    ),
)

_TENABLE_SUPPRESS = CoverPointDef(
    "suppress_t_enable",
    {"inactive": Bin.values(0), "active": Bin.values(1)},
    description=(
        "C-SCALAR-SUPPRESS/C-VEC-SUPPRESS tEnable suppression: tEnable=1 vs 0; "
        "scenarios S-SCALAR-SUPPRESS-TENABLE, S-VEC-SUPPRESS-TENABLE"
    ),
)

_LOAD_SUPPRESS = CoverPointDef(
    "suppress_load",
    {"inactive": Bin.values(0), "active": Bin.values(1)},
    description=(
        "C-SCALAR-SUPPRESS/C-VEC-SUPPRESS load type suppression: load=1 vs 0; "
        "scenarios S-SCALAR-SUPPRESS-LOAD, S-VEC-SUPPRESS-LOAD"
    ),
)

_ISPRF_SUPPRESS = CoverPointDef(
    "suppress_is_prf",
    {"inactive": Bin.values(0), "active": Bin.values(1)},
    description=(
        "C-SCALAR-SUPPRESS scalar prefetch suppression: isPrf=0 vs 1; "
        "scenario S-SCALAR-SUPPRESS-ISPRF; vector path ignores isPrf"
    ),
)

_RAW_HIT_POINT = CoverPointDef(
    "raw_hit",
    {"no_hit": Bin.values(0), "hit": Bin.values(1)},
    description=(
        "Independent raw slot-hit classification observed from real input ports; "
        "used only for coverage sampling, not as the checker oracle"
    ),
)


def _suppress_hit_cross(point_name: str, label: str) -> CrossDef:
    return CrossDef(
        f"{point_name}_x_raw_hit",
        (point_name, "raw_hit"),
        include=(
            ("inactive", "hit"),
            ("inactive", "no_hit"),
            ("active", "no_hit"),
        ),
        description=(
            f"{label}: suppression inactive with hit/no-hit and active with no-hit; "
            "the active+hit combination is unreachable by definition"
        ),
    )


SCALAR_COVERAGE = CoverGroupDef(
    "memtrigger.scalar",
    points=(
        CoverPointDef(
            "slot",
            {f"slot_{i}": Bin.values(i) for i in range(4)},
            description=(
                "G-SCALAR single-slot isolation across all four slots; "
                "C-SCALAR-MATCH/C-SCALAR-SUPPRESS"
            ),
        ),
        CoverPointDef(
            "match_type",
            {
                "eq_mt0": Bin.values(0),
                "napot_mt1": Bin.values(1),
                "ge_mt2": Bin.values(2),
                "lt_mt3": Bin.values(3),
            },
            description=(
                "C-SCALAR-MATCH/R-SCALAR-MATCH matchType 0/1/2/3; "
                "scenarios S-SCALAR-MATCH-EQ, S-SCALAR-MATCH-NAPOT, "
                "S-SCALAR-MATCH-GE, S-SCALAR-MATCH-LT"
            ),
        ),
        CoverPointDef(
            "addr_relation",
            {"eq": Bin.values(0), "lt": Bin.values(1), "gt": Bin.values(2)},
            description=(
                "C-SCALAR-MATCH vaddr vs tdata2[49:0] equal/less/greater boundary; "
                "scenarios S-SCALAR-MATCH-EQ/GE/LT"
            ),
        ),
        CoverPointDef(
            "high_bits_nonzero",
            {"high_zero": Bin.values(0), "high_nonzero": Bin.values(1)},
            description=(
                "C-SCALAR-MATCH scalar ignores tdata2[63:50]; "
                "scenario S-SCALAR-MATCH-HIGHBITS"
            ),
        ),
        CoverPointDef(
            "vaddr_class",
            {"zero": Bin.values(0), "mid": Bin.values(1), "max": Bin.values(2)},
            description=(
                "C-SCALAR-MATCH vaddr 0 / mid / 2^50-1 endpoint boundary"
            ),
        ),
        CoverPointDef(
            "tdata2_low_class",
            {"zero": Bin.values(0), "mid": Bin.values(1), "max": Bin.values(2)},
            description=(
                "C-SCALAR-MATCH tdata2[49:0] 0 / mid / 2^50-1 endpoint boundary"
            ),
        ),
        _SELECT_SUPPRESS,
        _DEBUGMODE_SUPPRESS,
        _ISPRF_SUPPRESS,
        _TENABLE_SUPPRESS,
        _LOAD_SUPPRESS,
        _RAW_HIT_POINT,
    ),
    crosses=(
        CrossDef(
            "match_type_x_addr_relation",
            ("match_type", "addr_relation"),
            include=(
                ("eq_mt0", "eq"),
                ("eq_mt0", "lt"),
                ("eq_mt0", "gt"),
                ("napot_mt1", "eq"),
                ("napot_mt1", "lt"),
                ("napot_mt1", "gt"),
                ("ge_mt2", "eq"),
                ("ge_mt2", "lt"),
                ("ge_mt2", "gt"),
                ("lt_mt3", "eq"),
                ("lt_mt3", "lt"),
                ("lt_mt3", "gt"),
            ),
            description=(
                "C-SCALAR-MATCH/R-SCALAR-MATCH matchType x address relation cross; "
                "scenarios S-SCALAR-MATCH-EQ/GE/LT/NAPOT"
            ),
        ),
        CrossDef(
            "high_bits_x_raw_hit",
            ("high_bits_nonzero", "raw_hit"),
            include=(
                ("high_zero", "hit"),
                ("high_zero", "no_hit"),
                ("high_nonzero", "hit"),
                ("high_nonzero", "no_hit"),
            ),
            description=(
                "C-SCALAR-MATCH tdata2[63:50] nonzero with matching low bits must "
                "still hit; scenario S-SCALAR-MATCH-HIGHBITS"
            ),
        ),
        _suppress_hit_cross(
            "suppress_select", "C-SCALAR-SUPPRESS S-SCALAR-SUPPRESS-SELECT"
        ),
        _suppress_hit_cross(
            "suppress_debug_mode",
            "C-SCALAR-SUPPRESS S-SCALAR-SUPPRESS-DEBUGMODE",
        ),
        _suppress_hit_cross(
            "suppress_is_prf", "C-SCALAR-SUPPRESS S-SCALAR-SUPPRESS-ISPRF"
        ),
        _suppress_hit_cross(
            "suppress_t_enable",
            "C-SCALAR-SUPPRESS S-SCALAR-SUPPRESS-TENABLE",
        ),
        _suppress_hit_cross(
            "suppress_load", "C-SCALAR-SUPPRESS S-SCALAR-SUPPRESS-LOAD"
        ),
    ),
    description=(
        "G-SCALAR scalar load path coverage; requirements R-SCALAR-MATCH, "
        "R-SCALAR-SUPPRESS; checkpoints C-SCALAR-MATCH, C-SCALAR-SUPPRESS; "
        "scenarios S-SCALAR-MATCH-EQ, S-SCALAR-MATCH-GE, S-SCALAR-MATCH-LT, "
        "S-SCALAR-MATCH-NAPOT, S-SCALAR-MATCH-HIGHBITS, "
        "S-SCALAR-SUPPRESS-SELECT, S-SCALAR-SUPPRESS-DEBUGMODE, "
        "S-SCALAR-SUPPRESS-ISPRF, S-SCALAR-SUPPRESS-TENABLE, "
        "S-SCALAR-SUPPRESS-LOAD; observed from real input ports "
        "tdataVec_io_fromCsrTrigger_* / tdataVec_io_fromLoadStore_* / "
        "tdataVec_io_isPrf and output tdataVec_io_toLoadStore_triggerAction"
    ),
)


VECTOR_COVERAGE = CoverGroupDef(
    "memtrigger.vector",
    points=(
        CoverPointDef(
            "slot",
            {f"slot_{i}": Bin.values(i) for i in range(4)},
            description=(
                "G-VEC single-slot isolation across all four slots; "
                "C-VEC-MATCH/C-VEC-SUPPRESS"
            ),
        ),
        CoverPointDef(
            "addr_match_class",
            {
                "match_high_zero": Bin.values(0),
                "mismatch_high_nonzero": Bin.values(1),
                "mismatch_high_zero": Bin.values(2),
            },
            description=(
                "C-VEC-MATCH/C-VEC-SUPPRESS high 60-bit address comparison and "
                "tdata2[63:50] nonzero truncation; scenarios S-VEC-MATCH-HIGH60, "
                "S-VEC-MISMATCH-HIGH60-TRUNC"
            ),
        ),
        CoverPointDef(
            "sel_bit",
            {f"bit_{i}": Bin.values(i) for i in range(16)},
            description=(
                "C-VEC-MATCH/R-VEC-MATCH tdata2[3:0] selects mask bit 0..15; "
                "scenarios S-VEC-MATCH-MASK-BITS, S-VEC-MISMATCH-MASK"
            ),
        ),
        CoverPointDef(
            "mask_selected",
            {"selected_zero": Bin.values(0), "selected_one": Bin.values(1)},
            description=(
                "C-VEC-MATCH mask[tdata2[3:0]] selected bit value; "
                "scenarios S-VEC-MATCH-MASK-BITS, S-VEC-MISMATCH-MASK"
            ),
        ),
        CoverPointDef(
            "mask_any",
            {"mask_zero": Bin.values(0), "mask_nonzero": Bin.values(1)},
            description=(
                "C-VEC-SUPPRESS mask all-zero vs nonzero control; distinguishes "
                "selected-bit semantics from any-mask-bit semantics"
            ),
        ),
        CoverPointDef(
            "is_prf",
            {"is_prf_0": Bin.values(0), "is_prf_1": Bin.values(1)},
            description=(
                "C-VEC-MATCH vector path ignores isPrf; "
                "scenario S-VEC-MATCH-ISPRF"
            ),
        ),
        _SELECT_SUPPRESS,
        _DEBUGMODE_SUPPRESS,
        _TENABLE_SUPPRESS,
        _LOAD_SUPPRESS,
        _RAW_HIT_POINT,
    ),
    crosses=(
        CrossDef(
            "sel_bit_x_mask_selected",
            ("sel_bit", "mask_selected"),
            include=tuple(
                (f"bit_{i}", selected)
                for i in range(16)
                for selected in ("selected_zero", "selected_one")
            ),
            description=(
                "C-VEC-MATCH/R-VEC-MATCH all 16 tdata2[3:0] selections with "
                "selected mask bit 0 and 1; scenarios S-VEC-MATCH-MASK-BITS, "
                "S-VEC-MISMATCH-MASK"
            ),
        ),
        CrossDef(
            "is_prf_x_raw_hit",
            ("is_prf", "raw_hit"),
            include=(
                ("is_prf_0", "hit"),
                ("is_prf_0", "no_hit"),
                ("is_prf_1", "hit"),
                ("is_prf_1", "no_hit"),
            ),
            description=(
                "C-VEC-MATCH hit/miss x isPrf=0/1 cross; "
                "scenario S-VEC-MATCH-ISPRF"
            ),
        ),
        CrossDef(
            "addr_match_class_x_raw_hit",
            ("addr_match_class", "raw_hit"),
            include=(
                ("match_high_zero", "hit"),
                ("match_high_zero", "no_hit"),
                ("mismatch_high_nonzero", "no_hit"),
                ("mismatch_high_zero", "no_hit"),
            ),
            description=(
                "C-VEC-MATCH/C-VEC-SUPPRESS high-60 mismatch and truncation must "
                "not hit; scenario S-VEC-MISMATCH-HIGH60-TRUNC"
            ),
        ),
        _suppress_hit_cross(
            "suppress_select", "C-VEC-SUPPRESS S-VEC-SUPPRESS-SELECT"
        ),
        _suppress_hit_cross(
            "suppress_debug_mode",
            "C-VEC-SUPPRESS S-VEC-SUPPRESS-DEBUGMODE",
        ),
        _suppress_hit_cross(
            "suppress_t_enable", "C-VEC-SUPPRESS S-VEC-SUPPRESS-TENABLE"
        ),
        _suppress_hit_cross(
            "suppress_load", "C-VEC-SUPPRESS S-VEC-SUPPRESS-LOAD"
        ),
    ),
    description=(
        "G-VEC vector unit-stride load path coverage; requirements R-VEC-MATCH, "
        "R-VEC-SUPPRESS; checkpoints C-VEC-MATCH, C-VEC-SUPPRESS; scenarios "
        "S-VEC-MATCH-HIGH60, S-VEC-MATCH-MASK-BITS, S-VEC-MATCH-ISPRF, "
        "S-VEC-MISMATCH-HIGH60-TRUNC, S-VEC-MISMATCH-MASK, "
        "S-VEC-SUPPRESS-SELECT, S-VEC-SUPPRESS-DEBUGMODE, "
        "S-VEC-SUPPRESS-TENABLE, S-VEC-SUPPRESS-LOAD; observed from real input "
        "ports tdataVec_io_fromCsrTrigger_* / tdataVec_io_fromLoadStore_* / "
        "tdataVec_io_isPrf and output tdataVec_io_toLoadStore_triggerAction"
    ),
)


CHAIN_COVERAGE = CoverGroupDef(
    "memtrigger.chain",
    points=(
        CoverPointDef(
            "slot",
            {f"slot_{i}": Bin.values(i) for i in range(4)},
            description=(
                "G-CHAIN adjacent slot gating including slot 0 self-chain; "
                "C-CHAIN-GATE"
            ),
        ),
        CoverPointDef(
            "self_chain",
            {"chain_0": Bin.values(0), "chain_1": Bin.values(1)},
            description=(
                "C-CHAIN-GATE self chain=1 blocks firing; "
                "scenario S-CHAIN-SELF"
            ),
        ),
        CoverPointDef(
            "self_raw_hit",
            {"no_raw_hit": Bin.values(0), "raw_hit": Bin.values(1)},
            description=(
                "C-CHAIN-GATE independent raw hit of the observed slot; "
                "scenario S-CHAIN-RAW-NOT-CANFIRE"
            ),
        ),
        CoverPointDef(
            "self_can_fire",
            {"blocked": Bin.values(0), "fired": Bin.values(1)},
            description=(
                "C-CHAIN-GATE independent canFire of the observed slot; "
                "scenario S-CHAIN-PREV-TIMING"
            ),
        ),
        CoverPointDef(
            "prev_chain",
            {"prev_chain_0": Bin.values(0), "prev_chain_1": Bin.values(1)},
            description=(
                "C-CHAIN-GATE previous slot chain=0/1; "
                "scenario S-CHAIN-PREV-TIMING"
            ),
        ),
        CoverPointDef(
            "prev_raw_hit",
            {"prev_no_hit": Bin.values(0), "prev_hit": Bin.values(1)},
            description=(
                "C-CHAIN-GATE previous slot raw hit used by the gate; "
                "scenario S-CHAIN-RAW-NOT-CANFIRE"
            ),
        ),
        CoverPointDef(
            "prev_can_fire",
            {"prev_blocked": Bin.values(0), "prev_fired": Bin.values(1)},
            description=(
                "C-CHAIN-GATE previous slot canFire; distinguishes raw hit from "
                "canFire; scenario S-CHAIN-RAW-NOT-CANFIRE"
            ),
        ),
        CoverPointDef(
            "timing_equal",
            {"timing_0": Bin.values(0), "timing_1": Bin.values(1)},
            description=(
                "C-CHAIN-GATE adjacent timing equality; "
                "scenario S-CHAIN-PREV-TIMING"
            ),
        ),
        CoverPointDef(
            "prev_raw_vs_canfire",
            {
                "prev_raw_miss": Bin.values(0),
                "prev_raw_hit_blocked": Bin.values(1),
                "prev_raw_hit_fired": Bin.values(2),
            },
            description=(
                "C-CHAIN-GATE raw hit vs canFire distinction; "
                "scenario S-CHAIN-RAW-NOT-CANFIRE"
            ),
        ),
        CoverPointDef(
            "chain_outcome",
            {
                "fired": Bin.values(0),
                "blocked_self_chain": Bin.values(1),
                "blocked_prev_gate": Bin.values(2),
                "no_raw_hit": Bin.values(3),
            },
            description=(
                "C-CHAIN-GATE per-slot chain outcome; scenarios S-CHAIN-SELF, "
                "S-CHAIN-PREV-TIMING, S-CHAIN-RAW-NOT-CANFIRE"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "slot_x_self_chain",
            ("slot", "self_chain"),
            include=tuple(
                (f"slot_{i}", chain)
                for i in range(4)
                for chain in ("chain_0", "chain_1")
            ),
            description=(
                "C-CHAIN-GATE every slot with self chain=0/1 including slot 0; "
                "scenario S-CHAIN-SELF"
            ),
        ),
        CrossDef(
            "prev_gate_x",
            ("prev_chain", "prev_raw_hit", "timing_equal"),
            include=tuple(
                (prev_chain, prev_raw_hit, timing_equal)
                for prev_chain in ("prev_chain_0", "prev_chain_1")
                for prev_raw_hit in ("prev_no_hit", "prev_hit")
                for timing_equal in ("timing_0", "timing_1")
            ),
            description=(
                "C-CHAIN-GATE previous chain x raw hit x timing equality cross; "
                "scenario S-CHAIN-PREV-TIMING"
            ),
        ),
    ),
    description=(
        "G-CHAIN four-slot chain gating coverage; requirement R-CHAIN-GATE; "
        "checkpoint C-CHAIN-GATE; scenarios S-CHAIN-SELF, S-CHAIN-PREV-TIMING, "
        "S-CHAIN-RAW-NOT-CANFIRE; observed from real input ports "
        "tdataVec_io_fromCsrTrigger_tdataVec_0..3_* and output "
        "tdataVec_io_toLoadStore_triggerAction"
    ),
)


ACTION_COVERAGE = CoverGroupDef(
    "memtrigger.action",
    points=(
        CoverPointDef(
            "observed_action",
            {
                "debug_mode_4h1": Bin.values(0x1),
                "breakpoint_4hA": Bin.values(0xA),
                "none_4hF": Bin.values(0xF),
                "documented_bp_4h0_conflict": Bin.ignore(Bin.values(0x0)),
            },
            description=(
                "C-ACTION-DMODE/C-ACTION-BP/C-ACTION-NONE observed real output "
                "tdataVec_io_toLoadStore_triggerAction; 4'hA is the observed RTL "
                "breakpoint encoding while design__load-trigger.md says 4'h0 "
                "(R-ACTION-BP remains open); 4'h0 is an ignore bin documenting "
                "the unresolved documentation conflict, not a required hit"
            ),
        ),
        CoverPointDef(
            "dmode_can_fire",
            {"dmode_absent": Bin.values(0), "dmode_present": Bin.values(1)},
            description=(
                "C-ACTION-DMODE any canFire slot with action=4'h1; "
                "scenarios S-ACTION-DMODE, S-ACTION-DMODE-PRIORITY"
            ),
        ),
        CoverPointDef(
            "bp_can_fire",
            {"bp_absent": Bin.values(0), "bp_present": Bin.values(1)},
            description=(
                "C-ACTION-BP any canFire slot with action=4'h0; "
                "scenarios S-ACTION-BP-ENABLED, S-ACTION-BP-PRECONDITION"
            ),
        ),
        CoverPointDef(
            "bp_exp",
            {"bp_exp_0": Bin.values(0), "bp_exp_1": Bin.values(1)},
            description=(
                "C-ACTION-BP/C-ACTION-NONE triggerCanRaiseBpExp=0/1 gating; "
                "scenarios S-ACTION-NONE-BP-DISABLED, S-ACTION-BP-ENABLED"
            ),
        ),
        CoverPointDef(
            "can_fire_count",
            {
                "none": Bin.values(0),
                "single": Bin.values(1),
                "multi": Bin.ranges((2, 4)),
            },
            description=(
                "C-ACTION-DMODE/C-ACTION-NONE number of canFire slots; "
                "scenario S-ACTION-MULTI-SLOT"
            ),
        ),
        CoverPointDef(
            "unsupported_can_fire",
            {"absent": Bin.values(0), "present": Bin.values(1)},
            description=(
                "C-ACTION-NONE canFire slot action outside 4'h0/4'h1; "
                "scenario S-ACTION-NONE-UNSUPPORTED"
            ),
        ),
        CoverPointDef(
            "priority_class",
            {
                "dmode": Bin.values(0),
                "bp_enabled": Bin.values(1),
                "bp_disabled": Bin.values(2),
                "none_or_unsupported": Bin.values(3),
            },
            description=(
                "C-ACTION-DMODE/C-ACTION-BP/C-ACTION-NONE priority classification: "
                "any DebugMode first, then breakpoint gated by bpExp, else none; "
                "scenarios S-ACTION-DMODE-PRIORITY, S-ACTION-BP-ENABLED, "
                "S-ACTION-NONE-DEFAULT, S-ACTION-NONE-BP-DISABLED, "
                "S-ACTION-NONE-UNSUPPORTED"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "action_priority_x",
            ("dmode_can_fire", "bp_can_fire", "bp_exp"),
            include=tuple(
                (dmode, bp, bp_exp)
                for dmode in ("dmode_absent", "dmode_present")
                for bp in ("bp_absent", "bp_present")
                for bp_exp in ("bp_exp_0", "bp_exp_1")
            ),
            description=(
                "C-ACTION-DMODE/C-ACTION-BP/C-ACTION-NONE priority cross: "
                "DebugMode vs breakpoint vs bpExp gating; scenarios "
                "S-ACTION-DMODE-PRIORITY, S-ACTION-MULTI-SLOT, "
                "S-ACTION-BP-PRECONDITION"
            ),
        ),
        CrossDef(
            "unsupported_x_bp_exp",
            ("unsupported_can_fire", "bp_exp"),
            include=(
                ("absent", "bp_exp_0"),
                ("absent", "bp_exp_1"),
                ("present", "bp_exp_0"),
                ("present", "bp_exp_1"),
            ),
            description=(
                "C-ACTION-NONE unsupported action encoding with bpExp 0/1; "
                "scenario S-ACTION-NONE-UNSUPPORTED"
            ),
        ),
    ),
    description=(
        "G-ACTION action aggregation and priority coverage; requirements "
        "R-ACTION-DMODE, R-ACTION-BP, R-ACTION-NONE; checkpoints "
        "C-ACTION-DMODE, C-ACTION-BP, C-ACTION-NONE; scenarios S-ACTION-DMODE, "
        "S-ACTION-DMODE-PRIORITY, S-ACTION-MULTI-SLOT, S-ACTION-BP-ENABLED, "
        "S-ACTION-BP-PRECONDITION, S-ACTION-NONE-DEFAULT, "
        "S-ACTION-NONE-BP-DISABLED, S-ACTION-NONE-UNSUPPORTED; observed from "
        "real output tdataVec_io_toLoadStore_triggerAction and real input ports "
        "tdataVec_io_fromCsrTrigger_* / tdataVec_io_fromLoadStore_* / "
        "tdataVec_io_isPrf"
    ),
)


COVERAGE_GROUP_DEFS = {
    "scalar": SCALAR_COVERAGE,
    "vector": VECTOR_COVERAGE,
    "chain": CHAIN_COVERAGE,
    "action": ACTION_COVERAGE,
}

FORMAL_GROUP_INSTANCES = {
    "scalar": "memtrigger.scalar",
    "vector": "memtrigger.vector",
    "chain": "memtrigger.chain",
    "action": "memtrigger.action",
}

# Checkpoint -> formal group / points -> planned sampling entry.  The sampling
# entry is MemTriggerCoverage.observe_dut() (or sample_snapshot()) called on the
# same consumption path after the independent checker compares triggerAction.
CHECKPOINT_COVERAGE_MAP = {
    "C-SCALAR-MATCH": {
        "group": "memtrigger.scalar",
        "points": (
            "slot",
            "match_type",
            "addr_relation",
            "high_bits_nonzero",
            "vaddr_class",
            "tdata2_low_class",
            "raw_hit",
        ),
        "crosses": ("match_type_x_addr_relation", "high_bits_x_raw_hit"),
        "sampling": "MemTriggerCoverage.observe_dut / sample_snapshot",
    },
    "C-SCALAR-SUPPRESS": {
        "group": "memtrigger.scalar",
        "points": (
            "suppress_select",
            "suppress_debug_mode",
            "suppress_is_prf",
            "suppress_t_enable",
            "suppress_load",
            "raw_hit",
        ),
        "crosses": (
            "suppress_select_x_raw_hit",
            "suppress_debug_mode_x_raw_hit",
            "suppress_is_prf_x_raw_hit",
            "suppress_t_enable_x_raw_hit",
            "suppress_load_x_raw_hit",
        ),
        "sampling": "MemTriggerCoverage.observe_dut / sample_snapshot",
    },
    "C-VEC-MATCH": {
        "group": "memtrigger.vector",
        "points": (
            "slot",
            "addr_match_class",
            "sel_bit",
            "mask_selected",
            "is_prf",
            "raw_hit",
        ),
        "crosses": (
            "sel_bit_x_mask_selected",
            "is_prf_x_raw_hit",
            "addr_match_class_x_raw_hit",
        ),
        "sampling": "MemTriggerCoverage.observe_dut / sample_snapshot",
    },
    "C-VEC-SUPPRESS": {
        "group": "memtrigger.vector",
        "points": (
            "suppress_select",
            "suppress_debug_mode",
            "suppress_t_enable",
            "suppress_load",
            "mask_any",
            "raw_hit",
        ),
        "crosses": (
            "suppress_select_x_raw_hit",
            "suppress_debug_mode_x_raw_hit",
            "suppress_t_enable_x_raw_hit",
            "suppress_load_x_raw_hit",
            "addr_match_class_x_raw_hit",
        ),
        "sampling": "MemTriggerCoverage.observe_dut / sample_snapshot",
    },
    "C-CHAIN-GATE": {
        "group": "memtrigger.chain",
        "points": (
            "slot",
            "self_chain",
            "self_raw_hit",
            "self_can_fire",
            "prev_chain",
            "prev_raw_hit",
            "prev_can_fire",
            "timing_equal",
            "prev_raw_vs_canfire",
            "chain_outcome",
        ),
        "crosses": ("slot_x_self_chain", "prev_gate_x"),
        "sampling": "MemTriggerCoverage.observe_dut / sample_snapshot",
    },
    "C-ACTION-DMODE": {
        "group": "memtrigger.action",
        "points": (
            "observed_action",
            "dmode_can_fire",
            "bp_can_fire",
            "can_fire_count",
            "priority_class",
        ),
        "crosses": ("action_priority_x",),
        "sampling": "MemTriggerCoverage.observe_dut / sample_snapshot",
    },
    "C-ACTION-BP": {
        "group": "memtrigger.action",
        "points": (
            "observed_action",
            "bp_can_fire",
            "bp_exp",
            "priority_class",
        ),
        "crosses": ("action_priority_x",),
        "sampling": "MemTriggerCoverage.observe_dut / sample_snapshot",
    },
    "C-ACTION-NONE": {
        "group": "memtrigger.action",
        "points": (
            "observed_action",
            "dmode_can_fire",
            "bp_can_fire",
            "bp_exp",
            "can_fire_count",
            "unsupported_can_fire",
            "priority_class",
        ),
        "crosses": ("action_priority_x", "unsupported_x_bp_exp"),
        "sampling": "MemTriggerCoverage.observe_dut / sample_snapshot",
    },
}

# Auxiliary self-check group.  It is always instantiated with capture=False so
# its local assertions never enter the formal functional-coverage JSON.
SELFTEST_COVERAGE = CoverGroupDef(
    "memtrigger.coverage_selftest",
    points=(
        CoverPointDef(
            "probe",
            {"scalar": Bin.values(0), "vector": Bin.values(1)},
            description="Auxiliary self-check probe path (capture=False)",
        ),
        CoverPointDef(
            "raw_hit",
            {"no_hit": Bin.values(0), "hit": Bin.values(1)},
            description="Auxiliary self-check raw hit (capture=False)",
        ),
        CoverPointDef(
            "can_fire",
            {"blocked": Bin.values(0), "fired": Bin.values(1)},
            description="Auxiliary self-check canFire (capture=False)",
        ),
    ),
    description=(
        "Auxiliary capture=False self-check group for local sampling assertions; "
        "not a formal functional-coverage group and not verification credit"
    ),
)


# ---------------------------------------------------------------------------
# Sampling implementation.
# ---------------------------------------------------------------------------


class MemTriggerCoverage:
    """Formal functional coverage sampling for one test / execution."""

    def __init__(self, *, capture: bool = True) -> None:
        self.capture = bool(capture)
        self.groups: dict[str, CoverGroup] = {
            key: definition.instantiate(
                FORMAL_GROUP_INSTANCES[key], capture=self.capture
            )
            for key, definition in COVERAGE_GROUP_DEFS.items()
        }

    def sample_snapshot(
        self, snapshot: MemTriggerSnapshot, *, compared: bool = True
    ) -> dict[str, list[Any]] | None:
        """Sample all formal groups from one stable real-port observation.

        The compared argument documents the consumption contract: the caller
        passes True only after the independent checker has evaluated this
        observation's triggerAction (value comparison or explicit open
        classification).  When False no bin is recorded.  Observed bins of an
        open breakpoint outcome record reached stimulus/encoding only and are
        never a correctness verdict.
        """

        if not compared:
            return None

        raw_hits = _raw_hits(snapshot)
        can_fire = _can_fire(snapshot)
        samples: dict[str, list[Any]] = {
            "scalar": [],
            "vector": [],
            "chain": [],
            "action": [],
        }

        for index, slot in enumerate(snapshot.slots):
            if not snapshot.is_vector_unit_stride:
                tdata2_low = slot.tdata2 & TDATA2_LOW_MASK
                scalar_sample = {
                    "slot": index,
                    "match_type": slot.match_type,
                    "addr_relation": _scalar_addr_relation(
                        snapshot.vaddr, tdata2_low
                    ),
                    "high_bits_nonzero": int((slot.tdata2 >> 50) != 0),
                    "vaddr_class": _boundary_class(snapshot.vaddr, VADDR_MAX),
                    "tdata2_low_class": _boundary_class(
                        tdata2_low, TDATA2_LOW_MASK
                    ),
                    "suppress_select": slot.select,
                    "suppress_debug_mode": snapshot.debug_mode,
                    "suppress_is_prf": snapshot.is_prf,
                    "suppress_t_enable": int(not slot.enable),
                    "suppress_load": int(not slot.load),
                    "raw_hit": int(raw_hits[index]),
                }
                samples["scalar"].append(
                    self.groups["scalar"].sample(scalar_sample)
                )
            else:
                select_bit = slot.tdata2 & 0xF
                mask_selected = int(
                    ((1 << select_bit) & snapshot.mask & 0xFFFF) != 0
                )
                vector_sample = {
                    "slot": index,
                    "addr_match_class": _vector_addr_match_class(slot, snapshot),
                    "sel_bit": select_bit,
                    "mask_selected": mask_selected,
                    "mask_any": int((snapshot.mask & 0xFFFF) != 0),
                    "is_prf": snapshot.is_prf,
                    "suppress_select": slot.select,
                    "suppress_debug_mode": snapshot.debug_mode,
                    "suppress_t_enable": int(not slot.enable),
                    "suppress_load": int(not slot.load),
                    "raw_hit": int(raw_hits[index]),
                }
                samples["vector"].append(
                    self.groups["vector"].sample(vector_sample)
                )

            previous = snapshot.slots[index - 1] if index > 0 else None
            timing_equal = int(
                previous is not None and previous.timing == slot.timing
            )
            prev_raw = int(raw_hits[index - 1]) if index > 0 else 0
            prev_fire = int(can_fire[index - 1]) if index > 0 else 0
            if prev_raw == 0:
                prev_relation = 0
            elif prev_fire == 0:
                prev_relation = 1
            else:
                prev_relation = 2
            chain_sample = {
                "slot": index,
                "self_chain": slot.chain,
                "self_raw_hit": int(raw_hits[index]),
                "self_can_fire": int(can_fire[index]),
                "prev_chain": previous.chain if previous is not None else 0,
                "prev_raw_hit": prev_raw,
                "prev_can_fire": prev_fire,
                "timing_equal": timing_equal,
                "prev_raw_vs_canfire": prev_relation,
                "chain_outcome": _chain_outcome(
                    index, snapshot, raw_hits, can_fire
                ),
            }
            samples["chain"].append(self.groups["chain"].sample(chain_sample))

        dmode_present = any(
            can_fire[i] and snapshot.slots[i].action == 0x1 for i in range(4)
        )
        bp_present = any(
            can_fire[i] and snapshot.slots[i].action == 0x0 for i in range(4)
        )
        unsupported_present = any(
            can_fire[i] and snapshot.slots[i].action not in (0x0, 0x1)
            for i in range(4)
        )
        if dmode_present:
            priority = 0
        elif bp_present and snapshot.trigger_can_raise_bp_exp:
            priority = 1
        elif bp_present:
            priority = 2
        else:
            priority = 3
        action_sample = {
            "observed_action": snapshot.trigger_action,
            "dmode_can_fire": int(dmode_present),
            "bp_can_fire": int(bp_present),
            "bp_exp": snapshot.trigger_can_raise_bp_exp,
            "can_fire_count": sum(1 for item in can_fire if item),
            "unsupported_can_fire": int(unsupported_present),
            "priority_class": priority,
        }
        samples["action"].append(self.groups["action"].sample(action_sample))
        return samples

    def observe_dut(self, source: Any, *, compared: bool = True):
        """Snapshot the live real DUT ports and sample all formal groups."""

        return self.sample_snapshot(snapshot_from_dut(source), compared=compared)

    def report(self) -> dict[str, Any]:
        return CoverageDatabase(self.groups.values()).report()


def create_coverage(*, capture: bool = True) -> MemTriggerCoverage:
    """Create a fresh per-test formal coverage collector."""

    return MemTriggerCoverage(capture=capture)


def check_coverage_consistency() -> None:
    """Mechanical traceability check; does not prove DUT behaviour or comparison."""

    descriptions = []
    for definition in COVERAGE_GROUP_DEFS.values():
        descriptions.append(definition.description)
        for point in definition.points:
            descriptions.append(point.description)
            for bin_name in point.bins:
                if not bin_name:
                    raise AssertionError("empty coverage bin name")
        for cross in definition.crosses:
            descriptions.append(cross.description)
    text = " ".join(descriptions)
    missing_checkpoints = [item for item in CHECKPOINT_IDS if item not in text]
    if missing_checkpoints:
        raise AssertionError(
            f"coverage descriptions miss checkpoints: {missing_checkpoints}"
        )
    missing_scenarios = [item for item in SCENARIO_IDS if item not in text]
    if missing_scenarios:
        raise AssertionError(
            f"coverage descriptions miss scenarios: {missing_scenarios}"
        )
    missing_requirements = [
        item for item in REQUIREMENT_IDS if item not in text
    ]
    if missing_requirements:
        raise AssertionError(
            f"coverage descriptions miss requirements: {missing_requirements}"
        )
    for name in FORMAL_GROUP_INSTANCES.values():
        if not name:
            raise AssertionError("empty formal group instance name")
    if SELFTEST_COVERAGE.name in FORMAL_GROUP_INSTANCES.values():
        raise AssertionError("self-check group must not be a formal instance")
    for anchor_name, anchor_value in (
        ("LEGAL_STIMULUS_ENTRY", LEGAL_STIMULUS_ENTRY),
        ("SAMPLING_PHASE", SAMPLING_PHASE),
        ("VALIDITY_CONDITION", VALIDITY_CONDITION),
        ("COMPARISON_LOCATION", COMPARISON_LOCATION),
    ):
        if not anchor_value:
            raise AssertionError(f"missing traceability anchor {anchor_name}")
    for definition in COVERAGE_GROUP_DEFS.values():
        if definition.goal != 100.0:
            raise AssertionError(
                f"formal group {definition.name} goal changed from 100%"
            )
        for point in definition.points:
            if point.goal != 100.0 or point.weight != 1:
                raise AssertionError(
                    f"formal point {point.name} goal/weight changed"
                )
            for named in point._named_bins:
                if named.spec.at_least != 1:
                    raise AssertionError(
                        f"formal point {point.name} bin threshold changed"
                    )
        for cross in definition.crosses:
            if cross.goal != 100.0 or cross.weight != 1 or cross.at_least != 1:
                raise AssertionError(
                    f"formal cross {cross.name} goal/weight/threshold changed"
                )
            if not cross.include:
                raise AssertionError(
                    f"formal cross {cross.name} must keep explicit include ranges"
                )
    mapped = set(CHECKPOINT_COVERAGE_MAP)
    if mapped != set(CHECKPOINT_IDS):
        raise AssertionError(
            f"checkpoint coverage map mismatch: {sorted(mapped)} vs {CHECKPOINT_IDS}"
        )
    group_defs = {
        FORMAL_GROUP_INSTANCES[key]: definition
        for key, definition in COVERAGE_GROUP_DEFS.items()
    }
    for checkpoint, entry in CHECKPOINT_COVERAGE_MAP.items():
        definition = group_defs.get(entry["group"])
        if definition is None:
            raise AssertionError(
                f"{checkpoint} references unknown group {entry['group']}"
            )
        point_names = {point.name for point in definition.points}
        cross_names = {cross.name for cross in definition.crosses}
        for name in entry["points"]:
            if name not in point_names:
                raise AssertionError(
                    f"{checkpoint} references missing point {name}"
                )
        for name in entry["crosses"]:
            if name not in cross_names:
                raise AssertionError(
                    f"{checkpoint} references missing cross {name}"
                )
        if not entry["sampling"]:
            raise AssertionError(f"{checkpoint} has no sampling entry")


def _selftest_ports() -> dict[str, int]:
    """Synthetic port mapping used only by the capture=False self-check."""

    ports = {name: 0 for name in INPUT_PORT_NAMES}
    ports[OUTPUT_PORT] = 0xF
    # Scalar slot 0: matchType=0 equality hit, action=4'h1 -> DebugMode.
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_matchType"] = 0
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_action"] = 0x1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_load"] = 1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_tdata2"] = 0x1234
    ports["tdataVec_io_fromCsrTrigger_tEnableVec_0"] = 1
    ports["tdataVec_io_fromLoadStore_vaddr"] = 0x1234
    ports[OUTPUT_PORT] = 0x1
    return ports


def _selftest_vector_ports() -> dict[str, int]:
    ports = {name: 0 for name in INPUT_PORT_NAMES}
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_action"] = 0x1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_load"] = 1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_tdata2"] = (0x20 << 4) | 0x3
    ports["tdataVec_io_fromCsrTrigger_tEnableVec_0"] = 1
    ports["tdataVec_io_fromLoadStore_vaddr"] = (0x20 << 4) | 0x7
    ports["tdataVec_io_fromLoadStore_isVectorUnitStride"] = 1
    ports["tdataVec_io_fromLoadStore_mask"] = 1 << 3
    ports["tdataVec_io_isPrf"] = 1
    ports[OUTPUT_PORT] = 0x1
    return ports


def _selftest_chain_ports() -> dict[str, int]:
    ports = {name: 0 for name in INPUT_PORT_NAMES}
    # Slot 0 raw hit but self chain=1 -> blocked; slot 1 raw hit -> fires.
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_action"] = 0x1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_load"] = 1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_chain"] = 1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_0_tdata2"] = 0x20
    ports["tdataVec_io_fromCsrTrigger_tEnableVec_0"] = 1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_1_action"] = 0x1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_1_load"] = 1
    ports["tdataVec_io_fromCsrTrigger_tdataVec_1_tdata2"] = 0x20
    ports["tdataVec_io_fromCsrTrigger_tEnableVec_1"] = 1
    ports["tdataVec_io_fromLoadStore_vaddr"] = 0x20
    ports[OUTPUT_PORT] = 0x1
    return ports


def run_coverage_self_check() -> dict[str, Any]:
    """Run local capture=False assertions for the coverage sampling code.

    This is an auxiliary model check only: it does not instantiate the DUT,
    does not prove any functional behaviour and never records formal coverage.
    """

    check_coverage_consistency()
    summary: dict[str, Any] = {}

    # Self-check group must be explicitly capture=False.
    selftest_group = SELFTEST_COVERAGE.instantiate(
        "memtrigger.coverage_selftest", capture=False
    )
    if getattr(selftest_group, "_capture", True):
        raise AssertionError("selftest cover group must use capture=False")
    probe_sample = selftest_group.sample(
        {"probe": 0, "raw_hit": 1, "can_fire": 1}
    )
    if probe_sample is None or probe_sample.point_bins.get("raw_hit") != (
        "hit",
    ):
        raise AssertionError(
            f"unexpected selftest probe sample: {probe_sample!r}"
        )
    summary["selftest_group"] = {
        "capture": getattr(selftest_group, "_capture", None),
        "probe_bins": dict(probe_sample.point_bins),
    }

    coverage = create_coverage(capture=False)

    scalar_ports = _selftest_ports()
    scalar_snapshot = snapshot_from_ports(scalar_ports)
    scalar_samples = coverage.sample_snapshot(scalar_snapshot, compared=True)
    if scalar_samples is None:
        raise AssertionError("compared sample must not be skipped")
    slot0_scalar = scalar_samples["scalar"][0]
    if slot0_scalar is None or slot0_scalar.point_bins.get("raw_hit") != (
        "hit",
    ):
        raise AssertionError(
            f"scalar self-check slot0 did not hit: {slot0_scalar!r}"
        )
    action_sample = scalar_samples["action"][0]
    if action_sample is None or action_sample.point_bins.get(
        "observed_action"
    ) != ("debug_mode_4h1",):
        raise AssertionError(
            f"action self-check did not observe 4'h1: {action_sample!r}"
        )
    summary["scalar"] = {
        "samples": coverage.groups["scalar"].samples,
        "slot0_raw_hit": slot0_scalar.point_bins.get("raw_hit"),
        "observed_action": action_sample.point_bins.get("observed_action"),
    }

    vector_snapshot = snapshot_from_ports(_selftest_vector_ports())
    vector_samples = coverage.sample_snapshot(vector_snapshot, compared=True)
    slot0_vector = vector_samples["vector"][0]
    if slot0_vector is None or slot0_vector.point_bins.get("raw_hit") != (
        "hit",
    ):
        raise AssertionError(
            f"vector self-check slot0 did not hit: {slot0_vector!r}"
        )
    summary["vector"] = {
        "samples": coverage.groups["vector"].samples,
        "slot0_raw_hit": slot0_vector.point_bins.get("raw_hit"),
        "slot0_sel_bit": slot0_vector.point_bins.get("sel_bit"),
    }

    chain_snapshot = snapshot_from_ports(_selftest_chain_ports())
    chain_samples = coverage.sample_snapshot(chain_snapshot, compared=True)
    slot0_chain = chain_samples["chain"][0]
    if slot0_chain is None or slot0_chain.point_bins.get(
        "chain_outcome"
    ) != ("blocked_self_chain",):
        raise AssertionError(
            f"chain self-check slot0 did not block self chain: {slot0_chain!r}"
        )
    summary["chain"] = {
        "samples": coverage.groups["chain"].samples,
        "slot0_outcome": slot0_chain.point_bins.get("chain_outcome"),
    }

    skipped = coverage.sample_snapshot(scalar_snapshot, compared=False)
    if skipped is not None:
        raise AssertionError("compared=False must skip sampling")
    summary["compared_false_skipped"] = True
    summary["report_groups"] = [
        item["instance"] for item in coverage.report()["groups"]
    ]
    return summary


__all__ = [
    "ACTION_COVERAGE",
    "CHAIN_COVERAGE",
    "CHECKPOINT_COVERAGE_MAP",
    "CHECKPOINT_IDS",
    "COMPARISON_LOCATION",
    "COVERAGE_GROUP_DEFS",
    "DUT_NAME",
    "FORMAL_GROUP_INSTANCES",
    "INPUT_PORT_NAMES",
    "LEGAL_STIMULUS_ENTRY",
    "MemTriggerCoverage",
    "MemTriggerSnapshot",
    "OUTPUT_PORT",
    "REQUIREMENT_IDS",
    "SAMPLING_PHASE",
    "SCALAR_COVERAGE",
    "SCENARIO_IDS",
    "SELFTEST_COVERAGE",
    "SlotConfig",
    "VALIDITY_CONDITION",
    "VECTOR_COVERAGE",
    "check_coverage_consistency",
    "create_coverage",
    "run_coverage_self_check",
    "snapshot_from_dut",
    "snapshot_from_ports",
]
