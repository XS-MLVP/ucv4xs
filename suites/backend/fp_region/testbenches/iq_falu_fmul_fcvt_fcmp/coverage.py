"""Functional coverage model for IssueQueueFaluFmulFcvtFcmp.

The model is organised as one formal coverage group per design behaviour family
(G-ENQ ... G-RESET). Every cover point keeps the exact checkpoint and
requirement identifiers in its description so the batch checkpoint review can
trace each bin back to the accepted design and verification specifications.

This module only defines coverage groups, bins and the sampling assembly points.
It does not claim that sampling has run, that any bin was reached, or that an
independent oracle compared a DUT response. The environment stage must connect
the monitor snapshots and the signal binding to the real DUT and the real
comparison path.
"""

from __future__ import annotations

try:
    from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

    TOFFEE_AVAILABLE = True
except Exception as _toffee_error:  # pragma: no cover - static tooling fallback
    TOFFEE_AVAILABLE = False
    TOFFEE_IMPORT_ERROR = repr(_toffee_error)

    class _FallbackBin:
        @staticmethod
        def values(*values):
            return ("values", values)

        @staticmethod
        def ignore(spec):
            return ("ignore", spec)

        @staticmethod
        def illegal(spec):
            return ("illegal", spec)

    class _FallbackDefinition:
        def __init__(self, name, points=(), description=""):
            self.name = name
            self.points = points
            self.description = description

        def instantiate(self, instance, **kwargs):
            return _FallbackInstance(instance, self)

    class _FallbackInstance:
        def __init__(self, name, definition):
            self.name = name
            self.definition = definition
            self.fields = {}

        def bind(self, **kwargs):
            self.fields.update(kwargs.get("fields") or {})

        def sample(self, *args, **kwargs):
            return None

    class _FallbackExecution:
        def __init__(self, backend, coverage=()):
            self.backend = backend
            self.coverage = tuple(coverage)

    Bin = _FallbackBin
    CoverGroupDef = lambda name, points=(), description="": _FallbackDefinition(  # noqa: E731
        name, points, description
    )
    CoverPointDef = lambda name, bins=None, description="": _FallbackDefinition(  # noqa: E731
        name, bins or {}, description
    )
    Execution = _FallbackExecution
    RisingEdge = lambda clock: ("rising-edge", clock)  # noqa: E731


DEFAULT_GOAL = 100

#: Cover points whose matcher values are the numeric signal/field values rather
#: than the semantic bin labels. Semantic classification points match their bin
#: label string so the environment can feed the observed class directly.
NUMERIC_POINTS = frozenset(
    {
        "raw_validnum",
        "raw_canaccept",
        "raw_deq_valid",
        "wbbusy_int_bits",
        "wbbusy_fp_bits",
    }
)

#: Open/inferred or otherwise observation-only bins that cannot be required to
#: hit without an independent contract. They stay declared (not deleted) but do
#: not gate the group goal; see POINT_BIN_LEDGER open_bins and the verification
#: spec open/inferred scenarios.
IGNORE_BINS = {
    "enq_srcstate_polarity": ("unproven",),
    "wakeup_fma_m4": ("unproven",),
    "resp_match": ("unproven_phase",),
    "resp_ex0_fail_lat1": ("unproven",),
    "ldcancel_channel": ("unproven",),
    "ldcancel_scope": ("unproven",),
    "wbbusy_fuclass": ("bit23_observed", "open_unresolved"),
    # Load-bypass channel/source mapping is open (R-LDCANCEL-CH); only the
    # mapping-independent non-load property is a required hit.
    "ldcancel_source_class": ("load_matched", "load_unmatched"),
    # "partial" means the emission was not matched to the input history; the
    # checker rejects that before coverage sampling, so it is not a passive
    # observable state.
    "issue_payload_fields": ("partial",),
}

#: Contract-violation outcomes. A correct DUT never produces them; they remain
#: declared as illegal bins so an observed hit would be reported, not silently
#: counted as normal coverage.
ILLEGAL_BINS = {
    "enq_accept_outcome": ("fast_full_blocked",),
    "enq_transfer_class": ("full_blocked",),
    "issue_selection": ("order_violation",),
    "issue_payload_compare": ("mismatch",),
    "status_validnum_match": ("mismatch",),
    "resp_release_count": ("multiple",),
    "resp_srccancel_target": ("collateral",),
    "reset_validnum": ("nonzero",),
    "reset_deq_quiet": ("active",),
    "reset_old_item_emitted": ("yes",),
}


def _bins(name, labels):
    numeric = name in NUMERIC_POINTS
    bins = {}
    for label, value in labels.items():
        spec = Bin.values(value) if numeric else Bin.values(label)
        if label in IGNORE_BINS.get(name, ()):
            spec = Bin.ignore(spec)
        elif label in ILLEGAL_BINS.get(name, ()):
            spec = Bin.illegal(spec)
        bins[label] = spec
    return bins


def _cover_point(name, labels, description):
    bins = _bins(name, labels)
    try:
        return CoverPointDef(name, bins, description=description)
    except TypeError:
        return CoverPointDef(name, bins)


def _cover_group(name, points, description):
    points = tuple(points)
    try:
        return CoverGroupDef(name, points, description=description)
    except TypeError:
        return CoverGroupDef(name, points)


G_ENQ = _cover_group(
    "issuequeue.enq",
    (
        _cover_point(
            "enq_accept_outcome",
            {
                "idle": 0,
                "accepted": 1,
                "flush_suppressed": 2,
                "staging_retained": 3,
                "fast_full_blocked": 4,
            },
            "C-ENQ-ACCEPT C-ENQ-TRANSFER; R-ENQ-ACCEPT R-ENQ-TRANSFER; "
            "observe in_enq_0_valid/in_enq_1_valid, in_flush_valid, out_validNum",
        ),
        _cover_point(
            "enq_channel_mask",
            {"none": 0, "channel0": 1, "channel1": 2, "both": 3},
            "C-ENQ-DUAL; R-ENQ-TRANSFER; observe which enqueue channel was accepted "
            "and the distinct deq identity of both channels",
        ),
        _cover_point(
            "enq_transfer_class",
            {
                "no_transfer": 0,
                "single_transfer": 1,
                "dual_transfer": 2,
                "staging_retained": 3,
                "full_blocked": 4,
            },
            "C-ENQ-TRANSFER C-ENQ-DUAL; R-ENQ-TRANSFER; observe staging to fast-body "
            "transfer, fast-body free-slot count and canAccept",
        ),
        _cover_point(
            "enq_srcstate_polarity",
            {"waiting": 0, "ready": 1, "unproven": 2},
            "C-ENQ-SRCSTATE; R-ENQ-SRCSTATE; OPEN/INFERRED gap: srcState polarity "
            "and wakeup merge are not confirmed by an independent contract",
        ),
        _cover_point(
            "enq_validnum_delta",
            {"decrease": 0, "unchanged": 1, "increase": 2},
            "C-ENQ-ACCEPT C-STATUS; R-ENQ-ACCEPT R-STATUS; observe out_validNum "
            "change around a sampled acceptance cycle",
        ),
        _cover_point(
            "enq_canaccept_after",
            {"low": 0, "high": 1},
            "C-ENQ-TRANSFER; R-ENQ-TRANSFER; observe out_canAccept after the "
            "acceptance or transfer cycle",
        ),
    ),
    "G-ENQ acceptance, two-level transfer and initial source state; "
    "checkpoints C-ENQ-ACCEPT C-ENQ-TRANSFER C-ENQ-DUAL C-ENQ-SRCSTATE",
)

G_WAKEUP = _cover_group(
    "issuequeue.wakeup",
    (
        _cover_point(
            "wakeup_match_kind",
            {"miss": 0, "hit": 1, "multilane_hit": 2},
            "C-WAKEUP-MATCH; R-WAKEUP-MATCH; observe wen and pdest against the "
            "pending psrc set and the ready transition of the matched item",
        ),
        _cover_point(
            "wakeup_network",
            {"none": 0, "m4": 1, "m2": 2, "m2d1": 3},
            "C-WAKEUP-MATCH C-WAKEUP-LOADDEP; R-WAKEUP-MATCH R-WAKEUP-LOADDEP; "
            "observe fpWbM4Vec, fpWbM2Vec and fpWbM2D1Vec lane broadcasts",
        ),
        _cover_point(
            "wakeup_loaddep",
            {"absent": 0, "captured": 1},
            "C-WAKEUP-LOADDEP; R-WAKEUP-LOADDEP; observe deq bypassDelay, "
            "bypassSource idx and loadDependency fields",
        ),
        _cover_point(
            "wakeup_fma_m4",
            {"isload_miss": 0, "isload_hit": 1, "unproven": 2},
            "C-WAKEUP-FMA-M4; R-WAKEUP-FMA-M4; INFERRED gap: fmaSrc3Wait and "
            "fmaSrc3LoadM4 semantics need the upstream FMA/load contract",
        ),
        _cover_point(
            "wakeup_ready_transition",
            {"unchanged": 0, "became_ready": 1},
            "C-WAKEUP-MATCH; R-WAKEUP-MATCH; observe whether the sampled item "
            "entered the independent ready set after the broadcast",
        ),
    ),
    "G-WAKEUP writeback matching, loadDependency capture and fma M4 source "
    "recording; checkpoints C-WAKEUP-MATCH C-WAKEUP-LOADDEP C-WAKEUP-FMA-M4",
)

G_ISSUE = _cover_group(
    "issuequeue.issue",
    (
        _cover_point(
            "issue_deq_valid",
            {"idle": 0, "valid": 1},
            "C-DEQ-VALID; R-DEQ-VALID; observe out_deq_0_valid each sampled cycle "
            "against the independent issuable-set emptiness predicate",
        ),
        _cover_point(
            "issue_candidate_count",
            {"none": 0, "single": 1, "multiple": 2},
            "C-ISSUE-OLDEST; R-ISSUE-OLDEST; observe the independent candidate "
            "count for the sampled cycle",
        ),
        _cover_point(
            "issue_candidate_source",
            {"none": 0, "fast_body": 1, "entry_staging": 2},
            "C-ISSUE-OLDEST; R-ISSUE-OLDEST; observe fast-body preference over a "
            "possibly older entry-staging candidate",
        ),
        _cover_point(
            "issue_selection",
            {"idle": 0, "oldest_fast": 1, "oldest_staging": 2, "order_violation": 3},
            "C-ISSUE-OLDEST; R-ISSUE-OLDEST; compare the selected deq identity "
            "with the independent two-level age model",
        ),
        _cover_point(
            "issue_payload_fields",
            {"not_issued": 0, "partial": 1, "all_compared": 2},
            "C-DEQ-PAYLOAD; R-DEQ-PAYLOAD; count the deq payload port groups "
            "actually compared on the emission cycle",
        ),
        _cover_point(
            "issue_payload_compare",
            {"not_issued": 0, "match": 1, "mismatch": 2},
            "C-DEQ-PAYLOAD; R-DEQ-PAYLOAD; compare the deq payload with the input "
            "history of the selected item",
        ),
        _cover_point(
            "issue_continuity",
            {"single": 0, "back_to_back": 1, "gap": 2},
            "C-ISSUE-OLDEST C-DEQ-VALID; R-ISSUE-OLDEST R-DEQ-VALID; observe "
            "consecutive emission cycles and no re-emission of an issued item",
        ),
    ),
    "G-ISSUE age arbitration, single emission port and complete deq payload; "
    "checkpoints C-ISSUE-OLDEST C-DEQ-VALID C-DEQ-PAYLOAD",
)

G_RESP = _cover_group(
    "issuequeue.resp",
    (
        _cover_point(
            "resp_phase",
            {"none": 0, "is0": 1, "is1": 2, "ex0": 3, "ex1": 4},
            "C-RESP-SUCCESS C-RESP-FAIL C-RESP-SRCCANCEL; R-RESP-SUCCESS "
            "R-RESP-FAIL R-RESP-SRCCANCEL; observe the injected phase group",
        ),
        _cover_point(
            "resp_outcome",
            {"none": 0, "success": 1, "fail": 2, "srccancel": 3},
            "C-RESP-SUCCESS C-RESP-FAIL C-RESP-SRCCANCEL; R-RESP-SUCCESS "
            "R-RESP-FAIL R-RESP-SRCCANCEL; observe which response result arrived",
        ),
        _cover_point(
            "resp_match",
            {"ignored": 0, "matched": 1, "unproven_phase": 2},
            "C-RESP-PHASE; R-RESP-PHASE; OPEN gap: external phase-to-cycle mapping "
            "is not independently defined; use the single-phase unique-hit invariant",
        ),
        _cover_point(
            "resp_release_count",
            {"none": 0, "once": 1, "multiple": 2},
            "C-RESP-SUCCESS; R-RESP-SUCCESS; observe out_validNum and the item "
            "leaving deq exactly once",
        ),
        _cover_point(
            "resp_srccancel_target",
            {"none": 0, "target_only": 1, "collateral": 2},
            "C-RESP-SRCCANCEL; R-RESP-SRCCANCEL; observe that only the targeted "
            "source or item is affected",
        ),
        _cover_point(
            "resp_ex0_fail_lat1",
            {"inactive": 0, "active": 1, "unproven": 2},
            "C-RESP-PHASE; R-RESP-PHASE; OPEN gap: ex0RespFailLat1 channel "
            "semantics are not independently defined",
        ),
    ),
    "G-RESP response phase consumption, release and source cancellation; "
    "checkpoints C-RESP-SUCCESS C-RESP-FAIL C-RESP-SRCCANCEL C-RESP-PHASE",
)

G_FLUSH = _cover_group(
    "issuequeue.flush",
    (
        _cover_point(
            "flush_hit",
            {"miss": 0, "hit": 1},
            "C-FLUSH-CLEAR; R-FLUSH-CLEAR; observe the clear predicate membership "
            "of the sampled queue items",
        ),
        _cover_point(
            "flush_level",
            {"level0": 0, "level1": 1},
            "C-FLUSH-CLEAR; R-FLUSH-CLEAR; observe in_flush_bits_level effect on "
            "the equal-robIdx clear point",
        ),
        _cover_point(
            "flush_isformer",
            {"former0": 0, "former1": 1},
            "C-FLUSH-CLEAR; R-FLUSH-CLEAR; observe in_flush_bits_robIdx_isFormer "
            "effect on the equal-robIdx clear point",
        ),
        _cover_point(
            "flush_robidx_relation",
            {"same": 0, "adjacent": 1, "wrapped": 2, "unrelated": 3},
            "C-FLUSH-CLEAR; R-FLUSH-CLEAR; observe same-index, adjacent-index and "
            "flag-wrap robIdx relations against the independent predicate",
        ),
        _cover_point(
            "flush_issue_race",
            {"no_race": 0, "raced": 1},
            "C-FLUSH-CLEAR; R-FLUSH-CLEAR; observe the same-cycle deq output when "
            "the selected item is also flushed",
        ),
        _cover_point(
            "flush_enq_suppress",
            {"allowed": 0, "suppressed": 1},
            "C-FLUSH-CLEAR; R-FLUSH-CLEAR; observe that enqueue is suppressed on "
            "a flush-valid cycle",
        ),
    ),
    "G-FLUSH robIdx predicate, clear and same-cycle enqueue suppression; "
    "checkpoint C-FLUSH-CLEAR",
)

G_LDCANCEL = _cover_group(
    "issuequeue.ldcancel",
    (
        _cover_point(
            "ldcancel_issued",
            {"unissued": 0, "issued_ignored": 1},
            "C-LDCANCEL; R-LDCANCEL; observe that ldCancel does not disturb an "
            "already issued item",
        ),
        _cover_point(
            "ldcancel_source_class",
            {"nonload_untouched": 0, "load_matched": 1, "load_unmatched": 2},
            "C-LDCANCEL; R-LDCANCEL; observe non-load sources remain and only a "
            "matched load bypass source is cancelled",
        ),
        _cover_point(
            "ldcancel_channel",
            {"none": 0, "ch0": 1, "ch1": 2, "ch2": 3, "unproven": 4},
            "C-LDCANCEL-CH; R-LDCANCEL-CH; OPEN gap: the three ldCancel channels "
            "are not independently mapped to bypassSource idx or load phase",
        ),
        _cover_point(
            "ldcancel_scope",
            {"none": 0, "partial_source": 1, "all_sources": 2, "unproven": 3},
            "C-LDCANCEL C-LDCANCEL-CH; R-LDCANCEL R-LDCANCEL-CH; observe partial "
            "source cancellation versus whole-item cancellation",
        ),
    ),
    "G-LDCANCEL cancellation of unissued load-bypass sources; checkpoints "
    "C-LDCANCEL C-LDCANCEL-CH",
)

G_STATUS = _cover_group(
    "issuequeue.status",
    (
        _cover_point(
            "status_validnum_level",
            {"empty": 0, "single": 1, "half": 10, "boundary19": 19, "full": 20},
            "C-STATUS; R-STATUS; observe out_validNum against the independent "
            "two-entry staging plus eighteen-entry fast-body occupancy model",
        ),
        _cover_point(
            "status_validnum_match",
            {"mismatch": 0, "match": 1},
            "C-STATUS; R-STATUS; compare out_validNum with the independent total "
            "occupancy count",
        ),
        _cover_point(
            "status_canaccept",
            {"low": 0, "high": 1},
            "C-STATUS; R-STATUS; observe out_canAccept against fast-body free-slot "
            "count at least two",
        ),
        _cover_point(
            "status_canaccept_threshold",
            {"free_lt2": 0, "free_ge2": 1},
            "C-STATUS; R-STATUS; observe the free-slot one-to-two boundary that "
            "distinguishes canAccept from validNum<20",
        ),
    ),
    "G-STATUS occupancy count and canAccept threshold; checkpoint C-STATUS",
)

G_WBBUSY = _cover_group(
    "issuequeue.wbbusy",
    (
        _cover_point(
            "wbbusy_int_valid",
            {"invalid": 0, "valid": 1},
            "C-WBBUSY; R-WBBUSY; observe int reservation valid against "
            "issued and gpWen and fuType[14]==0",
        ),
        _cover_point(
            "wbbusy_fp_valid",
            {"invalid": 0, "valid": 1},
            "C-WBBUSY; R-WBBUSY; observe fp reservation valid against "
            "issued and fuType[14]==0",
        ),
        _cover_point(
            "wbbusy_int_bits",
            {"bits3": 3, "bits4": 4, "bits5": 5, "bits6": 6, "bits7": 7,
             "bits8": 8, "bits9": 9, "bits10": 10},
            "C-WBBUSY; R-WBBUSY; observe int reservation bits equal to the emitted "
            "latency plus three",
        ),
        _cover_point(
            "wbbusy_fp_bits",
            {"bits3": 3, "bits4": 4, "bits5": 5, "bits6": 6, "bits7": 7,
             "bits8": 8, "bits9": 9, "bits10": 10},
            "C-WBBUSY; R-WBBUSY; observe fp reservation bits equal to the emitted "
            "latency plus three",
        ),
        _cover_point(
            "wbbusy_noissue",
            {"issue": 0, "no_issue": 1},
            "C-WBBUSY; R-WBBUSY; observe that both reservation valid fields and "
            "bits are zero when out_deq_0_valid is zero",
        ),
        _cover_point(
            "wbbusy_gpwen",
            {"absent": 0, "present": 1},
            "C-WBBUSY; R-WBBUSY; distinguish int reservation gating by the emitted "
            "gpWen field",
        ),
        _cover_point(
            "wbbusy_futype14",
            {"bit14_clear": 0, "bit14_set": 1},
            "C-WBBUSY C-FUCLASS; R-WBBUSY R-FUCLASS; observe fuType[14] gating; "
            "the full fuType classification remains OPEN",
        ),
        _cover_point(
            "wbbusy_mask_semantics",
            {"open_unresolved": 1},
            "C-WBBUSY-SEM; R-WBBUSY-SEM; OPEN gap: the 12-bit busy mask threshold "
            "semantics are not independently defined",
        ),
        _cover_point(
            "wbbusy_fuclass",
            {"bit14_clear": 0, "bit14_set": 1, "bit23_observed": 2, "open_unresolved": 3},
            "C-FUCLASS; R-FUCLASS; OPEN gap: fuType bit14 and bit23 instruction "
            "classification is not independently defined",
        ),
    ),
    "G-WBBUSY writeback busy-table reservation formula and gates; checkpoints "
    "C-WBBUSY C-WBBUSY-SEM C-FUCLASS",
)

G_RESET = _cover_group(
    "issuequeue.reset",
    (
        _cover_point(
            "reset_cycle_kind",
            {"normal": 0, "nonempty_reset": 1, "empty_reset": 2},
            "C-RESET; R-RESET; observe reset with occupied and empty queue states",
        ),
        _cover_point(
            "reset_validnum",
            {"zero": 0, "nonzero": 1},
            "C-RESET; R-RESET; observe out_validNum after reset release",
        ),
        _cover_point(
            "reset_deq_quiet",
            {"quiet": 0, "active": 1},
            "C-RESET; R-RESET; observe out_deq_0_valid after reset release",
        ),
        _cover_point(
            "reset_old_item_emitted",
            {"no": 0, "yes": 1},
            "C-RESET; R-RESET; observe that no pre-reset item is emitted after "
            "reset release",
        ),
    ),
    "G-RESET asynchronous clear of staging and fast body; checkpoint C-RESET",
)

G_AUX_SIGNAL = _cover_group(
    "issuequeue.aux_signal",
    (
        _cover_point(
            "raw_validnum",
            {"zero": 0, "one": 1, "ten": 10, "nineteen": 19, "twenty": 20},
            "AUX-C-STATUS; R-STATUS; direct-signal sample of out_validNum",
        ),
        _cover_point(
            "raw_canaccept",
            {"low": 0, "high": 1},
            "AUX-C-STATUS; R-STATUS; direct-signal sample of out_canAccept",
        ),
        _cover_point(
            "raw_deq_valid",
            {"idle": 0, "valid": 1},
            "AUX-C-DEQ-VALID; R-DEQ-VALID; direct-signal sample of out_deq_0_valid",
        ),
    ),
    "Auxiliary capture=False signal group for local sampling and assertions; "
    "not formal behaviour-family credit",
)

G_AUX_SELFTEST = _cover_group(
    "issuequeue.aux_selftest",
    (
        _cover_point(
            "status_occupancy_match",
            {"inconsistent": 0, "consistent": 1},
            "AUX-C-STATUS; R-STATUS; local occupancy model assertion only",
        ),
        _cover_point(
            "wbbusy_formula_match",
            {"inconsistent": 0, "consistent": 1},
            "AUX-C-WBBUSY; R-WBBUSY; local reservation formula assertion only",
        ),
        _cover_point(
            "contract_matrix_consistency",
            {"inconsistent": 0, "consistent": 1},
            "AUX-CONTRACT; mechanical family/result-domain/scenario/checkpoint "
            "ledger consistency only",
        ),
    ),
    "Auxiliary capture=False self-check group; local assertions and mechanical "
    "ledger consistency, not DUT functional credit",
)


FORMAL_GROUP_SPECS = (
    {
        "family": "G-ENQ",
        "instance": "issuequeue.enq",
        "group_def": G_ENQ,
        "sampling": "monitor",
        "requirements": ("R-ENQ-ACCEPT", "R-ENQ-TRANSFER", "R-ENQ-SRCSTATE"),
        "checkpoints": ("C-ENQ-ACCEPT", "C-ENQ-TRANSFER", "C-ENQ-DUAL", "C-ENQ-SRCSTATE"),
        "scenarios": (
            "S-ENQ-SINGLE", "S-ENQ-DUAL", "S-ENQ-STAGING-RETAIN",
            "S-ENQ-FLUSH-SUPPRESS", "S-ENQ-SRCSTATE",
        ),
        "deferred_scenarios": ("S-ENQ-SRCSTATE",),
        "observation": "in_enq_k_valid/bits, in_flush_valid, out_validNum, "
                       "out_canAccept, later deq identity",
        "fields": (
            "enq_accept_outcome", "enq_channel_mask", "enq_transfer_class",
            "enq_srcstate_polarity", "enq_validnum_delta", "enq_canaccept_after",
        ),
    },
    {
        "family": "G-WAKEUP",
        "instance": "issuequeue.wakeup",
        "group_def": G_WAKEUP,
        "sampling": "monitor",
        "requirements": ("R-WAKEUP-MATCH", "R-WAKEUP-LOADDEP", "R-WAKEUP-FMA-M4"),
        "checkpoints": ("C-WAKEUP-MATCH", "C-WAKEUP-LOADDEP", "C-WAKEUP-FMA-M4"),
        "scenarios": (
            "S-WAKEUP-HIT", "S-WAKEUP-MISS", "S-WAKEUP-MULTILANE",
            "S-WAKEUP-LOADDEP", "S-WAKEUP-FMA-M4",
        ),
        "deferred_scenarios": ("S-WAKEUP-FMA-M4",),
        "observation": "in_wakeup_fpWbM4Vec/fpWbM2Vec/fpWbM2D1Vec lanes, "
                       "pending psrc set, deq bypass and loadDependency fields",
        "fields": (
            "wakeup_match_kind", "wakeup_network", "wakeup_loaddep",
            "wakeup_fma_m4", "wakeup_ready_transition",
        ),
    },
    {
        "family": "G-ISSUE",
        "instance": "issuequeue.issue",
        "group_def": G_ISSUE,
        "sampling": "monitor",
        "requirements": ("R-ISSUE-OLDEST", "R-DEQ-VALID", "R-DEQ-PAYLOAD"),
        "checkpoints": ("C-ISSUE-OLDEST", "C-DEQ-VALID", "C-DEQ-PAYLOAD"),
        "scenarios": (
            "S-ISSUE-SINGLE", "S-ISSUE-OLDEST-MULTI", "S-ISSUE-FAST-OVER-STAGING",
            "S-ISSUE-DEQ-VALID", "S-ISSUE-PAYLOAD-FIELDS",
        ),
        "deferred_scenarios": (),
        "observation": "out_deq_0_valid and the out_deq_0_bits_* payload, with the "
                       "independent two-level age model",
        "fields": (
            "issue_deq_valid", "issue_candidate_count", "issue_candidate_source",
            "issue_selection", "issue_payload_fields", "issue_payload_compare",
            "issue_continuity",
        ),
    },
    {
        "family": "G-RESP",
        "instance": "issuequeue.resp",
        "group_def": G_RESP,
        "sampling": "monitor",
        "requirements": (
            "R-RESP-SUCCESS", "R-RESP-FAIL", "R-RESP-SRCCANCEL", "R-RESP-PHASE",
        ),
        "checkpoints": (
            "C-RESP-SUCCESS", "C-RESP-FAIL", "C-RESP-SRCCANCEL", "C-RESP-PHASE",
        ),
        "scenarios": (
            "S-RESP-SUCCESS", "S-RESP-FAIL", "S-RESP-SRCCANCEL", "S-RESP-PHASE-MAP",
        ),
        "deferred_scenarios": ("S-RESP-PHASE-MAP",),
        "observation": "in_resps_is0/is1/ex0/ex1 fail/success/srcCancel, "
                       "in_resps_ex0RespFailLat1, out_validNum and deq disappearance",
        "fields": (
            "resp_phase", "resp_outcome", "resp_match", "resp_release_count",
            "resp_srccancel_target", "resp_ex0_fail_lat1",
        ),
    },
    {
        "family": "G-FLUSH",
        "instance": "issuequeue.flush",
        "group_def": G_FLUSH,
        "sampling": "monitor",
        "requirements": ("R-FLUSH-CLEAR",),
        "checkpoints": ("C-FLUSH-CLEAR",),
        "scenarios": (
            "S-FLUSH-HIT", "S-FLUSH-MISS", "S-FLUSH-LEVEL-FLAG", "S-FLUSH-ISSUE-RACE",
        ),
        "deferred_scenarios": (),
        "observation": "in_flush_valid, in_flush_bits_level/robIdx_flag/robIdx_value/"
                       "robIdx_isFormer, out_validNum and same-cycle deq",
        "fields": (
            "flush_hit", "flush_level", "flush_isformer", "flush_robidx_relation",
            "flush_issue_race", "flush_enq_suppress",
        ),
    },
    {
        "family": "G-LDCANCEL",
        "instance": "issuequeue.ldcancel",
        "group_def": G_LDCANCEL,
        "sampling": "monitor",
        "requirements": ("R-LDCANCEL", "R-LDCANCEL-CH"),
        "checkpoints": ("C-LDCANCEL", "C-LDCANCEL-CH"),
        "scenarios": (
            "S-LDCANCEL-ISSUED-IGNORE", "S-LDCANCEL-NONLOAD", "S-LDCANCEL-CH-MAP",
        ),
        "deferred_scenarios": ("S-LDCANCEL-CH-MAP",),
        "observation": "in_ldCancel_0/1/2_ld2Cancel, item issued state, bypass "
                       "source idx/load phase and loadDependency",
        "fields": (
            "ldcancel_issued", "ldcancel_source_class", "ldcancel_channel",
            "ldcancel_scope",
        ),
    },
    {
        "family": "G-STATUS",
        "instance": "issuequeue.status",
        "group_def": G_STATUS,
        "sampling": "monitor",
        "requirements": ("R-STATUS",),
        "checkpoints": ("C-STATUS",),
        "scenarios": ("S-STATUS-LEVELS", "S-STATUS-CANACCEPT-THRESHOLD"),
        "deferred_scenarios": (),
        "observation": "out_validNum and out_canAccept against the independent "
                       "occupancy model",
        "fields": (
            "status_validnum_level", "status_validnum_match", "status_canaccept",
            "status_canaccept_threshold",
        ),
    },
    {
        "family": "G-WBBUSY",
        "instance": "issuequeue.wbbusy",
        "group_def": G_WBBUSY,
        "sampling": "monitor",
        "requirements": ("R-WBBUSY", "R-WBBUSY-SEM", "R-FUCLASS"),
        "checkpoints": ("C-WBBUSY", "C-WBBUSY-SEM", "C-FUCLASS"),
        "scenarios": (
            "S-WBBUSY-INT", "S-WBBUSY-FP", "S-WBBUSY-GPWEN-ABSENT",
            "S-WBBUSY-NOISSUE", "S-WBBUSY-BIT14-SET", "S-WBBUSY-SEM", "S-FUCLASS",
        ),
        "deferred_scenarios": ("S-WBBUSY-SEM", "S-FUCLASS"),
        "observation": "out_deq_0_valid/bits_latency/bits_gpWen/bits_fuType and "
                       "out_toWbFuBusyTable_int/fp valid/bits",
        "fields": (
            "wbbusy_int_valid", "wbbusy_fp_valid", "wbbusy_int_bits",
            "wbbusy_fp_bits", "wbbusy_noissue", "wbbusy_gpwen",
            "wbbusy_futype14", "wbbusy_mask_semantics", "wbbusy_fuclass",
        ),
    },
    {
        "family": "G-RESET",
        "instance": "issuequeue.reset",
        "group_def": G_RESET,
        "sampling": "monitor",
        "requirements": ("R-RESET",),
        "checkpoints": ("C-RESET",),
        "scenarios": ("S-RESET-NONEMPTY", "S-RESET-EMPTY"),
        "deferred_scenarios": (),
        "observation": "reset, out_validNum, out_deq_0_valid and later new "
                       "transaction identity",
        "fields": (
            "reset_cycle_kind", "reset_validnum", "reset_deq_quiet",
            "reset_old_item_emitted",
        ),
    },
)

AUX_GROUP_SPECS = (
    {
        "family": "AUX-SIGNAL",
        "instance": "issuequeue.aux_signal",
        "group_def": G_AUX_SIGNAL,
        "sampling": "signal",
        "capture": False,
        "requirements": ("R-STATUS", "R-DEQ-VALID"),
        "checkpoints": ("C-STATUS", "C-DEQ-VALID"),
        "scenarios": ("S-STATUS-LEVELS", "S-ISSUE-DEQ-VALID"),
        "deferred_scenarios": (),
        "observation": "direct out_validNum, out_canAccept and out_deq_0_valid pins",
        "fields": ("raw_validnum", "raw_canaccept", "raw_deq_valid"),
        "pins": ("out_validNum", "out_canAccept", "out_deq_0_valid"),
    },
    {
        "family": "AUX-SELFTEST",
        "instance": "issuequeue.aux_selftest",
        "group_def": G_AUX_SELFTEST,
        "sampling": "monitor",
        "capture": False,
        "requirements": ("R-STATUS", "R-WBBUSY"),
        "checkpoints": ("C-STATUS", "C-WBBUSY"),
        "scenarios": ("S-STATUS-LEVELS", "S-WBBUSY-INT"),
        "deferred_scenarios": (),
        "observation": "local occupancy and reservation-formula snapshots plus the "
                       "mechanical contract ledger",
        "fields": (
            "status_occupancy_match", "wbbusy_formula_match",
            "contract_matrix_consistency",
        ),
    },
)

GROUP_SPECS = FORMAL_GROUP_SPECS + AUX_GROUP_SPECS
GROUPS = {spec["instance"]: spec["group_def"] for spec in GROUP_SPECS}
GROUPS_BY_FAMILY = {spec["family"]: spec["group_def"] for spec in GROUP_SPECS}
FUNCTIONAL_GROUPS = {spec["instance"]: spec["group_def"] for spec in FORMAL_GROUP_SPECS}

EXPECTED_FAMILIES = (
    "G-ENQ", "G-WAKEUP", "G-ISSUE", "G-RESP", "G-FLUSH",
    "G-LDCANCEL", "G-STATUS", "G-WBBUSY", "G-RESET",
)

EXPECTED_REQUIREMENTS = (
    "R-ENQ-ACCEPT", "R-ENQ-TRANSFER", "R-ENQ-SRCSTATE",
    "R-WAKEUP-MATCH", "R-WAKEUP-LOADDEP", "R-WAKEUP-FMA-M4",
    "R-ISSUE-OLDEST", "R-DEQ-VALID", "R-DEQ-PAYLOAD",
    "R-RESP-SUCCESS", "R-RESP-FAIL", "R-RESP-SRCCANCEL", "R-RESP-PHASE",
    "R-FLUSH-CLEAR",
    "R-LDCANCEL", "R-LDCANCEL-CH",
    "R-STATUS",
    "R-WBBUSY", "R-WBBUSY-SEM", "R-FUCLASS",
    "R-RESET",
)

EXPECTED_CHECKPOINTS = (
    "C-ENQ-ACCEPT", "C-ENQ-TRANSFER", "C-ENQ-DUAL", "C-ENQ-SRCSTATE",
    "C-WAKEUP-MATCH", "C-WAKEUP-LOADDEP", "C-WAKEUP-FMA-M4",
    "C-ISSUE-OLDEST", "C-DEQ-VALID", "C-DEQ-PAYLOAD",
    "C-RESP-SUCCESS", "C-RESP-FAIL", "C-RESP-SRCCANCEL", "C-RESP-PHASE",
    "C-FLUSH-CLEAR",
    "C-LDCANCEL", "C-LDCANCEL-CH",
    "C-STATUS",
    "C-WBBUSY", "C-WBBUSY-SEM", "C-FUCLASS",
    "C-RESET",
)

EXPECTED_SCENARIOS = (
    "S-ENQ-SINGLE", "S-ENQ-DUAL", "S-ENQ-STAGING-RETAIN",
    "S-ENQ-FLUSH-SUPPRESS", "S-ENQ-SRCSTATE",
    "S-WAKEUP-HIT", "S-WAKEUP-MISS", "S-WAKEUP-MULTILANE",
    "S-WAKEUP-LOADDEP", "S-WAKEUP-FMA-M4",
    "S-ISSUE-SINGLE", "S-ISSUE-OLDEST-MULTI", "S-ISSUE-FAST-OVER-STAGING",
    "S-ISSUE-DEQ-VALID", "S-ISSUE-PAYLOAD-FIELDS",
    "S-RESP-SUCCESS", "S-RESP-FAIL", "S-RESP-SRCCANCEL", "S-RESP-PHASE-MAP",
    "S-FLUSH-HIT", "S-FLUSH-MISS", "S-FLUSH-LEVEL-FLAG", "S-FLUSH-ISSUE-RACE",
    "S-LDCANCEL-ISSUED-IGNORE", "S-LDCANCEL-NONLOAD", "S-LDCANCEL-CH-MAP",
    "S-STATUS-LEVELS", "S-STATUS-CANACCEPT-THRESHOLD",
    "S-WBBUSY-INT", "S-WBBUSY-FP", "S-WBBUSY-GPWEN-ABSENT",
    "S-WBBUSY-NOISSUE", "S-WBBUSY-BIT14-SET", "S-WBBUSY-SEM", "S-FUCLASS",
    "S-RESET-NONEMPTY", "S-RESET-EMPTY",
)

CHECKPOINT_FAMILY = {
    "C-ENQ-ACCEPT": "G-ENQ",
    "C-ENQ-TRANSFER": "G-ENQ",
    "C-ENQ-DUAL": "G-ENQ",
    "C-ENQ-SRCSTATE": "G-ENQ",
    "C-WAKEUP-MATCH": "G-WAKEUP",
    "C-WAKEUP-LOADDEP": "G-WAKEUP",
    "C-WAKEUP-FMA-M4": "G-WAKEUP",
    "C-ISSUE-OLDEST": "G-ISSUE",
    "C-DEQ-VALID": "G-ISSUE",
    "C-DEQ-PAYLOAD": "G-ISSUE",
    "C-RESP-SUCCESS": "G-RESP",
    "C-RESP-FAIL": "G-RESP",
    "C-RESP-SRCCANCEL": "G-RESP",
    "C-RESP-PHASE": "G-RESP",
    "C-FLUSH-CLEAR": "G-FLUSH",
    "C-LDCANCEL": "G-LDCANCEL",
    "C-LDCANCEL-CH": "G-LDCANCEL",
    "C-STATUS": "G-STATUS",
    "C-WBBUSY": "G-WBBUSY",
    "C-WBBUSY-SEM": "G-WBBUSY",
    "C-FUCLASS": "G-WBBUSY",
    "C-RESET": "G-RESET",
}

CHECKPOINT_TRACE = {
    "C-ENQ-ACCEPT": {
        "group": "issuequeue.enq",
        "points": ("enq_accept_outcome", "enq_validnum_delta"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-ENQ-SINGLE", "S-ENQ-FLUSH-SUPPRESS"),
        "comparison": "environment checker compares accepted payload and the "
                      "validNum delta with the input history",
        "status": "active",
    },
    "C-ENQ-TRANSFER": {
        "group": "issuequeue.enq",
        "points": ("enq_transfer_class", "enq_canaccept_after", "enq_validnum_delta"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-ENQ-DUAL", "S-ENQ-STAGING-RETAIN"),
        "comparison": "environment checker compares transfer time, occupancy and "
                      "staging retention with the two-level queue model",
        "status": "active",
    },
    "C-ENQ-DUAL": {
        "group": "issuequeue.enq",
        "points": ("enq_channel_mask", "enq_transfer_class"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-ENQ-DUAL",),
        "comparison": "environment checker keeps the two channel identities distinct "
                      "through transfer and emission",
        "status": "active",
    },
    "C-ENQ-SRCSTATE": {
        "group": "issuequeue.enq",
        "points": ("enq_srcstate_polarity",),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-ENQ-SRCSTATE",),
        "comparison": "no independent polarity contract; open/inferred gap until "
                      "the upstream dispatch contract is provided",
        "status": "inferred",
    },
    "C-WAKEUP-MATCH": {
        "group": "issuequeue.wakeup",
        "points": ("wakeup_match_kind", "wakeup_network", "wakeup_ready_transition"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-WAKEUP-HIT", "S-WAKEUP-MISS", "S-WAKEUP-MULTILANE"),
        "comparison": "environment checker compares ready transitions with the "
                      "independent wen and pdest==psrc history",
        "status": "active",
    },
    "C-WAKEUP-LOADDEP": {
        "group": "issuequeue.wakeup",
        "points": ("wakeup_loaddep", "wakeup_network"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-WAKEUP-LOADDEP",),
        "comparison": "environment checker compares deq bypass and loadDependency "
                      "fields with the injected lane values",
        "status": "active",
    },
    "C-WAKEUP-FMA-M4": {
        "group": "issuequeue.wakeup",
        "points": ("wakeup_fma_m4",),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-WAKEUP-FMA-M4",),
        "comparison": "fields are observable but the FMA third-source/load contract "
                      "is missing; inferred gap, no semantic pass claim",
        "status": "inferred",
    },
    "C-ISSUE-OLDEST": {
        "group": "issuequeue.issue",
        "points": (
            "issue_candidate_count", "issue_candidate_source",
            "issue_selection", "issue_continuity",
        ),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": (
            "S-ISSUE-SINGLE", "S-ISSUE-OLDEST-MULTI", "S-ISSUE-FAST-OVER-STAGING",
        ),
        "comparison": "environment checker compares selected deq identity with the "
                      "independent fast-first two-level age model",
        "status": "active",
    },
    "C-DEQ-VALID": {
        "group": "issuequeue.issue",
        "points": ("issue_deq_valid",),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-ISSUE-DEQ-VALID",),
        "comparison": "environment checker compares each deq valid cycle with the "
                      "independent issuable-set emptiness predicate",
        "status": "active",
    },
    "C-DEQ-PAYLOAD": {
        "group": "issuequeue.issue",
        "points": ("issue_payload_fields", "issue_payload_compare"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-ISSUE-PAYLOAD-FIELDS",),
        "comparison": "environment checker compares every emitted deq payload group "
                      "with the selected item input history",
        "status": "active",
    },
    "C-RESP-SUCCESS": {
        "group": "issuequeue.resp",
        "points": ("resp_phase", "resp_outcome", "resp_release_count"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-RESP-SUCCESS",),
        "comparison": "environment checker confirms exactly one release on the "
                      "matching phase and no release on non-matching phases",
        "status": "active",
    },
    "C-RESP-FAIL": {
        "group": "issuequeue.resp",
        "points": ("resp_phase", "resp_outcome"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-RESP-FAIL",),
        "comparison": "environment checker confirms the matched fail cancels the "
                      "item and an unmatched fail is ignored",
        "status": "active",
    },
    "C-RESP-SRCCANCEL": {
        "group": "issuequeue.resp",
        "points": ("resp_phase", "resp_outcome", "resp_srccancel_target"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-RESP-SRCCANCEL",),
        "comparison": "environment checker confirms only the targeted source or "
                      "item is affected",
        "status": "active",
    },
    "C-RESP-PHASE": {
        "group": "issuequeue.resp",
        "points": ("resp_match", "resp_ex0_fail_lat1"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-RESP-PHASE-MAP",),
        "comparison": "single-phase unique-hit invariant is observable, but the "
                      "external phase mapping is open; no external-cycle pass claim",
        "status": "open",
    },
    "C-FLUSH-CLEAR": {
        "group": "issuequeue.flush",
        "points": (
            "flush_hit", "flush_level", "flush_isformer",
            "flush_robidx_relation", "flush_issue_race", "flush_enq_suppress",
        ),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": (
            "S-FLUSH-HIT", "S-FLUSH-MISS", "S-FLUSH-LEVEL-FLAG",
            "S-FLUSH-ISSUE-RACE",
        ),
        "comparison": "environment checker compares the cleared set with the "
                      "independent robIdx predicate and records the same-cycle deq",
        "status": "active",
    },
    "C-LDCANCEL": {
        "group": "issuequeue.ldcancel",
        "points": ("ldcancel_issued", "ldcancel_source_class", "ldcancel_scope"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-LDCANCEL-ISSUED-IGNORE", "S-LDCANCEL-NONLOAD"),
        "comparison": "mapping-independent subset: issued items are ignored and "
                      "non-load or unmatched sources remain unchanged",
        "status": "active",
    },
    "C-LDCANCEL-CH": {
        "group": "issuequeue.ldcancel",
        "points": ("ldcancel_channel", "ldcancel_scope"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-LDCANCEL-CH-MAP",),
        "comparison": "channel mapping is open; only the observable channel code "
                      "is registered, no mapped-hit pass claim",
        "status": "open",
    },
    "C-STATUS": {
        "group": "issuequeue.status",
        "points": (
            "status_validnum_level", "status_validnum_match",
            "status_canaccept", "status_canaccept_threshold",
        ),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-STATUS-LEVELS", "S-STATUS-CANACCEPT-THRESHOLD"),
        "comparison": "environment checker compares validNum and canAccept with the "
                      "independent occupancy model; aux_signal binds raw pins",
        "status": "active",
    },
    "C-WBBUSY": {
        "group": "issuequeue.wbbusy",
        "points": (
            "wbbusy_int_valid", "wbbusy_fp_valid", "wbbusy_int_bits",
            "wbbusy_fp_bits", "wbbusy_noissue", "wbbusy_gpwen",
            "wbbusy_futype14",
        ),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": (
            "S-WBBUSY-INT", "S-WBBUSY-FP", "S-WBBUSY-GPWEN-ABSENT",
            "S-WBBUSY-NOISSUE", "S-WBBUSY-BIT14-SET",
        ),
        "comparison": "environment checker compares int/fp valid and four-bit bits "
                      "with the independent latency-plus-three formula",
        "status": "active",
    },
    "C-WBBUSY-SEM": {
        "group": "issuequeue.wbbusy",
        "points": ("wbbusy_mask_semantics",),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-WBBUSY-SEM",),
        "comparison": "12-bit busy mask threshold semantics are open; no blocking "
                      "behavior can be claimed",
        "status": "open",
    },
    "C-FUCLASS": {
        "group": "issuequeue.wbbusy",
        "points": ("wbbusy_fuclass", "wbbusy_futype14"),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-FUCLASS",),
        "comparison": "fuType bit14 gate is observable but the full instruction "
                      "classification is open; no classification pass claim",
        "status": "open",
    },
    "C-RESET": {
        "group": "issuequeue.reset",
        "points": (
            "reset_cycle_kind", "reset_validnum", "reset_deq_quiet",
            "reset_old_item_emitted",
        ),
        "sampling": "monitor",
        "sample_entry": "sample_monitor_group",
        "scenarios": ("S-RESET-NONEMPTY", "S-RESET-EMPTY"),
        "comparison": "environment checker confirms cleared occupancy, quiet deq "
                      "and no pre-reset item after reset release",
        "status": "active",
    },
}


def checkpoint_trace_report():
    """Reconcile every checkpoint with its group, points and sampling entry."""
    errors = []
    if set(CHECKPOINT_TRACE) != set(EXPECTED_CHECKPOINTS):
        errors.append(
            "checkpoint trace mismatch: missing=%r extra=%r"
            % (sorted(set(EXPECTED_CHECKPOINTS) - set(CHECKPOINT_TRACE)),
               sorted(set(CHECKPOINT_TRACE) - set(EXPECTED_CHECKPOINTS)))
        )
    group_by_instance = {spec["instance"]: spec for spec in GROUP_SPECS}
    for checkpoint, trace in CHECKPOINT_TRACE.items():
        spec = group_by_instance.get(trace["group"])
        if spec is None:
            errors.append("%s references unknown group %s" % (checkpoint, trace["group"]))
            continue
        if checkpoint not in spec["checkpoints"]:
            errors.append("%s belongs to %s whose checkpoint list omits it"
                          % (checkpoint, trace["group"]))
        if trace["sampling"] != spec["sampling"]:
            errors.append("%s sampling %r differs from group %r"
                          % (checkpoint, trace["sampling"], spec["sampling"]))
        entry = globals().get(trace["sample_entry"])
        if not callable(entry):
            errors.append("%s sampling entry %r is not callable"
                          % (checkpoint, trace["sample_entry"]))
        if not isinstance(trace["points"], tuple) or not trace["points"]:
            errors.append("%s has no coverage point" % checkpoint)
        for scenario in trace["scenarios"]:
            if scenario not in spec["scenarios"]:
                errors.append("%s scenario %s not declared by %s"
                              % (checkpoint, scenario, trace["group"]))
        if trace["status"] in ("open", "inferred"):
            requirement_status = None
            for requirement in spec["requirements"]:
                if OPEN_OR_INFERRED.get(requirement) == trace["status"]:
                    requirement_status = requirement
                    break
            if requirement_status is None:
                errors.append("%s claims %s but its group has no matching "
                              "open/inferred requirement"
                              % (checkpoint, trace["status"]))
        elif trace["status"] != "active":
            errors.append("%s has invalid trace status %r"
                          % (checkpoint, trace["status"]))
    return {
        "ok": not errors,
        "errors": errors,
        "checked": {"traced": len(CHECKPOINT_TRACE), "expected": len(EXPECTED_CHECKPOINTS)},
    }


OPEN_OR_INFERRED = {
    "R-ENQ-SRCSTATE": "inferred",
    "R-WAKEUP-FMA-M4": "inferred",
    "R-RESP-PHASE": "open",
    "R-LDCANCEL-CH": "open",
    "R-WBBUSY-SEM": "open",
    "R-FUCLASS": "open",
}

GROUP_SAMPLING = {
    "issuequeue.enq": {
        "sampling_phase": "posedge clock after in_enq_k_valid with in_flush_valid low is sampled; the accepted history and the transfer state are updated in the same sampled edge",
        "valid_condition": "enqueue channel valid and flush low, or a sampled transfer/staging-retention cycle for the item under observation",
        "legal_stimulus": (
            "S-ENQ-SINGLE", "S-ENQ-DUAL", "S-ENQ-STAGING-RETAIN",
            "S-ENQ-FLUSH-SUPPRESS", "S-ENQ-SRCSTATE",
        ),
        "comparator": "environment scoreboard compares acceptance, transfer time, "
                      "occupancy and identity with the independent two-level queue model",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.wakeup": {
        "sampling_phase": "posedge clock on the wakeup broadcast cycle, before the sampled edge decides readiness",
        "valid_condition": "a pending item exists and one or more fpWbM4/fpWbM2/fpWbM2D1 lanes are sampled with their wen/pdest/loadDependency fields",
        "legal_stimulus": (
            "S-WAKEUP-HIT", "S-WAKEUP-MISS", "S-WAKEUP-MULTILANE",
            "S-WAKEUP-LOADDEP", "S-WAKEUP-FMA-M4",
        ),
        "comparator": "environment scoreboard compares ready transitions and deq "
                      "bypass fields with the independent wen and pdest==psrc history",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.issue": {
        "sampling_phase": "posedge clock on every cycle with a candidate set or out_deq_0_valid",
        "valid_condition": "the independent issuable set or out_deq_0_valid is evaluated on the same sampled edge; unselected cycles do not count as payload emissions",
        "legal_stimulus": (
            "S-ISSUE-SINGLE", "S-ISSUE-OLDEST-MULTI",
            "S-ISSUE-FAST-OVER-STAGING", "S-ISSUE-DEQ-VALID",
            "S-ISSUE-PAYLOAD-FIELDS",
        ),
        "comparator": "environment scoreboard compares deq valid and every payload "
                      "group with the independent fast-first two-level age model",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.resp": {
        "sampling_phase": "posedge clock on the response pulse cycle, with the issued item and its phase window known",
        "valid_condition": "at least one of is0/is1/ex0/ex1 fail/success/srcCancel or ex0RespFailLat1 is active",
        "legal_stimulus": (
            "S-RESP-SUCCESS", "S-RESP-FAIL", "S-RESP-SRCCANCEL",
            "S-RESP-PHASE-MAP",
        ),
        "comparator": "environment scoreboard compares release, cancellation and "
                      "ignore outcomes with the independent single-phase unique-hit model",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.flush": {
        "sampling_phase": "posedge clock with in_flush_valid asserted",
        "valid_condition": "in_flush_valid is high and the sampled queue item set and clear point are stable for the independent predicate",
        "legal_stimulus": (
            "S-FLUSH-HIT", "S-FLUSH-MISS", "S-FLUSH-LEVEL-FLAG",
            "S-FLUSH-ISSUE-RACE",
        ),
        "comparator": "environment scoreboard compares the cleared set, same-cycle "
                      "deq and enqueue suppression with the independent robIdx predicate",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.ldcancel": {
        "sampling_phase": "posedge clock on the in_ldCancel_k_ld2Cancel pulse cycle",
        "valid_condition": "at least one ldCancel channel is high and the sampled item is either issued or has a load/non-load bypass source",
        "legal_stimulus": (
            "S-LDCANCEL-ISSUED-IGNORE", "S-LDCANCEL-NONLOAD",
            "S-LDCANCEL-CH-MAP",
        ),
        "comparator": "environment scoreboard applies only the mapping-independent "
                      "subset and the observable channel code; mapped hit remains open",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.status": {
        "sampling_phase": "posedge clock with combinational out_validNum and out_canAccept settled",
        "valid_condition": "the independent occupancy model is updated on the same edge, including acceptance, transfer, release, cancellation, flush and reset effects",
        "legal_stimulus": ("S-STATUS-LEVELS", "S-STATUS-CANACCEPT-THRESHOLD"),
        "comparator": "environment scoreboard compares validNum and canAccept with "
                      "the independent 2+18 occupancy and free-slot model; the aux "
                      "signal group binds the raw pins",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.wbbusy": {
        "sampling_phase": "posedge clock on the emission cycle or an explicit no-issue cycle",
        "valid_condition": "out_deq_0_valid and the emitted latency/gpWen/fuType fields are sampled together with both reservation outputs",
        "legal_stimulus": (
            "S-WBBUSY-INT", "S-WBBUSY-FP", "S-WBBUSY-GPWEN-ABSENT",
            "S-WBBUSY-NOISSUE", "S-WBBUSY-BIT14-SET", "S-WBBUSY-SEM", "S-FUCLASS",
        ),
        "comparator": "environment scoreboard compares int/fp valid and four-bit "
                      "bits with the independent latency-plus-three formula; mask and "
                      "classification semantics stay open",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.reset": {
        "sampling_phase": "async reset assertion and the first posedge after reset release",
        "valid_condition": "reset is asserted with a known pre-reset occupancy, or the queue is empty before the reset",
        "legal_stimulus": ("S-RESET-NONEMPTY", "S-RESET-EMPTY"),
        "comparator": "environment scoreboard compares post-reset validNum, deq "
                      "quiet and absence of pre-reset emission with the independent "
                      "occupancy model",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.aux_signal": {
        "sampling_phase": "posedge clock direct signal sample",
        "valid_condition": "the raw pins out_validNum, out_canAccept and out_deq_0_valid are settled",
        "legal_stimulus": ("S-STATUS-LEVELS", "S-ISSUE-DEQ-VALID"),
        "comparator": "local auxiliary assertion only; no formal behaviour credit",
        "goal": 100,
        "weight": 1,
    },
    "issuequeue.aux_selftest": {
        "sampling_phase": "post-comparison snapshot in the environment self-check path",
        "valid_condition": "the local occupancy model, reservation formula and contract ledger are available",
        "legal_stimulus": ("S-STATUS-LEVELS", "S-WBBUSY-INT"),
        "comparator": "local model/formula assertion only; not a DUT functional check",
        "goal": 100,
        "weight": 1,
    },
}

POINT_BIN_LEDGER = {
    "enq_accept_outcome": (
        ("idle", "accepted", "flush_suppressed", "staging_retained", "fast_full_blocked"),
        (),
    ),
    "enq_channel_mask": (("none", "channel0", "channel1", "both"), ()),
    "enq_transfer_class": (
        ("no_transfer", "single_transfer", "dual_transfer", "staging_retained", "full_blocked"),
        (),
    ),
    "enq_srcstate_polarity": (("waiting", "ready", "unproven"), ("unproven",)),
    "enq_validnum_delta": (("decrease", "unchanged", "increase"), ()),
    "enq_canaccept_after": (("low", "high"), ()),
    "wakeup_match_kind": (("miss", "hit", "multilane_hit"), ()),
    "wakeup_network": (("none", "m4", "m2", "m2d1"), ()),
    "wakeup_loaddep": (("absent", "captured"), ()),
    "wakeup_fma_m4": (("isload_miss", "isload_hit", "unproven"), ("unproven",)),
    "wakeup_ready_transition": (("unchanged", "became_ready"), ()),
    "issue_deq_valid": (("idle", "valid"), ()),
    "issue_candidate_count": (("none", "single", "multiple"), ()),
    "issue_candidate_source": (("none", "fast_body", "entry_staging"), ()),
    "issue_selection": (("idle", "oldest_fast", "oldest_staging", "order_violation"), ()),
    "issue_payload_fields": (("not_issued", "partial", "all_compared"), ()),
    "issue_payload_compare": (("not_issued", "match", "mismatch"), ()),
    "issue_continuity": (("single", "back_to_back", "gap"), ()),
    "resp_phase": (("none", "is0", "is1", "ex0", "ex1"), ()),
    "resp_outcome": (("none", "success", "fail", "srccancel"), ()),
    "resp_match": (("ignored", "matched", "unproven_phase"), ("unproven_phase",)),
    "resp_release_count": (("none", "once", "multiple"), ()),
    "resp_srccancel_target": (("none", "target_only", "collateral"), ()),
    "resp_ex0_fail_lat1": (("inactive", "active", "unproven"), ("unproven",)),
    "flush_hit": (("miss", "hit"), ()),
    "flush_level": (("level0", "level1"), ()),
    "flush_isformer": (("former0", "former1"), ()),
    "flush_robidx_relation": (("same", "adjacent", "wrapped", "unrelated"), ()),
    "flush_issue_race": (("no_race", "raced"), ()),
    "flush_enq_suppress": (("allowed", "suppressed"), ()),
    "ldcancel_issued": (("unissued", "issued_ignored"), ()),
    "ldcancel_source_class": (("nonload_untouched", "load_matched", "load_unmatched"), ("load_matched", "load_unmatched")),
    "ldcancel_channel": (("none", "ch0", "ch1", "ch2", "unproven"), ("unproven",)),
    "ldcancel_scope": (("none", "partial_source", "all_sources", "unproven"), ("unproven",)),
    "status_validnum_level": (("empty", "single", "half", "boundary19", "full"), ()),
    "status_validnum_match": (("mismatch", "match"), ()),
    "status_canaccept": (("low", "high"), ()),
    "status_canaccept_threshold": (("free_lt2", "free_ge2"), ()),
    "wbbusy_int_valid": (("invalid", "valid"), ()),
    "wbbusy_fp_valid": (("invalid", "valid"), ()),
    "wbbusy_int_bits": (
        ("bits3", "bits4", "bits5", "bits6", "bits7", "bits8", "bits9", "bits10"),
        (),
    ),
    "wbbusy_fp_bits": (
        ("bits3", "bits4", "bits5", "bits6", "bits7", "bits8", "bits9", "bits10"),
        (),
    ),
    "wbbusy_noissue": (("issue", "no_issue"), ()),
    "wbbusy_gpwen": (("absent", "present"), ()),
    "wbbusy_futype14": (("bit14_clear", "bit14_set"), ()),
    "wbbusy_mask_semantics": (("open_unresolved",), ("open_unresolved",)),
    "wbbusy_fuclass": (
        ("bit14_clear", "bit14_set", "bit23_observed", "open_unresolved"),
        ("bit23_observed", "open_unresolved"),
    ),
    "reset_cycle_kind": (("normal", "nonempty_reset", "empty_reset"), ()),
    "reset_validnum": (("zero", "nonzero"), ()),
    "reset_deq_quiet": (("quiet", "active"), ()),
    "reset_old_item_emitted": (("no", "yes"), ()),
}

COVERAGE_POLICY = {
    "default_goal": DEFAULT_GOAL,
    "weight": 1,
    "goal_basis": "Design spec sets the functional target at 100% per group unless "
                  "the verification spec records an explicit open/inferred gap. "
                  "No goal is lowered and no bin is deleted to obtain a pass.",
    "ignore": "Only the open/inferred bins listed in POINT_BIN_LEDGER open_bins are "
              "excluded from required-hit completion; every active bin remains required.",
    "cross": "This model defines one result-domain cover point per classification "
             "dimension and no Cross bins. The accepted specification defines no "
             "cross-domain completion claim, so unvalidated Cartesian cross bins "
             "would inflate coverage without an independent oracle.",
    "open_bin_semantics": "Open/inferred bins may still be sampled for observation, "
                          "but they do not gate completion until the corresponding "
                          "requirement is closed by an independent contract.",
}


def _group_for_point(point):
    for spec in FORMAL_GROUP_SPECS:
        if point in spec["fields"]:
            return spec
    return None


def bin_trace_report():
    """Reconcile every functional cover point and bin with its sampling record."""
    errors = []
    declared = {}
    for spec in FORMAL_GROUP_SPECS:
        for field in spec["fields"]:
            declared[field] = spec
    if set(POINT_BIN_LEDGER) != set(declared):
        errors.append(
            "point ledger mismatch: missing=%r extra=%r"
            % (sorted(set(declared) - set(POINT_BIN_LEDGER)),
               sorted(set(POINT_BIN_LEDGER) - set(declared)))
        )
    for point, (bins, open_bins) in POINT_BIN_LEDGER.items():
        spec = declared.get(point)
        if spec is None:
            continue
        if not bins:
            errors.append("%s has no bin" % point)
        if len(set(bins)) != len(bins):
            errors.append("%s has duplicate bin labels" % point)
        if set(open_bins) - set(bins):
            errors.append("%s open bins are not a subset of its bins" % point)
        sampling = GROUP_SAMPLING.get(spec["instance"])
        if sampling is None:
            errors.append("%s has no sampling record for %s"
                          % (point, spec["instance"]))
            continue
        for key in ("sampling_phase", "valid_condition", "legal_stimulus",
                    "comparator", "goal", "weight"):
            if not sampling.get(key):
                errors.append("%s sampling record lacks %s" % (spec["instance"], key))
        missing = set(sampling["legal_stimulus"]) - set(spec["scenarios"])
        if missing:
            errors.append("%s legal stimulus not in group scenarios: %r"
                          % (spec["instance"], sorted(missing)))
        if open_bins and not any(OPEN_OR_INFERRED.get(req) for req in spec["requirements"]):
            errors.append("%s marks open bins but its group has no open/inferred requirement"
                          % point)
    if COVERAGE_POLICY.get("default_goal") != DEFAULT_GOAL:
        errors.append("coverage policy default goal does not match DEFAULT_GOAL")
    if COVERAGE_POLICY.get("weight") != 1:
        errors.append("coverage policy weight is not the uniform declared value")
    return {
        "ok": not errors,
        "errors": errors,
        "checked": {
            "points": len(POINT_BIN_LEDGER),
            "bins": sum(len(bins) for bins, _ in POINT_BIN_LEDGER.values()),
            "open_bins": sum(len(open_bins) for _, open_bins in POINT_BIN_LEDGER.values()),
        },
    }


def functional_bin_plan():
    """Return the per-bin required/open disposition used by later environment stages."""
    plan = {}
    for point, (bins, open_bins) in POINT_BIN_LEDGER.items():
        spec = _group_for_point(point)
        sampling = GROUP_SAMPLING[spec["instance"]] if spec is not None else {}
        plan[point] = {
            "group": spec["instance"] if spec is not None else None,
            "sampling_phase": sampling.get("sampling_phase"),
            "comparator": sampling.get("comparator"),
            "bins": {
                label: {
                    "required": label not in open_bins,
                    "status": "open" if label in open_bins else "active",
                }
                for label in bins
            },
        }
    return plan


def _point_descriptions(spec):
    descriptions = []
    for point in getattr(spec["group_def"], "points", ()):
        descriptions.append(getattr(point, "description", ""))
    return descriptions


def contract_consistency_report():
    """Mechanically reconcile families, result domains, scenarios and checkpoints."""
    errors = []
    formal = tuple(FORMAL_GROUP_SPECS)

    families = tuple(spec["family"] for spec in formal)
    if len(set(families)) != len(families):
        errors.append("duplicate formal behaviour family")
    if set(families) != set(EXPECTED_FAMILIES):
        errors.append(
            "formal family set mismatch: missing=%r extra=%r"
            % (sorted(set(EXPECTED_FAMILIES) - set(families)),
               sorted(set(families) - set(EXPECTED_FAMILIES)))
        )

    requirement_union = set()
    checkpoint_union = set()
    scenario_union = set()
    for spec in formal:
        family = spec["family"]
        if spec["sampling"] not in ("monitor", "signal"):
            errors.append("%s has invalid sampling method %r" % (family, spec["sampling"]))
        if not spec["requirements"]:
            errors.append("%s has no requirement" % family)
        if not spec["checkpoints"]:
            errors.append("%s has no checkpoint" % family)
        if not spec["scenarios"]:
            errors.append("%s has no scenario" % family)
        requirement_union.update(spec["requirements"])
        checkpoint_union.update(spec["checkpoints"])
        scenario_union.update(spec["scenarios"])
        for checkpoint in spec["checkpoints"]:
            if CHECKPOINT_FAMILY.get(checkpoint) != family:
                errors.append(
                    "%s maps checkpoint %s but ledger says %r"
                    % (family, checkpoint, CHECKPOINT_FAMILY.get(checkpoint))
                )
        for checkpoint in spec["checkpoints"]:
            trace = CHECKPOINT_TRACE.get(checkpoint)
            if trace is None or trace["group"] != spec["instance"]:
                errors.append("%s checkpoint %s has no point trace in this group"
                              % (family, checkpoint))
        for scenario in spec["scenarios"]:
            if scenario not in EXPECTED_SCENARIOS:
                errors.append("%s references unknown scenario %s" % (family, scenario))
        for scenario in spec["deferred_scenarios"]:
            if scenario not in spec["scenarios"]:
                errors.append("%s lists deferred scenario %s not in its scenarios"
                              % (family, scenario))

    if requirement_union != set(EXPECTED_REQUIREMENTS):
        errors.append(
            "requirement ledger mismatch: missing=%r extra=%r"
            % (sorted(set(EXPECTED_REQUIREMENTS) - requirement_union),
               sorted(requirement_union - set(EXPECTED_REQUIREMENTS)))
        )
    if checkpoint_union != set(EXPECTED_CHECKPOINTS):
        errors.append(
            "checkpoint ledger mismatch: missing=%r extra=%r"
            % (sorted(set(EXPECTED_CHECKPOINTS) - checkpoint_union),
               sorted(checkpoint_union - set(EXPECTED_CHECKPOINTS)))
        )
    if scenario_union != set(EXPECTED_SCENARIOS):
        errors.append(
            "scenario ledger mismatch: missing=%r extra=%r"
            % (sorted(set(EXPECTED_SCENARIOS) - scenario_union),
               sorted(scenario_union - set(EXPECTED_SCENARIOS)))
        )
    for requirement in OPEN_OR_INFERRED:
        if requirement not in requirement_union:
            errors.append("open/inferred requirement %s has no coverage group" % requirement)

    instances = [spec["instance"] for spec in GROUP_SPECS]
    if len(set(instances)) != len(instances):
        errors.append("duplicate coverage group instance name")
    family_instances = [spec["family"] for spec in GROUP_SPECS]
    if len(set(family_instances)) != len(family_instances):
        errors.append("duplicate coverage group family label")

    trace = checkpoint_trace_report()
    errors.extend(trace["errors"])
    bin_trace = bin_trace_report()
    errors.extend(bin_trace["errors"])

    return {
        "ok": not errors,
        "errors": errors,
        "checked": {
            "formal_families": len(formal),
            "formal_scenarios": len(scenario_union),
            "checkpoints": len(checkpoint_union),
            "checkpoints_traced": trace["checked"]["traced"],
            "bin_points": bin_trace["checked"]["points"],
            "bins": bin_trace["checked"]["bins"],
            "open_bins": bin_trace["checked"]["open_bins"],
            "requirements": len(requirement_union),
            "auxiliary_groups": len(AUX_GROUP_SPECS),
            "toffee_available": TOFFEE_AVAILABLE,
        },
        "note": "Mechanical ledger consistency only; it does not prove an oracle "
                "or that any bin was sampled.",
    }


def instantiate_monitor_groups():
    """Instantiate one formal monitor-sampled group per behaviour family."""
    groups = {}
    for spec in FORMAL_GROUP_SPECS:
        if spec["sampling"] == "monitor":
            groups[spec["instance"]] = spec["group_def"].instantiate(spec["instance"])
    return groups


def sample_monitor_group(group, snapshot):
    """Feed a real monitor snapshot into one formal coverage group.

    ``snapshot`` must contain exactly the derived classification fields declared
    for that group. The environment monitor computes them from the real input
    history on the unique comparison path, never from DUT internals.
    """
    try:
        return group.sample(**snapshot)
    except TypeError:
        return group.sample(snapshot)


def _instantiate_aux(spec):
    kwargs = {"capture": False}
    try:
        return spec["group_def"].instantiate(spec["instance"], **kwargs)
    except TypeError:
        return spec["group_def"].instantiate(spec["instance"])


def build_aux_signal_execution(backend, clock, pins):
    """Bind the auxiliary direct-signal group for local sampling and assertions."""
    groups = []
    for spec in AUX_GROUP_SPECS:
        if spec["sampling"] != "signal":
            continue
        group = _instantiate_aux(spec)
        fields = {name: pins[name] for name in spec["pins"]}
        group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
        groups.append(group)
    return Execution(backend, coverage=groups)


def build_aux_selftest_groups():
    """Instantiate the auxiliary capture=False consistency group."""
    groups = []
    for spec in AUX_GROUP_SPECS:
        if spec["sampling"] == "monitor":
            groups.append(_instantiate_aux(spec))
    return groups


__all__ = [
    "Bin",
    "CoverGroupDef",
    "CoverPointDef",
    "Execution",
    "RisingEdge",
    "TOFFEE_AVAILABLE",
    "DEFAULT_GOAL",
    "G_ENQ",
    "G_WAKEUP",
    "G_ISSUE",
    "G_RESP",
    "G_FLUSH",
    "G_LDCANCEL",
    "G_STATUS",
    "G_WBBUSY",
    "G_RESET",
    "G_AUX_SIGNAL",
    "G_AUX_SELFTEST",
    "FORMAL_GROUP_SPECS",
    "AUX_GROUP_SPECS",
    "GROUP_SPECS",
    "GROUPS",
    "GROUPS_BY_FAMILY",
    "FUNCTIONAL_GROUPS",
    "EXPECTED_FAMILIES",
    "EXPECTED_REQUIREMENTS",
    "EXPECTED_CHECKPOINTS",
    "EXPECTED_SCENARIOS",
    "CHECKPOINT_FAMILY",
    "CHECKPOINT_TRACE",
    "OPEN_OR_INFERRED",
    "GROUP_SAMPLING",
    "POINT_BIN_LEDGER",
    "COVERAGE_POLICY",
    "contract_consistency_report",
    "checkpoint_trace_report",
    "bin_trace_report",
    "functional_bin_plan",
    "instantiate_monitor_groups",
    "sample_monitor_group",
    "build_aux_signal_execution",
    "build_aux_selftest_groups",
]
