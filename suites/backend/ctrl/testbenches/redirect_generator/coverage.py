"""RedirectGenerator functional coverage model (stage 7.1 coverage group creation).

This module is the single source of the functional coverage definitions for the
RedirectGenerator unit-test project. It implements the eight behaviour-family
cover groups declared by the design specification
(ut_project/docs/spec/design/RedirectGenerator.md, behaviour_groups and
coverage_audit) plus three private self-check groups used for local sampling and
assertions.

Design rules honoured here:

- Formal groups G-INPUT, G-SELECT, G-GATING, G-PIPELINE, G-FLUSH-SUPPRESS,
  G-FLUSH-WINDOW, G-ROBFLUSH and G-RESET map one-to-one to the eight behaviour
  families; requirement IDs and functional-point IDs are never renumbered.
- Contract-forbidden outcome values (for example both-source selection, mixed
  common fields, repeated presentation or retained reset state) are declared as
  illegal bins: they remain visible and raise if a DUT ever produces them, but
  they are excluded from the scored legal-outcome goal.
- The open requirements R-LEVEL-BOUNDARY and R-XSTATE keep explicit ignored
  bins (level0_same_index_open, has_x_open). They are still declared and
  recorded, but are not scored until external evidence makes them decidable;
  no open observation is converted into a pass claim.
- Self-check groups AUX-INPUT-STABLE, AUX-SELECT-ORACLE and AUX-WINDOW-MODEL are
  instantiated with capture=False. They are sampled locally and asserted, and
  therefore do not appear in the formal functional-coverage JSON.
- Sampling is manual: a scenario computes point values from observed DUT
  behaviour and calls sample_group / sample_formal_observation. This module does
  not run the DUT and does not claim any pass or fail; execution of the sampling
  path is verified in later environment and test stages.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef

__all__ = [
    "EXU_SPECIAL_FIELDS",
    "COMMON_FIELDS",
    "FORMAL_GROUPS",
    "AUX_GROUPS",
    "ALL_GROUPS",
    "GROUP_METADATA",
    "SAMPLE_FIELDS",
    "REQUIREMENT_TO_GROUPS",
    "FP_TO_GROUP",
    "COVERAGE_TARGET_TO_GROUPS",
    "flag_pair_code",
    "isformer_code",
    "value_boundary_code",
    "cmp_bit",
    "select_decision_code",
    "select_oracle",
    "select_tie_class",
    "input_source_class",
    "special_profile_code",
    "marker_combo_code",
    "suppress_reason_code",
    "window_stage_code",
    "input_points",
    "select_points",
    "gating_points",
    "pipeline_points",
    "flush_suppress_points",
    "flush_window_points",
    "robflush_points",
    "reset_points",
    "aux_input_points",
    "aux_select_points",
    "aux_window_points",
    "CHECKPOINT_COVERAGE",
    "CHECKPOINT_IDS",
    "CK_FP_TO_GROUP",
    "GROUP_CHECKPOINTS",
    "COVERAGE_MODEL_AUDIT",
    "validate_group_definitions",
    "instantiate_formal",
    "instantiate_aux",
    "instantiate_all",
    "sample_group",
    "sample_checkpoint",
    "sample_formal_observation",
    "record_aux_result",
    "assert_aux_clean",
    "reset_aux_state",
]

# ---------------------------------------------------------------------------
# Field groups from the design specification (R-GATING / FP-GATING-*).
# These names are used only for documentation and by later comparison helpers;
# coverage sampling itself uses classifier results, not raw DUT attributes.
# ---------------------------------------------------------------------------

EXU_SPECIAL_FIELDS = (
    "canTrain",
    "taken",
    "attribute.branchType",
    "attribute.rasAction",
    "backendIGPF",
    "backendIPF",
    "backendIAF",
    "interrupt",
    "isMisPred",
    "fullTarget",
    "satpFlush",
    "debugIsCtrl",
)

COMMON_FIELDS = (
    "ftqIdx.flag",
    "ftqIdx.value",
    "pc",
    "ftqOffset",
    "isRVC",
    "target",
    "level",
    "robIdx.flag",
    "robIdx.value",
    "robIdx.isFormer",
    "stFtqIdx.flag",
    "stFtqIdx.value",
    "stFtqOffset",
    "stIsRVC",
)

# ---------------------------------------------------------------------------
# Classifiers shared by formal sampling and the self-check oracles.
# ---------------------------------------------------------------------------


def flag_pair_code(flag_exu, flag_replay):
    """Return the two-bit EXU/replay robIdx.flag pair as text."""
    return str(int(bool(flag_exu))) + str(int(bool(flag_replay)))


def isformer_code(exu_isformer, replay_isformer):
    """Return the two-bit EXU/replay robIdx.isFormer pair as text."""
    return str(int(bool(exu_isformer))) + str(int(bool(replay_isformer)))


def value_boundary_code(value_exu, value_replay):
    """Classify the robIdx.value relation seen by the comparator."""
    if value_exu > value_replay:
        return "exu_gt"
    if value_exu < value_replay:
        return "exu_lt"
    return "exu_eq"


def cmp_bit(flag_exu, flag_replay, value_exu, value_replay):
    """Return the comparator bit of P-OLDEST-SELECT (0 selects EXU side)."""
    return int(bool(flag_exu) ^ bool(flag_replay) ^ (value_exu > value_replay))


def select_decision_code(exu_valid, replay_valid, cmp):
    """Return which source the acceptance condition chooses."""
    exu_valid = bool(exu_valid)
    replay_valid = bool(replay_valid)
    cmp = bool(cmp)
    exu_selected = exu_valid and ((not replay_valid) or (not cmp))
    replay_selected = replay_valid and ((not exu_valid) or cmp)
    if exu_selected and not replay_selected:
        return "exu"
    if replay_selected and not exu_selected:
        return "replay"
    if not exu_selected and not replay_selected:
        return "none"
    return "both"


def select_oracle(exu_valid, replay_valid, flag_exu, flag_replay,
                  value_exu, value_replay, exu_isformer, replay_isformer):
    """Independent reimplementation of the P-OLDEST-SELECT comparison.

    The tie-break rule is applied explicitly rather than derived from the
    single comparator expression, so a DUT that ignores the same-index
    isFormer clause is still detected by the auxiliary oracle.
    """
    cmp = cmp_bit(flag_exu, flag_replay, value_exu, value_replay)
    same_index = (flag_exu == flag_replay) and (value_exu == value_replay)
    if same_index and (not bool(exu_isformer)) and bool(replay_isformer):
        cmp = 1
    return select_decision_code(exu_valid, replay_valid, cmp)


def select_tie_class(exu_valid, replay_valid, flag_exu, flag_replay,
                     value_exu, value_replay, exu_isformer, replay_isformer):
    """Classify the arbitration situation for G-SELECT sampling."""
    if not exu_valid and not replay_valid:
        return "none"
    if exu_valid and not replay_valid:
        return "single_exu"
    if replay_valid and not exu_valid:
        return "single_replay"
    same_index = (flag_exu == flag_replay) and (value_exu == value_replay)
    if same_index and (not bool(exu_isformer)) and bool(replay_isformer):
        return "tie_former_pref"
    if same_index and (bool(exu_isformer) == bool(replay_isformer)):
        return "tie_exu_priority"
    if (flag_exu != flag_replay) or (value_exu != value_replay):
        if cmp_bit(flag_exu, flag_replay, value_exu, value_replay):
            return "replay_older"
        return "exu_older"
    return "other"


def input_source_class(exu_valid, replay_valid):
    """Classify which sources present valid data on the sampling edge."""
    if exu_valid and replay_valid:
        return "both"
    if exu_valid:
        return "exu_only"
    if replay_valid:
        return "replay_only"
    return "none"


def special_profile_code(zero_all, passthrough):
    """Classify the twelve EXU-special output fields against the selected source."""
    if zero_all and not passthrough:
        return "zero_all"
    if passthrough and not zero_all:
        return "passthrough"
    return "mixed"


def marker_combo_code(is_from_load, debug_is_mem_vio):
    """Return the two-bit isFromLoad/debugIsMemVio marker combination."""
    return str(int(bool(is_from_load))) + str(int(bool(debug_is_mem_vio)))


def suppress_reason_code(level, same_index, same_former, ring_not_older,
                         former_rule, level0_same):
    """Classify the first matching R-FLUSH-SUPPRESS condition.

    The three confirmed conditions are checked in specification order. The
    level=0 same-index boundary is reported separately and stays open; it is
    not silently folded into the confirmed suppression reasons.
    """
    if level0_same:
        return "level0_same_index_open"
    if int(level) == 1 and same_index and same_former:
        return "same_level1_same_index"
    if ring_not_older:
        return "ring_not_older"
    if former_rule:
        return "former_rule"
    return "not_suppressed"


def window_stage_code(counter, flushafter_valid):
    """Classify the flushAfter counter stage, including the closed window."""
    if not flushafter_valid:
        return "off"
    if counter is None:
        return "other"
    if counter == 7:
        return "stage_7"
    if counter == 3:
        return "stage_3"
    if counter == 1:
        return "stage_1"
    if counter == 0:
        return "stage_0"
    return "other"


# ---------------------------------------------------------------------------
# Bin value tables.
# ---------------------------------------------------------------------------

FLAG_VALUE_RELATIONS = tuple(
    fp + "_" + vr
    for fp in ("00", "01", "10", "11")
    for vr in ("exu_gt", "exu_lt", "exu_eq")
)
ISFORMER_RELATIONS = ("00", "01", "10", "11")
SELECTED_SOURCES = ("exu", "replay", "none", "both")
MARKER_COMBOS = ("00", "01", "10", "11")
COUNTER_STAGES = ("stage_7", "stage_3", "stage_1", "stage_0", "off", "other")


def _values_point(name, values, description, *, illegal=(), ignore=()):
    """Create one bin per literal value, named by the value text.

    Contract-forbidden outcome values are declared as illegal bins: they stay
    visible and raise under the group's illegal policy if a DUT ever produces
    them, but they are not part of the scored legal-outcome goal.  Values whose
    independent oracle is still open (OPEN-LEVEL-01 / OPEN-XSTATE-01) are
    declared as ignored bins: they are still sampled and recorded, but they are
    not scored until external evidence makes them decidable.
    """
    illegal = set(illegal)
    ignore = set(ignore)
    bins = {}
    for value in values:
        key = str(value)
        if value in illegal:
            bins[key] = Bin.illegal(Bin.values(value))
        elif value in ignore:
            bins[key] = Bin.ignore(Bin.values(value))
        else:
            bins[key] = Bin.values(value)
    return CoverPointDef(name, bins, description=description)


# ---------------------------------------------------------------------------
# Formal behaviour-family groups (capture=True).
# ---------------------------------------------------------------------------

G_INPUT = CoverGroupDef(
    "G-INPUT",
    (
        _values_point(
            "input_source",
            ("none", "exu_only", "replay_only", "both"),
            "Which input sources present valid payload on the sampling edge.",
        ),
        _values_point(
            "exu_present",
            (0, 1),
            "EXU valid level on the sampling edge.",
        ),
        _values_point(
            "replay_present",
            (0, 1),
            "Replay valid level on the sampling edge.",
        ),
        _values_point(
            "input_stability",
            ("stable", "unstable"),
            "Producer snapshot stable from setup to the sampling edge.",
            illegal=("unstable",),
        ),
    ),
    description="R-INPUT-STABLE / G-INPUT: input valid presence and payload stability.",
)

G_SELECT = CoverGroupDef(
    "G-SELECT",
    (
        _values_point(
            "flag_value_relation",
            FLAG_VALUE_RELATIONS,
            "Twelve flag-pair by robIdx.value-relation arbitration branches.",
        ),
        _values_point(
            "isformer_relation",
            ISFORMER_RELATIONS,
            "Four isFormer pairs for the same-index tie-break.",
        ),
        _values_point(
            "selected_source",
            SELECTED_SOURCES,
            "Source selected by the acceptance condition.",
            illegal=("both",),
        ),
        _values_point(
            "cmp_decision",
            ("cmp0", "cmp1"),
            "Comparator bit of P-OLDEST-SELECT.",
        ),
        _values_point(
            "tie_class",
            (
                "none",
                "single_exu",
                "single_replay",
                "tie_former_pref",
                "tie_exu_priority",
                "exu_older",
                "replay_older",
                "other",
            ),
            "Arbitration situation class including single-source and tie cases.",
        ),
    ),
    description="R-SELECT / G-SELECT: two-source oldest selection and tie-break.",
)

G_GATING = CoverGroupDef(
    "G-GATING",
    (
        _values_point(
            "selected_source",
            ("exu", "replay", "none", "both"),
            "Accepted source whose payload is gated to stage2.",
            illegal=("both",),
        ),
        _values_point(
            "special_fields_profile",
            ("zero_all", "passthrough", "mixed"),
            "Twelve EXU-special fields are all zero, all pass-through or mixed.",
        ),
        _values_point(
            "is_from_load",
            (0, 1),
            "Output isFromLoad marker.",
        ),
        _values_point(
            "debug_is_mem_vio",
            (0, 1),
            "Output debugIsMemVio marker.",
        ),
        _values_point(
            "common_field_source",
            ("exu", "replay", "mixed", "none"),
            "Common fields are taken from one source without mixing.",
            illegal=("mixed",),
        ),
        _values_point(
            "marker_combo",
            MARKER_COMBOS,
            "Two-bit isFromLoad/debugIsMemVio combination.",
            illegal=("01", "10"),
        ),
    ),
    description="R-GATING / G-GATING: replay field clearing and source markers.",
)

G_PIPELINE = CoverGroupDef(
    "G-PIPELINE",
    (
        _values_point(
            "accept_event",
            ("accepted", "not_accepted"),
            "A new transaction is written into the single s1 slot.",
        ),
        _values_point(
            "stage2_valid",
            (0, 1),
            "Observable stage2 valid level.",
        ),
        _values_point(
            "latency_class",
            ("one_cycle", "not_one_cycle"),
            "Accept-to-stage2 latency class (one cycle is the contract).",
            illegal=("not_one_cycle",),
        ),
        _values_point(
            "hold_class",
            ("hold_payload", "overwrite_payload", "no_history"),
            "Payload hold, overwrite or no-history class.",
        ),
        _values_point(
            "presentation_class",
            (
                "single_present",
                "repeated_present",
                "no_present",
                "dropped_inflight",
            ),
            "Whether each accepted transaction is presented exactly once.",
            illegal=("repeated_present",),
        ),
        _values_point(
            "output_mask",
            ("masked_by_robflush", "not_masked"),
            "Whether stage2 valid is combinationally masked by robFlush.",
        ),
        _values_point(
            "valid_sequence_class",
            ("valid0", "valid1", "valid_0_1", "valid_1_0"),
            "Two-cycle stage2 valid sequence class.",
        ),
    ),
    description="R-PIPELINE and R-PAYLOAD-HOLD / G-PIPELINE: one-cycle register and hold.",
)

G_FLUSH_SUPPRESS = CoverGroupDef(
    "G-FLUSH-SUPPRESS",
    (
        _values_point(
            "suppress_reason",
            (
                "not_suppressed",
                "same_level1_same_index",
                "ring_not_older",
                "former_rule",
                "level0_same_index_open",
            ),
            "First matching suppression condition, open level=0 kept separate.",
            ignore=("level0_same_index_open",),
        ),
        _values_point(
            "suppress_decision",
            ("suppressed", "passed"),
            "Whether flushAfter suppresses the selected source.",
        ),
        _values_point(
            "per_source_result",
            (
                "exu_suppressed",
                "replay_suppressed",
                "both_suppressed",
                "neither_suppressed",
            ),
            "Per-source suppression results for a dual-valid cycle.",
        ),
        _values_point(
            "older_pass",
            ("older_passed", "not_older"),
            "Older-than-record source passes the window.",
        ),
        _values_point(
            "level",
            ("0", "1"),
            "flushAfter level bit.",
        ),
        _values_point(
            "former_relation",
            ISFORMER_RELATIONS,
            "Source versus record isFormer relation.",
        ),
    ),
    description="R-FLUSH-SUPPRESS and R-LEVEL-BOUNDARY / G-FLUSH-SUPPRESS: window suppression.",
)

G_FLUSH_WINDOW = CoverGroupDef(
    "G-FLUSH-WINDOW",
    (
        _values_point(
            "window_event",
            ("robflush_load", "accept_load", "no_event"),
            "Window load event: ROB flush, surviving accept, or no event.",
        ),
        _values_point(
            "record_source",
            ("rob_flush", "accepted_source", "none"),
            "Source of the loaded flushAfter record.",
        ),
        _values_point(
            "counter_stage",
            COUNTER_STAGES,
            "Counter stage 7, 3, 1, 0 or closed window.",
            illegal=("other",),
        ),
        _values_point(
            "decay_step",
            ("loaded", "decayed", "held"),
            "Per-cycle window counter action.",
        ),
        _values_point(
            "window_tail",
            ("counter0_valid1", "counter0_valid0", "not_tail"),
            "The counter=0 tail boundary behaviour.",
        ),
        _values_point(
            "priority_class",
            ("robflush_priority", "accept_priority", "none"),
            "Which event source wins the same-cycle record load.",
        ),
    ),
    description="R-FLUSH-WINDOW / G-FLUSH-WINDOW: record load and 7 to 3 to 1 to 0 decay.",
)

G_ROBFLUSH = CoverGroupDef(
    "G-ROBFLUSH",
    (
        _values_point(
            "robflush",
            (0, 1),
            "ROB flush valid level on the observed cycle.",
        ),
        _values_point(
            "inflight_class",
            ("none", "pending_s1", "same_cycle_select"),
            "In-flight s1 transaction or same-cycle selection class.",
        ),
        _values_point(
            "stage2_mask",
            ("masked_zero", "unmasked"),
            "Combinational stage2 valid mask result.",
        ),
        _values_point(
            "record_priority",
            ("rob_over_source", "source_only", "none"),
            "Record priority between ROB flush and the selected source.",
        ),
        _values_point(
            "payload_keep",
            ("kept", "changed", "no_payload"),
            "Whether s1 payload is kept under robFlush.",
        ),
        _values_point(
            "accept_suppressed",
            ("suppressed", "accepted"),
            "Whether new acceptance is suppressed for the cycle.",
        ),
    ),
    description="R-ROBFLUSH-MASK / G-ROBFLUSH: same-cycle masking and record priority.",
)

G_RESET = CoverGroupDef(
    "G-RESET",
    (
        _values_point(
            "reset",
            (0, 1),
            "Asynchronous reset level.",
        ),
        _values_point(
            "reset_phase",
            ("asserted", "deasserted_first_accept", "normal"),
            "Reset phase class.",
        ),
        _values_point(
            "s1_valid_clear",
            ("cleared", "retained"),
            "Whether reset clears s1 valid presentation.",
            illegal=("retained",),
        ),
        _values_point(
            "flushafter_clear",
            ("cleared", "retained"),
            "Whether reset clears the flushAfter record.",
            illegal=("retained",),
        ),
        _values_point(
            "post_reset_accept",
            ("first_accept", "none"),
            "First acceptance after reset deassertion.",
        ),
        _values_point(
            "payload_x",
            ("x_free", "has_x_open"),
            "X-state class of the retained payload (open, not a pass claim).",
            ignore=("has_x_open",),
        ),
        _values_point(
            "counter_x",
            ("x_free", "has_x_open"),
            "X-state class of the 3-bit flushAfter counter (open; inferred only; not a pass claim).",
            ignore=("has_x_open",),
        ),
    ),
    description="R-RESET and R-XSTATE / G-RESET: asynchronous reset and retained payload.",
)

FORMAL_GROUPS = (
    G_INPUT,
    G_SELECT,
    G_GATING,
    G_PIPELINE,
    G_FLUSH_SUPPRESS,
    G_FLUSH_WINDOW,
    G_ROBFLUSH,
    G_RESET,
)

# ---------------------------------------------------------------------------
# Private self-check groups (capture=False): local sampling and assertions only.
# ---------------------------------------------------------------------------

AUX_INPUT_STABLE = CoverGroupDef(
    "AUX-INPUT-STABLE",
    (
        _values_point("source", ("exu", "replay"), "Checked input source."),
        _values_point("snapshot_match", ("match", "mismatch"),
                      "Driven snapshot equals the environment expectation."),
        _values_point("snapshot_stable", ("stable", "unstable"),
                      "Driven snapshot unchanged from setup to sampling edge."),
    ),
    description="Self-check: producer input snapshot equality and stability.",
)

AUX_SELECT_ORACLE = CoverGroupDef(
    "AUX-SELECT-ORACLE",
    (
        _values_point("select_match", ("match", "mismatch"),
                      "DUT selection equals the independent Python oracle."),
        _values_point("relation", FLAG_VALUE_RELATIONS,
                      "Arbitration relation exercised by the oracle sample."),
        _values_point("isformer_relation", ISFORMER_RELATIONS,
                      "isFormer pair exercised by the oracle sample."),
    ),
    description="Self-check: independent P-OLDEST-SELECT model agreement.",
)

AUX_WINDOW_MODEL = CoverGroupDef(
    "AUX-WINDOW-MODEL",
    (
        _values_point("model_match", ("match", "mismatch"),
                      "Observed window behaviour equals the counter model."),
        _values_point("suppress_match", ("match", "mismatch"),
                      "Observed suppression equals the model decision."),
        _values_point("counter_stage", COUNTER_STAGES,
                      "Counter stage exercised by the model sample."),
    ),
    description="Self-check: independent flushAfter window/counter model agreement.",
)

AUX_GROUPS = (AUX_INPUT_STABLE, AUX_SELECT_ORACLE, AUX_WINDOW_MODEL)

ALL_GROUPS = FORMAL_GROUPS + AUX_GROUPS

# ---------------------------------------------------------------------------
# Traceability metadata: requirement, functional point, scenario and COV IDs.
# ---------------------------------------------------------------------------

GROUP_METADATA = {
    "G-INPUT": {
        "title": "Input valid presence and payload stability",
        "behavior_family": "G-INPUT",
        "requirements": ("R-INPUT-STABLE",),
        "sources": ("#FC-INPUT-VALID",),
        "functional_points": ("FP-INPUT-EXU", "FP-INPUT-REPLAY"),
        "scenarios": ("SC-INPUT-EXU-STABLE", "SC-INPUT-REPLAY-STABLE"),
        "coverage_targets": ("COV-NORMAL", "COV-IDLE"),
        "observation": "Setup-to-edge EXU/replay input snapshot; no ready port.",
        "capture": True,
    },
    "G-SELECT": {
        "title": "Two-source oldest selection and tie-break",
        "behavior_family": "G-SELECT",
        "requirements": ("R-SELECT",),
        "sources": ("#P-OLDEST-SELECT",),
        "functional_points": (
            "FP-SELECT-DUAL",
            "FP-SELECT-CMP",
            "FP-SELECT-TIE-FORMER",
            "FP-SELECT-EXU-PRIORITY",
            "FP-SELECT-SINGLE-NONE",
        ),
        "scenarios": (
            "SC-SELECT-DUAL-CMP",
            "SC-SELECT-TIE-FORMER",
            "SC-SELECT-EXU-PRIORITY",
            "SC-SELECT-SINGLE-NONE",
        ),
        "coverage_targets": ("COV-NORMAL", "COV-ARBITRATION", "COV-IDLE"),
        "observation": "Next-cycle stage2 payload identity/robIdx/level fields.",
        "capture": True,
    },
    "G-GATING": {
        "title": "Replay field clearing and source markers",
        "behavior_family": "G-GATING",
        "requirements": ("R-GATING",),
        "sources": ("#P-SOURCE-GATING",),
        "functional_points": (
            "FP-GATING-REPLAY-ZERO",
            "FP-GATING-REPLAY-MARK",
            "FP-GATING-EXU-PASS",
            "FP-GATING-EXU-MARK",
            "FP-GATING-COMMON",
        ),
        "scenarios": ("SC-GATING-REPLAY", "SC-GATING-EXU", "SC-GATING-COMMON"),
        "coverage_targets": ("COV-GATING",),
        "observation": "stage2 12 EXU-special fields, isFromLoad/debugIsMemVio, common fields.",
        "capture": True,
    },
    "G-PIPELINE": {
        "title": "One-cycle register, valid and payload hold",
        "behavior_family": "G-PIPELINE",
        "requirements": ("R-PIPELINE", "R-PAYLOAD-HOLD"),
        "sources": ("#P-PIPELINE-REGISTER",),
        "functional_points": (
            "FP-PIPE-LATENCY",
            "FP-PIPE-NO-BYPASS",
            "FP-PIPE-SINGLE-PRESENT",
            "FP-PIPE-OUTPUT-DROP",
            "FP-HOLD-VALID0",
            "FP-HOLD-PAYLOAD",
            "FP-HOLD-OVERWRITE",
        ),
        "scenarios": (
            "SC-PIPE-LATENCY",
            "SC-PIPE-NO-BYPASS",
            "SC-PIPE-SINGLE",
            "SC-PIPE-OUTPUT-DROP",
            "SC-HOLD-VALID0",
            "SC-HOLD-PAYLOAD-OVERWRITE",
        ),
        "coverage_targets": ("COV-NORMAL", "COV-BOUNDARY", "COV-IDLE"),
        "observation": "Multi-cycle stage2 valid/payload sequence across accept, hold, robFlush.",
        "capture": True,
    },
    "G-FLUSH-SUPPRESS": {
        "title": "Window suppression of already-covered redirects",
        "behavior_family": "G-FLUSH-SUPPRESS",
        "requirements": ("R-FLUSH-SUPPRESS", "R-LEVEL-BOUNDARY"),
        "sources": ("#P-FLUSH-AFTER-SUPPRESS", "#OPEN-LEVEL-01"),
        "functional_points": (
            "FP-SUPPRESS-SAME-LEVEL1",
            "FP-SUPPRESS-RING",
            "FP-SUPPRESS-FORMER",
            "FP-SUPPRESS-OLDER-PASS",
            "FP-SUPPRESS-PER-SOURCE",
            "FP-LEVEL0-SAME",
        ),
        "scenarios": (
            "SC-SUPPRESS-SAME-LEVEL1",
            "SC-SUPPRESS-RING",
            "SC-SUPPRESS-FORMER",
            "SC-SUPPRESS-PER-SOURCE",
            "SC-LEVEL0-SAME",
        ),
        "coverage_targets": ("COV-FLUSH-WINDOW",),
        "observation": "Whether a window source produces a new s1 write and next-cycle valid.",
        "capture": True,
    },
    "G-FLUSH-WINDOW": {
        "title": "flushAfter record load and 7 to 3 to 1 to 0 decay",
        "behavior_family": "G-FLUSH-WINDOW",
        "requirements": ("R-FLUSH-WINDOW",),
        "sources": ("#P-FLUSH-WINDOW",),
        "functional_points": (
            "FP-WINDOW-LOAD-ROBFLUSH",
            "FP-WINDOW-LOAD-ACCEPT",
            "FP-WINDOW-PRIORITY",
            "FP-WINDOW-DECAY",
            "FP-WINDOW-TAIL",
        ),
        "scenarios": ("SC-WINDOW-LOAD", "SC-WINDOW-DECAY"),
        "coverage_targets": ("COV-FLUSH-WINDOW",),
        "observation": "Suppression open/close boundaries and duration after a load event.",
        "capture": True,
    },
    "G-ROBFLUSH": {
        "title": "robFlush same-cycle mask and record priority",
        "behavior_family": "G-ROBFLUSH",
        "requirements": ("R-ROBFLUSH-MASK",),
        "sources": ("#P-ROBFLUSH-MASK",),
        "functional_points": (
            "FP-ROBFLUSH-NO-ACCEPT",
            "FP-ROBFLUSH-OUTPUT-MASK",
            "FP-ROBFLUSH-RECORD",
            "FP-ROBFLUSH-KEEP",
        ),
        "scenarios": (
            "SC-ROBFLUSH-NOACCEPT",
            "SC-ROBFLUSH-OUTPUT",
            "SC-ROBFLUSH-RECORD-KEEP",
        ),
        "coverage_targets": ("COV-ROBFLUSH",),
        "observation": "Same-cycle stage2 valid, next-cycle presence and record boundary.",
        "capture": True,
    },
    "G-RESET": {
        "title": "Asynchronous reset and retained payload",
        "behavior_family": "G-RESET",
        "requirements": ("R-RESET", "R-XSTATE"),
        "sources": ("#P-RESET", "#OPEN-XSTATE-01"),
        "functional_points": (
            "FP-RESET-VALID",
            "FP-RESET-WINDOW",
            "FP-RESET-FIRST",
            "FP-XSTATE-PAYLOAD",
            "FP-XSTATE-COUNTER",
        ),
        "scenarios": (
            "SC-RESET-VALID",
            "SC-RESET-WINDOW",
            "SC-RESET-FIRST",
            "SC-XSTATE-PAYLOAD",
            "SC-XSTATE-COUNTER",
        ),
        "coverage_targets": ("COV-RESET",),
        "observation": "stage2 valid during reset, window closure, first accept after release.",
        "capture": True,
    },
    "AUX-INPUT-STABLE": {
        "title": "Self-check: input snapshot equality and stability",
        "behavior_family": "G-INPUT",
        "requirements": ("R-INPUT-STABLE",),
        "sources": ("#FC-INPUT-VALID",),
        "functional_points": ("FP-INPUT-EXU", "FP-INPUT-REPLAY"),
        "scenarios": ("SC-INPUT-EXU-STABLE", "SC-INPUT-REPLAY-STABLE"),
        "coverage_targets": (),
        "observation": "Local driver snapshot versus expectation; not formal coverage.",
        "capture": False,
    },
    "AUX-SELECT-ORACLE": {
        "title": "Self-check: independent selection oracle agreement",
        "behavior_family": "G-SELECT",
        "requirements": ("R-SELECT",),
        "sources": ("#P-OLDEST-SELECT",),
        "functional_points": (
            "FP-SELECT-DUAL",
            "FP-SELECT-CMP",
            "FP-SELECT-TIE-FORMER",
            "FP-SELECT-EXU-PRIORITY",
            "FP-SELECT-SINGLE-NONE",
        ),
        "scenarios": (
            "SC-SELECT-DUAL-CMP",
            "SC-SELECT-TIE-FORMER",
            "SC-SELECT-EXU-PRIORITY",
            "SC-SELECT-SINGLE-NONE",
        ),
        "coverage_targets": (),
        "observation": "DUT selected source versus Python oracle; not formal coverage.",
        "capture": False,
    },
    "AUX-WINDOW-MODEL": {
        "title": "Self-check: independent window/counter model agreement",
        "behavior_family": "G-FLUSH-WINDOW",
        "requirements": ("R-FLUSH-SUPPRESS", "R-FLUSH-WINDOW"),
        "sources": ("#P-FLUSH-AFTER-SUPPRESS", "#P-FLUSH-WINDOW"),
        "functional_points": (
            "FP-WINDOW-DECAY",
            "FP-WINDOW-TAIL",
            "FP-SUPPRESS-RING",
            "FP-SUPPRESS-OLDER-PASS",
        ),
        "scenarios": ("SC-WINDOW-LOAD", "SC-WINDOW-DECAY", "SC-SUPPRESS-RING"),
        "coverage_targets": (),
        "observation": "Observed window/suppression versus model; not formal coverage.",
        "capture": False,
    },
}

# Point names accepted by sample_group, used to reject typos in scenario code.
SAMPLE_FIELDS = {
    "G-INPUT": ("input_source", "exu_present", "replay_present", "input_stability"),
    "G-SELECT": (
        "flag_value_relation",
        "isformer_relation",
        "selected_source",
        "cmp_decision",
        "tie_class",
    ),
    "G-GATING": (
        "selected_source",
        "special_fields_profile",
        "is_from_load",
        "debug_is_mem_vio",
        "common_field_source",
        "marker_combo",
    ),
    "G-PIPELINE": (
        "accept_event",
        "stage2_valid",
        "latency_class",
        "hold_class",
        "presentation_class",
        "output_mask",
        "valid_sequence_class",
    ),
    "G-FLUSH-SUPPRESS": (
        "suppress_reason",
        "suppress_decision",
        "per_source_result",
        "older_pass",
        "level",
        "former_relation",
    ),
    "G-FLUSH-WINDOW": (
        "window_event",
        "record_source",
        "counter_stage",
        "decay_step",
        "window_tail",
        "priority_class",
    ),
    "G-ROBFLUSH": (
        "robflush",
        "inflight_class",
        "stage2_mask",
        "record_priority",
        "payload_keep",
        "accept_suppressed",
    ),
    "G-RESET": (
        "reset",
        "reset_phase",
        "s1_valid_clear",
        "flushafter_clear",
        "post_reset_accept",
        "payload_x",
        "counter_x",
    ),
    "AUX-INPUT-STABLE": ("source", "snapshot_match", "snapshot_stable"),
    "AUX-SELECT-ORACLE": ("select_match", "relation", "isformer_relation"),
    "AUX-WINDOW-MODEL": ("model_match", "suppress_match", "counter_stage"),
}

REQUIREMENT_TO_GROUPS = {
    "R-INPUT-STABLE": ("G-INPUT",),
    "R-SELECT": ("G-SELECT",),
    "R-GATING": ("G-GATING",),
    "R-PIPELINE": ("G-PIPELINE",),
    "R-PAYLOAD-HOLD": ("G-PIPELINE",),
    "R-FLUSH-SUPPRESS": ("G-FLUSH-SUPPRESS",),
    "R-FLUSH-WINDOW": ("G-FLUSH-WINDOW",),
    "R-ROBFLUSH-MASK": ("G-ROBFLUSH",),
    "R-RESET": ("G-RESET",),
    "R-LEVEL-BOUNDARY": ("G-FLUSH-SUPPRESS",),
    "R-XSTATE": ("G-RESET",),
}

FP_TO_GROUP = {
    "FP-INPUT-EXU": "G-INPUT",
    "FP-INPUT-REPLAY": "G-INPUT",
    "FP-SELECT-DUAL": "G-SELECT",
    "FP-SELECT-CMP": "G-SELECT",
    "FP-SELECT-TIE-FORMER": "G-SELECT",
    "FP-SELECT-EXU-PRIORITY": "G-SELECT",
    "FP-SELECT-SINGLE-NONE": "G-SELECT",
    "FP-GATING-REPLAY-ZERO": "G-GATING",
    "FP-GATING-REPLAY-MARK": "G-GATING",
    "FP-GATING-EXU-PASS": "G-GATING",
    "FP-GATING-EXU-MARK": "G-GATING",
    "FP-GATING-COMMON": "G-GATING",
    "FP-PIPE-LATENCY": "G-PIPELINE",
    "FP-PIPE-NO-BYPASS": "G-PIPELINE",
    "FP-PIPE-SINGLE-PRESENT": "G-PIPELINE",
    "FP-PIPE-OUTPUT-DROP": "G-PIPELINE",
    "FP-HOLD-VALID0": "G-PIPELINE",
    "FP-HOLD-PAYLOAD": "G-PIPELINE",
    "FP-HOLD-OVERWRITE": "G-PIPELINE",
    "FP-SUPPRESS-SAME-LEVEL1": "G-FLUSH-SUPPRESS",
    "FP-SUPPRESS-RING": "G-FLUSH-SUPPRESS",
    "FP-SUPPRESS-FORMER": "G-FLUSH-SUPPRESS",
    "FP-SUPPRESS-OLDER-PASS": "G-FLUSH-SUPPRESS",
    "FP-SUPPRESS-PER-SOURCE": "G-FLUSH-SUPPRESS",
    "FP-WINDOW-LOAD-ROBFLUSH": "G-FLUSH-WINDOW",
    "FP-WINDOW-LOAD-ACCEPT": "G-FLUSH-WINDOW",
    "FP-WINDOW-PRIORITY": "G-FLUSH-WINDOW",
    "FP-WINDOW-DECAY": "G-FLUSH-WINDOW",
    "FP-WINDOW-TAIL": "G-FLUSH-WINDOW",
    "FP-ROBFLUSH-NO-ACCEPT": "G-ROBFLUSH",
    "FP-ROBFLUSH-OUTPUT-MASK": "G-ROBFLUSH",
    "FP-ROBFLUSH-RECORD": "G-ROBFLUSH",
    "FP-ROBFLUSH-KEEP": "G-ROBFLUSH",
    "FP-RESET-VALID": "G-RESET",
    "FP-RESET-WINDOW": "G-RESET",
    "FP-RESET-FIRST": "G-RESET",
    "FP-LEVEL0-SAME": "G-FLUSH-SUPPRESS",
    "FP-XSTATE-PAYLOAD": "G-RESET",
    "FP-XSTATE-COUNTER": "G-RESET",
}

COVERAGE_TARGET_TO_GROUPS = {
    "COV-NORMAL": ("G-INPUT", "G-SELECT", "G-PIPELINE"),
    "COV-ARBITRATION": ("G-SELECT",),
    "COV-GATING": ("G-GATING",),
    "COV-BOUNDARY": ("G-PIPELINE",),
    "COV-FLUSH-WINDOW": ("G-FLUSH-SUPPRESS", "G-FLUSH-WINDOW"),
    "COV-ROBFLUSH": ("G-ROBFLUSH",),
    "COV-IDLE": ("G-INPUT", "G-SELECT", "G-PIPELINE"),
    "COV-RESET": ("G-RESET",),
}


# ---------------------------------------------------------------------------
# Checkpoint (CK-FP-*) to coverage implementation traceability.
# Guide_Doc/ut-coverage.md requires the exact checkpoint IDs to be kept as
# description or equivalent strings so the batched coverage check can match
# every checkpoint to its group, cover points, sampling phase, valid condition
# and comparison location.
# ---------------------------------------------------------------------------


def _ck(group, points, phase, stimulus, comparison, open_flag=False):
    """Build one checkpoint traceability record."""
    return {
        "group": group,
        "points": tuple(points),
        "sample_entry": "sample_formal_observation",
        "phase": phase,
        "stimulus": stimulus,
        "comparison": comparison,
        "open": bool(open_flag),
    }


CHECKPOINT_COVERAGE = {
    "CK-FP-INPUT-EXU": _ck(
        "G-INPUT", ("input_source", "exu_present", "input_stability"),
        "pre-posedge setup snapshot",
        "EXU valid with 28 stable payload fields and no flush",
        "snapshot equals driven values and is stable into the edge",
    ),
    "CK-FP-INPUT-REPLAY": _ck(
        "G-INPUT", ("input_source", "replay_present", "input_stability"),
        "pre-posedge setup snapshot",
        "replay valid with 16 stable payload fields and no flush",
        "snapshot equals driven values and is stable into the edge",
    ),
    "CK-FP-SELECT-DUAL": _ck(
        "G-SELECT", ("selected_source", "tie_class", "isformer_relation"),
        "next-cycle stage2 valid=1 posedge",
        "both sources valid with distinct identity fields and no suppression",
        "output identity matches exactly one oracle source",
    ),
    "CK-FP-SELECT-CMP": _ck(
        "G-SELECT", ("flag_value_relation", "cmp_decision", "selected_source"),
        "next-cycle stage2 valid=1 posedge",
        "both valid across flag and value greater, equal and less branches",
        "oracle cmp and selected source match all 12 branches",
    ),
    "CK-FP-SELECT-TIE-FORMER": _ck(
        "G-SELECT", ("isformer_relation", "tie_class", "selected_source"),
        "next-cycle stage2 valid=1 posedge",
        "same flag and value with swapped isFormer roles",
        "isFormer=1 source is selected in both roles",
    ),
    "CK-FP-SELECT-EXU-PRIORITY": _ck(
        "G-SELECT", ("tie_class", "selected_source"),
        "next-cycle stage2 valid=1 posedge",
        "same flag, value and isFormer plus a reversed control",
        "EXU is selected when the tie is complete",
    ),
    "CK-FP-SELECT-SINGLE-NONE": _ck(
        "G-SELECT", ("selected_source", "tie_class"),
        "next-cycle stage2 valid=1 posedge",
        "single-source and dual-idle samples after a history accept",
        "single source selected; idle keeps valid=0 and holds payload",
    ),
    "CK-FP-GATING-REPLAY-ZERO": _ck(
        "G-GATING", ("special_fields_profile", "selected_source"),
        "next-cycle stage2 valid=1 posedge",
        "replay selected while EXU drives nonzero special fields",
        "all 12 EXU-special output fields are zero",
    ),
    "CK-FP-GATING-REPLAY-MARK": _ck(
        "G-GATING", ("marker_combo", "is_from_load", "debug_is_mem_vio"),
        "next-cycle stage2 valid=1 posedge",
        "replay selected, paired with an EXU-selected sample",
        "markers are 1/1 for replay",
    ),
    "CK-FP-GATING-EXU-PASS": _ck(
        "G-GATING", ("special_fields_profile", "selected_source"),
        "next-cycle stage2 valid=1 posedge",
        "EXU selected with distinct, nonzero special fields",
        "all 12 special fields pass through bit for bit",
    ),
    "CK-FP-GATING-EXU-MARK": _ck(
        "G-GATING", ("marker_combo", "is_from_load", "debug_is_mem_vio"),
        "next-cycle stage2 valid=1 posedge",
        "EXU selected, paired with a replay-selected sample",
        "markers are 0/0 for EXU",
    ),
    "CK-FP-GATING-COMMON": _ck(
        "G-GATING", ("common_field_source", "selected_source"),
        "next-cycle stage2 valid=1 posedge",
        "both selection directions with distinct common fields",
        "all 15 common fields come from one selected source",
    ),
    "CK-FP-PIPE-LATENCY": _ck(
        "G-PIPELINE", ("accept_event", "stage2_valid", "latency_class"),
        "next-cycle stage2 valid=1 posedge",
        "one accepted transaction followed by idle cycles",
        "valid and payload appear exactly one cycle after accept",
    ),
    "CK-FP-PIPE-NO-BYPASS": _ck(
        "G-PIPELINE", ("accept_event", "stage2_valid", "latency_class"),
        "idle-cycle posedge",
        "idle cycle with changed inputs after a prior accept",
        "output follows the s1 register and not the current inputs",
    ),
    "CK-FP-PIPE-SINGLE-PRESENT": _ck(
        "G-PIPELINE", ("presentation_class", "valid_sequence_class"),
        "per-cycle posedge",
        "single accept then idle; two back-to-back accepts",
        "each transaction is presented once in accept order",
    ),
    "CK-FP-PIPE-OUTPUT-DROP": _ck(
        "G-PIPELINE", ("output_mask", "presentation_class", "stage2_valid"),
        "same-cycle robFlush valid plus later posedges",
        "robFlush with a pending item and with a same-cycle selection",
        "same-cycle valid is 0 and the dropped item is never replayed",
    ),
    "CK-FP-HOLD-VALID0": _ck(
        "G-PIPELINE", ("accept_event", "stage2_valid", "valid_sequence_class"),
        "post-accept per-cycle posedge",
        "accept followed by at least two idle cycles",
        "valid is 0 after the first presented cycle",
    ),
    "CK-FP-HOLD-PAYLOAD": _ck(
        "G-PIPELINE", ("hold_class", "stage2_valid"),
        "valid=0 diagnostic posedges",
        "accept A then idle while inputs change",
        "payload holds A while valid=0; comparison is diagnostic only",
    ),
    "CK-FP-HOLD-OVERWRITE": _ck(
        "G-PIPELINE", ("hold_class", "stage2_valid"),
        "next-cycle stage2 valid=1 posedge",
        "idle after A, then accept B with distinct payload",
        "payload B replaces A without residue",
    ),
    "CK-FP-SUPPRESS-SAME-LEVEL1": _ck(
        "G-FLUSH-SUPPRESS", ("suppress_reason", "suppress_decision", "level"),
        "selection-to-next-cycle valid inference",
        "level=1 same-index record with an older control source",
        "same-index source is suppressed while the older source passes",
    ),
    "CK-FP-SUPPRESS-RING": _ck(
        "G-FLUSH-SUPPRESS", ("suppress_reason", "suppress_decision", "older_pass"),
        "selection-to-next-cycle valid inference",
        "ring not-older and older samples including flag wrap",
        "not-older is suppressed and older passes",
    ),
    "CK-FP-SUPPRESS-FORMER": _ck(
        "G-FLUSH-SUPPRESS", ("suppress_reason", "former_relation", "suppress_decision"),
        "selection-to-next-cycle valid inference",
        "same index with swapped source and record isFormer",
        "the former rule applies only in its declared direction",
    ),
    "CK-FP-SUPPRESS-OLDER-PASS": _ck(
        "G-FLUSH-SUPPRESS", ("older_pass", "suppress_decision"),
        "selection-to-next-cycle valid inference",
        "older source selected inside a live window",
        "older source is accepted and its identity is visible",
    ),
    "CK-FP-SUPPRESS-PER-SOURCE": _ck(
        "G-FLUSH-SUPPRESS", ("per_source_result", "suppress_decision"),
        "selection-to-next-cycle valid inference",
        "one source suppressed while the other passes, plus both suppressed",
        "unsuppressed source is accepted; both suppressed gives valid=0",
    ),
    "CK-FP-WINDOW-LOAD-ROBFLUSH": _ck(
        "G-FLUSH-WINDOW", ("window_event", "record_source", "counter_stage"),
        "post-event per-cycle posedge",
        "robFlush record distinct from a same-cycle selection",
        "window boundary follows the ROB record",
    ),
    "CK-FP-WINDOW-LOAD-ACCEPT": _ck(
        "G-FLUSH-WINDOW", ("window_event", "record_source", "counter_stage"),
        "post-event per-cycle posedge",
        "surviving accept loads the window",
        "window follows the accepted record across four stages",
    ),
    "CK-FP-WINDOW-PRIORITY": _ck(
        "G-FLUSH-WINDOW", ("priority_class", "record_source"),
        "post-event per-cycle posedge",
        "robFlush and a selection occur in the same cycle",
        "the ROB record wins over the selected source",
    ),
    "CK-FP-WINDOW-DECAY": _ck(
        "G-FLUSH-WINDOW", ("counter_stage", "decay_step"),
        "post-load per-cycle posedge",
        "no new event across counter stages 7, 3, 1 and 0",
        "one decay per cycle and all four stages match the model",
    ),
    "CK-FP-WINDOW-TAIL": _ck(
        "G-FLUSH-WINDOW", ("window_tail", "counter_stage"),
        "counter=0 cycle and the following posedge",
        "same-point and older sources on the tail boundary",
        "suppression on the 0 cycle and release on the next cycle",
    ),
    "CK-FP-ROBFLUSH-NO-ACCEPT": _ck(
        "G-ROBFLUSH", ("robflush", "accept_suppressed", "inflight_class"),
        "robFlush cycle edge plus next-cycle posedge",
        "robFlush with a valid unsuppressed selection",
        "no new accept appears on the next cycle",
    ),
    "CK-FP-ROBFLUSH-OUTPUT-MASK": _ck(
        "G-ROBFLUSH", ("robflush", "stage2_mask", "inflight_class"),
        "same-cycle combinational valid plus later posedges",
        "pending in-flight item and same-cycle selection under robFlush",
        "same-cycle valid is 0 and the pending item is not replayed",
    ),
    "CK-FP-ROBFLUSH-RECORD": _ck(
        "G-ROBFLUSH", ("record_priority", "robflush"),
        "post-event per-cycle posedge",
        "robFlush and a selection with distinct records",
        "the ROB record is used as the window boundary",
    ),
    "CK-FP-ROBFLUSH-KEEP": _ck(
        "G-ROBFLUSH", ("payload_keep", "record_priority", "robflush"),
        "robFlush cycle plus post-event posedges",
        "robFlush with an existing payload and a loaded window",
        "payload is kept and the window reloads to 7",
    ),
    "CK-FP-RESET-VALID": _ck(
        "G-RESET", ("reset", "s1_valid_clear", "reset_phase"),
        "async asserted plus the first posedge after release",
        "reset asserted for at least two cycles with history",
        "valid is 0 for the whole reset assertion",
    ),
    "CK-FP-RESET-WINDOW": _ck(
        "G-RESET", ("flushafter_clear", "reset_phase", "post_reset_accept"),
        "async clear plus the first posedge after release",
        "reset inside a live window, then select the previously suppressed source",
        "the old record no longer suppresses after release",
    ),
    "CK-FP-RESET-FIRST": _ck(
        "G-RESET", ("post_reset_accept", "payload_x"),
        "first posedge after release and the next cycle",
        "old payload A then a distinct new source B after release",
        "B is presented and A is not automatically replayed",
    ),
    "CK-FP-LEVEL0-SAME": _ck(
        "G-FLUSH-SUPPRESS", ("suppress_reason", "suppress_decision", "level"),
        "selection-to-next-cycle valid inference",
        "level=0 same-index record; upstream level semantics are open",
        "record the observation only; not a PASS claim",
        open_flag=True,
    ),
    "CK-FP-XSTATE-PAYLOAD": _ck(
        "G-RESET", ("payload_x", "s1_valid_clear"),
        "reset and post-release; compare payload only when valid=1",
        "payload may be X after reset; do not inject X as a stimulus",
        "record the X state only; not a PASS claim",
        open_flag=True,
    ),
    "CK-FP-XSTATE-COUNTER": _ck(
        "G-RESET", ("counter_x",),
        "reset and post-load per-cycle posedge",
        "counter may be X after reset and is not directly visible",
        "record the valid=0 no-suppression intent only; not a PASS claim",
        open_flag=True,
    ),
}

for _cp_id, _cp_meta in CHECKPOINT_COVERAGE.items():
    _cp_meta["fp"] = _cp_id[3:]

CHECKPOINT_IDS = tuple(CHECKPOINT_COVERAGE)
CK_FP_TO_GROUP = {
    checkpoint: meta["group"] for checkpoint, meta in CHECKPOINT_COVERAGE.items()
}

_group_checkpoints = {}
for _cp_id, _cp_meta in CHECKPOINT_COVERAGE.items():
    _group_checkpoints.setdefault(_cp_meta["group"], []).append(_cp_id)
GROUP_CHECKPOINTS = {name: tuple(values) for name, values in _group_checkpoints.items()}

# ---------------------------------------------------------------------------
# Observation to point-value builders.
# ---------------------------------------------------------------------------


def input_points(observation):
    """Build G-INPUT point values from an observation dictionary."""
    exu_valid = int(bool(observation.get("exu_valid", 0)))
    replay_valid = int(bool(observation.get("replay_valid", 0)))
    return {
        "input_source": input_source_class(exu_valid, replay_valid),
        "exu_present": exu_valid,
        "replay_present": replay_valid,
        "input_stability": "stable" if observation.get("input_stable", True) else "unstable",
    }


def select_points(observation):
    """Build G-SELECT point values from an observation dictionary."""
    exu_valid = bool(observation.get("exu_valid", False))
    replay_valid = bool(observation.get("replay_valid", False))
    flag_exu = int(bool(observation.get("flag_exu", False)))
    flag_replay = int(bool(observation.get("flag_replay", False)))
    value_exu = observation.get("value_exu", 0)
    value_replay = observation.get("value_replay", 0)
    exu_isformer = int(bool(observation.get("exu_isformer", False)))
    replay_isformer = int(bool(observation.get("replay_isformer", False)))
    cmp = cmp_bit(flag_exu, flag_replay, value_exu, value_replay)
    return {
        "flag_value_relation": flag_pair_code(flag_exu, flag_replay) + "_" + value_boundary_code(value_exu, value_replay),
        "isformer_relation": isformer_code(exu_isformer, replay_isformer),
        "selected_source": select_decision_code(exu_valid, replay_valid, cmp),
        "cmp_decision": "cmp1" if cmp else "cmp0",
        "tie_class": select_tie_class(
            exu_valid,
            replay_valid,
            flag_exu,
            flag_replay,
            value_exu,
            value_replay,
            exu_isformer,
            replay_isformer,
        ),
    }


def gating_points(observation):
    """Build G-GATING point values from an observation dictionary."""
    selected = observation.get("selected_source", "none")
    return {
        "selected_source": selected,
        "special_fields_profile": special_profile_code(
            bool(observation.get("special_all_zero", False)),
            bool(observation.get("special_passthrough", False)),
        ),
        "is_from_load": int(bool(observation.get("is_from_load", False))),
        "debug_is_mem_vio": int(bool(observation.get("debug_is_mem_vio", False))),
        "common_field_source": observation.get("common_field_source", "none"),
        "marker_combo": marker_combo_code(
            observation.get("is_from_load", False),
            observation.get("debug_is_mem_vio", False),
        ),
    }


def pipeline_points(observation):
    """Build G-PIPELINE point values from an observation dictionary."""
    return {
        "accept_event": "accepted" if observation.get("accepted", False) else "not_accepted",
        "stage2_valid": int(bool(observation.get("stage2_valid", False))),
        "latency_class": "one_cycle" if observation.get("latency", 1) == 1 else "not_one_cycle",
        "hold_class": observation.get("hold_class", "no_history"),
        "presentation_class": observation.get("presentation_class", "no_present"),
        "output_mask": "masked_by_robflush" if observation.get("masked_by_robflush", False) else "not_masked",
        "valid_sequence_class": observation.get("valid_sequence_class", "valid0"),
    }


def flush_suppress_points(observation):
    """Build G-FLUSH-SUPPRESS point values from an observation dictionary."""
    return {
        "suppress_reason": suppress_reason_code(
            level=int(bool(observation.get("level", 0))),
            same_index=bool(observation.get("same_index", False)),
            same_former=bool(observation.get("same_former", False)),
            ring_not_older=bool(observation.get("ring_not_older", False)),
            former_rule=bool(observation.get("former_rule", False)),
            level0_same=bool(observation.get("level0_same", False)),
        ),
        "suppress_decision": "suppressed" if observation.get("suppressed", False) else "passed",
        "per_source_result": observation.get("per_source_result", "neither_suppressed"),
        "older_pass": "older_passed" if observation.get("older_passed", False) else "not_older",
        "level": str(int(bool(observation.get("level", 0)))),
        "former_relation": observation.get("former_relation", "00"),
    }


def flush_window_points(observation):
    """Build G-FLUSH-WINDOW point values from an observation dictionary."""
    return {
        "window_event": observation.get("window_event", "no_event"),
        "record_source": observation.get("record_source", "none"),
        "counter_stage": window_stage_code(
            observation.get("counter"),
            bool(observation.get("flushafter_valid", False)),
        ),
        "decay_step": observation.get("decay_step", "held"),
        "window_tail": observation.get("window_tail", "not_tail"),
        "priority_class": observation.get("priority_class", "none"),
    }


def robflush_points(observation):
    """Build G-ROBFLUSH point values from an observation dictionary."""
    return {
        "robflush": int(bool(observation.get("robflush", False))),
        "inflight_class": observation.get("inflight_class", "none"),
        "stage2_mask": "masked_zero" if observation.get("masked_zero", False) else "unmasked",
        "record_priority": observation.get("record_priority", "none"),
        "payload_keep": observation.get("payload_keep", "no_payload"),
        "accept_suppressed": "suppressed" if observation.get("accept_suppressed", False) else "accepted",
    }


def reset_points(observation):
    """Build G-RESET point values from an observation dictionary."""
    return {
        "reset": int(bool(observation.get("reset", False))),
        "reset_phase": observation.get("reset_phase", "normal"),
        "s1_valid_clear": "cleared" if observation.get("s1_valid_cleared", True) else "retained",
        "flushafter_clear": "cleared" if observation.get("flushafter_cleared", True) else "retained",
        "post_reset_accept": "first_accept" if observation.get("post_reset_accept", False) else "none",
        "payload_x": "has_x_open" if observation.get("payload_has_x", False) else "x_free",
        "counter_x": "has_x_open" if observation.get("counter_has_x", False) else "x_free",
    }


def aux_input_points(observation):
    """Build AUX-INPUT-STABLE point values."""
    return {
        "source": observation.get("source", "exu"),
        "snapshot_match": "match" if observation.get("snapshot_match", False) else "mismatch",
        "snapshot_stable": "stable" if observation.get("snapshot_stable", False) else "unstable",
    }


def aux_select_points(observation):
    """Build AUX-SELECT-ORACLE point values."""
    flag_exu = int(bool(observation.get("flag_exu", False)))
    flag_replay = int(bool(observation.get("flag_replay", False)))
    value_exu = observation.get("value_exu", 0)
    value_replay = observation.get("value_replay", 0)
    return {
        "select_match": "match" if observation.get("select_match", False) else "mismatch",
        "relation": flag_pair_code(flag_exu, flag_replay) + "_" + value_boundary_code(value_exu, value_replay),
        "isformer_relation": isformer_code(
            observation.get("exu_isformer", False),
            observation.get("replay_isformer", False),
        ),
    }


def aux_window_points(observation):
    """Build AUX-WINDOW-MODEL point values."""
    return {
        "model_match": "match" if observation.get("model_match", False) else "mismatch",
        "suppress_match": "match" if observation.get("suppress_match", False) else "mismatch",
        "counter_stage": window_stage_code(
            observation.get("counter"),
            bool(observation.get("flushafter_valid", False)),
        ),
    }


# ---------------------------------------------------------------------------
# Definition validation and instantiation.
# ---------------------------------------------------------------------------


def validate_group_definitions():
    """Assert the group set, point names and traceability tables are consistent."""
    names = [group.name for group in ALL_GROUPS]
    if len(names) != len(set(names)):
        raise AssertionError("duplicate coverage group names: " + repr(names))
    if set(names) != set(SAMPLE_FIELDS):
        raise AssertionError("SAMPLE_FIELDS does not match group names")
    for group in ALL_GROUPS:
        if group.name not in GROUP_METADATA:
            raise AssertionError("missing metadata for " + group.name)
    for group in FORMAL_GROUPS:
        meta = GROUP_METADATA[group.name]
        if not meta["capture"]:
            raise AssertionError("formal group must capture: " + group.name)
        for fp in meta["functional_points"]:
            if FP_TO_GROUP.get(fp) != group.name:
                raise AssertionError("functional point " + fp + " is not mapped to " + group.name)
    for group in AUX_GROUPS:
        if GROUP_METADATA[group.name]["capture"]:
            raise AssertionError("self-check group must not capture: " + group.name)
    for fp, group in FP_TO_GROUP.items():
        if group not in names:
            raise AssertionError("functional point assigned to unknown group: " + fp)
    for group_name, values in COVERAGE_TARGET_TO_GROUPS.items():
        for group in values:
            if group not in names:
                raise AssertionError("coverage target " + group_name + " references " + group)
    # Every spec checkpoint must map to an existing group, the same group as its
    # functional point, and only to point names that the group actually samples.
    covered_fps = set()
    for checkpoint, meta in CHECKPOINT_COVERAGE.items():
        group = meta["group"]
        if group not in names:
            raise AssertionError("checkpoint " + checkpoint + " references " + group)
        fp = checkpoint[3:]
        covered_fps.add(fp)
        if fp not in FP_TO_GROUP:
            raise AssertionError("checkpoint " + checkpoint + " has no functional point mapping")
        if FP_TO_GROUP[fp] != group:
            raise AssertionError(
                "checkpoint " + checkpoint + " group disagrees with FP_TO_GROUP"
            )
        allowed = SAMPLE_FIELDS[group]
        for point in meta["points"]:
            if point not in allowed:
                raise AssertionError(
                    "checkpoint " + checkpoint + " samples unknown point " + point
                    + " for " + group
                )
    if covered_fps != set(FP_TO_GROUP):
        raise AssertionError("CHECKPOINT_COVERAGE does not cover every functional point")
    # Guards against making a run look green by lowering targets or hiding bins.
    for group in FORMAL_GROUPS:
        if group.goal != 100.0:
            raise AssertionError("formal group goal lowered: " + group.name)
        if tuple(group.crosses):
            raise AssertionError("standalone cross declared on " + group.name)
        for point in group.points:
            if point.goal != 100.0:
                raise AssertionError(
                    "point goal lowered: " + group.name + "." + point.name
                )
            if point.weight != 1:
                raise AssertionError(
                    "point down-weighted: " + group.name + "." + point.name
                )
    return True


DEFAULT_INSTANCE = "RedirectGenerator"


def _group_instance(instance, group_name):
    """Return the unique coverage instance name for one group.

    Toffee keys captured coverage by instance name. Each group must therefore
    get its own nonempty instance string (see Guide_Doc/ut-coverage.md, which
    uses "queue.activity"); reusing one instance for multiple group schemas
    makes the run-final merge reject the schema mismatch.
    """
    return str(instance) + "." + group_name


def instantiate_formal(instance=DEFAULT_INSTANCE):
    """Instantiate the eight formal groups with capture enabled.

    The instance argument is a prefix, not the DUT object; every group gets a
    unique coverage instance name derived from it.
    """
    return {
        group.name: group.instantiate(
            _group_instance(instance, group.name), capture=True
        )
        for group in FORMAL_GROUPS
    }


def instantiate_aux(instance=DEFAULT_INSTANCE):
    """Instantiate the self-check groups with capture disabled."""
    return {
        group.name: group.instantiate(
            _group_instance(instance, group.name), capture=False
        )
        for group in AUX_GROUPS
    }


def instantiate_all(instance=DEFAULT_INSTANCE):
    """Instantiate every group; formal groups capture, self-check groups do not."""
    groups = instantiate_formal(instance)
    groups.update(instantiate_aux(instance))
    return groups


# ---------------------------------------------------------------------------
# Manual sampling helpers.
# ---------------------------------------------------------------------------

_AUX_FAILURES = []


def reset_aux_state():
    """Clear the in-process self-check failure list."""
    del _AUX_FAILURES[:]


def sample_group(groups, group_name, point_values):
    """Sample one group with a point-name to value mapping."""
    if group_name not in SAMPLE_FIELDS:
        raise KeyError("unknown coverage group: " + str(group_name))
    allowed = SAMPLE_FIELDS[group_name]
    unknown = [key for key in point_values if key not in allowed]
    if unknown:
        raise KeyError("unknown points for " + group_name + ": " + repr(unknown))
    return groups[group_name].sample(dict(point_values))


_FORMAL_BUILDERS = (
    ("G-INPUT", input_points),
    ("G-SELECT", select_points),
    ("G-GATING", gating_points),
    ("G-PIPELINE", pipeline_points),
    ("G-FLUSH-SUPPRESS", flush_suppress_points),
    ("G-FLUSH-WINDOW", flush_window_points),
    ("G-ROBFLUSH", robflush_points),
    ("G-RESET", reset_points),
)


_GROUP_BUILDERS = {
    "G-INPUT": input_points,
    "G-SELECT": select_points,
    "G-GATING": gating_points,
    "G-PIPELINE": pipeline_points,
    "G-FLUSH-SUPPRESS": flush_suppress_points,
    "G-FLUSH-WINDOW": flush_window_points,
    "G-ROBFLUSH": robflush_points,
    "G-RESET": reset_points,
    "AUX-INPUT-STABLE": aux_input_points,
    "AUX-SELECT-ORACLE": aux_select_points,
    "AUX-WINDOW-MODEL": aux_window_points,
}


def sample_checkpoint(groups, checkpoint_id, observation):
    """Sample exactly the points tied to one spec checkpoint.

    This is the executable sampling entry referenced by CHECKPOINT_COVERAGE:
    it derives every point value from the same real observation dictionary the
    scenario uses, then samples only the points listed for the checkpoint. The
    checkpoint ID itself is preserved in CHECKPOINT_COVERAGE so the batched
    coverage check can trace spec -> group -> points -> sampling entry.
    """
    if checkpoint_id not in CHECKPOINT_COVERAGE:
        raise KeyError("unknown checkpoint: " + str(checkpoint_id))
    meta = CHECKPOINT_COVERAGE[checkpoint_id]
    group_name = meta["group"]
    builder = _GROUP_BUILDERS[group_name]
    values = builder(observation)
    point_values = {point: values[point] for point in meta["points"]}
    return sample_group(groups, group_name, point_values)


def sample_formal_observation(groups, observation):
    """Sample all formal groups from one scenario observation dictionary."""
    results = {}
    for group_name, builder in _FORMAL_BUILDERS:
        results[group_name] = sample_group(groups, group_name, builder(observation))
    return results


def record_aux_result(groups, group_name, match_point, matched, point_values):
    """Sample a self-check group and record a mismatch for later assertion.

    The caller supplies which point encodes the match/mismatch outcome and the
    remaining point values. This keeps the aux groups entirely local while
    still providing an executable consistency check.
    """
    values = dict(point_values)
    values[match_point] = "match" if matched else "mismatch"
    result = sample_group(groups, group_name, values)
    if not matched:
        _AUX_FAILURES.append((group_name, values))
    return result


def assert_aux_clean():
    """Raise if any self-check mismatch was recorded in this process."""
    if _AUX_FAILURES:
        detail = "; ".join(group + " " + repr(values) for group, values in _AUX_FAILURES)
        raise AssertionError("self-check coverage mismatch: " + detail)
    return True

# Review record for stage 7.2 (functional bins and real sampling points).
# It records the model decisions so a later edit that lowers a target, hides a
# miss with an ignore bin, or weakens the cross coverage is visible.
COVERAGE_MODEL_AUDIT = {
    'goal': (
        'All formal and self-check groups keep the CoverGroupDef default goal',
        'of 100 and every point keeps the CoverPointDef default goal of 100.',
        'No item deletes a bin or lowers a target to make a run look green.',
    ),
    'hit_threshold': (
        'Every normal bin is created by Bin.values with the Toffee default',
        'at_least=1. A bin counts only after a real sample, so an unhit open',
        'bin stays visible instead of being converted to a pass.',
    ),
    'weight': (
        'Every point keeps the default weight 1. No point is down-weighted;',
        'all behaviour families contribute equally to the group percentage.',
    ),
    'ignore_illegal_masked': (
        'Contract-forbidden outcomes are illegal bins: they remain declared and',
        'raise under illegal_policy=raise if produced, but are not part of the',
        'scored legal-outcome goal. The two open observations (level0 and X) are',
        'ignored bins because no independent oracle exists yet; they remain',
        'declared and recorded, and become scored once external evidence lands.',
    ),
    'crosses': (
        'No standalone Toffee Cross is declared. The COV-* cross axes from',
        'the verification table are encoded as composite point bins so the',
        'product stays readable and finite: relation x source in G-SELECT',
        '(flag_value_relation / tie_class / selected_source); source x field',
        'group in G-GATING (selected_source / special_fields_profile /',
        'marker_combo / common_field_source); hold x next accept in',
        'G-PIPELINE (hold_class / valid_sequence_class); window stage x',
        'source in G-FLUSH-WINDOW and G-FLUSH-SUPPRESS (counter_stage /',
        'record_source / suppress_reason / per_source_result); robFlush x',
        'prior valid in G-ROBFLUSH (robflush / inflight_class); reset phase',
        'x first accept in G-RESET (reset_phase / post_reset_accept).',
    ),
    'revision': (
        'No coverage item was removed or lowered while adding checkpoint',
        'traceability. The only additions are the G-RESET counter_x point',
        'and the checkpoint table; both are additive and keep open items open.',
    ),
}
