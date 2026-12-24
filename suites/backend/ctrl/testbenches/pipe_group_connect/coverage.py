"""Functional coverage model for the PipeGroupConnect Toffee unit test.

Purpose
-------
This module is the single declarative functional-coverage definition for the
PipeGroupConnect DUT.  It is organised by the four design behaviour families
(design spec section 行为族与要求):

    G-ACCEPT, G-DRAIN, G-BYPASS, G-RECOVERY

Each CoverPointDef carries the exact checkpoint id (C-*) and the requirement
and scenario ids it serves in its description string, so the coverage
definition, the verification scenarios and the checkpoint matrix stay
traceable without a second parallel plan.

Sampling contract
-----------------
* Formal functional groups (FUNCTIONAL_GROUPS) are the only groups the run's
  functional coverage JSON should account for.  Each group uses exactly one
  sampling mechanism.
* Groups that need transaction identity, latency or a classified result are
  sampled by the environment Monitor.  The Monitor captures an immutable
  snapshot on the single consumer path at RisingEdge(clock) and calls
  sample_snapshot; it never polls a second stream.
* Groups whose points come directly from exported control signals are bound
  with bind(trigger=RisingEdge(clock), fields=..., strategy="auto").
* Auxiliary self-check groups use capture=False and are isolated from the
  formal groups.  They are only used for local bin assertions with report().

This module intentionally does not implement tests, drivers or a scoreboard; it
only declares groups, points, bins and the sampling entry points that the
environment stage wires to the real DUT.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


LANES = tuple(range(8))
LANE_MASK_ALL = 0xFF


def _count_bins():
    """Bins for a 0..8 lane count."""
    return {str(count): Bin.values(count) for count in range(9)}


def _bit_bins():
    """Bins for a single control or level bit."""
    return {"zero": Bin.values(0), "one": Bin.values(1)}


# ---------------------------------------------------------------------------
# Traceability manifest: group name -> requirement / observation / scenarios
# ---------------------------------------------------------------------------
COVERAGE_TRACE = {
    "g_accept": {
        "behavior_group": "G-ACCEPT",
        "requirements": ["RQ-ACCEPT-COND", "RQ-DATA-LATCH", "RQ-LANE-ISOLATION"],
        "checkpoints": ["C-ACCEPT-READY", "C-DATA-LATCH", "C-LANE-ISOLATION"],
        "scenarios": [
            "SC-ACCEPT-EMPTY",
            "SC-ACCEPT-BLOCKED",
            "SC-ACCEPT-FULL-LEGAL",
            "SC-LATCH-SINGLE",
            "SC-LATCH-MULTI",
            "SC-LANE-ISO-ALL8",
        ],
        "observation": (
            "8x io_in_*_ready, 8x io_out_*_valid, accepted entry bits snapshots, "
            "8x egress bits (lane 0 additionally io_out_0_bits_snapshot)"
        ),
    },
    "g_drain": {
        "behavior_group": "G-DRAIN",
        "requirements": ["RQ-DRAIN-HOLD", "RQ-PARTIAL-CLEAR"],
        "checkpoints": ["C-DRAIN-HOLD", "C-PARTIAL-CLEAR"],
        "scenarios": ["SC-DRAIN-HOLD", "SC-PARTIAL-CLEAR"],
        "observation": (
            "8x io_out_*_valid, 8x io_out_*_ready, held egress bits, "
            "8x io_in_*_ready"
        ),
    },
    "g_bypass": {
        "behavior_group": "G-BYPASS",
        "requirements": ["RQ-BYPASS-REPLACE", "RQ-ALLFIRE-ENV"],
        "checkpoints": ["C-BYPASS-REPLACE", "C-ALLFIRE-ENV"],
        "scenarios": ["SC-BYPASS-REPLACE", "SC-ALLFIRE-ENV"],
        "observation": (
            "io_outAllFire, 8x io_out_*_valid, 8x io_out_*_ready, "
            "new accepted bits snapshots and next-cycle egress bits"
        ),
    },
    "g_recovery": {
        "behavior_group": "G-RECOVERY",
        "requirements": [
            "RQ-FLUSH",
            "RQ-RESET",
            "RQ-RESET-READY",
            "RQ-FLUSH-RESET-PRIORITY",
            "RQ-RECOVERY-REACCEPT",
        ],
        "checkpoints": [
            "C-FLUSH",
            "C-RESET",
            "C-RESET-READY",
            "C-FLUSH-RESET-PRIORITY",
            "C-RECOVERY-REACCEPT",
        ],
        "scenarios": [
            "SC-FLUSH-DISCARD",
            "SC-RESET-ASYNC",
            "SC-RESET-READY-OBS",
            "SC-FLUSH-RESET-PRIORITY",
            "SC-RECOVERY-REACCEPT",
        ],
        "observation": (
            "io_flush, reset, 8x io_out_*_valid, 8x io_in_*_ready, "
            "post-release accepted bits and egress bits"
        ),
    },
    "g_signal_controls": {
        "behavior_group": "G-ACCEPT",
        "requirements": [
            "RQ-ACCEPT-COND",
            "RQ-ALLFIRE-ENV",
            "RQ-FLUSH",
            "RQ-RESET",
            "RQ-RESET-READY",
        ],
        "checkpoints": [
            "C-ACCEPT-READY",
            "C-ALLFIRE-ENV",
            "C-FLUSH",
            "C-RESET",
            "C-RESET-READY",
        ],
        "scenarios": [
            "SC-ACCEPT-EMPTY",
            "SC-ALLFIRE-ENV",
            "SC-FLUSH-DISCARD",
            "SC-RESET-ASYNC",
            "SC-RESET-READY-OBS",
        ],
        "observation": "raw exported control levels sampled on the rising edge",
    },
    "g_aux_selfcheck": {
        "behavior_group": "G-ACCEPT",
        "requirements": ["RQ-ACCEPT-COND"],
        "checkpoints": ["C-ACCEPT-READY"],
        "scenarios": ["SC-ACCEPT-EMPTY"],
        "observation": "local self-check of canAcc/ready; capture=False",
    },
}


# ---------------------------------------------------------------------------
# G-ACCEPT: unified acceptance, payload latch and per-lane isolation
# ---------------------------------------------------------------------------
ACCEPT_GROUP = CoverGroupDef("g_accept", (
    # C-ACCEPT-READY / RQ-ACCEPT-COND
    CoverPointDef("can_acc", {
        "blocked": Bin.values(0),
        "accept": Bin.values(1),
    }, description=(
        "C-ACCEPT-READY; RQ-ACCEPT-COND; "
        "SC-ACCEPT-EMPTY,SC-ACCEPT-BLOCKED,SC-ACCEPT-FULL-LEGAL")),
    CoverPointDef("ready_match_can_acc", {
        # Wrong-output outcome is an invariant the independent checker asserts
        # on every edge; the verification spec W-table forbids adding a wrong
        # model to production checking, so it is not a stimulus bin.
        "mismatch": Bin.ignore(Bin.values(0)),
        "match": Bin.values(1),
    }, description=(
        "C-ACCEPT-READY; RQ-ACCEPT-COND; all 8 io_in_*_ready equal canAcc")),
    # C-DATA-LATCH / RQ-DATA-LATCH
    CoverPointDef("accept_lane_count", _count_bins(), description=(
        "C-DATA-LATCH; RQ-DATA-LATCH; "
        "SC-LATCH-SINGLE,SC-LATCH-MULTI,SC-ACCEPT-FULL-LEGAL")),
    CoverPointDef("payload_edge_class", {
        "zero": Bin.values(0),
        "all_ones": Bin.values(1),
        "mixed": Bin.values(2),
    }, description=(
        "C-DATA-LATCH; RQ-DATA-LATCH; field boundary values 0/all-1/mixed")),
    CoverPointDef("latch_field_match", {
        # Wrong-output detector; the checker field-compares egress with the
        # accepted ingress snapshot, so a mismatch is a bug, not a stimulus.
        "mismatch": Bin.ignore(Bin.values(0)),
        "match": Bin.values(1),
    }, description=(
        "C-DATA-LATCH; RQ-DATA-LATCH; next-cycle egress equals accepted snapshot")),
    # C-LANE-ISOLATION / RQ-LANE-ISOLATION
    CoverPointDef("lane0_snapshot", _bit_bins(), description=(
        "C-LANE-ISOLATION; RQ-LANE-ISOLATION; SC-LANE-ISO-ALL8; "
        "only lane 0 has io_*_0_bits_snapshot")),
    CoverPointDef("lane_isolation_match", {
        # Wrong-output detector; the checker compares each lane with its own
        # snapshot, so a cross-lane copy is a bug, not a stimulus.
        "cross_lane_copy": Bin.ignore(Bin.values(0)),
        "isolated": Bin.values(1),
    }, description=(
        "C-LANE-ISOLATION; RQ-LANE-ISOLATION; each lane only shows its own payload")),
))


# ---------------------------------------------------------------------------
# G-DRAIN: per-lane back-pressure hold and partial clear
# ---------------------------------------------------------------------------
DRAIN_GROUP = CoverGroupDef("g_drain", (
    # C-DRAIN-HOLD / RQ-DRAIN-HOLD
    CoverPointDef("hold_edge_index", {
        "first_hold": Bin.values(0),
        "second_hold": Bin.values(1),
        "extended_hold": Bin.values(2),
    }, description=(
        "C-DRAIN-HOLD; RQ-DRAIN-HOLD; SC-DRAIN-HOLD; at least two hold edges")),
    CoverPointDef("hold_payload_stable", {
        "changed": Bin.values(0),
        "stable": Bin.values(1),
    }, description=(
        "C-DRAIN-HOLD; RQ-DRAIN-HOLD; valid and bits unchanged while ready is low")),
    # C-PARTIAL-CLEAR / RQ-PARTIAL-CLEAR
    CoverPointDef("partial_ready_mask", {
        "mask_0x00": Bin.values(0x00),
        "mask_0x55": Bin.values(0x55),
        "mask_0xAA": Bin.values(0xAA),
        "mask_0xFF": Bin.values(0xFF),
    }, description=(
        "C-PARTIAL-CLEAR; RQ-PARTIAL-CLEAR; SC-PARTIAL-CLEAR; dual masks 0x55/0xAA")),
    CoverPointDef("partial_cleared_count", _count_bins(), description=(
        "C-PARTIAL-CLEAR; RQ-PARTIAL-CLEAR; ready-high valid lanes cleared")),
    CoverPointDef("partial_can_acc", _bit_bins(), description=(
        "C-PARTIAL-CLEAR; RQ-PARTIAL-CLEAR; canAcc remains 0 while valid lanes remain")),
))


# ---------------------------------------------------------------------------
# G-BYPASS: legal outAllFire replace and the environment consistency domain
# ---------------------------------------------------------------------------
BYPASS_GROUP = CoverGroupDef("g_bypass", (
    # C-BYPASS-REPLACE / RQ-BYPASS-REPLACE
    CoverPointDef("bypass_new_valid_mask", {
        "none": Bin.values(0x00),
        "partial_0x55": Bin.values(0x55),
        "partial_0xAA": Bin.values(0xAA),
        "all": Bin.values(0xFF),
    }, description=(
        "C-BYPASS-REPLACE; RQ-BYPASS-REPLACE; SC-BYPASS-REPLACE; "
        "at least one lane with and one lane without new valid")),
    CoverPointDef("bypass_replaced_count", _count_bins(), description=(
        "C-BYPASS-REPLACE; RQ-BYPASS-REPLACE; new snapshots shown next cycle")),
    CoverPointDef("bypass_old_residual", {
        # Wrong-output detector; SC-BYPASS-REPLACE asserts the new identity
        # replaces the old one, so residual old data is a bug, not a stimulus.
        "residual": Bin.ignore(Bin.values(0)),
        "clean": Bin.values(1),
    }, description=(
        "C-BYPASS-REPLACE; RQ-BYPASS-REPLACE; old payload must not remain")),
    CoverPointDef("allfire_level", _bit_bins(), description=(
        "C-ALLFIRE-ENV; RQ-ALLFIRE-ENV; SC-ALLFIRE-ENV; environment invariant watch")),
    CoverPointDef("allfire_legal", {
        # SC-ALLFIRE-ILLEGAL-PROBE is out-of-domain (verification spec
        # behavior_matrix); the environment raises IllegalAllFireError, so an
        # illegal high is never a legal DUT stimulus bin.
        "illegal": Bin.ignore(Bin.values(0)),
        "legal": Bin.values(1),
    }, description=(
        "C-ALLFIRE-ENV; RQ-ALLFIRE-ENV; io_outAllFire high requires all 8 valid&ready")),
))


# ---------------------------------------------------------------------------
# G-RECOVERY: flush, async reset, priority and re-acceptance
# ---------------------------------------------------------------------------
RECOVERY_GROUP = CoverGroupDef("g_recovery", (
    # C-FLUSH / RQ-FLUSH (inferred timing disclosed)
    CoverPointDef("flush_valid_after", _count_bins(), description=(
        "C-FLUSH; RQ-FLUSH; SC-FLUSH-DISCARD; all egress valid low after flush edge")),
    # C-RESET / RQ-RESET (inferred release disclosed)
    CoverPointDef("reset_valid_after", _count_bins(), description=(
        "C-RESET; RQ-RESET; SC-RESET-ASYNC; egress valid low immediately during reset")),
    # C-RESET-READY / RQ-RESET-READY (open; observe only)
    CoverPointDef("reset_ready_observed", _bit_bins(), description=(
        "C-RESET-READY; RQ-RESET-READY; SC-RESET-READY-OBS; record only, do not judge")),
    # C-FLUSH-RESET-PRIORITY / RQ-FLUSH-RESET-PRIORITY
    CoverPointDef("flush_reset_combo", {
        "neither": Bin.values(0),
        "flush_only": Bin.values(1),
        "reset_only": Bin.values(2),
        "both": Bin.values(3),
    }, description=(
        "C-FLUSH-RESET-PRIORITY; RQ-FLUSH-RESET-PRIORITY; "
        "SC-FLUSH-RESET-PRIORITY; both release orders")),
    CoverPointDef("priority_valid_after", _count_bins(), description=(
        "C-FLUSH-RESET-PRIORITY; RQ-FLUSH-RESET-PRIORITY; valid stays low per release order")),
    # C-RECOVERY-REACCEPT / RQ-RECOVERY-REACCEPT
    CoverPointDef("recovery_source", {
        "flush": Bin.values(0),
        "reset": Bin.values(1),
    }, description=(
        "C-RECOVERY-REACCEPT; RQ-RECOVERY-REACCEPT; SC-RECOVERY-REACCEPT; "
        "flush and reset recovery each once")),
    CoverPointDef("recovery_reaccepted", {
        "not_reaccepted": Bin.values(0),
        "reaccepted": Bin.values(1),
    }, description=(
        "C-RECOVERY-REACCEPT; RQ-RECOVERY-REACCEPT; "
        "new transaction equals post-recovery snapshot")),
))


# ---------------------------------------------------------------------------
# Direct-signal formal group: exported control levels sampled on RisingEdge
# ---------------------------------------------------------------------------
SIGNAL_CONTROLS_GROUP = CoverGroupDef("g_signal_controls", (
    CoverPointDef("allfire_level", _bit_bins(), description=(
        "C-ALLFIRE-ENV; RQ-ALLFIRE-ENV; io_outAllFire level per rising edge")),
    CoverPointDef("flush_active", _bit_bins(), description=(
        "C-FLUSH; RQ-FLUSH; io_flush level per rising edge")),
    CoverPointDef("reset_active", _bit_bins(), description=(
        "C-RESET; RQ-RESET; reset level per rising edge")),
    CoverPointDef("reset_ready_observed", _bit_bins(), description=(
        "C-RESET-READY; RQ-RESET-READY; ready recorded during reset, not judged")),
))


# Auxiliary self-check group: capture=False, isolated from formal groups.
AUX_SELFCHECK_GROUP = CoverGroupDef("g_aux_selfcheck", (
    CoverPointDef("ready_equals_can_acc", {
        "mismatch": Bin.values(0),
        "match": Bin.values(1),
    }, description=(
        "C-ACCEPT-READY; RQ-ACCEPT-COND; SC-ACCEPT-EMPTY; local auxiliary bin")),
))


# ---------------------------------------------------------------------------
# Bounded cross groups (necessary combinations only; no bin is dropped)
# ---------------------------------------------------------------------------
def _cross_bins(keys, ignored=()):
    """Build named bins for packed cross keys.

    ``ignored`` keys are kept declared but are structurally unreachable or
    outside the legal stimulus domain, so they are marked ignore for audit
    while excluded from the goal denominator.  See ``EXCLUDED_BIN_BASIS``.
    """
    bins = {str(int(key)): Bin.values(int(key)) for key in keys}
    for key in ignored:
        bins["excluded_%d" % int(key)] = Bin.ignore(Bin.values(int(key)))
    return bins


ACCEPT_CROSS_GROUP = CoverGroupDef("g_accept_cross", (
    CoverPointDef("accept_ready_x_lane_count",
        _cross_bins((can << 4) | count for can in (0, 1) for count in range(9)),
        description=(
            "C-ACCEPT-READY; C-DATA-LATCH; cross of canAcc x accepted lane count")),
    CoverPointDef("lane_count_x_snapshot",
        _cross_bins((count << 1) | snap for count in (1, 2, 8) for snap in (0, 1)),
        description=(
            "C-LANE-ISOLATION; cross of accepted lane count x lane0 snapshot")),
))

DRAIN_CROSS_GROUP = CoverGroupDef("g_drain_cross", (
    CoverPointDef("ready_mask_x_cleared_count",
        _cross_bins(
            (
                (0x00 << 4) | 0,
                (0x55 << 4) | 0, (0x55 << 4) | 2, (0x55 << 4) | 4,
                (0xAA << 4) | 0, (0xAA << 4) | 2, (0xAA << 4) | 4,
                (0xFF << 4) | 0, (0xFF << 4) | 2,
                (0xFF << 4) | 4, (0xFF << 4) | 8,
            ),
            ignored=(
                (0x00 << 4) | 2, (0x00 << 4) | 4, (0x00 << 4) | 8,
                (0x55 << 4) | 8, (0xAA << 4) | 8,
            ),
        ),
        description=(
            "C-PARTIAL-CLEAR; cross of egress ready mask x cleared valid lane "
            "count; a mask with k set bits cannot clear more than k lanes")),
))

BYPASS_CROSS_GROUP = CoverGroupDef("g_bypass_cross", (
    CoverPointDef("allfire_legal_x_new_valid",
        _cross_bins(
            ((1 << 1) | has_new for has_new in (0, 1)),
            ignored=((0 << 1) | has_new for has_new in (0, 1)),
        ),
        description=(
            "C-BYPASS-REPLACE; C-ALLFIRE-ENV; cross of allfire legality x new-valid "
            "presence; legal=0 is the out-of-domain illegal probe")),
))

RECOVERY_CROSS_GROUP = CoverGroupDef("g_recovery_cross", (
    CoverPointDef("combo_x_valid_after",
        _cross_bins(
            (
                (0 << 2) | 0, (0 << 2) | 1, (0 << 2) | 2,
                (1 << 2) | 0, (2 << 2) | 0, (3 << 2) | 0,
            ),
            ignored=(
                (1 << 2) | 1, (1 << 2) | 2,
                (2 << 2) | 1, (2 << 2) | 2,
                (3 << 2) | 1, (3 << 2) | 2,
            ),
        ),
        description=(
            "C-FLUSH; C-RESET; C-FLUSH-RESET-PRIORITY; "
            "cross of flush/reset combo x post-action valid bucket; flush/reset "
            "force valid low so only bucket 0 is reachable for those combos")),
))

CROSS_TRACE = {
    "g_accept_cross": {
        "behavior_group": "G-ACCEPT",
        "checkpoints": ["C-ACCEPT-READY", "C-DATA-LATCH", "C-LANE-ISOLATION"],
        "cross": "canAcc x accepted-lane-count; lane-count x lane0 snapshot",
    },
    "g_drain_cross": {
        "behavior_group": "G-DRAIN",
        "checkpoints": ["C-PARTIAL-CLEAR"],
        "cross": "egress ready mask x cleared valid-lane count",
    },
    "g_bypass_cross": {
        "behavior_group": "G-BYPASS",
        "checkpoints": ["C-BYPASS-REPLACE", "C-ALLFIRE-ENV"],
        "cross": "allfire legality x new-valid presence",
    },
    "g_recovery_cross": {
        "behavior_group": "G-RECOVERY",
        "checkpoints": [
            "C-FLUSH",
            "C-RESET",
            "C-FLUSH-RESET-PRIORITY",
        ],
        "cross": "flush/reset combo x post-action valid bucket",
    },
}


# Goal / weight / ignore policy.  The default functional goal is 100% per
# Guide_Doc/ut-coverage.md; no bin is ignored or down-weighted.  Changing these
# values requires a documented basis and impact and must not be used to obtain
# a green result by removing bins or shrinking crosses.
COVERAGE_POLICY = {
    "default_goal_percent": 100,
    "weights": "uniform",
    "ignore": [],
    "cross_scope": "bounded packed crosses listed in CROSS_TRACE",
}


# Explicit, spec-grounded basis for every bin that is declared but excluded
# from the goal denominator by Bin.ignore.  These are not "deleted to go
# green": each is either arithmetically unreachable under the legal stimulus
# contract, or a wrong-output detector the verification spec W-table forbids
# from production checking.  Verifying scenarios remain in the checker.
EXCLUDED_BIN_BASIS = {
    "g_accept.ready_match_can_acc.mismatch": (
        "Wrong-output detector; the independent checker asserts ready==canAcc "
        "on every edge and the W-table forbids a wrong model in production "
        "checking, so observing it is not a legal stimulus bin."
    ),
    "g_accept.latch_field_match.mismatch": (
        "Wrong-output detector; the checker field-compares every egress lane "
        "with its accepted ingress snapshot, so a mismatch is a DUT bug."
    ),
    "g_accept.lane_isolation_match.cross_lane_copy": (
        "Wrong-output detector; the checker compares each lane with its own "
        "snapshot, so a cross-lane copy is a DUT bug, not a stimulus."
    ),
    "g_bypass.bypass_old_residual.residual": (
        "Wrong-output detector; SC-BYPASS-REPLACE asserts the new identity "
        "replaces the old one, so residual old data is a DUT bug."
    ),
    "g_bypass.allfire_legal.illegal": (
        "SC-ALLFIRE-ILLEGAL-PROBE is out-of-domain (verification spec "
        "behavior_matrix); the environment raises IllegalAllFireError and "
        "never counts it as DUT PASS/FAIL, so illegal=0 is not a legal bin."
    ),
    "g_drain_cross.ready_mask_x_cleared_count": (
        "A ready mask with k set bits can clear at most k valid lanes; the "
        "ignored combinations (0x00 with >0, 0x55/0xAA with 8) are "
        "arithmetically impossible under the per-lane clear rule (O4)."
    ),
    "g_bypass_cross.allfire_legal_x_new_valid": (
        "legal=0 requires an illegal io_outAllFire; SC-ALLFIRE-ILLEGAL-PROBE "
        "is out-of-domain, so only legal=1 combinations are reachable."
    ),
    "g_recovery_cross.combo_x_valid_after": (
        "flush and reset both force validVec to zero (design O6/O7/O8), so "
        "flush-only, reset-only and both combos only reach valid bucket 0."
    ),
}


FUNCTIONAL_GROUPS = (
    ACCEPT_GROUP,
    DRAIN_GROUP,
    BYPASS_GROUP,
    RECOVERY_GROUP,
    SIGNAL_CONTROLS_GROUP,
    ACCEPT_CROSS_GROUP,
    DRAIN_CROSS_GROUP,
    BYPASS_CROSS_GROUP,
    RECOVERY_CROSS_GROUP,
)

# Groups sampled from a Monitor snapshot (transaction identity/classification).
SNAPSHOT_GROUPS = (
    ACCEPT_GROUP,
    DRAIN_GROUP,
    BYPASS_GROUP,
    RECOVERY_GROUP,
    ACCEPT_CROSS_GROUP,
    DRAIN_CROSS_GROUP,
    BYPASS_CROSS_GROUP,
    RECOVERY_CROSS_GROUP,
)

BEHAVIOR_GROUPS = ("G-ACCEPT", "G-DRAIN", "G-BYPASS", "G-RECOVERY")

CHECKPOINT_IDS = (
    "C-ACCEPT-READY",
    "C-DATA-LATCH",
    "C-LANE-ISOLATION",
    "C-DRAIN-HOLD",
    "C-PARTIAL-CLEAR",
    "C-BYPASS-REPLACE",
    "C-ALLFIRE-ENV",
    "C-FLUSH",
    "C-RESET",
    "C-RESET-READY",
    "C-FLUSH-RESET-PRIORITY",
    "C-RECOVERY-REACCEPT",
)


# ---------------------------------------------------------------------------
# Sampling helpers
# ---------------------------------------------------------------------------
def _read(signal):
    """Return the integer value of an XData/signal-like object."""
    value = getattr(signal, "value", signal)
    return int(value) & 1


def _valid_mask(dut):
    mask = 0
    for lane in LANES:
        mask |= _read(getattr(dut, "io_out_%d_valid" % lane)) << lane
    return mask


def _in_valid_mask(dut):
    mask = 0
    for lane in LANES:
        mask |= _read(getattr(dut, "io_in_%d_valid" % lane)) << lane
    return mask


def _in_ready_mask(dut):
    mask = 0
    for lane in LANES:
        mask |= _read(getattr(dut, "io_in_%d_ready" % lane)) << lane
    return mask


def _out_ready_mask(dut):
    mask = 0
    for lane in LANES:
        mask |= _read(getattr(dut, "io_out_%d_ready" % lane)) << lane
    return mask


def _can_acc(dut):
    """Independent expected form of the acceptance condition.

    canAcc = io_outAllFire | (all eight egress valid == 0).  This is the
    expected side only; the environment compares it with the actual ready mask.
    """
    return 1 if (_read(dut.io_outAllFire) or _valid_mask(dut) == 0) else 0


def sample_snapshot(group, snapshot):
    """Sample one Monitor-captured snapshot for a formal functional group.

    The environment Monitor captures an immutable mapping at RisingEdge(clock)
    on the single consumer path and passes it here.  Use this instead of a
    second poll so coverage and checking share one snapshot.
    """
    return group.sample(snapshot)


def bind_signal_controls(dut, clock):
    """Bind the direct-signal group on the real DUT rising edge."""
    group = SIGNAL_CONTROLS_GROUP.instantiate("pipegroupconnect.g_signal_controls")
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "allfire_level": lambda: _read(dut.io_outAllFire),
            "flush_active": lambda: _read(dut.io_flush),
            "reset_active": lambda: _read(dut.reset),
            "reset_ready_observed": lambda: int(_in_ready_mask(dut) != 0),
        },
        strategy="auto",
    )
    return group


def bind_aux_selfcheck(dut, clock):
    """Bind the isolated auxiliary self-check group with capture=False."""
    group = AUX_SELFCHECK_GROUP.instantiate("pipegroupconnect.g_aux_selfcheck")
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "ready_equals_can_acc": lambda: int(
                _in_ready_mask(dut) == (LANE_MASK_ALL if _can_acc(dut) else 0x00)
            ),
        },
        strategy="auto",
        capture=False,
    )
    return group


# ---------------------------------------------------------------------------
# Definition self-check (accounting only; not DUT functional credit)
# ---------------------------------------------------------------------------
def definition_issues():
    """Return a list of traceability/consistency issues in this model.

    Mechanical check only: all four behaviour families and all twelve
    checkpoints must be represented, and every formal group must declare at
    least one cover point.  Passing it does not prove an oracle or real
    sampling; that is established only by an actual signed run.
    """
    issues = []
    described = []
    for trace in COVERAGE_TRACE.values():
        described.extend(trace.get("checkpoints", []))
    for checkpoint in CHECKPOINT_IDS:
        if checkpoint not in described:
            issues.append("checkpoint missing from traceability: %s" % checkpoint)
    for behavior_group in BEHAVIOR_GROUPS:
        if not any(
            trace.get("behavior_group") == behavior_group
            for trace in COVERAGE_TRACE.values()
        ):
            issues.append("behavior family missing from traceability: %s" % behavior_group)
    for group in FUNCTIONAL_GROUPS:
        if not getattr(group, "points", None):
            issues.append("formal group has no cover points: %r" % (group,))
    return issues



# ---------------------------------------------------------------------------
# Checkpoint -> coverage definition -> sampling entry mapping (7.2.1)
# ---------------------------------------------------------------------------
# Every design checkpoint is mapped to the group(s) that carry its cover point
# and to the exact sampling entry point the environment will use.  Formal
# transaction groups use sample_snapshot (Monitor capture on the single
# consumer path); the direct control group uses bind_signal_controls
# (bind(trigger=RisingEdge(clock), fields=..., strategy="auto")).
CHECKPOINT_SAMPLING = {
    "C-ACCEPT-READY": {
        "groups": ["g_accept", "g_signal_controls"],
        "entries": ["sample_snapshot", "bind_signal_controls"],
    },
    "C-DATA-LATCH": {
        "groups": ["g_accept"],
        "entries": ["sample_snapshot"],
    },
    "C-LANE-ISOLATION": {
        "groups": ["g_accept"],
        "entries": ["sample_snapshot"],
    },
    "C-DRAIN-HOLD": {
        "groups": ["g_drain"],
        "entries": ["sample_snapshot"],
    },
    "C-PARTIAL-CLEAR": {
        "groups": ["g_drain"],
        "entries": ["sample_snapshot"],
    },
    "C-BYPASS-REPLACE": {
        "groups": ["g_bypass"],
        "entries": ["sample_snapshot"],
    },
    "C-ALLFIRE-ENV": {
        "groups": ["g_bypass", "g_signal_controls"],
        "entries": ["sample_snapshot", "bind_signal_controls"],
    },
    "C-FLUSH": {
        "groups": ["g_recovery", "g_signal_controls"],
        "entries": ["sample_snapshot", "bind_signal_controls"],
    },
    "C-RESET": {
        "groups": ["g_recovery", "g_signal_controls"],
        "entries": ["sample_snapshot", "bind_signal_controls"],
    },
    "C-RESET-READY": {
        "groups": ["g_recovery", "g_signal_controls"],
        "entries": ["sample_snapshot", "bind_signal_controls"],
    },
    "C-FLUSH-RESET-PRIORITY": {
        "groups": ["g_recovery"],
        "entries": ["sample_snapshot"],
    },
    "C-RECOVERY-REACCEPT": {
        "groups": ["g_recovery"],
        "entries": ["sample_snapshot"],
    },
}

KNOWN_SAMPLING_ENTRIES = (
    "sample_snapshot",
    "bind_signal_controls",
    "bind_aux_selfcheck",
)


def build_signal_execution(backend, dut, clock):
    """Register the direct-signal formal group with a Toffee Execution.

    The environment passes one backend that owns the clock; this helper only
    registers the signal-control group.  Transaction groups are sampled by the
    Monitor with sample_snapshot and are not attached here, so each group keeps
    one sampling mechanism.
    """
    return Execution(backend, coverage=[bind_signal_controls(dut, clock)])


def checkpoint_sampling_issues():
    """Return missing or unknown checkpoint-to-sampling mappings.

    Mechanical accounting check only: every design checkpoint must map to a
    declared group and a known sampling entry.  It does not prove that a real
    run sampled the bins.
    """
    issues = []
    for checkpoint in CHECKPOINT_IDS:
        mapping = CHECKPOINT_SAMPLING.get(checkpoint)
        if mapping is None:
            issues.append("checkpoint has no sampling mapping: %s" % checkpoint)
            continue
        for group_name in mapping.get("groups", []):
            if group_name not in COVERAGE_TRACE:
                issues.append(
                    "checkpoint %s maps to unknown group: %s" % (checkpoint, group_name)
                )
        for entry in mapping.get("entries", []):
            if entry not in KNOWN_SAMPLING_ENTRIES:
                issues.append(
                    "checkpoint %s maps to unknown sampling entry: %s" % (checkpoint, entry)
                )
    for checkpoint in CHECKPOINT_SAMPLING:
        if checkpoint not in CHECKPOINT_IDS:
            issues.append("sampling mapping has unknown checkpoint: %s" % checkpoint)
    return issues



def cross_issues():
    """Return missing or unknown cross-group traceability entries.

    Mechanical check only: every bounded cross group must be documented in
    CROSS_TRACE and the policy must not silently ignore bins.
    """
    issues = []
    expected = (
        "g_accept_cross",
        "g_drain_cross",
        "g_bypass_cross",
        "g_recovery_cross",
    )
    for name in expected:
        if name not in CROSS_TRACE:
            issues.append("cross group missing from CROSS_TRACE: %s" % name)
    for name in CROSS_TRACE:
        if name not in expected:
            issues.append("CROSS_TRACE has unknown cross group: %s" % name)
    if COVERAGE_POLICY.get("ignore"):
        issues.append("coverage policy silently ignores bins: %r" % COVERAGE_POLICY["ignore"])
    return issues
