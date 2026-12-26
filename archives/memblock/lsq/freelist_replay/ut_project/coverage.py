"""Functional coverage model for BitMapFreeList_2 (real RTL DUT).

Stage 7.1 creates the formal functional cover groups and cover points.  Every
cover point carries its requirement, checkpoint and scenario IDs in its
description so that coverage definitions remain traceable to the design and
verification specifications:

- ut_project/docs/spec/design/BitMapFreeList_2.md
- ut_project/docs/spec/verification/BitMapFreeList_2.md

Observation contract
--------------------
Formal groups model legal, observable behaviour only.  The environment or
monitor must capture the real pre-edge inputs and io_allocateSlot_0..2 valid
prefix, update the independent ledger, compare against the DUT, and then call
sample_group(group, ...) on the same consumption path.  Do not read DUT
internal registers as an oracle and do not sample illegal inputs as coverage
credit.

The auxiliary cg_selftest group is declared with capture=False so its local
sampling/assertions stay isolated from the formal functional coverage JSON.

Deferred/out-of-domain handling
-------------------------------
G-RECOVERY (FL-RETURN, FL-CONGESTION, FL-ORDER) and G-CONFIG (FL-PARAM-IF)
remain gap/open because the reference document and the generated RTL /
FreeList.scala conflict and no independent registered specification exists.
No fake bins are created for those items.  S-CAP-OBS-GAP cannot be sampled
because the actual SV has no canAllocate/empty/validCount ports.  Illegal or
out-of-domain cases are recorded as metadata only and never as legal bins.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


def _cover_group(name, points, *, description=None, capture=None):
    """Build a CoverGroupDef across supported Toffee constructor signatures."""
    kwargs = {}
    if description is not None:
        kwargs["description"] = description
    if capture is not None:
        kwargs["capture"] = capture
    try:
        return CoverGroupDef(name, points, **kwargs)
    except TypeError:
        if "capture" in kwargs:
            kwargs.pop("capture")
            try:
                return CoverGroupDef(name, points, **kwargs)
            except TypeError:
                pass
        if "description" in kwargs:
            kwargs.pop("description")
            return CoverGroupDef(name, points)
        raise


def _instantiate(group_def, name, *, capture=None):
    """Instantiate a group, forwarding capture=False when the runtime supports it."""
    if capture is None:
        return group_def.instantiate(name)
    try:
        return group_def.instantiate(name, capture=capture)
    except TypeError:
        return group_def.instantiate(name)


# ---------------------------------------------------------------------------
# G-RESET / FL-RESET / C-RESET / S-RESET-INIT, S-RESET-ACTIVE
# ---------------------------------------------------------------------------

CG_RESET = _cover_group(
    "cg_reset",
    (
        CoverPointDef(
            "reset_context",
            {
                "power_on_initial": Bin.values(0),
                "active_full_window": Bin.values(1),
                "active_partial_window": Bin.values(2),
                "active_with_held_slots": Bin.values(3),
            },
            description=(
                "FL-RESET / C-RESET / S-RESET-INIT,S-RESET-ACTIVE; "
                "real reset context from input history and independent ledger"
            ),
        ),
        CoverPointDef(
            "pre_window_phase",
            {
                "empty": Bin.values(0),
                "partial": Bin.values(1),
                "full": Bin.values(2),
            },
            description=(
                "FL-RESET / C-RESET / S-RESET-ACTIVE; pre-reset window phase "
                "from independent ledger (0=empty, 1=partial, 2=full)"
            ),
        ),
        CoverPointDef(
            "post_reset_window_count",
            {
                "initial_six": Bin.values(6),
            },
            description=(
                "FL-RESET / C-RESET / S-RESET-INIT,S-RESET-ACTIVE; post-reset "
                "windowCount=6 compared with io_allocateSlot valid prefix"
            ),
        ),
        CoverPointDef(
            "post_reset_head_ptr",
            {
                "zero": Bin.values(0),
            },
            description="FL-RESET / C-RESET; post-reset headPtr=0 from independent ledger",
        ),
        CoverPointDef(
            "post_reset_tail_ptr",
            {
                "zero": Bin.values(0),
            },
            description="FL-RESET / C-RESET; post-reset tailPtr=0 from independent ledger",
        ),
        CoverPointDef(
            "post_reset_reserved_mask",
            {
                "initial_0x3f": Bin.values(0x3F),
            },
            description="FL-RESET / C-RESET; post-reset reservedMask=0x3F from independent ledger",
        ),
    ),
    description=(
        "G-RESET: reset rebuilds initial window/ownership without old state "
        "(FL-RESET, C-RESET, S-RESET-INIT, S-RESET-ACTIVE); observe real "
        "io_allocateSlot_0..2 valid prefix and independent ledger after reset"
    ),
)


# ---------------------------------------------------------------------------
# G-ALLOC / FL-ALLOC, FL-IDLE / C-ALLOC, C-IDLE
# ---------------------------------------------------------------------------

_ALLOC_WINDOW_BUCKETS = (0, 1, 2, 3, 5, 6)
_ALLOC_CROSS_BINS = {}
for _count in (0, 1, 2, 3):
    for _window in _ALLOC_WINDOW_BUCKETS:
        if _count <= _window:
            _ALLOC_CROSS_BINS["count%d_window%d" % (_count, _window)] = Bin.values(
                _count * 10 + _window
            )

CG_ALLOC = _cover_group(
    "cg_alloc",
    (
        CoverPointDef(
            "allocate_count",
            {
                "count0": Bin.values(0),
                "count1": Bin.values(1),
                "count2": Bin.values(2),
                "count3": Bin.values(3),
            },
            description=(
                "FL-ALLOC / C-ALLOC / S-ALLOC-SINGLE,S-ALLOC-PARTIAL,"
                "S-ALLOC-FULL; real io_allocateCount before the rising edge"
            ),
        ),
        CoverPointDef(
            "window_count_before",
            {
                "window0": Bin.values(0),
                "window1": Bin.values(1),
                "window2": Bin.values(2),
                "window3": Bin.values(3),
                "window5": Bin.values(5),
                "window6": Bin.values(6),
            },
            description=(
                "FL-ALLOC,FL-IDLE,FL-CAPACITY / C-ALLOC,C-IDLE,C-CAPACITY; "
                "independent ledger windowCount before the rising edge "
                "(boundary occupancy 0/1/2/3/5/6 from verification spec)"
            ),
        ),
        CoverPointDef(
            "cycle_kind",
            {
                "idle_no_refill": Bin.values(0),
                "alloc_no_refill": Bin.values(1),
                "alloc_with_refill": Bin.values(2),
                "idle_with_refill": Bin.values(3),
            },
            description=(
                "FL-ALLOC,FL-IDLE / C-ALLOC,C-IDLE; observed allocation/refill "
                "cycle type from real inputs and independent model"
            ),
        ),
        CoverPointDef(
            "idle_context",
            {
                "not_idle": Bin.values(0),
                "available_window": Bin.values(1),
                "exhausted_window": Bin.values(2),
                "full_window": Bin.values(3),
            },
            description=(
                "FL-IDLE / C-IDLE / S-IDLE-AVAILABLE,S-IDLE-EXHAUSTED,"
                "S-IDLE-FULL; observed idle context with allocateCount=0"
            ),
        ),
        CoverPointDef(
            "alloc_count_x_window_boundary",
            _ALLOC_CROSS_BINS,
            description=(
                "FL-ALLOC,FL-IDLE / C-ALLOC,C-IDLE; cross of real "
                "io_allocateCount (0..3) with legal boundary windowCount "
                "(0,1,2,3,5,6); encoded as count*10+window"
            ),
        ),
    ),
    description=(
        "G-ALLOC: window-ordered prefix allocation and idle hold "
        "(FL-ALLOC, FL-IDLE, FL-CAPACITY; C-ALLOC, C-IDLE; S-ALLOC-*, S-IDLE-*)"
    ),
)


# ---------------------------------------------------------------------------
# G-ALLOC capacity boundary / FL-CAPACITY / C-CAPACITY
# ---------------------------------------------------------------------------

CG_CAPACITY = _cover_group(
    "cg_capacity",
    (
        CoverPointDef(
            "remaining_bucket",
            {
                "remaining0": Bin.values(0),
                "remaining1": Bin.values(1),
                "remaining2": Bin.values(2),
                "remaining3_or_more": Bin.values(3),
            },
            description=(
                "FL-CAPACITY / C-CAPACITY / S-CAP-LIMIT,S-CAP-DEPLETE; "
                "remaining valid prefix length before allocation, clamped at 3"
            ),
        ),
        CoverPointDef(
            "allocate_count_at_boundary",
            {
                "count0": Bin.values(0),
                "count1": Bin.values(1),
                "count2": Bin.values(2),
                "count3": Bin.values(3),
            },
            description=(
                "FL-CAPACITY / C-CAPACITY / S-CAP-LIMIT; legal confirmed count "
                "at remaining-capacity boundary (never allocateCount > windowCount)"
            ),
        ),
        CoverPointDef(
            "depletion_state",
            {
                "not_depleted": Bin.values(0),
                "depleted": Bin.values(1),
            },
            description=(
                "FL-CAPACITY / C-CAPACITY / S-CAP-DEPLETE; independent ledger "
                "windowCount==0 state observed after legal consumption"
            ),
        ),
        CoverPointDef(
            "post_deplete_stable",
            {
                "not_in_post_deplete": Bin.values(0),
                "idle_stable_after_deplete": Bin.values(1),
            },
            description=(
                "FL-CAPACITY / C-CAPACITY / S-IDLE-EXHAUSTED,S-CAP-DEPLETE; "
                "depleted window held stable with allocateCount=0 and no return"
            ),
        ),
    ),
    description=(
        "G-ALLOC capacity boundary: legal remaining 0/1/2/3 and depletion; "
        "S-CAP-OBS-GAP (canAllocate/empty/validCount absent) and S-CAP-RECOVER "
        "(return timing open) are intentionally not sampled as fake bins"
    ),
)


# ---------------------------------------------------------------------------
# G-WINDOW / FL-PREFETCH, FL-OVERLAP / C-PREFETCH, C-OVERLAP
# ---------------------------------------------------------------------------

CG_WINDOW = _cover_group(
    "cg_window",
    (
        CoverPointDef(
            "window_phase_before",
            {
                "empty": Bin.values(0),
                "partial": Bin.values(1),
                "full": Bin.values(2),
            },
            description=(
                "FL-PREFETCH,FL-OVERLAP / C-PREFETCH,C-OVERLAP / "
                "S-PREFETCH-NEXT,S-PREFETCH-FULL,S-PREFETCH-EMPTY,S-OVERLAP; "
                "window occupancy phase before the rising edge"
            ),
        ),
        CoverPointDef(
            "new_return_count",
            {
                "none": Bin.values(0),
                "single": Bin.values(1),
                "multi_2": Bin.values(2),
                "multi_3_or_more": Bin.values(3),
            },
            description=(
                "FL-PREFETCH,FL-OVERLAP / C-PREFETCH,C-OVERLAP / "
                "S-PREFETCH-NEXT,S-OVERLAP; count of newly returned held "
                "slots in real io_freeBitmap, clamped at 3"
            ),
        ),
        CoverPointDef(
            "allocate_count",
            {
                "count0": Bin.values(0),
                "count1": Bin.values(1),
                "count2": Bin.values(2),
                "count3": Bin.values(3),
            },
            description=(
                "FL-OVERLAP / C-OVERLAP / S-OVERLAP; real io_allocateCount in "
                "the same cycle as possible return"
            ),
        ),
        CoverPointDef(
            "new_return_same_cycle_visible",
            {
                "not_visible_same_cycle": Bin.values(0),
            },
            description=(
                "FL-PREFETCH,FL-OVERLAP / C-PREFETCH,C-OVERLAP / "
                "S-PREFETCH-NEXT,S-OVERLAP; new returned slot is not in the "
                "same-cycle offer (expected observed value 0)"
            ),
        ),
        CoverPointDef(
            "new_return_visible_next_cycle",
            {
                "visible_next_cycle": Bin.values(1),
            },
            description=(
                "FL-PREFETCH / C-PREFETCH / S-PREFETCH-NEXT,S-PREFETCH-EMPTY; "
                "newly returned slot appears in the next-cycle window/offer"
            ),
        ),
        CoverPointDef(
            "tail_write_wrap",
            {
                "no_wrap": Bin.values(0),
                "wrap": Bin.values(1),
            },
            description=(
                "FL-PREFETCH,FL-WRAP / C-PREFETCH,C-WRAP / S-PREFETCH-NEXT,"
                "S-OVERLAP,S-WRAP; refill write position crosses tailPtr mod 6 wrap"
            ),
        ),
        CoverPointDef(
            "window_full_no_overwrite",
            {
                "not_full_window_case": Bin.values(0),
                "full_window_preserved": Bin.values(1),
            },
            description=(
                "FL-PREFETCH / C-PREFETCH / S-PREFETCH-FULL,S-IDLE-FULL; full "
                "window is not overwritten by newly returned freeBitmap bits"
            ),
        ),
        CoverPointDef(
            "overlap_kind",
            {
                "no_overlap": Bin.values(0),
                "alloc_plus_single_return": Bin.values(1),
                "alloc_plus_multi_return": Bin.values(2),
            },
            description=(
                "FL-OVERLAP / C-OVERLAP / S-OVERLAP; simultaneous legal "
                "allocation and one/multiple held-slot returns"
            ),
        ),
    ),
    description=(
        "G-WINDOW: prefetch visibility, full-window preservation and "
        "same-cycle allocation/return overlap "
        "(FL-PREFETCH, FL-OVERLAP; C-PREFETCH, C-OVERLAP; S-PREFETCH-*, S-OVERLAP)"
    ),
)


# ---------------------------------------------------------------------------
# G-WINDOW / FL-WRAP / C-WRAP / S-WRAP
# ---------------------------------------------------------------------------

CG_WRAP = _cover_group(
    "cg_wrap",
    (
        CoverPointDef(
            "head_wrap",
            {
                "no_wrap": Bin.values(0),
                "wrap": Bin.values(1),
            },
            description=(
                "FL-WRAP / C-WRAP / S-WRAP; headPtr advances across mod 6 wrap"
            ),
        ),
        CoverPointDef(
            "tail_wrap",
            {
                "no_wrap": Bin.values(0),
                "wrap": Bin.values(1),
            },
            description=(
                "FL-WRAP / C-WRAP / S-WRAP; tailPtr advances across mod 6 wrap"
            ),
        ),
        CoverPointDef(
            "boundary_slot",
            {
                "slot0": Bin.values(0),
                "slot5": Bin.values(5),
                "slot6": Bin.values(6),
                "slot31": Bin.values(31),
                "slot35": Bin.values(35),
                "other_slot": Bin.values(99),
            },
            description=(
                "FL-WRAP / C-WRAP / S-WRAP; observed boundary slot identity "
                "0/5/6/31/35 from confirmed or refilled slots, 99=other"
            ),
        ),
        CoverPointDef(
            "pool_round",
            {
                "first_round": Bin.values(1),
                "second_round": Bin.values(2),
                "third_or_more_round": Bin.values(3),
            },
            description=(
                "FL-WRAP / C-WRAP / S-WRAP; multi-round pool reuse count "
                "clamped at 3"
            ),
        ),
        CoverPointDef(
            "slot_lifecycle",
            {
                "first_use": Bin.values(0),
                "reused_after_return": Bin.values(1),
            },
            description=(
                "FL-WRAP / C-WRAP / S-WRAP; first use vs reuse after return "
                "in the independent ownership ledger"
            ),
        ),
        CoverPointDef(
            "all_slots_allocated",
            {
                "observed_all_36_held": Bin.values(1),
            },
            description=(
                "FL-WRAP / C-WRAP / S-WRAP; all 36 slots held simultaneously "
                "in the independent ledger during a full-pool round"
            ),
        ),
        CoverPointDef(
            "all_slots_returned",
            {
                "observed_all_36_free": Bin.values(1),
            },
            description=(
                "FL-WRAP / C-WRAP / S-WRAP; all 36 slots returned and ledger "
                "settled at the end of a full-pool round"
            ),
        ),
    ),
    description=(
        "G-WINDOW wrap/reuse: mod-6 pointer wrap, non-power-of-two slot "
        "boundaries and multi-round lifecycle accounting "
        "(FL-WRAP, C-WRAP, S-WRAP)"
    ),
)


# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False, isolated from formal coverage)
# ---------------------------------------------------------------------------

CG_SELFTEST = _cover_group(
    "cg_selftest",
    (
        CoverPointDef(
            "ledger_conservation",
            {
                "consistent": Bin.values(1),
            },
            description=(
                "SELFTEST: independent ledger ownership/window/reserved "
                "conservation observed consistent"
            ),
        ),
        CoverPointDef(
            "oracle_control",
            {
                "correct_algorithm_matches": Bin.values(1),
                "mutated_algorithm_detected": Bin.values(2),
            },
            description=(
                "SELFTEST: paired oracle control; a representative wrong "
                "algorithm must fail at the promised comparison point"
            ),
        ),
        CoverPointDef(
            "raw_allocate_count",
            {
                "count0": Bin.values(0),
                "count1": Bin.values(1),
                "count2": Bin.values(2),
                "count3": Bin.values(3),
            },
            description=(
                "SELFTEST: direct DUT observation-path check of the real "
                "io_allocateCount pin on the clock rising edge"
            ),
        ),
    ),
    description=(
        "Auxiliary self-check group for local sampling/assertions; "
        "capture=False keeps it out of formal functional coverage JSON"
    ),
    capture=False,
)


FORMAL_GROUP_DEFS = {
    "cg_reset": CG_RESET,
    "cg_alloc": CG_ALLOC,
    "cg_capacity": CG_CAPACITY,
    "cg_window": CG_WINDOW,
    "cg_wrap": CG_WRAP,
}

SELFTEST_GROUP_DEFS = {
    "cg_selftest": CG_SELFTEST,
}

GROUP_SAMPLE_FIELDS = {
    "cg_reset": (
        "reset_context",
        "pre_window_phase",
        "post_reset_window_count",
        "post_reset_head_ptr",
        "post_reset_tail_ptr",
        "post_reset_reserved_mask",
    ),
    "cg_alloc": (
        "allocate_count",
        "window_count_before",
        "cycle_kind",
        "idle_context",
        "alloc_count_x_window_boundary",
    ),
    "cg_capacity": (
        "remaining_bucket",
        "allocate_count_at_boundary",
        "depletion_state",
        "post_deplete_stable",
    ),
    "cg_window": (
        "window_phase_before",
        "new_return_count",
        "allocate_count",
        "new_return_same_cycle_visible",
        "new_return_visible_next_cycle",
        "tail_write_wrap",
        "window_full_no_overwrite",
        "overlap_kind",
    ),
    "cg_wrap": (
        "head_wrap",
        "tail_wrap",
        "boundary_slot",
        "pool_round",
        "slot_lifecycle",
        "all_slots_allocated",
        "all_slots_returned",
    ),
    "cg_selftest": (
        "ledger_conservation",
        "oracle_control",
        "raw_allocate_count",
    ),
}

GROUP_TRACEABILITY = {
    "cg_reset": {
        "behavior_group": "G-RESET",
        "requirements": ("FL-RESET",),
        "checkpoints": ("C-RESET",),
        "scenarios": ("S-RESET-INIT", "S-RESET-ACTIVE"),
        "observation": (
            "real reset/freeBitmap inputs before the rising edge, "
            "io_allocateSlot_0..2 valid prefix, and independent ledger after reset"
        ),
        "sampling": "monitor/checker snapshot after independent comparison; no internal DUT register read",
    },
    "cg_alloc": {
        "behavior_group": "G-ALLOC",
        "requirements": ("FL-ALLOC", "FL-IDLE", "FL-CAPACITY"),
        "checkpoints": ("C-ALLOC", "C-IDLE", "C-CAPACITY"),
        "scenarios": (
            "S-ALLOC-SINGLE",
            "S-ALLOC-PARTIAL",
            "S-ALLOC-FULL",
            "S-IDLE-AVAILABLE",
            "S-IDLE-EXHAUSTED",
            "S-IDLE-FULL",
        ),
        "observation": (
            "real io_allocateCount/io_freeBitmap before the rising edge and "
            "io_allocateSlot_0..2 valid prefix vs independent ledger"
        ),
        "sampling": "monitor/checker snapshot after independent comparison",
    },
    "cg_capacity": {
        "behavior_group": "G-ALLOC",
        "requirements": ("FL-CAPACITY",),
        "checkpoints": ("C-CAPACITY",),
        "scenarios": ("S-CAP-LIMIT", "S-CAP-DEPLETE"),
        "observation": (
            "independent ledger windowCount/remaining prefix and legal "
            "io_allocateCount; no canAllocate/empty/validCount port exists"
        ),
        "sampling": "monitor/checker snapshot after independent comparison",
        "gaps": ("S-CAP-OBS-GAP", "S-CAP-RECOVER"),
    },
    "cg_window": {
        "behavior_group": "G-WINDOW",
        "requirements": ("FL-PREFETCH", "FL-OVERLAP"),
        "checkpoints": ("C-PREFETCH", "C-OVERLAP"),
        "scenarios": (
            "S-PREFETCH-NEXT",
            "S-PREFETCH-FULL",
            "S-PREFETCH-EMPTY",
            "S-OVERLAP",
        ),
        "observation": (
            "real io_freeBitmap change and io_allocateCount before/after the "
            "rising edge, valid io_allocateSlot prefix, and independent window ledger"
        ),
        "sampling": "monitor/checker snapshot after independent comparison",
    },
    "cg_wrap": {
        "behavior_group": "G-WINDOW",
        "requirements": ("FL-WRAP",),
        "checkpoints": ("C-WRAP",),
        "scenarios": ("S-WRAP",),
        "observation": (
            "multi-round legal allocation/return history, io_allocateSlot "
            "valid prefix, and independent ownership ledger"
        ),
        "sampling": "monitor/checker snapshot after independent comparison",
    },
}

DEFERRED_OR_OUT_OF_DOMAIN = {
    "G-RECOVERY": {
        "requirements": ("FL-RETURN", "FL-CONGESTION", "FL-ORDER"),
        "checkpoints": ("C-RETURN", "C-CONGESTION", "C-ORDER"),
        "scenarios": ("S-RETURN", "S-CONGESTION", "S-ORDER"),
        "status": "gap/deferred",
        "reason": (
            "reference document channel pipeline conflicts with RTL/FreeList.scala "
            "bitmap single-cycle refill; no independent registered specification"
        ),
        "next_action": (
            "owner confirms applicable FreeList version and return timing/order, "
            "then add independent oracle, bins and tests"
        ),
    },
    "G-CONFIG": {
        "requirements": ("FL-PARAM-IF",),
        "checkpoints": ("C-PARAM-IF",),
        "scenarios": ("S-PARAM-IF-CONFLICT", "S-PARAM-IF-ALT"),
        "status": "gap/deferred",
        "reason": (
            "static interface/parameter conflict: 120 vs 36 slots, missing "
            "empty/canAllocate/validCount, inconsistent baselines"
        ),
        "next_action": (
            "owner confirms configuration/interfaces or provides matching "
            "registered independent specification"
        ),
    },
    "OBSERVATION_GAPS": {
        "requirements": ("FL-CAPACITY", "FL-RETURN"),
        "scenarios": ("S-CAP-OBS-GAP", "S-CAP-RECOVER"),
        "status": "gap/deferred",
        "reason": (
            "actual SV has no canAllocate/empty/validCount ports and return "
            "timing is open; these states cannot be sampled as legal bins"
        ),
        "next_action": (
            "confirm whether these outputs are required and provide matching "
            "independent contract before adding observation or bins"
        ),
    },
    "OUT_OF_DOMAIN": {
        "requirements": ("FL-ALLOC", "FL-CAPACITY"),
        "scenarios": (
            "S-IFACE-HANDSHAKE-NA",
            "S-SPARSE-LANE-OOD",
            "S-OVERCONFIRM-OOD",
        ),
        "status": "out-of-domain",
        "reason": (
            "no ready/valid handshake or sparse-lane ports; illegal over-confirm "
            "inputs are static analysis only and not legal coverage credit"
        ),
        "next_action": "keep out of legal bins; parent LoadQueueReplay owns upstream semantics",
    },
}


def instantiate_formal_groups():
    """Instantiate all formal functional cover groups for one environment."""
    return {
        name: _instantiate(FORMAL_GROUP_DEFS[name], name)
        for name in FORMAL_GROUP_DEFS
    }


def instantiate_selftest_groups():
    """Instantiate auxiliary self-check groups with capture=False isolation."""
    return {
        name: _instantiate(SELFTEST_GROUP_DEFS[name], name, capture=False)
        for name in SELFTEST_GROUP_DEFS
    }


def sample_group(group, fields=None, **kwargs):
    """Sample one real observation snapshot into an instantiated cover group."""
    values = {}
    if fields is not None:
        values.update(fields)
    values.update(kwargs)
    sampler = getattr(group, "sample", None)
    if sampler is None:
        raise AttributeError("cover group instance has no sample() method")
    try:
        return sampler(**values)
    except TypeError as first_error:
        try:
            return sampler(values)
        except TypeError:
            raise first_error


def build_execution(backend, groups):
    """Build a Toffee Execution using the supplied instantiated cover groups."""
    return Execution(backend, coverage=list(groups))


class CoverageMonitor:
    """Monitor snapshot sampling path for the formal functional cover groups.

    The environment monitor captures the real pre-edge reset/freeBitmap/
    allocateCount and io_allocateSlot_0..2 snapshot, and the independent
    checker compares it before committing the edge step.  observe_cycle() is
    called on that same consumption path after the comparison and edge commit.
    Derived fields (window phase, return visibility, wrap, ownership lifecycle)
    come from the real snapshot and the independent ledger step, never from DUT
    internal registers.  Instantiating these groups inside the managed worker
    registers them with the Toffee functional coverage database (capture=True).
    """

    WINDOW_SIZE = 6
    POOL_SIZE = 36
    FULL_MASK = (1 << POOL_SIZE) - 1

    def __init__(self):
        self.groups = instantiate_formal_groups()
        self.selftest_groups = instantiate_selftest_groups()
        self._had_activity = False
        self._in_reset_sequence = False
        self._reset_context = 0
        self._completed_rounds = 0
        self._ever_allocated_mask = 0
        self._prev_had_release = False
        self._prev_released_refilled = False
        self.observed_cycles = 0

    # -- per-group forwarders ------------------------------------------------
    def capture_reset(self, snapshot):
        return sample_group(self.groups["cg_reset"], snapshot)

    def capture_alloc(self, snapshot):
        return sample_group(self.groups["cg_alloc"], snapshot)

    def capture_capacity(self, snapshot):
        return sample_group(self.groups["cg_capacity"], snapshot)

    def capture_window(self, snapshot):
        return sample_group(self.groups["cg_window"], snapshot)

    def capture_wrap(self, snapshot):
        return sample_group(self.groups["cg_wrap"], snapshot)

    def capture_selftest(self, snapshot):
        return sample_group(self.selftest_groups["cg_selftest"], snapshot)

    # -- single consumption path --------------------------------------------
    def observe_cycle(self, *, snapshot, request, expected_prefix, step, is_reset):
        """Sample every formal group from one legally compared DUT cycle.

        snapshot is the real pre-edge pin snapshot; step is the independent
        ledger transition committed for the same rising edge.  Reset cycles are
        sampled into cg_reset only.  Normal cycles feed cg_alloc/cg_capacity/
        cg_window/cg_wrap.  Sentinel -1 marks a condition that did not apply on
        this cycle so conditional bins are not credited without the event.
        """
        if is_reset or snapshot.reset:
            self._observe_reset(step)
            return
        self._observe_alloc_capacity(request, step)
        self._observe_window(expected_prefix, step)
        self._observe_wrap(step)
        self._had_activity = True
        self._in_reset_sequence = False
        self.observed_cycles += 1

    def _observe_reset(self, step):
        if not self._in_reset_sequence:
            if not self._had_activity:
                context = 0  # power_on_initial
            elif step.held_mask_before != 0:
                context = 3  # active_with_held_slots
            elif step.window_count_before == self.WINDOW_SIZE:
                context = 1  # active_full_window
            else:
                context = 2  # active_partial_window
            self._reset_context = context
            self._in_reset_sequence = True
            self._completed_rounds = 0
            self._ever_allocated_mask = 0
            self._prev_had_release = False
            self._prev_released_refilled = False
        count_before = step.window_count_before
        if count_before == 0:
            phase = 0  # empty
        elif count_before == self.WINDOW_SIZE:
            phase = 2  # full
        else:
            phase = 1  # partial
        self.capture_reset(
            {
                "reset_context": self._reset_context,
                "pre_window_phase": phase,
                "post_reset_window_count": step.window_count_after,
                "post_reset_head_ptr": step.head_after,
                "post_reset_tail_ptr": step.tail_after,
                "post_reset_reserved_mask": step.reserved_mask_after,
            }
        )

    def _observe_alloc_capacity(self, request, step):
        count = request.allocate_count
        wc = step.window_count_before
        kind_map = {
            "idle_no_refill": 0,
            "alloc_no_refill": 1,
            "alloc_with_refill": 2,
            "idle_with_refill": 3,
        }
        cycle_kind = kind_map.get(step.cycle_kind, -1)
        if count != 0:
            idle_context = 0  # not_idle
        elif wc == 0:
            idle_context = 2  # exhausted_window
        elif wc == self.WINDOW_SIZE:
            idle_context = 3  # full_window
        else:
            idle_context = 1  # available_window
        self.capture_alloc(
            {
                "allocate_count": count,
                "window_count_before": wc,
                "cycle_kind": cycle_kind,
                "idle_context": idle_context,
                "alloc_count_x_window_boundary": count * 10 + wc,
            }
        )
        self.capture_capacity(
            {
                "remaining_bucket": min(3, wc),
                "allocate_count_at_boundary": count,
                "depletion_state": 1 if step.window_count_after == 0 else 0,
                "post_deplete_stable": (
                    1 if (wc == 0 and count == 0 and step.refill_count == 0) else 0
                ),
            }
        )

    def _observe_window(self, expected_prefix, step):
        wc = step.window_count_before
        if wc == 0:
            phase = 0  # empty
        elif wc == self.WINDOW_SIZE:
            phase = 2  # full
        else:
            phase = 1  # partial
        released = tuple(step.released_slots)
        refilled = tuple(step.refilled_slots)
        new_return_count = min(3, len(released))
        if released:
            same_cycle_visible = (
                1 if any(slot in expected_prefix for slot in released) else 0
            )
        else:
            same_cycle_visible = -1
        if self._prev_had_release:
            visible_next_cycle = 1 if self._prev_released_refilled else 0
        else:
            visible_next_cycle = -1
        tail_write_wrap = (
            -1 if step.refill_count == 0 else (1 if step.tail_write_wrap else 0)
        )
        if wc == self.WINDOW_SIZE:
            full_no_overwrite = 1 if step.refill_count == 0 else 0
        else:
            full_no_overwrite = 0
        if step.kind != "reset" and released:
            overlap_kind = 1 if len(released) == 1 else 2
        else:
            overlap_kind = 0
        # overlap requires an allocation in the same cycle
        if overlap_kind in (1, 2) and getattr(step, "allocated_slots", ()) == ():
            overlap_kind = 0
        self.capture_window(
            {
                "window_phase_before": phase,
                "new_return_count": new_return_count,
                "allocate_count": len(step.allocated_slots),
                "new_return_same_cycle_visible": same_cycle_visible,
                "new_return_visible_next_cycle": visible_next_cycle,
                "tail_write_wrap": tail_write_wrap,
                "window_full_no_overwrite": full_no_overwrite,
                "overlap_kind": overlap_kind,
            }
        )
        self._prev_had_release = bool(released)
        self._prev_released_refilled = bool(set(released) & set(refilled))

    def _observe_wrap(self, step):
        allocated = tuple(step.allocated_slots)
        refilled = tuple(step.refilled_slots)
        events = allocated + refilled
        if not events:
            return
        head_wrap = (
            -1
            if not allocated
            else (1 if step.head_after < step.head_before else 0)
        )
        tail_wrap = (
            -1
            if step.refill_count == 0
            else (1 if step.tail_after < step.tail_before else 0)
        )
        pool_round = min(3, self._completed_rounds + 1)
        all_allocated = (
            1 if step.held_mask_after == self.FULL_MASK else -1
        )
        all_returned = (
            1
            if (
                step.held_mask_before == self.FULL_MASK
                and step.held_mask_after == 0
            )
            else -1
        )
        ever = self._ever_allocated_mask
        event_info = []
        for slot in allocated:
            lifecycle = 1 if ((ever >> slot) & 1) else 0
            ever |= 1 << slot
            event_info.append((slot, lifecycle))
        for slot in refilled:
            lifecycle = 1 if ((ever >> slot) & 1) else 0
            event_info.append((slot, lifecycle))
        self._ever_allocated_mask = ever
        for slot, lifecycle in event_info:
            boundary = slot if slot in (0, 5, 6, 31, 35) else 99
            self.capture_wrap(
                {
                    "head_wrap": head_wrap,
                    "tail_wrap": tail_wrap,
                    "boundary_slot": boundary,
                    "pool_round": pool_round,
                    "slot_lifecycle": lifecycle,
                    "all_slots_allocated": all_allocated,
                    "all_slots_returned": all_returned,
                }
            )
        if all_returned == 1:
            self._completed_rounds += 1


def bind_observation_group(clock, io_allocateCount):
    """Bind a real DUT pin to the auxiliary observation group.

    This is the direct-signal sampling path used for local self-check of the
    io_allocateCount pin on the clock rising edge.  capture=False keeps the
    auxiliary group isolated from the formal functional coverage JSON.
    """
    group = _instantiate(CG_SELFTEST, "cg_selftest_bound", capture=False)
    group.bind(
        trigger=RisingEdge(clock),
        fields={"raw_allocate_count": io_allocateCount},
        strategy="auto",
    )
    return group


def build_bound_execution(backend, clock, io_allocateCount):
    """Register the directly bound observation group with Toffee Execution."""
    group = bind_observation_group(clock, io_allocateCount)
    return Execution(backend, coverage=[group])
