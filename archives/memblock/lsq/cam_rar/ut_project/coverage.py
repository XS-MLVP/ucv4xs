"""Functional coverage model for LqPAddrModule (cam_rar variant).

This module is the single source of truth for the DUT functional coverage
groups and sampling API. It implements the candidate contract recorded in
docs/spec/design/LqPAddrModule.md and docs/spec/verification/LqPAddrModule.md
(basis inferred/open because the project runs in derive mode).

Design rules
------------
* One formal CoverGroupDef per design behaviour group (G-WRITE, G-TIMING,
  G-HOLD, G-MATCH, G-PORTS, G-REUSE, G-INIT, G-DOMAIN). Every description
  embeds the requirement ID, checkpoint IDs and scenario IDs it is traceable to.
* Bins distinguish equivalence classes, address boundaries and result domains,
  not merely raw port activity. The only cross is query_port x result_class,
  because the contract requires every exported query port to cover every match
  result class.
* Formal groups are sampled from the real observation/comparison path via
  group.sample(...). observe_match reads the actual 96-bit mask pins from the
  native DUT and compares against an independent slot-key model before
  sampling, so a bin hit requires real stimulus, real sampling and a real check.
* The auxiliary self-check group is instantiated with capture=False: it is only
  used for local selftest assertions (wrong-algorithm negative controls) and is
  isolated from the formal functional coverage report.
* Out-of-domain scenarios (S-PORTS-CROPPED, S-DOMAIN-OUT-OF-RANGE,
  S-DOMAIN-CONFLICT) are intentionally not modelled as positive coverage bins.

Seed/phase note: write visibility is the first rising clock edge after a legal
write (numWDelay=1, DelayN leaves are pass-through); masks are combinational
after the edge. CAM-INIT has no reset port and unwritten slots stay undefined,
so INIT coverage only records preamble/scope bookkeeping.
"""

from __future__ import annotations

from typing import Iterable, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

# ---------------------------------------------------------------------------
# DUT constants (from the generated RTL port list)
# ---------------------------------------------------------------------------

NUM_ENTRIES = 96
NUM_WRITE_PORTS = 3
NUM_VIOLATION_PORTS = 3
BANK_ENTRIES = 12
NUM_BANKS = NUM_ENTRIES // BANK_ENTRIES

QUERY_PORTS = ("viol0", "viol1", "viol2", "release2")
_QUERY_PORT_ALIASES = {
    "viol0": 0, "viol_0": 0, "violation0": 0, "0": 0, 0: 0,
    "viol1": 1, "viol_1": 1, "violation1": 1, "1": 1, 1: 1,
    "viol2": 2, "viol_2": 2, "violation2": 2, "2": 2, 2: 2,
    "release2": 3, "release_2": 3, "release": 3, "3": 3, 3: 3,
}

# Result-domain enumerations (sample helper values)
WRITE_EFFECT_TARGET_NEW_HIT = 0
WRITE_EFFECT_OLD_KEY_EXPIRED = 1
WRITE_EFFECT_NEIGHBOR_HOLD = 2
WRITE_EFFECT_DISABLED_NO_EFFECT = 3

TIMING_PHASE_PRE_EDGE = 0
TIMING_PHASE_POST_EDGE = 1
TIMING_PHASE_NEXT_HOLD = 2
TIMING_OBS_PRE_OLD_HIT = 0
TIMING_OBS_PRE_NEW_MISS = 1
TIMING_OBS_POST_OLD_MISS = 2
TIMING_OBS_POST_NEW_HIT = 3
TIMING_OBS_NEXT_HOLD_NEW_HIT = 4

HOLD_MODE_IDLE_DISABLED = 0
HOLD_MODE_POISON_DISABLED = 1
HOLD_MODE_POISON_WITH_ENABLED = 2
HOLD_QUERY_HIT = 0
HOLD_QUERY_MISS = 1
HOLD_QUERY_MULTI_HIT = 2
HOLD_EFFECT_HELD_UNCHANGED = 0
HOLD_EFFECT_ENABLED_UPDATED = 1
HOLD_EFFECT_DISABLED_IGNORED = 2

MATCH_NO_HIT = 0
MATCH_SINGLE_HIT = 1
MATCH_MULTI_SLOT_HIT = 2
MATCH_SINGLE_BIT_DIFF_MISS = 3
MATCH_CROSS_BANK_HIT = 4
MATCH_BOUNDARY_KEY_HIT = 5

KEY_BOUNDARY_ZERO = 0
KEY_BOUNDARY_FFFF = 1
KEY_BOUNDARY_BIT0_DIFF = 2
KEY_BOUNDARY_BIT15_DIFF = 3
KEY_BOUNDARY_OTHER = 4

PORTS_SET_ALL_FOUR_DISTINCT = 0
PORTS_SET_SHARED_OR_PARTIAL = 1
PORTS_CHECKED_ALL_FOUR = 0
PORTS_PROP_EACH_OWN_KEY = 0
PORTS_PROP_NO_CROSS_KEY = 1
PORTS_PROP_DISTINCT_MASKS = 2
PORTS_PROP_SAME_WINDOW = 3

REUSE_PATTERN_SAME_SLOT_CONSECUTIVE = 0
REUSE_PATTERN_CROSS_BANK_INTERLEAVED = 1
REUSE_PATTERN_SAME_BANK_REWRITE = 2
REUSE_PORT_SAME = 0
REUSE_PORT_DIFFERENT = 1
REUSE_RESULT_OLD_EXPIRED = 0
REUSE_RESULT_NEW_ACTIVE = 1
REUSE_RESULT_NO_STALE_RESIDUE = 2

INIT_STAGE_EMPTY_IDLE = 0
INIT_STAGE_FULL_POOL_WRITE = 1
INIT_STAGE_COMPARE_WRITTEN_ONLY = 2
INIT_SCOPE_NO_SLOTS = 0
INIT_SCOPE_PARTIAL = 1
INIT_SCOPE_FULL_POOL = 2

DOMAIN_LEGAL_SLOT_0 = 0
DOMAIN_LEGAL_SLOT_95 = 1
DOMAIN_LEGAL_BANK_LOW = 2
DOMAIN_LEGAL_BANK_HIGH = 3
DOMAIN_LEGAL_INTERIOR = 4
DOMAIN_CONCURRENT_ONE = 0
DOMAIN_CONCURRENT_TWO = 1
DOMAIN_CONCURRENT_THREE = 2

SELFCHECK_EXACT_MODEL = 0
SELFCHECK_LOW8_TRUNCATION = 1
SELFCHECK_MASK_OFFSET = 2
SELFCHECK_SHARED_KEY = 3
SELFCHECK_WEN_IGNORED = 4
SELFCHECK_TWO_CYCLE = 5
SELFCHECK_STALE_KEY = 6
SELFCHECK_ZERO_INIT = 7
SELFCHECK_EXACT_ACCEPTED = 0
SELFCHECK_WRONG_REJECTED = 1


# ---------------------------------------------------------------------------
# Classification helpers (pure functions over legal observations)
# ---------------------------------------------------------------------------

def enabled_port_mask(enabled_ports: Iterable[int]) -> int:
    """Return the 3-bit write-port enable mask for enabled port indices."""
    mask = 0
    for port in enabled_ports:
        port = int(port)
        if port not in (0, 1, 2):
            raise ValueError(f"write port index out of range: {port}")
        mask |= 1 << port
    return mask


def classify_write_addr(address: int) -> int:
    """Classify a legal write slot address into boundary equivalence classes."""
    address = int(address)
    if not 0 <= address < NUM_ENTRIES:
        raise ValueError(f"legal write address must be 0..{NUM_ENTRIES - 1}, got {address}")
    if address == 0:
        return DOMAIN_LEGAL_SLOT_0
    if address == NUM_ENTRIES - 1:
        return DOMAIN_LEGAL_SLOT_95
    if address % BANK_ENTRIES == 0:
        return DOMAIN_LEGAL_BANK_LOW
    if address % BANK_ENTRIES == BANK_ENTRIES - 1:
        return DOMAIN_LEGAL_BANK_HIGH
    return DOMAIN_LEGAL_INTERIOR


def classify_key_boundary(query_key: int, slot_keys: Mapping[int, int]) -> int:
    """Classify the query key relative to stored legal keys.

    Priority: exact 0x0000, exact 0xFFFF, single-bit diff at bit0 or bit15,
    otherwise OTHER. Uses the independent model slot map, not DUT state.
    """
    query_key = int(query_key) & 0xFFFF
    if query_key == 0x0000:
        return KEY_BOUNDARY_ZERO
    if query_key == 0xFFFF:
        return KEY_BOUNDARY_FFFF
    for key in slot_keys.values():
        if ((int(key) & 0xFFFF) ^ query_key) == 0x0001:
            return KEY_BOUNDARY_BIT0_DIFF
        if ((int(key) & 0xFFFF) ^ query_key) == 0x8000:
            return KEY_BOUNDARY_BIT15_DIFF
    return KEY_BOUNDARY_OTHER


def classify_match_result(query_key: int, slot_keys: Mapping[int, int]) -> int:
    """Classify the expected match result domain for a query in legal state.

    slot_keys maps written slot index -> 16-bit key; unwritten slots must be
    absent (CAM-INIT). Classes are disjoint: boundary key hits, cross-bank
    hits, multi-slot hits, single hits, one-bit-difference miss, no hit.
    """
    query_key = int(query_key) & 0xFFFF
    hits = [slot for slot, key in slot_keys.items() if int(key) & 0xFFFF == query_key]
    if hits and query_key in (0x0000, 0xFFFF):
        return MATCH_BOUNDARY_KEY_HIT
    if hits:
        banks = {slot // BANK_ENTRIES for slot in hits}
        if len(banks) > 1:
            return MATCH_CROSS_BANK_HIT
        if len(hits) > 1:
            return MATCH_MULTI_SLOT_HIT
        return MATCH_SINGLE_HIT
    for key in slot_keys.values():
        xor = (int(key) & 0xFFFF) ^ query_key
        if xor != 0 and (xor & (xor - 1)) == 0:
            return MATCH_SINGLE_BIT_DIFF_MISS
    return MATCH_NO_HIT


def expected_match_mask(slot_keys: Mapping[int, int], query_key: int) -> int:
    """Independent full 16-bit equality mask over written slots only."""
    query_key = int(query_key) & 0xFFFF
    mask = 0
    for slot, key in slot_keys.items():
        if not 0 <= int(slot) < NUM_ENTRIES:
            raise ValueError(f"slot out of range: {slot}")
        if int(key) & 0xFFFF == query_key:
            mask |= 1 << int(slot)
    return mask


def classify_written_scope(written_count: int) -> int:
    """Classify how many slots have been initialised by legal writes."""
    written_count = int(written_count)
    if written_count <= 0:
        return INIT_SCOPE_NO_SLOTS
    if written_count >= NUM_ENTRIES:
        return INIT_SCOPE_FULL_POOL
    return INIT_SCOPE_PARTIAL


def classify_concurrent_ports(enabled_ports: Iterable[int]) -> int:
    count = len({int(p) for p in enabled_ports})
    if count == 1:
        return DOMAIN_CONCURRENT_ONE
    if count == 2:
        return DOMAIN_CONCURRENT_TWO
    if count == 3:
        return DOMAIN_CONCURRENT_THREE
    raise ValueError(f"illegal enabled write port count: {count}")


def normalize_query_port(port) -> int:
    """Map a human port name or index to 0..3."""
    if isinstance(port, int):
        if port in (0, 1, 2, 3):
            return port
        raise ValueError(f"unknown query port index: {port}")
    key = str(port).strip().lower()
    if key not in _QUERY_PORT_ALIASES:
        raise ValueError(f"unknown query port: {port!r}")
    return _QUERY_PORT_ALIASES[key]


# ---------------------------------------------------------------------------
# Formal coverage group definitions by behaviour family
# ---------------------------------------------------------------------------

WRITE_GROUP = CoverGroupDef(
    "lqpaddrmodule.write",
    (
        CoverPointDef(
            "ports_enabled",
            {
                "idle": Bin.values(0),
                "p0_only": Bin.values(1),
                "p1_only": Bin.values(2),
                "p2_only": Bin.values(4),
                "p0p1": Bin.values(3),
                "p0p2": Bin.values(5),
                "p1p2": Bin.values(6),
                "all_three": Bin.values(7),
            },
            description="C-WRITE-SINGLE,C-WRITE-PARALLEL,C-WRITE-SLOT-SWEEP: enabled write-port combinations (io_wen_0..2 sampled at posedge)",
        ),
        CoverPointDef(
            "addr_class",
            {
                "slot_0": Bin.values(DOMAIN_LEGAL_SLOT_0),
                "slot_95": Bin.values(DOMAIN_LEGAL_SLOT_95),
                "bank_low_boundary": Bin.values(DOMAIN_LEGAL_BANK_LOW),
                "bank_high_boundary": Bin.values(DOMAIN_LEGAL_BANK_HIGH),
                "interior": Bin.values(DOMAIN_LEGAL_INTERIOR),
            },
            description="C-WRITE-SINGLE,C-WRITE-SLOT-SWEEP,C-DOMAIN-BOUNDARY: accepted io_waddr_k boundary classes (0, 95, 12-n, 12n-1, interior)",
        ),
        CoverPointDef(
            "slot_written",
            {f"slot_{slot}": Bin.values(slot) for slot in range(NUM_ENTRIES)},
            description="C-WRITE-SLOT-SWEEP: every physical slot 0..95 addressed by an accepted legal write (identity mapping)",
        ),
        CoverPointDef(
            "write_effect",
            {
                "target_new_key_hit": Bin.values(WRITE_EFFECT_TARGET_NEW_HIT),
                "old_key_expired": Bin.values(WRITE_EFFECT_OLD_KEY_EXPIRED),
                "neighbor_hold": Bin.values(WRITE_EFFECT_NEIGHBOR_HOLD),
                "disabled_no_effect": Bin.values(WRITE_EFFECT_DISABLED_NO_EFFECT),
            },
            description="C-WRITE-SINGLE,C-WRITE-PARALLEL,C-HOLD-DISABLED-POISON: compared write outcome domains from independent slot model",
        ),
    ),
    description=(
        "G-WRITE / CAM-WRITE: legal write ports update only the addressed 16-bit slot on posedge. "
        "Checkpoints: C-WRITE-SINGLE, C-WRITE-PARALLEL, C-WRITE-SLOT-SWEEP. "
        "Scenarios: S-WRITE-SINGLE, S-WRITE-PARALLEL, S-WRITE-SLOT-SWEEP, S-DOMAIN-LEGAL-BOUNDS. "
        "Observe io_wen_k/io_waddr_k/io_wdata_k at clock edge and post-edge 96-bit masks."
    ),
)

TIMING_GROUP = CoverGroupDef(
    "lqpaddrmodule.timing",
    (
        CoverPointDef(
            "phase",
            {
                "pre_edge": Bin.values(TIMING_PHASE_PRE_EDGE),
                "post_edge": Bin.values(TIMING_PHASE_POST_EDGE),
                "next_cycle_hold": Bin.values(TIMING_PHASE_NEXT_HOLD),
            },
            description="C-TIMING-EDGE: sampling window relative to accepting rising edge N (W-, W+, next hold)",
        ),
        CoverPointDef(
            "observation",
            {
                "pre_old_key_hit": Bin.values(TIMING_OBS_PRE_OLD_HIT),
                "pre_new_key_miss": Bin.values(TIMING_OBS_PRE_NEW_MISS),
                "post_old_key_miss": Bin.values(TIMING_OBS_POST_OLD_MISS),
                "post_new_key_hit": Bin.values(TIMING_OBS_POST_NEW_HIT),
                "next_hold_new_key_hit": Bin.values(TIMING_OBS_NEXT_HOLD_NEW_HIT),
            },
            description="C-TIMING-EDGE: compared mask observations proving single-edge visibility and no early/late write",
        ),
    ),
    description=(
        "G-TIMING / CAM-TIMING: new key visible in combinational masks after accepting edge N only; "
        "old key before N and no extra pipeline cycle. Checkpoints: C-TIMING-EDGE. "
        "Scenarios: S-TIMING-EDGE. Observe pre-edge/post-edge/next-cycle mask snapshots."
    ),
)

HOLD_GROUP = CoverGroupDef(
    "lqpaddrmodule.hold",
    (
        CoverPointDef(
            "hold_mode",
            {
                "idle_all_disabled": Bin.values(HOLD_MODE_IDLE_DISABLED),
                "disabled_port_poison": Bin.values(HOLD_MODE_POISON_DISABLED),
                "disabled_port_with_active_other": Bin.values(HOLD_MODE_POISON_WITH_ENABLED),
            },
            description="C-HOLD-IDLE,C-HOLD-DISABLED-POISON: idle empty cycles vs disabled-port poisoning with/without another enabled legal port",
        ),
        CoverPointDef(
            "query_class",
            {
                "hit": Bin.values(HOLD_QUERY_HIT),
                "miss": Bin.values(HOLD_QUERY_MISS),
                "multi_hit": Bin.values(HOLD_QUERY_MULTI_HIT),
            },
            description="C-HOLD-IDLE: query keys exercised during idle hold (hit/miss/multi-slot)",
        ),
        CoverPointDef(
            "observed_effect",
            {
                "held_unchanged": Bin.values(HOLD_EFFECT_HELD_UNCHANGED),
                "enabled_updated": Bin.values(HOLD_EFFECT_ENABLED_UPDATED),
                "disabled_ignored": Bin.values(HOLD_EFFECT_DISABLED_IGNORED),
            },
            description="C-HOLD-IDLE,C-HOLD-DISABLED-POISON: compared storage effect domains (hold, enabled update, disabled no-effect)",
        ),
    ),
    description=(
        "G-HOLD / CAM-HOLD: slots keep their key when not addressed or when write enable is low; "
        "disabled-port payload changes must not pollute state. Checkpoints: C-HOLD-IDLE, "
        "C-HOLD-DISABLED-POISON. Scenarios: S-HOLD-IDLE, S-HOLD-DISABLED-POISON. "
        "Observe before/after 96-bit masks and independent model equality."
    ),
)

MATCH_GROUP = CoverGroupDef(
    "lqpaddrmodule.match",
    (
        CoverPointDef(
            "query_port",
            {
                "viol0": Bin.values(0),
                "viol1": Bin.values(1),
                "viol2": Bin.values(2),
                "release2": Bin.values(3),
            },
            description="C-MATCH-VIOL,C-MATCH-RELEASE,C-PORTS-INDEP: exported query ports releaseViolationM 0/1/2 and releaseM port 2",
        ),
        CoverPointDef(
            "result_class",
            {
                "no_hit": Bin.values(MATCH_NO_HIT),
                "single_hit": Bin.values(MATCH_SINGLE_HIT),
                "multi_slot_hit": Bin.values(MATCH_MULTI_SLOT_HIT),
                "single_bit_diff_miss": Bin.values(MATCH_SINGLE_BIT_DIFF_MISS),
                "cross_bank_hit": Bin.values(MATCH_CROSS_BANK_HIT),
                "boundary_key_hit": Bin.values(MATCH_BOUNDARY_KEY_HIT),
            },
            description="C-MATCH-VIOL,C-MATCH-RELEASE,C-MATCH-KEY-BOUNDARY: match result domains for full 16-bit equality",
        ),
        CoverPointDef(
            "key_boundary",
            {
                "key_zero": Bin.values(KEY_BOUNDARY_ZERO),
                "key_ffff": Bin.values(KEY_BOUNDARY_FFFF),
                "bit0_diff": Bin.values(KEY_BOUNDARY_BIT0_DIFF),
                "bit15_diff": Bin.values(KEY_BOUNDARY_BIT15_DIFF),
                "other": Bin.values(KEY_BOUNDARY_OTHER),
            },
            description="C-MATCH-KEY-BOUNDARY: 16-bit query key boundary classes relative to stored legal keys",
        ),
    ),
    crosses=(
        CrossDef(
            "query_port_x_result_class",
            ("query_port", "result_class"),
            description="C-MATCH-VIOL,C-MATCH-RELEASE,C-MATCH-KEY-BOUNDARY,C-PORTS-INDEP: every exported query port covers every match result domain",
        ),
    ),
    description=(
        "G-MATCH / CAM-MATCH: each exported query port compares its 16-bit key against all 96 slots "
        "and produces a 96-bit mask. Checkpoints: C-MATCH-VIOL, C-MATCH-RELEASE, C-MATCH-KEY-BOUNDARY. "
        "Scenarios: S-MATCH-VIOL, S-MATCH-RELEASE, S-MATCH-KEY-BOUNDARY. Observe io_*mask*_0..95 against independent model."
    ),
)

PORTS_GROUP = CoverGroupDef(
    "lqpaddrmodule.ports",
    (
        CoverPointDef(
            "query_set",
            {
                "all_four_distinct": Bin.values(PORTS_SET_ALL_FOUR_DISTINCT),
                "shared_or_partial": Bin.values(PORTS_SET_SHARED_OR_PARTIAL),
            },
            description="C-PORTS-INDEP: same-window query key set shape (4 distinct keys vs shared/partial)",
        ),
        CoverPointDef(
            "ports_checked",
            {
                "all_four_same_window": Bin.values(PORTS_CHECKED_ALL_FOUR),
            },
            description=(
                "C-PORTS-INDEP: all four exported query ports compared in one stable combinational window "
                "(the contract requires the complete four-port set; a subset observation is not a required outcome)"
            ),
        ),
        CoverPointDef(
            "isolation_property",
            {
                "each_own_key": Bin.values(PORTS_PROP_EACH_OWN_KEY),
                "no_cross_key": Bin.values(PORTS_PROP_NO_CROSS_KEY),
                "distinct_masks": Bin.values(PORTS_PROP_DISTINCT_MASKS),
                "same_window": Bin.values(PORTS_PROP_SAME_WINDOW),
            },
            description="C-PORTS-INDEP: verified properties proving each query port depends only on its own key",
        ),
    ),
    description=(
        "G-PORTS / CAM-PORTS: the 4 exported query ports are independent and never cross-use keys. "
        "Checkpoints: C-PORTS-INDEP. Scenarios: S-PORTS-INDEP (S-PORTS-CROPPED is out-of-domain: "
        "no exported port). Observe all 4 mask groups in the same stable window against per-port model."
    ),
)

REUSE_GROUP = CoverGroupDef(
    "lqpaddrmodule.reuse",
    (
        CoverPointDef(
            "reuse_pattern",
            {
                "same_slot_consecutive": Bin.values(REUSE_PATTERN_SAME_SLOT_CONSECUTIVE),
                "cross_bank_interleaved": Bin.values(REUSE_PATTERN_CROSS_BANK_INTERLEAVED),
                "same_bank_rewrite": Bin.values(REUSE_PATTERN_SAME_BANK_REWRITE),
            },
            description="C-REUSE-SAME-SLOT,C-REUSE-CROSS-BANK: overwrite history pattern",
        ),
        CoverPointDef(
            "overwrite_port",
            {
                "same_port": Bin.values(REUSE_PORT_SAME),
                "different_port": Bin.values(REUSE_PORT_DIFFERENT),
            },
            description="C-REUSE-SAME-SLOT: whether the overwriting write uses the same or a different port",
        ),
        CoverPointDef(
            "overwrite_result",
            {
                "old_key_expired": Bin.values(REUSE_RESULT_OLD_EXPIRED),
                "new_key_active": Bin.values(REUSE_RESULT_NEW_ACTIVE),
                "no_stale_residue": Bin.values(REUSE_RESULT_NO_STALE_RESIDUE),
            },
            description="C-REUSE-SAME-SLOT,C-REUSE-CROSS-BANK: compared overwrite outcome domains",
        ),
        CoverPointDef(
            "reused_bank",
            {
                "bank0": Bin.values(0),
                "bank3": Bin.values(3),
                "bank7": Bin.values(7),
                "other": Bin.default(),
            },
            description="C-REUSE-CROSS-BANK: bank identity of overwritten slots (0/3/7 plus other banks)",
        ),
    ),
    description=(
        "G-REUSE / CAM-REUSE: overwriting an occupied slot invalidates the old key and activates the new key "
        "on the accepting edge with no stale or late write. Checkpoints: C-REUSE-SAME-SLOT, "
        "C-REUSE-CROSS-BANK. Scenarios: S-REUSE-SAME-SLOT, S-REUSE-CROSS-BANK. "
        "Observe old/new key masks per edge and final full-state comparison."
    ),
)

INIT_GROUP = CoverGroupDef(
    "lqpaddrmodule.init",
    (
        CoverPointDef(
            "preamble_stage",
            {
                "empty_idle_cycles": Bin.values(INIT_STAGE_EMPTY_IDLE),
                "full_pool_write": Bin.values(INIT_STAGE_FULL_POOL_WRITE),
                "compare_written_only": Bin.values(INIT_STAGE_COMPARE_WRITTEN_ONLY),
            },
            description="C-INIT-PREAMBLE: deterministic pre-state establishment stages (empty cycles, legal writes, written-only compare)",
        ),
        CoverPointDef(
            "written_scope",
            {
                "no_slots_written": Bin.values(INIT_SCOPE_NO_SLOTS),
                "partial_written": Bin.values(INIT_SCOPE_PARTIAL),
                "all_96_written": Bin.values(INIT_SCOPE_FULL_POOL),
            },
            description="C-INIT-PREAMBLE,C-WRITE-SLOT-SWEEP: count of slots initialised by legal writes before comparison (unwritten masked)",
        ),
    ),
    description=(
        "G-INIT / CAM-INIT: no reset port and undefined register initial values; verification must establish "
        "a deterministic preamble by legal writes and mask unwritten slots. Checkpoints: C-INIT-PREAMBLE. "
        "Scenarios: S-INIT-PREAMBLE (CAM-INIT uninitialised semantics remains open). Observe only written slots."
    ),
)

DOMAIN_GROUP = CoverGroupDef(
    "lqpaddrmodule.domain",
    (
        CoverPointDef(
            "addr_domain",
            {
                "legal_slot_0": Bin.values(DOMAIN_LEGAL_SLOT_0),
                "legal_slot_95": Bin.values(DOMAIN_LEGAL_SLOT_95),
                "legal_bank_low": Bin.values(DOMAIN_LEGAL_BANK_LOW),
                "legal_bank_high": Bin.values(DOMAIN_LEGAL_BANK_HIGH),
                "legal_interior": Bin.values(DOMAIN_LEGAL_INTERIOR),
            },
            description="C-DOMAIN-BOUNDARY,C-DOMAIN-LEGAL-BOUNDS: legal write address domain boundaries 0..95 and bank edges",
        ),
        CoverPointDef(
            "concurrent_distinct",
            {
                "one_port": Bin.values(DOMAIN_CONCURRENT_ONE),
                "two_ports_distinct": Bin.values(DOMAIN_CONCURRENT_TWO),
                "three_ports_distinct": Bin.values(DOMAIN_CONCURRENT_THREE),
            },
            description="C-DOMAIN-BOUNDARY: simultaneous enabled write ports with distinct legal addresses",
        ),
    ),
    description=(
        "G-DOMAIN / CAM-DOMAIN: legal input domain is waddr 0..95 and distinct addresses for simultaneous "
        "enabled write ports. Checkpoints: C-DOMAIN-BOUNDARY. Scenarios: S-DOMAIN-LEGAL-BOUNDS. "
        "Out-of-domain scenarios S-DOMAIN-OUT-OF-RANGE and S-DOMAIN-CONFLICT are not positive coverage bins."
    ),
)

# Auxiliary self-check group (capture=False at instantiation; never formal coverage)
AUX_SELFCHECK_GROUP = CoverGroupDef(
    "lqpaddrmodule.aux.selftest",
    (
        CoverPointDef(
            "control_kind",
            {
                "exact_model_match": Bin.values(SELFCHECK_EXACT_MODEL),
                "low8_truncation_control": Bin.values(SELFCHECK_LOW8_TRUNCATION),
                "mask_offset_control": Bin.values(SELFCHECK_MASK_OFFSET),
                "shared_key_control": Bin.values(SELFCHECK_SHARED_KEY),
                "wen_ignored_control": Bin.values(SELFCHECK_WEN_IGNORED),
                "two_cycle_control": Bin.values(SELFCHECK_TWO_CYCLE),
                "stale_key_control": Bin.values(SELFCHECK_STALE_KEY),
                "zero_init_control": Bin.values(SELFCHECK_ZERO_INIT),
            },
            description="auxiliary self-check: independent oracle vs representative wrong algorithms (not formal coverage)",
        ),
        CoverPointDef(
            "control_verdict",
            {
                "exact_accepted": Bin.values(SELFCHECK_EXACT_ACCEPTED),
                "wrong_rejected": Bin.values(SELFCHECK_WRONG_REJECTED),
            },
            description="auxiliary self-check: comparator verdict for exact model (accept) and wrong algorithms (reject)",
        ),
    ),
    description=(
        "Auxiliary self-check only (capture=False): exercised by selftests to prove the independent model "
        "and checker reject the representative wrong algorithms listed in the verification spec "
        "(C-WRITE-*, C-MATCH-*, C-HOLD-*, C-TIMING-EDGE, C-PORTS-INDEP, C-REUSE-*). Not part of formal functional coverage."
    ),
)

FORMAL_GROUP_DEFS = {
    WRITE_GROUP.name: WRITE_GROUP,
    TIMING_GROUP.name: TIMING_GROUP,
    HOLD_GROUP.name: HOLD_GROUP,
    MATCH_GROUP.name: MATCH_GROUP,
    PORTS_GROUP.name: PORTS_GROUP,
    REUSE_GROUP.name: REUSE_GROUP,
    INIT_GROUP.name: INIT_GROUP,
    DOMAIN_GROUP.name: DOMAIN_GROUP,
}

FORMAL_TRACEABILITY = {
    "lqpaddrmodule.write": {
        "behavior_group": "G-WRITE",
        "requirements": ("CAM-WRITE",),
        "checkpoints": ("C-WRITE-SINGLE", "C-WRITE-PARALLEL", "C-WRITE-SLOT-SWEEP"),
        "scenarios": (
            "S-WRITE-SINGLE", "S-WRITE-PARALLEL", "S-WRITE-SLOT-SWEEP", "S-DOMAIN-LEGAL-BOUNDS",
        ),
        "observation": "io_wen_k/io_waddr_k/io_wdata_k at posedge; post-edge 96-bit masks from exported query ports",
    },
    "lqpaddrmodule.timing": {
        "behavior_group": "G-TIMING",
        "requirements": ("CAM-TIMING",),
        "checkpoints": ("C-TIMING-EDGE",),
        "scenarios": ("S-TIMING-EDGE",),
        "observation": "pre-edge, post-edge and next-cycle mask snapshots for old/new keys",
    },
    "lqpaddrmodule.hold": {
        "behavior_group": "G-HOLD",
        "requirements": ("CAM-HOLD",),
        "checkpoints": ("C-HOLD-IDLE", "C-HOLD-DISABLED-POISON"),
        "scenarios": ("S-HOLD-IDLE", "S-HOLD-DISABLED-POISON"),
        "observation": "mask snapshots across idle cycles and disabled-port poison payload changes",
    },
    "lqpaddrmodule.match": {
        "behavior_group": "G-MATCH",
        "requirements": ("CAM-MATCH",),
        "checkpoints": ("C-MATCH-VIOL", "C-MATCH-RELEASE", "C-MATCH-KEY-BOUNDARY"),
        "scenarios": ("S-MATCH-VIOL", "S-MATCH-RELEASE", "S-MATCH-KEY-BOUNDARY"),
        "observation": "io_releaseViolationMmask_{0,1,2}_0..95 and io_releaseMmask_2_0..95 full 96-bit snapshots",
    },
    "lqpaddrmodule.ports": {
        "behavior_group": "G-PORTS",
        "requirements": ("CAM-PORTS",),
        "checkpoints": ("C-PORTS-INDEP",),
        "scenarios": ("S-PORTS-INDEP",),
        "observation": "four exported mask groups sampled in the same stable combinational window",
    },
    "lqpaddrmodule.reuse": {
        "behavior_group": "G-REUSE",
        "requirements": ("CAM-REUSE",),
        "checkpoints": ("C-REUSE-SAME-SLOT", "C-REUSE-CROSS-BANK"),
        "scenarios": ("S-REUSE-SAME-SLOT", "S-REUSE-CROSS-BANK"),
        "observation": "per-edge old/new key masks and final full-state mask comparison",
    },
    "lqpaddrmodule.init": {
        "behavior_group": "G-INIT",
        "requirements": ("CAM-INIT",),
        "checkpoints": ("C-INIT-PREAMBLE",),
        "scenarios": ("S-INIT-PREAMBLE",),
        "observation": "preamble bookkeeping and masks restricted to legally written slots",
    },
    "lqpaddrmodule.domain": {
        "behavior_group": "G-DOMAIN",
        "requirements": ("CAM-DOMAIN",),
        "checkpoints": ("C-DOMAIN-BOUNDARY",),
        "scenarios": ("S-DOMAIN-LEGAL-BOUNDS",),
        "observation": "accepted legal boundary addresses and distinct concurrent write ports",
    },
}

REQUIREMENTS = (
    "CAM-WRITE", "CAM-TIMING", "CAM-HOLD", "CAM-MATCH",
    "CAM-PORTS", "CAM-REUSE", "CAM-INIT", "CAM-DOMAIN",
)
ACTIVE_SCENARIOS = (
    "S-WRITE-SINGLE", "S-WRITE-PARALLEL", "S-WRITE-SLOT-SWEEP", "S-TIMING-EDGE",
    "S-HOLD-IDLE", "S-HOLD-DISABLED-POISON", "S-MATCH-VIOL", "S-MATCH-RELEASE",
    "S-MATCH-KEY-BOUNDARY", "S-PORTS-INDEP", "S-REUSE-SAME-SLOT",
    "S-REUSE-CROSS-BANK", "S-INIT-PREAMBLE", "S-DOMAIN-LEGAL-BOUNDS",
)
CHECKPOINTS = (
    "C-WRITE-SINGLE", "C-WRITE-PARALLEL", "C-WRITE-SLOT-SWEEP", "C-TIMING-EDGE",
    "C-HOLD-IDLE", "C-HOLD-DISABLED-POISON", "C-MATCH-VIOL", "C-MATCH-RELEASE",
    "C-MATCH-KEY-BOUNDARY", "C-PORTS-INDEP", "C-REUSE-SAME-SLOT",
    "C-REUSE-CROSS-BANK", "C-INIT-PREAMBLE", "C-DOMAIN-BOUNDARY",
)
OUT_OF_DOMAIN_SCENARIOS = {
    "S-PORTS-CROPPED": "no exported releaseM port0/1 or violationMmask/violationCheckLine port; nothing to drive/observe",
    "S-DOMAIN-OUT-OF-RANGE": "waddr 96..127 is outside legal domain 0..95 (parent freeList guarantees legal index)",
    "S-DOMAIN-CONFLICT": "same-edge duplicate write address is illegal (source assertion); no positive priority spec",
}


# ---------------------------------------------------------------------------
# Sampling API
# ---------------------------------------------------------------------------

def create_formal_groups(*, capture: bool = True) -> dict:
    """Instantiate all 8 formal coverage groups under their canonical names."""
    if capture:
        return {
            name: definition.instantiate(name)
            for name, definition in FORMAL_GROUP_DEFS.items()
        }
    return {
        name: definition.instantiate(name, capture=False)
        for name, definition in FORMAL_GROUP_DEFS.items()
    }


def create_aux_selfcheck_group(*, capture: bool = False):
    """Instantiate the auxiliary self-check group; always isolated from formal capture."""
    if capture:
        raise ValueError("auxiliary self-check group must be instantiated with capture=False")
    return AUX_SELFCHECK_GROUP.instantiate(AUX_SELFCHECK_GROUP.name, capture=False)


def sample_write(group, *, enabled_ports: Iterable[int], address: int | None,
                 effect: int | None, slot: int | None = None) -> None:
    """Sample one legal accepted write observation/check.

    enabled_ports lists the write port indices enabled on the accepting edge;
    address is the target slot of the sampled write (or use slot explicitly).
    When no write was accepted on this edge (idle/poison-only cycle), pass
    address=None and slot=None so addr_class/slot_written receive an unmatched
    sentinel and credit no bin. effect is one of WRITE_EFFECT_* describing a
    compared outcome fact, or None when this call only records the accepted
    port observation (the write_effect point credits no bin).
    """
    if address is None:
        addr_value = -1
        target = -1 if slot is None else int(slot)
    else:
        address = int(address)
        addr_value = classify_write_addr(address)
        target = address if slot is None else int(slot)
    if target != -1 and not 0 <= target < NUM_ENTRIES:
        raise ValueError(f"slot out of legal range: {target}")
    effect_value = -1 if effect is None else int(effect)
    group.sample({
        "ports_enabled": enabled_port_mask(enabled_ports),
        "addr_class": addr_value,
        "slot_written": target,
        "write_effect": effect_value,
    })


def sample_timing(group, *, phase: int, observation: int) -> None:
    """Sample one pre/post-edge timing comparison observation."""
    group.sample({"phase": int(phase), "observation": int(observation)})


def sample_hold(group, *, mode: int, query_class: int, observed_effect: int) -> None:
    """Sample one idle/disabled-port hold comparison observation."""
    group.sample({
        "hold_mode": int(mode),
        "query_class": int(query_class),
        "observed_effect": int(observed_effect),
    })


def sample_match(group, *, port, result_class: int, key_boundary: int) -> None:
    """Sample one compared match query observation for an exported port."""
    group.sample({
        "query_port": normalize_query_port(port),
        "result_class": int(result_class),
        "key_boundary": int(key_boundary),
    })


def sample_ports(group, *, query_set: int, ports_checked: int, isolation_property: int) -> None:
    """Sample one same-window cross-port isolation verification fact."""
    group.sample({
        "query_set": int(query_set),
        "ports_checked": int(ports_checked),
        "isolation_property": int(isolation_property),
    })


def sample_reuse(group, *, pattern: int, port_relation: int, result: int, bank: int) -> None:
    """Sample one overwrite/reuse comparison observation."""
    bank = int(bank)
    if not 0 <= bank < NUM_BANKS:
        raise ValueError(f"bank out of range: {bank}")
    group.sample({
        "reuse_pattern": int(pattern),
        "overwrite_port": int(port_relation),
        "overwrite_result": int(result),
        "reused_bank": bank,
    })


def sample_init(group, *, stage: int, written_count: int) -> None:
    """Sample one preamble/initialisation bookkeeping observation."""
    group.sample({
        "preamble_stage": int(stage),
        "written_scope": classify_written_scope(written_count),
    })


def sample_domain(group, *, address: int, enabled_ports: Iterable[int]) -> None:
    """Sample one legal-domain boundary/multi-port observation."""
    ports = list(enabled_ports)
    group.sample({
        "addr_domain": classify_write_addr(address),
        "concurrent_distinct": classify_concurrent_ports(ports),
    })


def sample_selfcheck(group, *, control_kind: int, verdict: int) -> None:
    """Sample one auxiliary self-check control result (capture=False group)."""
    group.sample({
        "control_kind": int(control_kind),
        "control_verdict": int(verdict),
    })


# ---------------------------------------------------------------------------
# Real pin sampling + independent comparison path for match coverage
# ---------------------------------------------------------------------------

_MASK_PREFIX = {
    0: "io_releaseViolationMmask_0",
    1: "io_releaseViolationMmask_1",
    2: "io_releaseViolationMmask_2",
    3: "io_releaseMmask_2",
}


def read_mask_from_dut(dut, port) -> int:
    """Read the actual 96-bit combinational mask from native DUT output pins."""
    port_index = normalize_query_port(port)
    prefix = _MASK_PREFIX[port_index]
    mask = 0
    for slot in range(NUM_ENTRIES):
        pin = getattr(dut, f"{prefix}_{slot}")
        if int(pin.value) & 1:
            mask |= 1 << slot
    return mask


def observe_match(group, dut, *, port, query_key: int,
                  slot_keys: Mapping[int, int], sample_group=None) -> int:
    """Read real DUT mask pins, compare to independent model, then sample.

    slot_keys only contains legally written slots (CAM-INIT: unwritten slots
    are absent, never assumed to be zero). A mask mismatch raises
    AssertionError before any formal bin is sampled, so a bin hit can never
    mask a comparison failure.
    """
    target = group if sample_group is None else sample_group
    port_index = normalize_query_port(port)
    query_key = int(query_key) & 0xFFFF
    actual = read_mask_from_dut(dut, port_index)
    expected = expected_match_mask(slot_keys, query_key)
    if actual != expected:
        raise AssertionError(
            f"query port {QUERY_PORTS[port_index]} key=0x{query_key:04x} mask mismatch: "
            f"actual=0x{actual:024x} expected=0x{expected:024x}"
        )
    sample_match(
        target,
        port=port_index,
        result_class=classify_match_result(query_key, slot_keys),
        key_boundary=classify_key_boundary(query_key, slot_keys),
    )
    return actual


class LqPAddrCoverage:
    """Convenience facade owning instantiated formal groups and aux self-check.

    Default instance names equal CoverGroupDef names, so the group name in the
    functional-coverage JSON matches the definition name exactly.
    """

    def __init__(self, *, capture: bool = True) -> None:
        self.write = WRITE_GROUP.instantiate(WRITE_GROUP.name, capture=capture)
        self.timing = TIMING_GROUP.instantiate(TIMING_GROUP.name, capture=capture)
        self.hold = HOLD_GROUP.instantiate(HOLD_GROUP.name, capture=capture)
        self.match = MATCH_GROUP.instantiate(MATCH_GROUP.name, capture=capture)
        self.ports = PORTS_GROUP.instantiate(PORTS_GROUP.name, capture=capture)
        self.reuse = REUSE_GROUP.instantiate(REUSE_GROUP.name, capture=capture)
        self.init = INIT_GROUP.instantiate(INIT_GROUP.name, capture=capture)
        self.domain = DOMAIN_GROUP.instantiate(DOMAIN_GROUP.name, capture=capture)
        self.aux_selfcheck = AUX_SELFCHECK_GROUP.instantiate(
            AUX_SELFCHECK_GROUP.name, capture=False
        )

    @property
    def formal_groups(self) -> tuple:
        return (
            self.write, self.timing, self.hold, self.match,
            self.ports, self.reuse, self.init, self.domain,
        )

    def sample_write(self, **kwargs) -> None:
        sample_write(self.write, **kwargs)

    def sample_timing(self, **kwargs) -> None:
        sample_timing(self.timing, **kwargs)

    def sample_hold(self, **kwargs) -> None:
        sample_hold(self.hold, **kwargs)

    def sample_match(self, **kwargs) -> None:
        sample_match(self.match, **kwargs)

    def observe_match(self, **kwargs) -> int:
        return observe_match(self.match, **kwargs)

    def sample_ports(self, **kwargs) -> None:
        sample_ports(self.ports, **kwargs)

    def sample_reuse(self, **kwargs) -> None:
        sample_reuse(self.reuse, **kwargs)

    def sample_init(self, **kwargs) -> None:
        sample_init(self.init, **kwargs)

    def sample_domain(self, **kwargs) -> None:
        sample_domain(self.domain, **kwargs)

    def sample_selfcheck(self, **kwargs) -> None:
        sample_selfcheck(self.aux_selfcheck, **kwargs)


# ---------------------------------------------------------------------------
# Executable traceability consistency self-check (accounting only)
# ---------------------------------------------------------------------------

def assert_traceability() -> None:
    """Check group/requirement/checkpoint/scenario references are complete.

    This proves only accounting consistency between this coverage module and
    the declared specification IDs; it does not prove oracle or hardware
    correctness and must not be reported as test PASS.
    """
    assert set(FORMAL_TRACEABILITY) == set(FORMAL_GROUP_DEFS), "group registry mismatch"
    seen_requirements = set()
    seen_checkpoints = set()
    seen_scenarios = set()
    for name, defn in FORMAL_GROUP_DEFS.items():
        trace = FORMAL_TRACEABILITY[name]
        assert defn.name == name, f"group name mismatch: {defn.name} != {name}"
        assert trace["behavior_group"] in defn.description, (
            f"{name}: description missing behavior group {trace['behavior_group']}"
        )
        for req in trace["requirements"]:
            assert req in defn.description, f"{name}: description missing requirement {req}"
            seen_requirements.add(req)
        for checkpoint in trace["checkpoints"]:
            assert checkpoint in defn.description, (
                f"{name}: description missing checkpoint {checkpoint}"
            )
            seen_checkpoints.add(checkpoint)
        for scenario in trace["scenarios"]:
            assert scenario in defn.description, (
                f"{name}: description missing scenario {scenario}"
            )
            seen_scenarios.add(scenario)
        point_names = {point.name for point in defn.points}
        for cross in defn.crosses:
            for point_name in cross.points:
                assert point_name in point_names, (
                    f"{name}: cross {cross.name} references unknown point {point_name}"
                )
    assert seen_requirements == set(REQUIREMENTS), (
        f"requirement coverage mismatch: {sorted(set(REQUIREMENTS) - seen_requirements)}"
    )
    assert seen_checkpoints == set(CHECKPOINTS), (
        f"checkpoint coverage mismatch: {sorted(set(CHECKPOINTS) - seen_checkpoints)}"
    )
    assert seen_scenarios == set(ACTIVE_SCENARIOS), (
        f"scenario coverage mismatch: {sorted(set(ACTIVE_SCENARIOS) - seen_scenarios)}"
    )
    assert "S-PORTS-CROPPED" not in seen_scenarios
    assert "S-DOMAIN-OUT-OF-RANGE" not in seen_scenarios
    assert "S-DOMAIN-CONFLICT" not in seen_scenarios
    assert set(OUT_OF_DOMAIN_SCENARIOS) == {
        "S-PORTS-CROPPED", "S-DOMAIN-OUT-OF-RANGE", "S-DOMAIN-CONFLICT",
    }


__all__ = [
    "AUX_SELFCHECK_GROUP",
    "FORMAL_GROUP_DEFS",
    "FORMAL_TRACEABILITY",
    "LqPAddrCoverage",
    "assert_traceability",
    "create_aux_selfcheck_group",
    "create_formal_groups",
    "observe_match",
    "read_mask_from_dut",
    "sample_domain",
    "sample_hold",
    "sample_init",
    "sample_match",
    "sample_ports",
    "sample_reuse",
    "sample_selfcheck",
    "sample_timing",
    "sample_write",
]
