"""Functional coverage model for BankedDataArray (Toffee declarative coverage).

Behavior families, requirements and checkpoints come from
`ut_project/docs/spec/design/BankedDataArray.md`; the legal stimulus domain,
scenario plan and outcome matrix come from
`ut_project/docs/spec/verification/BankedDataArray.md`.  Every group below names
the DUT behavior family it observes and every cover point keeps an exact
checkpoint ID in its `description` so that later batch checks can reconcile
checkpoints -> groups -> cover points -> scenario comparisons.

Important scope boundary (all basis is inferred/open in the derive-mode specs):
- Formal groups (capture default True) only model active, observable behavior.
- Deferred/open checkpoints (C-READ-ADDRDUP, C-READ-HOLD, C-PSEUDO,
  C-MBIST-DFT, C-DELIVERY) have no legal stimulus or independent oracle yet.
  They are recorded in `CHECKPOINT_TRACE` with their closing condition and are
  intentionally not turned into formal bins that could never be hit.
- Deferred sub-cases of active checkpoints (write dup unaligned, readline
  rmask=0/atypical control, lqIdx tie, readline enable side effect, ECC corrupt
  injection, inflight reset, nonprimed value) are documented in
  `DEFERRED_SUBCASES` and excluded from formal bins for the same reason.
- A bin hit only says the observation occurred; actual checking is performed by
  the independent model/checker on the same transaction snapshot
  (see guide_doc/ut_coverage.md).
- All formal cover points use the default goal (100%) and default weight; no
  ignore bins are used to hide deferred/open scope. Necessary crosses are
  expressed as composite CoverPointDef bins (write_identity 32x4,
  write_gate_cross 5x3x2 minus the 5 logically impossible dup_valid=none +
  target-bank-selected combinations = 25 bins, read_port_base, read_port_way,
  rr/line outcome cross, ecc_pattern_stream) with the rationale recorded in the
  descriptions; this avoids an unreviewed mechanical cartesian product while
  keeping the spec's required interactions covered. The removed cross cells
  are contradictory by construction: dup_valid class "none" has no per-bank
  dup bit set, so a target bank cannot simultaneously be dup-selected. The
  write_gate_cross sampler evaluates the probe bank for wmask=none beats (no
  bank is selected by wmask, so bank 0 is the explicit non-written probe) and
  each wmask-selected bank otherwise.
"""

from __future__ import annotations

import inspect
from typing import Optional

from toffee import Bin, CoverGroupDef, CoverPointDef


# ---------------------------------------------------------------------------
# Checkpoint -> formal group traceability (all 19 checkpoints in the design spec)
# ---------------------------------------------------------------------------

CHECKPOINT_TRACE = {
    "C-WRITE-INDEP": {
        "group": "banked_data_array.write",
        "requirements": ["BDA-WRITE-INDEP"],
        "scenarios": ["S-WRITE-INDEP-ISOLATION", "S-WRITE-INDEP-MATRIX"],
        "observation": "accepted write identity (bank, way) and load readback raw_data",
        "sampling": "transaction snapshot after write commit and read comparison",
        "status": "active",
    },
    "C-WRITE-GATE": {
        "group": "banked_data_array.write",
        "requirements": ["BDA-WRITE-GATE"],
        "scenarios": ["S-WRITE-GATE-COMBINED"],
        "observation": "write valid/wmask/dup-valid/way-selection gate combination",
        "sampling": "transaction snapshot at the accepted write beat",
        "status": "active",
    },
    "C-WRITE-TIMING": {
        "group": "banked_data_array.write",
        "requirements": ["BDA-WRITE-TIMING"],
        "scenarios": ["S-WRITE-TIMING-SAMECYCLE", "S-WRITE-TIMING-COMMIT"],
        "observation": "same-cycle read old value, next-cycle ready block, post-commit new value",
        "sampling": "per-cycle snapshot around write valid and SRAM commit beat",
        "status": "active",
    },
    "C-READ-WINDOW": {
        "group": "banked_data_array.read",
        "requirements": ["BDA-READ-WINDOW"],
        "scenarios": ["S-READ-WINDOW-BASE", "S-READ-WINDOW-PARALLEL"],
        "observation": "read port, bankBase slot window, absolute bankMask class, addr[0]",
        "sampling": "accepted read snapshot and next-cycle response slots",
        "status": "active",
    },
    "C-READ-WAY": {
        "group": "banked_data_array.read",
        "requirements": ["BDA-READ-WAY"],
        "scenarios": ["S-READ-WAY-EACH"],
        "observation": "single-hot way_en value on each load read port",
        "sampling": "transaction snapshot at the accepted read beat",
        "status": "active",
    },
    "C-READ-ADDRDUP": {
        "group": None,
        "requirements": ["BDA-READ-ADDRDUP"],
        "scenarios": ["S-READ-ADDRDUP-HALF", "S-READ-ADDRDUP-HASH"],
        "observation": "addr/addr_dup set split and high-address hash (not independently defined)",
        "sampling": "not_applicable_no_active_scenario",
        "status": "deferred_open",
        "close_condition": "design owner provides hashBitPairs definition and legal addr_dup producer contract",
    },
    "C-READ-HOLD": {
        "group": None,
        "requirements": ["BDA-READ-HOLD"],
        "scenarios": ["S-READ-HOLD-UNSELECTED", "S-READ-HOLD-OVERLAP"],
        "observation": "unselected bank shared output hold semantics (not independently defined)",
        "sampling": "not_applicable_no_active_scenario",
        "status": "deferred_open",
        "close_condition": "design owner defines shared-bank hold semantics and cross-port overlap responsibility",
    },
    "C-LINE-DATA": {
        "group": "banked_data_array.line",
        "requirements": ["BDA-LINE-DATA"],
        "scenarios": ["S-LINE-DATA-WAY", "S-LINE-DATA-RMASK"],
        "observation": "readline 2-bit way, rmask class, can_resp capture/raw_data per bank",
        "sampling": "transaction snapshot at readline accept and can_resp capture",
        "status": "active",
    },
    "C-LINE-CTRL": {
        "group": "banked_data_array.line",
        "requirements": ["BDA-LINE-CTRL"],
        "scenarios": ["S-LINE-CTRL-TYPICAL"],
        "observation": "typical can_go/can_resp/stall capture, hold update and hold use",
        "sampling": "per-cycle snapshot of readline control and response hold",
        "status": "active",
    },
    "C-CONFLICT-RR": {
        "group": "banked_data_array.conflict",
        "requirements": ["BDA-CONFLICT-RR"],
        "scenarios": ["S-CONFLICT-RR-DETECT", "S-CONFLICT-RR-NOCONFLICT"],
        "observation": "two/three-port overlap with set equality and slow/ready outcome",
        "sampling": "same-cycle request snapshot and next-cycle slow flags",
        "status": "active",
    },
    "C-CONFLICT-LINE": {
        "group": "banked_data_array.conflict",
        "requirements": ["BDA-CONFLICT-LINE"],
        "scenarios": ["S-CONFLICT-LINE-DETECT", "S-CONFLICT-LINE-NOCONFLICT"],
        "observation": "readline/read overlap with set equality, read slow and readline ready",
        "sampling": "same-cycle request snapshot and next-cycle slow flags",
        "status": "active",
    },
    "C-CONFLICT-WR": {
        "group": "banked_data_array.conflict",
        "requirements": ["BDA-CONFLICT-WR"],
        "scenarios": ["S-CONFLICT-WR-READ", "S-CONFLICT-WR-LINE"],
        "observation": "previous-beat write mask overlap against read/readline masks and ready",
        "sampling": "per-cycle snapshot of previous write valid/mask and current ready",
        "status": "active",
    },
    "C-ECC-ROUNDTRIP": {
        "group": "banked_data_array.ecc",
        "requirements": ["BDA-ECC-ROUNDTRIP"],
        "scenarios": ["S-ECC-ROUNDTRIP-PATTERN", "S-ECC-ROUNDTRIP-ALL-ROWS"],
        "observation": "16-bit write pattern and readback path data integrity",
        "sampling": "transaction snapshot after readback comparison against O-ROW/O-ECC",
        "status": "active",
    },
    "C-ECC-LOAD-FLAGS": {
        "group": "banked_data_array.ecc",
        "requirements": ["BDA-ECC-LOAD-FLAGS"],
        "scenarios": ["S-ECC-LOAD-FLAGS-CLEAN", "S-ECC-LOAD-FLAGS-SLOW"],
        "observation": "clean delayed ECC flags over four beats and slow suppression",
        "sampling": "per-cycle snapshot after accepted load read",
        "status": "active",
    },
    "C-ECC-LINE": {
        "group": "banked_data_array.ecc",
        "requirements": ["BDA-ECC-LINE"],
        "scenarios": ["S-ECC-LINE-CLEAN"],
        "observation": "clean readline errorMask/correctable/uncorrectable at can_resp",
        "sampling": "snapshot at readline can_resp capture and hold beats",
        "status": "active",
    },
    "C-PSEUDO": {
        "group": None,
        "requirements": ["BDA-PSEUDO"],
        "scenarios": ["S-PSEUDO-INJECT"],
        "observation": "pseudo error injection ports absent from 563-port generated top",
        "sampling": "not_applicable_no_legal_port",
        "status": "deferred_open",
        "close_condition": "user/design owner confirms pseudo-error injection interface or marks it unproven",
    },
    "C-INIT": {
        "group": "banked_data_array.init",
        "requirements": ["BDA-INIT"],
        "scenarios": ["S-INIT-PRIMED-NONPRIMED"],
        "observation": "reset release baseline, primed row readback and nonprimed randomness record",
        "sampling": "transaction snapshot after reset/prime and readback comparison",
        "status": "active",
    },
    "C-MBIST-DFT": {
        "group": None,
        "requirements": ["BDA-MBIST-DFT"],
        "scenarios": ["S-MBIST-DFT-SCOPE"],
        "observation": "MBIST/DFT sideband ports kept inactive; no functional contract",
        "sampling": "not_applicable_no_legal_contract",
        "status": "deferred_open",
        "close_condition": "user/design owner defines MBIST/DFT scope, legal drive and whether usable for ECC injection",
    },
    "C-DELIVERY": {
        "group": None,
        "requirements": ["BDA-DELIVERY"],
        "scenarios": ["S-DELIVERY-GATE"],
        "observation": "exit gate type (hardware pass vs disclosed incomplete report) not confirmed",
        "sampling": "not_applicable_delivery_decision",
        "status": "deferred_open",
        "close_condition": "user confirms BDA-DELIVERY gate type",
    },
}

# deferred sub-cases of active checkpoints: kept explicit, never turned into
# formal bins that no legal active stimulus can hit.
DEFERRED_SUBCASES = {
    "S-WRITE-GATE-UNALIGNED": "C-WRITE-GATE: write_dup valid misaligned with main write valid (producer contract open)",
    "S-LINE-DATA-RMASK-ZERO": "C-LINE-DATA: rmask=0 output/read-enable semantics undefined",
    "S-LINE-CTRL-ATYPICAL": "C-LINE-CTRL: atypical can_go/stall/can_resp combinations undefined",
    "S-CONFLICT-RR-TIE": "C-CONFLICT-RR: same-lqIdx tie and LqPtr order undefined (OBS-LQIDX)",
    "S-CONFLICT-LINE-EFFECT": "C-CONFLICT-LINE: readline enable side effect and comparison range open",
    "S-ECC-LOAD-FLAGS-CORRUPT": "C-ECC-LOAD-FLAGS: corrupt row injection path open",
    "S-ECC-LINE-CORRUPT": "C-ECC-LINE: corrupt row injection path open",
    "S-ECC-ROUNDTRIP-PATTERN(error-row)": "C-ECC-ROUNDTRIP: raw_data correction semantics need injection/open oracle",
    "S-INIT-INFLIGHT-RESET": "C-INIT: in-flight reset contract open (OBS-RESET)",
    "S-READ-ADDRDUP-HALF": "C-READ-ADDRDUP: addr_dup producer contract open",
    "S-READ-ADDRDUP-HASH": "C-READ-ADDRDUP: hashBitPairs definition missing",
    "S-READ-HOLD-UNSELECTED": "C-READ-HOLD: shared bank hold semantics open",
    "S-READ-HOLD-OVERLAP": "C-READ-HOLD: cross-port shared bank responsibility open",
}


# ---------------------------------------------------------------------------
# Pure classification helpers (derived transaction attributes; no DUT reads)
# ---------------------------------------------------------------------------

def wmask_class(mask: int) -> str:
    """Classify a 32-bit write mask into the gate cross categories."""
    mask &= 0xFFFFFFFF
    if mask == 0:
        return "none"
    if mask == 0xFFFFFFFF:
        return "all"
    if mask & (mask - 1) == 0:
        return "single"
    # contiguous multi-bank: shift out trailing zeros and check run of ones
    low = mask & -mask
    shifted = mask // low
    if (shifted & (shifted + 1)) == 0:
        return "contiguous"
    return "noncontiguous"


def dup_valid_class(count: int) -> str:
    if count <= 0:
        return "none"
    if count == 1:
        return "single"
    return "multi"


def rmask_class(mask: int) -> str:
    """Classify an active readline rmask (zero is deferred/open)."""
    mask &= 0xFFFFFFFF
    if mask == 0:
        return "zero"
    if mask == 0xFFFFFFFF:
        return "all"
    if mask & (mask - 1) == 0:
        return "single"
    low = mask & -mask
    shifted = mask // low
    if (shifted & (shifted + 1)) == 0:
        return "partial_adjacent"
    return "partial_nonadjacent"


def bankmask_class(mask: int, addr: int) -> str:
    """Classify absolute bankMask relative to the port bankBase window."""
    mask &= 0xFFFFFFFF
    base = ((addr >> 4) & 0x3) * 8
    window = ((1 << 8) - 1) << base
    in_win = mask & window
    out_win = mask & ~window
    if mask == 0:
        return "none"
    if mask & (mask - 1) == 0:
        return "single"
    if in_win == 0:
        return "out_of_window_only"
    if out_win == 0:
        return "in_window_multi"
    return "cross_window"


def data_pattern_class(data: int) -> str:
    """Classify a 16-bit write data pattern for ECC round-trip coverage."""
    data &= 0xFFFF
    if data == 0x0000:
        return "all_zero"
    if data == 0xFFFF:
        return "all_one"
    if data == 0xA5A5:
        return "a5a5"
    if data == 0x5A5A:
        return "5a5a"
    if data != 0 and (data & (data - 1)) == 0:
        return "walking_one"
    inv = (~data) & 0xFFFF
    if data != 0xFFFF and (inv & (inv - 1)) == 0:
        return "walking_zero"
    return "random"


def way_from_way_en(way_en: int) -> Optional[int]:
    """Map legal single-hot way_en to 0..3; return None for illegal multi-hot/zero."""
    way_en &= 0xF
    if way_en == 0 or (way_en & (way_en - 1)) != 0:
        return None
    return way_en.bit_length() - 1


def read_parallel_class(active_ports: int) -> str:
    if active_ports <= 1:
        return "one"
    if active_ports == 2:
        return "two"
    return "three"


# ---------------------------------------------------------------------------
# Formal functional coverage groups (capture=True; sampled from real snapshots)
# ---------------------------------------------------------------------------

WRITE_COVER = CoverGroupDef(
    "banked_data_array.write",
    (
        CoverPointDef(
            "write_bank",
            {f"bank_{i}": Bin.values(i) for i in range(32)},
            description="C-WRITE-INDEP: committed write targets bank i (0..31)",
        ),
        CoverPointDef(
            "write_way",
            {f"way_{i}": Bin.values(i) for i in range(4)},
            description="C-WRITE-INDEP: committed write targets way i (0..3)",
        ),
        CoverPointDef(
            "write_wmask",
            {
                "none": Bin.values(0),
                "all": Bin.values(1),
                "single": Bin.values(2),
                "contiguous": Bin.values(3),
                "noncontiguous": Bin.values(4),
            },
            description="C-WRITE-GATE: wmask class at the main write valid beat",
        ),
        CoverPointDef(
            "write_dup_valid",
            {"none": Bin.values(0), "single": Bin.values(1), "multi": Bin.values(2)},
            description="C-WRITE-GATE: per-bank write_dup valid class at write beat",
        ),
        CoverPointDef(
            "write_way_gate",
            {"selected": Bin.values(1), "unselected": Bin.values(0)},
            description="C-WRITE-GATE: write_dup way_en selects or misses target way",
        ),
        CoverPointDef(
            "write_timing",
            {
                "samecycle_old": Bin.values(0),
                "next_cycle_blocked": Bin.values(1),
                "post_commit_new": Bin.values(2),
                "unblocked_read": Bin.values(3),
            },
            description="C-WRITE-TIMING: write/read timing relationship observed",
        ),
        CoverPointDef(
            "write_valid",
            {"valid_low": Bin.values(0), "valid_high": Bin.values(1)},
            description="C-WRITE-GATE: main io_write_valid low/high beat",
        ),
        CoverPointDef(
            "write_identity",
            {f"bank{i}_way{j}": Bin.values(i * 4 + j) for i in range(32) for j in range(4)},
            description="C-WRITE-INDEP: cross identity (bank 0..31 x way 0..3) for 128-row matrix",
        ),
        CoverPointDef(
            "write_gate_cross",
            {
                f"wmask{w}_dup{d}_way{s}": Bin.values(w * 6 + d * 2 + s)
                for w in range(5)
                for d in range(3)
                for s in range(2)
                if not (d == 0 and s == 1)
            },
            description="C-WRITE-GATE: wmask class x dup valid class x target-bank dup-selected cross; dup_valid=none + selected is logically impossible (no dup bit can select the probe bank)",
        ),
    ),
)

READ_COVER = CoverGroupDef(
    "banked_data_array.read",
    (
        CoverPointDef(
            "read_port",
            {"port_0": Bin.values(0), "port_1": Bin.values(1), "port_2": Bin.values(2)},
            description="C-READ-WINDOW: load read port index",
        ),
        CoverPointDef(
            "read_bank_base",
            {
                "base_0": Bin.values(0),
                "base_8": Bin.values(1),
                "base_16": Bin.values(2),
                "base_24": Bin.values(3),
            },
            description="C-READ-WINDOW: addr[5:4] selects 8-bank response window bankBase",
        ),
        CoverPointDef(
            "read_bankmask",
            {
                "none": Bin.values(0),
                "single": Bin.values(1),
                "in_window_multi": Bin.values(2),
                "cross_window": Bin.values(3),
                "out_of_window_only": Bin.values(4),
            },
            description="C-READ-WINDOW: absolute bankMask relative to response window",
        ),
        CoverPointDef(
            "read_addr0",
            {"byte_0": Bin.values(0), "byte_1": Bin.values(1)},
            description="C-READ-WINDOW: addr[0] byte select does not alter bank/set",
        ),
        CoverPointDef(
            "read_parallel",
            {"one": Bin.values(1), "two": Bin.values(2), "three": Bin.values(3)},
            description="C-READ-WINDOW: number of concurrently valid read ports",
        ),
        CoverPointDef(
            "read_way",
            {
                "way_0": Bin.values(0),
                "way_1": Bin.values(1),
                "way_2": Bin.values(2),
                "way_3": Bin.values(3),
            },
            description="C-READ-WAY: single-hot way_en selects way 0..3",
        ),
        CoverPointDef(
            "read_low_range_addrd",
            {
                "same_low_addr": Bin.values(1),
            },
            description="C-READ-ADDRDUP: active scope only uses confirmed low-address addr_dup==addr; high hash/half split remain open",
        ),
        CoverPointDef(
            "read_port_base",
            {
                f"port{port}_base{base * 8}": Bin.values(port * 4 + base)
                for port in range(3)
                for base in range(4)
            },
            description="C-READ-WINDOW: cross of read port (0..2) x 8-bank window base (0/8/16/24)",
        ),
        CoverPointDef(
            "read_port_way",
            {
                f"port{port}_way{way}": Bin.values(port * 4 + way)
                for port in range(3)
                for way in range(4)
            },
            description="C-READ-WAY: cross of read port (0..2) x single-hot way (0..3)",
        ),
    ),
)

LINE_COVER = CoverGroupDef(
    "banked_data_array.line",
    (
        CoverPointDef(
            "readline_way",
            {
                "way_0": Bin.values(0),
                "way_1": Bin.values(1),
                "way_2": Bin.values(2),
                "way_3": Bin.values(3),
            },
            description="C-LINE-DATA: 2-bit readline way index",
        ),
        CoverPointDef(
            "readline_rmask",
            {
                "all": Bin.values(0),
                "single": Bin.values(1),
                "partial_adjacent": Bin.values(2),
                "partial_nonadjacent": Bin.values(3),
            },
            description="C-LINE-DATA: rmask selection class (rmask=0 deferred/open)",
        ),
        CoverPointDef(
            "readline_accept",
            {"accepted": Bin.values(1), "blocked_by_write": Bin.values(0)},
            description="C-LINE-DATA: readline valid&&ready accept outcome",
        ),
        CoverPointDef(
            "readline_ctrl",
            {
                "capture": Bin.values(0),
                "hold_update": Bin.values(1),
                "hold_read": Bin.values(2),
                "output_hold": Bin.values(3),
            },
            description="C-LINE-CTRL: typical can_go/can_resp/stall capture/hold phase",
        ),
    ),
)

CONFLICT_COVER = CoverGroupDef(
    "banked_data_array.conflict",
    (
        CoverPointDef(
            "rr_pattern",
            {
                "no_overlap": Bin.values(0),
                "same_set": Bin.values(1),
                "single_port": Bin.values(2),
                "conflict_two_port": Bin.values(3),
                "conflict_three_port": Bin.values(4),
            },
            description="C-CONFLICT-RR: read-read overlap/set/single-port and two/three-port conflict pattern",
        ),
        CoverPointDef(
            "rr_slow",
            {"winner_ready": Bin.values(0), "loser_slow": Bin.values(1)},
            description="C-CONFLICT-RR: winner ready unaffected vs loser slow flag set",
        ),
        CoverPointDef(
            "line_pattern",
            {
                "no_overlap": Bin.values(0),
                "same_set": Bin.values(1),
                "readline_inactive": Bin.values(2),
                "conflict_diff_set": Bin.values(3),
            },
            description="C-CONFLICT-LINE: readline/read overlap pattern and set comparison",
        ),
        CoverPointDef(
            "line_slow",
            {"slow_set": Bin.values(1), "slow_clear": Bin.values(0)},
            description="C-CONFLICT-LINE: read port bank_conflict_slow outcome",
        ),
        CoverPointDef(
            "wr_read_pattern",
            {
                "overlap_block": Bin.values(0),
                "disjoint_allow": Bin.values(1),
                "set_way_diff_block": Bin.values(2),
                "samecycle_not_block": Bin.values(3),
                "recovery_allow": Bin.values(4),
            },
            description="C-CONFLICT-WR: previous-write mask overlap vs read ready and recovery",
        ),
        CoverPointDef(
            "wr_line_pattern",
            {
                "overlap_block": Bin.values(0),
                "disjoint_allow": Bin.values(1),
                "recovery_allow": Bin.values(2),
            },
            description="C-CONFLICT-WR: previous-write mask overlap vs readline ready",
        ),
        CoverPointDef(
            "rr_outcome_cross",
            {
                "no_conflict_ready_clear": Bin.values(0),
                "conflict_two_winner_ready": Bin.values(1),
                "conflict_two_loser_slow": Bin.values(2),
                "conflict_three_winner_ready": Bin.values(3),
                "conflict_three_loser_slow": Bin.values(4),
            },
            description="C-CONFLICT-RR: targeted cross of conflict pattern x winner-ready/loser-slow outcome",
        ),
        CoverPointDef(
            "line_outcome_cross",
            {
                "no_overlap_clear": Bin.values(0),
                "same_set_clear": Bin.values(1),
                "readline_inactive_clear": Bin.values(2),
                "diff_set_slow_set": Bin.values(3),
            },
            description="C-CONFLICT-LINE: targeted cross of line conflict pattern x slow outcome",
        ),
    ),
)

ECC_COVER = CoverGroupDef(
    "banked_data_array.ecc",
    (
        CoverPointDef(
            "ecc_pattern",
            {
                "all_zero": Bin.values(0),
                "all_one": Bin.values(1),
                "a5a5": Bin.values(2),
                "5a5a": Bin.values(3),
                "walking_one": Bin.values(4),
                "walking_zero": Bin.values(5),
                "random": Bin.values(6),
            },
            description="C-ECC-ROUNDTRIP: 16-bit write data pattern class read back clean",
        ),
        CoverPointDef(
            "ecc_read_path",
            {
                "load_0": Bin.values(0),
                "load_1": Bin.values(1),
                "load_2": Bin.values(2),
                "readline": Bin.values(3),
            },
            description="C-ECC-ROUNDTRIP: readback path (3 load ports and readline)",
        ),
        CoverPointDef(
            "ecc_load_flags",
            {"clean_zero": Bin.values(0), "slow_suppressed": Bin.values(1)},
            description="C-ECC-LOAD-FLAGS: clean delayed flags zero or slow-suppressed observation",
        ),
        CoverPointDef(
            "ecc_load_flag_port",
            {"port_0": Bin.values(0), "port_1": Bin.values(1), "port_2": Bin.values(2)},
            description="C-ECC-LOAD-FLAGS: load port monitored over 4 beats after accept",
        ),
        CoverPointDef(
            "ecc_line_clean",
            {"clean_zero": Bin.values(0)},
            description="C-ECC-LINE: clean readline errorMask/correctable/uncorrectable all zero",
        ),
        CoverPointDef(
            "ecc_line_phase",
            {"can_resp_capture": Bin.values(0), "hold": Bin.values(1)},
            description="C-ECC-LINE: readline ECC sampled at can_resp capture and hold beats",
        ),
        CoverPointDef(
            "ecc_pattern_stream",
            {
                f"{pat}_{stream}": Bin.values(pidx * 2 + stream)
                for pidx, pat in enumerate(
                    ("all_zero", "all_one", "a5a5", "5a5a", "walking_one", "walking_zero", "random")
                )
                for stream in (0, 1)
            },
            description="C-ECC-ROUNDTRIP: cross of 16-bit pattern class x readback stream (0=load, 1=readline)",
        ),
    ),
)

INIT_COVER = CoverGroupDef(
    "banked_data_array.init",
    (
        CoverPointDef(
            "init_observation",
            {
                "primed_consistent": Bin.values(0),
                "nonprimed_recorded": Bin.values(1),
                "reset_idle_baseline": Bin.values(2),
            },
            description="C-INIT: primed row readback, nonprimed randomness record (na, not expected 0), reset baseline",
        ),
    ),
)

FORMAL_GROUPS = {
    "banked_data_array.write": WRITE_COVER,
    "banked_data_array.read": READ_COVER,
    "banked_data_array.line": LINE_COVER,
    "banked_data_array.conflict": CONFLICT_COVER,
    "banked_data_array.ecc": ECC_COVER,
    "banked_data_array.init": INIT_COVER,
}


def checkpoint_ids() -> list[str]:
    """Return checkpoint IDs linked to formal cover points or deferred trace."""
    return sorted(CHECKPOINT_TRACE)


def formal_checkpoint_ids() -> list[str]:
    return sorted(cid for cid, info in CHECKPOINT_TRACE.items() if info["group"] is not None)


# ---------------------------------------------------------------------------
# Sampling path (transaction snapshot -> cover group sample)
# ---------------------------------------------------------------------------
# The monitor/checker consumes one immutable DUT snapshot per event, performs
# the independent comparison, and calls the matching sampler below in the same
# consumer path (guide_doc/ut_coverage.md: "由 Monitor 捕获真实快照，在同一个
# 消费路径完成比较和 sample()").  A bin hit is therefore an observation, not a
# pass verdict; the comparison remains the checker's responsibility.

_WMASK_CODE = {"none": 0, "all": 1, "single": 2, "contiguous": 3, "noncontiguous": 4}
_DUP_CODE = {"none": 0, "single": 1, "multi": 2}
_TIMING_CODE = {
    "samecycle_old": 0,
    "next_cycle_blocked": 1,
    "post_commit_new": 2,
    "unblocked_read": 3,
}
_BANKMASK_CODE = {
    "none": 0,
    "single": 1,
    "in_window_multi": 2,
    "cross_window": 3,
    "out_of_window_only": 4,
}
_RMASK_CODE = {
    "all": 0,
    "single": 1,
    "partial_adjacent": 2,
    "partial_nonadjacent": 3,
}
_RR_CODE = {
    "no_overlap": 0,
    "same_set": 1,
    "single_port": 2,
    "conflict_two_port": 3,
    "conflict_three_port": 4,
}
_LINE_CONFLICT_CODE = {
    "no_overlap": 0,
    "same_set": 1,
    "readline_inactive": 2,
    "conflict_diff_set": 3,
}
_WR_READ_CODE = {
    "overlap_block": 0,
    "disjoint_allow": 1,
    "set_way_diff_block": 2,
    "samecycle_not_block": 3,
    "recovery_allow": 4,
}
_WR_LINE_CODE = {"overlap_block": 0, "disjoint_allow": 1, "recovery_allow": 2}
_PATTERN_CODE = {
    "all_zero": 0,
    "all_one": 1,
    "a5a5": 2,
    "5a5a": 3,
    "walking_one": 4,
    "walking_zero": 5,
    "random": 6,
}
_PATH_CODE = {"load_0": 0, "load_1": 1, "load_2": 2, "readline": 3}
_CTRL_CODE = {"capture": 0, "hold_update": 1, "hold_read": 2, "output_hold": 3}
_INIT_CODE = {"primed_consistent": 0, "nonprimed_recorded": 1, "reset_idle_baseline": 2}


def _record(group, fields: dict) -> None:
    """Send one observed snapshot to a group using the runtime sample API.

    Supports the runtime forms used by cover group instances: a single mapping
    snapshot, keyword fields, or per-point (name, value) calls.  This is only a
    dispatch adapter; values always come from real DUT transaction snapshots.
    """
    sample = group.sample
    try:
        params = list(inspect.signature(sample).parameters.values())
    except (TypeError, ValueError):
        sample(fields)
        return
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params):
        sample(**fields)
        return
    positional = [
        p
        for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    if len(positional) == 1:
        sample(fields)
    elif len(positional) >= 2:
        for name, value in fields.items():
            sample(name, value)
    else:
        sample()


class BankedDataArrayCoverage:
    """Instantiates formal groups and exposes one sampler per observation path."""

    def __init__(self) -> None:
        self.write_group = WRITE_COVER.instantiate("banked_data_array.write")
        self.read_group = READ_COVER.instantiate("banked_data_array.read")
        self.line_group = LINE_COVER.instantiate("banked_data_array.line")
        self.conflict_group = CONFLICT_COVER.instantiate("banked_data_array.conflict")
        self.ecc_group = ECC_COVER.instantiate("banked_data_array.ecc")
        self.init_group = INIT_COVER.instantiate("banked_data_array.init")
        self.groups = [
            self.write_group,
            self.read_group,
            self.line_group,
            self.conflict_group,
            self.ecc_group,
            self.init_group,
        ]

    def execution(self, backend):
        """Register all formal groups with the shared Execution (lifecycle/report)."""
        from toffee import Execution

        return Execution(backend, coverage=list(self.groups))

    # C-WRITE-GATE: sampled for every driven write beat (including valid=0 and
    # wmask=0 beats) and for each wmask-selected bank (or bank 0 as the explicit
    # non-written probe when wmask selects no bank).  wsel is whether the
    # per-bank write_dup valid bit selects that probe/target bank.
    def sample_write_gate(
        self,
        *,
        wmask: int,
        dup_valid_count: int,
        probe_bank: int,
        probe_dup_selected: bool,
        valid: bool,
    ) -> None:
        wcode = _WMASK_CODE[wmask_class(wmask)]
        dcode = _DUP_CODE[dup_valid_class(dup_valid_count)]
        wsel = 1 if probe_dup_selected else 0
        _record(
            self.write_group,
            {
                "write_bank": -1,
                "write_way": -1,
                "write_wmask": wcode,
                "write_dup_valid": dcode,
                "write_way_gate": wsel,
                "write_timing": -1,
                "write_valid": 1 if valid else 0,
                "write_identity": -1,
                "write_gate_cross": wcode * 6 + dcode * 2 + wsel,
            },
        )

    # C-WRITE-INDEP: sampled only for rows that actually commit (valid &&
    # wmask[i] && dup_valid[i] && single-hot way_en[i]).
    def sample_write_commit(self, *, bank: int, way: int) -> None:
        _record(
            self.write_group,
            {
                "write_bank": bank,
                "write_way": way,
                "write_wmask": -1,
                "write_dup_valid": -1,
                "write_way_gate": -1,
                "write_timing": -1,
                "write_valid": -1,
                "write_identity": bank * 4 + way,
                "write_gate_cross": -1,
            },
        )

    # C-WRITE-TIMING: sampled from the observed read/write timing relation.
    def sample_write_timing(self, *, timing_class: str) -> None:
        _record(
            self.write_group,
            {
                "write_bank": -1,
                "write_way": -1,
                "write_wmask": -1,
                "write_dup_valid": -1,
                "write_way_gate": -1,
                "write_timing": _TIMING_CODE[timing_class],
                "write_valid": -1,
                "write_identity": -1,
                "write_gate_cross": -1,
            },
        )

    # C-READ-WINDOW / C-READ-WAY / C-READ-ADDRDUP(active low-range scope only)
    def sample_read(
        self,
        *,
        port: int,
        addr: int,
        addr_dup: int,
        bank_mask: int,
        way: int,
        active_ports: int,
    ) -> None:
        base = (addr >> 4) & 0x3
        _record(
            self.read_group,
            {
                "read_port": port,
                "read_bank_base": base,
                "read_bankmask": _BANKMASK_CODE[bankmask_class(bank_mask, addr)],
                "read_addr0": addr & 0x1,
                "read_parallel": active_ports,
                "read_way": way,
                "read_low_range_addrd": 1
                if (addr_dup == addr and (addr >> 12) == 0)
                else 0,
                "read_port_base": port * 4 + base,
                "read_port_way": port * 4 + way,
            },
        )

    # C-LINE-DATA / C-LINE-CTRL (deferred rmask=0 and atypical control excluded)
    def sample_readline(
        self,
        *,
        way: int,
        rmask: int,
        accepted: bool,
        ctrl_class: str,
    ) -> None:
        rclass = rmask_class(rmask)
        if rclass == "zero":
            return  # rmask=0 is deferred/open and has no formal bin
        _record(
            self.line_group,
            {
                "readline_way": way,
                "readline_rmask": _RMASK_CODE[rclass],
                "readline_accept": 1 if accepted else 0,
                "readline_ctrl": _CTRL_CODE[ctrl_class],
            },
        )

    # C-CONFLICT-RR / C-CONFLICT-LINE / C-CONFLICT-WR
    # Every cover point in a group is extracted by the runtime sample mapping;
    # unrelated points are passed the sentinel -1 (matches no explicit bin).
    def sample_conflict_rr(self, *, pattern: str, slow_class: str) -> None:
        loser = slow_class == "loser_slow"
        if pattern == "conflict_two_port":
            outcome = 2 if loser else 1
        elif pattern == "conflict_three_port":
            outcome = 4 if loser else 3
        else:
            outcome = 0
        _record(
            self.conflict_group,
            {
                "rr_pattern": _RR_CODE[pattern],
                "rr_slow": 1 if loser else 0,
                "rr_outcome_cross": outcome,
                "line_pattern": -1,
                "line_slow": -1,
                "line_outcome_cross": -1,
                "wr_read_pattern": -1,
                "wr_line_pattern": -1,
            },
        )

    def sample_conflict_line(self, *, pattern: str, slow_set: bool) -> None:
        outcome = 3 if slow_set else {
            "no_overlap": 0,
            "same_set": 1,
            "readline_inactive": 2,
        }.get(pattern, 0)
        _record(
            self.conflict_group,
            {
                "rr_pattern": -1,
                "rr_slow": -1,
                "rr_outcome_cross": -1,
                "line_pattern": _LINE_CONFLICT_CODE[pattern],
                "line_slow": 1 if slow_set else 0,
                "line_outcome_cross": outcome,
                "wr_read_pattern": -1,
                "wr_line_pattern": -1,
            },
        )

    def sample_conflict_wr_read(self, *, pattern: str) -> None:
        _record(
            self.conflict_group,
            {
                "rr_pattern": -1,
                "rr_slow": -1,
                "rr_outcome_cross": -1,
                "line_pattern": -1,
                "line_slow": -1,
                "line_outcome_cross": -1,
                "wr_read_pattern": _WR_READ_CODE[pattern],
                "wr_line_pattern": -1,
            },
        )

    def sample_conflict_wr_line(self, *, pattern: str) -> None:
        _record(
            self.conflict_group,
            {
                "rr_pattern": -1,
                "rr_slow": -1,
                "rr_outcome_cross": -1,
                "line_pattern": -1,
                "line_slow": -1,
                "line_outcome_cross": -1,
                "wr_read_pattern": -1,
                "wr_line_pattern": _WR_LINE_CODE[pattern],
            },
        )

    # C-ECC-ROUNDTRIP / C-ECC-LOAD-FLAGS / C-ECC-LINE
    def sample_ecc_roundtrip(self, *, data: int, path: str) -> None:
        pcode = _PATTERN_CODE[data_pattern_class(data)]
        _record(
            self.ecc_group,
            {
                "ecc_pattern": pcode,
                "ecc_read_path": _PATH_CODE[path],
                "ecc_load_flags": -1,
                "ecc_load_flag_port": -1,
                "ecc_line_clean": -1,
                "ecc_line_phase": -1,
                "ecc_pattern_stream": pcode * 2 + (1 if path == "readline" else 0),
            },
        )

    def sample_ecc_load_flags(self, *, port: int, slow_suppressed: bool) -> None:
        _record(
            self.ecc_group,
            {
                "ecc_pattern": -1,
                "ecc_read_path": -1,
                "ecc_load_flags": 1 if slow_suppressed else 0,
                "ecc_load_flag_port": port,
                "ecc_line_clean": -1,
                "ecc_line_phase": -1,
                "ecc_pattern_stream": -1,
            },
        )

    def sample_ecc_line(self, *, phase: str, clean_zero: bool) -> None:
        if not clean_zero:
            return  # corrupt row path is deferred/open
        _record(
            self.ecc_group,
            {
                "ecc_pattern": -1,
                "ecc_read_path": -1,
                "ecc_load_flags": -1,
                "ecc_load_flag_port": -1,
                "ecc_line_clean": 0,
                "ecc_line_phase": 0 if phase == "can_resp_capture" else 1,
                "ecc_pattern_stream": -1,
            },
        )

    # C-INIT
    def sample_init(self, *, observation: str) -> None:
        _record(self.init_group, {"init_observation": _INIT_CODE[observation]})


# Explicit checkpoint -> sampling-entry map used by batch trace checks.
COVERAGE_CHECK_ENTRIES = {
    "C-WRITE-INDEP": {"group": "banked_data_array.write", "points": ["write_bank", "write_way", "write_identity"], "sampling_entry": "BankedDataArrayCoverage.sample_write_commit"},
    "C-WRITE-GATE": {"group": "banked_data_array.write", "points": ["write_wmask", "write_dup_valid", "write_way_gate", "write_valid", "write_gate_cross"], "sampling_entry": "BankedDataArrayCoverage.sample_write_gate"},
    "C-WRITE-TIMING": {"group": "banked_data_array.write", "points": ["write_timing"], "sampling_entry": "BankedDataArrayCoverage.sample_write_timing"},
    "C-READ-WINDOW": {"group": "banked_data_array.read", "points": ["read_port", "read_bank_base", "read_bankmask", "read_addr0", "read_parallel", "read_port_base"], "sampling_entry": "BankedDataArrayCoverage.sample_read"},
    "C-READ-WAY": {"group": "banked_data_array.read", "points": ["read_way", "read_port_way"], "sampling_entry": "BankedDataArrayCoverage.sample_read"},
    "C-READ-ADDRDUP": {"group": None, "points": ["read_low_range_addrd"], "sampling_entry": "BankedDataArrayCoverage.sample_read", "status": "deferred_open"},
    "C-READ-HOLD": {"group": None, "points": [], "sampling_entry": None, "status": "deferred_open"},
    "C-LINE-DATA": {"group": "banked_data_array.line", "points": ["readline_way", "readline_rmask", "readline_accept"], "sampling_entry": "BankedDataArrayCoverage.sample_readline"},
    "C-LINE-CTRL": {"group": "banked_data_array.line", "points": ["readline_ctrl"], "sampling_entry": "BankedDataArrayCoverage.sample_readline"},
    "C-CONFLICT-RR": {"group": "banked_data_array.conflict", "points": ["rr_pattern", "rr_slow", "rr_outcome_cross"], "sampling_entry": "BankedDataArrayCoverage.sample_conflict_rr"},
    "C-CONFLICT-LINE": {"group": "banked_data_array.conflict", "points": ["line_pattern", "line_slow", "line_outcome_cross"], "sampling_entry": "BankedDataArrayCoverage.sample_conflict_line"},
    "C-CONFLICT-WR": {"group": "banked_data_array.conflict", "points": ["wr_read_pattern", "wr_line_pattern"], "sampling_entry": "BankedDataArrayCoverage.sample_conflict_wr_read / sample_conflict_wr_line"},
    "C-ECC-ROUNDTRIP": {"group": "banked_data_array.ecc", "points": ["ecc_pattern", "ecc_read_path", "ecc_pattern_stream"], "sampling_entry": "BankedDataArrayCoverage.sample_ecc_roundtrip"},
    "C-ECC-LOAD-FLAGS": {"group": "banked_data_array.ecc", "points": ["ecc_load_flags", "ecc_load_flag_port"], "sampling_entry": "BankedDataArrayCoverage.sample_ecc_load_flags"},
    "C-ECC-LINE": {"group": "banked_data_array.ecc", "points": ["ecc_line_clean", "ecc_line_phase"], "sampling_entry": "BankedDataArrayCoverage.sample_ecc_line"},
    "C-PSEUDO": {"group": None, "points": [], "sampling_entry": None, "status": "deferred_open"},
    "C-INIT": {"group": "banked_data_array.init", "points": ["init_observation"], "sampling_entry": "BankedDataArrayCoverage.sample_init"},
    "C-MBIST-DFT": {"group": None, "points": [], "sampling_entry": None, "status": "deferred_open"},
    "C-DELIVERY": {"group": None, "points": [], "sampling_entry": None, "status": "deferred_open"},
}
