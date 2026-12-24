"""Functional coverage definitions and sampling contract for PipelineConnectPipe.

Scope
-----
This module implements only the functional coverage *definitions* and the
sampling interface used later by the environment/monitor.  It does not drive
the DUT, does not run tests and does not claim any functional PASS.

Behaviour groups follow the accepted design/verification specifications:

* ``G-ACCEPT``  -> R-READY-COUPLE, R-ACCEPT-LATCH
* ``G-PAYLOAD`` -> R-PAYLOAD-TRANSPARENT, R-OBS-EXPORT, R-FIELD-CONSUMER
* ``G-CORE``    -> R-LATENCY, R-HOLD, R-RELEASE-DRAIN, R-B2B-REPLACE
* ``G-TIMING``  -> R-CLOCK-SAMPLE, R-RESET-DATA, R-FLUSH-DATA
* ``G-RECOVERY``-> R-FLUSH-CANCEL, R-RESET-CLEAR, R-FLUSH-SCOPE
* ``G-ENV``     -> R-ENV-FIRE, R-ENV-HOLD
* ``G-VERIFY``  -> R-VERIFY-OPEN

Sampling rules
--------------
1. Direct pin observations (``SIGNAL_GROUP``) are bound with
   ``bind(trigger=RisingEdge(clock), fields=..., strategy="auto")``.  The
   monitor must sample ``io_in_ready`` and ``io_out_ready`` in the same cycle
   because ``io_in_ready`` is a combinational copy of ``io_out_ready``.
2. All category/result cover points are sampled by a monitor that first takes
   an immutable snapshot of the real DUT pins, then records the *comparison
   result* on the same consumer path.  ``io_rightOutFire`` is a one-cycle
   pulse, ``io_out_ready`` is a held back-pressure level, ``reset`` is an
   asynchronous level, ``io_isFlush`` is sampled on the rising edge, and
   ``io_in_ready`` must be compared combinationally with ``io_out_ready``.
3. No cover point reads a DUT internal register as expected data.  Identity
   and delay classification is computed from recorded port snapshots and the
   independent input history owned by the monitor/scoreboard.
4. Stimulus legality is a prerequisite: ``io_rightOutFire`` may be asserted
   only while ``io_out_valid & io_out_ready`` (OPEN-ENV-01), and the upstream
   must hold ``io_in_valid`` plus the 65 payload fields while blocked
   (OPEN-ENV-02).  Illegal environment probes are recorded as environment
   events, never as a DUT functional defect.
5. ``TRACE_GROUP`` is a non-captured self-check group (``capture=False``).  It
   only checks that every accepted checkpoint has a declared coverage point;
   it contributes no functional coverage credit.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


# ---------------------------------------------------------------------------
# Payload field inventory (provided document appendix A).  Keeping the exact
# 65 fields here makes the per-field comparison traceable to C-OBS-EXPORT.
# ---------------------------------------------------------------------------
PAYLOAD_FIELDS = (
    ("debugSerial", 1),
    ("exceptionVec_22", 1),
    ("exceptionVec_20", 1),
    ("exceptionVec_19", 1),
    ("exceptionVec_12", 1),
    ("exceptionVec_3", 1),
    ("exceptionVec_2", 1),
    ("exceptionVec_1", 1),
    ("satpFlushFirstFetchFault", 1),
    ("isFetchMalAddr", 1),
    ("trigger", 4),
    ("isRVC", 1),
    ("predTaken", 1),
    ("crossPageIPFFix", 1),
    ("ftqPtr_flag", 1),
    ("ftqPtr_value", 6),
    ("ftqOffset", 5),
    ("instr", 32),
    ("commitType", 2),
    ("srcType_0", 4),
    ("srcType_1", 4),
    ("srcType_2", 4),
    ("vlRen", 1),
    ("v0Ren", 1),
    ("lsrc_0", 6),
    ("lsrc_1", 6),
    ("lsrc_2", 6),
    ("ldest", 6),
    ("fuType", 32),
    ("fuOpType", 12),
    ("src12Rev", 1),
    ("rfWen", 1),
    ("fpWen", 1),
    ("vecWen", 1),
    ("v0Wen", 1),
    ("vlWen", 1),
    ("waitForward", 1),
    ("blockBackward", 1),
    ("flushPipe", 1),
    ("simple", 1),
    ("selImm", 4),
    ("imm", 32),
    ("frm", 3),
    ("vm", 1),
    ("vtype_illegal", 1),
    ("vtype_vma", 1),
    ("vtype_vta", 1),
    ("vtype_vsew", 3),
    ("vtype_vlmul", 3),
    ("oldVType_illegal", 1),
    ("oldVType_vma", 1),
    ("oldVType_vta", 1),
    ("oldVType_vsew", 3),
    ("oldVType_vlmul", 3),
    ("fflagsWen", 1),
    ("vxsatWen", 1),
    ("dirtyVs", 1),
    ("isMove", 1),
    ("uopIdx", 3),
    ("isVset", 1),
    ("firstUop", 1),
    ("lastUop", 1),
    ("isJ", 1),
    ("isJr", 1),
    ("numWB", 5),
    ("latency", 3),
)

assert len(PAYLOAD_FIELDS) == 66, "payload field inventory must contain 66 fields"


# ---------------------------------------------------------------------------
# Scenario traceability (verification spec section 3).  This is documentation
# and self-check data; it is not a claim that any scenario has executed.
# ---------------------------------------------------------------------------
SCENARIO_TRACE = {
    "S-READY-COUPLE": ("R-READY-COUPLE", "C-READY-COUPLE", "PipelineConnectPipe.accept"),
    "S-ACCEPT-EMPTY": ("R-ACCEPT-LATCH", "C-ACCEPT-LATCH", "PipelineConnectPipe.accept"),
    "S-ACCEPT-FULL-BLOCKED": ("R-ACCEPT-LATCH", "C-ACCEPT-LATCH", "PipelineConnectPipe.accept"),
    "S-ACCEPT-FULL-REPLACE": ("R-ACCEPT-LATCH", "C-ACCEPT-LATCH", "PipelineConnectPipe.accept"),
    "S-PAYLOAD-ALL0": ("R-PAYLOAD-TRANSPARENT", "C-PAYLOAD", "PipelineConnectPipe.payload"),
    "S-PAYLOAD-ALL1": ("R-PAYLOAD-TRANSPARENT", "C-PAYLOAD", "PipelineConnectPipe.payload"),
    "S-PAYLOAD-MIXED": ("R-PAYLOAD-TRANSPARENT", "C-PAYLOAD", "PipelineConnectPipe.payload"),
    "S-PAYLOAD-FLUSHPIPE": ("R-PAYLOAD-TRANSPARENT", "C-PAYLOAD", "PipelineConnectPipe.payload"),
    "S-LATENCY-EMPTY": ("R-LATENCY", "C-LATENCY", "PipelineConnectPipe.core"),
    "S-LATENCY-AFTER-DRAIN": ("R-LATENCY", "C-LATENCY", "PipelineConnectPipe.core"),
    "S-HOLD-1BEAT": ("R-HOLD", "C-HOLD", "PipelineConnectPipe.core"),
    "S-HOLD-MULTIBEAT": ("R-HOLD", "C-HOLD", "PipelineConnectPipe.core"),
    "S-HOLD-READY-NOFIRE": ("R-HOLD", "C-HOLD", "PipelineConnectPipe.core"),
    "S-RELEASE-DRAIN": ("R-RELEASE-DRAIN", "C-RELEASE-DRAIN", "PipelineConnectPipe.core"),
    "S-B2B-SINGLE": ("R-B2B-REPLACE", "C-B2B", "PipelineConnectPipe.core"),
    "S-B2B-MULTI": ("R-B2B-REPLACE", "C-B2B", "PipelineConnectPipe.core"),
    "S-FLUSH-FULL": ("R-FLUSH-CANCEL", "C-FLUSH", "PipelineConnectPipe.recovery"),
    "S-FLUSH-EMPTY": ("R-FLUSH-CANCEL", "C-FLUSH", "PipelineConnectPipe.recovery"),
    "S-FLUSH-SAME-CYCLE-ACCEPT": ("R-FLUSH-CANCEL", "C-FLUSH", "PipelineConnectPipe.recovery"),
    "S-FLUSH-PRIORITY-CONSUME": ("R-FLUSH-CANCEL", "C-FLUSH", "PipelineConnectPipe.recovery"),
    "S-RESET-CLEAR-VALID1": ("R-RESET-CLEAR", "C-RESET", "PipelineConnectPipe.recovery"),
    "S-RESET-CLEAR-VALID0": ("R-RESET-CLEAR", "C-RESET", "PipelineConnectPipe.recovery"),
    "S-RESET-CLEAR-HANDSHAKE": ("R-RESET-CLEAR", "C-RESET", "PipelineConnectPipe.recovery"),
    "S-RESET-RELEASE-FIRST": ("R-RESET-CLEAR", "C-RESET", "PipelineConnectPipe.recovery"),
    "S-CLOCK-POSEDGE": ("R-CLOCK-SAMPLE", "C-CLOCK", "PipelineConnectPipe.timing"),
    "S-CLOCK-NEGEDGE": ("R-CLOCK-SAMPLE", "C-CLOCK", "PipelineConnectPipe.timing"),
    "S-CLOCK-RESET-ASYNC": ("R-CLOCK-SAMPLE", "C-CLOCK", "PipelineConnectPipe.timing"),
    "S-RESET-DATA-RESIDUAL": ("R-RESET-DATA", "C-RESET-DATA", "PipelineConnectPipe.timing"),
    "S-RESET-DATA-HANDSHAKE": ("R-RESET-DATA", "C-RESET-DATA", "PipelineConnectPipe.timing"),
    "S-FLUSH-DATA-SAME-CYCLE-ACCEPT": ("R-FLUSH-DATA", "C-FLUSH-DATA", "PipelineConnectPipe.timing"),
    "S-OBS-EXPORT": ("R-OBS-EXPORT", "C-OBS-EXPORT", "PipelineConnectPipe.payload"),
    "S-FIELD-CONSUMER": ("R-FIELD-CONSUMER", "C-FIELD-CONSUMER", "PipelineConnectPipe.payload"),
    "S-FLUSH-SCOPE": ("R-FLUSH-SCOPE", "C-FLUSH-SCOPE", "PipelineConnectPipe.recovery"),
    "S-ENV-FIRE-LEGAL": ("R-ENV-FIRE", "C-ENV-FIRE", "PipelineConnectPipe.env"),
    "S-ENV-FIRE-ILLEGAL": ("R-ENV-FIRE", "C-ENV-FIRE", "PipelineConnectPipe.env"),
    "S-ENV-HOLD-BACKPRESSURE": ("R-ENV-HOLD", "C-ENV-HOLD", "PipelineConnectPipe.env"),
    "S-ENV-HOLD-VIOLATION": ("R-ENV-HOLD", "C-ENV-HOLD", "PipelineConnectPipe.env"),
    "S-VERIFY-OPEN": ("R-VERIFY-OPEN", "C-VERIFY-OPEN", "PipelineConnectPipe.trace"),
}

CHECKPOINTS = tuple(sorted({entry[1] for entry in SCENARIO_TRACE.values()}))
assert len(CHECKPOINTS) == 18, "expected the 18 accepted checkpoints"
assert len(SCENARIO_TRACE) == 38, "expected the 38 accepted scenarios"


GROUP_REQUIREMENTS = {
    "PipelineConnectPipe.accept": ("G-ACCEPT", ("R-READY-COUPLE", "R-ACCEPT-LATCH")),
    "PipelineConnectPipe.payload": (
        "G-PAYLOAD",
        ("R-PAYLOAD-TRANSPARENT", "R-OBS-EXPORT", "R-FIELD-CONSUMER"),
    ),
    "PipelineConnectPipe.core": (
        "G-CORE",
        ("R-LATENCY", "R-HOLD", "R-RELEASE-DRAIN", "R-B2B-REPLACE"),
    ),
    "PipelineConnectPipe.timing": (
        "G-TIMING",
        ("R-CLOCK-SAMPLE", "R-RESET-DATA", "R-FLUSH-DATA"),
    ),
    "PipelineConnectPipe.recovery": (
        "G-RECOVERY",
        ("R-FLUSH-CANCEL", "R-RESET-CLEAR", "R-FLUSH-SCOPE"),
    ),
    "PipelineConnectPipe.env": ("G-ENV", ("R-ENV-FIRE", "R-ENV-HOLD")),
    "PipelineConnectPipe.signal": ("G-ACCEPT/G-CORE", ("R-READY-COUPLE", "R-HOLD", "R-FLUSH-CANCEL")),
    "PipelineConnectPipe.trace": ("G-VERIFY", ("R-VERIFY-OPEN",)),
}


SAMPLING_CONTRACT = {
    "PipelineConnectPipe.signal": {
        "checkpoints": ("C-READY-COUPLE", "C-HOLD", "C-RELEASE-DRAIN", "C-FLUSH", "C-RESET"),
        "trigger": "RisingEdge(clock) via bind(trigger=..., fields=...)",
        "snapshot_fields": (
            "in_ready", "out_ready", "in_valid", "out_valid",
            "right_out_fire", "is_flush", "reset",
        ),
        "comparison_location": "environment monitor on the same sampled edge",
        "legal_stimulus": "legal upstream/downstream/control drives used by the scenario matrix",
    },
    "PipelineConnectPipe.accept": {
        "checkpoints": ("C-READY-COUPLE", "C-ACCEPT-LATCH", "C-LATENCY"),
        "trigger": "accept edge (io_in_valid & io_out_ready & ~io_isFlush)",
        "snapshot_fields": (
            "io_in_valid", "io_in_ready", "io_out_ready", "io_isFlush",
            "io_out_valid", "io_out_bits_*", "accepted_input_snapshot",
        ),
        "comparison_location": "monitor saves the pre-edge input snapshot, then compares next posedge",
        "legal_stimulus": "S-READY-COUPLE, S-ACCEPT-EMPTY, S-ACCEPT-FULL-BLOCKED, S-ACCEPT-FULL-REPLACE",
    },
    "PipelineConnectPipe.payload": {
        "checkpoints": ("C-PAYLOAD", "C-OBS-EXPORT", "C-FIELD-CONSUMER"),
        "trigger": "output-valid posedge following an accepted transaction",
        "snapshot_fields": ("io_out_bits_<all 65 fields>", "accepted_input_snapshot"),
        "comparison_location": "scoreboard per-field bit-exact comparison after the monitor sample",
        "legal_stimulus": "S-PAYLOAD-ALL0, S-PAYLOAD-ALL1, S-PAYLOAD-MIXED, S-PAYLOAD-FLUSHPIPE, S-OBS-EXPORT",
    },
    "PipelineConnectPipe.core": {
        "checkpoints": ("C-LATENCY", "C-HOLD", "C-RELEASE-DRAIN", "C-B2B"),
        "trigger": "each accept/consume/hold posedge and the following posedge",
        "snapshot_fields": (
            "io_out_valid", "io_out_bits_*", "io_out_ready", "io_rightOutFire",
            "accepted_input_history", "consumed_identity_history",
        ),
        "comparison_location": "monitor/scoreboard compares presentation, hold and replacement history",
        "legal_stimulus": "S-LATENCY-*, S-HOLD-*, S-RELEASE-DRAIN, S-B2B-*",
    },
    "PipelineConnectPipe.timing": {
        "checkpoints": ("C-CLOCK", "C-RESET-DATA", "C-FLUSH-DATA"),
        "trigger": "posedge, negedge, and asynchronous reset assertion events",
        "snapshot_fields": (
            "io_out_valid", "io_out_bits_*", "reset", "clock",
            "previous_edge_snapshot", "accepted_input_snapshot",
        ),
        "comparison_location": "monitor compares state before/after the named edge or async reset event",
        "legal_stimulus": "S-CLOCK-*, S-RESET-DATA-*, S-FLUSH-DATA-SAME-CYCLE-ACCEPT",
    },
    "PipelineConnectPipe.recovery": {
        "checkpoints": ("C-FLUSH", "C-RESET", "C-FLUSH-SCOPE"),
        "trigger": "io_isFlush/reset sample event and the following posedge",
        "snapshot_fields": (
            "io_isFlush", "reset", "io_out_valid", "io_out_bits_*",
            "io_rightOutFire", "accepted_input_snapshot",
        ),
        "comparison_location": "monitor checks cancellation, priority and post-release first transaction",
        "legal_stimulus": "S-FLUSH-*, S-RESET-*, S-FLUSH-SCOPE",
    },
    "PipelineConnectPipe.env": {
        "checkpoints": ("C-ENV-FIRE", "C-ENV-HOLD"),
        "trigger": "every sampled posedge while legal stimulus is applied",
        "snapshot_fields": (
            "io_rightOutFire", "io_out_valid", "io_out_ready",
            "io_in_valid", "io_in_bits_* (held-payload stability)",
        ),
        "comparison_location": "monitor implication/hold checks; violations recorded as environment issues",
        "legal_stimulus": "S-ENV-FIRE-LEGAL, S-ENV-HOLD-BACKPRESSURE",
    },
    "PipelineConnectPipe.trace": {
        "checkpoints": CHECKPOINTS,
        "trigger": "coverage model self-check (capture=False, no functional credit)",
        "snapshot_fields": ("checkpoint_id", "requirement_id", "group_name", "declared_point"),
        "comparison_location": "coverage module self-check / traceability_manifest()",
        "legal_stimulus": "static model metadata; not a DUT stimulus",
    },
}


def _bins(mapping):
    """Convert ``label -> integer code`` into Toffee value bins."""
    return {label: Bin.values(value) for label, value in mapping.items()}


def _point(name, mapping, description):
    return CoverPointDef(name, _bins(mapping), description=description)


_GROUP_CAPTURE = {}


def _group(name, points, capture=True):
    _GROUP_CAPTURE[name] = bool(capture)
    return CoverGroupDef(name, tuple(points))


# ---------------------------------------------------------------------------
# G-ACCEPT: ready coupling (combinational) and accept/latch/replace classes.
# The monitor records io_in_ready and io_out_ready from the same sample cycle,
# and only marks accept_* after it has saved the independent input snapshot.
# ---------------------------------------------------------------------------
ACCEPT_GROUP = _group(
    "PipelineConnectPipe.accept",
    (
        _point(
            "ready_combo",
            {"00": 0, "01": 1, "10": 2, "11": 3},
            "C-READY-COUPLE / S-READY-COUPLE: code=(io_in_ready<<1)|io_out_ready "
            "sampled on the same posedge clock; legal expected codes are 0 (00) "
            "and 3 (11), mismatch codes 1/2 are monitor-detected violations.",
        ),
        _point(
            "ready_relation",
            {"mismatch": 0, "equal": 1},
            "C-READY-COUPLE: monitor compares io_in_ready==io_out_ready every "
            "sampled cycle; equality expected for all four valid/ready contexts.",
        ),
        _point(
            "accept_event",
            {"no_accept": 0, "accept_empty": 1, "accept_blocked": 2, "accept_replace": 3},
            "C-ACCEPT-LATCH / S-ACCEPT-EMPTY / S-ACCEPT-FULL-BLOCKED / "
            "S-ACCEPT-FULL-REPLACE: classifies acceptance as "
            "(io_in_valid & io_out_ready & ~io_isFlush) on the accept edge; "
            "blocked marks io_in_valid=1 with io_out_ready=0; replace marks "
            "same-cycle io_rightOutFire plus a new legal entry handshake.",
        ),
        _point(
            "accept_latency",
            {"same_cycle_bypass": 0, "next_cycle_present": 1, "duplicate": 2, "missing": 3},
            "C-ACCEPT-LATCH / C-LATENCY: monitor compares the saved accept-edge "
            "65-field snapshot with io_out_valid/io_out_bits on the next posedge; "
            "only next_cycle_present is correct, and no same-cycle bypass is allowed.",
        ),
        _point(
            "accept_handshake",
            {"in_valid_only": 0, "out_ready_only": 1, "both": 2, "neither": 3},
            "C-ACCEPT-LATCH: handshake coverage for the four io_in_valid x "
            "io_out_ready contexts with io_isFlush=0.",
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-PAYLOAD: transparency classes and one bit-exact comparison point per field.
# The monitor saves the accept-edge 65-field input snapshot; on the output
# valid posedge it compares every io_out_bits_<field> with that snapshot.
# ---------------------------------------------------------------------------
def _payload_field_points():
    points = []
    for field, width in PAYLOAD_FIELDS:
        points.append(
            _point(
                "field_" + field,
                {"mismatch": 0, "match": 1},
                "C-PAYLOAD / C-OBS-EXPORT / S-OBS-EXPORT: bit-exact comparison of "
                "io_out_bits_%s (%d bit) against the independent accept-edge "
                "snapshot; mismatch covers truncation, mask or field crossing."
                % (field, width),
            )
        )
    return points


PAYLOAD_GROUP = _group(
    "PipelineConnectPipe.payload",
    (
        _point(
            "payload_class",
            {"all_zero": 0, "all_ones": 1, "mixed": 2, "flushpipe_payload": 3},
            "C-PAYLOAD / S-PAYLOAD-ALL0 / S-PAYLOAD-ALL1 / S-PAYLOAD-MIXED / "
            "S-PAYLOAD-FLUSHPIPE: legal payload class driven and compared on the "
            "matching output transaction; flushpipe_payload is io_in_bits_flushPipe=1 "
            "carried as data with io_isFlush=0.",
        ),
        _point(
            "field_export",
            {"missing_or_mismatch": 0, "same_name_width": 1},
            "C-OBS-EXPORT / S-OBS-EXPORT: static export check for same-name, "
            "same-width entry/output fields and one writer/one reader per field; "
            "the 65-field tuple above is the traceable inventory.",
        ),
        _point(
            "consumer_contract",
            {"missing": 0, "available": 1},
            "C-FIELD-CONSUMER / S-FIELD-CONSUMER: open consumer-precision item; "
            "available is only recorded after an independent consumer contract "
            "is supplied. Missing must not be reported as PASS.",
        ),
    )
    + tuple(_payload_field_points()),
)


# ---------------------------------------------------------------------------
# G-CORE: latency, hold, release and same-cycle replacement classes.
# All classes are derived from the monitor's independent accepted/consumed
# sequence; no internal valid/data register is read.
# ---------------------------------------------------------------------------
CORE_GROUP = _group(
    "PipelineConnectPipe.core",
    (
        _point(
            "latency_class",
            {"empty_accept": 0, "after_drain_accept": 1, "same_cycle_bypass": 2, "wrong_delay": 3},
            "C-LATENCY / S-LATENCY-EMPTY / S-LATENCY-AFTER-DRAIN: "
            "empty_accept and after_drain_accept are legal histories; the monitor "
            "records the accept edge and checks presentation exactly on the next "
            "posedge, rejecting same_cycle_bypass and wrong_delay.",
        ),
        _point(
            "hold_class",
            {"one_beat": 0, "multi_beat": 1, "ready_no_fire": 2, "hold_broken": 3},
            "C-HOLD / S-HOLD-1BEAT / S-HOLD-MULTIBEAT / S-HOLD-READY-NOFIRE: "
            "one_beat and multi_beat are io_out_ready=0 back-pressure samples; "
            "ready_no_fire is io_out_ready=1 with io_rightOutFire=0; the monitor "
            "compares io_out_valid and all 65 payload fields each held cycle.",
        ),
        _point(
            "release_class",
            {"drained": 0, "not_drained": 1},
            "C-RELEASE-DRAIN / S-RELEASE-DRAIN: io_rightOutFire=1 on a valid/ready "
            "output with no same-cycle accept must make the next posedge "
            "io_out_valid=0; not_drained is a monitor-detected failure class.",
        ),
        _point(
            "b2b_class",
            {"single_replace": 0, "multi_replace": 1, "empty_bubble": 2, "stale_payload": 3},
            "C-B2B / S-B2B-SINGLE / S-B2B-MULTI: same-cycle io_rightOutFire and "
            "entry accept must replace payload with the new snapshot on the next "
            "posedge without a bubble; empty_bubble and stale_payload are failures.",
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-TIMING: edge sampling, asynchronous reset and flush data-path behaviour.
# Clock/reset points are sampled by the monitor at the exact event of interest
# (posedge, negedge, or asynchronous reset assertion), not by reading internals.
# ---------------------------------------------------------------------------
TIMING_GROUP = _group(
    "PipelineConnectPipe.timing",
    (
        _point(
            "clock_edge",
            {
                "posedge_update": 0,
                "posedge_hold": 1,
                "negedge_stable": 2,
                "negedge_changed": 3,
                "async_reset": 4,
            },
            "C-CLOCK / S-CLOCK-POSEDGE / S-CLOCK-NEGEDGE / S-CLOCK-RESET-ASYNC: "
            "posedge_update and posedge_hold describe legal rising-edge updates "
            "and holds; negedge_stable is required and negedge_changed is a "
            "violation; async_reset records reset assertion between clock edges.",
        ),
        _point(
            "reset_data",
            {
                "residual_hidden": 0,
                "residual_present": 1,
                "handshake_write_hidden": 2,
                "handshake_escape": 3,
            },
            "C-RESET-DATA / S-RESET-DATA-RESIDUAL / S-RESET-DATA-HANDSHAKE: "
            "reset clears only the valid bit; the monitor checks that residual "
            "payload never appears while io_out_valid=0 and that a reset-same-cycle "
            "entry handshake writes payload but never becomes visible.",
        ),
        _point(
            "flush_data",
            {
                "same_cycle_cancelled": 0,
                "same_cycle_escape": 1,
                "cancelled_replayed": 2,
                "subsequent_correct": 3,
            },
            "C-FLUSH-DATA / S-FLUSH-DATA-SAME-CYCLE-ACCEPT: io_isFlush=1 with a "
            "same-cycle entry handshake must cancel the accepted payload so it "
            "never appears valid; a later transaction must compare correctly.",
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-RECOVERY: flush scope/priority and reset clear/release classes.
# ---------------------------------------------------------------------------
RECOVERY_GROUP = _group(
    "PipelineConnectPipe.recovery",
    (
        _point(
            "flush_class",
            {
                "full": 0,
                "empty": 1,
                "same_cycle_accept": 2,
                "priority_consume": 3,
                "not_cancelled": 4,
                "replayed": 5,
            },
            "C-FLUSH / S-FLUSH-FULL / S-FLUSH-EMPTY / S-FLUSH-SAME-CYCLE-ACCEPT / "
            "S-FLUSH-PRIORITY-CONSUME: io_isFlush is a rising-edge sampled level; "
            "the next posedge must have io_out_valid=0, with flush priority over "
            "same-cycle accept and consume.",
        ),
        _point(
            "reset_class",
            {"valid0": 0, "valid1": 1, "handshake": 2, "release_first": 3, "not_cleared": 4},
            "C-RESET / S-RESET-CLEAR-VALID0 / S-RESET-CLEAR-VALID1 / "
            "S-RESET-CLEAR-HANDSHAKE / S-RESET-RELEASE-FIRST: reset is an "
            "asynchronous active-high level; valid must clear immediately and the "
            "first legal accept after release must appear exactly one cycle later.",
        ),
        _point(
            "flush_scope",
            {"whole_stage": 0, "partial_or_replay_unsupported": 1},
            "C-FLUSH-SCOPE / S-FLUSH-SCOPE: open system-level scope item; only "
            "whole-stage cancel is observed. Partial flush/replay remains "
            "unsupported/open and is not reported as PASS.",
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-ENV: environment-assumption observations.  These are monitor checks over
# legal stimulus, not DUT defect classes (OPEN-ENV-01 / OPEN-ENV-02).
# ---------------------------------------------------------------------------
ENV_GROUP = _group(
    "PipelineConnectPipe.env",
    (
        _point(
            "fire_consistency",
            {"legal_fire": 0, "illegal_fire": 1},
            "C-ENV-FIRE / S-ENV-FIRE-LEGAL / S-ENV-FIRE-ILLEGAL: monitor checks "
            "io_rightOutFire -> (io_out_valid & io_out_ready) each sampled cycle; "
            "an illegal combination is an environment issue, not a DUT defect.",
        ),
        _point(
            "hold_consistency",
            {"stable": 0, "changed_while_blocked": 1},
            "C-ENV-HOLD / S-ENV-HOLD-BACKPRESSURE / S-ENV-HOLD-VIOLATION: while "
            "io_in_valid=1 and io_in_ready=0 the monitor must see stable io_in_valid "
            "and stable 65 payload fields; violations are environment issues.",
        ),
    ),
)


# ---------------------------------------------------------------------------
# Signal-phase group: pins observed directly on each rising edge.  This group
# is bound to the real DUT pins by ``bind_signal_execution``.  Asynchronous
# reset samples are fed by the monitor through ``sample_async_reset`` because
# they may occur between rising edges.
# ---------------------------------------------------------------------------
SIGNAL_GROUP = _group(
    "PipelineConnectPipe.signal",
    (
        _point("in_ready", {"low": 0, "high": 1},
               "C-READY-COUPLE: combinational io_in_ready level on the sample edge."),
        _point("out_ready", {"low": 0, "high": 1},
               "C-READY-COUPLE / C-HOLD: io_out_ready back-pressure held level."),
        _point("in_valid", {"low": 0, "high": 1},
               "C-ACCEPT-LATCH / C-ENV-HOLD: entry valid level."),
        _point("out_valid", {"low": 0, "high": 1},
               "C-ACCEPT-LATCH / C-HOLD / C-RELEASE-DRAIN: output transaction valid level."),
        _point("right_out_fire", {"low": 0, "high": 1},
               "C-RELEASE-DRAIN / C-B2B / C-ENV-FIRE: one-cycle consume pulse."),
        _point("is_flush", {"low": 0, "high": 1},
               "C-FLUSH / C-FLUSH-DATA: io_isFlush level sampled on the rising edge."),
        _point("reset", {"low": 0, "high": 1},
               "C-RESET / C-CLOCK: asynchronous active-high reset level."),
    ),
)


# ---------------------------------------------------------------------------
# Non-captured traceability self-check group.  One point per accepted
# checkpoint; the self-check samples whether the checkpoint is mapped to one
# of the formal groups.  This produces no functional coverage credit.
# ---------------------------------------------------------------------------
TRACE_GROUP = _group(
    "PipelineConnectPipe.trace",
    tuple(
        _point(
            "checkpoint_" + checkpoint.replace("-", "_"),
            {"missing": 0, "mapped": 1},
            "Self-check only (%s): verifies this accepted checkpoint has a formal "
            "coverage point/bin and a declared requirement/behavior group; it does "
            "not prove any DUT behaviour." % checkpoint,
        )
        for checkpoint in CHECKPOINTS
    ),
    capture=False,
)


GROUPS = (
    SIGNAL_GROUP,
    ACCEPT_GROUP,
    PAYLOAD_GROUP,
    CORE_GROUP,
    TIMING_GROUP,
    RECOVERY_GROUP,
    ENV_GROUP,
    TRACE_GROUP,
)

GROUPS_BY_NAME = {group.name: group for group in GROUPS}

CAPTURED_GROUPS = tuple(group for group in GROUPS if group is not TRACE_GROUP)
SELF_CHECK_GROUPS = (TRACE_GROUP,)


# ---------------------------------------------------------------------------
# Sampling interface.
# ---------------------------------------------------------------------------
SIGNAL_FIELD_NAMES = (
    "in_ready",
    "out_ready",
    "in_valid",
    "out_valid",
    "right_out_fire",
    "is_flush",
    "reset",
)


def instantiate_group(name, instance_name=None, capture=None):
    """Return a runtime group instance for a declared cover group."""
    group_def = GROUPS_BY_NAME[name]
    if capture is None:
        capture = _GROUP_CAPTURE.get(name, True)
    return group_def.instantiate(instance_name or name, capture=bool(capture))


def bind_signal_group(clock, pins):
    """Instantiate and bind ``SIGNAL_GROUP`` to real pins on the rising edge."""
    fields = {name: pins[name] for name in SIGNAL_FIELD_NAMES}
    group = instantiate_group("PipelineConnectPipe.signal")
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return group


def bind_signal_execution(backend, clock, pins):
    """Bind ``SIGNAL_GROUP`` to the real DUT pins on the rising clock edge.

    ``pins`` maps ``SIGNAL_FIELD_NAMES`` to the real DUT port handles owned by
    the environment (already bound to the native DUT instance).  The returned
    ``Execution`` is registered by the environment in a later stage; this
    function itself does not advance the simulation.
    """
    return Execution(backend, coverage=[bind_signal_group(clock, pins)])


def sample_async_reset(group, reset_level):
    """Record an asynchronous reset-level observation between clock edges.

    Called by the monitor only when reset actually asserts/releases, so the
    sample is not silently shifted to the next rising edge.
    """
    group.sample({"reset": 1 if reset_level else 0})


def sample_transaction(group, snapshot):
    """Record a monitor/scoreboard classified observation.

    ``snapshot`` is an immutable dictionary whose keys are the declared point
    names of ``group``; values are the integer codes defined by the bins.  The
    monitor must call this *after* it has made the independent comparison.  It
    must never pass a DUT internal register value as expected data.
    """
    group.sample(dict(snapshot))


def traceability_manifest():
    """Return the group/requirement/checkpoint mapping for self-checking."""
    return {
        "groups": {name: GROUP_REQUIREMENTS[name] for name in GROUP_REQUIREMENTS},
        "scenarios": dict(SCENARIO_TRACE),
        "checkpoints": CHECKPOINTS,
        "sampling_contract": dict(SAMPLING_CONTRACT),
        "payload_fields": tuple(name for name, _ in PAYLOAD_FIELDS),
    }


__all__ = [
    "Bin",
    "CoverGroupDef",
    "CoverPointDef",
    "Execution",
    "RisingEdge",
    "PAYLOAD_FIELDS",
    "SCENARIO_TRACE",
    "CHECKPOINTS",
    "GROUP_REQUIREMENTS",
    "SAMPLING_CONTRACT",
    "ACCEPT_GROUP",
    "PAYLOAD_GROUP",
    "CORE_GROUP",
    "TIMING_GROUP",
    "RECOVERY_GROUP",
    "ENV_GROUP",
    "SIGNAL_GROUP",
    "TRACE_GROUP",
    "GROUPS",
    "GROUPS_BY_NAME",
    "CAPTURED_GROUPS",
    "SELF_CHECK_GROUPS",
    "instantiate_group",
    "bind_signal_group",
    "bind_signal_execution",
    "sample_async_reset",
    "sample_transaction",
    "traceability_manifest",
]
