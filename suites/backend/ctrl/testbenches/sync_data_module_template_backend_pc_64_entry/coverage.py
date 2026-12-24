"""Functional coverage model for SyncDataModuleTemplate_BackendPC_64entry.

Scope
-----
This module defines the functional coverage groups required by the verification
specification (docs/spec/verification/SyncDataModuleTemplate_BackendPC_64entry.md).
One group is declared per behaviour family of the design specification
(docs/spec/design/SyncDataModuleTemplate_BackendPC_64entry.md): G-READ,
G-HOLD, G-WRITE, G-BYPASS, G-RESET, G-CONFIG, G-ASSUME and G-IFACE.

Traceability rules
------------------
* Every group carries the behaviour id, the requirement ids (R-*), the design
  checkpoint ids (C-*), the verification scenario ids and the exact observation
  object of the DUT in its description and in GROUP_TRACEABILITY.
* Every coverpoint carries at least one checkpoint id in its description.  The
  coverpoint bins describe behaviour classes (which side of a legal
  transaction history happened), never pass/fail.  Correctness is decided by
  the independent model/checker; a hit or a missed bin is not functional credit.
* Bins are derived only from exported DUT ports or from the environment's own
  request history (accepted read addresses, accepted write address/data).  No
  bin reads an internal DUT register or a test-API name.
* The auxiliary stability group (G-ASSUME) is instantiated with capture=False
  by the environment.  It is used for local self-checks and does not enter the
  official functional coverage JSON.

Coverage target
---------------
The task convention is the workflow default: every formal group, coverpoint
and cross has goal 100%.  Missing bins therefore stay visible until a legal
scenario covers them; they are never hidden by lowering a goal.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

__all__ = [
    "DATA_MASK",
    "ALL_ONES",
    "ALT_A5A5",
    "BIT49_ONLY",
    "BOUNDARY_ADDRESSES",
    "GROUP_TRACEABILITY",
    "FORMAL_GROUP_DEFS",
    "AUXILIARY_GROUP_DEFS",
    "CHECKPOINT_IDS",
    "COVERAGE_CHECKS",
    "CoverageGroupSpec",
    "FunctionalCoverage",
    "build_functional_coverage",
    "classify_data_pattern",
    "bank_of",
    "entry_of",
    "is_boundary_address",
]

# ---------------------------------------------------------------------------
# Independent constants from the design contract.
# ---------------------------------------------------------------------------

DATA_MASK = (1 << 50) - 1
ALL_ONES = DATA_MASK
# 0xA5A5 style alternating pattern truncated to the 50-bit payload.
ALT_A5A5 = 0xA5A5A5A5A5A5 & DATA_MASK
BIT49_ONLY = 1 << 49
BOUNDARY_ADDRESSES = (0, 15, 16, 31, 32, 47, 48, 63)


def bank_of(address: int) -> int:
    """Return the bank selected by the high two bits of a 6-bit address."""

    return (int(address) >> 4) & 0b11


def entry_of(address: int) -> int:
    """Return the bank-local entry selected by the low four address bits."""

    return int(address) & 0b1111


def is_boundary_address(address: int) -> bool:
    """Return whether the address is one of the declared geometry boundaries."""

    return int(address) in BOUNDARY_ADDRESSES


def classify_data_pattern(value: int) -> str:
    """Classify a 50-bit payload into the verification data-pattern classes.

    The classes are the ones required by the design specification: zero, all
    ones, an 0xA5A5 style alternating pattern, only-bit-49 set, and everything
    else.  They are computed from the observed value, not from the DUT.
    """

    value = int(value) & DATA_MASK
    if value == 0:
        return "zero"
    if value == ALL_ONES:
        return "all_ones"
    if value == ALT_A5A5:
        return "alt_a5a5"
    if value == BIT49_ONLY:
        return "bit49_only"
    return "other"


# ---------------------------------------------------------------------------
# Bin helpers.  Bins partition the legal domain of each point.
# ---------------------------------------------------------------------------


def _data_pattern_bins() -> dict:
    return {
        "zero": Bin.values(0),
        "all_ones": Bin.values(ALL_ONES),
        "alt_a5a5": Bin.values(ALT_A5A5),
        "bit49_only": Bin.values(BIT49_ONLY),
        # Catch-all for the documented random/other patterns.
        "other": Bin.default(),
    }


def _bank_bins() -> dict:
    return {f"bank_{bank}": Bin.values(bank) for bank in range(4)}


def _entry_bins() -> dict:
    return {f"entry_{entry}": Bin.values(entry) for entry in range(16)}


def _entry_class_bins() -> dict:
    return {
        "entry_0": Bin.values(0),
        "entry_15": Bin.values(15),
        "entry_other": Bin.default(),
    }


def _port_bins() -> dict:
    return {f"port_{port}": Bin.values(port) for port in range(17)}


def _address_bins() -> dict:
    return {f"addr_{address}": Bin.values(address) for address in range(64)}


def _boundary_bins() -> dict:
    bins = {f"addr_{address}": Bin.values(address) for address in BOUNDARY_ADDRESSES}
    bins["addr_other"] = Bin.default()
    return bins


# ---------------------------------------------------------------------------
# G-READ: registered read and full-width data selection.
# ---------------------------------------------------------------------------

READ_GROUP = CoverGroupDef(
    "g_read",
    (
        CoverPointDef(
            "accept_state",
            {
                # io_ren_i==1 on the sampled rising edge (R-READ-ACCEPT).
                "new_read": Bin.values(1),
                # io_ren_i==0 on the sampled rising edge: registered address kept.
                "hold": Bin.values(0),
            },
            description="C-READ-ACCEPT / C-READ: io_ren_i at the sampled rising edge",
        ),
        CoverPointDef(
            "port",
            _port_bins(),
            description="C-READ: read-port index io_ren_i / io_rdata_i_addr (0..16)",
        ),
        CoverPointDef(
            "bank",
            _bank_bins(),
            description="C-READ / C-CONFIG: bank[5:4] of the registered read address",
        ),
        CoverPointDef(
            "entry_class",
            _entry_class_bins(),
            description="C-READ / C-CONFIG: entry[3:0] 0, 15 or other of the read address",
        ),
        CoverPointDef(
            "data_pattern",
            _data_pattern_bins(),
            description="C-READ / C-CONFIG: full 50-bit io_rdata_i_addr payload class",
        ),
    ),
    crosses=(
        CrossDef(
            "bank_x_entry_class",
            ("bank", "entry_class"),
            description="C-CONFIG: every bank x {entry 0, entry 15, other entry} combination",
        ),
    ),
    goal=100.0,
    description=(
        "G-READ: requirements R-READ-ACCEPT, R-READ-DATA; checkpoints "
        "C-READ-ACCEPT, C-READ; scenarios RD-ACCEPT-INTERLEAVE, "
        "RD-DATA-ALL-PORTS, RD-DATA-CONSEC, RD-DATA-REPEAT, RD-DATA-PATTERNS. "
        "Observation: io_ren_i and io_raddr_i at the sampled rising edge; "
        "io_rdata_i_addr[49:0] in the following combinational cycle."
    ),
)


# ---------------------------------------------------------------------------
# G-HOLD: read-valid-low hold behaviour.
# ---------------------------------------------------------------------------

HOLD_GROUP = CoverGroupDef(
    "g_hold",
    (
        CoverPointDef(
            "hold_state",
            {
                "holding": Bin.values(0),
                "reissued": Bin.values(1),
            },
            description="C-HOLD: io_ren_i low keeps the registered address; a new read reissues it",
        ),
        CoverPointDef(
            "window",
            {
                "one_cycle": Bin.values(1),
                "two_to_four": Bin.values(2),
                "five_plus": Bin.values(3),
            },
            description="C-HOLD: length class of the continuous io_ren_i==0 hold window",
        ),
        CoverPointDef(
            "write_activity",
            {
                "no_write": Bin.values(0),
                "other_address_effective": Bin.values(1),
                "same_address_effective": Bin.values(2),
            },
            description="C-HOLD / C-BYPASS-HOLD: write activity during the hold window",
        ),
    ),
    goal=100.0,
    description=(
        "G-HOLD: requirement R-READ-HOLD; checkpoints C-HOLD, "
        "C-BYPASS-HOLD; scenarios HOLD-MULTI-CYCLE, HOLD-OTHER-WRITE, "
        "HOLD-REISSUE, BYP-HOLD. Observation: io_ren_i==0 cycles and the "
        "registered address history tracked by the monitor, compared against "
        "the held io_rdata_i_addr value."
    ),
)


# ---------------------------------------------------------------------------
# G-WRITE: write accept, delayed enable and single-bank commit.
# ---------------------------------------------------------------------------

WRITE_GROUP = CoverGroupDef(
    "g_write",
    (
        CoverPointDef(
            "phase",
            {
                # io_wen_0 high on the sampled rising edge (R-WRITE-COMMIT accept).
                "accept": Bin.values(1),
                # Delayed write-enable window (E_n, E_{n+1}) after an accepted write.
                "effective": Bin.values(2),
                "quiet": Bin.values(0),
            },
            description="C-WRITE: write accept edge, effective window or idle cycle",
        ),
        CoverPointDef(
            "target_bank",
            _bank_bins(),
            description="C-WRITE-SINGLE-BANK: bank[5:4] of the accepted write address",
        ),
        CoverPointDef(
            "order",
            {
                "first_write": Bin.values(0),
                "overwrite": Bin.values(1),
            },
            description="C-WRITE: first write to the address or later write overriding it",
        ),
        CoverPointDef(
            "back_to_back",
            {
                "no": Bin.values(0),
                "yes": Bin.values(1),
            },
            description="C-WRITE: whether this write follows an accepted write in the previous cycle",
        ),
    ),
    goal=100.0,
    description=(
        "G-WRITE: requirements R-WRITE-COMMIT, R-WRITE-SINGLE-BANK; "
        "checkpoints C-WRITE, C-WRITE-SINGLE-BANK; scenarios WR-COMMIT, "
        "WR-BACK-TO-BACK, WR-SINGLE-BANK. Observation: io_wen_0, "
        "io_waddr_0, io_wdata_0_addr at the accept edge plus the monitor's "
        "accepted-write history; commit is observed through later reads and "
        "the effective-window bypass value."
    ),
)


# ---------------------------------------------------------------------------
# G-BYPASS: write-first bypass and its negative controls.
# ---------------------------------------------------------------------------

BYPASS_GROUP = CoverGroupDef(
    "g_bypass",
    (
        CoverPointDef(
            "hit",
            {
                "hit": Bin.values(1),
                "miss": Bin.values(0),
            },
            description=(
                "C-BYPASS / C-BYPASS-HOLD / C-BYPASS-CROSS: registered read "
                "address equals the effective write address (hit) or not (miss)"
            ),
        ),
        CoverPointDef(
            "relation",
            {
                "same_bank_same_entry": Bin.values(0),
                "same_low_cross_bank": Bin.values(1),
                "same_bank_diff_entry": Bin.values(2),
                "unrelated": Bin.values(3),
            },
            description=(
                "C-BYPASS-CROSS: full-address relation between the registered "
                "read address and the effective write address"
            ),
        ),
        CoverPointDef(
            "ren_state",
            {
                "ren_high": Bin.values(1),
                "ren_low": Bin.values(0),
            },
            description="C-BYPASS / C-BYPASS-HOLD: io_ren_i in the effective write cycle",
        ),
    ),
    crosses=(
        CrossDef(
            "hit_x_relation",
            ("hit", "relation"),
            illegal=(
                ("hit", "same_low_cross_bank"),
                ("hit", "same_bank_diff_entry"),
                ("hit", "unrelated"),
                ("miss", "same_bank_same_entry"),
            ),
            description=(
                "C-BYPASS / C-BYPASS-CROSS: only address-equal reads may be "
                "classified as bypass hits; cross-bank and cross-entry "
                "addresses are explicit misses"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-BYPASS: requirements R-BYPASS-SAME, R-BYPASS-HOLD, "
        "R-BYPASS-CROSS-NEG; checkpoints C-BYPASS, C-BYPASS-HOLD, "
        "C-BYPASS-CROSS; scenarios BYP-SAME, BYP-SAME-MULTIPORT, BYP-HOLD, "
        "BYP-CROSS-BANK, BYP-CROSS-ENTRY. Observation: effective write "
        "address/data from io_waddr_0/io_wdata_0_addr, registered read "
        "addresses from monitor history, and io_rdata_i_addr of each port "
        "during the effective window. Bins classify the address relation; "
        "value equality is compared by the checker."
    ),
)


# ---------------------------------------------------------------------------
# G-RESET: asynchronous write-enable clear and storage preservation.
# ---------------------------------------------------------------------------

RESET_GROUP = CoverGroupDef(
    "g_reset",
    (
        CoverPointDef(
            "phase",
            {
                "reset_high": Bin.values(1),
                "after_release": Bin.values(0),
            },
            description="C-RESET / C-RESET-PRESERVE: reset asserted or released",
        ),
        CoverPointDef(
            "inflight",
            {
                "inflight_present": Bin.values(1),
                "inflight_absent": Bin.values(0),
            },
            description="C-RESET: an accepted-but-uncommitted write crosses the reset window",
        ),
        CoverPointDef(
            "followup",
            {
                "none": Bin.values(0),
                "read_after_release": Bin.values(1),
                "write_after_release": Bin.values(2),
            },
            description=(
                "C-RESET / C-RESET-PRESERVE: read or new write observed after "
                "reset release"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "phase_x_inflight",
            ("phase", "inflight"),
            description=(
                "C-RESET: RST-INFLIGHT (reset high with in-flight write) and "
                "RST-NO-INFLIGHT (reset high without in-flight write) plus "
                "post-release observations"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-RESET: requirements R-RESET-WEN, R-RESET-PRESERVE, "
        "R-RESET-UNDEF; checkpoints C-RESET, C-RESET-PRESERVE, "
        "C-RESET-UNDEF; scenarios RST-INFLIGHT, RST-NO-INFLIGHT, "
        "RST-PRESERVE, RST-UNDEF. Observation: reset input, monitor accepted-"
        "write history and target-address reads before/after the reset window. "
        "R-RESET-UNDEF remains deferred/open and has no bin: unwritten values "
        "are recorded, not judged."
    ),
)


# ---------------------------------------------------------------------------
# G-CONFIG: fixed geometry and complete address identity.
# ---------------------------------------------------------------------------

CONFIG_GROUP = CoverGroupDef(
    "g_config",
    (
        CoverPointDef(
            "address",
            _address_bins(),
            description=(
                "C-CONFIG / CFG-SWEEP: every one of the 64 legal 6-bit "
                "addresses, written and read back with a unique pattern"
            ),
        ),
        CoverPointDef(
            "bank",
            _bank_bins(),
            description="C-CONFIG / C-WRITE-SINGLE-BANK: bank[5:4] of the observed address",
        ),
        CoverPointDef(
            "entry",
            _entry_bins(),
            description="C-CONFIG: entry[3:0] of the observed address, all 16 entries",
        ),
        CoverPointDef(
            "boundary",
            _boundary_bins(),
            description=(
                "C-CONFIG / CFG-BOUNDARY: addresses 0/15/16/31/32/47/48/63 "
                "plus the non-boundary catch-all"
            ),
        ),
        CoverPointDef(
            "data_pattern",
            _data_pattern_bins(),
            description="C-CONFIG / C-READ: 50-bit payload class returned for the address",
        ),
    ),
    crosses=(
        CrossDef(
            "bank_x_entry",
            ("bank", "entry"),
            description=(
                "C-CONFIG / CFG-SWEEP: all 4 banks x all 16 entries, i.e. the "
                "full 64-entry address map"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-CONFIG: requirement R-CONFIG-GEOMETRY; checkpoint C-CONFIG; "
        "scenarios CFG-BOUNDARY, CFG-BANK-UNIQUE, CFG-SWEEP. Observation: "
        "each accepted write address (io_waddr_0) and each registered read "
        "address (io_raddr_i) together with the 50-bit payload read back "
        "from io_rdata_i_addr."
    ),
)


# ---------------------------------------------------------------------------
# G-IFACE: no back-pressure, consecutive accepts and same-cycle read/write.
# ---------------------------------------------------------------------------

IFACE_GROUP = CoverGroupDef(
    "g_iface",
    (
        CoverPointDef(
            "read_active",
            {
                "idle": Bin.values(0),
                "active": Bin.values(1),
            },
            description="C-IFACE: at least one io_ren_i accepted this cycle or none",
        ),
        CoverPointDef(
            "write_active",
            {
                "idle": Bin.values(0),
                "active": Bin.values(1),
            },
            description="C-IFACE: io_wen_0 accepted this cycle or none",
        ),
        CoverPointDef(
            "concurrent",
            {
                "no": Bin.values(0),
                "yes": Bin.values(1),
            },
            description="C-IFACE / IFACE-CONCURRENT: read and write accepted on the same edge",
        ),
        CoverPointDef(
            "consecutive_reads",
            {
                "one_cycle": Bin.values(1),
                "two_to_four": Bin.values(2),
                "five_to_eight": Bin.values(3),
                "longer": Bin.values(4),
            },
            description=(
                "C-IFACE / IFACE-CONSEC: length class of the current run of "
                "consecutive cycles with at least one accepted read"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "read_x_write_active",
            ("read_active", "write_active"),
            description=(
                "C-IFACE / IFACE-CONCURRENT: idle/idle, read-only, write-only "
                "and same-cycle read+write acceptance"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "G-IFACE: requirement R-IFACE-NO-BACKPRESSURE; checkpoint C-IFACE; "
        "scenarios IFACE-CONSEC, IFACE-CONCURRENT. Observation: the exported "
        "io_ren_0..16 and io_wen_0 inputs and the following-cycle read data; "
        "the DUT has no ready/valid/busy port, so no bin invents one."
    ),
)


# ---------------------------------------------------------------------------
# G-ASSUME: producer stability (auxiliary, capture=False).
# ---------------------------------------------------------------------------

ASSUME_STABILITY_GROUP = CoverGroupDef(
    "g_assume_stable",
    (
        CoverPointDef(
            "stability",
            {
                "stable": Bin.values(1),
                "violation": Bin.values(0),
            },
            description=(
                "C-ASSUME / ASSUME-STABLE: stimulus-side comparison of the "
                "current and previous sampled input value"
            ),
        ),
        CoverPointDef(
            "field",
            {
                "read_address": Bin.values(0),
                "write_address": Bin.values(1),
                "write_data": Bin.values(2),
            },
            description="C-ASSUME: which accepted input field was checked for stability",
        ),
    ),
    goal=100.0,
    description=(
        "G-ASSUME: requirement R-ASSUME-STABLE (open); checkpoint C-ASSUME; "
        "scenario ASSUME-STABLE. Observation: environment-side previous/current "
        "comparison of io_raddr_i, io_waddr_0 and io_wdata_0_addr at each "
        "accepted edge. Auxiliary self-check group, instantiated with "
        "capture=False; it never contributes DUT functional credit."
    ),
)


# ---------------------------------------------------------------------------
# Public registries and traceability.
# ---------------------------------------------------------------------------

FORMAL_GROUP_DEFS = (
    READ_GROUP,
    HOLD_GROUP,
    WRITE_GROUP,
    BYPASS_GROUP,
    RESET_GROUP,
    CONFIG_GROUP,
    IFACE_GROUP,
)

AUXILIARY_GROUP_DEFS = (ASSUME_STABILITY_GROUP,)


class CoverageGroupSpec:
    """Immutable traceability record for one formal coverage group."""

    __slots__ = (
        "behavior",
        "definition",
        "requirements",
        "checkpoints",
        "scenarios",
        "observation",
        "sampling",
        "goal",
    )

    def __init__(
        self,
        *,
        behavior: str,
        definition: CoverGroupDef,
        requirements: tuple[str, ...],
        checkpoints: tuple[str, ...],
        scenarios: tuple[str, ...],
        observation: str,
        sampling: str,
        goal: float = 100.0,
    ) -> None:
        self.behavior = behavior
        self.definition = definition
        self.requirements = requirements
        self.checkpoints = checkpoints
        self.scenarios = scenarios
        self.observation = observation
        self.sampling = sampling
        self.goal = goal


GROUP_TRACEABILITY = {
    spec.definition.name: spec
    for spec in (
        CoverageGroupSpec(
            behavior="G-READ",
            definition=READ_GROUP,
            requirements=("R-READ-ACCEPT", "R-READ-DATA"),
            checkpoints=("C-READ-ACCEPT", "C-READ"),
            scenarios=(
                "RD-ACCEPT-INTERLEAVE",
                "RD-DATA-ALL-PORTS",
                "RD-DATA-CONSEC",
                "RD-DATA-REPEAT",
                "RD-DATA-PATTERNS",
            ),
            observation=(
                "io_ren_0..16, io_raddr_0..16 at the sampled rising edge and "
                "io_rdata_0..16_addr[49:0] in the following combinational cycle"
            ),
            sampling=(
                "monitor snapshot at each sampled rising edge; sample per read "
                "port after the independent request history records the accept"
            ),
        ),
        CoverageGroupSpec(
            behavior="G-HOLD",
            definition=HOLD_GROUP,
            requirements=("R-READ-HOLD",),
            checkpoints=("C-HOLD", "C-BYPASS-HOLD"),
            scenarios=("HOLD-MULTI-CYCLE", "HOLD-OTHER-WRITE", "HOLD-REISSUE", "BYP-HOLD"),
            observation=(
                "io_ren_i==0 cycles, monitor-held registered address and "
                "io_rdata_i_addr[49:0]"
            ),
            sampling=(
                "monitor snapshot while the registered address is held; the "
                "hold window length and write activity come from monitor history"
            ),
        ),
        CoverageGroupSpec(
            behavior="G-WRITE",
            definition=WRITE_GROUP,
            requirements=("R-WRITE-COMMIT", "R-WRITE-SINGLE-BANK"),
            checkpoints=("C-WRITE", "C-WRITE-SINGLE-BANK"),
            scenarios=("WR-COMMIT", "WR-BACK-TO-BACK", "WR-SINGLE-BANK"),
            observation=(
                "io_wen_0, io_waddr_0, io_wdata_0_addr at the accept edge; "
                "commit and bank isolation observed through later "
                "io_rdata_i_addr reads"
            ),
            sampling=(
                "monitor snapshot at each sampled rising edge plus the accepted "
                "write history for the effective window and commit phase"
            ),
        ),
        CoverageGroupSpec(
            behavior="G-BYPASS",
            definition=BYPASS_GROUP,
            requirements=("R-BYPASS-SAME", "R-BYPASS-HOLD", "R-BYPASS-CROSS-NEG"),
            checkpoints=("C-BYPASS", "C-BYPASS-HOLD", "C-BYPASS-CROSS"),
            scenarios=(
                "BYP-SAME",
                "BYP-SAME-MULTIPORT",
                "BYP-HOLD",
                "BYP-CROSS-BANK",
                "BYP-CROSS-ENTRY",
            ),
            observation=(
                "io_waddr_0/io_wdata_0_addr in the effective write window, "
                "monitor-registered read addresses and io_rdata_i_addr[49:0] of "
                "each read port"
            ),
            sampling=(
                "monitor snapshot during the delayed write-enable window; the "
                "address relation is computed from exported inputs and monitor "
                "history, never from internal comparators"
            ),
        ),
        CoverageGroupSpec(
            behavior="G-RESET",
            definition=RESET_GROUP,
            requirements=("R-RESET-WEN", "R-RESET-PRESERVE", "R-RESET-UNDEF"),
            checkpoints=("C-RESET", "C-RESET-PRESERVE", "C-RESET-UNDEF"),
            scenarios=("RST-INFLIGHT", "RST-NO-INFLIGHT", "RST-PRESERVE", "RST-UNDEF"),
            observation=(
                "reset input, accepted-write history before/at reset and "
                "io_rdata_i_addr[49:0] of known addresses during and after reset"
            ),
            sampling=(
                "monitor snapshot while reset is high and after its release; "
                "RST-UNDEF values are recorded without a correctness bin because "
                "the open item has no independent oracle"
            ),
        ),
        CoverageGroupSpec(
            behavior="G-CONFIG",
            definition=CONFIG_GROUP,
            requirements=("R-CONFIG-GEOMETRY",),
            checkpoints=("C-CONFIG",),
            scenarios=("CFG-BOUNDARY", "CFG-BANK-UNIQUE", "CFG-SWEEP"),
            observation=(
                "io_waddr_0 for writes, io_raddr_i for reads and "
                "io_rdata_i_addr[49:0] for the returned 50-bit value"
            ),
            sampling=(
                "monitor snapshot for every accepted write address and every "
                "accepted read address; the 64 address bins are the fixed "
                "6-bit geometry, not a configuration port"
            ),
        ),
        CoverageGroupSpec(
            behavior="G-IFACE",
            definition=IFACE_GROUP,
            requirements=("R-IFACE-NO-BACKPRESSURE",),
            checkpoints=("C-IFACE",),
            scenarios=("IFACE-CONSEC", "IFACE-CONCURRENT"),
            observation=(
                "io_ren_0..16 and io_wen_0 per cycle, valid io_raddr_i/"
                "io_waddr_0/io_wdata_0_addr and the following-cycle read data"
            ),
            sampling=(
                "monitor snapshot every sampled rising edge; no ready/valid/"
                "busy signal is driven or observed because the DUT exports none"
            ),
        ),
    )
}

assert set(GROUP_TRACEABILITY) == {definition.name for definition in FORMAL_GROUP_DEFS}
assert len(FORMAL_GROUP_DEFS) == 7
assert len(AUXILIARY_GROUP_DEFS) == 1

# ---------------------------------------------------------------------------
# Checkpoint registry.
#
# The exact checkpoint ids below are also consumed by the workflow's batch
# coverage checker, which intersects the ids declared in the design spec with
# the literal strings present in this coverage module.  Keep them exact.
# ---------------------------------------------------------------------------

CHECKPOINT_IDS = (
    "C-READ-ACCEPT",
    "C-READ",
    "C-HOLD",
    "C-WRITE",
    "C-WRITE-SINGLE-BANK",
    "C-BYPASS",
    "C-BYPASS-HOLD",
    "C-BYPASS-CROSS",
    "C-RESET",
    "C-RESET-PRESERVE",
    "C-RESET-UNDEF",
    "C-CONFIG",
    "C-ASSUME",
    "C-IFACE",
)

# Per-checkpoint traceability from the design checkpoint to the coverage group,
# cover points and the concrete sampling entry that the monitor will call.
# The comparator states where the independent expected value is produced; the
# coverage model only classifies the observed behaviour and never decides
# pass/fail.
COVERAGE_CHECKS = {
    "C-READ-ACCEPT": {
        "requirement": "R-READ-ACCEPT",
        "group": "g_read",
        "points": ("accept_state", "port"),
        "sampling_entry": "FunctionalCoverage.sample_read_cycle",
        "observation": "io_ren_i, io_raddr_i sampled at the rising edge",
        "comparator": "checker compares the monitor request history with the next-cycle io_rdata_i_addr",
    },
    "C-READ": {
        "requirement": "R-READ-DATA",
        "group": "g_read",
        "points": ("port", "bank", "entry_class", "data_pattern"),
        "sampling_entry": "FunctionalCoverage.sample_read_cycle",
        "observation": "io_rdata_i_addr[49:0] of the registered port in the following cycle",
        "comparator": "independent storage model value for the registered address",
    },
    "C-HOLD": {
        "requirement": "R-READ-HOLD",
        "group": "g_hold",
        "points": ("hold_state", "window", "write_activity"),
        "sampling_entry": "FunctionalCoverage.sample_hold_cycle",
        "observation": "io_ren_i==0 cycles, monitor-held address and io_rdata_i_addr",
        "comparator": "storage model value of the held address every hold cycle",
    },
    "C-WRITE": {
        "requirement": "R-WRITE-COMMIT",
        "group": "g_write",
        "points": ("phase", "order", "back_to_back"),
        "sampling_entry": "FunctionalCoverage.sample_write_cycle",
        "observation": "io_wen_0, io_waddr_0, io_wdata_0_addr at accept and the effective cycle",
        "comparator": "event-sequence model for the bypass value and the later read value",
    },
    "C-WRITE-SINGLE-BANK": {
        "requirement": "R-WRITE-SINGLE-BANK",
        "group": "g_write",
        "points": ("target_bank",),
        "sampling_entry": "FunctionalCoverage.sample_write_cycle",
        "observation": "bank[5:4] of io_waddr_0 and the other banks' read values",
        "comparator": "address-to-bank mapping model and the other banks' staged patterns",
    },
    "C-BYPASS": {
        "requirement": "R-BYPASS-SAME",
        "group": "g_bypass",
        "points": ("hit", "relation", "ren_state"),
        "sampling_entry": "FunctionalCoverage.sample_bypass_cycle",
        "observation": "effective write address/data and the registered read address per port",
        "comparator": "io_wdata_0_addr equality for a same-address hit, model value otherwise",
    },
    "C-BYPASS-HOLD": {
        "requirement": "R-BYPASS-HOLD",
        "group": "g_bypass",
        "points": ("hit", "relation", "ren_state"),
        "sampling_entry": "FunctionalCoverage.sample_bypass_cycle",
        "observation": "holding port's io_rdata_i_addr during the effective write cycle",
        "comparator": "io_wdata_0_addr equality while io_ren_i is low",
    },
    "C-BYPASS-CROSS": {
        "requirement": "R-BYPASS-CROSS-NEG",
        "group": "g_bypass",
        "points": ("relation",),
        "sampling_entry": "FunctionalCoverage.sample_bypass_cycle",
        "observation": "cross-bank and same-bank-different-entry read ports",
        "comparator": "storage model old value; the output must not equal io_wdata_0_addr",
    },
    "C-RESET": {
        "requirement": "R-RESET-WEN",
        "group": "g_reset",
        "points": ("phase", "inflight", "followup"),
        "sampling_entry": "FunctionalCoverage.sample_reset_cycle",
        "observation": "reset input, accepted-write history and target-address reads",
        "comparator": "in-flight write must be dropped; the release read follows the normal sequence",
    },
    "C-RESET-PRESERVE": {
        "requirement": "R-RESET-PRESERVE",
        "group": "g_reset",
        "points": ("phase", "followup"),
        "sampling_entry": "FunctionalCoverage.sample_reset_cycle",
        "observation": "known addresses read during and after reset",
        "comparator": "pre-reset environment snapshot of the written values",
    },
    "C-RESET-UNDEF": {
        "requirement": "R-RESET-UNDEF",
        "group": "g_reset",
        "points": (),
        "sampling_entry": "FunctionalCoverage.sample_reset_cycle",
        "observation": "value read from an unwritten/post-reset address is recorded only",
        "comparator": "none: the open item has no independent oracle; no pass/fail bin exists",
    },
    "C-CONFIG": {
        "requirement": "R-CONFIG-GEOMETRY",
        "group": "g_config",
        "points": ("address", "bank", "entry", "boundary", "data_pattern"),
        "sampling_entry": "FunctionalCoverage.sample_config",
        "observation": "accepted io_waddr_0 / io_raddr_i and io_rdata_i_addr[49:0]",
        "comparator": "address-to-(bank, entry) map and the per-address staged pattern",
    },
    "C-ASSUME": {
        "requirement": "R-ASSUME-STABLE",
        "group": "g_assume_stable",
        "points": ("stability", "field"),
        "sampling_entry": "FunctionalCoverage.sample_stability",
        "observation": "environment-side previous/current input comparison at each accepted edge",
        "comparator": "stimulus assertion; a violation is an environment issue, not a DUT failure",
    },
    "C-IFACE": {
        "requirement": "R-IFACE-NO-BACKPRESSURE",
        "group": "g_iface",
        "points": ("read_active", "write_active", "concurrent", "consecutive_reads"),
        "sampling_entry": "FunctionalCoverage.sample_iface",
        "observation": "io_ren_0..16, io_wen_0 per cycle and the following-cycle read data",
        "comparator": "request history per accepted edge; the port list proves no ready/valid/busy",
    },
}

assert tuple(COVERAGE_CHECKS) == CHECKPOINT_IDS
assert set(GROUP_TRACEABILITY) == {definition.name for definition in FORMAL_GROUP_DEFS}


# ---------------------------------------------------------------------------
# Derived classification helpers used by the sampling entries.
# ---------------------------------------------------------------------------


def _entry_class_value(address: int) -> int:
    """Map a bank-local entry to the {0, 15, other} cover-point value."""

    entry = entry_of(address)
    if entry == 0:
        return 0
    if entry == 15:
        return 15
    # Any value other than 0/15 lands in the Bin.default() catch-all.
    return 7


def _hold_window_class(cycles: int) -> int:
    """Classify a continuous hold window: 1, 2..4, 5+ cycles."""

    cycles = int(cycles)
    if cycles <= 1:
        return 1
    if cycles <= 4:
        return 2
    return 3


def _consecutive_read_class(cycles: int) -> int:
    """Classify a run of consecutive read-accept cycles."""

    cycles = int(cycles)
    if cycles <= 1:
        return 1
    if cycles <= 4:
        return 2
    if cycles <= 8:
        return 3
    return 4


def _address_relation(read_address: int, write_address: int) -> int:
    """Classify the full 6-bit address relation of a read/write pair."""

    same_bank = bank_of(read_address) == bank_of(write_address)
    same_entry = entry_of(read_address) == entry_of(write_address)
    if same_bank and same_entry:
        return 0  # same_bank_same_entry
    if same_entry:
        return 1  # same_low_cross_bank
    if same_bank:
        return 2  # same_bank_diff_entry
    return 3  # unrelated


# ---------------------------------------------------------------------------
# Real transaction-level sampling entry.
#
# The environment monitor owns the DUT pins: it reads the exported
# io_ren_i/io_raddr_i/io_rdata_i_addr and io_wen_0/io_waddr_0/io_wdata_0_addr
# values plus reset.  It then calls the matching method below with the actual
# sampled values.  Every method forwards a classification payload to the
# Toffee group's sample entry; the independent comparison stays in the
# checker.  No method reads a DUT-internal register or a test-API name.
# ---------------------------------------------------------------------------


class FunctionalCoverage:
    """Sampling hub fed by the environment monitor from exported DUT ports."""

    def __init__(self, *, run_id=None, run_metadata=None):
        self.groups = {
            definition.name: definition.instantiate(
                f"{definition.name}.functional",
                run_id=run_id,
                run_metadata=run_metadata,
                capture=True,
            )
            for definition in FORMAL_GROUP_DEFS
        }
        # The assumption group is a local self-check only.  capture=False keeps
        # it out of the official functional coverage JSON.
        self.auxiliary = {
            definition.name: definition.instantiate(
                f"{definition.name}.selfcheck",
                run_id=run_id,
                run_metadata=run_metadata,
                capture=False,
            )
            for definition in AUXILIARY_GROUP_DEFS
        }

    def sample_read_cycle(self, *, port, ren, raddr, rdata, registered_addr=None):
        """Classify one read port at a sampled rising edge and its data cycle.

        registered_addr is the monitor's held address for the port; when ren is
        high the accepted raddr becomes the registered address.
        """

        address = int(raddr) if ren else int(registered_addr if registered_addr is not None else raddr)
        self.groups["g_read"].sample(
            {
                "accept_state": 1 if ren else 0,
                "port": int(port),
                "bank": bank_of(address),
                "entry_class": _entry_class_value(address),
                # Pass the raw 50-bit payload so the numeric Bin.values bins
                # (zero / all_ones / alt_a5a5 / bit49_only) actually match; the
                # default bin then holds every other pattern.
                "data_pattern": int(rdata) & DATA_MASK,
            }
        )

    def sample_hold_cycle(self, *, hold_cycles, reissued, write_activity):
        """Classify one cycle of a read-hold window."""

        self.groups["g_hold"].sample(
            {
                "hold_state": 1 if reissued else 0,
                "window": _hold_window_class(hold_cycles),
                "write_activity": int(write_activity),
            }
        )

    def sample_write_cycle(self, *, phase, address, first_write, back_to_back):
        """Classify a write accept / effective / quiet cycle.

        phase is 0 quiet, 1 accept and 2 effective (delayed write enable).
        """

        self.groups["g_write"].sample(
            {
                "phase": int(phase),
                "target_bank": bank_of(address),
                "order": 0 if first_write else 1,
                "back_to_back": 1 if back_to_back else 0,
            }
        )

    def sample_bypass_cycle(self, *, read_address, write_address, ren):
        """Classify one read port during the effective write cycle."""

        hit = int(int(read_address) == int(write_address))
        self.groups["g_bypass"].sample(
            {
                "hit": hit,
                "relation": _address_relation(read_address, write_address),
                "ren_state": 1 if ren else 0,
            }
        )

    def sample_reset_cycle(self, *, reset_high, inflight, followup):
        """Classify a reset-high or post-release observation.

        followup is 0 none, 1 read-after-release and 2 write-after-release.
        """

        self.groups["g_reset"].sample(
            {
                "phase": 1 if reset_high else 0,
                "inflight": 1 if inflight else 0,
                "followup": int(followup),
            }
        )

    def sample_config(self, *, address, data):
        """Classify an observed address identity and the returned payload."""

        address = int(address) & 0x3F
        self.groups["g_config"].sample(
            {
                "address": address,
                "bank": bank_of(address),
                "entry": entry_of(address),
                "boundary": address,
                "data_pattern": int(data) & DATA_MASK,
            }
        )

    def sample_iface(self, *, read_active, write_active, consecutive_reads):
        """Classify the per-cycle interface activity."""

        read_active = bool(read_active)
        write_active = bool(write_active)
        self.groups["g_iface"].sample(
            {
                "read_active": 1 if read_active else 0,
                "write_active": 1 if write_active else 0,
                "concurrent": 1 if (read_active and write_active) else 0,
                "consecutive_reads": _consecutive_read_class(consecutive_reads),
            }
        )

    def sample_stability(self, *, stable, field):
        """Record a stimulus-side stability observation (auxiliary group)."""

        stable = bool(stable)
        self.auxiliary["g_assume_stable"].sample(
            {
                "stability": 1 if stable else 0,
                "field": int(field),
            }
        )
        return stable

    def sample_cycle(self, snapshot):
        """Dispatch one monitor snapshot to the applicable groups.

        snapshot is a mapping assembled by the environment monitor from
        exported ports.  A missing key means the behaviour did not occur in
        that cycle, so its group is not sampled for that cycle.
        """

        if "read" in snapshot:
            self.sample_read_cycle(**snapshot["read"])
        if "hold" in snapshot:
            self.sample_hold_cycle(**snapshot["hold"])
        if "write" in snapshot:
            self.sample_write_cycle(**snapshot["write"])
        if "bypass" in snapshot:
            self.sample_bypass_cycle(**snapshot["bypass"])
        if "reset" in snapshot:
            self.sample_reset_cycle(**snapshot["reset"])
        if "config" in snapshot:
            self.sample_config(**snapshot["config"])
        if "iface" in snapshot:
            self.sample_iface(**snapshot["iface"])
        if "stability" in snapshot:
            self.sample_stability(**snapshot["stability"])


def build_functional_coverage(*, run_id=None, run_metadata=None):
    """Create the sampling hub the environment monitor registers and drives."""

    return FunctionalCoverage(run_id=run_id, run_metadata=run_metadata)
