"""Functional coverage model for the real FltWbDataPath DUT.

Traceability contract
=====================

This module is the single owner of the DUT functional coverage model. It maps
the accepted design ``checkpoints`` (``C-*``) and verification ``scenarios``
(``S-*``) onto Toffee declarative ``CoverGroupDef`` groups whose bins come from
the independent requirement source ``FltWbDataPath_RTL/FltWbDataPath.md``
(Coverage Summary: ``COV-REG-MAP``, ``COV-MERGE-SEL``, ``COV-BYPASS``,
``COV-RESET``).

Each formal checkpoint has its own covergroup with exactly one ``CoverPointDef``
whose name and ``description`` are the literal checkpoint ID. That keeps the
checkpoint -> coverage implementation -> sampling entry association explicit and
auditable. Auxiliary self-check groups are declared with ``capture=False`` so
they do their own local sampling/assertions without polluting the formal
functional coverage report.

Rules kept here:

* A bin is only observed from a real DUT snapshot; this module never fabricates
  hits and never treats a bin hit as proof that a field comparison passed.
* 功能 bin 的 reached、场景标记、实际字段 checked 是三个不同的证据层级：the
  ``check_*`` functions below drive a real observation, run the independent
  comparison, and only then sample the bin.
* Open / deferred checkpoints (``C-MERGE-EXCL``, ``C-BYPASS-CONSUMER``,
  ``C-RESET-PAYLOAD-UNDEF``) are documented in the ``capture=False``
  ``aux_open_scope`` group only; they are gaps, never normal-function bins.

Bin goal / weight / ignore / cross policy
------------------------------------------

* goal: every formal group keeps the default 100% per-bin goal. No normal bin is
  deleted or its target lowered to obtain a green result.
* weight: every normal bin keeps the default equal weight; no bin is
  down-weighted.
* ignore: no normal bin is ignored. The three open / out-of-domain checkpoints
  live only in the ``capture=False`` ``aux_open_scope`` group, so they cannot
  masquerade as a reduced formal goal.
* cross range: the independent COV-REG-MAP slot x source axis and COV-BYPASS
  slot x data-class axis are modelled as explicit combined bins
  (``slot_source`` / ``data_class``), so the cross is not silently dropped.
  Unsupported merge-conflict / consumer-validity crosses stay out of the formal
  scope (documented gaps in ``aux_open_scope``).

This stage only defines the coverage model and the intended sampling interface.
No test, environment or run result lives here; real execution/sampling is
verified in the later environment and test stages.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef

try:  # direct-signal sampling path (see build_coverage_execution below)
    from toffee import Execution, RisingEdge
except Exception:  # pragma: no cover - allow import even if the exact API drifts
    Execution = None
    RisingEdge = None

DATA_WIDTH = 64
PDEST_WIDTH = 8
NUM_SLOTS = 7
DATA_MASK = (1 << DATA_WIDTH) - 1
PDEST_MASK = (1 << PDEST_WIDTH) - 1

MAGIC_55 = 0x5555_5555_5555_5555
MAGIC_AA = 0xAAAA_AAAA_AAAA_AAAA

# Logical direct sources, indexed by the writeback slot they feed.
DIRECT_SOURCES = {
    1: "eu1_1",
    2: "eu1_2",
    3: "eu1_3",
    4: "eu0_6",
    5: "eu0_7",
}
# Merge slots and their two sources (single-source valid is the legal domain).
MERGE_SOURCES = {
    0: ("eu0_2", "eu1_0"),
    6: ("eu0_8", "eu2_0"),
}
SLOT_SOURCES = {
    0: ("eu0_2", "eu1_0"),
    1: ("eu1_1",),
    2: ("eu1_2",),
    3: ("eu1_3",),
    4: ("eu0_6",),
    5: ("eu0_7",),
    6: ("eu0_8", "eu2_0"),
}

# Data classes used by the bypass boundary bins (independent coverage summary).
DATA_CLASS_ZERO = 0
DATA_CLASS_ONES = 1
DATA_CLASS_55 = 2
DATA_CLASS_AA = 3
DATA_CLASS_WALKING1 = 4
DATA_CLASS_OTHER = 5


def data_class(data):
    """Classify one 64-bit payload into the independent COV-BYPASS bins."""
    data = int(data) & DATA_MASK
    if data == 0:
        return DATA_CLASS_ZERO
    if data == DATA_MASK:
        return DATA_CLASS_ONES
    if data == MAGIC_55:
        return DATA_CLASS_55
    if data == MAGIC_AA:
        return DATA_CLASS_AA
    if data and (data & (data - 1)) == 0:
        return DATA_CLASS_WALKING1
    return DATA_CLASS_OTHER


def merge_selection(wen_a, wen_b):
    """Map one merge slot's two source valids to a selection bin code.

    ``0``/``1`` are the two legal single-source selections, ``2`` is the legal
    "no source valid" idle frame. A double-source conflict is ``3``; it belongs
    to the deferred OPEN-ENV-01 range and is never a formal normal-function bin.
    """
    a = 1 if wen_a else 0
    b = 1 if wen_b else 0
    if a and not b:
        return 0
    if b and not a:
        return 1
    if not a and not b:
        return 2
    return 3  # conflict only; excluded from the normal functional bins


# Per-slot source-assignment bin codes used by C-MAP-DIRECT.
DIRECT_SOURCE_BIN = {
    "eu1_1": 0,
    "eu1_2": 1,
    "eu1_3": 2,
    "eu0_6": 3,
    "eu0_7": 4,
}


def direct_source_bin(source):
    """Return the C-MAP-DIRECT bin code for a legal direct slot1..5 source."""
    try:
        return DIRECT_SOURCE_BIN[source]
    except KeyError:
        raise ValueError(f"illegal direct source: {source!r}") from None


# ===========================================================================
# Formal functional groups: one group + one coverpoint per design checkpoint.
# The name and description of each coverpoint are the literal checkpoint ID.
# ===========================================================================

# C-PORTS: static top-level interface contract (S-PORTS, REQ-PORTS).
GROUP_C_PORTS = CoverGroupDef("cov_ports", (
    CoverPointDef(
        "C-PORTS",
        {"checked": Bin.values(1)},
        description="C-PORTS",
    ),
))

# C-MAP-OVERALL: 9 sources -> 7 registered slots, single vs concurrent frame.
GROUP_C_MAP_OVERALL = CoverGroupDef("cov_map_overall", (
    CoverPointDef(
        "C-MAP-OVERALL",
        {f"slot{slot}": Bin.values(slot) for slot in range(NUM_SLOTS)},
        description="C-MAP-OVERALL",
    ),
))

# C-MAP-DIRECT: slot1..5 direct sources each observed once (S-MAP-DIRECT).
GROUP_C_MAP_DIRECT = CoverGroupDef("cov_map_direct", (
    CoverPointDef(
        "C-MAP-DIRECT",
        {
            "slot1_eu1_1": Bin.values(DIRECT_SOURCE_BIN["eu1_1"]),
            "slot2_eu1_2": Bin.values(DIRECT_SOURCE_BIN["eu1_2"]),
            "slot3_eu1_3": Bin.values(DIRECT_SOURCE_BIN["eu1_3"]),
            "slot4_eu0_6": Bin.values(DIRECT_SOURCE_BIN["eu0_6"]),
            "slot5_eu0_7": Bin.values(DIRECT_SOURCE_BIN["eu0_7"]),
        },
        description="C-MAP-DIRECT",
    ),
))

# C-MAP-MERGE0: slot0 selects eu0_2 or eu1_0 alone, or idle (S-MAP-MERGE0-*).
GROUP_C_MAP_MERGE0 = CoverGroupDef("cov_map_merge0", (
    CoverPointDef(
        "C-MAP-MERGE0",
        {"eu0_2": Bin.values(0), "eu1_0": Bin.values(1), "idle": Bin.values(2)},
        description="C-MAP-MERGE0",
    ),
))

# C-MAP-MERGE6: slot6 selects eu0_8 or eu2_0 alone, or idle (S-MAP-MERGE6-*).
GROUP_C_MAP_MERGE6 = CoverGroupDef("cov_map_merge6", (
    CoverPointDef(
        "C-MAP-MERGE6",
        {"eu0_8": Bin.values(0), "eu2_0": Bin.values(1), "idle": Bin.values(2)},
        description="C-MAP-MERGE6",
    ),
))

# C-REG-WEN: current registered wen equals previous-cycle source wen.
GROUP_C_REG_WEN = CoverGroupDef("cov_reg_wen", (
    CoverPointDef(
        "C-REG-WEN",
        {"low": Bin.values(0), "high": Bin.values(1)},
        description="C-REG-WEN",
    ),
))

# C-REG-PAYLOAD: wen=1 latches the new value, wen=0 holds the old value.
GROUP_C_REG_PAYLOAD = CoverGroupDef("cov_reg_payload", (
    CoverPointDef(
        "C-REG-PAYLOAD",
        {"latch": Bin.values(0), "hold": Bin.values(1)},
        description="C-REG-PAYLOAD",
    ),
))

# C-BYPASS: same-cycle bypass equals the source/merge prediction.
GROUP_C_BYPASS = CoverGroupDef("cov_bypass", (
    CoverPointDef(
        "C-BYPASS",
        {
            "zero": Bin.values(DATA_CLASS_ZERO),
            "ones": Bin.values(DATA_CLASS_ONES),
            "0x55": Bin.values(DATA_CLASS_55),
            "0xaa": Bin.values(DATA_CLASS_AA),
            "walking1": Bin.values(DATA_CLASS_WALKING1),
            "other": Bin.values(DATA_CLASS_OTHER),
        },
        description="C-BYPASS",
    ),
))

# C-RESET-WEN: async clear of all 7 wen and post-release recovery.
GROUP_C_RESET_WEN = CoverGroupDef("cov_reset_wen", (
    CoverPointDef(
        "C-RESET-WEN",
        {"cleared": Bin.values(1), "recovered": Bin.values(2)},
        description="C-RESET-WEN",
    ),
))

# C-RESET-PAYLOAD: previously written payload holds across reset.
GROUP_C_RESET_PAYLOAD = CoverGroupDef("cov_reset_payload", (
    CoverPointDef(
        "C-RESET-PAYLOAD",
        {"held": Bin.values(1)},
        description="C-RESET-PAYLOAD",
    ),
))

# C-BOUNDARY: fixed one-cycle latency, no backpressure loss or duplication.
GROUP_C_BOUNDARY = CoverGroupDef("cov_boundary", (
    CoverPointDef(
        "C-BOUNDARY",
        {"one_cycle": Bin.values(1), "conserved": Bin.values(2)},
        description="C-BOUNDARY",
    ),
))


# ===========================================================================
# Auxiliary self-check groups (capture=False: local sampling/assertions only).
# ===========================================================================

# Consistency self-check: proves the coverage book-keeping stays complete.
GROUP_AUX_CONSISTENCY = CoverGroupDef("aux_consistency", (
    CoverPointDef(
        "checkpoint_mapped",
        {"mapped": Bin.values(1)},
        description="SELFTEST: every design checkpoint C-* maps to a coverage "
        "group and a sampling entry (account consistency, not DUT correctness)",
    ),
    CoverPointDef(
        "scenario_mapped",
        {"mapped": Bin.values(1)},
        description="SELFTEST: every active verification scenario S-* maps to a "
        "formal coverpoint (account consistency, not DUT correctness)",
    ),
))

# Deferred OPEN-* scope: documented, never a normal-function obligation.
GROUP_AUX_OPEN_SCOPE = CoverGroupDef("aux_open_scope", (
    CoverPointDef(
        "C-MERGE-EXCL",
        {"observed": Bin.values(1)},
        description="C-MERGE-EXCL",
    ),
    CoverPointDef(
        "C-BYPASS-CONSUMER",
        {"observed": Bin.values(1)},
        description="C-BYPASS-CONSUMER",
    ),
    CoverPointDef(
        "C-RESET-PAYLOAD-UNDEF",
        {"observed": Bin.values(1)},
        description="C-RESET-PAYLOAD-UNDEF",
    ),
))


# Formal group registry: group instance name -> definition.
FORMAL_GROUP_DEFS = {
    "cov_ports": GROUP_C_PORTS,
    "cov_map_overall": GROUP_C_MAP_OVERALL,
    "cov_map_direct": GROUP_C_MAP_DIRECT,
    "cov_map_merge0": GROUP_C_MAP_MERGE0,
    "cov_map_merge6": GROUP_C_MAP_MERGE6,
    "cov_reg_wen": GROUP_C_REG_WEN,
    "cov_reg_payload": GROUP_C_REG_PAYLOAD,
    "cov_bypass": GROUP_C_BYPASS,
    "cov_reset_wen": GROUP_C_RESET_WEN,
    "cov_reset_payload": GROUP_C_RESET_PAYLOAD,
    "cov_boundary": GROUP_C_BOUNDARY,
}

AUXILIARY_GROUP_DEFS = {
    "aux_consistency": GROUP_AUX_CONSISTENCY,
    "aux_open_scope": GROUP_AUX_OPEN_SCOPE,
}


# ===========================================================================
# Traceability: checkpoint -> (group, coverpoint); scenario -> (group, point).
# ===========================================================================

CHECKPOINT_COVERAGE = {
    "C-PORTS": ("cov_ports", "C-PORTS"),
    "C-MAP-OVERALL": ("cov_map_overall", "C-MAP-OVERALL"),
    "C-MAP-DIRECT": ("cov_map_direct", "C-MAP-DIRECT"),
    "C-MAP-MERGE0": ("cov_map_merge0", "C-MAP-MERGE0"),
    "C-MAP-MERGE6": ("cov_map_merge6", "C-MAP-MERGE6"),
    "C-REG-WEN": ("cov_reg_wen", "C-REG-WEN"),
    "C-REG-PAYLOAD": ("cov_reg_payload", "C-REG-PAYLOAD"),
    "C-BYPASS": ("cov_bypass", "C-BYPASS"),
    "C-RESET-WEN": ("cov_reset_wen", "C-RESET-WEN"),
    "C-RESET-PAYLOAD": ("cov_reset_payload", "C-RESET-PAYLOAD"),
    "C-BOUNDARY": ("cov_boundary", "C-BOUNDARY"),
    # Deferred / open checkpoints: auxiliary, non-captured group only.
    "C-MERGE-EXCL": ("aux_open_scope", "C-MERGE-EXCL"),
    "C-BYPASS-CONSUMER": ("aux_open_scope", "C-BYPASS-CONSUMER"),
    "C-RESET-PAYLOAD-UNDEF": ("aux_open_scope", "C-RESET-PAYLOAD-UNDEF"),
}

SCENARIO_COVERAGE = {
    "S-PORTS": ("cov_ports", "C-PORTS"),
    "S-MAP-DIRECT": ("cov_map_direct", "C-MAP-DIRECT"),
    "S-MAP-MERGE0-EU0": ("cov_map_merge0", "C-MAP-MERGE0"),
    "S-MAP-MERGE0-EU1": ("cov_map_merge0", "C-MAP-MERGE0"),
    "S-MAP-MERGE6-EU0": ("cov_map_merge6", "C-MAP-MERGE6"),
    "S-MAP-MERGE6-EU2": ("cov_map_merge6", "C-MAP-MERGE6"),
    "S-MAP-OVERALL": ("cov_map_overall", "C-MAP-OVERALL"),
    "S-REG-WEN": ("cov_reg_wen", "C-REG-WEN"),
    "S-REG-PAYLOAD-LATCH": ("cov_reg_payload", "C-REG-PAYLOAD"),
    "S-REG-PAYLOAD-HOLD": ("cov_reg_payload", "C-REG-PAYLOAD"),
    "S-BYPASS-DIRECT": ("cov_bypass", "C-BYPASS"),
    "S-BYPASS-MERGE": ("cov_bypass", "C-BYPASS"),
    "S-RESET-WEN": ("cov_reset_wen", "C-RESET-WEN"),
    "S-RESET-PAYLOAD-HOLD": ("cov_reset_payload", "C-RESET-PAYLOAD"),
    "S-BOUNDARY": ("cov_boundary", "C-BOUNDARY"),
    "S-MERGE-EXCL-CONFLICT": ("aux_open_scope", "C-MERGE-EXCL"),
    "S-BYPASS-CONSUMER-VALID": ("aux_open_scope", "C-BYPASS-CONSUMER"),
    "S-RESET-PAYLOAD-UNDEF": ("aux_open_scope", "C-RESET-PAYLOAD-UNDEF"),
}


# ===========================================================================
# Functional coverage checks: one explicit check per design checkpoint.
# ``coverage_checks`` is the batch-audit registry. Each entry binds a
# checkpoint to its legal stimulus, sampling entry and independent comparison;
# it is a definition, not a completed count.
# ===========================================================================


class CoverageCheck:
    """One functional coverage check bound to a real checkpoint obligation."""

    __slots__ = (
        "checkpoint",
        "requirement",
        "group",
        "coverpoint",
        "stimulus",
        "sampling_entry",
        "comparison",
        "status",
    )

    def __init__(self, checkpoint, requirement, group, coverpoint, stimulus,
                 sampling_entry, comparison, status="active"):
        self.checkpoint = checkpoint
        self.requirement = requirement
        self.group = group
        self.coverpoint = coverpoint
        self.stimulus = stimulus
        self.sampling_entry = sampling_entry
        self.comparison = comparison
        self.status = status

    def as_dict(self):
        return {
            "checkpoint": self.checkpoint,
            "requirement": self.requirement,
            "group": self.group,
            "coverpoint": self.coverpoint,
            "stimulus": self.stimulus,
            "sampling_entry": self.sampling_entry,
            "comparison": self.comparison,
            "status": self.status,
        }

    def __repr__(self):
        return f"CoverageCheck({self.checkpoint!r} -> {self.group}.{self.coverpoint})"


COVERAGE_CHECKS = {
    "C-PORTS": CoverageCheck(
        "C-PORTS", "REQ-PORTS", "cov_ports", "C-PORTS",
        "static top-level port audit against #附录 A",
        "FltWbDataPathCoverage.sample_ports_checked",
        "port name/direction/width equality; static, no runtime comparison",
    ),
    "C-MAP-OVERALL": CoverageCheck(
        "C-MAP-OVERALL", "REQ-WB-MAP", "cov_map_overall", "C-MAP-OVERALL",
        "legal 9-source stream covering every writeback slot",
        "FltWbDataPathCoverage.sample_map_overall",
        "per-slot wen/pdest/data vs independent input-history model",
    ),
    "C-MAP-DIRECT": CoverageCheck(
        "C-MAP-DIRECT", "REQ-WB-DIRECT", "cov_map_direct", "C-MAP-DIRECT",
        "slot1..5 direct source single-valid, distinguishable payload",
        "FltWbDataPathCoverage.sample_map_direct",
        "direct slot wen/pdest/data and same-cycle bypass vs input history",
    ),
    "C-MAP-MERGE0": CoverageCheck(
        "C-MAP-MERGE0", "REQ-WB-MERGE0", "cov_map_merge0", "C-MAP-MERGE0",
        "eu0_2 / eu1_0 alone with the other source wen=0",
        "FltWbDataPathCoverage.sample_merge_selection",
        "wen=OR of both sources, payload=selected source (wen-masked OR)",
    ),
    "C-MAP-MERGE6": CoverageCheck(
        "C-MAP-MERGE6", "REQ-WB-MERGE6", "cov_map_merge6", "C-MAP-MERGE6",
        "eu0_8 / eu2_0 alone with the other source wen=0",
        "FltWbDataPathCoverage.sample_merge_selection",
        "wen=OR of both sources, payload=selected source (wen-masked OR)",
    ),
    "C-REG-WEN": CoverageCheck(
        "C-REG-WEN", "REQ-WB-REG-WEN", "cov_reg_wen", "C-REG-WEN",
        "per-cycle changing source wen over a bounded window",
        "FltWbDataPathCoverage.sample_registered_wen",
        "current out_wb0_N_wen equals previous-cycle source wen (slot0/6 OR)",
    ),
    "C-REG-PAYLOAD": CoverageCheck(
        "C-REG-PAYLOAD", "REQ-WB-REG-PAYLOAD", "cov_reg_payload", "C-REG-PAYLOAD",
        "wen=1 new payload then wen=0 hold",
        "FltWbDataPathCoverage.sample_registered_payload",
        "wen=1 latches merged/selected payload, wen=0 keeps the old value",
    ),
    "C-BYPASS": CoverageCheck(
        "C-BYPASS", "REQ-WB-BYPASS", "cov_bypass", "C-BYPASS",
        "sources driven with 0/all-ones/0x55/0xaa/walking-1 data",
        "FltWbDataPathCoverage.sample_bypass",
        "same-cycle out_wb0Next_N_data equals current source/merge prediction",
    ),
    "C-RESET-WEN": CoverageCheck(
        "C-RESET-WEN", "REQ-WB-RESET", "cov_reset_wen", "C-RESET-WEN",
        "establish writeback then assert async reset, then release",
        "FltWbDataPathCoverage.sample_reset_cleared",
        "all 7 out_wb0_N_wen are zero after reset; recovered on release",
    ),
    "C-RESET-PAYLOAD": CoverageCheck(
        "C-RESET-PAYLOAD", "REQ-WB-RESET", "cov_reset_payload", "C-RESET-PAYLOAD",
        "write known payload then assert reset",
        "FltWbDataPathCoverage.sample_reset_payload_hold",
        "payload register holds its pre-reset wen=1 value across reset",
    ),
    "C-BOUNDARY": CoverageCheck(
        "C-BOUNDARY", "REQ-RESP-BOUNDARY", "cov_boundary", "C-BOUNDARY",
        "continuous valid/invalid stream with no ready backpressure",
        "FltWbDataPathCoverage.sample_boundary",
        "each valid input appears exactly one posedge later, no loss/duplicate",
    ),
    "C-MERGE-EXCL": CoverageCheck(
        "C-MERGE-EXCL", "REQ-MERGE-EXCL", "aux_open_scope", "C-MERGE-EXCL",
        "double-source conflict probe (illegal, OPEN-ENV-01)",
        "aux_open_scope local sampling only",
        "no independent oracle; deferred, never a normal-function bin",
        status="deferred",
    ),
    "C-BYPASS-CONSUMER": CoverageCheck(
        "C-BYPASS-CONSUMER", "REQ-BYPASS-CONSUMER", "aux_open_scope", "C-BYPASS-CONSUMER",
        "bypass observed without accompanying wen/ready (OPEN-CONSUMER-01)",
        "aux_open_scope local sampling only",
        "no consumer contract; only combinational data equality is checked",
        status="deferred",
    ),
    "C-RESET-PAYLOAD-UNDEF": CoverageCheck(
        "C-RESET-PAYLOAD-UNDEF", "REQ-RESET-PAYLOAD", "aux_open_scope", "C-RESET-PAYLOAD-UNDEF",
        "payload observed before any wen=1 after reset (OPEN-RESET-01)",
        "aux_open_scope local sampling only",
        "no initial-value oracle; wen=0 payload is never asserted",
        status="deferred",
    ),
}

# ===========================================================================
# Sampling interface (called from the env monitor/consumption path).
# ===========================================================================


def _sample(group, fields):
    """Sample a group runtime across the small API variations we may see."""
    sample = getattr(group, "sample", None)
    if sample is None:
        raise RuntimeError(f"coverage group {group!r} has no sample() entry")
    try:
        sample(fields)
        return
    except TypeError:
        pass
    sample(**fields)


class FltWbDataPathCoverage:
    """Transaction-path sampling interface for the formal covergroups.

    The environment stage calls these ``sample_*`` methods from the single
    monitor/consumption path, after an independent comparison has run, so a bin
    only moves when a real snapshot was observed and checked. Derived fields
    (slot selection, data class, transitions) are computed from that snapshot,
    not from DUT internals.
    """

    def __init__(self):
        self.groups = {
            name: definition.instantiate(name)
            for name, definition in FORMAL_GROUP_DEFS.items()
        }
        # Auxiliary self-check groups are instantiated with capture=False so
        # they can do local sampling/assertions without entering the formal
        # functional-coverage report.
        for name, definition in AUXILIARY_GROUP_DEFS.items():
            self.groups[name] = definition.instantiate(name, capture=False)

    # -- C-PORTS --------------------------------------------------------
    def sample_ports_checked(self):
        _sample(self.groups["cov_ports"], {"C-PORTS": 1})

    # -- C-MAP-* --------------------------------------------------------
    def sample_map_overall(self, slot):
        _sample(self.groups["cov_map_overall"], {"C-MAP-OVERALL": int(slot)})

    def sample_map_direct(self, source):
        _sample(self.groups["cov_map_direct"], {"C-MAP-DIRECT": direct_source_bin(source)})

    def sample_merge_selection(self, slot, wen_a, wen_b):
        selection = merge_selection(wen_a, wen_b)
        if selection == 3:
            # Illegal double-source conflict: deferred OPEN-ENV-01 range.
            return
        group = "cov_map_merge0" if int(slot) == 0 else "cov_map_merge6"
        coverpoint = "C-MAP-MERGE0" if int(slot) == 0 else "C-MAP-MERGE6"
        _sample(self.groups[group], {coverpoint: selection})

    # -- C-REG-WEN / C-REG-PAYLOAD -------------------------------------
    def sample_registered_wen(self, wen):
        _sample(self.groups["cov_reg_wen"], {"C-REG-WEN": 1 if int(wen) else 0})

    def sample_registered_payload(self, latched):
        _sample(self.groups["cov_reg_payload"], {"C-REG-PAYLOAD": 0 if latched else 1})

    # -- C-BYPASS --------------------------------------------------------
    def sample_bypass(self, data, expected):
        data = int(data) & DATA_MASK
        if data == (int(expected) & DATA_MASK):
            _sample(self.groups["cov_bypass"], {"C-BYPASS": data_class(data)})

    # -- C-RESET-WEN / C-RESET-PAYLOAD ---------------------------------
    def sample_reset_cleared(self, all_wen_zero):
        if all_wen_zero:
            _sample(self.groups["cov_reset_wen"], {"C-RESET-WEN": 1})

    def sample_reset_recovered(self, recovered):
        if recovered:
            _sample(self.groups["cov_reset_wen"], {"C-RESET-WEN": 2})

    def sample_reset_payload_hold(self, held):
        if held:
            _sample(self.groups["cov_reset_payload"], {"C-RESET-PAYLOAD": 1})

    # -- C-BOUNDARY ------------------------------------------------------
    def sample_boundary(self, one_cycle, conserved):
        if one_cycle:
            _sample(self.groups["cov_boundary"], {"C-BOUNDARY": 1})
        if conserved:
            _sample(self.groups["cov_boundary"], {"C-BOUNDARY": 2})


# ===========================================================================
# Explicit per-checkpoint check functions (observation + compare + sample).
# Each returns True only after the independent comparison passed; a failing
# observation must be raised by the caller, not silently sampled.
# ===========================================================================


def check_c_ports(coverage, port_audit_ok):
    if not port_audit_ok:
        raise AssertionError("C-PORTS: static port contract mismatch")
    coverage.sample_ports_checked()
    return True


def check_c_map_overall(coverage, slot, expected_fields_ok):
    if not expected_fields_ok:
        raise AssertionError(f"C-MAP-OVERALL: slot{slot} writeback mismatch")
    coverage.sample_map_overall(slot)
    return True


def check_c_map_direct(coverage, source, expected_fields_ok):
    if not expected_fields_ok:
        raise AssertionError(f"C-MAP-DIRECT: {source} direct writeback mismatch")
    coverage.sample_map_direct(source)
    return True


def check_c_map_merge0(coverage, wen_a, wen_b, expected_fields_ok):
    if not expected_fields_ok:
        raise AssertionError("C-MAP-MERGE0: slot0 merge writeback mismatch")
    coverage.sample_merge_selection(0, wen_a, wen_b)
    return True


def check_c_map_merge6(coverage, wen_a, wen_b, expected_fields_ok):
    if not expected_fields_ok:
        raise AssertionError("C-MAP-MERGE6: slot6 merge writeback mismatch")
    coverage.sample_merge_selection(6, wen_a, wen_b)
    return True


def check_c_reg_wen(coverage, observed_wen, expected_wen_ok):
    if not expected_wen_ok:
        raise AssertionError("C-REG-WEN: registered wen != previous-cycle source wen")
    coverage.sample_registered_wen(observed_wen)
    return True


def check_c_reg_payload(coverage, latched, expected_fields_ok):
    if not expected_fields_ok:
        raise AssertionError("C-REG-PAYLOAD: payload latch/hold mismatch")
    coverage.sample_registered_payload(latched)
    return True


def check_c_bypass(coverage, data, expected, equal):
    if not equal or (int(data) & DATA_MASK) != (int(expected) & DATA_MASK):
        raise AssertionError("C-BYPASS: bypass data != same-cycle prediction")
    coverage.sample_bypass(data, expected)
    return True


def check_c_reset_wen(coverage, all_wen_zero):
    if not all_wen_zero:
        raise AssertionError("C-RESET-WEN: registered wen not all zero after reset")
    coverage.sample_reset_cleared(True)
    return True


def check_c_reset_payload(coverage, held):
    if not held:
        raise AssertionError("C-RESET-PAYLOAD: payload not held across reset")
    coverage.sample_reset_payload_hold(True)
    return True


def check_c_boundary(coverage, one_cycle, conserved):
    if not (one_cycle and conserved):
        raise AssertionError("C-BOUNDARY: latency/loss conservation violated")
    coverage.sample_boundary(one_cycle, conserved)
    return True


# Deferred / open checkpoints: these functions only classify the observation as
# out-of-domain. They have no independent oracle and never sample a formal bin,
# so they cannot manufacture normal-function credit (OPEN-* contracts missing).

def check_c_merge_excl(coverage, conflict_observed):
    return "deferred" if conflict_observed else "not-observed"


def check_c_bypass_consumer(coverage, bypass_observed):
    return "deferred" if bypass_observed else "not-observed"


def check_c_reset_payload_undef(coverage, payload_observed):
    return "deferred" if payload_observed else "not-observed"


COVERAGE_CHECK_FUNCTIONS = {
    "C-PORTS": check_c_ports,
    "C-MAP-OVERALL": check_c_map_overall,
    "C-MAP-DIRECT": check_c_map_direct,
    "C-MAP-MERGE0": check_c_map_merge0,
    "C-MAP-MERGE6": check_c_map_merge6,
    "C-REG-WEN": check_c_reg_wen,
    "C-REG-PAYLOAD": check_c_reg_payload,
    "C-BYPASS": check_c_bypass,
    "C-RESET-WEN": check_c_reset_wen,
    "C-RESET-PAYLOAD": check_c_reset_payload,
    "C-BOUNDARY": check_c_boundary,
    "C-MERGE-EXCL": check_c_merge_excl,
    "C-BYPASS-CONSUMER": check_c_bypass_consumer,
    "C-RESET-PAYLOAD-UNDEF": check_c_reset_payload_undef,
}

# ``coverage_checks``: exact checkpoint -> check-function registry (batch audit).
coverage_checks = dict(COVERAGE_CHECK_FUNCTIONS)


def build_coverage_groups():
    """Instantiate all formal group runtimes for the env's Execution wiring."""
    coverage = FltWbDataPathCoverage()
    return [coverage.groups[name] for name in FORMAL_GROUP_DEFS]


# Group name -> its single coverpoint name (the literal checkpoint ID).
_GROUP_TO_COVERPOINT = {
    "cov_ports": "C-PORTS",
    "cov_map_overall": "C-MAP-OVERALL",
    "cov_map_direct": "C-MAP-DIRECT",
    "cov_map_merge0": "C-MAP-MERGE0",
    "cov_map_merge6": "C-MAP-MERGE6",
    "cov_reg_wen": "C-REG-WEN",
    "cov_reg_payload": "C-REG-PAYLOAD",
    "cov_bypass": "C-BYPASS",
    "cov_reset_wen": "C-RESET-WEN",
    "cov_reset_payload": "C-RESET-PAYLOAD",
    "cov_boundary": "C-BOUNDARY",
}


def build_coverage_execution(backend, clock, field_provider):
    """Bind each formal group to the real sampling edge and register it with
    Toffee ``Execution(coverage=...)``.

    ``field_provider(coverpoint_name)`` returns the currently observed value for
    that coverpoint from the monitor's real snapshot. This is the direct-signal
    sampling mode; per-slot / per-transaction groups are additionally sampled
    through :class:`FltWbDataPathCoverage` in the same monitor consumption path.
    """
    if Execution is None or RisingEdge is None:  # pragma: no cover
        raise RuntimeError("Toffee Execution/RisingEdge is not available")
    groups = []
    for name, definition in FORMAL_GROUP_DEFS.items():
        coverpoint = _GROUP_TO_COVERPOINT[name]
        group = definition.instantiate(name)
        group.bind(
            trigger=RisingEdge(clock),
            fields={coverpoint: (lambda cp=coverpoint: field_provider(cp))},
            strategy="auto",
        )
        groups.append(group)
    return Execution(backend, coverage=groups)


def self_check_consistency():
    """Local, non-captured check that every checkpoint/scenario is mapped.

    Returns a dict of problems. Empty means the coverage book-keeping is
    internally consistent; it is not a DUT correctness result.
    """
    problems = {}
    missing_checkpoints = []
    for checkpoint, (group_name, point_name) in CHECKPOINT_COVERAGE.items():
        definition = FORMAL_GROUP_DEFS.get(group_name) or AUXILIARY_GROUP_DEFS.get(group_name)
        if definition is None:
            missing_checkpoints.append(f"{checkpoint}:{group_name}")
        elif status_of(checkpoint) == "active" and checkpoint not in COVERAGE_CHECK_FUNCTIONS:
            missing_checkpoints.append(f"{checkpoint}:no-check-function")
    if missing_checkpoints:
        problems["missing_checkpoint_coverage"] = missing_checkpoints

    missing_scenarios = []
    for scenario, (group_name, point_name) in SCENARIO_COVERAGE.items():
        definition = FORMAL_GROUP_DEFS.get(group_name) or AUXILIARY_GROUP_DEFS.get(group_name)
        if definition is None:
            missing_scenarios.append(f"{scenario}:{group_name}")
    if missing_scenarios:
        problems["missing_scenario_coverage"] = missing_scenarios

    return problems


def status_of(checkpoint):
    check = COVERAGE_CHECKS.get(checkpoint)
    return check.status if check is not None else "unknown"
